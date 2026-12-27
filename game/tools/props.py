"""Special props: skull, giant palm, and the centipede (head, segment, leg)."""
from body import *
def P0(name, tris, tex=512): return Char(name, skeleton(), tex=tex, tris=tris)
def skull():
    C = P0('skull', 2600); f = U(.05, ell((0, .1, -.02), (.2, .21, .24)), ell((0, -.06, .1), (.13, .12, .12)), sym(ell((.12, -.0, .12), (.06, .05, .06)))); f = Sub(f, sym(ell((.085, .03, .21), (.062, .058, .09), (0, 0, -14))), .02); f = Sub(f, U(.01, sym(cap((.016, -.05, .24), (.02, -.085, .24), .017))), .01)
    jaw = U(.03, cap((-.075, -.2, .12), (.075, -.2, .12), .04), sym(cap((.08, -.2, .11), (.125, -.06, .0), .03))); f = Sub(U(.02, f, jaw), box((0, -.135, .16), (.1, .012, .1), .005), .008)
    def p(c): c.base('#d9d2ba'); t = (np.abs(c.y + .135) < .045) * (c.z > .1) * (np.abs(c.x) < .1); c.mix(t * (np.abs(np.mod(c.x, .03) - .015) > .012), '#1a1216'); e = np.hypot((np.abs(c.x) - .085) / .06, (c.y - .03) / .056); c.mix((e < 1) * (c.z > .05), '#0b140c'); c.mix((e < .45) * (c.z > .02), '#8dff5e', 1.); c.line(np.abs(noise(c.P, 16, 3, 1)) * .1 + (c.y < .1), .003)
    C.add('s', f, (-.3, -.3, -.32), (.3, .36, .32), p, 'hips', .012); return C
def palm():
    C = P0('palm', 3200); fs = [box((0, 0, 0), (.42, .45, .12), .1), chain([(.34, -.3, .02), (.6, -.05, .1), (.66, .22, .14)], [.15, .125, .1], .05)]
    for i, x in enumerate((-.32, -.11, .1, .3)): L = (.62, .78, .84, .74)[3 - i]; fs.append(chain([(x, .38, 0), (x * 1.12, .38 + L * .5, .03), (x * 1.18, .38 + L, .08)], [.115, .108, .085], .03))
    f = U(.06, *fs, sym(ell((.2, -.2, .08), (.2, .22, .12)))); 
    def p(c): c.base('#f0b32c'); c.mix(np.clip(c.N[:, 2], 0, 1) * .4, '#ffe08a'); [c.line(np.where(c.z > .05, d, 1), .012, '#8a4c08') for d in (c.y - .12 - .3 * c.x, c.y + .02 - .5 * c.x, np.hypot(c.x - .32, c.y + .3) - .3)]; [c.line(np.where((c.y > .4), c.y - y - .1 * np.abs(c.x), 1), .01, '#8a4c08') for y in (.62, .88)]; r = np.hypot(c.x, c.y + .02); c.mix((np.abs(r - .16) < .014) * (c.z > .05), '#fff6cf', 1.); c.mix((r < .05) * (c.z > .05), '#fff6cf', 1.); c.em = np.maximum(c.em, .25)
    C.add('p', f, (-.62, -.62, -.25), (.86, 1.4, .3), p, 'hips', .028); return C
RED, SH, GL = '#5a1f24', '#241a26', '#8f6bff'
def mhead():
    C = P0('mhead', 6500, 1024); f = U(.12, ell((0, .1, 0), (.72, .42, .8)), ell((0, .0, .55), (.5, .3, .45)), sym(ell((.42, .25, .1), (.3, .22, .5)))); f = disp(f, lambda P: .03 * np.abs(np.sin(P[:, 2] * 9)) * (P[:, 1] > .1)); f = Sub(f, box((0, -.12, .95), (.3, .07, .5), .05), .05)
    def p(c): c.base(SH); c.mix(np.clip((c.y - .1) * 4, 0, 1) * .8, RED); c.line(np.where(c.y > .05, np.mod(c.z, .35) - .17, 1), .014); [c.mix((np.hypot(np.abs(c.x) - x, (c.y - y) * 1.6, ) < r) * (c.z > .25), GL, 1.) for x, y, r in ((.3, .2, .1), (.47, .13, .06), (.17, .29, .055))]; c.mix((np.hypot(c.x, c.y - .36) < .1) * 1., '#d9c8ff', 1.); c.line(np.hypot(c.x, c.y - .36) - .11, .02); c.mix((np.abs(c.x) < .28) * (np.abs(c.y + .12) < .09) * (c.z > .4), '#4b0f1a')
    C.add('h', f, (-1, -.5, -1), (1, .75, 1.2), p, 'hips', .04, 2)
    C.add('mand', sym(chain([(.36, -.1, .6), (.72, -.16, 1.0), (.62, -.2, 1.45), (.16, -.2, 1.62)], [.17, .15, .1, .012], .06)), (-1, -.5, .3), (1, .2, 1.8), lambda c: c.base('#c9a24e') and None or c.mix(np.clip((c.z - 1.0) * 2.5, 0, 1), '#f3e6bd') and None, 'hips', .03, 1.4, metal=.8)
    C.add('teeth', U(0, *[cap((x, -.02, .93), (x * .9, -.17, 1.0), .035, .003) for x in np.linspace(-.24, .24, 7)], *[cap((x, -.22, .9), (x * .9, -.09, .96), .03, .003) for x in np.linspace(-.2, .2, 6)]), (-.35, -.3, .8), (.35, .1, 1.1), '#efe3c0', 'hips', .014, .8)
    C.add('ant', sym(chain([(.25, .4, .55), (.5, .95, .9), (.95, 1.25, .75), (1.4, 1.2, .2)], [.05, .035, .025, .006], .02)), (-1.55, .3, .1), (1.55, 1.4, 1.1), '#a23a30', 'hips', .025, .9); C.add('hrn', sym(chain([(.5, .4, -.1), (.78, .78, -.3), (.8, 1.1, -.65)], [.12, .08, .01], .04)), (-1, .25, -.9), (1, 1.25, .1), '#d9cba0', 'hips', .03, .8); return C
def mseg():
    C = P0('mseg', 2600); f = U(.1, ell((0, .05, 0), (.8, .42, .62)), sym(ell((.55, .1, -.05), (.32, .26, .5)))); f = U(.03, f, sym(cap((.62, .2, -.1), (1.02, .5, -.5), .11, .008)), cap((0, .4, .0), (0, .82, -.5), .12, .008))
    def p(c): c.base(SH); t = c.y > .02; c.mix(t * .85, RED); c.line(np.where(t, np.abs(c.x) - .3, 1), .018); c.mix(t * (np.abs(np.abs(c.x) - .3) < .05) * (np.abs(c.z - .05) < .16), GL, 1.); c.line(np.where(t, c.z - .3, 1), .02); c.mix((c.y > .5) + (np.abs(c.x) > .86), '#d9cba0'); c.mix((c.y < -.05) * (np.abs(np.mod(c.z, .2) - .1) < .03), '#7a4a3a')
    C.add('s', f, (-1.1, -.5, -.75), (1.1, .9, .75), p, 'hips', .04); return C
def mleg():
    C = P0('mleg', 520, 256); C.add('l', chain([(0, 0, 0), (.55, .42, .05), (1.15, .1, .1), (1.55, -.75, .1)], [.13, .11, .085, .012], .05), (-.2, -.85, -.2), (1.7, .6, .3), lambda c: c.base('#a5402f') and None or [c.mix(np.clip((c.x - 1.0) * 3, 0, 1), '#e0a84a'), c.line(np.abs(c.x - .6) - .02, .015), c.line(np.abs(c.x - 1.15) - .02, .015)] and None, 'hips', .035); return C
PROPS = dict(skull=skull, palm=palm, mhead=mhead, mseg=mseg, mleg=mleg)
