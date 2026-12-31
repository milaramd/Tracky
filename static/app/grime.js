// What every surface of the car gets on top of its material: the baked shading, and on the mechanical parts twenty-seven years of use
// (dust on upward faces in the bay, road dirt and surface rust below). Colour only, no geometry.
import * as T from '../vendor/three.js';

const RUST = [[/iron|rust/, .95], [/exhaust/, .45], [/black-steel/, .22], [/^steel/, .4]];
const N = 32;
let noise;
function noiseTexture() {   // smooth value noise, 32³ and repeating: one lookup instead of eight hashes per layer
  if (noise) return noise;
  const d = new Uint8Array(N ** 3); let s = 46;
  for (let i = 0; i < d.length; i++) { s = Math.imul(s ^ s >>> 15, 0x2c1b3c6d) + 0x9e3779b9 | 0; d[i] = (s ^ s >>> 13) & 255; }
  noise = new T.Data3DTexture(d, N, N, N); noise.format = T.RedFormat; noise.type = T.UnsignedByteType; noise.unpackAlignment = 1;
  noise.minFilter = noise.magFilter = T.LinearFilter; noise.wrapS = noise.wrapT = noise.wrapR = T.RepeatWrapping; noise.needsUpdate = true;
  return noise;
}

/** Baked shading for any material, dirt for the mechanical ones. Call it again on a clone: three.js does not copy shader hooks. */
export function surface(mat, dirty = mat.userData.dirty) {
  const rust = RUST.find(([re]) => re.test(mat.name))?.[1] ?? 0;
  mat.userData.dirty = !!dirty; mat.userData.surface = true;
  mat.onBeforeCompile = s => {
    shade(s); if (dirty) dirt(s, rust); else if (mat.name === 'carbon') weave(s); else if (mat.name === 'paint') line(s);
  };
  mat.customProgramCacheKey = () => dirty ? 'dirty' : /^(carbon|paint)$/.test(mat.name) ? mat.name : 'shaded';
  return mat;
}
function shade(s) {
  s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float _ao; varying float vAo;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvAo = _ao;');
  s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vAo;').replace('#include <aomap_fragment>', `
  { float amb = .10 + .90 * vAo * vAo * (1.6 - .6 * vAo), spec = smoothstep(.05, .8, vAo), key = .12 + .88 * smoothstep(.02, .65, vAo);
    reflectedLight.indirectDiffuse *= amb; reflectedLight.indirectSpecular *= spec * amb; reflectedLight.directDiffuse *= key; reflectedLight.directSpecular *= key;
    #ifdef USE_CLEARCOAT
      clearcoatSpecularIndirect *= spec; clearcoatSpecularDirect *= key;
    #endif
  }`);
}
/** The inside of a painted panel is dark trim: it is what you see through the windows in the corners of the cabin. */
function line(s) {
  s.fragmentShader = s.fragmentShader.replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nif (!gl_FrontFacing) { diffuseColor.rgb = vec3(.012); roughnessFactor = .9; }').replace('#include <lights_physical_fragment>', `#include <lights_physical_fragment>
#ifdef USE_CLEARCOAT
  if (!gl_FrontFacing) material.clearcoat = 0.;
#endif`);
}
/** Carbon: 2x2 twill of 5 mm tows laid on the side the surface faces, each tow shiny across its own direction. Melts into one grey from afar. */
function weave(s) {
  s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 cP; varying vec3 cN;').replace('#include <begin_vertex>', '#include <begin_vertex>\ncP = position; cN = normal;');
  s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 cP; varying vec3 cN;').replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>
{ vec3 a = abs(cN); vec2 u = (a.y > a.x && a.y > a.z ? cP.xz : a.x > a.z ? cP.zy : cP.xy) / .005, c = floor(u), f = fract(u) - .5;
  float warp = step(mod(c.x - c.y, 4.), 1.5), across = mix(f.y, f.x, warp), sharp = 1. - smoothstep(.25, .8, max(fwidth(u.x), fwidth(u.y)));
  float tow = mix(.35, 1.6, warp) * (1. - 1.6 * across * across);
  diffuseColor.rgb *= mix(1.6, 2.6 * tow, sharp); roughnessFactor = mix(roughnessFactor, mix(.55, .22, warp), sharp); }`);
}
function dirt(s, rust) {
    s.uniforms.gNoise = { value: noiseTexture() }; s.uniforms.gRust = { value: rust };
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 gP; varying vec3 gN;').replace('#include <begin_vertex>', '#include <begin_vertex>\ngP = position; gN = normal;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 gP; varying vec3 gN; uniform mediump sampler3D gNoise; uniform float gRust;
float gn(vec3 p){ return texture(gNoise, p / ${N}.).r; }`).replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>
{ float big = gn(gP * 13.) * .6 + gn(gP * 29. + 7.) * .4, fine = gn(gP * 71. + 3.) * .55 + gn(gP * 190.) * .45, speck = gn(gP * 520.);
  float low = smoothstep(.56, .40, gP.y), up = smoothstep(.05, .95, normalize(gN).y);
  float rust = gRust * smoothstep(.50 - .16 * low, .74, big * .5 + fine * .5);
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.150, .058, .024) * (.45 + 1.1 * speck), rust);
  float bare = smoothstep(.4, .8, metalnessFactor);   // bare metal goes dull and stained
  diffuseColor.rgb *= mix(vec3(1.), mix(vec3(.40, .38, .35), vec3(.82), smoothstep(.25, .75, big * .55 + fine * .45)), bare);
  float dust = mix(up * (.03 + .30 * big) + .04 * big, .05 + .34 * big, low) * (.4 + 1.1 * fine);
  dust = clamp(dust, 0., .7);
  diffuseColor.rgb = mix(diffuseColor.rgb, mix(vec3(.185, .172, .150), vec3(.125, .098, .070), low) * (.8 + .4 * speck), dust);
  float rough = max(rust, dust); metalnessFactor *= 1. - .92 * rough; roughnessFactor = mix(roughnessFactor, .95, min(1., rough * 1.6)); }`);
}
