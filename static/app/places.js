// The place around the car: one 360° picture, projected from the point where it was taken onto simple geometry of the place,
// so walls and ground move correctly when the camera moves. The same picture lights the car and is what the paint reflects.
import * as T from '../vendor/three.js';

const VERT = `varying vec3 vDir; varying vec3 vPos; uniform vec3 eye; uniform mat4 sink;
void main(){ vec4 w = modelMatrix * vec4(position, 1.); vPos = (sink * w).xyz; vDir = vPos - eye; gl_Position = projectionMatrix * viewMatrix * w; }`;
// azimuth 0 = where the car points (+z), growing to the right of someone looking that way (-x)
const LOOKUP = `vec2 panoUv(vec3 d){ d = normalize(d); return vec2(atan(-d.x, d.z) / 6.283185307 + .5, asin(clamp(d.y, -1., 1.)) / 3.141592654 + .5); }`;
const FRAG = `varying vec3 vDir; varying vec3 vPos; uniform sampler2D pano; uniform sampler2D shade; uniform float shadow; uniform float dim; ${LOOKUP}
uniform vec3 eye; uniform vec3 cam; uniform float far; uniform float below; uniform float sky;
// where the ground was: the place mirrored at the horizon, softer and darker further down
vec3 nothing(vec3 d){ float k = smoothstep(0., .35, -d.y); d.y = abs(d.y); return textureLod(pano, panoUv(d), 5.5 * k).rgb * (1. - .5 * k); }
void main(){ vec2 uv = panoUv(vDir), g = vec2(fract(uv.x + .5) - .5, uv.y);   // two versions of u: the seam of one is smooth in the other
  vec2 dx = dFdx(uv), dy = dFdy(uv), gx = dFdx(g), gy = dFdy(g); if (abs(gx.x) + abs(gy.x) < abs(dx.x) + abs(dy.x)) { dx = gx; dy = gy; }
  vec3 c = textureGrad(pano, uv, dx, dy).rgb;
  if (vPos.y < .02) { vec2 s = vec2(vPos.x / 3.4 + .5, .5 - vPos.z / 6.8); if (all(greaterThan(s, vec2(0.))) && all(lessThan(s, vec2(1.)))) c *= 1. - shadow * texture(shade, s).r; }
  if (below > 0. && vPos.y < (sky > 0. ? eye.y : .05)) {   // the same colour for ground and sky along one line of sight, so nothing jumps when the ground goes
    if (below == 1. && sky == 0.) discard;
    c = mix(c, nothing(normalize(vPos - cam) * far + cam - eye), below); }
  gl_FragColor = vec4(c * dim, 1.);
  #include <colorspace_fragment>
}`;
// display picture -> light: undo the curve and give clipped highlights and the listed lamps their real strength back
const ENV_FRAG = `varying vec2 vUv; ${LOOKUP} uniform sampler2D pano; uniform float gain; uniform int n; uniform vec4 lampDir[12]; uniform vec4 lampCol[12];
void main(){ float a = (vUv.x - .5) * 6.283185307, e = (vUv.y - .5) * 3.141592654; vec3 d = vec3(cos(a) * cos(e), sin(e), sin(a) * cos(e));   // three.js has +x in the middle of its surroundings, our pictures have +z
  vec3 c = textureLod(pano, panoUv(d), 0.).rgb; float m = max(c.r, max(c.g, c.b)); c *= gain * (1. + 5. * smoothstep(.82, 1., m));
  for (int i = 0; i < n; i++) { float k = dot(d, lampDir[i].xyz), r = lampDir[i].w; c += lampCol[i].rgb * smoothstep(cos(r * 1.6), cos(r * .7), k); }
  gl_FragColor = vec4(c, 1.); }`;

// the photo studio when no place is chosen: one long soft light above, a strip along each side, a bright horizon at the ends
export const studio = `varying vec2 vUv; float box(vec2 p, vec2 c, vec2 s, float f){ vec2 d = abs(p - c) - s; return smoothstep(f, 0., max(d.x, d.y)); }
void main(){ float a = (vUv.x - .5) * 6.283185307, e = (vUv.y - .5) * 3.141592654; vec3 d = vec3(cos(a) * cos(e), sin(e), sin(a) * cos(e));
  vec3 c = mix(vec3(.05, .052, .056), vec3(.13, .135, .145), smoothstep(-.4, .6, d.y)); c += vec3(.30, .31, .33) * exp(-pow((d.y - .02) * 11., 2.));
  if (d.y > .05) { vec2 p = d.xz / d.y; c += vec3(4.6, 4.7, 4.9) * box(p, vec2(0.), vec2(.24, 2.2), .05); c += vec3(3.6, 3.7, 4.) * (box(p, vec2(1.9, 0.), vec2(.13, 3.4), .05) + box(p, vec2(-1.9, 0.), vec2(.13, 3.4), .05)); }
  gl_FragColor = vec4(c, 1.); }`;

export class Places {
  constructor(renderer) { this.r = renderer; this.pm = new T.PMREMGenerator(renderer); this.load = new T.GLTFLoader(); this.tex = new T.TextureLoader(); }

  /** info: contents of place.json, base: folder url */
  async open(info, base, shade) {
    const [pano, gltf] = await Promise.all([this.tex.loadAsync(base + 'pano.webp'), this.load.loadAsync(base + 'place.glb')]);
    pano.colorSpace = T.SRGBColorSpace; pano.wrapS = T.RepeatWrapping; pano.anisotropy = Math.min(8, this.r.capabilities.getMaxAnisotropy()); pano.generateMipmaps = true; pano.minFilter = T.LinearMipmapLinearFilter;
    const mat = new T.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, side: T.FrontSide, toneMapped: false,
      uniforms: { pano: { value: pano }, shade: { value: shade }, eye: { value: new T.Vector3(...info.eye) }, sink: { value: new T.Matrix4() }, shadow: { value: info.shadow ?? .8 }, dim: { value: 1 }, cam: { value: new T.Vector3() }, far: { value: info.far ?? 45 }, below: { value: 0 }, sky: { value: 0 } } });
    const group = new T.Group(); group.name = 'place'; gltf.scene.updateMatrixWorld(true);
    // A close pillar has an aisle side that the panorama cannot see. These meshes
    // carry light baked on all sides and cast their shadows into the panorama.
    const props = [];
    gltf.scene.traverse(o => {
      if (!o.isMesh) return;
      const near = o.name.startsWith('near_') && o.geometry.hasAttribute('color');
      const m = new T.Mesh(o.geometry, near ? new T.MeshBasicMaterial({ vertexColors: true, toneMapped: false }) : mat);
      m.applyMatrix4(o.matrixWorld); m.raycast = () => {}; m.renderOrder = -1; group.add(m);
      if (near) {
        const box = new T.Box3().setFromObject(m), centre = box.getCenter(new T.Vector3());
        props.push({ mesh: m, centre, width: Math.max(box.max.x - box.min.x, box.max.z - box.min.z) });
      }
    });
    const sky = new T.Mesh(new T.SphereGeometry(info.far ?? 45, 48, 32), mat.clone()); sky.material.side = T.BackSide; sky.material.uniforms.pano.value = pano; sky.material.uniforms.sky.value = 1; sky.material.depthWrite = false; sky.position.set(...info.eye); sky.renderOrder = -2; sky.raycast = () => {}; group.add(sky);
    const sun = new T.DirectionalLight(new T.Color(...(info.sun?.color ?? [1, 1, 1])), info.sun?.intensity ?? 0); sun.position.set(...(info.sun?.dir ?? [0, 1, 0])).multiplyScalar(10);
    return { info, props, eye: new T.Vector3(...info.eye), group, mats: [mat, sky.material], pano, sun, env: this.light(info, pano) };
  }
  /** c: the camera, seen from the ground. Below it only the ground goes; the point of projection follows the camera down, so that no gap opens under the walls. */
  look({ eye, mats, props }, c) {
    const below = 1 - T.MathUtils.smoothstep(c.y, .01, .1);
    for (const { uniforms: u } of mats) { u.cam.value.copy(c); u.eye.value.lerpVectors(eye, c, T.MathUtils.smoothstep(-c.y, 0, .5)); u.below.value = below; }
    // Cut away any foreground object between the orbit camera and the car.
    const r = Math.hypot(c.x, c.z);
    for (const { mesh, centre: p, width } of props) {
      const ahead = c.x * p.x + c.z * p.z;
      const offset = Math.abs(c.x * p.z - c.z * p.x);
      mesh.visible = !below && (ahead <= 0 || ahead > r * (r + width / 2) || offset > r * (Math.min(.72, p.y) + width / 2));
    }
    return below;
  }
  light(info, pano) {
    const L = info.lights ?? [], v4 = f => ({ value: Array.from({ length: 12 }, (_, i) => L[i] ? f(L[i]) : new T.Vector4()) });
    return this.fromShader(ENV_FRAG, { pano: { value: pano }, gain: { value: info.gain ?? 1 }, n: { value: Math.min(12, L.length) },
      lampDir: v4(l => new T.Vector4(...new T.Vector3(...l.dir).normalize().toArray(), l.size * Math.PI / 180)), lampCol: v4(l => new T.Vector4(...l.color.map(c => c * l.power), 0)) });
  }
  /** Draws surroundings with a shader and prepares them for reflections, mirror sharp up to 512 px per side of the cube. */
  fromShader(fragmentShader, uniforms = {}) {
    const rt = new T.WebGLRenderTarget(2048, 1024, { type: T.HalfFloatType, magFilter: T.LinearFilter, minFilter: T.LinearFilter, depthBuffer: false });
    const q = new T.Mesh(new T.PlaneGeometry(2, 2), new T.ShaderMaterial({ toneMapped: false, depthTest: false, vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }', fragmentShader, uniforms }));
    q.frustumCulled = false; const was = this.r.getRenderTarget(), test = this.r.getScissorTest(), s = new T.Scene(); s.add(q); this.r.setScissorTest(false); this.r.setRenderTarget(rt); this.r.render(s, new T.Camera()); this.r.setRenderTarget(was);
    rt.texture.mapping = T.EquirectangularReflectionMapping; const env = this.pm.fromEquirectangular(rt.texture); this.r.setScissorTest(test); rt.dispose(); q.geometry.dispose(); q.material.dispose(); return env;
  }
  close(p) { p.group.removeFromParent(); p.sun.removeFromParent(); p.group.traverse(o => o.geometry?.dispose()); p.mats.forEach(m => m.dispose()); p.props.forEach(o => o.mesh.material.dispose()); p.pano.dispose(); p.env.dispose(); }
}
