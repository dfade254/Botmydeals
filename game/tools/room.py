"""Take leftover wall out of the mattes. The room behind the fighter is visible in other frames, so rebuild it behind
each frame (matched by feature points) and drop whatever the matte kept that looks just like the empty room.
Only works inside hand-marked zones: CUT drops wall, ADD brings back parts the matte missed (they differ from the room).
usage: room.py <frames> <mattes> <cleaned mattes> <source,frames,...>"""
import sys, numpy as np, cv2
from concurrent.futures import ThreadPoolExecutor
up, mat, out, srcs = sys.argv[1:5]; E = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * n + 1,) * 2)
box = lambda a, b, c, d: [(a, b), (c, b), (c, d), (a, d)]
# zones in pixels of a 565-wide picture
CUT, ADD = {}, {}
for k in (29, 30, 31, 33, 36, 40, 44, 48, 52, 56): CUT[f'dash_{k:03d}'] = [[(270, 88 if k < 50 else 100), (470, 88 if k < 50 else 100), (565, 100), (565, 215), (430, 215), (270, 120)], box(190, 215, 420, 264)]
CUT.update({'dash_072': [box(125, 225, 215, 264)], 'dash_074': [[(175, 0), (240, 0), (240, 25), (195, 54), (175, 54)]], 'kick_023': [box(180, 0, 240, 14)], 'kick_030': [box(250, 250, 440, 308)], 'kick_031': [box(195, 200, 280, 264)], 'palm_067': [box(290, 232, 352, 296)], 'palm_070': [box(290, 225, 352, 296)]})
for k in (33, 34, 35, 37, 38, 44, 50, 58, 62, 64): CUT[f'kick_{k:03d}'] = [box(150 if k > 60 else 190, 0, 300, 45), [(430, 60), (520, 60), (520, 190), (400, 190), (400, 130)], [(215, 85), (330, 85), (330, 150), (215, 125)]]
for k in range(34, 62, 2): CUT[f'power_{k:03d}'] = [box(70, 105, 215, 185), box(380, 90, 470, 190)]
P1 = [(60, 15), (110, 5), (170, 42), (200, 20), (270, 40), (292, 112), (225, 112), (190, 97), (165, 114), (140, 114), (118, 87), (60, 70)]; P2 = [(70, 12), (112, 3), (155, 40), (180, 52), (228, 58), (238, 152), (203, 148), (180, 104), (168, 128), (138, 128), (120, 92), (70, 72)]
ADD.update({'palm_037': [box(60, 0, 215, 112)], 'palm_038': [[(80, 30), (115, 22), (150, 45), (190, 28), (215, 15), (255, 40), (300, 110), (250, 112), (205, 95), (170, 114), (138, 114), (122, 85), (80, 62)]], 'palm_039': [P1], 'palm_040': [P1], 'palm_044': [P2], 'palm_060': [P2], 'palm_064': [[(x + 10, y) for x, y in P2]], 'palm_067': [[(88, 8), (132, 8), (178, 50), (200, 52), (280, 58), (292, 142), (210, 157), (185, 112), (165, 117), (118, 87), (88, 62)]], 'palm_070': [[(100, 18), (152, 18), (192, 60), (205, 102), (150, 112), (100, 87)]],
  'palm_022': [[(380, 55), (500, 55), (500, 112), (400, 128), (372, 112)]], 'palm_024': [box(455, 40, 545, 105)], 'palm_034': [[(165, 42), (250, 70), (250, 147), (200, 142), (165, 92)]], 'palm_017': [box(160, 65, 240, 150)], 'palm_020': [box(185, 80, 275, 130), box(395, 80, 475, 125)], 'parry_013': [box(165, 25, 240, 80)], 'parry_017': [box(250, 0, 325, 52), box(185, 35, 235, 125)],
  'dash_031': [box(60, 72, 150, 150)], 'dash_033': [box(60, 72, 150, 150), box(335, 20, 385, 62)], 'dash_036': [box(60, 72, 150, 150)], 'kick_068': [box(98, 0, 190, 50), box(355, 38, 435, 90)]}); ADD.update({f'kick_{k:03d}': [box(412, 58, 482, 108)] for k in (33, 34, 35, 37)})
HARD = {f'dash_{k:03d}': [box(190, 264, 440, 276)] for k in (29, 30, 31, 33, 36, 40, 44, 48, 52, 56)}  # always wall, no test
HARD['dash_031'] += [box(455, 60, 482, 90)]; HARD['dash_036'] += [box(428, 66, 492, 92)]; HARD.update({'dash_072': [box(157, 259, 235, 275)], 'palm_037': [box(100, 0, 215, 14)], 'palm_067': [box(300, 240, 345, 292)], 'palm_070': [box(300, 240, 345, 292)], 'kick_031': [[(205, 205), (262, 215), (266, 258), (430, 258), (430, 290), (205, 285)]]})
def zone(n, D, H, W): z = np.zeros((H, W), np.uint8); [cv2.fillPoly(z, [np.int32(np.array(q) * W / 565)], 1) for q in D.get(n, [])]; return z > 0
def load(n):
    F = cv2.imread(f'{up}/{n}.png'); A = cv2.imread(f'{mat}/{n}.png', -1)[..., 3]; f = F.astype(int); ink = (f[..., 2] > 112) & (f[..., 2] - f[..., 0] > 45)
    free = cv2.dilate(((A > 40) | ink).astype(np.uint8), E(9)) == 0; g = cv2.createCLAHE(6, (12, 12)).apply(cv2.cvtColor(F, cv2.COLOR_BGR2GRAY)); k, d = cv2.SIFT_create(4000, contrastThreshold=.01).detectAndCompute(g, free.astype(np.uint8) * 255); return F, A, free, k, d, ink
def one(n):
    F, A, free, k, d, ink = load(n); H, W = A.shape; P = []; A = np.where(zone(n, HARD, H, W) & ~ink, 0, A).astype(np.uint8); cv2.imwrite(f'{out}/{n}.png', np.dstack([F * 0, A]))
    for s in SRC:
        if s[0] == n: continue
        m = [a for a, b in cv2.BFMatcher().knnMatch(s[5], d, k=2) if a.distance < .75 * b.distance]
        if len(m) < 40: continue
        M, ok = cv2.findHomography(np.float32([s[4][a.queryIdx].pt for a in m]), np.float32([k[a.trainIdx].pt for a in m]), cv2.RANSAC, 3)
        if M is None or ok.sum() < 30: continue
        w = cv2.warpPerspective(s[1], M, (W, H)).astype(np.float32); v = cv2.warpPerspective(s[3].astype(np.uint8), M, (W, H), flags=cv2.INTER_NEAREST) > 0; w[~v] = np.nan; P.append((int(ok.sum()), w))
    P = [p[1] for p in sorted(P, key=lambda p: -p[0])[:7]]
    if not P: return f'{n}: room not matched'
    # the closest match over the candidate rooms, allowing a few pixels of parallax
    G = cv2.GaussianBlur(F.astype(np.float32), (0, 0), 2.2); best = np.full((H, W), 99, np.float32)
    for w in P:
        v = ~np.isnan(w[..., 0]); w = cv2.GaussianBlur(np.nan_to_num(w), (0, 0), 2.2)
        for dx, dy in ((0, 0), (4, 0), (-4, 0), (0, 4), (0, -4)):
            q = np.abs(G - np.roll(w, (dy, dx), (0, 1))).max(-1); q[~v] = 99; best = np.minimum(best, q)
    wall = (best < 9) & ~ink; wall = cv2.morphologyEx(wall.astype(np.uint8), cv2.MORPH_OPEN, E(4)); wall = cv2.dilate(wall, E(5)) & (best < 17) & ~ink & (A > 40) & zone(n, CUT, H, W)
    c, l, st, _ = cv2.connectedComponentsWithStats(wall.astype(np.uint8)); big = np.r_[False, st[1:, 4] > 250]; wall = big[l]; A = A.copy(); A[wall] = 0; za = zone(n, ADD, H, W)
    if za.any():
        new = za & ((best > 13) | ink); new = cv2.morphologyEx(new.astype(np.uint8), cv2.MORPH_OPEN, E(2)) | (A > 110); new = cv2.morphologyEx(new, cv2.MORPH_CLOSE, E(4)); c, l, st, _ = cv2.connectedComponentsWithStats(1 - new)
        for i in range(1, c):
            if st[i, 4] < 14000: new[l == i] = 1
        c, l, st, _ = cv2.connectedComponentsWithStats(new); new = l == 1 + st[1:, 4].argmax(); A[new & za] = 255
    r = np.zeros((H, W, 4), np.uint8); r[..., 3] = A; r[..., 2] = wall * 255; cv2.imwrite(f'{out}/{n}.png', r); return f'{n}: {len(P)} rooms, {int(wall.sum())} px removed'
SRC = [(n, *load(n)) for n in srcs.split(',')]
if __name__ == '__main__':
    with ThreadPoolExecutor(3) as ex: print(*ex.map(one, sorted({*CUT, *ADD})), sep='\n')
