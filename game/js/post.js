// Frame finishing: ink edges from depth, bloom from the glow mask, speed lines, flashes, grade.
import * as T from 'three';
const VS = `varying vec2 v; void main(){ v=uv; gl_Position=vec4(position.xy,0.,1.); }`;
export class Post {
  constructor(r) {
    this.r = r; this.cam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1); this.scene = new T.Scene(); this.q = new T.Mesh(new T.PlaneGeometry(2, 2)); this.q.frustumCulled = false; this.scene.add(this.q);
    const rt = (o = {}) => new T.WebGLRenderTarget(4, 4, { minFilter: T.LinearFilter, magFilter: T.LinearFilter, ...o }); this.main = rt({ samples: 4 }); this.main.depthTexture = new T.DepthTexture(4, 4); this.main.depthTexture.type = T.UnsignedIntType; this.a = rt({ depthBuffer: false }); this.b = rt({ depthBuffer: false });
    const M = (fs, u) => new T.ShaderMaterial({ vertexShader: VS, fragmentShader: fs, uniforms: u, depthTest: false, depthWrite: false });
    this.bright = M(`varying vec2 v; uniform sampler2D t; uniform vec2 px; void main(){ vec3 s=vec3(0.); for(int i=0;i<4;i++){ vec2 o=vec2(i<2?-1.:1.,(i==0||i==2)?-1.:1.)*px; vec4 c=texture2D(t,v+o); float l=max(c.r,max(c.g,c.b)); s+=c.rgb*clamp(c.a*1.1+max(0.,l-.93)*5.,0.,1.); } gl_FragColor=vec4(s*.25,1.); }`, { t: { value: null }, px: { value: new T.Vector2() } });
    this.blur = M(`varying vec2 v; uniform sampler2D t; uniform vec2 d; void main(){ vec3 s=texture2D(t,v).rgb*.227; s+=(texture2D(t,v+d*1.384).rgb+texture2D(t,v-d*1.384).rgb)*.316; s+=(texture2D(t,v+d*3.23).rgb+texture2D(t,v-d*3.23).rgb)*.0702; gl_FragColor=vec4(s,1.); }`, { t: { value: null }, d: { value: new T.Vector2() } });
    this.u = { t: { value: null }, z: { value: null }, g: { value: null }, px: { value: new T.Vector2() }, near: { value: .1 }, far: { value: 500 }, time: { value: 0 }, speed: { value: 0 }, flash: { value: 0 }, flashC: { value: new T.Color(1, 1, 1) }, inv: { value: 0 }, dark: { value: 0 }, mono: { value: 0 }, ink: { value: 1 }, bloom: { value: .85 }, zoom: { value: 0 }, hurt: { value: 0 }, lineC: { value: new T.Color(1, 1, 1) }, fade: { value: 0 } };
    this.final = M(`varying vec2 v; uniform sampler2D t,z,g; uniform vec2 px; uniform float near,far,time,speed,flash,inv,dark,mono,ink,bloom,zoom,hurt,fade; uniform vec3 flashC,lineC;
float h(float n){return fract(sin(n*91.7)*4375.5);} 
void main(){ vec2 c=v-.5; vec3 col;
 if(zoom>.01){ col=vec3(0.); for(int i=0;i<6;i++) col+=texture2D(t,.5+c*(1.-zoom*.05*float(i))).rgb; col/=6.; } else col=texture2D(t,v).rgb;
 float d=texture2D(z,v).r; vec2 p=px*ink; float l=abs(texture2D(z,v+vec2(p.x,0.)).r+texture2D(z,v-vec2(p.x,0.)).r-2.*d)+abs(texture2D(z,v+vec2(0.,p.y)).r+texture2D(z,v-vec2(0.,p.y)).r-2.*d);
 float zl=near*far/(far-(far-near)*d); float e=l*zl/near; float k=smoothstep(.0035+zl*.00012,.012+zl*.0006,e)*(1.-smoothstep(45.,130.,zl)); col=mix(col,vec3(.03,.025,.05),k*.92);
 col+=texture2D(g,v).rgb*bloom;
 float lum=dot(col,vec3(.3,.55,.15)); col=mix(vec3(lum),col,1.12); 
 if(mono>.01){ float s=smoothstep(.28,.32,lum)*.6+smoothstep(.55,.6,lum)*.4; col=mix(col,mix(vec3(.02,.02,.05),lineC,s),mono); }
 if(speed>.01){ float a=atan(c.y,c.x)*28.; float i=floor(a+floor(time*18.)*7.3); float r=length(c*vec2(1.,.8)); float w=h(i); float s=step(.62,w)*smoothstep(.30+.25*h(i+3.),.75,r)*smoothstep(.5,.1,abs(fract(a)-.5)*(1.4-r)); col=mix(col,lineC,s*speed*.75); }
 col*=1.-dark; float vg=dot(c,c); col*=1.-vg*.42; col=mix(col,vec3(.55,.02,.04),hurt*smoothstep(.12,.5,vg)); col=mix(col,1.-col,inv); col=mix(col,flashC,flash); gl_FragColor=vec4(col*(1.-fade),1.); }`, this.u);
  }
  size(w, h, samples) { this.main.setSize(w, h); this.w = w; this.h = h; const a = Math.ceil(w / 4), b = Math.ceil(h / 4); this.a.setSize(a, b); this.b.setSize(a, b); if (samples !== undefined && this.main.samples !== samples) { this.main.samples = samples; this.main.dispose(); } }
  pass(m, to) { this.q.material = m; this.r.setRenderTarget(to); this.r.render(this.scene, this.cam); }
  render(scene, cam) {
    const r = this.r, u = this.u; r.setRenderTarget(this.main); r.clear(); r.render(scene, cam); const a = this.a, b = this.b;
    if (u.bloom.value > 0) { this.bright.uniforms.t.value = this.main.texture; this.bright.uniforms.px.value.set(1 / this.w, 1 / this.h); this.pass(this.bright, a); for (const k of [1, 2.2]) { this.blur.uniforms.t.value = a.texture; this.blur.uniforms.d.value.set(k / a.width, 0); this.pass(this.blur, b); this.blur.uniforms.t.value = b.texture; this.blur.uniforms.d.value.set(0, k / a.height); this.pass(this.blur, a); } }
    u.t.value = this.main.texture; u.z.value = this.main.depthTexture; u.g.value = a.texture; u.px.value.set(1 / this.w, 1 / this.h); u.near.value = cam.near; u.far.value = cam.far; u.ink.value = Math.max(1, this.h / 820); this.pass(this.final, null);
  }
}
