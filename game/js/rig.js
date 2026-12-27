// Character runtime: loads sculpted meshes, solves poses with two-bone IK, and swings coats and sashes.
import * as T from 'three';
import { charMaterial, hullMaterial } from './shade.js';

const V = (x = 0, y = 0, z = 0) => new T.Vector3(x, y, z), Q = () => new T.Quaternion();
const dec = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const tl = new T.TextureLoader(), cache = new Map();
const tex = u => new Promise((ok, no) => tl.load(u, t => { t.flipY = false; t.colorSpace = T.NoColorSpace; t.anisotropy = 4; ok(t); }, undefined, no));

export function loadChar(name, base = 'assets/chars/') {
  if (!cache.has(name)) cache.set(name, (async () => {
    const [d, map, mask] = await Promise.all([fetch(base + name + '.json').then(r => { if (!r.ok) throw new Error(name + ' ' + r.status); return r.json(); }), tex(base + name + '.webp'), tex(base + name + '_m.webp')]);
    const g = new T.BufferGeometry(), q = new Uint16Array(dec(d.pos).buffer), p = new Float32Array(q.length);
    for (let i = 0; i < q.length; i++) p[i] = d.lo[i % 3] + (d.hi[i % 3] - d.lo[i % 3]) * q[i] / 65535;
    g.setAttribute('position', new T.BufferAttribute(p, 3)); g.setAttribute('normal', new T.BufferAttribute(new Int8Array(dec(d.nrm).buffer), 3, true));
    g.setAttribute('uv', new T.BufferAttribute(new Uint16Array(dec(d.uv).buffer), 2, true)); g.setAttribute('skinIndex', new T.BufferAttribute(dec(d.si), 4)); g.setAttribute('skinWeight', new T.BufferAttribute(dec(d.sw), 4, true));
    g.setIndex(new T.BufferAttribute(new Uint16Array(dec(d.idx).buffer), 1)); g.boundingSphere = new T.Sphere(V(0, 1, 0), 3);
    return { name, d, geo: g, map, mask };
  })().catch(e => { cache.delete(name); throw e; }));
  return cache.get(name);
}

// ---- pose vector: one flat array so blending is trivial
const LAY = { h: [0, 3], hr: [3, 3], s: [6, 3], hd: [9, 3], l: [12, 3], r: [15, 3], wl: [18, 3], wr: [21, 3], el: [24, 3], er: [27, 3], fl: [30, 3], fr: [33, 3], pl: [36, 2], pr: [38, 2], spin: [40, 1], flip: [41, 1] };
export const PN = 42;
export const REST = pose({ l: [.3, -.42, .06], r: [-.3, -.42, .06], el: [.4, -.3, -1], er: [-.4, -.3, -1], fl: [.16, 0, 0], fr: [-.16, 0, 0], pl: [0, .15], pr: [0, -.15] }, new Float32Array(PN));
export function pose(o, from) { const p = new Float32Array(from); for (const k in o) { const L = LAY[k]; if (!L) continue; const v = o[k]; for (let i = 0; i < L[1]; i++) p[L[0] + i] = Array.isArray(v) ? v[i] : v; } return p; }
const flipPairs = [['l', 'r'], ['wl', 'wr'], ['el', 'er'], ['fl', 'fr'], ['pl', 'pr']];
export function mirrorKey(o) { const r = { ...o }; for (const [a, b] of flipPairs) { const x = o[a], y = o[b]; delete r[a]; delete r[b]; const f = (v, k) => k[0] === 'p' ? [v[0], -v[1]] : [-v[0], v[1], v[2]]; if (y) r[a] = f(y, a); if (x) r[b] = f(x, b); } if (o.h) r.h = [-o.h[0], o.h[1], o.h[2]]; for (const k of ['hr', 's', 'hd']) if (o[k]) r[k] = [o[k][0], -o[k][1], -o[k][2]]; if (o.spin) r.spin = -o.spin; return r; }
const EASE = { s: t => t * t * (3 - 2 * t), o: t => 1 - (1 - t) ** 3, i: t => t * t * t, l: t => t, b: t => { const c = 1.9; return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2; } };
export function clip(d, keys, opt = {}) { let base = opt.base || REST; const k = keys.map(([t, o]) => { base = pose(o, base); return { t: t * d, p: base, e: EASE[o.e || 's'] }; }); return { d, k, loop: !!opt.loop, ...opt }; }
export function sample(c, t, out) {
  if (c.loop) t = ((t % c.d) + c.d) % c.d; const k = c.k; let i = 0; while (i < k.length - 1 && k[i + 1].t <= t) i++;
  const a = k[i], b = k[Math.min(i + 1, k.length - 1)], f = b === a ? 0 : b.e(Math.min(1, Math.max(0, (t - a.t) / (b.t - a.t)))); for (let j = 0; j < PN; j++) out[j] = a.p[j] + (b.p[j] - a.p[j]) * f; return out;
}

const _a = V(), _b = V(), _c = V(), _d = V(), _e = V(), _x = V(), _y = V(), _z = V(), _m1 = new T.Matrix4(), _m2 = new T.Matrix4(), _q = Q(), _q2 = Q(), _eu = new T.Euler(), ONE = V(1, 1, 1);
const basis = (dir, pole, m) => { _y.copy(dir).normalize(); _z.copy(pole).addScaledVector(_y, -pole.dot(_y)); if (_z.lengthSq() < 1e-6) _z.set(.01, .02, 1).addScaledVector(_y, -_y.z); _z.normalize(); _x.crossVectors(_y, _z); return m.makeBasis(_x, _y, _z); };
const frameQ = (dir, pole) => Q().setFromRotationMatrix(basis(dir, pole, _m1)).invert();

export class Rig {
  constructor(asset, o = {}) {
    this.asset = asset; const d = asset.d; this.scale = (o.scale || 1) * d.scale; this.n = d.bones.length; this.id = {}; this.root = new T.Group();
    this.rest = d.bones.map((b, i) => { this.id[b.n] = i; return V(...b.j); }); this.par = d.bones.map(b => b.p); this.off = this.rest.map((r, i) => this.par[i] < 0 ? r.clone() : r.clone().sub(this.rest[this.par[i]]));
    this.wp = this.rest.map(r => r.clone()); this.wq = this.rest.map(() => Q());
    const bones = d.bones.map(() => new T.Bone()), sk = this.skel = new T.Skeleton(bones); sk.update = function () { if (this.boneTexture) this.boneTexture.needsUpdate = true; };
    this.mat = charMaterial(asset.map, asset.mask); this.hull = hullMaterial(asset.map, this.mat); this.hull.uniforms.uW.value = o.line || 1;
    const mk = m => { const s = new T.SkinnedMesh(asset.geo, m); s.bindMode = T.DetachedBindMode; s.bind(sk, new T.Matrix4()); s.frustumCulled = false; s.matrixAutoUpdate = true; this.root.add(s); return s; };
    this.mesh = mk(this.mat); this.line = mk(this.hull); this.line.renderOrder = -1; this.mesh.castShadow = o.shadow !== false; this.mesh.scale.setScalar(this.scale); this.line.scale.setScalar(this.scale);
    this.cur = new Float32Array(REST); this.p = new Float32Array(REST); this.limbs = {};
    const R = this.rest, id = this.id;
    for (const S of ['L', 'R']) {
      const a = R[id['arm' + S]], f = R[id['fore' + S]], h = R[id['hand' + S]], t = R[id['thigh' + S]], s = R[id['shin' + S]], k = R[id['foot' + S]], dir = h.clone().sub(a).normalize();
      this.limbs['arm' + S] = { b: [id['arm' + S], id['fore' + S], id['hand' + S]], l1: a.distanceTo(f), l2: f.distanceTo(h), q: frameQ(dir, V(0, 0, -1)), hq: frameQ(dir, V(0, 0, 1)) };
      this.limbs['leg' + S] = { b: [id['thigh' + S], id['shin' + S], id['foot' + S]], l1: t.distanceTo(s), l2: s.distanceTo(k), q1: frameQ(s.clone().sub(t), V(0, 0, 1)), q2: frameQ(k.clone().sub(s), V(0, 0, 1)) };
    }
    this.armK = (this.limbs.armL.l1 + this.limbs.armL.l2) / .56; this.legK = (this.limbs.legL.l1 + this.limbs.legL.l2) / .86; this.ank = R[id.footL].y; this.lean = V(); this.look = 0;
    this.chains = d.chains.map(c => ({ ...c, ids: c.bones.map(b => id[b]), par: this.par[id[c.bones[0]]], pts: [...c.bones.map(b => R[id[b]]), V(...c.end)].map(v => ({ r: v.clone(), p: v.clone(), o: v.clone(), set: false })) }));
    this.wind = V(); this.meta = d.meta;
  }
  bone(n, off, out = V()) { const i = this.id[n]; return out.copy(off || _a.set(0, 0, 0)).applyQuaternion(this.wq[i]).add(this.wp[i]).multiplyScalar(this.scale).applyMatrix4(this.root.matrixWorld); }
  // A point given in the hand's own frame: u down the arm, v forward, w palm
  handPoint(S, u, v, w, out = V()) { const s = Math.sin(48 * Math.PI / 180), c = Math.cos(48 * Math.PI / 180), m = S === 'L' ? 1 : -1; _b.set((s * u - c * w) * m, -c * u - s * w, v); return this.bone('hand' + S, _b, out); }
  ik(L, A, B, pole, two) { // sets bones L.b[0], L.b[1]; returns end position in _e
    const { l1, l2 } = L; _d.copy(B).sub(A); let r = _d.length(); const mx = (l1 + l2) * .9985; if (r > mx) { _d.multiplyScalar(mx / r); r = mx; } if (r < Math.abs(l1 - l2) + .02) r = Math.abs(l1 - l2) + .02; _d.normalize();
    _c.copy(pole).addScaledVector(_d, -pole.dot(_d)); if (_c.lengthSq() < 1e-5) _c.set(0, -.3, -1).addScaledVector(_d, -_c.dot(_d)); _c.normalize(); const x = (l1 * l1 - l2 * l2 + r * r) / (2 * r), h = Math.sqrt(Math.max(0, l1 * l1 - x * x));
    _a.copy(A).addScaledVector(_d, x).addScaledVector(_c, h); _e.copy(A).addScaledVector(_d, r); const [i, j, k] = L.b; this.wp[i].copy(A); this.wp[j].copy(_a); this.wp[k].copy(_e);
    _b.copy(_a).sub(A); this.wq[i].setFromRotationMatrix(basis(_b, _c, _m1)).multiply(two ? L.q1 : L.q); _b.copy(_e).sub(_a); this.wq[j].setFromRotationMatrix(basis(_b, _c, _m1)).multiply(two ? L.q2 : L.q);
  }
  solve() {
    const P = this.p, { id, wp, wq, rest, off } = this, k = this.legK, ak = this.armK, R = Math.PI / 180;
    const whole = _q2.setFromEuler(_eu.set(P[41], P[40], 0, 'YXZ')).clone(), piv = V(0, 1.0, 0);
    const hip = id.hips; wp[hip].set(P[0] * k, rest[hip].y + P[1] * k, P[2] * k); wq[hip].setFromEuler(_eu.set(P[3] * R + this.lean.x, P[4] * R, P[5] * R + this.lean.z, 'YXZ'));
    const child = (n, p, q) => { const i = id[n], j = id[p]; wp[i].copy(off[i]).applyQuaternion(wq[j]).add(wp[j]); wq[i].copy(wq[j]); if (q) wq[i].multiply(q); };
    const half = Q().setFromEuler(_eu.set(P[6] * R * .5, P[7] * R * .5, P[8] * R * .5, 'YXZ')); child('spine', 'hips', half); child('chest', 'spine', half); child('neck', 'chest', Q().setFromEuler(_eu.set(P[9] * R * .4, P[10] * R * .4 + this.look * .3, P[11] * R * .4, 'YXZ'))); child('head', 'neck', Q().setFromEuler(_eu.set(P[9] * R * .6, P[10] * R * .6 + this.look * .7, P[11] * R * .6, 'YXZ')));
    const ch = id.chest, mid = V(0, 1.475 - rest[ch].y, 0).applyQuaternion(wq[ch]).add(wp[ch]);
    for (const [S, o, w, e] of [['L', 12, 18, 24], ['R', 15, 21, 27]]) {
      const L = this.limbs['arm' + S], tgt = V(P[o], P[o + 1], P[o + 2]).multiplyScalar(ak).add(mid), cl = id['clav' + S], ar = id['arm' + S], m = S === 'L' ? 1 : -1;
      child('clav' + S, 'chest'); const sh = V().copy(off[ar]).applyQuaternion(wq[cl]).add(wp[cl]); const to = tgt.clone().sub(sh), far = Math.min(1.2, to.length() / (L.l1 + L.l2)); // shoulders roll into a reach
      _q.setFromAxisAngle(_a.set(0, 1, 0), -m * Math.max(-.2, Math.min(.5, to.z * .7)) * far * .8); wq[cl].multiply(_q); _q.setFromAxisAngle(_a.set(0, 0, 1), m * Math.max(-.1, Math.min(.55, (to.y + .1) * .8)) * far); wq[cl].multiply(_q); sh.copy(off[ar]).applyQuaternion(wq[cl]).add(wp[cl]);
      this.ik(L, sh, tgt, V(P[e], P[e + 1], P[e + 2])); const h = id['hand' + S]; wq[h].copy(wq[id['fore' + S]]);
      const wd = _b.set(P[w], P[w + 1], P[w + 2]), wl = wd.length(); if (wl > .15) { const fd = V().copy(wp[h]).sub(wp[id['fore' + S]]); wd.normalize(); const a = Math.max(-.75, Math.min(.75, fd.normalize().dot(wd))); const f2 = fd.clone().addScaledVector(wd, -fd.dot(wd)); if (f2.lengthSq() < .02) f2.copy(V(0, -1, 0)).addScaledVector(wd, wd.y); const hq = Q().setFromRotationMatrix(basis(f2, wd, _m1)).multiply(L.hq); wq[h].slerp(hq, Math.min(1, (wl - .15) * 2)); }
      child('weap' + S, 'hand' + S); if (this.aim && this.aim.S === S && this.aim.k > 0) { const w = id['weap' + S], q = Q().setFromRotationMatrix(basis(this.aim.d, V(0, 1, 0), _m1)).multiply(L.hq); wq[w].slerp(q, this.aim.k); }
    }
    for (const [S, o, a] of [['L', 30, 36], ['R', 33, 38]]) {
      const L = this.limbs['leg' + S], th = id['thigh' + S], hp = V().copy(off[th]).applyQuaternion(wq[hip]).add(wp[hip]), t = V(P[o] * k, P[o + 1] * k + this.ank, P[o + 2] * k), yaw = P[a + 1], m = S === 'L' ? 1 : -1;
      this.ik(L, hp, t, V(Math.sin(yaw) + m * .06, 0, Math.cos(yaw)).applyQuaternion(_q.setFromEuler(_eu.set(0, P[4] * R * .4, 0))), true); const f = id['foot' + S], q = Q().setFromEuler(_eu.set(P[a], yaw, 0, 'YXZ')); wq[f].copy(q); // P[a]: +toe down
      const lift = V().copy(wp[f]).distanceTo(t); if (lift > .03) { const s2 = wq[id['shin' + S]]; wq[f].slerp(s2, Math.min(.8, lift * 3)); }
    }
    if (P[40] || P[41]) for (let i = 0; i < this.n; i++) if (!this.isCloth(i)) { wp[i].sub(piv).applyQuaternion(whole).add(piv); wq[i].premultiply(whole); }
  }
  isCloth(i) { if (!this.cl) { this.cl = new Set(this.chains.flatMap(c => c.ids)); } return this.cl.has(i); }
  cloth(dt) {
    if (!this.chains.length) return; this.root.updateMatrixWorld(); const mw = this.root.matrixWorld, inv = _m2.copy(mw).invert(), rq = Q().setFromRotationMatrix(_m1.extractRotation(mw)), ri = rq.clone().invert(), s = this.scale, n = Math.min(3, Math.max(1, Math.ceil(dt * 60))), h = Math.min(dt, .05) / n;
    const caps = []; for (const S of ['L', 'R']) for (const [a, b, r] of [['thigh', 'shin', .125], ['shin', 'foot', .1]]) caps.push([V().copy(this.wp[this.id[a + S]]).multiplyScalar(s).applyMatrix4(mw), V().copy(this.wp[this.id[b + S]]).multiplyScalar(s).applyMatrix4(mw), r * s]);
    const floor = mw.elements[13] + .03;
    for (const c of this.chains) {
      const pq = this.wq[c.par], pp = this.wp[c.par], pr = this.rest[c.par], wpq = rq.clone().multiply(pq), pt = c.pts;
      const root = _a.copy(pt[0].r).sub(pr).applyQuaternion(pq).add(pp).multiplyScalar(s).applyMatrix4(mw).clone(); if (!pt[0].set || pt[0].p.distanceToSquared(root) > 9) { pt.forEach(k => { k.p.copy(k.r).sub(pr).applyQuaternion(pq).add(pp).multiplyScalar(s).applyMatrix4(mw); k.o.copy(k.p); k.set = true; }); }
      for (let it = 0; it < n; it++) {
        pt[0].p.copy(root);
        for (let i = 1; i < pt.length; i++) {
          const k = pt[i], q = pt[i - 1], len = _x.copy(k.r).sub(q.r).length() * s, damp = .93; _b.copy(k.p).sub(k.o).multiplyScalar(damp); if (_b.lengthSq() > .16) _b.setLength(.4); k.o.copy(k.p); k.p.add(_b); k.p.y -= 9 * c.grav * h * h; k.p.addScaledVector(this.wind, h * h * (1 + .5 * Math.sin(performance.now() * .004 + i + root.x)));
          _c.copy(k.r).sub(q.r).applyQuaternion(wpq).multiplyScalar(s).add(q.p); k.p.lerp(_c, 1 - Math.pow(1 - c.stiff * .16 / i, h * 60));
          for (const [a, b, r] of caps) { _d.copy(b).sub(a); const t = Math.max(0, Math.min(1, _e.copy(k.p).sub(a).dot(_d) / _d.lengthSq())); _e.copy(a).addScaledVector(_d, t); _y.copy(k.p).sub(_e); const l = _y.length(); if (l < r && l > 1e-4) k.p.addScaledVector(_y, (r - l) / l); }
          if (k.p.y < floor) k.p.y = floor; _d.copy(k.p).sub(q.p); k.p.copy(q.p).addScaledVector(_d, len / (_d.length() || 1));
        }
      }
      let q = pq; for (let i = 0; i < c.ids.length; i++) { const b = c.ids[i]; this.wp[b].copy(pt[i].p).applyMatrix4(inv).multiplyScalar(1 / s); _d.copy(pt[i + 1].p).sub(pt[i].p).applyQuaternion(ri).normalize(); _c.copy(pt[i + 1].r).sub(pt[i].r).applyQuaternion(q).normalize(); this.wq[b].setFromUnitVectors(_c, _d).multiply(q); q = this.wq[b]; }
    }
  }
  update(dt) {
    this.solve(); this.cloth(dt); const M = this.skel.boneMatrices;
    for (let i = 0; i < this.n; i++) { _m1.compose(this.wp[i], this.wq[i], ONE); _a.copy(this.rest[i]).negate(); _m2.makeTranslation(_a.x, _a.y, _a.z); _m1.multiply(_m2).toArray(M, i * 16); }
  }
  dispose() { this.root.removeFromParent(); this.mat.dispose(); this.hull.dispose(); this.skel.dispose(); }
}
