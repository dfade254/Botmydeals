"""Reusable body and clothing pieces, built on sculpt.py."""
from sculpt import *
A48 = math.radians(48)
FL = np.array([[math.sin(A48), -math.cos(A48), 0], [0, 0, 1], [-math.cos(A48), -math.sin(A48), 0]], np.float32)   # u: down the arm, v: forward (thumb), w: palm
FR = FL * V(-1, 1, 1)
def loc(o, F, f): o = V(*o); return lambda P: f((P - o) @ F.T)
def arm_frame(C, S, j='hand'): return C.J[j + S], (FL if S == 'L' else FR)
def armloc(C, S, f, j='hand'): return loc(*arm_frame(C, S, j), f)
def bb(o, r): return tuple(x - r for x in o), tuple(x + r for x in o)

def torso(w=1., g=0.):
    return U(.07, ell((0, 1.385, -.012), (.172 * w + g, .15 + g, .112 + g)), ell((0, 1.15, -.004), (.138 * w + g, .17, .1 + g)), cap((-.135 * w, 1.462, -.016), (.135 * w, 1.462, -.016), .058 + g), sym(cap((.12 * w, 1.485, -.03), (.04, 1.535, -.03), .04 + g * .6)), ell((0, 1.0, -.004), (.146 + g, .1, .108 + g)))

def head(C, skin, face, jaw=1., shade=None, y=1.735, paint=None, ears=True, detail=2.4):
    f = U(.03, ell((0, 1.768, -.014), (.077, .094, .097)), ell((0, 1.712, .03), (.06 * jaw, .06, .056)), cap((-.036 * jaw, 1.668, .03), (.036 * jaw, 1.668, .03), .024), cap((-.012 * jaw, 1.645, .062), (.012 * jaw, 1.645, .062), .02))
    f = U(.018, f, sym(ell((.044, 1.712, .052), (.024, .02, .026))), cap((-.04, 1.757, .076), (.04, 1.757, .076), .014))
    f = U(.01, f, cap((0, 1.745, .088), (0, 1.706, .103), .007, .0125), sym(ell((.011, 1.703, .092), (.008, .007, .01))), cap((-.016, 1.682, .083), (.016, 1.682, .083), .007), cap((-.012, 1.671, .082), (.012, 1.671, .082), .0075))
    f = Sub(f, sym(ell((.032, 1.736, .097), (.019, .0095, .012))), .01)
    if ears: f = U(.006, f, sym(Sub(ell((.079, 1.73, -.006), (.012, .031, .02), (0, 18, 0)), ell((.091, 1.732, 0), (.008, .018, .011)))))
    def p(c):
        c.base(skin); c.mix((c.y < 1.668) & (c.N[:, 1] < -.35), c.rgb * .45)
        if shade: c.mix(np.clip((.06 - c.z) * 30, 0, 1) * np.clip((1.72 - c.y) * 30, 0, 1) * .6, shade)
        c.decal(face.im, (0, y), (face.W / 100, face.H / 100), lim=.12, where=c.z > .0)
        if paint: paint(c)
    C.add('head', f, (-.12, 1.6, -.13), (.12, 1.88, .13), p, 'head', .0045, detail, ink=.35, tex=2.7)
    C.add('neck', U(.03, cap((0, 1.48, -.02), (0, 1.67, -.008), .066, .06), sym(cap((.13, 1.5, -.025), (.03, 1.6, -.03), .036, .03))), (-.2, 1.42, -.12), (.2, 1.7, .09), skin, ['chest', 'neck', 'head'], .007, .6, power=3, ink=.4)

def fist(C, col, S='LR', k=1., glove=None, claw=False, paint=None, nails=None):
    if not claw:
        fs = [box((.045, 0, 0), (.043, .04, .02), .014)]
        for i, v in enumerate((-.031, -.0105, .0105, .031)):
            r = .0118 if i else .0105; fs.append(chain([(.082, v, -.006), (.1, v, .018), (.078, v * .95, .043), (.052, v * .9, .034)], [r] * 4, .004))
        fs.append(chain([(.02, .036, .006), (.052, .052, .026), (.082, .032, .05)], [.015, .0135, .012], .006))
    else:
        fs = [box((.04, 0, 0), (.04, .037, .015), .012)]
        for i, v in enumerate((-.034, -.012, .012, .034)): fs.append(chain([(.075, v, 0), (.115, v * 1.35, -.004), (.145, v * 1.55, .014), (.168, v * 1.6, .034)], [.0105, .0095, .008, .004], .004))
        fs.append(chain([(.02, .034, .006), (.05, .066, .02), (.08, .078, .038), (.1, .078, .056)], [.014, .011, .009, .004], .005))
    g = U(.007, *fs); g2 = lambda P: g(P / k) * k
    def p(c):
        c.base(col)
        if nails: o, F = arm_frame(C, 'L'); u = (np.stack([np.abs(c.x), c.y, c.z], 1) - V(*o)) @ F.T; c.mix(u[:, 0] > .152 * k, nails)
        if paint: paint(c)
    for s in ([S] if len(S) == 1 else ['LR']):
        q = s[0]; o, F = arm_frame(C, q); C.add('hand' + s, loc(o, F, g2), *bb([o[0] + F[0][0] * .09, o[1] + F[0][1] * .09, 0], .15 * k), p, 'hand' + q, .005 * max(1, k * .8), 1.5, mirror=len(s) == 2, ink=.7)

def sleeve(C, r=(.075, .062, .05), amp=.012, seed=1, to=1., w=0, start=0.):
    """sdf of the left sleeve; 'to' is where it stops along the forearm."""
    a, b, c = (V(*C.J[k]) for k in ('armL', 'foreL', 'handL')); e = b + (c - b) * to; a = a + (b - a) * start
    return disp(U(.03, cap(a, b, r[0], r[1]), cap(b, e, r[1], r[2])), lambda P: folds(tuple(a), tuple(b), amp, 4, seed)(P) * ((P - b) @ (b - a) < 0) + folds(tuple(b), tuple(e), amp, 4, seed + 1)(P) * ((P - b) @ (b - a) >= 0))
def sleeves(C, seeds=(1, 7), **k):
    l, r = sleeve(C, seed=seeds[0], **k), sleeve(C, seed=seeds[1], **k)
    return lambda P: np.where(P[:, 0] > 0, l(P), r(P * V(-1, 1, 1)))
ARMB = ['spine', 'chest', 'clavL', 'armL', 'foreL', 'clavR', 'armR', 'foreR']
def top(C, col, g=.02, r=(.08, .066, .052), amp=.012, hem=.97, to=.97, w=1., paint=None, opening=None, neckhole=.07, seeds=(1, 7), tamp=.01, detail=1.3, name='top', cut=None, start=0.):
    t = disp(torso(w, g), lambda P: tamp * (noise(P * V(1, 1.8, 1), 26, seeds[0], 2)) * np.clip((1.32 - P[:, 1]) * 6, .25, 1) + tamp * .8 * folds((0, 1.3, 0), (0, hem, 0), 1, 3, seeds[0])(P) * (P[:, 1] < 1.3))
    f = U(.05, t, sleeves(C, seeds, r=r, amp=amp, to=to, start=start)); f = Sub(f, lambda P: np.maximum(P[:, 1] - hem, np.abs(P[:, 0]) - .245), .012)
    f = Sub(f, cap((0, 1.5, .0), (0, 1.75, -.01), neckhole), .012)
    if opening: f = Sub(f, opening, .008)
    if cut: f = cut(f)
    C.add(name, f, (-.72, min(hem - .03, 1.04), -.24), (.72, 1.64, .26), paint or col, ARMB, .0095, detail, power=5)

def hood(C, col, up=False, inner='#050507', paint=None):
    if not up:
        f = U(.03, torus((0, 1.535, -.02), .094, .042, (1.1, 1, 1), (14, 0, 0)), ell((0, 1.49, -.115), (.11, .075, .05), (-20, 0, 0)), ell((0, 1.545, -.1), (.095, .04, .045), (15, 0, 0)))
        f = disp(f, lambda P: .008 * noise(P, 34, 3, 2)); f = Sub(f, cap((0, 1.45, .0), (0, 1.75, .02), .064), .02)
        C.add('hood', f, (-.2, 1.38, -.22), (.2, 1.63, .16), paint or col, ['chest', 'neck'], .007, 1, power=3)
    else:
        o = U(.03, ell((0, 1.765, -.03), (.115, .135, .13)), ell((0, 1.63, -.02), (.108, .11, .108)), cap((0, 1.86, -.02), (0, 1.86, -.11), .035, .03), torus((0, 1.54, -.01), .085, .034))
        o = disp(o, lambda P: .007 * noise(P, 26, 4, 2)); hole = U(.04, ell((0, 1.755, .1), (.079, .108, .09)), ell((0, 1.66, .1), (.055, .07, .09)))
        C.add('hood', Sub(o, hole, .012), (-.2, 1.45, -.24), (.2, 1.94, .19), paint or col, ['chest', 'neck', 'head', 'head'], .0065, 1.7, power=4)

def pants(C, col, r=(.105, .1, .088, .06), amp=.02, bot=.13, paint=None, n=7, seeds=(3, 11), waist=1.03, detail=1.5, low=1.4, name='pants'):
    J = C.J; h, k, a = V(*J['thighL']), V(*J['shinL']), V(*J['footL']); e = V(a[0], bot, a[2]); m = k + (e - k) * .55 + V(0, 0, -.012)
    hm = h + (k - h) * .3 + V(.006, 0, 0); leg = U(.04, cap(h + V(-.012, .01, 0), hm, r[0] * .84, r[0]), cap(hm, k, r[0], r[1]), cap(k, m, r[1], r[2]), cap(m, e, r[2], r[3]))
    fa, fb = [U(0, folds(tuple(h), tuple(k), 1, 4, s)) for s in seeds], [folds(tuple(k), tuple(e), 1, n, s + 1, .4, low, 1.5) for s in seeds]
    def f(P):
        L = P[:, 0] > 0; Q = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1); d = leg(Q); up = Q[:, 1] > k[1]
        w = np.where(up, np.where(L, fa[0](Q), fa[1](Q)) * .7, np.where(L, fb[0](Q), fb[1](Q)))
        return d - amp * w * np.clip((h[1] + .04 - Q[:, 1]) * 9, 0, 1)
    g = U(.05, f, ell((0, 1.0, -.008), (.142, .1, .11)), sym(ell((.066, .955, -.05), (.082, .09, .08)))); g = Sub(g, lambda P: waist - P[:, 1])
    C.add(name, g, (-.34, bot - .08, -.22), (.34, waist + .02, .22), paint or col, ['hips', 'thighL', 'shinL', 'footL', 'thighR', 'shinR', 'footR'], .0095, detail, power=6)

def shoes(C, upper, panel, sole, mid, lace, accent, k=1.2, high=True, paint=None):
    o = V(*C.J['footL']) * V(1, 0, 1); a = math.radians(9); c, s = math.cos(a), math.sin(a); R = np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]], np.float32)
    L = lambda f: lambda P: f(((P - o) @ R.T) / k) * k
    def plan(g):
        q = U(.03, cap((0, 0, -.055), (.004, 0, .03), .041 + g, .042 + g), cap((.004, 0, .03), (0, 0, .125), .044 + g, .05 + g), cap((0, 0, .125), (-.008, 0, .165), .05 + g, .036 + g)); return lambda P: q(P * V(1, 0, 1))
    def slab(g, y0, y1, r=.008, toe=0.):
        q = plan(g)
        def f(P):
            y = P[:, 1] - toe * np.clip(P[:, 2] - .1, 0, 1) ** 2 * 10; d, e = q(P) + r, np.abs(y - (y0 + y1) / 2) - (y1 - y0) / 2 + r
            return np.sqrt(np.maximum(d, 0) ** 2 + np.maximum(e, 0) ** 2) + np.minimum(np.maximum(d, e), 0) - r
        return f
    lo, hi = o - V(.12, 0, .14) * k, o + V(.12, .3, .26) * k
    def tread(f): return Sub(f, lambda P: np.maximum(np.abs(np.mod(P[:, 2] + .008, .03) - .015) - .004, P[:, 1] - .007), .002)
    C.add('sole', L(tread(slab(.006, 0, .02, .005, .22))), lo, hi, sole, 'footL', .0055, 1.6, True, ink=.5)
    C.add('midsole', L(U(.006, slab(.009, .017, .042, .009, .22), Int(slab(.013, .017, .056, .01), lambda P: P[:, 2] + .03))), lo, hi, mid, 'footL', .0055, 1.8, True, ink=.6)
    ht = .165 if high else .115
    up = U(.028, cap((.0, .06, -.052), (.002, .068, .06), .037, .037), cap((0, .062, .06), (-.004, .05, .152), .041, .029), cap((0, .08, -.045), (0, ht, -.028), .038, .045), cap((0, .075, .05), (0, ht - .005, -.005), .034, .036), cap((-.012, .045, .13), (.012, .045, .13), .036))
    up = Sub(Sub(up, lambda P: P[:, 1] - .036), cap((0, ht - .01, -.018), (0, ht + .1, -.03), .034, .04), .01)
    def pu(c):
        c.base(upper); q = ((np.stack([np.abs(c.x), c.y, c.z], 1) - o) @ R.T) / k; x, y, z = q.T
        toe = z - .108 + (y - .04) * .3; c.mix(np.clip(toe / .002, 0, 1) * np.clip((.075 - y) / .002, 0, 1), panel); heel = -.03 - z - (y - .05) * .25; c.mix(np.clip(heel / .002, 0, 1) * (y < .125), panel)
        sw = y - (.062 + .5 * np.clip(-z + .04, -.1, .2) * .55); side = np.abs(x) > .02
        c.mix(side * np.clip((.0135 * np.clip((z + .06) * 14, .2, 1.1) - np.abs(sw)) / .0015, 0, 1) * (z > -.055) * (z < .085), accent)
        eye = np.abs(np.abs(x) - .021) < .008; c.mix(eye * (z > .0) * (z < .1) * (y > .07), panel)
        for d in (toe, heel): c.line(np.where(y < .125, d, 1), .0016)
        c.line(np.where((z > 0) & (z < .1) & (y > .06), np.abs(x) - .03, 1), .0013); c.line(np.where(side, np.abs(sw) - .0135 * np.clip((z + .06) * 14, .2, 1.1), 1) + (z < -.055) + (z > .085), .0011)
        if high: c.band(y, .128, .148, accent); c.line(y - .127, .0014)
        if paint: paint(c, x, y, z)
    C.add('upper', L(up), lo, hi, pu, ['footL', 'shinL'], .005, 3, True, power=6, ink=.8, tex=1.5)
    C.add('tongue', L(box((0, ht - .012, .024), (.026, .06, .0085), .007, (-24, 0, 0))), lo, hi, lambda c: c.base(panel) and None or c.mix((np.abs(np.abs(c.x) - o[0]) < .016 * k) * (np.abs(c.y - (ht + .02) * k) < .01) * (c.N[:, 2] > .3), accent) and None, 'footL', .0055, .6, True, ink=.4)
    lac = []
    for i, z in enumerate((.022, .042, .062, .082, .1)): y = .127 - (z - .022) * .62; lac.append(cap((-.027, y - .012, z - .004), (0, y - .001, z + .005), .0056)); lac.append(cap((.027, y - .012, z - .004), (0, y - .001, z + .005), .0056))
    lac += [cap((0, .13, .03), (.03, .118, .055), .0038), cap((0, .13, .03), (-.03, .114, .06), .0038), cap((.03, .118, .055), (.036, .09, .06), .0034)]
    C.add('laces', L(U(.002, *lac)), lo, hi, lace, 'footL', .0042, 1.5, True, ink=.2)

def spikes(C, col, L, base=(0, 1.775, -.02), r=.03, cap_=True, paint=None, detail=2., k=.012):
    """L: (origin offset, direction, length, root radius)."""
    fs = [ell((0, 1.79, -.028), (.084, .085, .092))] if cap_ else []
    for o, d, l, q in L:
        o = V(*base) + V(*o); d = V(*d); d = d / np.linalg.norm(d); m = o + d * l * .5; e = o + d * l + V(0, .012, -.006) * l * 6; fs.append(U(.01, cap(o, m, q, q * .72), cap(m, e, q * .72, .0015)))
    f = U(k, *fs); f = Sub(f, ell((0, 1.7, .09), (.074, .075, .07)), .012) if cap_ else f
    C.add('hair', f, (-.3, 1.62, -.32), (.3, 2.12, .26), paint or col, 'head', .006, detail, ink=.5)

def coat(C, name, col, lining, y0=1.04, y1=.42, gap=22, r0=(.17, .135), r1=(.27, .27), rows=11, cols=30, waves=5, wamp=.018, nch=6, paint=None, ragged=0., parent='hips', seed=0, stiff=.45, thick=.006, phis=None, tail=0.):
    """Coat tails as a cloth sheet hung from spring bones."""
    ph = np.linspace(math.radians(gap), 2 * math.pi - math.radians(gap), cols); v = np.linspace(0, 1, rows); rng = np.random.default_rng(seed); G = np.zeros((rows, cols, 3)); jag = rng.uniform(-1, 1, cols) * ragged
    def pos(p, t):
        fl = t ** .85; w = 1 + wamp / .2 * math.sin(waves * p + seed) * t + wamp / .3 * math.sin(waves * 2.3 * p + 1.7 * seed) * t * .6; back = max(0., -math.cos(p))
        return np.array([math.sin(p) * (r0[0] + (r1[0] - r0[0]) * fl) * w, y0 + (y1 - y0 - tail * back) * t, math.cos(p) * (r0[1] + (r1[1] - r0[1]) * fl) * w - .008])
    for i, t in enumerate(v):
        for j, p in enumerate(ph): q = pos(p, t); q[1] += jag[j] * t ** 4; G[i, j] = q
    cp = np.linspace(ph[0] + .12, ph[-1] - .12, nch); bones = [parent]; ns = 3
    for k, p in enumerate(cp): bones += C.chain(f'{name}{k}_', parent, [pos(p, t) for t in (0, 1 / 3, 2 / 3, 1)], stiff)
    W = np.zeros((rows * cols, len(bones)), np.float32)
    for i, t in enumerate(v):
        seg = np.array([max(0, 1 - abs(t * ns - (s + .5))) for s in range(ns)]); seg[0] = max(seg[0], float(t * ns < .5)); seg[-1] = max(seg[-1], float(t * ns > ns - .5)); seg = seg / seg.sum(); pin = max(0, 1 - t * 7)
        for j, p in enumerate(ph):
            x = np.clip((p - cp[0]) / (cp[1] - cp[0]), 0, nch - 1.0001); a = int(x); fr = x - a; W[i * cols + j, 0] = pin
            for s in range(ns): W[i * cols + j, 1 + a * ns + s] += (1 - pin) * (1 - fr) * seg[s]; W[i * cols + j, 1 + (a + 1) * ns + s] += (1 - pin) * fr * seg[s]
    def p_(c):
        c.base(col); u, t = c.st[:, 1], c.st[:, 0]
        fold = np.sin(waves * (u * 5.6 + .5) + seed) * .5 + np.sin(waves * 2.3 * (u * 5.6 + .5) + 1.7 * seed) * .4 + .25 * noise(c.P, 9, seed, 2); k = np.clip((-.38 - fold) * 7, 0, 1) * np.clip(t * 4, 0, 1)
        if paint: paint(c, u, t)
        c.mix(c.side > .5, lining); c.mix(k * .55, c.rgb * .4); c.mix(np.clip((-.72 - fold) * 12, 0, 1) * np.clip(t * 3 - .5, 0, 1) * .95, INK); c.line(np.minimum(np.minimum(u, 1 - u) * 1.2, 1 - t) - .012, .0025)
    C.sheet(name, G, p_, bones, W, thick, ink=.2)

def ribbon(C, name, col, pts, w=.035, parent='hips', side=(1, 0, 0), stiff=.25, rows=8, thick=.004, taper=.3, paint=None):
    """A loose strip on its own bone chain: sash ends, scarves, ribbons."""
    p = np.array(pts, float); t = np.linspace(0, 1, rows); s = np.linspace(0, 1, len(p)); g = np.stack([np.interp(t, s, p[:, i]) for i in range(3)], 1); sd = np.array(side, float); sd /= np.linalg.norm(sd)
    ww = w * (1 - taper * t); G = np.stack([g - sd * ww[:, None], g, g + sd * ww[:, None]], 1); ids = C.chain(name + '_', parent, pts, stiff, .8); n = len(ids); W = np.zeros((rows * 3, n), np.float32)
    for i, x in enumerate(t):
        for k in range(n): W[i * 3:i * 3 + 3, k] = max(0, 1 - abs(x * n - (k + .5)))
        W[i * 3:i * 3 + 3, 0] += float(x * n < .5); W[i * 3:i * 3 + 3, n - 1] += float(x * n > n - .5)
    def pp(c):
        c.base(col)
        if paint: paint(c)
        c.line(np.minimum(c.st[:, 1], 1 - c.st[:, 1]) - .06, .05)
    C.sheet(name, G, pp, ids, W, thick, ink=.3)

def strap(C, name, col, body, a, b, w=.016, t=.007, bones=None, paint=None, axis='z', lim=None, vox=.006, detail=.7):
    """A flat strap lying on a body sdf, cut by the plane through line a-b seen from the front."""
    a, b = V(*a), V(*b); d = b - a; d = d / np.linalg.norm(d); n = V(-d[1], d[0], 0); n = n / np.linalg.norm(n)
    f = lambda P: np.maximum(np.maximum(grow(body, t)(P), -grow(body, -.004)(P)), np.abs((P - a) @ n) - w); g = f if lim is None else Int(f, lim, .002)
    C.add(name, g, (-.3, .9, -.25), (.3, 1.62, .25), paint or col, bones or ['hips', 'spine', 'chest'], vox, detail, ink=.5)
def belt(C, col, body, y=1.0, h=.02, t=.012, name='belt', bones='hips', paint=None, buckle=None):
    C.add(name, lambda P: np.maximum(np.maximum(grow(body, t)(P), -grow(body, -.004)(P)), np.abs(P[:, 1] - y) - h), (-.3, y - h - .02, -.25), (.3, y + h + .02, .25), paint or col, bones, .006, .7, ink=.4)
    if buckle: C.add(name + 'b', box((0, y, buckle[1]), (.03, h * 1.15, .012), .004), (-.06, y - .06, 0), (.06, y + .06, .25), buckle[0], bones, .005, .5, metal=1, ink=.5)

def limb_ring(C, name, col, a, b, t, r, w=.02, bones='thighL', mirror=False, vox=.006, tilt=(0, 0, 0), paint=None, sq=(1, 1), detail=.5, metal=0.):
    """A strap or cuff round a limb at fraction t between joints a and b."""
    a, b = V(*C.J[a]), V(*C.J[b]); c = a + (b - a) * t; u = (b - a) / np.linalg.norm(b - a); u = rotm(*tilt) @ u; f = cyl(c - u * w, c + u * w, r, .005)
    C.add(name, f, c - r - w - .02, c + r + w + .02, paint or col, bones, vox, detail, mirror, ink=.5, metal=metal)

def kneepad(C, col, trim, z=.127, k=1., mirror=True, S='L', style='hex', bones=None):
    x, y, _ = C.J['shin' + S]; o = V(x + (.008 if S == 'L' else -.008), y + .02, z)
    f = U(.004, box(o, V(.056, .075, .02) * k, .018, (6, 0, 0)), box(o + V(0, .004, .014), V(.04, .056, .018) * k, .014, (6, 0, 0))); f = Int(f, sym_at(o, k), .004) if style == 'hex' else U(.02, ell(o + V(0, .03, 0), V(.056, .05, .032) * k), ell(o + V(0, -.035, -.004), V(.05, .045, .028) * k))
    def p(c):
        c.base(col); x_, y_ = np.abs(c.x) - abs(o[0]), c.y - o[1]
        if style == 'hex': d = np.maximum(np.abs(x_) / .056, (np.abs(x_) * .55 + np.abs(y_) * .8) / .066) / k; c.band(d, .74, .84, trim); c.line(d - .74, .02); c.line(d - .84, .02)
        else:
            c.line(y_ + .004, .004)
            for px, py in ((-.03, .045), (.03, .045), (-.028, -.045), (.028, -.045)): c.mix(np.hypot(x_ - px, y_ - py) < .007, trim)
    C.add('knee' + S, f, o - .13 * k, o + .13 * k, p, bones or 'shin' + S, .006, .9, mirror, ink=.5, metal=.6)
def sym_at(o, k):
    def f(P): q = np.abs(P - o) / k; return np.maximum((q[:, 0] * .55 + q[:, 1] * .8) - .066, q[:, 0] - .056) * k
    return f
def pouch(C, name, col, trim, c, h, bone, rot=(0, 0, 0), strapw=.012, mirror=False, detail=.8):
    c_ = V(*c); f = U(.002, box(c, h, .01, rot), box(c_ + rotm(*rot) @ V(0, h[1] * .55, 0), V(h[0] + .006, h[1] * .48, h[2] + .006), .009, rot)); R = rotm(*rot)
    def p(k):
        k.base(col); q = (k.P - c_) @ R; ax = 0 if h[0] >= h[2] else 2; k.mix((np.abs(q[:, ax]) < strapw), trim); k.line(np.abs(q[:, ax]) - strapw, .0018); k.mix((np.abs(q[:, ax]) < strapw * 1.3) * (np.abs(q[:, 1] - h[1] * .15) < .012), '#1b1c22'); k.line(q[:, 1] - h[1] * .08, .0016)
    r = float(np.linalg.norm(h)) + .03; C.add(name, f, c_ - r, c_ + r, p, bone, .006, detail, mirror, ink=.5)
def beads(C, name, col, pts, r, bones, n=None, paint=None, detail=1.):
    p = bez(pts, 40); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); n = n or int(L[-1] / (r * 1.95)); q = np.stack([np.interp(np.linspace(0, L[-1], n), L, p[:, i]) for i in range(3)], 1).astype(np.float32)
    f = lambda P: np.min(np.stack([np.sqrt(((P - c) ** 2).sum(1)) for c in q]), 0) - r
    C.add(name, f, q.min(0) - r - .01, q.max(0) + r + .01, paint or col, bones, min(.006, r * .5), detail * 3.2, ink=.6, metal=.4)

def pistol(C, S, col='#8d939e', grip='#23242b', k=1.1):
    f = armloc(C, S, lambda P: U(.003, box((.17, .062, .024), (.105, .017, .0145), .004), box((.16, .038, .024), (.09, .012, .012), .004), box((.085, .012, .026), (.021, .05, .0125), .006, (0, 0, -14)), cap((.27, .062, .024), (.285, .062, .024), .008))((P - V(.03, 0, 0)) / k + V(.03, 0, 0)) * k); o, F = arm_frame(C, S)
    def p(c):
        c.base(col); q = (c.P - V(*o)) @ F.T; c.mix(q[:, 1] < .05, grip); c.line(q[:, 1] - .05, .0018); c.mix((q[:, 0] > .2) * (q[:, 0] < .235) * (np.abs(q[:, 1] - .07) < .012), '#17181d')
        for i in range(5): c.line(np.where(q[:, 1] > .055, q[:, 0] - .095 - i * .008, 1), .0016)
    m = V(*o) + F[0] * .17; C.add('gun', f, m - .22, m + .22, p, 'weap' + S, .005, 1.6, metal=.9, ink=.6); C.meta['muzzle' + S] = [.34, .07, .024]
def rifle(C, S, col='#2b2d34', acc='#565b66', smg=False, hi='#c8f02c'):
    if smg: fs = [box((.16, .075, .02), (.17, .032, .02), .006), box((.36, .078, .02), (.05, .02, .015), .004), box((.075, .01, .024), (.022, .06, .014), .006, (0, 0, -14)), box((.19, .0, .02), (.018, .07, .013), .005, (0, 0, 8)), box((.12, .12, .02), (.09, .01, .01), .003), box((-.06, .07, .02), (.06, .012, .012), .004), box((-.12, .04, .02), (.01, .05, .014), .004)]
    else: fs = [box((.14, .08, .02), (.16, .034, .019), .006), box((.4, .085, .02), (.12, .024, .02), .006), cyl((.5, .088, .02), (.68, .088, .02), .0085), cyl((.68, .088, .02), (.86, .088, .02), .019), box((.075, .01, .024), (.02, .055, .013), .006, (0, 0, -14)), box((.2, -.01, .02), (.024, .075, .013), .005, (0, 0, 12)), box((-.13, .07, .02), (.11, .014, .012), .005), box((-.23, .05, .02), (.015, .055, .015), .005), cyl((.06, .15, .02), (.2, .15, .02), .02), box((.13, .125, .02), (.03, .012, .008), .003), box((.38, .03, .02), (.012, .035, .011), .004)]
    f = armloc(C, S, U(.002, *fs)); o, F = arm_frame(C, S)
    def p(c):
        c.base(col); q = (c.P - V(*o)) @ F.T
        if smg: c.mix((q[:, 0] > .02) * (q[:, 0] < .2) * (q[:, 1] > .085) * (q[:, 1] < .11), hi); c.mix(q[:, 1] < .035, hi); c.mix((q[:, 0] > .22) * (q[:, 0] < .3) * (q[:, 1] > .05), '#dfe3e6'); c.mix(q[:, 0] < -.1, '#1d1f25')
        else: c.mix((q[:, 0] > .28) * (q[:, 0] < .52), acc)
        for i in range(11): c.line(np.where((q[:, 0] > .28) & (q[:, 1] > .07), q[:, 0] - .3 - i * .02, 1), .0025)
        c.line(np.where(q[:, 0] > -.05, q[:, 1] - .062, 1), .0016)
    m = V(*o) + F[0] * (.16 if smg else .32); r = .4 if smg else .62; C.add('gun', f, m - r, m + r, p, 'weap' + S, .0065, 2.2, metal=.7, ink=.6); C.meta['muzzle' + S] = [.42 if smg else .88, .08, .02]
def blade(C, S, L=.85, w=.017, col='#cfd6e2', edge='#ffffff', grip='#1a1a22', guard='#b8923a', curve=.05, thick=.005, kind='katana', k=1., em=None, blood=False):
    """Blade along the hand's +v (forward) axis."""
    def B(P):
        u, v, z = P.T; v = v / k; u = u / k; z = z / k
        if kind == 'cleaver':
            t = np.clip((v - .08) / L, 0, 1); lo = -.022 + .01 * t; hi = .05 + .075 * np.sin(np.clip(t * 1.15, 0, 1) * np.pi * .62); c = u - .085 - .12 * t ** 2; wd = np.where(t > .82, (1 - t) / .18, 1.); d = np.maximum(c - hi * np.clip(wd * 1.15, 0, 1), lo - c + (1 - np.clip(wd, 0, 1)) * -.0)
            b = np.maximum(np.maximum(d, .08 - v), v - .08 - L); return np.maximum(b, np.abs(z - .025) - thick * np.clip((hi - c) / .03, .15, 1)) * k * .7
        t = np.clip((v - .07) / L, 0, 1); c = u - .066 + curve * t * t; b = np.maximum(np.abs(c) - w * (1 - .25 * t) * np.clip((1 - t) * 14 + (c > 0) * 0, .02, 1), np.maximum(.06 - v, v - .07 - L)); return np.maximum(b, np.abs(z - .028) - thick * np.clip((w + c * np.sign(curve + 1e-6)) / w, .25, 1)) * k * .75
    o, F = arm_frame(C, S); e = V(*o) + F[1] * (L * k + .1); lo, hi = np.minimum(V(*o), e) - .17 * k, np.maximum(V(*o), e) + .17 * k
    def p(c):
        c.base(col); q = ((c.P - V(*o)) @ F.T) / k; t = (q[:, 1] - .07) / L
        if kind == 'katana': r = q[:, 0] - .066 + curve * t * t; c.mix(r > w * .25 + .0025 * np.sin(q[:, 1] * 90), edge, em); c.line(r - w * .25 - .0025 * np.sin(q[:, 1] * 90), .0012)
        else: r = q[:, 0] - .085 - .12 * t ** 2; c.mix(r > .06 + .02 * t, edge); c.line(r - .06 - .02 * t, .002); c.mix(np.abs(noise(c.P, 60, 2, 2)) > .55, '#3d444c')
        if blood: c.blood(4, .5 , scale=30)
    C.add('blade' + S, loc(o, F, B), lo, hi, p, 'weap' + S, .0052 * max(1, k * .8), 2.4, metal=1, ink=.3)
    C.add('grip' + S, loc(o, F, U(.002, *[(lambda P, g=g: g(P / k) * k) for g in ([cyl((.066, -.17 if kind == 'katana' else -.07, .028), (.066, .06, .028), .0145)] + ([cyl((.066, .055, .028), (.066, .066, .028), .042)] if kind == 'katana' else [box((.066, .065, .028), (.03, .018, .018), .006)]))])), V(*o) - .3 * k, V(*o) + .3 * k, lambda c: c.base(grip) and None or c.mix(((c.P - V(*o)) @ F.T)[:, 1] / k > .05, guard) and None, 'weap' + S, .005, .9, metal=.4, ink=.5)
    C.meta['tip' + S] = [.066 * k, (L + .07) * k, .028 * k]

def pecs(w=.14, top=1.475, bot=1.315, z=.1, deep=.055):
    """One armoured chest plate: two broad planes meeting at the sternum, square across the bottom."""
    def f(P):
        x = np.abs(P[:, 0]); y = P[:, 1]; mid = (top + bot) / 2; bow = deep * (1 - ((x - w * .42) / (w * 1.02)) ** 2) * (1 - ((y - mid - .01) / (top - bot) * 1.35) ** 2 * .6); face = z - .02 + bow - .02 * np.clip(x / w - .55, 0, 1) - .012 * np.exp(-(x / .01) ** 2)
        d = np.maximum.reduce([(P[:, 2] - face) * .8, x - w * (1 - .25 * np.clip((bot + .06 - y) / .06, 0, 1)), y - top - .02 * x / w, bot + .03 * np.clip(x / w, 0, 1) - y - .01, -P[:, 2] - .02]); return d
    return f
