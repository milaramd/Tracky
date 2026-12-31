// The 3D car: loading, layers, picking, highlights, damage decals. Knows nothing about parts.
import * as T from '../vendor/three.js';
import { ZONES, MARKERS } from './zones.js';
import { surface } from './grime.js';
import { Places, studio } from './places.js';
import { Build } from './build.js';

T.BufferGeometry.prototype.computeBoundsTree = T.computeBoundsTree;
T.BufferGeometry.prototype.disposeBoundsTree = T.disposeBoundsTree;
T.Mesh.prototype.raycast = T.acceleratedRaycast;

const CAM = {  // position, target
  body: [[3.5, 1.7, 4.3], [0, .62, 0]],
  under: [[2.5, -4.6, 3.4], [0, .35, 0]],
  wheels: [[3.0, .55, 2.6], [.5, .35, .9]],
  engine: [[1.25, 2.35, 3.0], [0, .55, 1.35]],
  interior: [[2.3, 2.5, -1.0], [0, .62, -.1]],
};
export const VIEWS = {
  front: [[0, .9, 5.6], [0, .6, 0]], rear: [[0, .9, -5.6], [0, .6, 0]],
  left: [[5.6, .8, 0], [0, .62, 0]], right: [[-5.6, .8, 0], [0, .62, 0]],
  top: [[0, 6.2, .01], [0, .6, 0]], below: [[0, -5.4, .01], [0, .3, 0]],
};
export const CORNERS = {
  fl: [[2.35, .55, 2.55], [.70, .33, 1.466]], fr: [[-2.35, .55, 2.55], [-.70, .33, 1.466]],
  rl: [[2.35, .55, -2.35], [.70, .33, -1.26]], rr: [[-2.35, .55, -2.35], [-.70, .33, -1.26]],
};
const BODY_ZONES = new Set(Object.values(ZONES).filter(z => z.layer === 'body').map(z => z.id));
const CABIN = new Set(['seats', 'dash', 'console', 'door-panels', 'steering-wheel', 'radio', 'cluster', 'lighting-int', 'shifter', 'pedals', 'speakers', 'seatbelts']);
const PAN = new Set(['floor', 'heatshield']);
// what goes with a panel when it is taken off, though it is a section of its own
const RIDERS = { hood: ['badges__front'], trunk: ['badges__rear'], 'fender-fl': ['indicator__side-l'], 'fender-fr': ['indicator__side-r'], 'door-fl': ['glass-side__fl', 'mirror-l'], 'door-fr': ['glass-side__fr', 'mirror-r'], 'door-rl': ['glass-side__rl'], 'door-rr': ['glass-side__rr'] };
const SCATTERED = new Set(['glass-side', 'sill', 'indicator', 'badges']);   // sections with pieces on both sides of the car
const ROOFISH = new Set(['roof', 'windscreen', 'rear-window', 'glass-side', 'wipers']);
// theme colours are light-dark() pairs: let the browser resolve them to a plain rgb()
const probe = document.createElement('i'); probe.hidden = true; document.documentElement.append(probe);
const css = n => { probe.style.color = `var(${n})`; return getComputedStyle(probe).color; };

export class Stage extends EventTarget {
  constructor(canvas, labels) {
    super();
    this.canvas = canvas; this.labels = labels;
    this.inset = { right: 0, bottom: 0 }; this.hidden = new Set(); this.showHidden = false; this.showMarks = true; this.behind = false;
    this.layer = 'body'; this.ghost = false; this.wire = false; this.toggling = false; this.shields = false; this.wheelsOff = false; this.showStatus = true;
    this.calm = false; this.isolate = false; this.selected = null; this.hovered = null; this.over = []; this.pinMode = false;
    this.meshes = []; this.zoneMeshes = new Map(); this.pins = new Map(); this.markers = []; this.status = new Map(); this.callouts = [];
    this.r = new T.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
    this.r.setPixelRatio(Math.min(devicePixelRatio, 2)); this.r.toneMapping = T.ACESFilmicToneMapping; this.r.toneMappingExposure = 1.05;
    this.scene = new T.Scene();
    this.places = new Places(this.r); this.studio = this.places.fromShader(studio); this.scene.environment = this.studio.texture; this.ground = new T.Group(); this.scene.add(this.ground); this.build = new Build(this);
    const key = new T.DirectionalLight(0xffffff, 1.6); key.position.set(3, 6, 4);
    const low = new T.DirectionalLight(0xffffff, 2.2); low.position.set(-1, -5, 1.5); this.scene.add(key, low); this.lamps = { key, low };
    this.goneMat = new T.MeshBasicMaterial({ transparent: true, opacity: .14, depthWrite: false }); this.goneOver = Object.assign(this.goneMat.clone(), { opacity: .42 });
    this.wireMat = new T.LineBasicMaterial({ color: 0x55aaff, transparent: true, opacity: .6, depthWrite: false }); this.blank = new T.MeshBasicMaterial({ visible: false });
    this.cam = new T.PerspectiveCamera(32, 1, .05, 320);
    this.ctl = new T.OrbitControls(this.cam, canvas);
    Object.assign(this.ctl, { enableDamping: true, dampingFactor: .09, minDistance: .35, maxDistance: 11, zoomToCursor: true, rotateSpeed: .8 });
    this.ctl.addEventListener('change', () => this.draw());
    this.jump(CAM.body);
    this.ray = new T.Raycaster(); this.ray.firstHitOnly = true;
    this.ro = new ResizeObserver(() => this.resize()); this.ro.observe(canvas.parentElement); this.resize();
    this.bind();
  }

  async load(files, progress) {
    const loader = new T.GLTFLoader(), got = files.map(() => 0), size = files.map(f => f.bytes ?? 5e6);
    const all = await Promise.all(files.map((f, i) => loader.loadAsync(f.url, e => {
      got[i] = e.loaded; progress?.(Math.min(1, got.reduce((a, b) => a + b, 0) / size.reduce((a, b) => a + b, 0)));
    })));
    for (const [i, g] of all.entries()) {
      const mech = files[i].url.includes('/mech');
      g.scene.updateMatrixWorld(true);
      const add = [];
      g.scene.traverse(o => { if (o.isMesh) add.push(o); });
      for (const m of add) {
        // multi-material nodes arrive as a group of primitives: the zone name is on the parent
        const node = m.name.includes('__') ? m.name : m.parent.name;
        const name = node.replace(/_\d+$/, ''), [zone, detail = ''] = name.split('__');
        m.geometry.applyMatrix4(m.matrixWorld); m.position.set(0, 0, 0); m.quaternion.identity(); m.scale.set(1, 1, 1);
        m.geometry.computeBoundsTree();
        m.userData = { zone, detail, node: name, base: m.material, mat: m.material.name };
        if (m.material.name === 'paint' && !m.material.isMeshPhysicalMaterial) m.material = m.userData.base = this.lacquer ??= this.paint(m.material);
        if (!m.material.userData.surface) surface(m.material, mech);
        this.scene.add(m); this.meshes.push(m);
        if (!this.zoneMeshes.has(zone)) this.zoneMeshes.set(zone, []);
        this.zoneMeshes.get(zone).push(m);
      }
    }
    this.paintMats = new Set(this.meshes.filter(m => m.userData.mat === 'paint').map(m => m.userData.base));
    this.tailMats = new Set(this.meshes.filter(m => /^tail/.test(m.userData.mat)).map(m => m.userData.base));
    this.ghostMat = new T.MeshStandardMaterial({ color: 0x8d99a3, transparent: true, opacity: .09, depthWrite: false, roughness: .6 });
    const dot = document.createElement('canvas'); dot.width = dot.height = 64; const c = dot.getContext('2d');
    c.fillStyle = '#fff'; c.beginPath(); c.arc(32, 32, 28, 0, 7); c.fill(); c.fillStyle = '#14181c'; c.beginPath(); c.arc(32, 32, 19, 0, 7); c.fill();
    const tex = new T.CanvasTexture(dot);
    for (const [zone, p] of MARKERS) {
      if (this.zoneMeshes.has(zone)) continue;
      const s = new T.Sprite(new T.SpriteMaterial({ map: tex, depthTest: false, transparent: true })); s.position.set(...p); s.scale.setScalar(.055);
      s.userData = { zone, marker: true }; s.renderOrder = 5; this.scene.add(s); this.markers.push(s);
    }
    this.floorShadow(); this.apply(); this.ready = true;
  }
  /** Colour under clear lacquer: the lacquer is what mirrors the surroundings. */
  paint(base) { const m = new T.MeshPhysicalMaterial({ color: base.color, metalness: 0, roughness: .5, specularIntensity: .35, clearcoat: 1, clearcoatRoughness: .02, envMapIntensity: 1.15, side: base.side }); m.name = 'paint'; return m; }
  floorShadow() {
    this.shade = new T.TextureLoader().load('/models/shadow.webp', () => this.draw());
    this.shadow = new T.Mesh(new T.PlaneGeometry(3.4, 6.8), new T.MeshBasicMaterial({ color: 0, alphaMap: this.shade, transparent: true, opacity: .8, depthWrite: false }));
    this.shadow.rotation.x = -Math.PI / 2; this.shadow.raycast = () => {}; this.shadow.position.y = .001; this.ground.add(this.shadow);   // single sided: vanishes from below
  }
  /** Puts the car somewhere: a loaded place from places.js, or null for the studio. */
  setPlace(p) {
    if (this.place) { this.places.close(this.place); this.place = null; }
    if (p) { this.place = p; this.ground.add(p.group); this.scene.add(p.sun); this.sink(); }
    this.where = null; this.settle(); this.draw();
  }
  /** Raises the ground under the body: how a lowered car is shown. */
  lift(y, pitch) { this.ground.position.y = y; this.ground.rotation.x = -pitch; this.sink(); this.draw(); }
  sink() { this.ground.updateMatrix(); if (this.place) for (const m of this.place.mats) m.uniforms.sink.value.copy(this.ground.matrix).invert(); }
  /** From below, the ground would be in the way: it goes, the rest of the place stays. */
  settle() {
    const p = this.place, below = p && this.places.look(p, this.cam.position.clone().applyMatrix4(this.ground.matrix.clone().invert()));
    this.lamps.low.intensity = p ? T.MathUtils.lerp(.25, 2.2, below) : 2.2; if (this.where === (p ?? 'studio')) return;
    this.where = p ?? 'studio'; const work = p && this.layer !== 'body';
    // under the car, under the bonnet and in the cabin the place stays, but with a work light
    this.scene.environment = ((!work && p?.env) || this.studio).texture; this.scene.environmentIntensity = 1; this.lamps.key.intensity = p && !work ? 0 : 1.1;
    if (this.shadow) this.shadow.visible = !p && this.layer !== 'under';
  }

  // ---- what is shown ----
  visibility(m) {
    const { zone, detail } = m.userData, L = this.layer, body = BODY_ZONES.has(zone), roofish = ROOFISH.has(zone);
    const mine = this.selected && (zone === this.selected || m.userData.node === this.selectedNode);
    if (m.userData.kit ? L === 'wheels' && zone !== 'wheel' && zone !== 'tyre' : this.build.replaced.has(zone) || this.build.replaced.has(m.userData.node)) return 'hidden';
    if (this.isOff(m.userData)) { if (this.toggling) return 'gone'; if (!this.showHidden) return 'hidden'; }
    if (this.isolate && this.selected) return zone === this.selected ? 'solid' : 'ghost';
    if (mine) return 'solid';
    if (zone === 'underbody-shield' && !this.shields && L !== 'body') return 'hidden';
    if (this.wheelsOff && (zone === 'wheel' || zone === 'tyre')) return 'hidden';
    if (L === 'under' && CABIN.has(zone)) return 'hidden';
    if (L === 'body' || L === 'under') return this.ghost && (body || PAN.has(zone) || (L === 'body' && zone === 'underbody-shield')) ? 'ghost' : 'solid';   // underneath, the splash guards have their own button
    if (L === 'wheels') return this.ghost && (body || zone === 'floor') ? 'ghost' : CABIN.has(zone) ? 'hidden' : 'solid';
    if (L === 'engine') return zone === 'hood' || (zone === 'badges' && detail === 'front') ? 'hidden' : this.ghost && body ? 'ghost' : 'solid';
    if (L === 'interior') return roofish ? (detail.startsWith('trim') || detail.startsWith('frame') ? 'ghost' : 'hidden') : zone === 'hood' ? 'solid' : this.ghost && body ? 'ghost' : 'solid';
    return 'solid';
  }
  tinted(base, colour, k) {
    const key = `${base.uuid}|${colour}|${k}`; this.cache ??= new Map();
    let m = this.cache.get(key);
    if (!m) { m = base.clone(); surface(m); m.emissive = new T.Color(colour); m.emissiveIntensity = k; m.emissiveMap = null; this.cache.set(key, m); }
    m.color.copy(base.color).lerp(new T.Color(colour), k > .3 ? .55 : .3); if (m.map && k > .3) m.map = null;
    return m;
  }
  apply() {
    const sel = css('--select'), colours = { todo: css('--todo'), ordered: css('--ordered'), watch: css('--watch') };
    this.goneMat.color.set(sel); this.goneOver.color.set(sel);
    for (const m of this.meshes) {
      const v = this.visibility(m), { zone, base, node } = m.userData, wire = v === 'ghost' && this.wire && BODY_ZONES.has(zone), over = this.over.includes(zone) || this.over.includes(node); m.visible = v !== 'hidden';
      if (wire) this.lines(m).visible = true; else if (m.userData.lines) m.userData.lines.visible = false;
      if (v === 'ghost') { m.material = wire ? this.blank : this.ghostMat; m.renderOrder = 2; m.userData.pick = false; continue; }
      if (v === 'gone') { m.material = over ? this.goneOver : this.goneMat; m.renderOrder = 2; m.userData.pick = true; continue; }
      m.renderOrder = 0; m.userData.pick = v === 'solid';
      const st = this.showStatus && (this.status.get(node) ?? this.status.get(zone));
      if (zone === this.selected && !this.isolate && (!this.selectedNode || node === this.selectedNode)) m.material = this.tinted(base, sel, .38);
      else if (over) m.material = this.tinted(base, sel, .16);
      else if (st && colours[st]) m.material = this.tinted(base, colours[st], .24);
      else m.material = base;
    }
    for (const s of this.markers) s.visible = (this.layer === 'interior' || s.userData.zone === this.selected) && !(this.isolate && s.userData.zone !== this.selected);
    for (const p of this.pins.values()) { const z = p.userData.pin.zone; p.visible = this.showMarks && !this.build.replaced.has(p.userData.pin.zone) && p.userData.pin.status !== 'fixed' && !(this.isolate && z !== this.selected) && !!this.zoneMeshes.get(z)?.some(m => m.visible && m.userData.pick); }
    this.where = null; this.settle();
    this.placeCallouts(); this.draw();
  }
  setLayer(layer, fly = true) {
    this.layer = layer; this.build.stance(); this.ghost = layer === 'wheels'; this.wire = false; this.wheelsOff = layer === 'wheels'; this.isolate = false;
    this.apply(); if (fly) this.fly(CAM[layer]);
  }
  setPaint(hex) { this.carPaint = hex; this.build.materials(); this.cache?.clear(); this.apply(); }
  setPlate(text) {
    const mats = new Set(this.meshes.filter(m => m.userData.mat === 'plate').map(m => m.userData.base)), c = document.createElement('canvas'); c.width = 1040; c.height = 220; const x = c.getContext('2d');
    x.fillStyle = '#f4f4f0'; x.fillRect(0, 0, 1040, 220); x.fillStyle = '#0b3f9c'; x.fillRect(0, 0, 92, 220); x.strokeStyle = '#15171a'; x.lineWidth = 8; x.strokeRect(4, 4, 1032, 212);
    x.fillStyle = '#fff'; x.font = '600 56px "Barlow Condensed", sans-serif'; x.textAlign = 'center'; x.fillText('E', 46, 196);
    x.fillStyle = '#15171a'; x.font = '600 188px "Barlow Condensed", sans-serif'; x.textBaseline = 'middle'; x.fillText(text ?? '', 566, 120, 900);
    const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.flipY = false; t.anisotropy = 8;
    for (const m of mats) { m.map?.dispose(); m.map = t; m.color.set(0xffffff); m.roughness = .45; m.needsUpdate = true; }
    this.cache?.clear(); this.apply();
  }
  setStatus(map) { this.status = map; this.apply(); }
  select(zone, node = null) { this.selected = zone; this.selectedNode = node; this.hover(null); if (!zone) this.isolate = false; this.apply(); }

  /** Numbered bubbles: [{node, text, status}] */
  setCallouts(list) {
    this.labels.replaceChildren(); this.callouts = [];
    for (const c of list) {
      const m = this.meshes.filter(x => x.userData.node === c.node); if (!m.length) continue;
      const box = new T.Box3(); m.forEach(x => { x.geometry.boundingBox ?? x.geometry.computeBoundingBox(); box.union(x.geometry.boundingBox); });
      const el = document.createElement('button'); el.type = 'button'; el.textContent = c.text; el.className = 'callout'; el.dataset.status = c.status ?? 'none'; el.title = c.title ?? '';
      el.addEventListener('click', () => this.dispatchEvent(new CustomEvent('callout', { detail: c })));
      this.labels.append(el); this.callouts.push({ el, p: box.getCenter(new T.Vector3()) });
    }
    this.placeCallouts(); this.draw();
  }
  placeCallouts() {
    const { w, h, W, H } = this, v = new T.Vector3(), used = [];
    for (const { el, p } of this.callouts) {
      v.copy(p).project(this.cam); let x = (v.x * .5 + .5) * W, y = (-v.y * .5 + .5) * H;
      const off = v.z > 1 || x < 0 || y < 0 || x > w || y > h; el.hidden = off; if (off) continue;
      for (let i = 0; i < 8 && used.some(u => Math.hypot(u[0] - x, u[1] - y) < 27); i++) { x += 14; y -= 20; }
      used.push([x, y]); el.style.transform = `translate(${x}px,${y}px) translate(-50%,-50%)`;
    }
  }

  // ---- damage ----
  setPins(pins) {
    for (const p of this.pins.values()) { this.scene.remove(p); p.traverse(o => { o.geometry?.dispose(); }); }
    this.pins.clear();
    for (const pin of pins) this.pins.set(pin.id, this.buildPin(pin));
    this.apply();
  }
  buildPin(pin) {
    const g = new T.Group(), pos = new T.Vector3(...pin.pos), n = new T.Vector3(...pin.normal).normalize(), size = Math.max(.012, (pin.size_mm || 40) / 1000);
    g.userData = { pin };
    // the mark itself, true to scale, projected on the panel
    let target = null, best = .03; for (const m of this.zoneMeshes.get(pin.zone) ?? []) if (!m.userData.kit && m.userData.mat !== 'glass') { const d = m.geometry.boundsTree.closestPointToPoint(pos)?.distance ?? 1; if (d < best) { best = d; target = m; } }
    if (target) {
      const e = new T.Euler().setFromRotationMatrix(new T.Matrix4().lookAt(n, new T.Vector3(), Math.abs(n.y) > .95 ? new T.Vector3(0, 0, 1) : new T.Vector3(0, 1, 0)));
      const s = pin.kind === 'scratch' ? new T.Vector3(size, size * .22, .06) : new T.Vector3(size, size, .06);
      const d = new T.Mesh(new T.DecalGeometry(target, pos, e, s), new T.MeshStandardMaterial({ map: this.markTexture(pin.kind), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -6, roughness: .7 }));
      d.raycast = () => {}; d.renderOrder = 1; g.add(d);
    }
    const col = { 1: '--watch', 2: '--ordered', 3: '--todo' }; col[2] = '--mid';
    const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d');
    x.fillStyle = '#fff'; x.beginPath(); x.arc(32, 32, 29, 0, 7); x.fill(); x.fillStyle = css(col[pin.severity] ?? '--todo'); x.beginPath(); x.arc(32, 32, 23, 0, 7); x.fill();
    x.fillStyle = '#fff'; x.font = '600 28px Barlow, sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(String(pin.id), 32, 34);
    const s = new T.Sprite(new T.SpriteMaterial({ map: Object.assign(new T.CanvasTexture(c), { colorSpace: T.SRGBColorSpace }), transparent: true, sizeAttenuation: false, toneMapped: false, depthTest: false })); s.position.copy(pos).addScaledVector(n, .035); s.scale.setScalar(.038); s.renderOrder = 6; s.userData = { pin, n };
    g.add(s); this.scene.add(g); return g;
  }
  markTexture(kind) {
    this.marks ??= {}; if (this.marks[kind]) return this.marks[kind];
    const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d');
    // fixed pseudo-random sequence, so a mark looks the same each time
    let s = 7; const R = () => (s = (s * 16807) % 2147483647) / 2147483647;
    if (kind === 'rust' || kind === 'leak') {
      for (let i = 0; i < 240; i++) { const a = R() * 7, d = Math.sqrt(R()) * 52; x.fillStyle = kind === 'rust' ? `rgba(${120 + R() * 70},${50 + R() * 30},20,${.35 + R() * .5})` : `rgba(18,14,10,${.2 + R() * .3})`; x.beginPath(); x.arc(64 + Math.cos(a) * d, 64 + Math.sin(a) * d, 2 + R() * 7, 0, 7); x.fill(); }
    } else if (kind === 'scratch' || kind === 'crack') {
      x.lineCap = 'round'; for (let i = 0; i < 5; i++) { x.strokeStyle = i % 2 ? 'rgba(20,20,22,.8)' : 'rgba(235,238,240,.95)'; x.lineWidth = 2 + R() * 5; x.beginPath(); x.moveTo(4 + R() * 20, 30 + i * 16 + R() * 8); x.lineTo(64, 26 + i * 17 + R() * 10); x.lineTo(100 + R() * 24, 30 + i * 16 + R() * 8); x.stroke(); }
    } else {
      const g = x.createRadialGradient(56, 54, 4, 64, 64, 62); g.addColorStop(0, 'rgba(0,0,0,.62)'); g.addColorStop(.55, 'rgba(0,0,0,.28)'); g.addColorStop(.78, 'rgba(255,255,255,.42)'); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.fillRect(0, 0, 128, 128);
    }
    const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; return this.marks[kind] = t;
  }

  // ---- picking ----
  pick(cx, cy) {
    const b = this.canvas.getBoundingClientRect(), v = new T.Vector2((cx - b.left) / b.width * 2 - 1, -(cy - b.top) / b.height * 2 + 1);
    this.ray.setFromCamera(v, this.cam); this.ray.params.Sprite = {};
    const hit = this.ray.intersectObjects(this.meshes.filter(m => m.visible && m.userData.pick && !(this.pinMode === false && m.userData.mat === 'glass' && this.layer === 'interior')), false)[0];
    if (!this.pinMode && !this.toggling) {
      const sprites = [...this.pins.values()].filter(p => p.visible && p.children.at(-1).visible).map(p => p.children.at(-1)).concat(this.markers.filter(m => m.visible));
      const s = this.ray.intersectObjects(sprites, false)[0];
      if (s && (s.object.userData.marker || !hit || s.distance < hit.distance + .06)) return s.object.userData.pin ? { pin: s.object.userData.pin } : { zone: s.object.userData.zone };
    }
    if (!hit) return null;
    return { zone: hit.object.userData.zone, node: hit.object.userData.node, point: hit.point, normal: hit.face.normal.clone().multiplyScalar(hit.face.normal.dot(this.ray.ray.direction) > 0 ? -1 : 1) };
  }
  bind() {
    let down = null, last = 0;
    this.canvas.addEventListener('pointerdown', e => { down = down ? { multi: true } : { x: e.clientX, y: e.clientY, t: performance.now() }; this.flight = null; });
    this.canvas.addEventListener('pointercancel', () => { down = null; });
    this.canvas.addEventListener('pointerup', e => {
      const d = down; down = null;
      if (!d || d.multi || Math.hypot(e.clientX - d.x, e.clientY - d.y) > 7 || performance.now() - d.t > 600) return;
      const hit = this.pick(e.clientX, e.clientY), twice = performance.now() - last < 320; last = performance.now();
      if (this.pinMode) { if (hit) this.dispatchEvent(new CustomEvent('pin', { detail: hit })); return; }
      if (hit?.pin) this.dispatchEvent(new CustomEvent('pinpick', { detail: hit.pin }));
      else if (twice && this.selected && !this.toggling) this.focus(this.selected);
      else this.dispatchEvent(new CustomEvent('pick', { detail: hit }));
    });
    let raf = 0;
    this.canvas.addEventListener('pointermove', e => {
      if (e.pointerType !== 'mouse' || e.buttons || raf) return;
      raf = requestAnimationFrame(() => {
        raf = 0; const h = this.pick(e.clientX, e.clientY), z = h?.pin ? null : h?.zone ?? null;
        this.canvas.style.cursor = this.pinMode ? 'crosshair' : h ? 'pointer' : 'grab';
        if (this.hover(z && (this.toggling ? this.group(h) : [z]))) this.apply();
        this.dispatchEvent(new CustomEvent('hover', { detail: h && { ...h, off: this.toggling && this.isOff(h), x: e.clientX, y: e.clientY } }));
      });
    });
    this.canvas.addEventListener('pointerleave', () => { if (this.hover(null)) this.apply(); this.dispatchEvent(new CustomEvent('hover', { detail: null })); });
    this.canvas.addEventListener('webglcontextrestored', () => this.draw());
  }

  // ---- camera ----
  focus(zone, node) {
    const list = (this.zoneMeshes.get(zone) ?? []).filter(m => !node || m.userData.node === node), box = new T.Box3();
    if (list.length) list.forEach(m => { m.geometry.boundingBox ?? m.geometry.computeBoundingBox(); box.union(m.geometry.boundingBox); });
    else { const s = this.markers.find(x => x.userData.zone === zone); if (!s) return; box.setFromCenterAndSize(s.position, new T.Vector3(.5, .5, .5)); }
    const c = box.getCenter(new T.Vector3()), size = Math.max(.16, box.getSize(new T.Vector3()).length() / 2);
    const fov = Math.min(this.cam.fov, 2 * Math.atan(Math.tan(this.cam.fov * Math.PI / 360) * this.cam.aspect) * 180 / Math.PI);
    const dir = this.cam.position.clone().sub(this.ctl.target).normalize(), low = this.layer === 'under';
    if (low && dir.y > -.25) dir.set(dir.x || .3, -.75, dir.z || .4).normalize();
    if (!low && this.layer !== 'wheels' && dir.y < .1) dir.y = .3;
    if (Math.abs(c.x) > .5 && Math.sign(dir.x) !== Math.sign(c.x)) dir.x *= -1;     // look from the side the part is on
    const d = Math.min(8, size / Math.sin(fov * Math.PI / 360) * 1.15);
    this.fly([c.clone().addScaledVector(dir.normalize(), d).toArray(), c.toArray()]);
  }
  flyToPin(pin) { const p = new T.Vector3(...pin.pos), n = new T.Vector3(...pin.normal); this.fly([p.clone().addScaledVector(n, 1.3).add(new T.Vector3(.12, .12, .12)).toArray(), pin.pos]); }
  /** Sections and parts under the mouse; true if that changed. */
  hover(keys) { const was = this.hovered; this.over = keys ?? []; this.hovered = keys && keys.join(); return was !== this.hovered; }
  /** The edges of a panel, made the first time they are needed. */
  lines(m) {
    if (m.userData.lines) return m.userData.lines;
    const l = new T.LineSegments(m.geometry.userData.edges ??= new T.EdgesGeometry(m.geometry, 18), this.wireMat); l.raycast = () => {}; l.renderOrder = 2; m.add(l); return m.userData.lines = l;
  }
  isOff({ zone, node }) { return this.hidden.has(zone) || this.hidden.has(node); }
  /** What comes off in one piece with the tapped mesh: a panel with all that sits on it, a wheel with its tyre, otherwise the one part. First the piece it counts as. */
  group({ zone, node }) {
    if (zone === 'wheel' || zone === 'tyre') { const c = node.slice(-2); return ['tyre', 'wheel'].flatMap(z => [...new Set((this.zoneMeshes.get(z) ?? []).map(m => m.userData.node))]).filter(n => n.endsWith(c)); }
    return BODY_ZONES.has(zone) && !SCATTERED.has(zone) ? [zone, ...(RIDERS[zone] ?? [])] : [node];
  }
  /** Takes off what was tapped, or puts it back. */
  flip(hit) {
    const off = this.isOff(hit), keys = this.group(hit); for (const k of off ? [...keys, hit.zone, hit.node] : keys) this.hidden[off ? 'delete' : 'add'](k);
    if (!off) this.showHidden = false; this.apply();
  }
  /** How many pieces are off, a door with its window and mirror counted once. */
  get offCount() { const with_ = new Set([...this.hidden].flatMap(k => this.group({ zone: k.split('__')[0], node: k }).slice(1))); return [...this.hidden].filter(k => !with_.has(k)).length; }
  /** Hides one part or a whole section, or shows it again. */
  hide(key, on = true) { this.hidden[on ? 'add' : 'delete'](key); if (on) this.showHidden = false; this.apply(); }
  /** Back to the opening view, the one a place was composed for. */
  home(fly) { const v = this.where?.info?.view ?? this.place?.info.view, c = v ? [v.pos, v.target] : CAM.body; if (fly) this.fly(c); else { this.jump(c); this.draw(); } }
  jump([p, t]) { this.cam.position.set(...p); this.ctl.target.set(...t); this.fit(); this.ctl.update(); }
  fit() {   // presets assume a wide stage: step back on a narrow one
    if (this.shape >= 1.25) return;
    const d = this.cam.position.clone().sub(this.ctl.target); this.cam.position.copy(this.ctl.target).addScaledVector(d, 1.25 / this.shape);
  }
  fly([p, t]) {
    if (this.cam.aspect > 1 && Math.abs(p[1]) > 5 && !p[0]) p = [.01, p[1], 0];   // straight above or below: lay the car along the wide side
    const to = new T.Vector3(...p), tt = new T.Vector3(...t);
    if (this.shape < 1.25 && to.distanceTo(tt) > 3) to.sub(tt).multiplyScalar(1.25 / this.shape).add(tt);
    if (this.calm || matchMedia('(prefers-reduced-motion: reduce)').matches) { this.cam.position.copy(to); this.ctl.target.copy(tt); this.ctl.update(); return this.draw(); }
    // interpolate around the target, not through the car
    const s0 = new T.Spherical().setFromVector3(this.cam.position.clone().sub(this.ctl.target)), s1 = new T.Spherical().setFromVector3(to.clone().sub(tt)), t0 = this.ctl.target.clone();
    let dth = s1.theta - s0.theta; dth -= Math.round(dth / (2 * Math.PI)) * 2 * Math.PI;
    this.flight = { start: performance.now(), dur: 750, f: k => {
      const e = k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2, s = new T.Spherical(s0.radius + (s1.radius - s0.radius) * e, s0.phi + (s1.phi - s0.phi) * e, s0.theta + dth * e).makeSafe();
      this.ctl.target.lerpVectors(t0, tt, e); this.cam.position.setFromSpherical(s).add(this.ctl.target); } };
    this.draw();
  }
  /** Width against height, but never taller than square: a taller view keeps the car's size and only adds room. */
  get shape() { const v = this.view(); return Math.max(1, v.w / v.h); }
  /** The part of the window that no panel covers. The car is centred in it, the picture itself fills the window and goes on behind the glass. */
  view() { const b = this.canvas.parentElement; return { w: Math.max(1, b.clientWidth - this.inset.right), h: Math.max(1, b.clientHeight - this.inset.bottom), W: b.clientWidth, H: b.clientHeight }; }
  resize(now = false) {
    const { w, h, W, H } = this.view(), key = `${w} ${h} ${W} ${H} ${this.behind}`; if (key === this.sized || !W || !H) return;
    if (`${W} ${H}` !== this.buffer) { this.buffer = `${W} ${H}`; this.r.setSize(W, H, false); }
    this.sized = key; Object.assign(this, { w, h, W, H }); this.r.setScissorTest(!this.behind); if (!this.behind) this.r.setScissor(0, Math.max(0, H - h - 16), w, h + 16);   // solid panels: draw nothing under them
    this.cam.aspect = w / h; this.cam.zoom = Math.min(1, w / h); this.cam.setViewOffset(w, h, 0, 0, W, H);
    if (now) this.frame(); else { this.placeCallouts(); this.draw(); }
  }
  draw() { if (this.queued) return; this.queued = true; requestAnimationFrame(() => this.frame()); }   // renders only when something changed
  frame() {
    this.queued = false;
    if (this.flight) { const k = Math.min(1, (performance.now() - this.flight.start) / this.flight.dur); this.flight.f(k); if (k === 1) this.flight = null; this.draw(); }
    this.ctl.update(); this.settle(); const v = new T.Vector3(); for (const p of this.pins.values()) { const l = p.children.at(-1); l.visible = v.copy(this.cam.position).sub(l.position).normalize().dot(l.userData.n) > .02;
    } /* labels never sink into the body, those on the far side go */ this.placeCallouts(); this.r.render(this.scene, this.cam);
  }
}
