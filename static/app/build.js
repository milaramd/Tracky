// What the car wears in 3D: paint, wheels, stance, body parts, glass, lights. Knows nothing about the page.
// To lower the car, the body stays where it is and wheels and ground come up: marks, labels and part positions keep their coordinates.
import * as T from '../vendor/three.js';
import { surface } from './grime.js';

export const STOCK = { paint: null, finish: 'gloss', trim: 'chrome', front: 0, rear: 0, camberF: 0, camberR: 0, spaceF: 0, spaceR: 0, wheel: null, rim: null, lip: null, caliper: null, tintF: 0, tintR: 0, smoke: 0, clearInd: false, lamps: false, bulb: 'halogen', debadge: false, wood: false, parts: {} };
export const FINISH = {
  gloss: ['Gloss', { metalness: 0, roughness: .5, specularIntensity: .35, clearcoat: 1, clearcoatRoughness: .02, envMapIntensity: 1.45 }],
  metallic: ['Metallic', { metalness: .72, roughness: .36, specularIntensity: 1, clearcoat: 1, clearcoatRoughness: .02, envMapIntensity: 1.1 }],
  pearl: ['Pearl', { metalness: .45, roughness: .3, specularIntensity: 1, clearcoat: 1, clearcoatRoughness: .02, envMapIntensity: 1.1, iridescence: .85, iridescenceIOR: 1.6 }],
  satin: ['Satin', { metalness: .25, roughness: .42, specularIntensity: .8, clearcoat: .35, clearcoatRoughness: .38, envMapIntensity: 1 }],
  matte: ['Matte', { metalness: 0, roughness: .82, specularIntensity: .5, clearcoat: 0, clearcoatRoughness: 1, envMapIntensity: 1 }],
  chrome: ['Chrome', { metalness: 1, roughness: .04, specularIntensity: 1, clearcoat: 0, clearcoatRoughness: 0, envMapIntensity: 1.2 }],
};
export const RIMS = { silver: ['Silver', '#b9bcc0', .8, .34], graphite: ['Graphite', '#666a70', .8, .36], black: ['Gloss black', '#08080a', .3, .22], matte: ['Matte black', '#0d0d0f', .1, .7], gold: ['Gold', '#b08436', .85, .34], bronze: ['Bronze', '#6d4a2c', .8, .4], white: ['White', '#e6e6e2', .1, .38], chrome: ['Polished', '#d6d8da', 1, .1] };
export const BULBS = { halogen: ['Halogen', 0xffb865, 0xfff1d6], xenon: ['Xenon', 0xdfeaff, 0xd3e3ff] };   // name, side light, beam
const AXLE = 1.3625, HUB = .782, CORNERS = [['fl', 1, AXLE], ['fr', -1, AXLE], ['rl', 1, -AXLE], ['rr', -1, -AXLE]];

export class Build {
  constructor(stage) { this.s = stage; this.now = { ...STOCK, parts: {} }; this.kit = new Map(); this.files = new Map(); this.fitted = []; this.replaced = new Set(); this.loader = new T.GLTFLoader(); }

  load(id) { if (!this.files.has(id)) this.files.set(id, this.loader.loadAsync(`/kit/${id}.glb`).then(g => { g.scene.updateMatrixWorld(true); return g.scene; }).catch(e => { this.files.delete(id); throw e; })); return this.files.get(id); }

  /** Dresses the car. Loads what is missing first, so nothing disappears in between; a later call wins. */
  async dress(state) {
    const b = this.now = { ...STOCK, ...state, parts: { ...state.parts } }, ticket = this.ticket = {}, wheel = this.kit.get(b.wheel), parts = Object.values(b.parts).map(id => this.kit.get(id)).filter(Boolean);
    const need = [...(wheel ? [wheel.id, wheel.rear?.file] : []), ...parts.map(p => p.id)].filter(Boolean), scenes = new Map(await Promise.all(need.map(async id => [id, await this.load(id)]))); if (ticket !== this.ticket) return;
    const key = JSON.stringify([b.wheel, b.parts, b.debadge]);
    if (key !== this.fittedKey) {
      this.fittedKey = key; for (const m of this.fitted) { m.removeFromParent(); this.s.meshes.splice(this.s.meshes.indexOf(m), 1); const z = this.s.zoneMeshes.get(m.userData.zone); z?.splice(z.indexOf(m), 1); m.userData.own && m.geometry.dispose(); } this.fitted = [];
      this.replaced = new Set(parts.flatMap(p => p.replaces ?? [])); if (b.debadge) this.replaced.add('badges'); if (wheel) { this.replaced.add('wheel'); this.replaced.add('tyre'); this.mount(wheel, scenes.get(wheel.id), scenes.get(wheel.rear?.file)); }
      for (const p of parts) this.fit(scenes.get(p.id));
    }
    this.materials(); this.stance(); this.s.cache?.clear(); this.s.apply();
  }
  add(geometry, material, zone, detail, own) {
    if (!geometry.attributes._ao) geometry.setAttribute('_ao', new T.BufferAttribute(new Uint8Array(geometry.attributes.position.count).fill(255), 1, true));
    if (!geometry.boundsTree) geometry.computeBoundsTree();
    const m = new T.Mesh(geometry, material); m.userData = { zone, detail, node: `${zone}__${detail}`, base: material, mat: material.name, kit: true, own };
    this.s.scene.add(m); this.s.meshes.push(m); if (!this.s.zoneMeshes.has(zone)) this.s.zoneMeshes.set(zone, []); this.s.zoneMeshes.get(zone).push(m); this.fitted.push(m); return m;
  }
  /** The car's own material of that name, so that paint, glass and chrome always match; otherwise the one from the file. */
  material(m, name = m.name) {
    const own = this.mats ??= new Map(); if (own.has(name)) return own.get(name);
    const car = this.s.meshes.find(x => !x.userData.kit && x.userData.mat === name)?.userData.base, use = car && !/^rim/.test(name) ? car : m.clone(); use.name = name; if (!use.userData.surface) surface(use, false); own.set(name, use); return use;
  }
  each(scene, f) { scene.traverse(o => { if (!o.isMesh) return; const node = (o.name.includes('__') ? o.name : o.parent.name).replace(/_\d+$/, ''), [zone, detail = ''] = node.split('__'); if (!o.userData.baked) { o.geometry = o.geometry.clone().applyMatrix4(o.matrixWorld); o.userData.baked = true; } f(o, zone, detail); }); }
  fit(scene) { this.each(scene, (o, zone, detail) => this.add(o.geometry, this.material(o.material), zone, detail)); }
  mount(k, scene, rear = scene) {
    const tyre = { f: this.tyre(k.tyre, k.width), r: this.tyre(k.rear?.tyre ?? k.tyre, k.rear?.width ?? k.width) }, rubber = this.material(Object.assign(new T.MeshStandardMaterial({ color: 0x0b0b0c, roughness: .88 }), { name: 'tyre' }));
    for (const [c, side] of CORNERS) {
      this.each(c[0] === 'r' ? rear : scene, (o, zone, detail) => { const m = this.add(o.geometry, this.material(o.material, o.material.name === 'lip' ? 'rim-lip' : undefined), 'wheel', `${detail}-${c}`); m.userData.corner = c; });
      const m = this.add(tyre[c[0]].geometry, rubber, 'tyre', c); m.userData.corner = c; m.userData.radius = tyre[c[0]].radius;
    }
    const mid = s => { const box = new T.Box3(); this.each(s, o => { o.geometry.computeBoundingBox(); box.union(o.geometry.boundingBox); }); return (box.min.x + box.max.x) / 2; }; this.wheelMid = { f: mid(scene), r: mid(rear) };
    this.radius = { f: tyre.f.radius, r: tyre.r.radius };
  }
  /** Tyre from its size, e.g. 225/45 R17, turning round x. */
  tyre(size, rim) {
    const [, w, a, d] = /(\d+)\/(\d+)\D+(\d+)/.exec(size).map(Number), W = w / 2000, r0 = d * .0127, h = w * a / 1e5, R = r0 + h, p = [];
    const b = rim * .0127, side = [[b + .003, r0 + .015], [b + .004, r0 + .019], ...[[.93, .1], [.985, .24], [1, .42], [.975, .62], [.93, .78], [.885, .90], [.82, .965]].map(([x, t]) => [x * W * 1.02, r0 + .019 + t * (h - .019)])];   // starts hidden behind the rim's flange, so it never covers the lip
    for (const [x, r] of side) p.push([-x, r]); const grooves = [-.52, -.2, .2, .52], g = .035;
    for (const c of grooves) p.push([(c - g) * W, R - .0012 * c * c * 4], [(c - g) * W + .0004, R - .0075], [(c + g) * W - .0004, R - .0075], [(c + g) * W, R - .0012 * c * c * 4]);
    for (const [x, r] of side.reverse()) p.push([x, r]);
    const geometry = new T.LatheGeometry(p.map(([x, r]) => new T.Vector2(r, x)), 96); geometry.rotateZ(-Math.PI / 2); geometry.deleteAttribute('uv');
    const ao = new Uint8Array(geometry.attributes.position.count), v = geometry.attributes.position; for (let i = 0; i < ao.length; i++) ao[i] = Math.hypot(v.getY(i), v.getZ(i)) < R - .005 && Math.abs(v.getX(i)) < W * .6 ? 60 : 225;
    geometry.setAttribute('_ao', new T.BufferAttribute(ao, 1, true)); return { geometry, radius: R };
  }
  /** Height, camber and track. Only in the body view: elsewhere the standard positions fit the axle parts. */
  stance() {
    const b = this.now, on = this.s.layer === 'body', k = this.kit.get(b.wheel), rad = c => k ? this.radius[c] : .317, low = { f: on ? b.front / 1000 : 0, r: on ? b.rear / 1000 : 0 };
    // the hubs rise by what the car comes down, the ground sits one tyre radius below them
    const hub = c => .317 + low[c], gf = hub('f') - rad('f'), gr = hub('r') - rad('r');
    this.s.lift((gf + gr) / 2, Math.atan((gf - gr) / (2 * AXLE)));
    for (const m of this.s.meshes) {
      const { zone, node, kit } = m.userData, c = m.userData.corner ?? (/^(wheel|tyre|brake-|hub-)/.test(zone) ? /(?:-|__)([fr][lr])$/.exec(node)?.[1] ?? (/-(l|r)$/.test(node) ? (zone.includes('rear') ? 'r' : 'f') + node.at(-1) : null) : null); if (!c) continue;
      const sd = c[1] === 'l' ? 1 : -1, z = c[0] === 'f' ? AXLE : -AXLE, ax = c[0], camber = on ? b[ax === 'f' ? 'camberF' : 'camberR'] : 0, space = on ? b[ax === 'f' ? 'spaceF' : 'spaceR'] / 1000 : 0, turn = new T.Matrix4().makeRotationZ(-sd * camber * Math.PI / 180), M = new T.Matrix4();
      if (kit) {
        const et = ((ax === 'r' && k?.rear?.et) || k?.et || 47) / 1000, x = zone === 'tyre' ? 0 : this.wheelMid[ax];
        M.makeTranslation(sd * (HUB - et + space), hub(ax), z).multiply(turn); if (sd < 0) M.multiply(new T.Matrix4().makeRotationY(Math.PI)); M.multiply(new T.Matrix4().makeTranslation(-x, 0, 0));
      } else M.makeTranslation(sd * (.735 + space), hub(ax), z).multiply(turn).multiply(new T.Matrix4().makeTranslation(-sd * .735, -.317, -z));
      m.matrixAutoUpdate = false; m.matrix.copy(M); m.matrixWorldNeedsUpdate = true;
    }
  }
  materials() {
    const b = this.now, s = this.s, set = (name, f) => { for (const m of new Set(s.meshes.filter(x => x.userData.mat === name).map(x => x.userData.base))) f(m); };
    set('paint', m => { m.color.set(b.paint ?? s.carPaint ?? '#0b0b0d'); Object.assign(m, { iridescence: 0 }, FINISH[b.finish]?.[1] ?? FINISH.gloss[1]); m.needsUpdate = true; });
    const [, hex, metal, rough] = RIMS[b.rim ?? this.kit.get(b.wheel)?.colours?.[0]] ?? RIMS.silver;
    for (const n of ['rim', 'rim-dark']) set(n, m => { if (!m.userData.was) m.userData.was = [m.color.getHex(), m.metalness, m.roughness]; if (!b.wheel && !b.rim) { const w = m.userData.was; m.color.set(w[0]); m.metalness = w[1]; m.roughness = w[2]; } else { m.color.set(hex); if (n === 'rim-dark') m.color.multiplyScalar(.45); m.metalness = metal; m.roughness = rough; } });
    set('rim-lip', m => { const c = RIMS[b.lip] ?? RIMS.chrome; m.color.set(c[1]); m.metalness = c[2]; m.roughness = c[3]; });
    // window surrounds: bright or black. Kidneys and lamps are chrome too, so the surrounds get a material of their own
    for (const m of s.meshes) {
      const u = m.userData; if (u.kit) continue;
      if (u.mat === 'chrome' && /^(glass-side|door-[fr][lr]|windscreen|rear-window|roof|quarter-[lr])$/.test(u.zone)) { u.stock ??= u.base; if (b.trim === 'black') { this.blackTrim ??= surface(Object.assign(u.stock.clone(), { name: 'chrome', metalness: .1, roughness: .3 }), false); this.blackTrim.color.set('#08080a'); u.base = this.blackTrim; } else u.base = u.stock; }
      if (u.mat === 'walnut') { u.stock ??= u.base; u.base = b.wood ? u.stock : this.plainTrim ??= surface(Object.assign(u.stock.clone(), { name: 'walnut', map: null, color: new T.Color('#1b1c1e'), roughness: .6 }), false); }
      if (u.mat === 'glass') { const rear = /-?r[lr]$/.test(u.detail) || u.zone === 'rear-window' || /quarter/.test(u.node); u.stock ??= u.base; const tint = (rear ? b.tintR : b.tintF) / 100, slot = rear ? 'glassR' : 'glassF'; if (u.zone === 'windscreen') continue; if (!tint) u.base = u.stock; else { const g = this[slot] ??= surface(Object.assign(u.stock.clone(), { name: 'glass' }), false); g.color.copy(u.stock.color).multiplyScalar(1 - .85 * tint); g.opacity = u.stock.opacity + (.985 - u.stock.opacity) * tint; u.base = g; } }
      if (/^brake-/.test(u.zone) && /caliper/.test(u.detail) && !/bolt|pin/.test(u.detail)) { u.stock ??= u.base; if (!b.caliper) u.base = u.stock; else { this.caliper ??= surface(new T.MeshStandardMaterial({ name: 'caliper', roughness: .4, metalness: .1 }), false); this.caliper.color.set(b.caliper); u.base = this.caliper; } }
    }
    const stockOpacity = m => m.userData.stockOpacity ??= m.opacity;
    const smoke = (m, min = 0) => T.MathUtils.lerp(Math.max(stockOpacity(m), min), .9, b.smoke / 100);
    set('tail', m => {
      m.color.set(0x8c0405).lerp(new T.Color(0x120303), b.smoke / 100);
      // Alpha also attenuates emission. Restore the lit lens opacity while keeping the unlit reflectors visible.
      m.opacity = smoke(m, b.lamps ? .6 : 0);
      m.emissive.set(b.lamps ? 0xff0006 : 0); m.emissiveIntensity = b.lamps ? .8 - .5 * b.smoke / 100 : 0;   // stronger turns orange in the tone mapping
    });
    set('lens-red', m => { m.color.set(0x8c0405).lerp(new T.Color(0x120303), b.smoke / 100); m.opacity = smoke(m); });   // over LEDs: does not glow itself
    set('tailamber', m => { m.color.set(b.clearInd ? 0xd8dadc : 0xe06a10).lerp(new T.Color(0x201004), b.smoke / 100); m.opacity = smoke(m); });
    set('tailclear', m => { m.color.set(0xd9dbdb).lerp(new T.Color(0x0c0b0a), Math.min(1, b.smoke / 60)); m.opacity = smoke(m); });
    set('amber', m => { m.userData.was ??= m.color.getHex(); m.color.set(b.clearInd ? 0xdfe3e6 : m.userData.was); const opacity = stockOpacity(m); m.opacity = b.clearInd ? .35 : opacity; });
    // the parts that light up in tuned lamps; lamps 'side' lights them without the beam
    for (const [name, lit] of Object.entries({ halo: BULBS[b.bulb]?.[1] ?? BULBS.halogen[1], 'led-white': 0xeef4ff, 'led-red': 0xff0008 })) set(name, m => { m.userData.was ??= m.color.getHex(); m.color.set(b.lamps ? 0 : m.userData.was); m.emissive.set(b.lamps ? lit : 0); m.emissiveIntensity = b.lamps ? name === 'led-red' ? 1 : 1.7 : 0; });   // black while lit: white plastic would wash the colour out
    this.lamps(b.lamps === true, (BULBS[b.bulb] ?? BULBS.halogen)[2]);
  }
  lamps(on, color) {
    if (on && !this.glow) {
      const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'), g = x.createRadialGradient(64, 64, 0, 64, 64, 64); g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(.12, 'rgba(255,250,235,.75)'); g.addColorStop(.35, 'rgba(255,240,210,.18)'); g.addColorStop(1, 'rgba(255,235,200,0)'); x.fillStyle = g; x.fillRect(0, 0, 128, 128);
      const map = new T.CanvasTexture(c), beam = document.createElement('canvas'); beam.width = 96; beam.height = 192; const y = beam.getContext('2d'), I = y.createImageData(96, 192);
      for (let i = 0; i < 96 * 192; i++) { const u = (i % 96 + .5) / 48 - 1, v = 1 - (Math.floor(i / 96) + .5) / 192, w = .22 + .5 * v, lobe = c => Math.exp(-(((u - c) / w) ** 2) * 2.2), t = Math.min(1, v / .16); I.data.set([255, 243, 218, 255 * Math.min(1, .75 * (lobe(-.28) + lobe(.28))) * t * t * (1 - v) ** 1.6 * Math.max(0, 1 - Math.abs(u) ** 6)], i * 4); }
      y.putImageData(I, 0, 0);
      this.glow = new T.Group();
      const spot = (z, node, size, color) => {
        const b = new T.Box3();
        for (const m of this.s.meshes) {
          if (m.userData.zone !== node || m.userData.kit) continue;
          m.geometry.computeBoundingBox(); b.union(m.geometry.boundingBox);
        }
        if (b.isEmpty()) return;
        const p = b.getCenter(new T.Vector3());
        // The dipped beam is the outer projector. Sit just ahead of the glass so
        // the divider between the two bowls doesn't slice through the flare.
        if (z > 0) { p.z = b.max.z - .066; p.x += Math.sign(p.x) * .09 * (b.max.x - b.min.x); }
        // Centre the glow on the red chamber, clear of the fluted backing.
        else { p.z = b.min.z + .01; p.y -= .03; }
        const s = new T.Sprite(new T.SpriteMaterial({ map, color, opacity: z > 0 ? 1 : .43, blending: T.AdditiveBlending, depthWrite: false, transparent: true }));
        s.position.copy(p); s.scale.setScalar(size); s.renderOrder = 4; this.glow.add(s);
      };
      spot(1, 'headlight-l', .34, 0xfff1d6); spot(1, 'headlight-r', .34, 0xfff1d6); spot(-1, 'taillight-l', .36, 0xff2a14); spot(-1, 'taillight-r', .36, 0xff2a14); this.s.scene.add(this.glow);
      this.beam = new T.Mesh(new T.PlaneGeometry(5.6, 9), new T.MeshBasicMaterial({ map: new T.CanvasTexture(beam), blending: T.AdditiveBlending, depthWrite: false, transparent: true, opacity: .8 })); this.beam.rotation.set(-Math.PI / 2, 0, Math.PI); this.beam.position.set(0, .006, 6.6); this.beam.raycast = () => {}; this.s.ground.add(this.beam);
    }
    if (this.glow) {
      this.glow.visible = on;
      this.beam.visible = on && this.now.parts.lights !== 'lights-blank';
      for (const s of this.glow.children) if (s.position.z > 0) { s.visible = this.beam.visible; s.material.color.set(color); }
      this.beam.material.color.set(color);
    }
  }
}
