"""Tiny character sculpting kit: signed-distance shapes -> mesh -> UV atlas -> painted texture -> skin weights.

Units are metres, the character faces +Z, and +X is the character's own left side.
"""
import base64, json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from skimage import measure
import fast_simplification, xatlas
from numba import njit

V = lambda *a: np.array(a, dtype=np.float32)

# ---------------------------------------------------------------- shapes
def ell(c, r, rot=None):
    c, r = V(*c), V(*r); R = None if rot is None else rotm(*rot)
    def f(P):
        q = P - c
        if R is not None: q = q @ R
        k0 = np.sqrt(((q / r) ** 2).sum(1)); k1 = np.sqrt(((q / (r * r)) ** 2).sum(1))
        return k0 * (k0 - 1) / (k1 + 1e-6)
    return f

def cap(a, b, r1, r2=None):
    a, b = V(*a), V(*b); r2 = r1 if r2 is None else r2; ba = b - a; L = float(ba @ ba) + 1e-9
    def f(P):
        pa = P - a; h = np.clip(pa @ ba / L, 0, 1)
        return np.sqrt(((pa - h[:, None] * ba) ** 2).sum(1)) - (r1 + (r2 - r1) * h)
    return f

def chain(pts, rs, k=.02):
    return U(k, *[cap(pts[i], pts[i + 1], rs[i], rs[i + 1]) for i in range(len(pts) - 1)])

def box(c, h, r=.005, rot=None):
    c, h = V(*c), V(*h); R = None if rot is None else rotm(*rot)
    def f(P):
        q = P - c
        if R is not None: q = q @ R
        q = np.abs(q) - (h - r)
        return np.sqrt((np.maximum(q, 0) ** 2).sum(1)) + np.minimum(q.max(1), 0) - r
    return f

def cyl(a, b, r, rr=.003):
    a, b = V(*a), V(*b); ba = b - a; L = float(np.sqrt(ba @ ba)); u = ba / L
    def f(P):
        pa = P - a; t = pa @ u; d = np.sqrt(np.maximum((pa * pa).sum(1) - t * t, 0)) - (r - rr); e = np.abs(t - L / 2) - L / 2 + rr
        return np.sqrt(np.maximum(d, 0) ** 2 + np.maximum(e, 0) ** 2) + np.minimum(np.maximum(d, e), 0) - rr
    return f

def torus(c, R, r, sq=(1, 1, 1), rot=None):
    c, sq = V(*c), V(*sq); M = None if rot is None else rotm(*rot)
    def f(P):
        q = P - c
        if M is not None: q = q @ M
        q = q / sq; l = np.sqrt(q[:, 0] ** 2 + q[:, 2] ** 2) - R
        return np.sqrt(l * l + q[:, 1] ** 2) - r
    return f

def rotm(x, y, z):
    x, y, z = map(math.radians, (x, y, z)); cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])).astype(np.float32)

def U(k, *fs):
    def f(P):
        d = fs[0](P)
        for g in fs[1:]:
            e = g(P)
            if k <= 0: d = np.minimum(d, e)
            else:
                h = np.maximum(k - np.abs(d - e), 0) / k; d = np.minimum(d, e) - h * h * k * .25
        return d
    return f
def Sub(f, g, k=.004):
    def F(P):
        a, b = f(P), -g(P); h = np.maximum(k - np.abs(a - b), 0) / k
        return np.maximum(a, b) + h * h * k * .25
    return F
def Int(f, g, k=.004): return Sub(f, lambda P: -g(P), k)
def grow(f, r): return lambda P: f(P) - r
def shell(f, t): return lambda P: np.abs(f(P)) - t
def mirx(f): return lambda P: f(P * V(-1, 1, 1))
def sym(f): return lambda P: f(np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1))
def disp(f, g): return lambda P: f(P) - g(P)
def above(y, tilt=0): return lambda P: y + tilt * P[:, 2] - P[:, 1]
def below(y, tilt=0): return lambda P: P[:, 1] - y - tilt * P[:, 2]
def plane(n, d):
    n = V(*n); n = n / np.linalg.norm(n); return lambda P: P @ n - d

def noise(P, s=20., seed=0, o=3):
    rng = np.random.default_rng(seed); r = np.zeros(len(P), np.float32); a = 1; t = 0
    for i in range(o):
        for _ in range(4):
            k = rng.normal(size=3); k *= s / np.linalg.norm(k) * rng.uniform(.7, 1.4)
            r += a * np.sin(P @ k.astype(np.float32) + rng.uniform(0, 6.28))
        t += a * 2.2; a *= .5; s *= 2.1
    return r / t

def folds(a, b, amp, n=6, seed=0, lo=0., hi=1., bunch=1.5, swirl=1.2):
    """Cloth folds wrapped round the segment a-b, bunched towards b. Ridges are sharp, like inked drapery."""
    a, b = V(*a), V(*b); ba = b - a; L = float(np.sqrt(ba @ ba)); u = ba / L
    e1 = np.cross(u, V(0, 0, 1)); e1 /= np.linalg.norm(e1); e2 = np.cross(u, e1)
    rng = np.random.default_rng(seed); ph = rng.uniform(0, 6.28, 4)
    def g(P):
        q = P - a; t = np.clip(q @ u / L, 0, 1); th = np.arctan2(q @ e2, q @ e1)
        s = t ** bunch * n * 2 * np.pi
        w = 1 - np.abs(np.sin(s / 2 + swirl * np.sin(th + ph[0]) + .6 * np.sin(2 * th + ph[1]))) ** .8
        w2 = 1 - np.abs(np.sin(s / 3 - swirl * 1.3 * np.cos(th + ph[2]) + ph[3]))
        env = lo + (hi - lo) * t
        return amp * env * (.75 * w + .5 * w2 - .45) * np.clip(t * 12, 0, 1) * np.clip((1 - t) * 14, .15, 1)
    return g

# ---------------------------------------------------------------- skeleton
def skeleton(sw=.2, hw=.1, arm=.29, fore=.27, scale=1., hand=.09, thigh=.44, shin=.42):
    a = math.radians(48); s, c = math.sin(a), math.cos(a); J = {}
    J['hips'] = (0, 1.0, 0); J['spine'] = (0, 1.12, -.005); J['chest'] = (0, 1.29, -.01); J['neck'] = (0, 1.535, -.015); J['head'] = (0, 1.64, 0)
    for S, m in (('L', 1), ('R', -1)):
        J['clav' + S] = (.04 * m, 1.485, -.01); J['arm' + S] = (sw * m, 1.475, -.01)
        J['fore' + S] = ((sw + arm * s) * m, 1.475 - arm * c, -.01); J['hand' + S] = ((sw + (arm + fore) * s) * m, 1.475 - (arm + fore) * c, 0.)
        J['weap' + S] = ((sw + (arm + fore + hand) * s) * m, 1.475 - (arm + fore + hand) * c, 0.)
        J['thigh' + S] = (hw * m, .96, 0); J['shin' + S] = ((hw + .025) * m, .96 - thigh, .012); J['foot' + S] = ((hw + .045) * m, .96 - thigh - shin, -.015)
    return J
PARENT = dict(hips=None, spine='hips', chest='spine', neck='chest', head='neck')
for S in 'LR': PARENT.update({'clav' + S: 'chest', 'arm' + S: 'clav' + S, 'fore' + S: 'arm' + S, 'hand' + S: 'fore' + S, 'weap' + S: 'hand' + S, 'thigh' + S: 'hips', 'shin' + S: 'thigh' + S, 'foot' + S: 'shin' + S})
TIP = dict(hips='spine', spine='chest', chest='neck', neck='head')

# ---------------------------------------------------------------- character
class Char:
    def __init__(s, name, J=None, tex=1024, tris=14000, scale=1.):
        s.name, s.J, s.tex, s.tris, s.scale = name, J or skeleton(), tex, tris, scale
        s.parent = dict(PARENT); s.tip = dict(TIP); s.parts = []; s.chains = []; s.meta = {}
        for S in 'LR': s.tip.update({'arm' + S: 'fore' + S, 'fore' + S: 'hand' + S, 'hand' + S: 'weap' + S, 'thigh' + S: 'shin' + S, 'shin' + S: 'foot' + S})
    def seg(s, b):
        a = np.array(s.J[b], np.float32)
        if b in s.tip: return a, np.array(s.J[s.tip[b]], np.float32)
        if b == 'head': return a, a + V(0, .2, 0)
        if b.startswith('foot'): return a, a + V(0, -.05, .18)
        if b.startswith('clav'): return a, np.array(s.J['arm' + b[4:]], np.float32)
        return a, a + V(0, 0, .01)
    def chain(s, name, parent, pts, stiff=.5, grav=1.):
        """A spring-driven string of bones (coat tails, ponytails, sashes)."""
        prev = parent; ids = []
        for i, p in enumerate(pts[:-1]):
            b = f'{name}{i}'; s.J[b] = tuple(map(float, p)); s.parent[b] = prev; prev = b; ids.append(b)
            if i: s.tip[ids[-2]] = b
        s.J[name + 'E'] = tuple(map(float, pts[-1])); s.tip[ids[-1]] = name + 'E'
        s.chains.append(dict(bones=ids, end=[float(x) for x in pts[-1]], stiff=stiff, grav=grav)); return ids
    def add(s, name, f, lo, hi, paint, bones, vox=.008, detail=1., mirror=False, power=5, ink=1., metal=0., tex=1.):
        """f: sdf. bones: one name (rigid) or a list (smooth)."""
        lo, hi = V(*lo), V(*hi); n = np.ceil((hi - lo) / vox).astype(int) + 1
        ax = [lo[i] + np.arange(n[i], dtype=np.float32) * vox for i in range(3)]
        G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3); D = f(G).reshape(n)
        if D.min() > 0: raise ValueError(f'{s.name}/{name}: empty')
        D = np.pad(D, 1, constant_values=max(vox, .001)); v, t, _, _ = measure.marching_cubes(D, 0., spacing=(vox,) * 3)
        v = (v + lo - vox).astype(np.float32); t = t.astype(np.int32)
        a = tri_area(v, t).sum()
        s.parts.append(dict(name=name, f=f, v=v, t=t, area=a, paint=paint, bones=bones, detail=detail, mirror=mirror, power=power, ink=ink, metal=metal, tex=tex))
    def sheet(s, name, grid, paint, bones, weights, thick=.006, ink=1.):
        """Thin cloth from a (rows, cols, 3) grid; both faces are real so linings can have their own colour."""
        R, C, _ = grid.shape; g = grid.astype(np.float32); du = np.gradient(g, axis=1); dv = np.gradient(g, axis=0)
        n = np.cross(dv, du); n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-9
        o = (g + n * thick).reshape(-1, 3); i = (g - n * thick).reshape(-1, 3); v = np.concatenate([o, i]); t = []; N = R * C
        for r in range(R - 1):
            for c in range(C - 1):
                a, b, d, e = r * C + c, r * C + c + 1, (r + 1) * C + c, (r + 1) * C + c + 1
                t += [(a, d, b), (b, d, e), (a + N, b + N, d + N), (b + N, e + N, d + N)]
        ring = [(0, c) for c in range(C)] + [(r, C - 1) for r in range(1, R)] + [(R - 1, c) for c in range(C - 2, -1, -1)] + [(r, 0) for r in range(R - 2, 0, -1)]
        for k in range(len(ring)):
            a = ring[k][0] * C + ring[k][1]; b = ring[(k + 1) % len(ring)][0] * C + ring[(k + 1) % len(ring)][1]
            t += [(a, b, a + N), (b, b + N, a + N)]
        t = np.array(t, np.int32); fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        if (fn[0] * n[0, 0]).sum() < 0: t = t[:, ::-1]
        nn = np.concatenate([n.reshape(-1, 3), -n.reshape(-1, 3)]); W = np.concatenate([weights, weights])
        side = np.concatenate([np.zeros(N), np.ones(N)]).astype(np.float32)
        uvp = np.stack(np.meshgrid(np.linspace(0, 1, R), np.linspace(0, 1, C), indexing='ij'), -1).reshape(-1, 2)
        s.parts.append(dict(name=name, f=None, v=v, t=t, n=nn, area=0, paint=paint, bones=bones, W=W, side=side, st=np.concatenate([uvp, uvp]), mirror=False, ink=ink, metal=0, detail=1, tex=.8))

    # ------------------------------------------------------------ assemble
    def build(s, out):
        names = list(s.J); names = [b for b in names if b in s.parent]; bid = {b: i for i, b in enumerate(names)}
        fixed = sum(len(p['t']) for p in s.parts if p['f'] is None); den = sum(p['area'] ** .75 * p['detail'] * (2 if p['mirror'] else 1) for p in s.parts)
        Vs, Ts, Ns, Is, Ws, Ps, Sd, St = [], [], [], [], [], [], [], []; off = 0; sdfs = []
        for pi, p in enumerate(s.parts):
            v, t = p['v'], p['t']
            if p['f'] is not None:
                want = max(40, int((s.tris - fixed) * p['area'] ** .75 * p['detail'] / den))
                if len(t) > want: v, t = fast_simplification.simplify(v, t, target_count=want, agg=4); v = v.astype(np.float32)
                h = .0025; n = np.stack([p['f'](v + V(*e) * h) - p['f'](v - V(*e) * h) for e in np.eye(3)], 1); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
                sdfs.append(p['f']); W = s.weights(v, p, bid); side = np.zeros(len(v), np.float32); st = np.zeros((len(v), 2), np.float32)
            else: n = p['n']; W = p['W']; W = topk(W, [bid[b] for b in p['bones']], len(names)); side = p['side']; st = p['st']
            todo = [(v, t, n, W)]
            if p['mirror']:
                sw = np.arange(len(names))
                for b in names:
                    if b[-1] in 'LR' and b[:-1] + ('R' if b[-1] == 'L' else 'L') in bid: sw[bid[b]] = bid[b[:-1] + ('R' if b[-1] == 'L' else 'L')]
                m = V(-1, 1, 1); todo.append((v * m, t[:, ::-1], n * m, (sw[W[0]], W[1]))); sdfs.append(mirx(p['f']))
            for v_, t_, n_, w_ in todo:
                Vs.append(v_); Ts.append(t_ + off); Ns.append(n_); Is.append(w_[0]); Ws.append(w_[1]); Ps.append(np.full(len(v_), pi)); Sd.append(side); St.append(st); off += len(v_)
        v, t, n, I, W, pid, sd, st = map(np.concatenate, (Vs, Ts, Ns, Is, Ws, Ps, Sd, St)); t = t.astype(np.uint32)
        ao = np.ones(len(v), np.float32)
        for h, k in ((.012, .35), (.035, .35), (.09, .45)):
            q = v + n * h; d = np.full(len(v), h, np.float32)
            for f in sdfs: d = np.minimum(d, f(q))
            ao -= k * np.clip(1 - d / h, 0, 1)
        # atlas
        at = xatlas.Atlas(); dens = np.array([p['tex'] for p in s.parts], np.float32)[pid]; at.add_mesh(v * dens[:, None], t, n); co = xatlas.ChartOptions(); co.max_iterations = 1; po = xatlas.PackOptions(); po.resolution = s.tex; po.padding = 3; po.bilinear = True; po.bruteForce = False
        at.generate(co, po); vm, tt, uv = at[0]
        # xatlas may spill over the asked size; uv is normalised so that only costs density
        T = s.tex; buf = raster(uv.astype(np.float32), tt.astype(np.int64), T)
        ok = buf[:, :, 0] >= 0; ti = buf[ok][:, 0].astype(int); b1, b2 = buf[ok][:, 1], buf[ok][:, 2]; b0 = 1 - b1 - b2; tr = vm[tt[ti]]
        lerp = lambda A: (A[tr[:, 0]].T * b0 + A[tr[:, 1]].T * b1 + A[tr[:, 2]].T * b2).T
        P, Nn, A_, S_, ST = lerp(v), lerp(n), lerp(ao), lerp(sd), lerp(st); Nn /= np.linalg.norm(Nn, axis=1, keepdims=True) + 1e-9; pp = pid[tr[:, 0]]
        col = np.zeros((len(P), 3), np.float32); em = np.zeros(len(P), np.float32); mt = np.zeros(len(P), np.float32)
        for pi, p in enumerate(s.parts):
            m = pp == pi
            if not m.any(): continue
            c = Ctx(P[m], Nn[m], A_[m], S_[m], ST[m]); r = p['paint'](c) if callable(p['paint']) else None
            c.base(p['paint'] if r is None else r); c.finish(p['ink']); col[m] = c.rgb; em[m] = c.em; mt[m] = np.maximum(p['metal'], c.mt)
        img = np.zeros((T, T, 3), np.float32); img[ok] = col; msk = np.zeros((T, T, 3), np.float32); msk[ok] = np.stack([em, mt, A_], 1)
        img, msk = dilate(img, msk, ok)
        Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(f'{out}/{s.name}.webp', quality=88, method=5)
        Image.fromarray((np.clip(msk, 0, 1) * 255).astype(np.uint8)).resize((T // 2, T // 2), Image.LANCZOS).save(f'{out}/{s.name}_m.webp', quality=80, method=5)
        v, n, I, W, ao = v[vm], n[vm], I[vm], W[vm], ao[vm]; b64 = lambda a: base64.b64encode(a.tobytes()).decode()
        lo, hi = v.min(0), v.max(0); q = ((v - lo) / (hi - lo) * 65535).round().astype('<u2'); W8 = np.round(W * 255).astype(int); W8[:, 0] += 255 - W8.sum(1)
        J = dict(name=s.name, scale=s.scale, lo=lo.tolist(), hi=hi.tolist(), nv=len(v), nt=len(tt), pos=b64(q), nrm=b64((n * 127).round().astype('i1')), uv=b64((np.clip(uv, 0, 1) * 65535).round().astype('<u2')), si=b64(I.astype('u1')), sw=b64(W8.astype('u1')), idx=b64(tt.astype('<u2')),
                 bones=[dict(n=b, p=(bid[s.parent[b]] if s.parent[b] else -1), j=[round(float(x), 4) for x in s.J[b]]) for b in names], chains=s.chains, meta=s.meta)
        assert len(v) < 65536; json.dump(J, open(f'{out}/{s.name}.json', 'w'), separators=(',', ':')); print(s.name, 'verts', len(v), 'tris', len(tt), 'bones', len(names))
    def weights(s, v, p, bid):
        b = p['bones']
        if isinstance(b, str): b = [b]
        D = []
        for x in b:
            a, e = s.seg(x); ba = e - a; h = np.clip((v - a) @ ba / (ba @ ba + 1e-9), 0, 1); D.append(np.sqrt(((v - a - h[:, None] * ba) ** 2).sum(1)))
        W = 1 / (np.stack(D, 1) + .012) ** p['power']; return topk(W, [bid[x] for x in b], len(bid))

def topk(W, ids, n):
    W = W / W.sum(1, keepdims=True); k = min(4, W.shape[1]); o = np.argsort(-W, 1)[:, :k]; w = np.take_along_axis(W, o, 1); i = np.array(ids)[o]
    if k < 4: w = np.pad(w, ((0, 0), (0, 4 - k))); i = np.pad(i, ((0, 0), (0, 4 - k)))
    return i, (w / w.sum(1, keepdims=True)).astype(np.float32)
def tri_area(v, t): return np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1) / 2

@njit(cache=True)
def raster(uv, tt, T):
    B = np.full((T, T, 3), -1.0, np.float32)
    for i in range(len(tt)):
        a, b, c = uv[tt[i, 0]] * T - .5, uv[tt[i, 1]] * T - .5, uv[tt[i, 2]] * T - .5
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(d) < 1e-9: continue
        for y in range(max(0, int(min(a[1], b[1], c[1])) - 1), min(T - 1, int(max(a[1], b[1], c[1])) + 2) + 1):
            for x in range(max(0, int(min(a[0], b[0], c[0])) - 1), min(T - 1, int(max(a[0], b[0], c[0])) + 2) + 1):
                u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d; w = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d
                if u >= -.001 and w >= -.001 and u + w <= 1.001: B[y, x, 0] = i; B[y, x, 1] = u; B[y, x, 2] = w
    return B
def dilate(img, msk, ok, n=6):
    ok = ok.copy()
    for _ in range(n):
        for d in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            r = np.roll(ok, d, (0, 1)); m = r & ~ok; img[m] = np.roll(img, d, (0, 1))[m]; msk[m] = np.roll(msk, d, (0, 1))[m]; ok |= m
    return img, msk

# ---------------------------------------------------------------- paint
def hexc(h): h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)
INK = hexc('#0b0a10')
class Ctx:
    """The texels of one part: P position, N normal, ao occlusion, side (0 outer, 1 lining), st sheet coords."""
    def __init__(s, P, N, ao, side, st): s.P, s.N, s.ao, s.side, s.st = P, N, ao, side, st; s.x, s.y, s.z = P.T; s.rgb = None; s.em = np.zeros(len(P), np.float32); s.mt = np.zeros(len(P), np.float32); s.extra = np.zeros(len(P), np.float32)
    def base(s, c):
        if s.rgb is None: s.rgb = np.tile(hexc(c), (len(s.P), 1))
        return s
    def mix(s, m, c, em=None, mt=None):
        m = np.clip(np.asarray(m, np.float32), 0, 1)
        if isinstance(c, str): c = hexc(c)
        s.rgb = s.rgb * (1 - m[:, None]) + c * m[:, None]
        if em is not None: s.em = s.em * (1 - m) + em * m
        if mt is not None: s.mt = s.mt * (1 - m) + mt * m
        return s
    def line(s, d, w=.002, c='#0b0a10', em=None): return s.mix(np.clip(1.5 - np.abs(d) / w, 0, 1), c, em)
    def band(s, v, a, b, c, soft=.001, **k): return s.mix(np.clip((v - a) / soft, 0, 1) * np.clip((b - v) / soft, 0, 1), c, **k)
    def decal(s, img, c, size, axis='z', sign=1, em=None, rot=0, lim=.2, where=None, flip=False):
        """Project an RGBA image on to the surface along an axis."""
        u, w, nn = {'z': (s.x, s.y, s.N[:, 2]), 'x': (-s.z, s.y, s.N[:, 0]), 'y': (s.x, s.z, s.N[:, 1])}[axis]
        u = (u - c[0]) * (sign if axis != 'y' else 1); w = w - c[1]; r = math.radians(rot); u, w = u * math.cos(r) - w * math.sin(r), u * math.sin(r) + w * math.cos(r)
        if flip: u = -u
        a = np.asarray(img.convert('RGBA'), np.float32) / 255; H, WW = a.shape[:2]; px = (u / size[0] + .5) * WW - .5; py = (.5 - w / size[1]) * H - .5
        m = (px > 0) & (px < WW - 2) & (py > 0) & (py < H - 2) & (nn * sign > lim)
        if where is not None: m &= where
        px, py = px[m], py[m]; x0, y0 = px.astype(int), py.astype(int); fx, fy = (px - x0)[:, None], (py - y0)[:, None]
        t = (a[y0, x0] * (1 - fx) + a[y0, x0 + 1] * fx) * (1 - fy) + (a[y0 + 1, x0] * (1 - fx) + a[y0 + 1, x0 + 1] * fx) * fy
        s.rgb[m] = s.rgb[m] * (1 - t[:, 3:]) + t[:, :3] * t[:, 3:]
        if em is not None: s.em[m] = np.maximum(s.em[m], em * t[:, 3])
        return s
    def blood(s, seed=0, amount=.3, c='#7d0f12', scale=22, where=None):
        n = noise(s.P, scale, seed, 3); w = 1. if where is None else np.asarray(where, np.float32); m = np.clip((n - (.75 - amount) - (1 - w) * 1.2) * 14, 0, 1)
        return s.mix(m, c)
    def cracks(s, scale, seed, w, c, em=None, where=None):
        n = np.abs(noise(s.P, scale, seed, 2)); m = np.clip(1.4 - n / w, 0, 1)
        if where is not None: m = m * where
        return s.mix(m, c, em)
    def finish(s, ink):
        if ink <= 0: return
        n = noise(s.P, 60, 5, 2) * .10; a = s.ao + n - s.extra
        keep = 1 - np.clip(s.em, 0, 1)
        s.mix(np.clip((.62 - a) * 9, 0, 1) * .38 * ink * keep, s.rgb * .42)         # half tone
        s.mix(np.clip((.40 - a) * 10, 0, 1) * min(ink, 1) * keep, INK)               # spotted black
        up = np.clip((s.N[:, 1] - .35) * 1.2, 0, 1) * .08 * (1 - s.em); s.rgb = s.rgb * (1 + up[:, None])

# ---------------------------------------------------------------- 2D drawing for faces and logos
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def text(t, color='#ffffff', size=200, skew=0, font=FONT):
    f = ImageFont.truetype(font, size); w = int(f.getlength(t)); im = Image.new('RGBA', (w + 80, int(size * 1.3)), hexrgba(color, 0)); ImageDraw.Draw(im).text((40, 10), t, font=f, fill=hexrgba(color))
    if skew: im = im.transform(im.size, Image.AFFINE, (1, skew, -skew * im.size[1] / 2, 0, 1, 0), Image.BICUBIC)
    return im.crop(im.getbbox())
def hexrgba(c, a=255): c = c.lstrip('#'); return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (a,)
def bez(pts, n=24):
    """Catmull-Rom through pts."""
    p = np.array([pts[0]] + list(pts) + [pts[-1]], float); out = []
    for i in range(1, len(p) - 2):
        t = np.linspace(0, 1, n, endpoint=False)[:, None]; a, b, c, d = p[i - 1:i + 3]
        out.append(.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (-a + 3 * b - 3 * c + d) * t ** 3))
    return np.concatenate(out + [p[-2:-1]])
class Face:
    """Face decal. Coordinates in centimetres from the point between the eyes; +x is image right (the character's left)."""
    W, H, K = 22., 28., 48
    def __init__(s): s.im = Image.new('RGBA', (int(s.W * s.K), int(s.H * s.K)), (0, 0, 0, 0)); s.d = ImageDraw.Draw(s.im)
    def xy(s, p): return [(float((a + s.W / 2) * s.K), float((s.H / 2 - b) * s.K)) for a, b in p]
    def poly(s, pts, c, smooth=True, a=255):
        lay = Image.new('RGBA', s.im.size, hexrgba(c, 0)); ImageDraw.Draw(lay).polygon(s.xy(bez(list(pts) + [pts[0]]) if smooth else pts), fill=hexrgba(c, a)); s.im = Image.alpha_composite(s.im, lay); s.d = ImageDraw.Draw(s.im); return s
    def sym(s, pts, c, smooth=True, a=255): s.poly(pts, c, smooth, a); return s.poly([(-x, y) for x, y in pts], c, smooth, a)
    def stroke(s, pts, w, c='#0b0a10', w2=.05):
        p = bez(pts); n = len(p); t = np.linspace(0, 1, n); g = np.gradient(p, axis=0); nrm = np.stack([-g[:, 1], g[:, 0]], 1); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
        ww = (w2 + (w - w2) * np.sin(np.pi * np.clip(t * .8 + .12, 0, 1)))[:, None] / 2; s.d.polygon(s.xy(np.concatenate([p + nrm * ww, (p - nrm * ww)[::-1]])), fill=hexrgba(c)); return s
    def ss(s, pts, w, c='#0b0a10', w2=.05): s.stroke(pts, w, c, w2); return s.stroke([(-x, y) for x, y in pts], w, c, w2)
    def eye(s, m=1, iris='#3a2415', white='#e9e4dc', glow=None, y=0., open=.62, tilt=.28):
        X = lambda pts: [(m * a, b + y + (a - 3.2) * tilt * .55) for a, b in pts]
        s.poly(X([(1.75, -.05), (2.5, open * .72), (3.6, open), (4.75, .28), (4.3, -.3), (3.1, -.48), (2.2, -.32)]), glow or white)
        if not glow: s.poly(X([(2.75, open * .8), (3.75, open * .8), (3.8, 0), (3.3, -.42), (2.75, -.1)]), iris); s.poly(X([(3.05, open * .6), (3.5, open * .6), (3.45, -.02), (3.1, -.02)]), '#08070a'); s.poly(X([(3.0, open * .62), (3.2, open * .62), (3.18, .2), (3.0, .22)]), '#ffffff')
        s.stroke(X([(1.5, -.12), (2.4, open * .85), (3.6, open + .12), (5.0, .3)]), .42, w2=.12); s.stroke(X([(2.2, -.38), (3.2, -.55), (4.4, -.32)]), .14); return s
    def brow(s, m=1, c='#141014', y=0., w=1.0, tilt=.5):
        X = lambda pts: [(m * a, b + y + (a - 3) * tilt * .6) for a, b in pts]
        return s.poly(X([(1.0, .75), (2.6, 1.35), (4.3, 1.65), (5.6, 1.35), (4.2, 1.65 - w * .45), (2.5, 1.35 - w * .8), (1.2, .7 - w * .55)]), c)
    def nose(s, c='#2a1712', shade=None):
        if shade: s.poly([(.1, 1.2), (1.0, -1.5), (1.35, -2.9), (.1, -3.2)], shade)
        s.stroke([(-1.1, -2.75), (-.55, -3.15), (0, -3.0), (.55, -3.15), (1.1, -2.75)], .22, c); return s.stroke([(.55, .8), (.75, -.9), (1.05, -2.3)], .16, c)
    def mouth(s, c='#2a1712', y=-5.2, w=1.9, frown=.35, lip=None):
        if lip: s.poly([(-w * .75, y - .1), (0, y - .15), (w * .75, y - .1), (.7, y - .95), (-.7, y - .95)], lip)
        s.stroke([(-w, y - frown), (-.8, y + .05), (0, y - .06), (.8, y + .05), (w, y - frown)], .26, c); return s.stroke([(-.6, y - 1.2), (0, y - 1.3), (.6, y - 1.2)], .14, c)
