"""Cut a fighter out of clips shot by a locked camera: subtract pictures of the empty street, so edges, smoke, speed lines and muzzle
flashes keep their own colour. The street is one rebuilt picture (plate.png) plus views of it from the same clip (s/<clip>_NNN.png, rough
mask in alpha), because each clip redraws what he uncovers. The rough mask decides only where he and the street are both nearly black."""
import numpy as np, cv2, glob, os
from functools import lru_cache
E = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * n + 1,) * 2)
LIT = dict(whip=(35, 49), signal=(25, 84), point=(33, 41), stomp=(26, 54), dash=(14, 40))  # frames with drawn effects around him
LEAF = [(430, 0), (640, 0), (640, 110), (560, 175), (430, 130)]  # black leaves above his shoulder
# polygons in frame pixels: ADD he covers this, CUT he does not
ARM = [(850, 282), (880, 290), (892, 296), (890, 318), (850, 312)]
ADD = {'whip_029': [[(492, 88), (512, 52), (528, 24), (538, 26), (540, 36), (522, 72), (508, 98), (498, 108)]], 'whip_034': [[(600, 80), (610, 62), (640, 58), (690, 64), (730, 68), (772, 76), (778, 84), (770, 94), (720, 90), (690, 88), (672, 98), (650, 102), (630, 112), (612, 98)]], 'stomp_025': [[(905, 282), (925, 275), (960, 274), (985, 282), (1000, 300), (1003, 318), (998, 328), (975, 320), (930, 322), (905, 320)]], **{f'stomp_{k:03d}': [ARM] for k in range(26, 41)}}
CUT = {'dash_024': [[(820, 332), (838, 336), (862, 358), (885, 372), (892, 402), (846, 402), (832, 375), (818, 345)], [(934, 300), (944, 300), (944, 340), (936, 336)]], 'dash_014': [[(898, 376), (924, 357), (938, 333), (980, 328), (980, 440), (950, 425), (900, 402)]]}
@lru_cache(None)
def views(dir, clip):
    o = []
    for f in sorted(glob.glob(f'{dir}/s/{clip}_*.png')):
        q = cv2.imread(f, -1); m = cv2.dilate(cv2.morphologyEx((q[..., 3] > 20).astype(np.uint8), cv2.MORPH_CLOSE, E(12)), E(9)); o.append((int(f[-7:-4]), q[..., :3].astype(np.float32), m > 0))
    return o
def cut(dir, clip, i, F, M, sole=.968):
    """F frame, M rough mask 0..1 -> colour already multiplied by alpha, alpha, solid body"""
    H, W = M.shape; P0 = cv2.imread(f'{dir}/plate.png').astype(np.float32); V = [v for v in views(dir, clip) if v[0] != i]; C = [P0]
    for side in (sorted([v for v in V if v[0] < i], key=lambda v: -v[0]), sorted([v for v in V if v[0] > i], key=lambda v: v[0])):  # last seen before, first seen after
        p = P0.copy(); todo = np.ones((H, W), bool)
        for _, f, m in side: t = todo & ~m; p[t] = f[t]; todo &= m
        C.append(p)
    G = cv2.GaussianBlur(F, (0, 0), .8); ds = np.stack([np.abs(G - cv2.GaussianBlur(p, (0, 0), .8)).max(-1) for p in C]); wide = np.stack([cv2.blur(x, (5, 5)) for x in ds]); k = wide.argmin(0); d = np.take_along_axis(ds, k[None], 0)[0]; P = np.take_along_axis(np.stack(C), k[None, ..., None], 0)[0]
    on = (M > .3); b = (d > 22) | ((d > 13) & on); dim = cv2.blur(P.max(-1), (5, 5)) < 78; leaf = cv2.fillPoly(np.zeros((H, W), np.uint8), [np.int32(LEAF)], 1) > 0; b |= (((M > .5) & dim) | (M > .93)) & ~leaf
    lit = LIT.get(clip, (1, 0)); lit = lit[0] <= i <= lit[1]; near = cv2.dilate(on.astype(np.uint8), E(12)) > 0; b &= near | lit; poly = lambda D: cv2.fillPoly(np.zeros((H, W), np.uint8), [np.int32(q) for q in D.get(f'{clip}_{i:03d}', [])] or [np.zeros((3, 2), np.int32) - 9], 1) > 0; b = (b | poly(ADD)) & ~poly(CUT)
    f3 = cv2.GaussianBlur(F, (0, 0), 1.5); sky = np.median(P0[60:200, 640:900].reshape(-1, 3), 0); flat = (np.abs(f3 - sky).max(-1) < 17) & (np.abs(F - f3).max(-1) < 9) & (M < .7) & (np.mgrid[0:H, 0:W][0] < H * .72) & (np.mgrid[0:H, 0:W][1] < (930 if clip == 'dash' else 850)); flat = cv2.morphologyEx(flat.astype(np.uint8), cv2.MORPH_OPEN, E(3)); b &= (cv2.dilate(flat, E(3)) == 0) | (np.abs(f3 - sky).max(-1) > 30)
    row = np.mgrid[0:H, 0:W][0]; hug = cv2.dilate((M > .25).astype(np.uint8), E(3)) > 0; lite = F.max(-1)  # slivers of street that cling to him
    if clip == 'dash': b &= hug | (cv2.GaussianBlur(F, (0, 0), .8).max(-1) < 66) | ((row < 410) & (np.mgrid[0:H, 0:W][1] > (770 if i < 25 else 840)) & (i < 26) & ((i < 25) | (row > 285)))  # speed lines are black
    elif clip == 'signal' and i < 50: b &= hug | ((lite > 185) & (F[..., 2] > F[..., 0] + 40)) | (row < 135)
    elif clip == 'stomp': b &= hug | (row < (420 if i < 44 else 330)) | (row > 540) | ((row > 440) & (np.mgrid[0:H, 0:W][1] < 420))
    else: b &= hug | (row < 330)
    b[int(H * sole):] = False; b = cv2.morphologyEx(b.astype(np.uint8), cv2.MORPH_CLOSE, E(2)); n, l, st, _ = cv2.connectedComponentsWithStats(1 - b); keep = np.bincount(l.ravel(), (M > .5).ravel(), n) / np.maximum(st[:, 4], 1); fill = (st[:, 4] < 160) | ((st[:, 4] < 5000) & (keep > .6)); fill[0] = False; b[fill[l]] = 1
    th = cv2.morphologyEx(b, cv2.MORPH_OPEN, E(2)) if not lit else b; b = b & cv2.dilate(th, E(2)); n, l, st, _ = cv2.connectedComponentsWithStats(b); big = 1 + st[1:, 4].argmax(); ok = st[:, 4] > (40 if lit else 9e9); ok[big] = True
    if clip in ('signal', 'point'):  # loose scraps out there are sparks and shells: bright, unlike shifted leaves
        glow = np.bincount(l.ravel(), ((F.max(-1) > 185) & (F[..., 2] > F[..., 0] + 40)).ravel(), n) / np.maximum(st[:, 4], 1); ok &= (glow > .12) | (np.arange(n) == big)
    ok[0] = False; b = ok[l].astype(np.uint8)
    if clip == 'signal' and lit: yy, xx = np.mgrid[0:H, 0:W]; b[((xx - 980) ** 2 + (yy - 213) ** 2 < 70 ** 2) & (cv2.blur(F, (5, 5)).max(-1) < 215) & (cv2.blur(F, (5, 5)).max(-1) < cv2.blur(P0, (5, 5)).max(-1) + 12)] = 0  # the street lamp dims behind the flashes
    b[poly(CUT)] = 0
    lo = np.where(F < P, (P - F) / np.maximum(P, 1), (F - P) / np.maximum(255 - P, 1)).max(-1)  # least alpha that explains the pixel
    core = cv2.erode(b, E(1)) > 0; a = np.maximum(core, np.clip(np.maximum(lo * 1.5, (d - 12) / 24), 0, 1) * b).astype(np.float32); a = np.where(core, 1, cv2.GaussianBlur(a, (0, 0), .7) * cv2.dilate(b, E(1))); a = np.where(a < .04, 0, a)
    return np.clip(F - (1 - a[..., None]) * P, 0, 255) * (a > 0)[..., None], a, b
