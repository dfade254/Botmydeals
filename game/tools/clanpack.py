"""Cut the redrawn enemy sheets into sprites and pack them. Poses that were not redrawn borrow the nearest one that was.
usage: clanpack.py <gen dir> <out dir> <names...>   needs src/<name>.json, src/<name>N_m.png, out/<name>N.png"""
import sys, json, os, numpy as np, cv2
gen, out = sys.argv[1:3]; S = 2048; E = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * n + 1,) * 2); base = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../assets/flip/')
def matte(F, M):  # the paper is one flat grey; whatever differs from it, is joined to the figure, and lies near the pose, is figure
    H, W = M.shape; far = cv2.dilate((M > 60).astype(np.uint8), E(16)) == 0; bg = np.median(F[far], 0) if far.any() else np.array([158.] * 3); d = np.abs(F - bg).max(-1); d = cv2.GaussianBlur(d, (0, 0), .6)
    hard = (d > 30).astype(np.uint8); near = cv2.dilate((M > 100).astype(np.uint8), E(13)); hard &= near; hard |= cv2.erode((M > 200).astype(np.uint8), E(6)); hard = cv2.morphologyEx(hard, cv2.MORPH_OPEN, E(1)); n, l, st, _ = cv2.connectedComponentsWithStats(hard)
    if n < 2: return hard.astype(np.float32)
    top = 1 + st[1:, 4].argmax(); body = (l == top).astype(np.uint8); body |= ((st[l, 4] > 350) & (l > 0) & (cv2.dilate(body, E(7)) > 0)).astype(np.uint8); n, l, st, _ = cv2.connectedComponentsWithStats(1 - body)
    for i in range(1, n):
        if st[i, 4] < 60: body[l == i] = 1
    a = cv2.GaussianBlur(body.astype(np.float32), (0, 0), .9); return np.clip((a - .42) / .4, 0, 1)
sys.path.insert(0, gen); import heads  # each head is drawn once, large, and laid over every pose
for n in sys.argv[3:]:
    I = json.load(open(f'{gen}/src/{n}.json')); B = json.load(open(f'{base}{I["base"]}.json')); R = []; sheets = {}
    for q in I['frames']:
        s = q['s']
        if s not in sheets: sheets[s] = (cv2.imread(f'{gen}/out/{n}{s}.png').astype(np.float32), cv2.imread(f'{gen}/src/{n}{s}_m.png', 0))
        cx, cy = (q['c'] % 3) * 416, (q['c'] // 3) * 416; F = sheets[s][0][cy:cy + 416, cx:cx + 416]; a = matte(F, sheets[s][1][cy:cy + 416, cx:cx + 416]); inn = cv2.GaussianBlur((cv2.erode((a > .9).astype(np.uint8), E(2)) > 0).astype(np.float32), (0, 0), .8)[..., None]; ink = cv2.erode(F, E(3)); F = F * inn + np.minimum(F, ink * 1.1) * (1 - inn)  # no paper colour left on the outline
        F, a = heads.paste(F, a, n, q['hx'] * q['f'] + q['x'] - cx, q['hy'] * q['f'] + q['y'] - cy, q['f']); ys, xs = np.where(a > .1); x0, x1, y0, y1 = max(0, xs.min() - 2), min(416, xs.max() + 3), max(0, ys.min() - 2), min(416, ys.max() + 3)
        _, _, _, _, _, ox, oy, z = B['frames'][q['k']]; k = z / q['f']; R.append((q['k'], (F * a[..., None])[y0:y1, x0:x1], a[y0:y1, x0:x1], ox + (cx + x0 - q['x']) * k, oy + (cy + y0 - q['y']) * k, k))
    packs = []; meta = {}
    for r in sorted(R, key=lambda r: -r[1].shape[0]):
        h, w = r[1].shape[0] + 4, r[1].shape[1] + 4; h += h % 2; w += w % 2; spot = None
        for i, sh in enumerate(packs):
            for row in sh:
                if row[2] + w <= S and h <= row[1]: spot = (i, row); break
            if spot: break
            y = sum(q[1] for q in sh)
            if y + h <= S: sh.append([y, h, 0]); spot = (i, sh[-1]); break
        if not spot: packs.append([[0, h, 0]]); spot = (len(packs) - 1, packs[-1][0])
        i, row = spot; meta[r[0]] = (i, row[2], row[0], r); row[2] += w
    Hs = [sum(q[1] for q in sh) for sh in packs]; im = [np.zeros((h, S, 3), np.uint8) for h in Hs]; mk = [np.zeros((h, S), np.float32) for h in Hs]; J = {}
    for k, (i, x, y, r) in meta.items(): h, w = r[2].shape; im[i][y + 1:y + 1 + h, x + 1:x + 1 + w] = r[1].clip(0, 255); mk[i][y + 1:y + 1 + h, x + 1:x + 1 + w] = r[2]; J[k] = [i, x + 1, y + 1, w, h, round(r[3], 1), round(r[4], 1), round(r[5], 4)]
    ALIAS = {'chain': {i: 60 for i in range(13, 34)}, 'cleave': {}, 'slam': {19: 4, 20: 4, 22: 64, 23: 64, 24: 64, 25: 64, 27: 64, 29: 64, 33: 64, 41: 64}, 'cannon': {7: 8, 9: 43, 10: 43, 11: 43}}
    num = lambda k: int(k[-3:]); clip = lambda k: k[:-4]
    for k in B['frames']:
        if k in J: continue
        own = [q for q in J if clip(q) == clip(k)]; want = ALIAS.get(clip(k), {}).get(num(k), num(k)); J[k] = J[min(own, key=lambda q: abs(num(q) - want))]
    for i in range(len(packs)): cv2.imwrite(f'{out}/{n}{i}.webp', im[i], [cv2.IMWRITE_WEBP_QUALITY, 86]); cv2.imwrite(f'{out}/{n}{i}_m.webp', cv2.resize((mk[i] * 255).astype(np.uint8), (S // 2, Hs[i] // 2), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_WEBP_QUALITY, 88])
    json.dump(dict(size=S, heights=Hs, sheets=len(packs), stand=B['stand'], frames=J), open(f'{out}/{n}.json', 'w'), separators=(',', ':')); print(n, len(R), 'poses', len(packs), 'sheets', Hs)
