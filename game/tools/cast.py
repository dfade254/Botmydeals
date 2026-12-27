"""The cast. Run: python cast.py <out dir> [names...]"""
import sys
from body import *
SK = dict(brown='#7a4a34', deep='#5d3728', tan='#c08a63')

def volt():
    C = Char('volt', skeleton(.195), tex=2048, tris=20500); b = torso(1, .012); F = Face()
    F.sym([(.9, 1.0), (3, 2.0), (5.6, 1.6), (5.4, -1.0), (2.8, -1.2), (.9, -.9)], '#5e3a2a'); 
    for m in (1, -1): F.eye(m, glow='#c9fbff', open=.75, tilt=.42); F.brow(m, '#3f6f86', -.05, 1.1, .75)
    F.stroke([(-.5, .9), (-.2, .1)], .18); F.stroke([(.5, .9), (.2, .1)], .18)
    def hp(c): c.mix(((np.abs(np.abs(c.x) - .032) < .02) & (np.abs(c.y - 1.735) < .008) & (c.z > .05)) * 1., c.rgb, .0); e = (c.rgb.min(1) > .7) & (c.z > .04); c.em = np.where(e, 1., c.em)
    head(C, '#a86c4a', F, paint=hp)
    mk = lambda P: np.maximum(U(.03, ell((0, 1.7, .0), (.088, .09, .1)), cap((-.036, 1.664, .034), (.036, 1.664, .034), .034), cap((0, 1.642, .062), (0, 1.642, .062), .03), cap((0, 1.722, .092), (0, 1.69, .1), .016, .02))(P), P[:, 1] - 1.716 - .1 * np.clip(.07 - np.abs(P[:, 0]), 0, 1) + .25 * np.clip(-P[:, 2], 0, 1))
    def mp(c): c.base('#1c1e26'); c.line(c.x, .0015); c.line(np.where(c.z > .03, np.abs(np.abs(c.x) - .03 - (1.7 - c.y) * .4), 1), .0018); c.mix((np.abs(np.abs(c.x) - .046) < .012) * (np.abs(c.y - 1.665 - np.abs(c.x) * .2) < .0035) * (c.z > .03), '#3b3f4d'); c.line(np.where(c.z > .03, c.y - 1.683, 1), .0014)
    C.add('mask', mk, (-.12, 1.58, -.13), (.12, 1.76, .14), mp, 'head', .005, 1.4, ink=.4, tex=1.8)
    L = []; rng = np.random.default_rng(4)
    for i in range(30):
        a = i * 2.39996; r = math.sqrt((i + .5) / 30); th = r * 1.35; d = (math.sin(th) * math.cos(a), math.cos(th) + .25, math.sin(th) * math.sin(a) * .95 - .22); o = (math.sin(th) * math.cos(a) * .06, math.cos(th) * .055 + .02, math.sin(th) * math.sin(a) * .066 - .008)
        if d[2] > .62 and d[1] < .8: continue
        L.append((o, d, .115 + .045 * rng.random() + (.03 if d[1] > .9 else 0), .027))
    L += [((.045, .03, .06), (.5, .1, 1), .08, .016), ((-.04, .035, .065), (-.4, -.1, 1), .075, .015)]
    spikes(C, None, L, paint=lambda c: c.base('#8cc6d8') and None or c.mix(np.clip((c.y - 1.9) * 7, 0, 1) * .6, '#d8f4fb') and None or c.mix(np.clip((1.83 - c.y) * 12, 0, 1) * .5, '#3f7d97') and None)
    gg = lambda P: np.maximum(ell((0, 1.8, -.012), (.0995, .3, .117))(P), np.abs(P[:, 1] - 1.795 - P[:, 2] * .12) - .013); C.add('band', gg, (-.13, 1.74, -.15), (.13, 1.85, .14), '#17181f', 'head', .005, .6)
    def gp(c): c.base('#20222b'); c.band(np.abs(c.x), -.1, .058, '#0c1016'); c.mix((np.abs(np.abs(c.x) - .02) < .034) * (np.abs(c.y - 1.812) < .014) * (c.N[:, 2] > .4), '#123a4a'); c.mix((np.abs(c.x + .02 - (c.y - 1.81) * 1.2) < .004) * (c.N[:, 2] > .4), '#7fe9ff', .5); c.mix((np.abs(np.abs(c.x) - .066) < .004), '#c8f02c')
    C.add('goggles', U(.012, box((0, 1.812, .102), (.07, .026, .022), .014, (-12, 0, 0)), sym(box((.07, 1.808, .076), (.018, .022, .03), .01, (-12, 35, 0)))), (-.12, 1.76, .0), (.12, 1.86, .15), gp, 'head', .005, 1.2, metal=.6)
    top(C, '#e8edf3', .022, (.084, .072, .06), .017, hem=1.325, paint=lambda c: c.base('#e8edf3') and None or c.mix(np.clip((1.4 - c.y) * 3, 0, 1) * .15, '#9fb4c9') and None or c.mix((c.x > .3) * (np.abs(noise(c.P * V(1, 1, 3), 50, 3, 1)) < .12) * (c.y < 1.33) * (c.y > 1.2) * (c.N[:, 0] > .45), '#15161c') and None, neckhole=.075)
    hood(C, '#e3e8ef')
    def tp(c):
        c.base('#1a1c23'); t = (np.abs(c.x) < .115 - .25 * np.clip(1.22 - c.y, 0, .3)) & (c.z > .02) & (c.y > 1.06); c.mix(t, '#176f86'); c.mix(t * np.clip((c.y - 1.3) * 8, 0, 1) * .5, '#2aa3b8')
        for y in (1.27, 1.205, 1.14): c.line(np.where(t, c.y - y - .02 * np.abs(c.x) * 5, 1), .003)
        c.line(np.where(t, c.x, 1), .0025); c.cracks(30, 11, .055, '#a9f6ff', 1., where=t * (c.z > .03))
    under = U(.012, torso(1, .004), *[sym(ell((.034, y, .098 - (1.27 - y) * .08), (.034, .03, .02))) for y in (1.235, 1.175, 1.115)]); C.add('under', Sub(under, lambda P: 1.32 - P[:, 1]), (-.22, .96, -.18), (.22, 1.34, .18), tp, ['hips', 'spine', 'chest'], .007, 1.2, power=3)
    ch = pecs(.155, 1.47, 1.31, .108, .05)
    def cp(c): c.base('#1b7f97'); c.mix(np.clip((c.y - 1.38) * 8, 0, 1) * .45, '#38b9cc'); c.line(c.x, .003); c.line(np.where(np.abs(c.x) < .1, c.y - 1.36 - np.abs(c.x) * .5, 1), .0022); c.cracks(24, 5, .05, '#b7f8ff', 1.); c.mix((np.abs(np.abs(c.x) - .06) < .02) * (np.abs(c.y - 1.335 - np.abs(c.x) * .2) < .006), '#0b1016')
    C.add('chest', ch, (-.2, 1.24, .0), (.2, 1.5, .18), cp, 'chest', .006, 1.5, metal=.7)
    bd = grow(U(.03, torso(1, .024), grow(pecs(.155, 1.47, 1.31, .108, .05), .004)), 0)
    strap(C, 'st1', '#15161c', bd, (.13, 1.5, 0), (-.16, 1.12, 0), .015, .008); strap(C, 'st2', '#15161c', bd, (-.13, 1.5, 0), (.15, 1.2, 0), .012, .008)
    for i, (x, y) in enumerate(((.105, 1.44), (.13, 1.4))): C.add(f'can{i}', cyl((x - .035, y - .008, .155 - i * .012), (x + .045, y + .02, .14 - i * .012), .018), (x - .08, y - .06, .08), (x + .09, y + .07, .2), lambda c, x=x: c.base('#c8f02c') and None or c.mix(np.abs(c.x - x - .005) < .018, '#f1f6e8') and None, 'chest', .005, .5)
    pants(C, '#23252d', (.108, .104, .098, .062), .022); hp_ = U(.05, ell((0, 1.0, -.008), (.15, .1, .114)))
    belt(C, '#14151a', grow(U(.02, hp_, torso(1, .004)), .004), 1.0, .019, buckle=('#3d414d', .125))
    pouch(C, 'p1', '#1c1e25', '#c8f02c', (-.165, .985, .06), (.035, .055, .05), 'hips', (0, -30, 0)); pouch(C, 'p2', '#1c1e25', '#17181e', (.165, .97, .03), (.03, .07, .045), 'hips'); pouch(C, 'p3', '#1c1e25', '#c8f02c', (-.215, .8, .01), (.03, .085, .05), 'thighR', (0, 0, -3)); pouch(C, 'p4', '#1c1e25', '#6b8f1a', (.215, .79, .0), (.026, .075, .045), 'thighL', (0, 0, 3))
    limb_ring(C, 'tsR', '#c8f02c', 'thighR', 'shinR', .4, .118, .015, 'thighR', tilt=(0, 0, 4)); kneepad(C, '#3a3e49', '#c8f02c', .127)
    G = {'c': '#1a1b22'}; o, Fr = arm_frame(C, 'R')
    def gl(c): c.base('#181920'); q = (c.P - V(*o)) @ Fr.T; c.mix((q[:, 0] > .1) * (q[:, 2] < .05) * (np.mod(q[:, 0], .045) > .012) * (np.abs(q[:, 1]) < .09), '#2c6d8a', .15); c.mix((np.abs(np.abs(q[:, 1]) - .052) < .004) * (q[:, 0] < .06), '#c8f02c'); c.line(q[:, 0] - .1, .002)
    fist(C, '#181920', 'R', 1.55, paint=gl); fist(C, '#2b3040', 'L', 1.05)
    gt = loc(C.J['handR'], Fr, U(.006, cyl((-.17, 0, 0), (.0, 0, 0), .066, .012), box((-.08, .0, -.045), (.075, .05, .03), .01), cyl((-.015, 0, 0), (.02, 0, 0), .072, .008)))
    def gtp(c): c.base('#1d1f28'); q = (c.P - V(*o)) @ Fr.T; c.line(q[:, 0] + .02, .002); c.line(q[:, 0] + .15, .002); c.mix((np.abs(q[:, 1]) < .012) * (np.abs(q[:, 0] + .085) < .04) * (q[:, 2] < 0), '#c8f02c', .8); c.decal(text('VOLT'), (-.0, 0), (.001, .001)); c.mix((np.abs(np.abs(q[:, 1]) - .035) < .003) * (q[:, 0] < -.04) * (q[:, 2] < 0), '#58e6ff', .9)
    C.add('gaunt', gt, *bb(V(*C.J['handR']) - Fr[0] * .08, .2), gtp, 'foreR', .006, 1.2, metal=.6)
    rifle(C, 'L', '#1f2128', smg=True); shoes(C, '#e6eaee', '#1b1d24', '#c8f02c', '#f2f5f7', '#15161b', '#c8f02c'); return C

def titan():
    J = skeleton(.255, .112, .31, .29, hand=.11); C = Char('titan', J, tex=2048, scale=1.12, tris=21500); PU, PD, BK = '#5f3a86', '#40275f', '#1d1b27'; F = Face()
    F.sym([(2.2, -2.6), (4.8, -1.4), (6, -4), (3.6, -6)], '#5a3323', a=120); F.eye(1, '#3a1c12', tilt=.3, open=.5); F.brow(1, '#1a0f0d', 0, .9, .6); F.nose('#2c140e'); F.mouth('#2c140e', frown=.45, lip='#6e3a30'); F.stroke([(-.5, 1.6), (-.2, .6)], .2); F.stroke([(3.4, -1.3), (4.6, -1.7)], .14, '#2c140e')
    F.poly([(-2.6, -4.3), (-1.1, -4.0), (0, -4.2), (1.1, -4.0), (2.6, -4.3), (2.7, -6.2), (1.9, -6.2), (1.7, -4.7), (0, -4.65), (-1.7, -4.7), (-1.9, -6.2), (-2.7, -6.2)], '#120c0e'); F.poly([(-2.6, -6.0), (-.9, -6.3), (0, -6.1), (.9, -6.3), (2.6, -6.0), (2.1, -8.6), (0, -9.8), (-2.1, -8.6)], '#120c0e'); F.poly([(2.6, -7), (6.5, -1), (7.2, -1.2), (3.2, -8)], '#120c0e', a=90)
    def fp(c): c.mix((np.abs(noise(c.P, 40, 3, 1)) < .025) * (c.x > .01) * (c.y > 1.79), '#4a2617')
    head(C, '#8a5138', F, 1.12, paint=fp); hf = U(.03, ell((0, 1.768, -.014), (.081, .098, .101)), sym(ell((.04, 1.715, .05), (.034, .03, .034))))
    pl = lambda P: np.maximum(np.maximum(grow(hf, .002)(P), P[:, 0] + .004 + .05 * np.clip(1.74 - P[:, 1], 0, 1)), 1.708 - P[:, 1] - np.clip(P[:, 2], 0, 1) * .1 + np.clip(-P[:, 2], 0, 1) * .35)
    def pp(c): c.base('#39465c'); e = ((c.x + .032) / .021) ** 2 + ((c.y - 1.736 - (c.x + .032) * -.25) / .0095) ** 2; f = c.z > .05; c.mix(f * (e < 2.4), '#0c0d13'); c.mix(f * (e < .8), '#ff2a22', 1.); c.line(np.where(f, c.y - 1.775 + c.x * .4, 1), .0018); c.line(c.y - 1.82 + c.z * .3, .0018); c.line(np.where(~f, c.z + .02, 1), .0018); c.mix((c.y > 1.8) * .3, '#5a6c88')
    C.add('plate', pl, (-.12, 1.66, -.13), (.02, 1.89, .13), pp, 'head', .0045, 1.6, metal=.8, tex=2.2); C.add('rings', sym(ell((.081, 1.7, .0), (.006, .006, .006))), (-.1, 1.68, -.02), (.1, 1.72, .02), '#f4f6ff', 'head', .003, .1, metal=1)
    b = U(.07, torso(1.22, .012), ell((0, 1.4, .0), (.23, .13, .14)))
    under = U(.014, b, *[sym(ell((.04, y, .112 - (1.27 - y) * .1), (.038, .034, .024))) for y in (1.25, 1.18, 1.11)], sym(ell((.12, 1.2, .06), (.04, .09, .05), (0, 0, 12))))
    def up(c): c.base('#24222f'); s = np.abs(c.x) > .105 + .35 * np.clip(c.y - 1.2, -.3, .1); c.mix(s, PU); c.line(np.abs(c.x) - .105 - .35 * np.clip(c.y - 1.2, -.3, .1), .0028); [c.line(np.where((np.abs(c.x) < .09) & (c.z > 0), c.y - y - .25 * np.abs(c.x), 1), .0028) for y in (1.285, 1.21, 1.14, 1.075)]; c.line(np.where((c.y > 1.03) & (c.z > 0), c.x, 1), .0024); c.line(c.y - 1.0, .003)
    C.add('under', Sub(Sub(under, cap((0, 1.53, 0), (0, 1.8, -.01), .06), .02), lambda P: P[:, 1] - .955), (-.36, .92, -.24), (.36, 1.62, .24), up, ['hips', 'spine', 'chest', 'clavL', 'clavR'], .0085, 1.3, power=4)
    C.add('collar', Sub(U(.02, cyl((0, 1.5, -.012), (0, 1.605, -.006), .074, .012), sym(cap((.1, 1.51, -.02), (.05, 1.53, -.01), .035))), cap((0, 1.5, -.01), (0, 1.8, -.0), .057)), (-.2, 1.44, -.13), (.2, 1.63, .12), '#1b1a25', ['chest', 'neck'], .006, .8, power=3)
    pec = U(.008, pecs(.222, 1.49, 1.305, .132, .055), sym(box((.17, 1.495, .02), (.05, .014, .075), .01, (0, 12, -20))))
    def cp(c): c.base(PU); c.mix(np.clip((c.y - 1.41) * 9, 0, 1) * .4, '#8456b4'); c.line(c.x, .003); c.line(np.where(c.z > .08, np.abs(c.x) - .13 - (c.y - 1.4) * .5, 1), .002); c.line(np.where(np.abs(c.x) < .13, c.y - 1.44 + np.abs(c.x) * .3, 1), .0018); c.mix((np.abs(c.x) < .016) * (np.abs(c.y - 1.435) < .016) * (np.abs(c.x) + np.abs(c.y - 1.435) < .017), '#ff4a35', 1.)
    C.add('pecs', pec, (-.27, 1.29, -.08), (.27, 1.54, .2), cp, 'chest', .0065, 1.6, metal=.7)
    aL, fL, hL = (V(*J[k]) for k in ('armL', 'foreL', 'handL')); u = (fL - aL) / np.linalg.norm(fL - aL); U1 = FL.copy(); A = lambda f: loc(aL, U1, f); B = lambda f: loc(fL, U1, f); q = lambda c, o: (np.stack([np.abs(c.x), c.y, c.z], 1) - o) @ U1.T
    C.add('delt', A(Sub(U(.012, ell((.035, 0, -.03), (.13, .125, .105)), box((.02, 0, -.09), (.07, .075, .02), .012)), box((.16, 0, .06), (.06, .2, .1), .01))), *bb(aL + u * .05, .2), lambda c: c.base(PU if False else PU) and None or [c.mix(c.x < 0, PU), c.line(q(c, aL)[:, 0] - .07, .0025), c.line(q(c, aL)[:, 0] + .02, .002), c.mix(np.clip((c.y - 1.52) * 12, 0, 1) * .5, '#8456b4'), c.line(np.where(q(c, aL)[:, 0] < .07, np.abs(q(c, aL)[:, 1]) - .05, 1), .002)] and None, 'armL', .0075, 1.4, True, metal=.7)
    C.add('bicep', A(U(.01, cyl((.07, 0, 0), (.25, 0, 0), .058, .015), box((.17, 0, -.032), (.075, .062, .05), .02), box((.17, .0, .045), (.055, .05, .03), .015))), *bb(aL + u * .16, .19), lambda c: c.base('#2c2f3f') and None or [c.line(q(c, aL)[:, 0] - .15, .0022), c.line(np.abs(q(c, aL)[:, 1]) - .035, .0018), c.mix((np.abs(q(c, aL)[:, 0] - .2) < .018) * (np.abs(q(c, aL)[:, 1]) < .02) * (q(c, aL)[:, 2] < 0), '#151620')] and None, 'armL', .0075, 1.1, True, metal=.6)
    C.add('elbow', B(U(.004, cyl((0, -.075, 0), (0, .075, 0), .04, .006), cyl((0, -.085, 0), (0, .085, 0), .02))), *bb(fL, .12), '#4a4f63', 'foreL', .006, .6, True, metal=1)
    C.add('piston', B(U(.003, *[cyl((.03, v, w), (.17, v, w), .017) for v, w in ((-.035, .02), (.035, .02), (0, .035))], *[cyl((.15, v, w), (.28, v, w), .0105) for v, w in ((-.035, .02), (.035, .02), (0, .035))])), *bb(fL + u * .15, .18), lambda c: c.base('#8b90a6') and None or c.mix(q(c, fL)[:, 0] < .17, '#343748') and None, 'foreL', .0055, 1.1, True, metal=1)
    C.add('forearm', B(U(.012, box((.11, 0, -.04), (.1, .078, .045), .022), box((.22, 0, -.036), (.055, .055, .036), .016), box((.09, .0, -.078), (.065, .05, .02), .012))), *bb(fL + u * .14, .2), lambda c: c.base(PU) and None or [c.line(q(c, fL)[:, 0] - .17, .0025), c.line(q(c, fL)[:, 0] - .05, .002), c.line(np.where(q(c, fL)[:, 0] < .17, np.abs(q(c, fL)[:, 1]) - .042, 1), .002), c.mix((np.abs(q(c, fL)[:, 0] - .11) < .035) * (np.abs(q(c, fL)[:, 1]) < .008) * (q(c, fL)[:, 2] < 0), '#ff7a3c', .9), c.mix((q(c, fL)[:, 0] > .17) * 1., PD), c.mix(np.clip(-(q(c, fL)[:, 2] + .08) * 30, 0, 1) * .4, '#8456b4')] and None, 'foreL', .0075, 1.4, True, metal=.7)
    C.add('hose', chain([tuple(aL + u * .12 + V(.07, .05, -.05)), tuple(aL + u * .24 + V(.12, .02, -.07)), tuple(fL + u * .06 + V(.1, .0, -.06)), tuple(fL + u * .16 + V(.05, .02, -.05))], [.011] * 4, .01), *bb(aL + u * .3, .26), lambda c: c.base('#22232f') and None or c.mix(np.mod(c.y * 90, 2) < 1, '#4a4c5c') and None, ['armL', 'foreL'], .006, .7, True)
    fist(C, '#2a2b39', 'LR', 1.4)
    kn = armloc(C, 'L', U(0, *[cyl((.112 * 1.4, v * 1.4, .004), (.122 * 1.4, v * 1.4, .004), .013 * 1.4) for v in (-.031, -.0105, .0105, .031)])); C.add('knuck', kn, *bb(hL + FL[0] * .16, .09), '#a7adbf', 'handL', .005, .4, True, metal=1)
    def pt(c): c.base('#211f2c'); th = np.where(np.abs(c.x) > .02, np.abs(c.x) - .118 - .1 * (1 - c.y) * .5, 1); c.line(np.where(c.z > 0, th, 1), .005, PU); c.line(np.where(c.z > 0, np.abs(th) - .0065, 1), .0014)
    pants(C, None, (.122, .112, .105, .066), .022, paint=pt); limb_ring(C, 'ts', PU, 'thighL', 'shinL', .62, .122, .014, 'thighL', True, tilt=(0, 0, -14)); kneepad(C, PU, '#7a4faa', .136, 1.1)
    pouch(C, 'cg', '#24222f', PD, (.232, .72, .0), (.03, .085, .07), 'thighL', (0, 0, 3), mirror=True); belt(C, PD, grow(U(.03, b, ell((0, 1.0, -.008), (.15, .1, .114))), .006), .985, .016)
    shoes(C, '#232130', PD, '#5a3a80', '#7a57a6', '#17161f', '#e9e4f4', 1.22); return C

def saffron():
    C = Char('saffron', skeleton(.2), tex=2048, tris=21000); Y, YD, SKN = '#e8a02c', '#a86512', '#6b4431'; F = Face()
    F.sym([(2.2, -2.4), (4.9, -1.2), (6.2, -3.5), (3.8, -6)], '#46291d', a=130)
    for m in (1, -1): F.eye(m, '#2a160e', tilt=.4, open=.5); F.brow(m, '#120c0c', -.1, 1.0, .8)
    F.stroke([(-.6, 1.5), (-.25, .4)], .2); F.stroke([(.6, 1.5), (.25, .4)], .2); F.ss([(1.7, -1.0), (3, -1.3), (4.2, -1.1)], .13, '#2a160e'); F.nose('#23110b'); F.mouth('#23110b', frown=.5, lip='#52302a')
    F.poly([(-2.7, -4.4), (-1.1, -4.0), (0, -4.15), (1.1, -4.0), (2.7, -4.4), (2.8, -6), (1.95, -6), (1.8, -4.8), (0, -4.6), (-1.8, -4.8), (-1.95, -6), (-2.8, -6)], '#0f0b0d'); F.poly([(-2.7, -5.9), (-.8, -6.3), (.8, -6.3), (2.7, -5.9), (2.4, -8.8), (0, -10.4), (-2.4, -8.8)], '#0f0b0d')
    def cr(c):
        top_ = c.y + .55 * np.clip(-c.z - .02, 0, 1) * 0 > 1.81 - np.clip(-c.z, 0, .1) * .9; c.mix(top_, '#17120f'); s = np.mod((c.x + 1.5 * np.clip(c.y - 1.8, -.1, .2) * 0) / .0235, 1); c.mix(top_ * (np.abs(s - .5) > .36), '#4a2f22'); c.mix((~top_) * (c.y > 1.76) * (np.abs(c.x) > .058) * .55, '#1c1210')
    f0 = head(C, SKN, F, 1.02, paint=cr)
    br = U(.002, *[chain([(x, 1.80 + .056 * math.cos(x * 13), .072 - abs(x) * .25), (x * 1.05, 1.86 - abs(x) * .32, .02), (x, 1.857 - abs(x) * .34, -.05), (x * .8, 1.79, -.108), (x * .7, 1.71, -.112), (x * .8, 1.62, -.1)], [.0085, .011, .011, .0105, .009, .006], .004) for x in (-.058, -.035, -.012, .012, .035, .058)])
    C.add('braids', br, (-.1, 1.58, -.14), (.1, 1.9, .11), lambda c: c.base('#1d1613') and None or c.mix(np.abs(np.sin(c.z * 260 + c.y * 260)) < .3, '#060405') and None, 'head', .005, 1.8)
    op = U(.0, box((0, 1.56, .12), (.035, .1, .1), .01))
    top(C, None, .034, (.1, .1, .11), .024, hem=.99, to=.9, opening=op, tamp=.018, detail=1.8, paint=lambda c: c.base(Y) and None or [c.mix(np.clip((-c.N[:, 1] - .1) * 3, 0, 1) * .45, YD), c.line(np.where((c.z > 0) & (np.abs(c.x) < .1) & (c.y < 1.47), c.x - .012 - (c.y - 1.2) * .16, 1), .0032), c.blood(9, .1, scale=16)] and None)
    cf = lambda S: armloc(C, S, Sub(cap((-.085, 0, 0), (.0, 0, 0), .1, .128), cap((-.03, 0, 0), (.1, 0, 0), .082, .118), .006)); C.add('cuff', cf('L'), *bb(V(*C.J['handL']) - FL[0] * .04, .2), lambda c: c.base('#f1ede2') and None or c.mix(np.linalg.norm((np.stack([np.abs(c.x), c.y, c.z], 1) - V(*C.J['handL'])) @ FL.T * V(0, 1, 1), axis=1) < .075, '#8f8a82') and None, 'foreL', .0075, 1.1, True)
    C.add('tog', U(0, *[U(.002, cap((-.035 + (y - 1.2) * .16, y, z), (.055 + (y - 1.2) * .16, y + .006, z), .0055), ell((.06 + (y - 1.2) * .16, y + .006, z), (.01, .009, .009)), ell((-.036 + (y - 1.2) * .16, y, z), (.009, .008, .009))) for y, z in ((1.44, .13), (1.35, .15), (1.26, .148), (1.17, .14))]), (-.08, 1.13, .08), (.14, 1.48, .18), '#16141a', ['spine', 'chest'], .0045, .8)
    C.add('collar', Sub(U(.01, cyl((0, 1.5, -.012), (0, 1.578, -.01), .08, .01)), U(.01, cap((0, 1.45, -.012), (0, 1.7, -.006), .066), box((0, 1.55, .1), (.02, .1, .08), .005))), (-.11, 1.48, -.12), (.11, 1.6, .1), Y, ['chest', 'neck'], .006, .8, power=3)
    beads(C, 'neckl', '#8d8478', [(-.07, 1.565, -.03), (-.082, 1.5, .06), (-.062, 1.38, .15), (0, 1.27, .168), (.062, 1.38, .15), (.082, 1.5, .06), (.07, 1.565, -.03), (0, 1.585, -.1), (-.07, 1.565, -.03)], .0105, ['chest', 'spine'], detail=1.3); C.add('pend', ell((0, 1.235, .172), (.023, .03, .009)), (-.04, 1.19, .15), (.04, 1.28, .19), '#eef0ea', 'spine', .004, .25, metal=1)
    fist(C, SKN, 'LR', 1.06); beads(C, 'brace', '#b9bcc6', [tuple(V(*C.J['handL']) + FL[1] * .046 * math.cos(t) + FL[2] * .036 * math.sin(t) + FL[0] * .012) for t in np.linspace(0, 6.28, 12)], .009, 'handL', detail=.7) if False else None
    bw = torso(1, .05); belt(C, '#1c1a21', U(.03, bw, ell((0, 1.0, -.008), (.17, .1, .13))), 1.045, .04, .012, bones=['hips', 'spine']); ribbon(C, 'sash', '#24222b', [(-.09, 1.03, .165), (-.12, .85, .2), (-.14, .66, .21), (-.16, .48, .19)], .042); ribbon(C, 'sash2', '#2d2b35', [(-.06, 1.03, .17), (-.07, .88, .21), (-.09, .72, .215)], .034); C.add('knot', U(.01, ell((-.075, 1.045, .175), (.035, .03, .022)), ell((-.075, 1.045, .185), (.016, .035, .016))), (-.13, .99, .13), (-.02, 1.1, .22), '#24222b', 'hips', .005, .4)
    coat(C, 'robe', Y, YD, 1.03, .5, 34, (.168, .132), (.27, .24), waves=6, wamp=.024, paint=lambda c, u, t: c.mix(np.clip(t - .3, 0, 1) * .25, YD) and None or c.blood(3, .28, scale=13, where=(t > .4)), ragged=.02, seed=2)
    pants(C, None, (.128, .135, .13, .062), .034, .14, n=5, low=1.6, detail=2, paint=lambda c: c.base('#dc9526') and None or c.blood(21, .42, scale=13, where=(c.x < 0) * (c.y < .62) * (c.y > .2)) and None)
    limb_ring(C, 'sock', '#c98722', 'shinL', 'footL', .97, .052, .03, 'shinL', True); shoes(C, '#26262c', '#17171c', '#1c1c21', '#e8a02c', '#e8a02c', '#e8a02c'); return C

def mortis():
    C = Char('mortis', skeleton(.2), tex=2048, tris=21500); SKN, G, GD = '#c9ccd2', '#4d7a6c', '#1f3a34'; F = Face()
    F.sym([(1.0, 1.5), (3.4, 2.3), (6.2, 1.5), (6.6, -.6), (4.4, -1.6), (3.6, -4.8), (3.0, -1.7), (1.2, -.9)], '#0c0a0e'); F.sym([(2.4, -2.6), (5.2, -1.8), (4.4, -6)], '#878c98', a=190)
    for m in (1, -1): F.eye(m, glow='#ff2a1e', open=.45, tilt=.45)
    F.stroke([(-.6, 1.9), (-.25, .3)], .24); F.stroke([(.6, 1.9), (.25, .3)], .24); F.nose('#3a3c46'); F.mouth('#23232b', frown=.7, w=2.3); F.ss([(1.6, -3.4), (2.6, -4.6), (2.7, -6)], .2, '#4a4d59'); F.stroke([(-3, 5.4), (0, 5.0), (3, 5.4)], .15, '#7c808c'); F.stroke([(0, -7.4), (0, -9)], .16, '#6a6d79')
    def hp(c): e = (c.rgb[:, 0] > .75) & (c.rgb[:, 1] < .5); c.em = np.where(e, 1., c.em); c.line(np.where((c.x > .0) & (c.y > 1.81), c.x - .03 - .15 * np.sin(c.y * 60) * .05, 1), .0013, '#6a6d79')
    head(C, SKN, F, .94, paint=hp)
    top(C, None, .012, (.06, .05, .045), .008, hem=.98, neckhole=.06, start=0., paint=lambda c: c.base('#3b3c45') and None or [c.mix(np.abs(np.mod(c.x * 1.0 + c.y * .8, .07) - .035) < .003, '#22232a')] and None, detail=.9, name='shirt', cut=lambda f: (lambda P: np.maximum(f(P), np.abs(P[:, 0]) - .2)))
    def om(c): c.base(G); c.mix(np.clip((-c.N[:, 1]) * 2, 0, 1) * .4, GD); c.mix((np.abs(c.x) < .2) * np.clip(.02 - np.abs(np.abs(c.x) - .075 - .06 * (c.y - 1.2)), 0, 1) * 90, '#15171b'); c.blood(5, .02)
    top(C, None, .04, (.105, .1, .115), .024, hem=1.0, to=.88, paint=om, detail=1.8, tamp=.014, opening=lambda P: np.maximum(np.abs(P[:, 0]) - .07 - .12 * np.clip(P[:, 1] - 1.25, 0, 1), .0 - P[:, 2]))
    col = lambda P: np.maximum(Sub(lambda Q: (np.sqrt((Q[:, 0] / (1 + 1.1 * np.clip(Q[:, 1] - 1.52, 0, 1))) ** 2 + (Q[:, 2] + .03) ** 2) - .105 - .16 * np.clip(Q[:, 1] - 1.5, 0, 1)), lambda Q: (np.sqrt((Q[:, 0] / (1 + 1.1 * np.clip(Q[:, 1] - 1.52, 0, 1))) ** 2 + (Q[:, 2] + .03) ** 2) - .092 - .16 * np.clip(Q[:, 1] - 1.5, 0, 1)), .002)(P), np.maximum(np.maximum(1.47 - P[:, 1], P[:, 1] - 1.69 - .5 * np.clip(P[:, 2], -.2, .05)), P[:, 2] - .055))
    C.add('collar', col, (-.26, 1.45, -.25), (.26, 1.74, .1), lambda c: c.base('#121317') and None or c.mix((c.N[:, 2] * -1 > .1) * (c.z < -.08), G) and None, ['chest', 'neck'], .0065, 1.4, power=3)
    ar = [(-.07, 1.56, -.05), (-.1, 1.5, .04), (-.07, 1.38, .13), (0, 1.29, .15), (.07, 1.38, .13), (.1, 1.5, .04), (.07, 1.56, -.05)]; beads(C, 'bd1', '#1d1c22', ar, .02, ['chest'], detail=1.6); beads(C, 'bd2', '#26242c', [(-.06, 1.55, -.04), (-.075, 1.51, .05), (-.05, 1.44, .115), (0, 1.4, .135), (.05, 1.44, .115), (.075, 1.51, .05), (.06, 1.55, -.04)], .017, ['chest'], detail=1.2)
    claw = dict(claw=True, nails='#0d0c10'); fist(C, '#aeb2bd', 'LR', 1.12, **claw); limb_ring(C, 'inner', '#141519', 'foreL', 'handL', .8, .056, .06, 'foreL', True, detail=.7)
    rb = U(.03, torso(1, .02), ell((0, 1.0, -.008), (.16, .1, .12))); belt(C, '#8e2430', rb, 1.06, .045, .012, bones=['hips', 'spine'], paint=lambda c: c.base('#8e2430') and None or [c.line(np.abs(c.y - 1.06 - .03 * np.sin(c.x * 12)) - .014, .0022)] and None)
    C.add('medal', U(.004, cyl((0, 1.065, .12), (0, 1.065, .155), .046, .008), torus((0, 1.065, .155), .034, .006, rot=(90, 0, 0))), (-.07, 1.0, .1), (.07, 1.13, .19), lambda c: c.base('#24242b') and None or [c.mix((np.hypot(c.x - .013, c.y - 1.075) < .006), '#ff3322', 1.), c.mix((np.hypot(c.x + .013, c.y - 1.075) < .006), '#ff3322', 1.), c.line(np.hypot(c.x, c.y - 1.05) - .014, .002, '#5d5f6b')] and None, 'hips', .005, .7, metal=1)
    ribbon(C, 'r1', '#a03340', [(.02, 1.03, .15), (.03, .84, .19), (.05, .64, .2), (.07, .46, .18)], .022); ribbon(C, 'r2', '#8e2430', [(-.02, 1.03, .15), (-.06, .82, .2), (-.12, .6, .2), (-.17, .4, .16)], .02)
    ribbon(C, 'tab', '#4b4d58', [(0, 1.02, .135), (0, .84, .165), (0, .62, .18), (0, .42, .175)], .085, taper=.05, paint=lambda c: c.mix(np.abs(np.abs(c.st[:, 1] - .5) - .42) < .03, '#8e2430') and None)
    coat(C, 'robe', '#466f62', '#1d2f2b', 1.05, .2, 34, (.175, .14), (.36, .36), rows=13, cols=34, waves=5, wamp=.026, paint=lambda c, u, t: c.mix(np.clip(.6 - t, 0, 1) * .3, '#5f9483') and None or c.blood(8, .3, scale=9, where=(t > .35)), ragged=.04, seed=5, tail=.06)
    def pt(c): c.base('#2a2a33'); c.line(np.where(c.z > 0, np.abs(c.x) - .13, 1), .002)
    pants(C, None, (.115, .115, .108, .064), .024, .15, paint=pt); pouch(C, 'cg', '#2f2f39', '#24242c', (.225, .68, .01), (.026, .085, .07), 'thighL', (0, 0, 3), mirror=True); limb_ring(C, 'sock', '#d5d7dc', 'shinL', 'footL', .97, .05, .03, 'shinL', True)
    shoes(C, '#d9dbe0', '#9a9da6', '#8b8e97', '#f0f1f4', '#eef0f3', '#2b2c33'); return C

def slain():
    C = Char('slain', skeleton(.2), tex=2048, tris=21000); N, ND, SKN = '#3b5378', '#1e2a42', '#a5714f'; F = Face()
    F.sym([(3.2, -1.6), (5.6, -1.2), (6.4, -4), (4.6, -5)], '#6f452f', a=110); F.eye(1, glow='#e6e6e0', tilt=.42, open=.5); F.eye(-1, '#22120c', tilt=.42, open=.5)
    for m in (1, -1): F.brow(m, '#0e0a0b', -.15, 1.05, .85)
    F.stroke([(-.6, 1.5), (-.25, .3)], .22); F.stroke([(.6, 1.5), (.25, .3)], .22); F.nose('#3a1d12')
    F.poly([(-6.9, 0), (-6.6, -2.5), (-4.6, -4.6), (-2.6, -4.2), (-1.2, -3.85), (0, -4.0), (1.2, -3.85), (2.6, -4.2), (4.6, -4.6), (6.6, -2.5), (6.9, 0), (8, -3), (5, -10), (0, -11.5), (-5, -10), (-8, -3)], '#120e10', False); F.poly([(-1.7, -4.75), (0, -4.6), (1.7, -4.75), (1.5, -5.6), (0, -5.9), (-1.5, -5.6)], '#7a4636'); F.stroke([(-1.8, -5.3), (0, -5.05), (1.8, -5.3)], .28)
    F.stroke([(3.9, 2.8), (3.4, .8)], .16, '#5c1612'); F.stroke([(3.3, -.6), (3.0, -2.6)], .2, '#5c1612'); F.stroke([(-4.6, -1.6), (-3.2, -2.6)], .22, '#8d1a17'); F.stroke([(-1.4, 4.6), (-.9, 2.2)], .2, '#8d1a17'); F.poly([(-2.2, 5.4), (-1.4, 5.2), (-1.5, 4), (-2.1, 4.4)], '#8d1a17')
    def hp(c): h = c.y > 1.803 - .12 * np.clip(.055 - c.z, 0, .25) * 1.6 + .0 * c.x; c.mix(h, '#14121a'); c.mix(h * (np.abs(noise(c.P, 130, 3, 1)) > .5) * .5, '#2c2a38'); c.mix((~h) * (c.y > 1.7) * (c.z < .045) * (np.abs(c.x) > .05) * (c.y > 1.76) * .7, '#1c1719')
    head(C, SKN, F, 1.04, paint=hp); cr = U(.012, *[ell((math.sin(a) * r, 1.846 - r * r * 6.5, -.012 + math.cos(a) * r * 1.2), (.024, .02, .024)) for r, k in ((.0, 1), (.035, 6), (.063, 10)) for a in np.linspace(0, 6.28, k, endpoint=False)]); C.add('crop', cr, (-.1, 1.78, -.11), (.1, 1.9, .11), '#17151e', 'head', .005, 1)
    top(C, None, .018, (.05, .05, .05), .006, hem=.965, neckhole=.06, name='shirt', detail=1, cut=lambda f: (lambda P: np.maximum(f(P), np.abs(P[:, 0]) - .2)), paint=lambda c: c.base('#1b1b21') and None or c.mix((c.y < 1.0) * (np.abs(np.mod(c.x, .012) - .006) < .0015), '#0c0c10') and None); hood(C, '#1f1f26')
    def om(c): c.base(N); c.mix(np.clip((c.y - 1.42) * 5, 0, 1) * .3, '#5975a3'); c.line(np.where((c.z > .05) & (c.y < 1.45), np.abs(c.x) - .098, 1), .0025); c.decal(text('DETECTIVE', '#121a2b'), (.128, 1.41), (.08, .016)); c.blood(12, .0)
    top(C, None, .046, (.093, .082, .072), .018, hem=1.0, to=.98, paint=om, detail=1.6, tamp=.012, opening=lambda P: np.maximum(np.abs(P[:, 0]) - .06 - .16 * np.clip(P[:, 1] - 1.28, 0, 1), -P[:, 2]))
    lp = sym(U(.003, box((.115, 1.44, .148), (.042, .075, .007), .006, (-16, 22, -16)), box((.105, 1.545, .06), (.02, .035, .07), .008, (0, 14, -24)))); C.add('lapel', lp, (-.24, 1.3, -.04), (.24, 1.62, .22), '#48638f', 'chest', .006, 1); C.add('collB', Sub(cyl((0, 1.52, -.03), (0, 1.6, -.045), .125, .01), U(0, cyl((0, 1.4, -.03), (0, 1.8, -.045), .108), lambda P: .0 - P[:, 2])), (-.16, 1.49, -.2), (.16, 1.63, .02), '#48638f', ['chest', 'neck'], .006, .8, power=3)
    limb_ring(C, 'cuffs', ND, 'foreL', 'handL', .86, .083, .016, 'foreL', True); coat(C, 'tails', N, ND, 1.03, .34, 20, (.172, .14), (.285, .3), rows=12, cols=32, waves=4, wamp=.02, paint=lambda c, u, t: c.blood(6, .4, scale=10, where=np.clip((t - .55) * 5, 0, 1)) and None or c.line(np.where(t < .35, np.abs(np.abs(u - .5) - .29) - .035, 1), .004), ragged=.03, seed=8, tail=.05)
    beads(C, 'chainn', '#c9ccd6', [(-.06, 1.55, .04), (-.05, 1.42, .135), (0, 1.3, .152), (.05, 1.42, .135), (.06, 1.55, .04)], .0055, ['chest'], detail=.8); bg = U(.004, box((0, 1.265, .15), (.03, .042, .006), .01), box((0, 1.268, .157), (.02, .028, .006), .012)); C.add('badge', bg, (-.05, 1.2, .12), (.05, 1.33, .18), lambda c: c.base('#17171c') and None or [c.mix((np.hypot(c.x / .021, (c.y - 1.268) / .029) < 1), '#e0b64b'), c.mix(np.hypot(c.x, c.y - 1.268) < .009, '#4c6fa8'), c.line(np.hypot(c.x, c.y - 1.268) - .009, .0015)] and None, 'chest', .004, .5, metal=1)
    fist(C, SKN, 'LR', 1.05); pistol(C, 'R'); pants(C, None, (.108, .102, .094, .066), .022, .12, paint=lambda c: c.base('#272b3b') and None or c.blood(4, .3, scale=18, where=(c.y < .45)) and None); belt(C, '#141419', U(.03, torso(1, .022), ell((0, 1.0, -.008), (.155, .1, .116))), .99, .016)
    shoes(C, '#e2b32f', '#2a3553', '#1e2740', '#eef0f2', '#1b2238', '#2a3553'); return C

def zombi():
    C = Char('zombi', skeleton(.2), tex=2048, tris=21500); BK, R, SKN = '#26262d', '#a5231f', '#a06d4c'; F = Face()
    F.poly([(-.6, 1.8), (-1.6, 0), (-1.0, -3), (-2.2, -5), (-2, -9), (-9, -9), (-9, 6), (-3, 6.5)], '#7e1c1c'); rng = np.random.default_rng(3)
    for i in range(16): x, y = -rng.uniform(2.2, 7), rng.uniform(-8, 5.5); a = rng.uniform(-1, .3); l = rng.uniform(1, 2.6); F.stroke([(x, y), (x + math.cos(a) * l * .5, y + math.sin(a) * l * .5 + .2), (x + math.cos(a) * l, y + math.sin(a) * l)], .3, rng.choice(['#c9413a', '#3a0b0d', '#d8685a', '#3a0b0d']))
    F.poly([(-1.4, -3.9), (-5.0, -3.4), (-5.6, -5.4), (-1.6, -6.2)], '#1a0506')
    for i in range(6): F.poly([(-1.7 - i * .62, -4.0 + i * .06), (-1.2 - i * .62, -4.0 + i * .06), (-1.25 - i * .62, -4.9), (-1.65 - i * .62, -4.9)], '#e6dcc0', False); F.poly([(-1.7 - i * .62, -5.05), (-1.2 - i * .62, -5.05), (-1.25 - i * .62, -5.8), (-1.65 - i * .62, -5.8)], '#cfc3a4', False)
    F.nose('#3a1c10'); F.stroke([(-.9, -5.3), (.4, -5.1), (1.8, -5.5)], .26, '#3a1c10'); F.brow(1, '#120d0d', .3, .8, .7); F.poly([(-.6, -4.3), (1, -4.0), (2.6, -4.5), (2.5, -4.9), (.9, -4.55), (-.6, -4.7)], '#120d0d'); F.poly([(-1, -6.2), (.9, -6.4), (2.3, -6.1), (2, -8.8), (0, -10), (-1.6, -8.6)], '#120d0d'); F.stroke([(-.9, 5), (-1.5, 1.5)], .25, '#2a0708')
    def hp(c): hl = 1.806 - .42 * np.clip(.045 - c.z, 0, .06) - .55 * np.clip(-c.z - .015, 0, .12); h = c.y > hl; rot = (c.x < -.035) & (~h); c.mix(rot * (c.z < .07), '#7e1c1c'); c.mix(rot * (np.abs(noise(c.P, 70, 2, 2)) < .14) * (c.z < .07), '#2a0708'); c.mix(h, '#17151a'); c.mix(h * (np.abs(np.sin(c.x * 330 + c.y * 60)) < .28), '#38343f')
    head(C, SKN, F, 1.0, paint=hp); C.add('bun', U(.015, ell((0, 1.835, -.118), (.032, .032, .03)), ell((0, 1.82, -.075), (.07, .045, .05)), cap((.01, 1.86, -.12), (.03, 1.885, -.15), .01, .002), cap((-.01, 1.86, -.12), (-.02, 1.89, -.14), .01, .002)), (-.1, 1.74, -.18), (.12, 1.92, .1), lambda c: c.base('#17151a') and None or c.mix(np.abs(np.sin(c.x * 330 + c.y * 60)) < .25, '#38343f') and None, 'head', .005, 1.1)
    gl = U(.004, sym(ell((.034, 1.738, .087), (.029, .0185, .016), (0, 22, 0))), box((0, 1.744, .099), (.02, .005, .005), .003), sym(box((.071, 1.744, .036), (.005, .006, .048), .003, (0, -6, 0)))); C.add('shades', gl, (-.1, 1.7, -.02), (.1, 1.78, .13), lambda c: c.base('#141318') and None or [c.mix((np.hypot((np.abs(c.x) - .034) / .026, (c.y - 1.738) / .0145) < 1) * (c.z > .07), '#ff2417', .85), c.mix((np.hypot((np.abs(c.x) - .043) / .007, (c.y - 1.745) / .004) < 1) * (c.z > .07), '#ffd0b8', 1.)] and None, 'head', .004, 1, metal=1)
    def tp(c): c.base(BK); c.line(np.where(c.z > .02, c.x, 1), .003); c.line(np.where((c.z > .02) & (np.abs(c.x) < .17), c.y - 1.13 - .3 * np.abs(np.abs(c.x) - .08), 1), .0022); c.line(np.where(np.abs(c.x) < .2, c.y - 1.385, 1), .0022); c.mix((np.abs(c.x) > .45) * (c.x < 0) * .9, '#6d1916')
    top(C, None, .03, (.088, .077, .062), .018, hem=.985, paint=tp, tamp=.013, detail=1.6); hood(C, '#212127'); bd = torso(1, .042)
    for i, m in enumerate((1, -1)): strap(C, f's{i}', '#17171c', bd, (.115 * m, 1.52, 0), (.135 * m, 1.12, 0), .019, .009)
    C.add('ches', lambda P: np.maximum(np.maximum(grow(bd, .008)(P), -bd(P)), np.maximum(np.abs(P[:, 1] - 1.405) - .01, np.maximum(np.abs(P[:, 0]) - .12, -P[:, 2]))), (-.14, 1.37, .05), (.14, 1.44, .22), '#17171c', 'chest', .005, .4); C.add('clip', box((0, 1.405, .158), (.024, .017, .009), .004), (-.04, 1.37, .12), (.04, 1.44, .19), '#8b8e98', 'chest', .004, .25, metal=1)
    C.add('pack', U(.012, box((0, 1.34, -.2), (.12, .16, .055), .03), box((0, 1.27, -.255), (.09, .075, .025), .015)), (-.15, 1.15, -.3), (.15, 1.53, -.12), lambda c: c.base('#1e1e24') and None or [c.line(c.y - 1.4, .003), c.line(np.abs(c.x) - .06, .0025)] and None, 'chest', .0085, .9)
    hp2 = U(.03, torso(1, .034), ell((0, 1.0, -.008), (.15, .1, .114))); belt(C, '#17171c', hp2, .995, .024, .012, buckle=('#7d808a', .15))
    def pt(c): c.base(R); c.mix(noise(c.P, 24, 8, 2) > .3, '#6e1512'); c.mix((noise(c.P, 30, 18, 2) > .5) * (c.y < .5), '#360a0b')
    pants(C, None, (.112, .108, .1, .06), .024, .13, paint=pt); limb_ring(C, 'ls1', '#17171c', 'thighL', 'shinL', .3, .122, .014, 'thighL', True, tilt=(0, 0, 3)); limb_ring(C, 'ls2', '#17171c', 'thighL', 'shinL', .55, .12, .014, 'thighL', True, tilt=(0, 0, 3))
    pouch(C, 'rg', '#1c1c22', '#3f4149', (.21, .79, .02), (.034, .1, .055), 'thighL', (0, 0, 3), mirror=True); pouch(C, 'hp', '#1c1c22', '#2a2b32', (.18, .97, -.02), (.028, .06, .05), 'hips', mirror=True); kneepad(C, '#8b8d94', '#33343a', .13, 1.08, style='round')
    fist(C, '#1b1b21', 'LR', 1.1, paint=lambda c: c.mix(np.abs(np.mod(c.y * 60, 1) - .5) < .06, '#3a3a44') and None); rifle(C, 'R'); shoes(C, '#202026', '#141419', '#141419', '#b9bbc2', '#0f0f13', '#8c1d1a'); return C

def blackout():
    C = Char('blackout', skeleton(.198), tex=2048, tris=20000); BK = '#26242b'; F = Face()
    for m in (1, -1): F.poly([(m * a, b) for a, b in ((1.2, .3), (2.6, 1.35), (4.6, 1.3), (5.3, .2), (4.0, -1.0), (2.2, -.9))], '#9a6a48'); F.eye(m, '#2a170e', tilt=.35, open=.6); F.stroke([(m * a, b) for a, b in ((1.2, .3), (2.6, 1.4), (4.6, 1.35), (5.4, .2))], .4); F.stroke([(m * a, b) for a, b in ((1.2, .2), (2.2, -1.0), (4.0, -1.1), (5.4, .2))], .3)
    F.poly([(-2.2, -4.7), (0, -4.2), (2.2, -4.7), (1.7, -6.1), (0, -6.5), (-1.7, -6.1)], '#7a4a37'); F.poly([(-1.6, -4.95), (0, -4.7), (1.6, -4.95), (1.2, -5.6), (0, -5.75), (-1.2, -5.6)], '#1a0a0a'); F.poly([(-1.35, -5.0), (1.35, -5.0), (1.15, -5.25), (-1.15, -5.25)], '#ece6da', False); F.stroke([(-2.3, -4.8), (0, -4.15), (2.3, -4.8)], .3); F.stroke([(-2.2, -4.8), (-1, -6.4), (1, -6.4), (2.2, -4.8)], .26)
    f = U(.03, ell((0, 1.768, -.014), (.082, .099, .102)), cap((-.036, 1.668, .03), (.036, 1.668, .03), .03), cap((-.012, 1.645, .062), (.012, 1.645, .062), .025), cap((0, 1.745, .09), (0, 1.706, .1), .01, .014), cap((0, 1.68, -.01), (0, 1.58, -.012), .066, .078)); f = Sub(f, sym(ell((.032, 1.738, .1), (.024, .013, .012))), .01)
    def bp(c): c.base('#201d22'); k = np.abs(np.mod(c.y * 90, 1) - .5) < .1; c.mix(k * (c.y > 1.8), '#4a434a'); c.mix(k * (c.y < 1.8) * .5, '#38333a'); c.decal(F.im, (0, 1.735), (.22, .28), lim=.1)
    C.add('head', f, (-.13, 1.54, -.14), (.13, 1.89, .14), bp, ['head', 'head', 'neck'], .0045, 2.6, ink=.4, power=4, tex=2.3)
    puff = lambda P: .017 * np.abs(np.sin((P[:, 1] - 1.0) * 3.1416 / .078)) ** .6 * (np.abs(P[:, 0]) < .3)
    aL, fL, hL = V(*C.J['armL']), V(*C.J['foreL']), V(*C.J['handL']); u = FL[0]
    def ap(P): t = (np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1) - aL) @ u; w = np.clip((np.abs(P[:, 0]) - .2) * 14, 0, 1); return .017 * np.abs(np.sin(t * 3.1416 / .082)) ** .6 * w + puff(P) * (1 - w)
    t = U(.06, torso(1.02, .05), sleeve(C, (.088, .08, .066), .004)); t = U(.06, torso(1.02, .046), sym(sleeve(C, (.088, .08, .066), .004))); jk = Sub(Sub(disp(t, ap), cap((0, 1.5, 0), (0, 1.75, -.01), .07), .012), lambda P: P[:, 1] - 1.0, .012); jk = Sub(jk, lambda P: np.maximum(np.abs(P[:, 0]) - .045 - .1 * np.clip(P[:, 1] - 1.2, 0, 1), .03 - P[:, 2]), .01)
    def jp(c): c.base('#4b454f'); y = np.where(np.abs(c.x) < .23, np.mod((c.y - 1.0) / .078, 1), .5); t_ = np.mod(((np.stack([np.abs(c.x), c.y, c.z], 1) - aL) @ u) / .082, 1); q = np.where(np.abs(c.x) < .23, y, t_); d = np.minimum(q, 1 - q); c.line(d, .06); c.mix((d > .3) * np.clip(c.N[:, 1] * 2, 0, 1) * .5, '#8d8290')
    C.add('puffer', jk, (-.72, .97, -.24), (.72, 1.6, .26), jp, ARMB, .0085, 1.9, metal=.35); C.add('puffc', Sub(Sub(U(.01, torus((0, 1.545, -.012), .092, .032, (1, 1.2, 1)), torus((0, 1.59, -.012), .09, .026)), cap((0, 1.4, -.01), (0, 1.8, -.01), .078), .008), box((0, 1.57, .1), (.032, .1, .07), .01), .01), (-.15, 1.49, -.16), (.15, 1.64, .14), '#4b454f', ['chest', 'neck'], .0065, 1, power=3, metal=.35)
    top(C, None, .024, (.05, .05, .05), .006, hem=.975, neckhole=.06, name='zip', detail=.9, cut=lambda f: (lambda P: np.maximum(f(P), np.abs(P[:, 0]) - .2)), paint=lambda c: c.base('#19181d') and None or c.line(np.where(c.z > 0, c.x, 1), .003, '#9a959e') and None); C.add('zc', Sub(cyl((0, 1.5, -.01), (0, 1.6, -.005), .08, .008), cap((0, 1.4, -.01), (0, 1.8, -.0), .066)), (-.1, 1.48, -.11), (.1, 1.62, .1), lambda c: c.base('#19181d') and None or c.line(np.where(c.z > 0, c.x, 1), .003, '#9a959e') and None, ['chest', 'neck'], .006, .6, power=3)
    limb_ring(C, 'rib', '#19181d', 'foreL', 'handL', .94, .056, .02, 'foreL', True); fist(C, '#8d5d3f', 'LR', 1.05); pistol(C, 'R', '#b79c78', '#2a2420')
    def pt(c): c.base('#2b2832'); s = np.where(np.abs(c.x) > .1, c.z - .0, 1); c.mix((np.abs(s) < .016) * (np.abs(c.N[:, 0]) > .5), '#d8c6a6'); c.line(np.where(np.abs(c.N[:, 0]) > .5, np.abs(s) - .016, 1), .002); n = noise(c.P * V(1, .45, 1), 30, 9, 2); c.mix(np.clip((n - .5) * 9, 0, 1) * .6, '#5d5661')
    pants(C, None, (.115, .114, .11, .075), .026, .11, paint=pt, n=6); shoes(C, '#201f25', '#15141a', '#6d6a72', '#b8b4bb', '#121116', '#cfcbd2', high=False); return C

def hellchain():
    C = Char('hellchain', skeleton(.205), tex=2048, tris=22000); OR, BK = '#c8371f', '#23272a'; F = Face()
    F.sym([(.5, 2.8), (3.4, 4.4), (4.4, 2.6), (6.2, 2.6), (5.8, .4), (7, -1.6), (4.8, -1.2), (4.2, -4.2), (3, -1.7), (1.4, -1.0)], '#2c3a36'); F.sym([(1.2, .2), (2.8, 1.5), (6.0, 2.4), (5.2, .2), (3.2, -.75)], '#8dff5e'); F.sym([(1.9, .3), (3.0, .95), (5.0, 1.6), (4.3, .2), (3.2, -.3)], '#f2ffe2'); F.sym([(.7, -5), (2.2, -4.4), (3.4, -5.6), (2, -5.2)], '#2c3a36')
    def hp(c): g = c.rgb[:, 1] > .6; c.em = np.where(g, 1., c.em)
    head(C, '#08090b', F, 1.0, paint=hp, ears=False); hood(C, '#b4b7c0', True, paint=lambda c: c.base('#b4b7c0') and None or [c.mix((c.z > .0) * (((c.x / .079) ** 2 + ((c.y - 1.755) / .108) ** 2) < .92) * (c.N[:, 2] < .6), '#0a0b0d')] and None)
    def sp(c):
        c.base('#b9bcc5'); r = np.zeros(len(c.P), bool); rng = np.random.default_rng(6)
        for i in range(9): x = -.12 + i * .03 + rng.uniform(-.006, .006); y0 = 1.44 - rng.uniform(0, .06); L = rng.uniform(.12, .36); w = rng.uniform(.006, .015); r |= (np.abs(c.x - x - .012 * np.sin(c.y * 30 + i)) < w * np.clip((c.y - y0 + L) * 7, .25, 1.2)) & (c.y < y0) & (c.y > y0 - L)
        r |= (np.abs(c.x) < .115) & (np.abs(c.y - 1.425 - .02 * np.sin(c.x * 60)) < .024); c.mix(r * (c.z > .02), '#111215')
    top(C, None, .026, (.05, .05, .05), .006, hem=.935, neckhole=.06, name='hoodie', detail=1.2, tamp=.014, paint=sp, cut=lambda f: (lambda P: np.maximum(f(P), np.abs(P[:, 0]) - .21))); C.add('cords', sym(cap((.04, 1.5, .118), (.05, 1.3, .16), .0055, .007)), (-.08, 1.27, .08), (.08, 1.53, .19), '#d7dae0', 'chest', .0045, .4)
    def om(c): c.base(BK); e = np.abs(c.x) - .078 - .1 * np.clip(c.y - 1.2, -.2, .4); f_ = c.z > .03; c.mix(f_ * (np.abs(e - .012) < .014), OR); c.line(np.where(f_, e - .027, 1), .0024); c.mix((c.y < 1.03) * 1., OR); c.line(c.y - 1.03, .0025); c.mix((np.abs(c.x - .16) < .035) * (np.abs(c.y - 1.38 + (c.x - .16) * .5) < .005) * f_, OR); c.mix(np.clip((c.y - 1.44) * 6, 0, 1) * .4, '#3f4a4e')
    top(C, None, .052, (.108, .1, .085), .024, hem=1.0, to=.93, paint=om, detail=1.7, tamp=.015, opening=lambda P: np.maximum(np.abs(P[:, 0]) - .075 - .1 * np.clip(P[:, 1] - 1.2, -.2, .4), .01 - P[:, 2]))
    col = sym(U(.006, box((.135, 1.555, .035), (.012, .075, .085), .008, (8, 20, -24)), cap((.15, 1.63, .06), (.17, 1.68, .075), .012, .002))); C.add('collar', col, (-.26, 1.44, -.1), (.26, 1.72, .17), OR, 'chest', .006, 1.1)
    coat(C, 'cape', '#22282b', OR, 1.03, .3, 48, (.18, .15), (.36, .4), rows=13, cols=32, waves=5, wamp=.026, ragged=.09, seed=3, tail=.08, paint=lambda c, u, t: c.mix((np.minimum(u, 1 - u) < .035), OR) and None or c.mix((t > .955), OR))
    fist(C, '#1a1b20', 'L', 1.12); fist(C, '#17181c', 'R', 1.2); o, Fr = arm_frame(C, 'R'); g = [cap((-.2, 0, 0), (.0, 0, 0), .078, .066)]
    for i in range(4):
        for j in range(5): a = -math.pi / 2 + (j - 2) * .75 + (i % 2) * .37; d = V(0, math.cos(a + math.pi / 2 * 0) * 1, math.sin(a)); p0 = V(-.18 + i * .052, 0, 0) + d * .062; g.append(cap(tuple(p0), tuple(p0 + d * .062 + V(-.012, 0, 0)), .014, .0015))
    def gp(c): q = (c.P - V(*o)) @ Fr.T; r = np.hypot(q[:, 1], q[:, 2]); c.base('#a5251a'); c.mix(np.clip((r - .08) * 300, 0, 1), '#c3c8d2', mt=1.); c.line(r - .081, .0025); c.line(np.where(r < .08, np.mod(q[:, 0], .052) - .026, 1), .0018)
    C.add('gaunt', loc(C.J['handR'], Fr, U(.004, *g)), *bb(V(*C.J['handR']) - Fr[0] * .09, .23), gp, 'foreR', .0058, 2); blade(C, 'R', .62, col='#4a5558', edge='#aab4b8', grip='#2a2d31', guard='#3b4044', kind='cleaver', blood=True, thick=.007)
    def links(pts, r=.024, w=.0062):
        p = bez(pts, 30); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); n = int(L[-1] / (r * 1.55)); q = np.stack([np.interp(np.linspace(0, L[-1], n + 1), L, p[:, i]) for i in range(3)], 1); fs = []
        for i in range(n):
            a, b = q[i], q[i + 1]; d = (b - a) / np.linalg.norm(b - a); s = np.cross(d, V(0, 0, 1) if abs(d[2]) < .8 else V(1, 0, 0)); s /= np.linalg.norm(s); s = s if i % 2 else np.cross(d, s); a2, b2 = a - d * r * .25, b + d * r * .25; fs += [cap(tuple(a2 + s * r * .5), tuple(b2 + s * r * .5), w), cap(tuple(a2 - s * r * .5), tuple(b2 - s * r * .5), w), cap(tuple(a2 + s * r * .5), tuple(a2 - s * r * .5), w), cap(tuple(b2 + s * r * .5), tuple(b2 - s * r * .5), w)]
        return U(0, *fs)
    C.add('chainN', links([(-.12, 1.52, .06), (-.09, 1.47, .13), (0, 1.445, .165), (.09, 1.47, .13), (.12, 1.52, .06)]), (-.19, 1.38, .0), (.19, 1.58, .22), '#8f97a3', 'chest', .0045, 1.2, metal=1); C.add('chainH', links([(-.16, .98, .07), (-.215, .82, .09), (-.225, .7, .05), (-.2, .84, -.02), (-.165, .97, -.05)]), (-.29, .62, -.1), (-.1, 1.03, .16), '#8f97a3', ['hips', 'thighR'], .0048, 1.3, metal=1)
    pants(C, None, (.115, .114, .104, .056), .026, .17, paint=lambda c: c.base('#38443a') and None or c.mix(np.clip((c.y - .8) * 3, 0, 1) * .3, '#4d5c4e') and None); C.add('drw', U(0, cap((.02, .99, .13), (.03, .83, .15), .006), cap((-.02, .99, .13), (-.028, .8, .15), .006)), (-.05, .78, .1), (.05, 1.0, .18), '#101214', 'hips', .0045, .3)
    limb_ring(C, 'sock', '#c9ccd4', 'shinL', 'footL', .93, .05, .045, 'shinL', True); shoes(C, '#c7cad2', '#24262b', '#7f838d', '#e6e8ec', '#d5d8de', '#e0502e', 1.2); return C
HEROES = dict(volt=volt, titan=titan, saffron=saffron, mortis=mortis, slain=slain, zombi=zombi, blackout=blackout, hellchain=hellchain)
if __name__ == '__main__':
    from clan import CLAN
    from props import PROPS
    ALL = {**HEROES, **CLAN, **PROPS}; out = sys.argv[1]
    for n in sys.argv[2:] or ALL: ALL[n]().build(out)
