"""Turn the cut-out art into jointed puppets: layers, hidden-area fill, skin weights, atlas.
usage: rig2d.py <cut dir> <out dir> [names]     All coordinates are pixels in the original pictures."""
import sys, json, numpy as np, cv2
P = lambda s: np.array([tuple(map(int, t.split(','))) for t in s.split()], np.int32)
# f: which way the fighter faces in the picture. J: joints. A = weapon/lead arm, B = other arm, F/K = legs.
# layers, back to front: (name, polygon, bone chain, hidden pixels to paint in behind)
R = dict(
volt=dict(f=1, hip=(580, 660), neck=(560, 262), top=(590, 25), A=[(700, 425), (770, 520), (785, 300), (770, 25)], B=[(425, 330), (345, 555), (285, 440), (310, 262)], F=[(640, 700), (695, 1020), (650, 1270), (760, 1440)], K=[(480, 700), (385, 990), (255, 1240), (230, 1480)],
  A_="672,400 700,378 690,345 662,300 662,180 720,0 880,0 880,560 740,560 690,518 664,482", B_="190,225 345,230 385,300 430,290 468,390 440,440 402,520 372,590 340,625 190,625", F_="590,690 690,610 780,640 790,1000 850,1536 520,1536 520,1000 552,850", K_="340,590 480,605 590,690 552,850 535,1000 500,1536 100,1536 100,1000 250,900", order='A body K F B', body="395,300 470,300 470,520 420,590 385,520 380,400"),
titan=dict(f=1, hip=(540, 650), neck=(530, 200), top=(515, 12), A=[(680, 290), (695, 480), (765, 680), (750, 785)], B=[(335, 290), (300, 460), (255, 665), (265, 780)], F=[(610, 700), (660, 1010), (660, 1290), (770, 1460)], K=[(465, 700), (355, 1010), (285, 1280), (250, 1470)],
  A_="628,215 760,225 870,400 870,810 690,810 690,620 640,520 648,400 650,340 628,280", B_="200,180 330,195 392,230 398,300 372,350 360,420 335,500 332,800 120,800 120,380", F_="532,600 640,590 760,800 860,1536 540,1536 525,900 528,760", K_="400,590 532,600 528,760 500,900 450,1536 100,1536 200,900 270,790", order='A body K F B', body="395,230 400,470 372,420 372,350"),
saffron=dict(f=-1, hip=(600, 640), neck=(722, 330), top=(800, 195), A=[(600, 330), (575, 130), (480, 110), (400, 260)], B=[(735, 450), (800, 545), (850, 460), (885, 325)], F=[(520, 520), (400, 640), (330, 930), (390, 1190)], K=[(700, 660), (860, 780), (850, 1030), (950, 1170)],
  A_="290,20 600,20 610,110 652,180 690,240 640,300 560,332 500,310 420,370 370,310 290,310", B_="775,482 812,440 815,300 960,300 960,625 800,602 725,592 728,530", F_="425,430 545,455 512,700 503,970 480,1230 180,1230 140,800 290,590", K_="745,650 830,640 1000,840 960,850 945,1000 1000,1200 740,1200 735,1000 790,880 752,760", order='K body F B A', body="560,300 690,240 640,340 540,420", cloth=[((660, 620), (985, 850), "635,600 720,600 1010,840 1000,870 820,840 700,770"), ((640, 760), (670, 1080), "540,760 720,760 715,1090 590,1070")]),
mortis=dict(f=-1, hip=(480, 540), neck=(490, 190), top=(460, 10), A=[(385, 380), (310, 555), (225, 590), (85, 600)], B=[(620, 220), (725, 400), (805, 225), (830, 45)], F=[(445, 860), (430, 1010), (455, 1190), (400, 1330)], K=[(600, 640), (780, 880), (800, 1100), (885, 1320)],
  A_="372,395 388,480 335,662 60,662 60,500 230,500 330,440", B_="650,160 700,60 920,30 900,180 870,360 840,425 725,452 658,412 622,330 622,200", F_="380,905 512,905 545,1000 565,1120 510,1195 560,1360 300,1360 395,1200 385,1135 340,1080 306,1000 306,890", K_="520,520 640,600 740,700 810,830 885,1080 1000,1360 770,1360 780,1200 730,1060 640,965 545,900 520,800", order='body K F A B', body="372,395 420,395 400,640 335,660", cloth=[((700, 600), (1070, 780), "700,560 1080,490 1080,930 960,1110 830,900 760,720"), ((340, 680), (215, 1240), "280,660 355,640 305,1000 255,1270 150,1270 150,1000"), ((430, 500), (240, 840), "395,560 440,560 330,770 215,870 205,820 330,700")]),
slain=dict(f=-1, hip=(560, 580), neck=(545, 215), top=(490, 65), A=[(440, 320), (398, 480), (372, 635), (330, 790)], B=[(660, 250), (715, 460), (640, 480), (610, 480)], F=[(500, 760), (510, 960), (510, 1120), (380, 1240)], K=[(680, 760), (700, 960), (715, 1110), (710, 1255)],
  A_="425,275 468,300 482,420 462,520 425,612 405,700 382,765 335,830 290,800 300,560 380,390", F_="436,950 610,985 640,1100 640,1270 325,1270 325,1190 430,1090", K_="612,990 690,960 745,930 800,1070 800,1270 645,1270 640,1100", up=130, order='F K body A', body="440,290 500,300 500,520 440,625 398,612 385,560 420,360", cloth=[((420, 600), (365, 1050), "385,600 440,600 440,960 355,1070 350,900"), ((680, 620), (720, 940), "500,640 740,640 790,930 740,950 560,1020 500,990")]),
zombi=dict(f=1, hip=(550, 610), neck=(560, 262), top=(570, 85), A=[(410, 345), (378, 520), (345, 720), (300, 1190)], B=[(672, 345), (720, 520), (738, 650), (735, 760)], F=[(612, 650), (615, 920), (590, 1170), (610, 1325)], K=[(475, 650), (465, 930), (482, 1130), (485, 1262)],
  A_="380,285 422,300 430,440 402,540 404,640 368,680 366,760 362,900 348,1060 320,1205 270,1205 270,700 330,520 350,370", B_="645,280 700,300 800,600 800,790 718,790 716,700 702,640 692,560 655,480 645,400", F_="545,600 700,560 720,860 700,1340 535,1340 538,900", K_="405,600 545,600 538,900 530,1290 400,1290 400,860 365,820 368,680", order='B body K F A', body="400,300 440,300 440,540 404,600"),
blackout=dict(f=-1, hip=(565, 620), neck=(592, 418), top=(590, 325), A=[(482, 430), (462, 320), (465, 205), (492, 112)], B=[(672, 480), (702, 640), (705, 700), (700, 752)], F=[(490, 650), (390, 850), (330, 1120), (240, 1290)], K=[(630, 650), (640, 900), (665, 1130), (790, 1270)],
  A_="415,95 525,95 518,210 502,330 540,382 500,440 455,440 422,380", B_="672,500 690,500 745,660 735,765 686,765 692,700 694,640", F_="430,590 560,640 552,790 520,880 450,1100 390,1330 130,1330 250,1000 390,740", K_="560,640 700,650 740,1000 900,1330 590,1330 560,1000 552,790", order='B body K F A', body="455,430 545,385 540,440"),
hellchain=dict(f=-1, hip=(570, 600), neck=(540, 255), top=(520, 45), A=[(425, 340), (355, 560), (320, 700), (60, 1040)], B=[(740, 260), (835, 440), (790, 520), (770, 645)], F=[(490, 640), (450, 880), (430, 1080), (300, 1225)], K=[(660, 640), (725, 900), (725, 1070), (780, 1335)],
  A_="405,305 462,325 476,420 448,540 408,640 384,690 372,740 352,790 335,890 270,930 200,1012 30,1070 30,900 230,780 240,680 260,560 330,460", B_="742,165 800,235 875,370 890,430 868,500 828,530 806,645 740,650 708,540 730,470 700,430 700,300", F_="385,650 480,590 580,640 545,800 510,900 490,1060 480,1250 230,1250 360,1070 378,900 380,800", K_="580,640 720,570 830,850 860,1345 660,1345 640,960 600,870 545,800", order='body K F A B', body="405,300 490,320 490,560 430,640 392,640", cloth=[((850, 600), (1050, 980), "800,560 1000,560 1080,1020 980,960 850,900 780,700"), ((390, 660), (350, 1055), "375,680 408,690 408,1070 312,1070 312,800")]))
BO = 'hip spine head A1 A2 A3 B1 B2 B3 F1 F2 F3 K1 K2 K3 C0 C1 C2'.split(); ix = {b: i for i, b in enumerate(BO)}
ss = lambda x: (lambda t: t * t * (3 - 2 * t))(np.clip(x, 0, 1))
E = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * n + 1,) * 2)
def poly(s, shape): m = np.zeros(shape, np.uint8); cv2.fillPoly(m, [P(s)], 1); return m
def paint(img, a, need):
    """extend the drawing into `need` by growing neighbouring colour, then smoothing"""
    src = (a > 200) & (cv2.erode((a > 200).astype(np.uint8), E(2)) > 0); y, x = np.where(need | False); 
    if not len(y): return img
    p = 60; y0, y1, x0, x1 = max(0, y.min() - p), y.max() + p, max(0, x.min() - p), x.max() + p; sl = np.s_[y0:y1, x0:x1]; hole = (~src[sl]).astype(np.uint8); _, lab = cv2.distanceTransformWithLabels(hole, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); yx = np.argwhere(hole == 0); idx = np.zeros(lab.max() + 1, int); idx[lab[hole == 0]] = np.arange(len(yx)); n = yx[idx[lab]]; o = img.copy(); f = img[sl][n[..., 0], n[..., 1]]; f = cv2.medianBlur(f, 9); m = need[sl]; q = o[sl]; q[m] = f[m]; o[sl] = q; return o
def build(k, src, out):
    d = R[k]; im = cv2.imread(f'{src}/{k}.png', cv2.IMREAD_UNCHANGED); H, W = im.shape[:2]; rgb, al = im[..., :3].copy(), im[..., 3].copy(); YY, XX = np.mgrid[0:H, 0:W]; solid = al > 0
    own = {}; taken = np.zeros((H, W), bool)
    for n in 'ABFK':
        if n + '_' in d:
            m = (poly(d[n + '_'], (H, W)) > 0) & solid & ~taken; c, lb, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8)); big = st[1:, 4].max()
            m = np.isin(lb, [i for i in range(1, c) if st[i, 4] > .05 * big]); own[n] = m; taken |= m  # scraps stay with the body
    disc = lambda p, r: (XX - p[0]) ** 2 + (YY - p[1]) ** 2 < r * r; L = {}
    behind_legs = d['order'].split().index('body') < d['order'].split().index('F') or 'F' not in d['order']
    body = solid & ~taken; keep = np.zeros((H, W), bool)
    for n in 'AB':
        if n in own: keep |= own[n] & disc(d[n][0], 62)
    if behind_legs:
        for n in 'FK': keep |= own[n] & (disc(d[n][0], 120) | disc(d['hip'], 130))
    hole = (poly(d['body'], (H, W)) > 0) & ~body & ~keep; clean = np.where(body | keep, al, 0).astype(np.uint8); rgbB = paint(rgb, clean, hole | (body & (al < 200))); aB = np.where(hole, 255, clean).astype(np.uint8); c_, lb, st, _ = cv2.connectedComponentsWithStats((aB > 0).astype(np.uint8)); aB[np.isin(lb, [i for i in range(1, c_) if st[i, 4] < (14000 if k == 'hellchain' else 2500)])] = 0; L['body'] = (rgbB, aB)
    for n in own:
        m = own[n]; a = np.where(m, al, 0).astype(np.uint8); c = rgb
        grow = (cv2.dilate(m.astype(np.uint8), E(5)) > 0) & solid & ~m & ~taken  # overlap so no hairline shows at the cut
        if n in 'AB': grow &= disc(d[n][0], 95)
        a = np.where(grow, al, a).astype(np.uint8)
        if n in 'FK' and d.get('up'):
            ys = np.where(m.any(0), m.argmax(0), 0); up = np.zeros((H, W), bool)
            for x in np.where(m.any(0))[0]:
                if ys[x] < d[n][1][1] + 110: up[max(0, ys[x] - d['up']):ys[x] + 6, x] = True
            up &= np.abs(XX - d[n][1][0]) < 95; up &= ~m; c = paint(rgb, a, up); a = np.where(up, 255, a).astype(np.uint8)
        L[n] = (c, a)
    J = {n: [np.array(q, float) for q in d[n]] for n in 'ABFK'}; hip, neck = np.array(d['hip'], float), np.array(d['neck'], float); cl = d.get('cloth', []); soft = [cv2.GaussianBlur(poly(c[2], (H, W)).astype(np.float32), (0, 0), 14) for c in cl]
    def weights(name, p):
        w = np.zeros(len(BO)); u = lambda a, b: (b - a) / (np.linalg.norm(b - a) + 1e-6)
        if name == 'body':
            s = ss((np.dot(p - (hip * .72 + neck * .28), u(hip, neck)) + 85) / 170); h = ss((np.dot(p - neck, u(neck, np.array(d['top'], float))) + 16) / 34) if np.linalg.norm(p - neck) < 330 else 0; h *= p[1] < neck[1] + 60; w[1], w[0] = s * (1 - h), 1 - s; w[2] = s * h
            for i, c in enumerate(cl):
                a, b = np.array(c[0], float), np.array(c[1], float); t = np.dot(p - a, u(a, b)) / np.linalg.norm(b - a); v = float(soft[i][min(H - 1, int(p[1])), min(W - 1, int(p[0]))] if 0 <= p[0] and 0 <= p[1] else 0) * ss((t - .02) / .75); w *= 1 - v; w[ix['C%d' % i]] += v
            return w
        j = J[name]; base = ix[name + '1']; par = 1 if name in 'AB' else 0; rad = [70 if name in 'FK' else 46, 46 if name in 'FK' else 38, 30]
        if d.get('up') and name in 'FK': rad[0] = 30
        c = np.zeros(4); c[0] = 1; fold = np.dot(u(j[0], j[1]), u(j[1], j[2])) < 0
        sd = lambda a, b: np.linalg.norm(p - (a + (b - a) * np.clip(np.dot(p - a, b - a) / np.dot(b - a, b - a), 0, 1.0))); e = sd(j[0], j[1]) - min(sd(j[1], j[2]), sd(j[2], j[3]))
        for i in range(3):  # each joint hands over smoothly from one bone to the next
            din = u(j[i - 1], j[i]) if i else u(j[0], j[1]); dr = din + u(j[i], j[i + 1]); dr = dr / (np.linalg.norm(dr) + 1e-6) if np.linalg.norm(dr) > .3 else u(j[i], j[i + 1]); r = min(rad[i], .45 * np.linalg.norm(j[i + 1] - j[i]) + 8); t = ss((np.dot(p - j[i], dr) + r) / (2 * r))
            if i and np.linalg.norm(p - j[i]) > 2.2 * np.linalg.norm(j[i + 1] - j[i]) + 60: t = 0 if np.dot(p - j[i], dr) < 0 else t
            if fold and i == 0: t = max(t, ss((e + 6) / 50))
            if fold and i == 1:  # folded arm: whichever bone is nearer owns the point
                t = ss((e + 34) / 68)
            mv = c[i] * t; c[i] -= mv; c[i + 1] += mv
        w[par] = c[0]; w[base:base + 3] = c[1:]; return w
    order = [n for n in d['order'].split() if n in L]; crops = []
    for n in order:
        a = L[n][1]; y, x = np.where(a > 0); crops.append((n, max(0, x.min() - 3), max(0, y.min() - 3), min(W, x.max() + 4), min(H, y.max() + 4)))
    AW = 2048; X = Y = row = 0; pos = {}
    for n, x0, y0, x1, y1 in sorted(crops, key=lambda c: c[2] - c[4]):
        w, h = x1 - x0 + 4, y1 - y0 + 4
        if X + w > AW: X, Y, row = 0, Y + row, 0
        pos[n] = (X, Y); X += w; row = max(row, h)
    AH = Y + row; at = np.zeros((AH, AW, 4), np.uint8); lay = []; G = 26
    for n, x0, y0, x1, y1 in crops:
        c, a = L[n]; X, Y = pos[n]; block = np.dstack([c[y0:y1, x0:x1], a[y0:y1, x0:x1]]); at[Y:Y + y1 - y0, X:X + x1 - x0] = block
        nx, ny = int(np.ceil((x1 - x0) / G)), int(np.ceil((y1 - y0) / G)); vid, V, U, W4, T = {}, [], [], [], []
        def v(i, j):
            if (i, j) not in vid: p = np.array([min(x0 + i * G, x1), min(y0 + j * G, y1)], float); vid[i, j] = len(V); V.append([int(p[0]), int(p[1])]); U.append([int(X + p[0] - x0), int(Y + p[1] - y0)]); w = weights(n, p); o = np.argsort(-w)[:4]; q = w[o] / w[o].sum(); W4.append([int(z) for z in o] + [round(float(z), 3) for z in q])
            return vid[i, j]
        for j in range(ny):
            for i in range(nx):
                if not a[y0 + j * G:y0 + j * G + G, x0 + i * G:x0 + i * G + G].any(): continue
                q = [v(i, j), v(i + 1, j), v(i, j + 1), v(i + 1, j + 1)]; sets = [q]
                if n in 'AB' and np.dot(J[n][1] - J[n][0], J[n][2] - J[n][1]) < 0 and np.hypot(x0 + i * G + 13 - J[n][1][0], y0 + j * G + 13 - J[n][1][1]) > 85:
                    # folded arm: where forearm and upper arm merely touch in the picture, let them part cleanly
                    b1 = ix[n + '1']; fw = [sum(W4[z][c + 4] for c in range(4) if W4[z][c] in (b1 + 1, b1 + 2)) for z in q]
                    if max(fw) - min(fw) > .2:
                        sets = []
                        for pick in [int(np.argmax(fw)) if np.mean(fw) > .5 else int(np.argmin(fw))]:
                            r = []
                            for z in q: r.append(len(V)); V.append(V[z]); U.append(U[z]); W4.append(W4[q[pick]])
                            sets.append(r)
                for q in sets: T += [q[0], q[2], q[1], q[1], q[2], q[3]]
        lay.append(dict(n=n, v=V, u=U, w=W4, t=T))
    cv2.imwrite(f'{out}/{k}.webp', at, [cv2.IMWRITE_WEBP_QUALITY, 93]); foot = max(np.where(al.any(1))[0])
    json.dump(dict(size=[AW, AH], f=d['f'], hip=d['hip'], neck=d['neck'], top=d['top'], A=d['A'], B=d['B'], F=d['F'], K=d['K'], C=[[c[0], c[1]] for c in cl], foot=int(foot), h=int(foot - np.where(al.any(1))[0].min()), layers=lay), open(f'{out}/{k}.json', 'w'), separators=(',', ':'), default=lambda o: o.item()); print(k, (AW, AH), sum(len(l['v']) for l in lay), 'verts')
if __name__ == '__main__':
    for k in sys.argv[3:] or R: build(k, sys.argv[1], sys.argv[2])
