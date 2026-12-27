"""Pack matted video frames into sprite atlases. Colour is stored as light to add over the scene (so the drawn lightning
really glows); a half-size mask says where the fighter is solid.   usage: flip.py <frames> <mattes> <out> <name>"""
import sys, os, json, numpy as np, cv2
from concurrent.futures import ProcessPoolExecutor
src, mat, out, name = sys.argv[1:5];  E = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * n + 1,) * 2)
# places the automatic mask loses (dark glove, fast sleeve), traced by hand: polygons in frame pixels / 1.579
FILL = {'dash_054': [[(66,135),(85,118),(115,122),(190,118),(275,105),(300,140),(270,170),(190,172),(120,170),(90,182),(68,165)], [(345,90),(420,92),(520,150),(545,185),(525,205),(400,165),(350,150)]],
  'dash_057': [[(22,140),(40,118),(72,122),(150,118),(230,105),(255,140),(235,178),(150,170),(75,172),(45,180),(26,165)], [(203,110),(210,68),(240,45),(280,55),(315,82),(338,110),(300,165),(230,165)], [(330,92),(400,92),(500,145),(530,180),(510,205),(390,165),(335,150)]],
  'dash_053': [[(132,125),(250,122),(277,159),(249,173),(132,169)]], 'dash_052': [[(185,158),(205,140),(250,138),(285,150),(285,185),(245,200),(200,196)]], 'fist_021': [[(186,140),(205,108),(245,95),(290,105),(312,135),(305,170),(265,192),(215,190)]], 'fist_020': [[(222,163),(240,135),(290,130),(312,160),(300,192),(250,198)]]}
# per fighter: frames used, where the soles end (fraction of height), which frames give the standing height, frames stored smaller
CFG = {'volt': dict(use=dict(fist='0 2 4 6 9 12 15 17 18 19 20 21 23 31 43 47 49 51 53 55 57 81 84 87 90 93', dash='12 14 16 19 20 22 23 25 26 27 29 30 32 49 50 51 52 53 54 57 75 79', gun='13 15 17 33 37 41 45 49 85 92'), sole=.959, low=.915, fade=.95, stand=('fist_000', 'fist_002', 'fist_004'), small=()),
  'titan': dict(use=dict(idle='0 16 32 48 64 80', punch='16 19 20 21 22 23 24 26 28 30 37 60 64', cannon='7 8 9 10 11 13 15 20 29 37 41 43 60 65 69', dash='12 18 20 21 22 23 24 25 27 37 46 49 51 54 58 62 64 66', slam='4 19 20 22 23 24 25 27 29 33 41 64 68', power='25 27 29 31 46 51 54 58 66 75 79 83 87'), sole=.985, low=.955, fade=.985, stand=('idle_000', 'idle_016', 'idle_032'), small=('power', 'cannon_01', 'cannon_02', 'cannon_03'))}[name]
T = {'slam_023': [[(390,480),(400,380),(440,320),(480,330),(480,480),(440,600),(405,600)]], 'slam_024': [[(375,470),(385,380),(420,330),(480,330),(480,480),(455,560),(470,640),(390,640)]], 'slam_025': [[(340,420),(360,350),(410,310),(480,330),(480,470),(455,560),(470,640),(385,660),(375,520),(342,470)]],
  'slam_033': [[(345,480),(355,390),(385,340),(410,300),(490,320),(495,420),(455,540),(480,600),(440,660),(350,640),(345,560)], [(880,330),(960,310),(1010,360),(1025,470),(1015,560),(960,590),(910,570),(895,430)]]}
T['slam_027'] = T['slam_029'] = [[(345,470),(355,390),(385,350),(410,310),(490,320),(480,480),(455,540),(480,590),(440,640),(360,620),(355,540)], T['slam_033'][1]]
if name == 'titan': FILL = {k: [[(x / 1.579, y / 1.579) for x, y in q] for q in v] for k, v in T.items()}
elif name != 'volt': FILL = {}
def one(fn):
    K = .5 if fn.startswith(CFG['small'] or '-') else .62
    F = cv2.imread(f'{src}/{fn}').astype(np.float32); A = cv2.imread(f'{mat}/{fn}', -1)[..., 3]; H, W = A.shape
    b = (A > 110).astype(np.uint8); [cv2.fillPoly(b, [np.int32(np.array(q) * 1.579)], 1) for q in FILL.get(fn[:-4], [])]; b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, E(3)); n, l, st, _ = cv2.connectedComponentsWithStats(1 - b)
    for i in range(1, n):
        if st[i, 4] < 2600: b[l == i] = 1
    b[int(H * CFG['sole']):] = 0; low = np.where(b.any(0), b.argmax(0), 0) > H * CFG['low']; b[:, low] = 0  # reflections and floor shadow
    core = cv2.morphologyEx(b, cv2.MORPH_OPEN, E(5)); n, l, st, _ = cv2.connectedComponentsWithStats(core); core = (l == 1 + st[1:, 4].argmax()).astype(np.uint8); b = b & cv2.dilate(core, E(4))
    # backdrop: smooth surface fitted to the empty area, ignoring glow
    yy, xx = np.mgrid[0:H:8, 0:W:8]; u, v = xx / W - .5, yy / H - .5; free = (cv2.dilate(b, E(14))[::8, ::8] == 0) & (yy < H * .9); P = np.stack([np.ones_like(u), u, v, u * u, v * v, u * v], -1); f = F[::8, ::8]; ok = free.copy(); lum = f.sum(-1); ok &= lum < np.percentile(lum[free], 45) + 6
    co = np.linalg.lstsq(P[ok], f[ok], rcond=None)[0]; Y, X = np.mgrid[0:H, 0:W].astype(np.float32); U, V = X / W - .5, Y / H - .5; bg = np.stack([np.ones_like(U), U, V, U * U, V * V, U * V], -1) @ co.astype(np.float32)
    warm = (F[..., 2] >= F[..., 0] * .98) & (Y > H * .84) & (F.max(-1) < 190) if name == 'titan' else None  # orange glow on that floor
    a = np.clip((cv2.GaussianBlur(b.astype(np.float32), (0, 0), 1.5) - .4) / .35, 0, 1); glow = np.clip(F - bg - 9, 0, 255) * 1.06; ed = np.minimum.reduce([X, W - 1 - X, Y * 1.5 + 30]) / (W * .09); fade = np.clip(ed, 0, 1) ** 1.3 * np.clip((H * CFG['fade'] - Y) / (H * .05), 0, 1); near = cv2.GaussianBlur(cv2.dilate(b, E(3)).astype(np.float32), (0, 0), 3)
    grey = 1 - np.clip((glow.max(-1) - glow.min(-1)) / 26, 0, 1); glow *= (fade * (1 - grey * .9))[..., None]  # keep coloured light, drop grey floor marks
    if warm is not None: glow[warm] = 0
    if fn.startswith(('slam_019', 'slam_020', 'power_051')): top = np.clip(Y / 60, 0, 1); a = a * top; glow = glow * top[..., None]  # hands leave the picture here
    if fn.startswith('punch_02') or fn.startswith('punch_03'): top = np.where(X < 610, np.clip(Y / 120, 0, 1), 1); a = a * top; glow = glow * top[..., None]
    if fn.startswith('power_'): top = np.clip(Y / 130, 0, 1) ** 1.5; glow = glow * top[..., None]; a = a * (np.clip(Y / 60, 0, 1) if fn[6:9] in ('054', '058', '066', '075') else 1)
    C = np.where(a[..., None] > 0, F * a[..., None] + glow * (1 - a[..., None]), glow); C = cv2.resize(C, None, fx=K, fy=K, interpolation=cv2.INTER_AREA); a = cv2.resize(a, (C.shape[1], C.shape[0]), interpolation=cv2.INTER_AREA)
    if name != 'volt':  # drifting dust specks are backdrop, not light from the fighter
        n, l, st, _ = cv2.connectedComponentsWithStats((C.max(-1) > 14).astype(np.uint8)); keep = st[:, 4] > 70; C *= cv2.GaussianBlur(keep[l].astype(np.float32) * (l > 0), (0, 0), 1.2).clip(0, 1)[..., None] if keep.any() else 1; C = np.where(C.max(-1, keepdims=True) < 5, 0, C)
    on = (a > .05) | (C.max(-1) > 16); on = cv2.morphologyEx(on.astype(np.uint8), cv2.MORPH_OPEN, E(1)); y, x = np.where(on); y0, y1, x0, x1 = max(0, y.min() - 4), min(C.shape[0], y.max() + 5), max(0, x.min() - 4), min(C.shape[1], x.max() + 5)
    ys, xs = np.where(a > .5); h0, h1 = ys.min(), ys.max(); band = (ys > h0 + .42 * (h1 - h0)) & (ys < h0 + .6 * (h1 - h0)); return fn[:-4], C[y0:y1, x0:x1], a[y0:y1, x0:x1], [int(x0), int(y0)], float(np.median(xs[band])), int(h1), int(h1 - h0), .62 / K
if __name__ == '__main__':
    fs = [f'{k}_{int(i):03d}.png' for k, v in CFG['use'].items() for i in v.split()]
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(one, fs))
    ground = {}
    for r in R: ground.setdefault(r[0].split('_')[0], []).append(r[5] * r[7])
    ground = {k: float(np.percentile(v, 70)) for k, v in ground.items()}; S = 2048; sheets = []; meta = {}
    for r in sorted(R, key=lambda r: -r[1].shape[0]):
        h, w = r[1].shape[0] + 4, r[1].shape[1] + 4; h += h % 2; w += w % 2; spot = None
        for i, sh in enumerate(sheets):
            for row in sh['rows']:
                if row[2] + w <= S and h <= row[1]: spot = (i, row); break
            if not spot and sh['y'] + h <= S: row = [sh['y'], h, 0]; sh['rows'].append(row); sh['y'] += h; spot = (i, row)
            if spot: break
        if not spot: sheets.append(dict(c=np.zeros((S, S, 3), np.float32), a=np.zeros((S, S), np.float32), rows=[[0, h, 0]], y=h)); spot = (len(sheets) - 1, sheets[-1]['rows'][0])
        i, row = spot; x, y = row[2], row[0]; row[2] += w; hh, ww = r[2].shape; sheets[i]['c'][y:y + hh, x:x + ww] = r[1]; sheets[i]['a'][y:y + hh, x:x + ww] = r[2]; g = ground[r[0].split('_')[0]]; meta[r[0]] = [i, x, y, ww, hh, round((r[3][0] - r[4]) * r[7], 1), round(r[3][1] * r[7] - g, 1), round(r[7], 3)]
    hs = []
    for i, s in enumerate(sheets):
        h = min(S, (s['y'] + 7) // 8 * 8); hs.append(h); c, a = s['c'][:h], s['a'][:h]
        cv2.imwrite(f'{out}/{name}{i}.webp', np.clip(c, 0, 255).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, 88]); cv2.imwrite(f'{out}/{name}{i}_m.webp', cv2.resize((a * 255).astype(np.uint8), (S // 2, h // 2), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_WEBP_QUALITY, 92])
    json.dump(dict(size=S, heights=hs, sheets=len(sheets), stand=int(np.median([r[6] * r[7] for r in R if r[0] in CFG['stand']])), frames=meta), open(f'{out}/{name}.json', 'w'), separators=(',', ':')); print(len(R), 'frames', len(sheets), 'sheets', hs, ground)
