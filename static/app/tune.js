// The tuning page: try paint, wheels, stance, body parts, glass and lights on the car, see what is approved, keep versions.
import { h, icon, toast, guard, euro } from './ui.js';
import * as api from './api.js';
import { STOCK, FINISH, RIMS, BULBS } from './build.js';

const PAINTS = [['Jet black', '#08080a', 'gloss'], ['Black sapphire', '#0d1017', 'metallic'], ['Steel grey', '#4a4f55', 'metallic'], ['Titan silver', '#9ea2a5', 'metallic'], ['Alpine white', '#e9ebe8', 'gloss'], ['Orient blue', '#101c3a', 'metallic'], ['Topaz blue', '#1f3c78', 'metallic'], ['Estoril blue', '#16429c', 'metallic'], ['Laguna blue', '#1b7fc4', 'gloss'], ['Mystic blue', '#23406b', 'pearl'], ['Oxford green', '#0f2a20', 'metallic'], ['Imola red', '#8e0d14', 'gloss'], ['Siena red', '#5b121b', 'metallic'], ['Phoenix yellow', '#c69a1c', 'pearl'], ['Techno violet', '#3b2455', 'metallic'], ['Nardo grey', '#74787b', 'gloss']];
const SLOTS = [['front', 'Front bumper'], ['rear', 'Rear bumper'], ['skirts', 'Side skirts'], ['spoiler', 'Boot spoiler'], ['roof', 'Roof spoiler'], ['lip', 'Front lip'], ['canards', 'Canards'], ['diffuser', 'Diffuser'], ['hood', 'Bonnet'], ['grille', 'Kidneys'], ['mirrors', 'Mirrors'], ['arches', 'Wide arches'], ['vents', 'Wing vents'], ['exhaust', 'Exhaust tips']];
const LIGHTS = [['lights', 'Headlights'], ['taillights', 'Tail lights']];
const HOST = { lip: 'front', canards: 'front', diffuser: 'rear', exhaust: 'rear' };   // these sit on a bumper
const KINDS = [['mesh', 'Mesh'], ['spoke', '5 to 7 spokes'], ['multi', 'Many spokes'], ['split', 'Split rims'], ['aero', 'Rally and aero']];
const TABS = [['paint', 'Paint'], ['wheels', 'Wheels'], ['stance', 'Stance'], ['body', 'Body kit'], ['glass', 'Glass & lights'], ['versions', 'Saved']];
const REFORM = { yes: ['Needs homologation', 'watch'], no: ['No homologation needed', 'replaced'], depends: ['Depends', 'mid'] };
const PROOF = { OEM: ['BMW original', 'replaced'], 'TÜV': ['TÜV report', 'replaced'], ABE: ['ABE', 'replaced'], ECE: ['ECE', 'replaced'], none: ['No approval', 'todo'], unknown: ['No document found', 'watch'] };

export class Tune {
  constructor(app) { this.app = app; this.tab = 'paint'; this.now = { ...STOCK, parts: {} }; this.saved = []; this.inch = null; this.open = new Set(); }
  async start(data) {
    const [kit, mods] = await Promise.all(['/kit/kit.json', '/kit/mods.json'].map(u => fetch(u).then(r => r.ok ? r.json() : null).catch(() => null)));
    this.kit = kit ?? []; this.mods = mods ?? { slots: {} }; for (const k of this.kit) this.app.stage.build.kit.set(k.id, k);
    if (data?.now) this.now = { ...STOCK, ...data.now, parts: Object.fromEntries(Object.entries(data.now.parts ?? {}).filter(([, id]) => this.app.stage.build.kit.has(id))) }; if (this.now.wheel && !this.app.stage.build.kit.has(this.now.wheel)) this.now.wheel = null;
    this.saved = data?.saved ?? []; await this.wear();
  }
  async wear() { try { await this.app.stage.build.dress(this.off ? {} : this.now); this.app.press(); } catch (e) { toast('This part could not be loaded'); console.error(e); } }
  set(change, redraw = true) {
    Object.assign(this.now, change); this.off = false; this.keep(); if (redraw) this.app.panel.render(true);
    if (this.wearing) { this.again = true; return; } this.wearing = true;
    this.wear().finally(() => { this.wearing = false; if (this.again) { this.again = false; this.set({}, false); } });
  }
  keep() {
    if (!this.kit) return;   // not loaded yet: it would save an empty list over the saved versions
    clearTimeout(this.timer); this.timer = setTimeout(() => api.saveTune({ now: this.now, saved: this.saved }).catch(e => toast(e.message)), 500);
  }

  /** Parts on a bumper name the bumpers they fit in `needs`; null, or no list, is the original one. */
  fits(k, parts = this.now.parts) { const host = HOST[k.slot]; return !host || [k.needs ?? null].flat().includes(parts[host] ?? null); }
  /** Fits a part, with a bumper that takes it, and drops what no longer fits. */
  wearPart(slot, k) {
    const kit = this.app.stage.build.kit, p = { ...this.now.parts }; if (k) p[slot] = k.id; else delete p[slot];
    if (k && !this.fits(k, p)) { const host = [k.needs ?? null].flat()[0]; if (host) p[HOST[slot]] = host; else delete p[HOST[slot]]; toast(`Fitted with the ${host ? kit.get(host).name : 'original bumper'}`); }
    for (const s in p) if (!this.fits(kit.get(p[s]), p)) delete p[s];
    this.set({ parts: p });
  }
  view() {
    const stock = JSON.stringify(this.now) === JSON.stringify({ ...STOCK, parts: {} });
    return [h('div', { class: 'head' }, h('h1', {}, 'Tuning'), h('div', { class: 'actions' }, h('button', { type: 'button', 'aria-pressed': String(!!this.off), disabled: stock, onclick: () => { this.off = !this.off; this.app.panel.render(true); this.wear(); } }, 'As it is'))),
      h('nav', { class: 'chips scroll' }, TABS.map(([id, l]) => h('button', { type: 'button', 'aria-pressed': String(this.tab === id), onclick: () => { this.tab = id; this.app.panel.render(); document.querySelector('.scroll [aria-pressed=true]')?.scrollIntoView({ inline: 'center', block: 'nearest' }); } }, l))), ...this[this.tab]()];
  }
  swatch(list, value, set, none) { return h('div', { class: 'swatches' }, none && h('button', { type: 'button', 'aria-pressed': String(value == null), onclick: () => set(null) }, h('i', { class: 'none' }), h('span', {}, none)), list.map(([id, name, hex]) => h('button', { type: 'button', 'aria-pressed': String(value === id), onclick: () => set(id) }, h('i', { style: `background:${hex}` }), h('span', {}, name)))); }
  slide(label, key, min, max, unit, step = 1) { const out = h('output', {}, `${this.now[key]} ${unit}`); return h('label', { class: 'slide' }, h('span', {}, label), out, h('input', { type: 'range', id: `tn-${key}`, min, max, step, value: this.now[key], oninput: e => { out.textContent = `${e.target.value} ${unit}`; this.set({ [key]: +e.target.value }, false); } })); }
  switch(label, on, change) { return h('label', { class: 'switch' }, h('input', { type: 'checkbox', checked: on, onchange: e => change(e.target.checked) }), label); }
  proof(p) { const [l, c] = PROOF[p.approval?.type] ?? PROOF.unknown, text = p.approval?.number ? `${l} ${p.approval.number}` : l; return h('span', { class: 'proof', style: `--c:var(--${c})` }, text); }
  /** What the law says about this kind of change, and real products for it. */
  facts(...slots) {
    const list = slots.map(s => [s, this.mods.slots[s]]).filter(x => x[1]); if (!list.length) return [];
    return list.map(([slot, m]) => { const [l, c] = REFORM[m.reforma] ?? REFORM.depends;
      return h('details', { class: 'facts', open: this.open.has(slot), ontoggle: e => this.open[e.target.open ? 'add' : 'delete'](slot) }, h('summary', {}, h('span', {}, `${m.title}: approval and products`), h('span', { class: 'proof', style: `--c:var(--${c})` }, l)),
        h('p', {}, h('b', {}, 'Spain. '), m.spain, m.code && !m.spain.includes(m.code) ? ` Code ${m.code}.` : ''), h('p', {}, h('b', {}, 'Germany. '), m.germany),
        h('ul', {}, m.products.map(p => h('li', { class: 'mod' }, h('div', { class: 'what' }, h('strong', {}, p.name), h('span', { class: 'where' }, [p.maker, p.ref].filter(Boolean).join(' · ')), this.proof(p), p.note && h('small', {}, p.note)),
          h('div', { class: 'modside' }, h('span', { class: 'price', data: { none: String(p.price_eur == null) } }, p.price_eur == null ? 'No price' : euro(Math.round(p.price_eur * 100)), p.price_eur != null && p.qty > 1 ? h('small', {}, ' each') : null), p.url && h('a', { class: 'btn', href: p.url, target: '_blank', rel: 'noopener noreferrer' }, 'Shop'),
            h('button', { type: 'button', onclick: guard(async () => { await api.addPurchase({ name: p.name, brand: p.maker, ref: p.ref, url: p.url, unit_cents: p.price_eur == null ? null : Math.round(p.price_eur * 100), qty: p.qty ?? 1, category: 'Tuning', optional: true, note: PROOF[p.approval?.type]?.[0] ?? '' }); toast('Added to the shopping list as optional'); }) }, 'Add'))))),
        m.sources?.length ? h('p', { class: 'where' }, 'Sources: ', m.sources.flatMap((s, i) => [i ? ', ' : '', h('a', { href: s.url, target: '_blank', rel: 'noopener noreferrer' }, s.title)])) : null); });
  }

  paint() {
    const n = this.now; return [h('div', { class: 'swatches' }, h('button', { type: 'button', 'aria-pressed': String(!n.paint), onclick: () => this.set({ paint: null, finish: 'gloss' }) }, h('i', { class: 'none' }), h('span', {}, 'My colour')), PAINTS.map(([name, hex, finish]) => h('button', { type: 'button', 'aria-pressed': String(n.paint === hex), onclick: () => this.set({ paint: hex, finish }) }, h('i', { style: `background:${hex}` }), h('span', {}, name)))),
      h('section', {}, h('h2', {}, 'Finish'), h('div', { class: 'chips' }, Object.entries(FINISH).map(([id, [l]]) => h('button', { type: 'button', 'aria-pressed': String(n.finish === id), onclick: () => this.set({ finish: id }) }, l)))),
      h('label', { class: 'field' }, h('span', {}, 'Any colour'), h('input', { type: 'color', id: 'tn-paint', value: n.paint ?? '#0b0b0d', oninput: e => this.set({ paint: e.target.value }, false) })),
      h('section', {}, h('h2', {}, 'Window trim'), h('div', { class: 'seg' }, [['chrome', 'Bright'], ['black', 'Black']].map(([v, l]) => h('button', { type: 'button', 'aria-pressed': String(n.trim === v), onclick: () => this.set({ trim: v }) }, l)))),
      h('section', {}, h('h2', {}, 'Interior trim'), h('div', { class: 'seg' }, [[false, 'Black'], [true, 'Wood']].map(([v, l]) => h('button', { type: 'button', 'aria-pressed': String(n.wood === v), onclick: () => this.set({ wood: v }) }, l)))), ...this.facts('paint')];
  }
  wheels() {
    const n = this.now, all = this.kit.filter(k => k.slot === 'wheels'), sizes = [...new Set(all.map(k => k.inch))].sort((a, b) => a - b), now = all.find(k => k.id === n.wheel), inch = this.inch ?? now?.inch ?? 16, kind = this.kind, list = all.filter(k => k.inch === inch && (!kind || k.kinds?.includes(kind))), pick = k => this.set({ wheel: k?.id ?? null, rim: k && k.colours.includes(n.rim) ? n.rim : null });
    return [h('div', { class: 'seg' }, sizes.map(s => h('button', { type: 'button', 'aria-pressed': String(s === inch), onclick: () => { this.inch = s; const same = now && all.find(k => k.family === now.family && k.inch === s); if (same) pick(same); else this.app.panel.render(true); } }, `${s}"`))),
      h('div', { class: 'chips' }, [[undefined, 'All'], ...KINDS].map(([v, l]) => h('button', { type: 'button', 'aria-pressed': String(kind === v), onclick: () => { this.kind = v; this.app.panel.render(true); } }, l))),
      h('div', { class: 'places' }, h('button', { type: 'button', 'aria-pressed': String(!n.wheel), onclick: () => pick(null) }, h('i', { class: 'stockw' }), h('span', {}, 'My wheels')), list.map(k => h('button', { type: 'button', 'aria-pressed': String(n.wheel === k.id), onclick: () => pick(k) }, h('img', { src: `/kit/${k.id}.webp`, alt: '', loading: 'lazy' }), h('span', {}, k.name.replace(/\s*\d+"$/, ''))))),
      now && h('p', { class: 'muted' }, `${now.width}J x ${now.inch} ET${now.et}, ${now.tyre}`, now.rear ? `. Rear ${now.rear.width}J ET${now.rear.et}, ${now.rear.tyre}` : '', now.note ? `. ${now.note}` : ''),
      h('section', {}, h('h2', {}, 'Wheel colour'), this.swatch(Object.entries(RIMS).filter(([id]) => !now || now.colours.includes(id) || id === 'matte').map(([id, [l, hex]]) => [id, l, hex]), n.rim, v => this.set({ rim: v }), 'Standard')),
      now?.lip && h('section', {}, h('h2', {}, 'Lip'), this.swatch(['chrome', 'silver', 'black', 'gold', 'bronze'].map(id => [id, RIMS[id][0], RIMS[id][1]]), n.lip, v => this.set({ lip: v }), 'Standard')),
      h('section', {}, h('h2', {}, 'Brake calipers'), this.swatch([['#a30f16', 'Red', '#a30f16'], ['#d3a60f', 'Yellow', '#d3a60f'], ['#1b4fa8', 'Blue', '#1b4fa8'], ['#0b0b0d', 'Black', '#0b0b0d'], ['#c9ccd0', 'Silver', '#c9ccd0']], n.caliper, v => this.set({ caliper: v }), 'As they are')), ...this.facts(`wheels-${Math.max(16, inch)}`, 'calipers')];
  }
  stance() { return [h('section', {}, this.slide('Lower the front', 'front', 0, 80, 'mm', 5), this.slide('Lower the rear', 'rear', 0, 80, 'mm', 5)), h('section', {}, this.slide('Front spacers, each side', 'spaceF', 0, 30, 'mm'), this.slide('Rear spacers, each side', 'spaceR', 0, 30, 'mm')), h('section', {}, this.slide('Front camber', 'camberF', 0, 5, '° negative', .5), this.slide('Rear camber', 'camberR', 0, 5, '° negative', .5)), h('div', { class: 'actions' }, h('button', { type: 'button', onclick: () => this.set({ front: 0, rear: 0, spaceF: 0, spaceR: 0, camberF: 0, camberR: 0 }) }, 'Standard height'), h('button', { type: 'button', onclick: () => this.set({ front: 35, rear: 20 }) }, 'Koni + H&R kit, 35/20')), ...this.facts('springs', 'coilovers', 'spacers', 'strut-bar')]; }
  body() {
    const n = this.now; return [this.switch('Remove the badges', n.debadge, v => this.set({ debadge: v })), ...this.slots(SLOTS)]; }
  slots(slots) {
    const n = this.now; return slots.map(([slot, label]) => { const list = this.kit.filter(k => k.slot === slot), now = list.find(k => k.id === n.parts[slot]); if (!list.length) return null; const facts = [...new Set((now ? [now] : list).map(k => k.facts ?? (this.mods.slots[k.id] ? k.id : slot)))];
      return h('section', {}, h('h2', {}, label), h('div', { class: 'places' }, h('button', { type: 'button', 'aria-pressed': String(!now), onclick: () => this.wearPart(slot) }, h('i', { class: 'none' }), h('span', {}, 'Standard')), list.map(k => h('button', { type: 'button', 'aria-pressed': String(now === k), onclick: () => this.wearPart(slot, k) }, h('img', { src: `/kit/${k.id}.webp`, alt: '', loading: 'lazy' }), h('span', {}, k.name)))), now?.note ? h('p', { class: 'muted' }, now.note) : null, ...this.facts(...facts)); });
  }
  glass() { const n = this.now; return [h('section', {}, this.slide('Rear windows, tint', 'tintR', 0, 100, '%', 5), this.slide('Front windows, tint', 'tintF', 0, 100, '%', 5), n.tintF ? h('p', { class: 'warn' }, 'Tint on the front side windows is not allowed on the road.') : null), h('section', {}, this.slide('Smoked tail lights', 'smoke', 0, 100, '%', 5), this.switch('Clear indicators', n.clearInd, v => this.set({ clearInd: v })), h('div', { class: 'seg' }, [[false, 'Off'], ['side', 'Side lights'], [true, 'On']].map(([v, l]) => h('button', { type: 'button', 'aria-pressed': String(n.lamps === v), onclick: () => this.set({ lamps: v }) }, l))), h('div', { class: 'seg' }, Object.entries(BULBS).map(([v, [l]]) => h('button', { type: 'button', 'aria-pressed': String(n.bulb === v), onclick: () => this.set({ bulb: v }) }, l)))), ...this.slots(LIGHTS), ...this.facts('tint')]; }
  versions() {
    const name = h('input', { id: 'tn-name', placeholder: 'Name of this version', maxLength: 40 });
    return [h('form', { class: 'picker', onsubmit: e => { e.preventDefault(); const t = name.value.trim() || `Version ${this.saved.length + 1}`; this.saved = [{ name: t, set: structuredClone(this.now) }, ...this.saved.filter(x => x.name !== t)].slice(0, 30); this.keep(); this.app.panel.render(true); toast(`${t} saved`); } }, name, h('button', { type: 'submit', class: 'primary' }, 'Save what is on the car')),
      this.saved.length ? h('div', {}, this.saved.map(s => h('div', { class: 'version' }, h('button', { type: 'button', onclick: () => this.set({ ...STOCK, ...structuredClone(s.set) }) }, h('span', {}, h('strong', {}, s.name)), icon('chevron')), h('button', { type: 'button', class: 'plain', 'aria-label': `Delete ${s.name}`, onclick: () => { this.saved = this.saved.filter(x => x !== s); this.keep(); this.app.panel.render(true); } }, icon('trash'))))) : h('p', { class: 'empty' }, 'Save a version to compare it with another one later.'),
      h('button', { type: 'button', class: 'danger', onclick: () => this.set({ ...STOCK, parts: {} }) }, 'Back to standard')];
  }
}
