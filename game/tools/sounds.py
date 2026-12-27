"""Builds the game's sound effects by layering public-domain (CC0) recordings from the FSD50K collection.
sounds.py <folder with NNN.wav recordings> <out folder>   -> sfx.mp3 (every sound in a row) + sfx.json (where each one is)
A layer is (recording, part): the part's loudest moment is lined up with `at` seconds.
"""
import json, subprocess, sys
from math import gcd
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt
R = 44100; rng = np.random.default_rng(8); SRC = sys.argv[1]; OUT = sys.argv[2]; used = set(); cache = {}

def rec(k):
    if k not in cache:
        r, x = wavfile.read(f'{SRC}/{k}.wav'); x = x.astype(np.float32) / (32768. if x.dtype == np.int16 else 2147483648. if x.dtype == np.int32 else 1.)
        if x.ndim > 1: x = x.mean(1)
        if r != R: g = gcd(r, R); x = resample_poly(x, R // g, r // g)
        cache[k] = x
    used.add(k); return cache[k]
def cut(x, f, kind): return sosfilt(butter(2, f, kind, fs=R, output='sos'), x)
def peak(x, n=220): e = np.sqrt(np.convolve(x * x, np.ones(n) / n, 'same')); return int(np.argmax(e)), e
def T(d): return np.arange(int(d * R)) / R

def L(k, at=.012, pre=.012, dur=.4, g=1., rate=1., hp=0, lp=0, fade=.5, frm=None, rev=False, near=None):
    """one recording. pre/dur: seconds kept before/after its loudest moment; frm: start here instead; near: loudest moment around this time"""
    x = rec(k)
    if frm is not None: x = x[int(frm * R):int((frm + pre + dur) * R)].copy(); p = int(pre * R)
    else:
        if near is not None: a = int(max(0, near - .12) * R); p = a + peak(x[a:a + int(.24 * R)])[0]
        else: p = peak(x)[0]
        a = max(0, p - int(pre * R)); x = x[a:p + int(dur * R)].copy(); p -= a
    if rev: x = x[::-1].copy(); p = len(x) - 1 - p
    if rate != 1: x = np.interp(np.arange(0, len(x) - 1, rate), np.arange(len(x)), x); p = int(p / rate)
    if hp: x = cut(x, hp, 'high')
    if lp: x = cut(x, lp, 'low')
    x = x - x.mean() * (not hp); m = peak(x)[1].max() + 1e-9; x = x / m * .35 * g; i = min(len(x), int(.003 * R)); x[:i] *= np.linspace(0, 1, i); f = max(1, int(len(x) * fade)); x[-f:] *= np.linspace(1, 0, f) ** 1.6
    return x, int(at * R) - p
def sub(f0, f1, d, g=1., at=.0, bend=.05):  # the chest thump under a hit
    t = T(d); f = f1 + (f0 - f1) * np.exp(-t / bend); return np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-t / (d * .32)) * np.minimum(1, t / .002) * .6 * g, int(at * R)
def ring(fs, d, g=1., at=0., vib=0):  # the clean glint of a blade
    t = T(d); x = sum(np.sin(2 * np.pi * f * t * (1 + vib * .002 * np.sin(38 * t)) + i) / (1 + i * .6) for i, f in enumerate(fs)); return x * np.exp(-t / (d * .28)) * np.minimum(1, t / .002) * .12 * g, int(at * R)
def aura(d, f0, f1, g=1., at=0., trem=26):  # energy building: breath of noise and a rising growl, pulsing
    t = T(d); n = rng.standard_normal(len(t)); u = t / d; a = cut(n, [300, 1400], 'band') * (1 - u) + cut(n, [900, 4200], 'band') * u; ph = 2 * np.pi * np.cumsum(f0 * (f1 / f0) ** u) / R; tone = np.tanh(3 * np.sin(ph) + 1.2 * np.sin(2.01 * ph)) * .3; return (a * .9 + tone) * (.55 + .45 * np.sin(2 * np.pi * trem * t * (1 + u * .5)) ** 2) * u ** .8 * np.minimum(1, (d - t) / .03) * .4 * g, int(at * R)
def room(x, wet, d, bright=5200):
    n = int(d * R); ir = rng.standard_normal(n) * np.exp(-np.arange(n) / (n * .2)); ir = cut(cut(ir, bright, 'low'), 180, 'high'); ir[:int(.008 * R)] = 0; ir /= np.sqrt((ir ** 2).sum()); return np.concatenate([x, np.zeros(n)]) + np.concatenate([fftconvolve(x, ir), [0]]) * wet
def mix(*layers, drive=1.5, wet=.12, tail=.35, loud=.3, end=None):
    n = max(p + len(x) for x, p in layers); y = np.zeros(n + 1)
    for x, p in layers:
        if p < 0: x = x[-p:]; p = 0
        y[p:p + len(x)] += x
    y = np.tanh(y * drive * 1.6); y = room(y, wet, tail) if wet else y; y = cut(y, 38, 'high'); e = .35 * peak(y, 1300)[1].max() + .85 * peak(cut(cut(y, 350, 'high'), 350, 'high'), 1300)[1].max(); y *= loud * .82 / e;  # levelled by what a phone speaker can play
    m = np.abs(y).max()
    if m > .8: y = np.where(np.abs(y) > .6, np.sign(y) * (.6 + .37 * np.tanh((np.abs(y) - .6) / .37)), y)
    q = np.where(np.abs(y) > .0035)[0][-1] + 1; q = min(q, int(end * R)) if end else q; y = y[:q]; f = min(len(y), int(.05 * R)); y[-f:] *= np.linspace(1, 0, f); return y.astype(np.float32)

KF = ['209392', '209393', '209490', '210897']; SW = ['60004', '59992', '60005', '60007', '402181']; S = {}
S['swing'] = [mix(L(k, at=.05, pre=.05, dur=.2, rate=r), L('391952', at=.05, pre=.04, dur=.12, g=.45, rate=1.15, hp=1500), drive=1, wet=.05, tail=.2, loud=.15) for k, r in zip(SW, (1.15, 1.3, 1.2, 1.05, 1.1))]
S['jump'] = [mix(L(k, at=.05, pre=.05, dur=.22, rate=r), L('280205', at=.03, pre=.03, dur=.18, g=.5, hp=250, near=n), drive=1, wet=.04, tail=.2, loud=.12) for k, r, n in (('402262', 1.25, .84), ('60013', .95, 1.42))]
S['hit'] = [mix(L(a, pre=.02, dur=.16, rate=r), L('348243', g=.75, dur=.18, rate=r * 1.05), L('433611', g=.35, dur=.1, rate=1.2, hp=700), sub(170, 62, .16, .7, .008), drive=1.9, wet=.1, tail=.28, loud=.27) for a, r in zip(KF + KF[:2], (1, 1.02, .97, 1, 1.12, .9))]
S['heavy'] = [mix(L(a, pre=.02, dur=.2, rate=r, g=1.5), L(b, g=.7, dur=.4, rate=.95), L('71274', g=.8, dur=.25), L('369102', g=.9, dur=.2, rate=.8), L('128294', g=.55, dur=.35, hp=300, pre=.01), L(c, g=.6, at=.02, dur=.12, hp=600), L('430977', g=.45, dur=.6, rate=1.15), sub(150, 40, .4, .8, .008, .07), drive=2.3, wet=.17, tail=.45, loud=.36, end=.62) for a, b, c, r in (('210897', '369075', '164472', .88), ('209392', '369109', '144890', .84), ('209490', '369114', '164472', .9), ('209393', '369075', '144890', .82))]
S['blade'] = [mix(L(k, at=.045, pre=.045, dur=.16, rate=1.1), L(z, at=.05, pre=.02, dur=.4, g=g, rate=r, hp=1800), L('389690', at=.045, pre=.05, dur=.12, g=.3), drive=1.1, wet=.12, tail=.4, loud=.16) for k, z, g, r in (('395264', '118796', .38, 1), ('395265', '118795', .42, 1.05), ('395266', '118796', .36, 1.14), ('395264', '387957', .34, 1.2))]
S['slice'] = [mix(L('411743', dur=.14, g=.8, near=n), L(KF[i], pre=.015, dur=.12, g=.75, rate=1.05), L('348084', dur=.2, g=.55, near=(1.23, 1.59, 1.73)[i], hp=1500), L(c, g=.35, dur=.35, rate=r), sub(150, 60, .14, .5, .008), drive=1.8, wet=.13, tail=.35, loud=.26) for i, (n, c, r) in enumerate(((.48, '326841', 1.1), (.96, '326800', 1.2), (1.27, '326851', .95)))]
S['parry'] = [mix(L(c, dur=.9, rate=r), L('259547', g=.5, dur=.2), ring((2960 * r, 4430 * r, 6210 * r), .9, .8, .012), sub(240, 120, .08, .35, .008), drive=1.4, wet=.3, tail=.8, loud=.25) for c, r in (('326838', 1), ('326848', .94), ('326851', 1.06))]
S['guard'] = [mix(L(c, dur=.3, g=.8, rate=r), L('369102', g=.7, dur=.16), sub(200, 90, .1, .6, .008), drive=1.8, wet=.12, tail=.3, loud=.22) for c, r in (('326800', .9), ('326795', .84), ('326782', .88))]
S['break'] = [mix(L('369106', dur=.6, g=1), L('326838', g=.6, dur=.8, rate=.7), L('413219', g=.9, dur=.6), sub(130, 34, .5, 1, .008), drive=2, wet=.25, tail=.7, loud=.34)]
S['gun'] = [mix(L(k, dur=.5, pre=.006, at=.006, rate=r), L('396316', at=.006, pre=.006, dur=.3, g=.6), L('386213', at=.17, dur=.12, g=.09, rate=1.5), sub(180, 50, .12, .5, .004), drive=1.6, wet=.16, tail=.55, loud=.29, end=.75) for k, r in (('128294', 1.06), ('128299', 1), ('128298', 1.12), ('392229', 1.05))]
S['boom'] = [mix(L(a, dur=1.2, pre=.03, at=.02, rate=r), L(b, g=.7, at=.015, dur=.9), L('367622', at=.02, pre=.02, dur=1.1, g=.28, hp=500), L('128299', g=.9, dur=.5, hp=250, pre=.01), L('71274', g=.7, dur=.3), sub(110, 32, .7, .7, .01, .09), drive=2.2, wet=.2, tail=.8, loud=.35, end=1.7) for a, b, r in (('251759', '413219', 1), ('435415', '401609', 1.05), ('132929', '186951', 1.1), ('256960', '401609', 1.12))]
S['ult'] = [mix(L('413220', at=.02, pre=.02, dur=2, near=2.03), L('366088', g=.9, at=.02, pre=.05, dur=1.8), L('375532', g=.3, at=.3, pre=.3, dur=2, rate=.8), L('394070', g=.6, at=.03, dur=1.2), sub(120, 26, 1.4, 1.2, .01, .12), drive=2, wet=.3, tail=1.2, loud=.38, end=2.6)]
S['ko'] = [mix(L('209392', pre=.02, dur=.2, rate=.72, g=1.5), L('369106', g=.8, dur=.5), L('128298', g=.7, dur=.5, hp=250), L('430977', dur=1.6, g=.7), L('375532', g=.3, at=.25, pre=.24, dur=1.8, rate=.8), L('264047', g=.7, at=.05, pre=.05, dur=2, rate=.8), L('144890', g=.4, dur=.12, hp=600), sub(140, 28, 1.2, 1.2, .008, .1), drive=2.1, wet=.35, tail=1.4, loud=.38, end=2.4)]
S['zap'] = [mix(L('394070', dur=.35, g=.7, rate=1.35, hp=200), *[L('396240', at=.012 + j * .045, pre=.004, dur=.05, g=.75 - j * .12, near=n, rate=.9) for j, n in enumerate(ns)], L('341612', at=.05, pre=.04, dur=.3, g=.3, rate=1.3, hp=900), sub(210, 60, .12, .6, .008), drive=2, wet=.12, tail=.35, loud=.24, end=.6) for ns in ((.78, 1.62, 2.29, .95), (.95, 2.01, .31, 2.53), (2.53, .78, 2.01, 1.62))]
S['dash'] = [mix(L(k, at=.035, pre=.035, dur=.16, rate=1.45), L('402203', at=.06, pre=.05, dur=.22, g=.7, rate=1.6, hp=500), L('433611', at=.02, dur=.05, g=.4, rate=1.7, hp=900), drive=1.3, wet=.1, tail=.25, loud=.19) for k in ('60007', '60004', '60005')]
S['charge'] = [mix(aura(.62, 62, 190, 1), L('402204', at=.5, pre=.35, dur=.12, g=.5, rev=False), L('323496', frm=.7, pre=.02, dur=.6, at=.02, g=.5, rate=1.1, fade=.2), drive=1.4, wet=.08, tail=.25, loud=.2, end=.72)]
S['aura'] = [mix(aura(.56, 50, 240, 1.1, trem=30), L('267887', at=.04, dur=.8, g=.7), L('378174', at=.1, pre=.08, dur=.5, g=.4), drive=1.8, wet=.12, tail=.3, loud=.28, end=.8)]
S['tell'] = [mix(L('118796', dur=.4, g=.7, rate=1.35, hp=2500), ring((3520, 5280, 7040), .4, 1, .006, 1), drive=1, wet=.22, tail=.45, loud=.115, end=.5)]
S['evade'] = [mix(L('402238', at=.36, pre=.55, dur=.35, g=.9, rate=.62, rev=True), L('360835', at=.35, pre=.2, dur=1.2, g=.3, rate=.6), sub(74, 40, .5, 1, .36), sub(70, 40, .5, .8, .82), L('118795', at=.36, dur=.5, g=.35, rate=.7, near=.35), drive=1.4, wet=.35, tail=1, loud=.24, end=1.7)]
S['orb'] = [mix(L('246253', frm=t, pre=.005, dur=.3, at=.005, rate=r), ring((1320 * r, 2640 * r), .3, .7), drive=1, wet=.25, tail=.35, loud=.075, end=.4) for t, r in ((.61, 1.5), (1.4, 1.5), (2.3, 1.4))]
S['land'] = [mix(L('389658', dur=.14, near=n, rate=.85), L('422751', dur=.16, g=.5), L('345440', g=.6, dur=.2), drive=1.4, wet=.05, tail=.2, loud=.15) for n in (1.4, 4.4)]
S['fall'] = [mix(L('187136', dur=.5, g=.9), L(k, dur=.3, g=.9, rate=.95), L('369114', g=.5, dur=.2), sub(110, 45, .22, .8, .01), drive=1.7, wet=.12, tail=.3, loud=.25) for k in ('346692', '346694', '346695')]
S['step'] = [mix(L('389658', dur=.09, near=n, rate=r, g=1), drive=1.1, wet=0, loud=.055) for n, r in ((.95, 1.05), (1.79, 1), (2.43, .95), (2.18, 1.1))]
S['throw'] = [mix(L('395266', at=.03, pre=.03, dur=.12, rate=1.5), L('389690', at=.035, pre=.04, dur=.1, g=.5), L('118795', at=.03, dur=.25, g=.3, rate=1.5, hp=2500), drive=1, wet=.1, tail=.3, loud=.14)]
S['fire'] = [mix(L('267887', at=.03, pre=.03, dur=.7, rate=1.1), L('386380', at=.012, dur=.3, g=.6), drive=1.5, wet=.08, tail=.3, loud=.2, end=.75), mix(L('386379', at=.012, dur=.3), L('214456', at=.1, pre=.08, dur=.45, g=.7, rate=1.1), drive=1.5, wet=.08, tail=.3, loud=.2, end=.75)]
S['soul'] = [mix(L('360835', at=.2, pre=.2, dur=.6, g=.4, rate=.5), L('256960', at=.05, dur=.6, g=.9, rate=.8), L('402238', at=.1, pre=.1, dur=.5, g=.6, rate=.7), drive=1.4, wet=.35, tail=.9, loud=.2, end=1.1)]
S['drum'] = [mix(L('373935', dur=.4, rate=r, g=.8, lp=2400), L('278984', g=.8, dur=.14), L('332668', g=.4, dur=.2), L('369102', g=.25, dur=.08, rate=.85), drive=2.1, wet=.14, tail=.4, loud=.1, end=.55) for r in (.8, .84)]
S['drumlow'] = [mix(L('373919', dur=.7, rate=.72, lp=1800), L('278984', g=.9, dur=.2, rate=.8), L('332667', g=.6, dur=.2), L('369102', g=.35, dur=.1, rate=.7), sub(84, 44, .5, .6, .005), drive=2.6, wet=.2, tail=.6, loud=.13, end=.9)]
S['tick'] = [mix(L('369102', dur=.05, rate=2.1, hp=900), drive=1, wet=.15, tail=.25, loud=.04)]
S['gong'] = [mix(L('264047', at=.05, pre=.06, dur=3.4), L('375532', g=.5, at=.35, pre=.3, dur=2.6, rate=.75), sub(90, 36, .9, .5, .04), drive=2.2, wet=.25, tail=1.2, loud=.2, end=3.2)]
S['ui'] = [mix(L('369102', dur=.06, rate=1.5), L('395266', at=.02, dur=.1, g=.4, rate=1.6), drive=1, wet=.12, tail=.25, loud=.1)]
S['go'] = [mix(L('394338', at=.1, pre=.12, dur=.5, g=.6, near=.56), L('373919', at=.1, dur=.6, rate=.75, g=.9), sub(90, 40, .5, .8, .1), drive=1.4, wet=.25, tail=.7, loud=.22, end=1.2)]

if __name__ == '__main__':
    gap = np.zeros(int(.08 * R), np.float32); mark = np.zeros(int(.15 * R), np.float32); mark[int(.05 * R):int(.05 * R) + 40] = np.hanning(40) * .9; parts = [mark]; n = len(mark); J = {}
    for k, v in S.items():
        J[k] = []
        for y in v: J[k].append([round(n / R, 5), round(len(y) / R, 4)]); parts += [y, gap]; n += len(y) + len(gap)
    x = np.concatenate(parts + [gap]); wavfile.write(f'{SRC}/../sfx.wav', R, (np.clip(x, -1, 1) * 32767).astype(np.int16)); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'{SRC}/../sfx.wav', '-ac', '1', '-c:a', 'libmp3lame', '-b:a', '112k', f'{OUT}/sfx.mp3'], check=True)
    json.dump({'mark': .05 + 20 / R, 'sounds': J, 'from': 'FSD50K, Freesound clips under CC0: ' + ' '.join(sorted(used, key=int))}, open(f'{OUT}/sfx.json', 'w'), separators=(',', ':')); print(len(S), 'sounds', sum(map(len, S.values())), 'versions', round(n / R, 1), 's')
    for k, v in S.items():
        for y in v: p, e = peak(y, 1300); print(k.ljust(8), f'{len(y)/R:.2f}s peak {np.abs(y).max():.2f} body {e.max():.2f} hits at {peak(y)[0]/R*1000:.0f}ms')
