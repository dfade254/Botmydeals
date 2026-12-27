// Plays the original character art as a jointed puppet: the picture itself is what moves.
import * as T from 'three';
const D = Math.PI / 180, PAR = [-1, 0, 1, 1, 3, 4, 1, 6, 7, 0, 9, 10, 0, 12, 13, 0, 0, 0], BI = { hip: 0, spine: 1, head: 2, A1: 3, A2: 4, A3: 5, B1: 6, B2: 7, B3: 8, F1: 9, F2: 10, F3: 11, K1: 12, K2: 13, K3: 14 };
const cache = {};
export function loadPuppet(n, base = 'assets/fighters/') { return cache[n] ||= (async () => { const j = await (await fetch(base + n + '.json')).json(); const t = await new T.TextureLoader().loadAsync(base + n + '.webp'); t.colorSpace = T.NoColorSpace; t.flipY = false; t.anisotropy = 8; j.tex = t; j.name = n; return j; })(); }
export class Puppet {
  constructor(a, height = 1.9) {
    this.a = a; this.root = new T.Group(); this.k = height / a.h; this.f = a.f; this.dir = 1; this.t = Math.random() * 6; this.cur = {}; this.off = { x: 0, y: 0, r: 0, sx: 1, sy: 1 }; this.cloth = a.C.map(() => ({ a: 0, v: 0 })); this.px = 0; this.vx = 0;
    const L = l => l.map(p => new T.Vector2(p[0], p[1])); this.J = { A: L(a.A), B: L(a.B), F: L(a.F), K: L(a.K) }; this.hip = new T.Vector2(...a.hip); this.neck = new T.Vector2(...a.neck);
    this.piv = [this.hip, new T.Vector2().lerpVectors(this.hip, this.neck, .12), this.neck, ...this.J.A.slice(0, 3), ...this.J.B.slice(0, 3), ...this.J.F.slice(0, 3), ...this.J.K.slice(0, 3), ...a.C.map(c => new T.Vector2(...c[0]))]; while (this.piv.length < 18) this.piv.push(this.hip);
    this.art = {}; for (const n of 'ABFK') for (let i = 0; i < 3; i++) this.art[n + (i + 1)] = this.ang(this.J[n][i], this.J[n][i + 1]);
    this.M = new Float32Array(18 * 6);
    let nv = 0; a.layers.forEach(l => nv += l.v.length); const rest = this.rest = new Float32Array(nv * 2), uv = new Float32Array(nv * 2), wi = this.wi = new Uint8Array(nv * 4), ww = this.ww = new Float32Array(nv * 4), ix = []; let b = 0;
    for (const l of a.layers) { l.v.forEach((p, i) => { const q = b + i; rest[q * 2] = p[0]; rest[q * 2 + 1] = p[1]; uv[q * 2] = l.u[i][0] / a.size[0]; uv[q * 2 + 1] = l.u[i][1] / a.size[1]; for (let c = 0; c < 4; c++) { wi[q * 4 + c] = l.w[i][c]; ww[q * 4 + c] = l.w[i][c + 4]; } }); for (const t of l.t) ix.push(t + b); b += l.v.length; }
    const g = this.geo = new T.BufferGeometry(); this.pos = new Float32Array(nv * 3); g.setAttribute('position', new T.BufferAttribute(this.pos, 3).setUsage(T.DynamicDrawUsage)); g.setAttribute('uv', new T.BufferAttribute(uv, 2)); g.setIndex(ix);
    this.u = { map: { value: a.tex }, hit: { value: 0 }, hitC: { value: new T.Color(1, 1, 1) }, gone: { value: 0 }, tint: { value: new T.Color(1, 1, 1) } };
    this.mat = new T.ShaderMaterial({ uniforms: this.u, transparent: true, side: T.DoubleSide, depthWrite: false, blending: T.CustomBlending, blendSrc: T.SrcAlphaFactor, blendDst: T.OneMinusSrcAlphaFactor, blendSrcAlpha: T.ZeroFactor, blendDstAlpha: T.OneMinusSrcAlphaFactor, vertexShader: 'varying vec2 v; void main(){ v=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }', fragmentShader: `varying vec2 v; uniform sampler2D map; uniform float hit,gone; uniform vec3 hitC,tint; void main(){ vec4 c=texture2D(map,v); if(c.a<.02) discard; vec3 q=mix(c.rgb*tint,hitC,hit); gl_FragColor=vec4(q,c.a*(1.-gone)); }` });
    this.mesh = new T.Mesh(g, this.mat); this.mesh.frustumCulled = false; this.root.add(this.mesh); this.update(0, {});
  }
  // 0 = straight down, 90 = forward, 180 = up
  ang(a, b) { return Math.atan2((b.x - a.x) * this.f, b.y - a.y) / D; }
  // pose: limb angles are absolute (A1..K3), torso/head are leans; anything left out stays exactly as drawn
  update(dt, pose, o = {}) {
    this.t += dt; const c = this.cur, s = dt ? 1 - Math.exp(-dt * (o.rate || 22)) : 1; const get = (k, v) => { c[k] = c[k] === undefined ? v : c[k] + (v - c[k]) * s; return c[k]; };
    const br = Math.sin(this.t * 2.3), a = this.art, R = new Array(18).fill(0), f = this.f; R[0] = -get('hip', pose.hip || 0); R[1] = R[0] - get('spine', pose.spine || 0) + br * .7; R[2] = R[1] * .6 - get('head', pose.head || 0) + br * .5;
    for (const n of 'ABFK') { const arm = n === 'A' || n === 'B', base = arm ? R[1] : R[0] * .4; let acc = base; for (let i = 1; i < 4; i++) { const k = n + i, d = get(k, pose[k] === undefined ? 0 : pose[k] - a[k] - base); if (pose[k] === undefined && i > 1) acc = R[BI[n + (i - 1)]]; else acc = base; R[BI[k]] = acc + d + (arm && pose[k] === undefined && i < 3 ? br * (i === 1 ? .8 : 1.1) : 0); } }
    const vx = dt ? (this.root.position.x - this.px) / dt : 0; this.px = this.root.position.x; this.cloth.forEach((q, i) => { const tg = -vx * this.dir * 5 + Math.sin(this.t * 2 + i * 1.7) * 3 + Math.sin(this.t * 5.3 + i) * 1 - (R[1] - 0) * .3; q.v += ((tg - q.a) * 70 - q.v * 9) * Math.min(dt, .033); q.a += q.v * Math.min(dt, .033); q.a = Math.max(-38, Math.min(38, q.a)); R[15 + i] = R[0] + q.a; });
    // reach: slide a hand toward the target and enlarge it, the way anime foreshortens a punch
    const OX = {}, SC = {}; for (const n of 'AB') { const x = get(n + 'x', pose[n + 'x'] || 0), y = get(n + 'y', pose[n + 'y'] || 0), z = get(n + 's', pose[n + 's'] || 1), b = BI[n + 1]; OX[b] = [x * .45, y * .45]; OX[b + 1] = [x * .55, y * .55]; SC[b + 1] = SC[b + 2] = z; }
    const M = this.M, P = this.piv; for (let i = 0; i < 18; i++) { const r = R[i] * D * -f, co = Math.cos(r), si = Math.sin(r), p = P[i], pa = PAR[i]; let x = p.x, y = p.y; if (pa >= 0) { const q = pa * 6; x = M[q] * p.x + M[q + 2] * p.y + M[q + 4]; y = M[q + 1] * p.x + M[q + 3] * p.y + M[q + 5]; } if (OX[i]) { x += OX[i][0] * f; y += OX[i][1]; } const m = i * 6, z = SC[i] || 1; M[m] = co * z; M[m + 1] = si * z; M[m + 2] = -si * z; M[m + 3] = co * z; M[m + 4] = x - (co * p.x - si * p.y) * z; M[m + 5] = y - (si * p.x + co * p.y) * z; }
    // keep the lowest foot on the floor unless airborne
    let low = -1e9; for (const [n, i] of [['F', 11], ['K', 14]]) { const m = i * 6, p = this.J[n][3], z = M[m + 1] * p.x + M[m + 3] * p.y + M[m + 5] + (this.a.foot - Math.max(this.J.F[3].y, this.J.K[3].y)); low = Math.max(low, z); } const drop = o.air ? 0 : this.a.foot - low; this.drop = drop;
    const { rest, wi, ww, pos, k } = this, fx = k * this.dir * f, sx = o.sx || 1, sy = o.sy || 1, hx = this.hip.x, ft = this.a.foot; for (let i = 0, n = rest.length / 2; i < n; i++) { const x = rest[i * 2], y = rest[i * 2 + 1]; let X = 0, Y = 0; for (let c = 0; c < 4; c++) { const w = ww[i * 4 + c]; if (!w) continue; const m = wi[i * 4 + c] * 6; X += w * (M[m] * x + M[m + 2] * y + M[m + 4]); Y += w * (M[m + 1] * x + M[m + 3] * y + M[m + 5]); } pos[i * 3] = (X - hx) * fx * sx; pos[i * 3 + 1] = (ft - Y - drop) * k * sy; pos[i * 3 + 2] = 0; }
    this.geo.attributes.position.needsUpdate = true;
  }
  point(n, i, out = new T.Vector3()) { const m = BI[n + Math.min(3, i)] * 6, p = this.J[n][i], M = this.M, X = M[m] * p.x + M[m + 2] * p.y + M[m + 4], Y = M[m + 1] * p.x + M[m + 3] * p.y + M[m + 5]; return out.set(this.root.position.x + (X - this.hip.x) * this.k * this.dir * this.f, this.root.position.y + (this.a.foot - Y - this.drop) * this.k, this.root.position.z + .02); }
}
