"""Sharpen video frames with the Real-ESRGAN anime-video network, run through onnxruntime.
usage: upscale.py weights.pth out_dir scale video tag idx,idx,..."""
import sys, zipfile, pickle, numpy as np, cv2, onnx, onnxruntime as ort
from onnx import helper as h, numpy_helper as nh, TensorProto as TP
class OD(dict): pass
def load(p):
    z = zipfile.ZipFile(p); root = z.namelist()[0].split('/')[0]
    class U(pickle.Unpickler):   # only tensors are allowed out of the file
        def find_class(s, m, n):
            if n == '_rebuild_tensor_v2': return lambda st, off, size, stride, *a: np.frombuffer(st, np.float32)[off:off + int(np.prod(size))].reshape(size)
            if n == 'OrderedDict': return OD
            if n in ('FloatStorage', 'HalfStorage'): return n
            raise ValueError(m + n)
        def persistent_load(s, pid): return z.read(f'{root}/data/{pid[2]}')
    d = U(z.open(f'{root}/data.pkl')).load(); return d.get('params', d)
def model(w):
    ks = sorted({int(k.split('.')[1]) for k in w}); I, N = [], []; x = 'x'
    for i in ks:
        a = w[f'body.{i}.weight']; I.append(nh.from_array(a.copy() if a.ndim == 4 else a.reshape(-1, 1, 1).copy(), f'w{i}'))
        if a.ndim == 4: I.append(nh.from_array(w[f'body.{i}.bias'].copy(), f'b{i}')); N.append(h.make_node('Conv', [x, f'w{i}', f'b{i}'], [f'y{i}'], pads=[1] * 4))
        else: N.append(h.make_node('PRelu', [x, f'w{i}'], [f'y{i}']))
        x = f'y{i}'
    I.append(nh.from_array(np.array([1, 1, 4, 4], np.float32), 's')); N += [h.make_node('DepthToSpace', [x], ['d'], blocksize=4, mode='CRD'), h.make_node('Resize', ['x', '', 's'], ['r'], mode='nearest', nearest_mode='floor', coordinate_transformation_mode='asymmetric'), h.make_node('Add', ['d', 'r'], ['o'])]
    v = lambda n: h.make_tensor_value_info(n, TP.FLOAT, [1, 3, None, None]); m = h.make_model(h.make_graph(N, 'g', [v('x')], [v('o')], I), opset_imports=[h.make_opsetid('', 17)]); m.ir_version = 9; o = ort.SessionOptions(); o.intra_op_num_threads = 1; return ort.InferenceSession(m.SerializeToString(), o)
if __name__ == '__main__':
    pth, out, sc, vid, tag, idx = sys.argv[1:]; s = model(load(pth)); c = cv2.VideoCapture(vid); want = set(map(int, idx.split(','))); i = 0
    while i <= max(want):
        ok, f = c.read()
        if not ok: break
        if i in want:
            x = f[..., ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255; y = s.run(None, {'x': x})[0][0].transpose(1, 2, 0)[..., ::-1]; y = (np.clip(y, 0, 1) * 255).astype(np.uint8); W = int(f.shape[1] * float(sc)); H = int(f.shape[0] * float(sc)); cv2.imwrite(f'{out}/{tag}_{i:03d}.png', cv2.resize(y, (W, H), interpolation=cv2.INTER_AREA))
        i += 1
