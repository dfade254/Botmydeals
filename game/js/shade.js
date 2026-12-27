// Cel shading: flat tones, spotted blacks, hard rim light and an inked hull outline.
// Colours are authored and blended in display space, like paint on a cel.
import * as T from 'three';

export const world = {            // shared by every material; a stage sets these
  uSun: { value: new T.Vector3(.4, .8, .45).normalize() },
  uKey: { value: new T.Color(1, 1, 1) },
  uShade: { value: new T.Color(.5, .5, .68) },
  uRim: { value: new T.Color(.6, .9, 1) },
  uRimDir: { value: new T.Vector2(-.7, .5) },
  uFog: { value: new T.Color(.5, .6, .8) },
  uFogR: { value: new T.Vector2(30, 160) },
  uTime: { value: 0 },
};
const FOG = `uniform vec3 uFog; uniform vec2 uFogR; vec3 fogged(vec3 c,float d){ return mix(c,uFog,smoothstep(uFogR.x,uFogR.y,d)*.92); }`;
const HASH = `float h21(vec2 p){p=fract(p*vec2(234.34,435.345));p+=dot(p,p+34.23);return fract(p.x*p.y);} float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+1.),f.x),f.y);}`;

export function charMaterial(map, mask) {
  return new T.ShaderMaterial({
    uniforms: { ...world, map: { value: map }, mask: { value: mask }, uHit: { value: 0 }, uHitC: { value: new T.Color(1, 1, 1) }, uGone: { value: 0 }, uGoneC: { value: new T.Color(.1, .05, .1) }, uGlow: { value: 1 }, uAura: { value: 0 }, uAuraC: { value: new T.Color(1, 1, 1) }, uTint: { value: new T.Color(1, 1, 1) } },
    vertexShader: `#include <common>
#include <skinning_pars_vertex>
varying vec2 vUv; varying vec3 vN; varying vec3 vP; varying vec3 vL;
void main(){ vUv=uv;
#include <beginnormal_vertex>
#include <skinbase_vertex>
#include <skinnormal_vertex>
#include <begin_vertex>
#include <skinning_vertex>
vL=transformed; vN=normalize((modelMatrix*vec4(objectNormal,0.)).xyz); vec4 w=modelMatrix*vec4(transformed,1.); vP=w.xyz; gl_Position=projectionMatrix*viewMatrix*w; }`,
    fragmentShader: `uniform sampler2D map,mask; uniform vec3 uSun,uKey,uShade,uRim,uHitC,uGoneC,uAuraC,uTint; uniform vec2 uRimDir; uniform float uHit,uGone,uGlow,uTime,uAura;
varying vec2 vUv; varying vec3 vN,vP,vL; ${FOG} ${HASH}
void main(){
  if(uGone>0.){ float k=vn(vL.xy*9.+vL.z*7.)*.7+vn(vL.xy*31.)*.3+(vL.y*.12); if(k<uGone*1.35) discard; }
  vec3 b=texture2D(map,vUv).rgb*uTint; vec3 m=texture2D(mask,vUv).rgb; vec3 n=normalize(vN); vec3 v=normalize(cameraPosition-vP);
  float l=dot(n,uSun)*.5+.5+(m.b-.86)*.55; float aa=fwidth(l)*1.2+.004;
  float t1=smoothstep(.52-aa,.52+aa,l), t2=smoothstep(.27-aa,.27+aa,l);
  vec3 c=b*mix(uShade*mix(.42,1.,t2),uKey,t1);
  vec3 nv=(viewMatrix*vec4(n,0.)).xyz; float f=1.-max(dot(n,v),0.);
  float r=f+dot(nv.xy,uRimDir)*.42; float ra=fwidth(r)+.004; float rim=smoothstep(.93-ra,.93+ra,r)*(.45+.55*step(.5,m.b));
  c=mix(c,mix(b*1.1,vec3(1.),.35)*uRim+uRim*.25,rim*.92);
  vec3 h=normalize(uSun+v); float s=pow(max(dot(n,h),0.),42.); c+=m.g*smoothstep(.32,.4,s)*(b*.7+.28); float band=smoothstep(.0,.05,abs(nv.y-.35)-.05); c*=mix(1.,mix(1.22,1.,band),m.g*t1);
  c=mix(c,b*1.25+.12,m.r*uGlow); 
  c=mix(c,uAuraC,uAura*smoothstep(.35,.9,f)*(.55+.45*sin(uTime*24.+vP.y*9.)));
  c=mix(c,uHitC,uHit);
  if(uGone>0.) c=mix(uGoneC,c,smoothstep(0.,.12,vn(vL.xy*9.+vL.z*7.)*.7+vn(vL.xy*31.)*.3+(vL.y*.12)-uGone*1.35));
  gl_FragColor=vec4(fogged(c,length(cameraPosition-vP)),m.r*uGlow*.9+uAura*.3*f); }`,
  });
}

export function hullMaterial(map, src) {
  return new T.ShaderMaterial({
    side: T.BackSide, uniforms: { ...world, map: { value: map }, uW: { value: 1 }, uGone: src ? src.uniforms.uGone : { value: 0 }, uInk: { value: new T.Color(.03, .025, .05) }, uInkA: { value: 0 }, uRes: { value: hullRes } },
    vertexShader: `#include <common>
#include <skinning_pars_vertex>
varying vec2 vUv; varying vec3 vP,vL; uniform float uW; uniform vec2 uRes;
void main(){ vUv=uv;
#include <beginnormal_vertex>
#include <skinbase_vertex>
#include <skinnormal_vertex>
#include <begin_vertex>
#include <skinning_vertex>
vL=transformed; vec4 w=modelMatrix*vec4(transformed,1.); vec3 n=normalize((modelMatrix*vec4(objectNormal,0.)).xyz); float d=length(cameraPosition-w.xyz);
w.xyz+=n*uW*clamp(d*.00135,.0022,.018); vP=w.xyz; gl_Position=projectionMatrix*viewMatrix*w; }`,
    fragmentShader: `uniform sampler2D map; uniform vec3 uInk; uniform float uGone,uInkA; varying vec2 vUv; varying vec3 vP,vL; ${FOG} ${HASH}
void main(){ if(uGone>0.){ float k=vn(vL.xy*9.+vL.z*7.)*.7+vn(vL.xy*31.)*.3+(vL.y*.12); if(k<uGone*1.35) discard; }
 vec3 c=mix(texture2D(map,vUv).rgb*.10+uInk*.6,uInk,uInkA); gl_FragColor=vec4(fogged(c,length(cameraPosition-vP)),uInkA*.8); }`,
  });
}
export const hullRes = new T.Vector2(1280, 720);

// Scenery: vertex colours x optional texture, one hard shadow tone, real sun shadows.
export function setMaterial(o = {}) {
  const m = new T.ShaderMaterial({
    lights: true, side: o.side || T.FrontSide, transparent: !!o.transparent,
    uniforms: { ...T.UniformsUtils.clone(T.UniformsLib.lights), ...world, map: { value: o.map || null }, uTint: { value: new T.Color(o.color ?? 0xffffff) }, uGlow: { value: o.glow || 0 }, uRep: { value: new T.Vector2(...(o.rep || [1, 1])) }, uSway: { value: o.sway || 0 }, uCut: { value: o.cut || 0 }, uFlat: { value: o.flat || 0 } },
    vertexShader: `#include <common>
#include <shadowmap_pars_vertex>
varying vec2 vUv; varying vec3 vN,vP,vC; uniform vec2 uRep; uniform float uSway,uTime;
void main(){ vUv=uv*uRep; vC=vec3(1.);
#ifdef USE_COLOR
 vC=color;
#endif
 vec3 transformed=position; vec3 objectNormal=normal; mat4 im=mat4(1.);
#ifdef USE_INSTANCING
 im=instanceMatrix;
#endif
#ifdef USE_INSTANCING_COLOR
 vC*=instanceColor;
#endif
 mat4 mm=modelMatrix*im; vec4 worldPosition=mm*vec4(transformed,1.); 
 if(uSway>0.) worldPosition.xz+=uSway*vec2(sin(uTime*1.7+worldPosition.x*.6+worldPosition.y*.8),cos(uTime*1.3+worldPosition.z*.7))*max(0.,position.y);
 vN=normalize((mm*vec4(normal,0.)).xyz); vP=worldPosition.xyz; vec3 transformedNormal=(viewMatrix*vec4(vN,0.)).xyz;
#include <shadowmap_vertex>
 gl_Position=projectionMatrix*viewMatrix*worldPosition; }`,
    fragmentShader: `#include <common>
#include <packing>
#include <lights_pars_begin>
#include <shadowmap_pars_fragment>
#include <shadowmask_pars_fragment>
uniform vec3 uSun,uKey,uShade,uTint; uniform float uGlow,uCut,uFlat; varying vec2 vUv; varying vec3 vN,vP,vC; ${FOG}
#ifdef HAS_MAP
uniform sampler2D map;
#endif
void main(){ vec4 t=vec4(1.);
#ifdef HAS_MAP
 t=texture2D(map,vUv);
#endif
 if(t.a<uCut) discard; vec3 b=t.rgb*vC*uTint; vec3 n=normalize(vN); if(!gl_FrontFacing) n=-n; float l=max(dot(n,uSun),uFlat); float s=1.;
#ifdef USE_SHADOWMAP
 s=getShadowMask();
#endif
 float k=smoothstep(.08,.12,l)*smoothstep(.35,.65,s); vec3 c=b*mix(uShade*(.82+.18*n.y+.1*n.x),uKey,k); c=mix(c,b*1.15,uGlow);
 gl_FragColor=vec4(fogged(c,length(cameraPosition-vP)),${o.transparent ? 't.a' : 'uGlow*.6'}); }`,
  });
  if (o.map) m.defines = { HAS_MAP: 1 };
  if (o.vc) m.vertexColors = true;
  return m;
}
