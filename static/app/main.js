import { Stage, VIEWS, CORNERS } from './stage.js';
import { Panel, statusByZone } from './panel.js';
import { ZONES, LAYERS, DAMAGE, groupOf, sideOf, zoneName } from './zones.js';
import { Sheet } from './sheet.js';
import { Look } from './look.js';
import { Tune } from './tune.js';
import { Settings } from './settings.js';
import * as api from './api.js';
import { h, icon, toast, guard, dialog, field, select, today } from './ui.js';

const $ = id => document.getElementById(id), { store } = api;

class App {
  async start() {
    this.stage = new Stage($('gl'), $('labels')); this.panel = new Panel($('panel'), this); this.nodeMap = new Map();
    this.controls();
    const bar = $('progress');
    try {
      const [, models] = await Promise.all([api.load(groupOf), fetch('/models/models.json').then(r => r.json())]);
      for (const [node, ids] of Object.entries(models.nodes)) for (const id of ids) this.nodeMap.set(id, [...(this.nodeMap.get(id) ?? []), node]);
      this.nodes = models.nodes;
      this.skin.restore(store.state.look); this.panel.show({ name: 'work' }); this.settings.start(); this.sync(); api.onChange(() => this.sync());
      await this.stage.load(models.files, k => { bar.value = k; });
      await this.skin.start(); this.settings.start(); this.sync(true); $('loading').remove(); await this.tune.start(store.state.tune); this.press();
    } catch (e) { $('loading').replaceChildren(h('p', {}, 'The car could not be loaded. ', e.message), h('button', { type: 'button', onclick: () => location.reload() }, 'Try again')); console.error(e); return; }
    this.route(); addEventListener('hashchange', () => this.route());
  }

  // state -> 3D
  sync(first) {
    const car = store.state.car, key = JSON.stringify(store.state.pins), look = `${car.paint}|${car.smoked}|${car.plate}`;
    if (!this.stage.meshes.length) return;
    if (first || look !== this.look) { this.look = look; this.stage.setPaint(car.paint ?? '#0b0b0d'); document.fonts.load('600 188px "Barlow Condensed"').finally(() => this.stage.setPlate(store.state.car.plate)); }
    if (first || key !== this.pinKey) { this.pinKey = key; this.stage.setPins(store.state.pins); }
    this.stage.setStatus(statusByZone(this.nodes)); this.callouts();
  }
  callouts() {
    const z = this.stage.selected; if (!z) { this.stage.setCallouts([]); return; }
    const list = [], seen = new Set(), side = sideOf(z);
    for (const m of this.stage.zoneMeshes.get(z) ?? []) {
      const node = m.userData.node; if (seen.has(node)) continue; seen.add(node);
      const id = (this.nodes[node] ?? []).find(i => !side || !store.parts.get(i)?.part.side || store.parts.get(i).part.side === side), x = id && store.parts.get(id);
      if (x) list.push({ node, id, text: x.part.pos, title: x.part.name, status: api.partState(id).status });
    }
    this.stage.setCallouts(list.slice(0, 24));
  }

  // navigation
  route() {
    const id = decodeURIComponent(location.hash.slice(1));
    if (ZONES[id]) { if (this.stage.selected !== id) this.select(id, { fly: true, push: false }); } else if (this.stage.selected) this.clear(false);
  }
  select(zone, { fly = false, node = null, panel = true, push = true } = {}) {
    const Zn = ZONES[zone]; if (!Zn) return;
    const again = this.stage.selected === zone, has = this.stage.zoneMeshes.get(zone)?.some(m => m.visible && m.userData.pick);
    if (fly && !has && Zn.layer !== this.stage.layer) this.layer(Zn.layer, false);
    this.stage.select(zone); this.callouts();
    if (push && location.hash !== `#${zone}`) history.pushState(null, '', `#${zone}`);
    if (panel) { this.panel.show({ name: 'zone', zone }); if (node && again) this.reveal(node); this.sheet('half'); }   // second tap on a section jumps to the exact part
    if (fly) this.stage.focus(zone);
  }
  clear(push = true) { this.stage.select(null); this.callouts(); if (push && location.hash) history.pushState(null, '', location.pathname); if (this.panel.view.name === 'zone') this.panel.show({ name: 'work' }); this.press(); }
  /** part row that belongs to the tapped mesh */
  reveal(node) { const id = this.nodes[node]?.[0], el = id && document.getElementById(`part-${id.replace(/\W/g, '_')}`); if (el) { el.classList.add('flash'); el.scrollIntoView({ block: 'center' }); } }
  showPart(id) {
    const x = api.lookup(id); if (!x) return;
    const nodes = this.nodeMap.get(id), z = nodes ? nodes[0].split('__')[0] : x.zone;
    if (ZONES[z] && this.stage.selected !== z && this.panel.view.name !== 'zone') this.select(z, { fly: true, panel: false });
  }
  focus(z) { if (!this.stage.zoneMeshes.get(z)?.some(m => m.visible) && ZONES[z].layer !== this.stage.layer) this.layer(ZONES[z].layer, false); this.stage.select(z); this.stage.focus(z); }
  isolate() { this.stage.isolate = !this.stage.isolate; this.stage.apply(); this.press(); if (this.stage.isolate) this.stage.focus(this.stage.selected); }
  openPin(p) { const l = ZONES[p.zone]?.layer; if (l && !this.stage.zoneMeshes.get(p.zone)?.some(m => m.visible)) this.layer(l, false); this.stage.flyToPin(p); this.panel.show({ name: 'pin', id: p.id }); this.sheet('half'); }
  /** What the hide button is about: the part that was tapped, or the whole section. */
  hideKey(zone) { const s = this.stage; return s.selected === zone && s.selectedNode ? s.selectedNode : zone; }
  isHidden(zone) { const s = this.stage; return s.hidden.has(zone) || s.hidden.has(this.hideKey(zone)); }
  hide(zone) {
    const s = this.stage, key = this.hideKey(zone);
    if (this.isHidden(zone)) { s.hidden.delete(zone); s.hide(key, false); this.panel.render(true); this.press(); return; }
    s.hide(key); this.clear(); toast(key === zone ? `${zoneName(zone)} hidden` : 'Part hidden', { label: 'Undo', run: () => { s.hide(key, false); this.press(); } });
  }
  layer(id, fly = true) { this.stage.setLayer(id, fly); this.press(); }
  press() {
    const s = this.stage;
    document.querySelectorAll('#layers button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.layer === s.layer)));
    const set = (id, on, show = true) => { const b = $(id); b.hidden = !show; b.setAttribute('aria-pressed', String(on)); };
    set('t-ghost', s.ghost); set('t-wire', s.wire, s.ghost); set('t-panels', s.toggling); set('t-shield', s.shields, s.layer !== 'body' && s.layer !== 'interior'); set('t-wheels', s.wheelsOff, s.layer !== 'interior'); set('t-status', s.showStatus);
    $('viewlist').replaceChildren(...(s.layer === 'wheels' ? Object.entries({ fl: 'Front left', fr: 'Front right', rl: 'Rear left', rr: 'Rear right' }).map(([k, l]) => h('button', { type: 'button', onclick: () => s.fly(CORNERS[k]) }, l))
      : Object.keys(VIEWS).map(k => h('button', { type: 'button', onclick: () => s.fly(VIEWS[k]) }, k[0].toUpperCase() + k.slice(1)))));
    $('t-hidden').hidden = !s.hidden.size; $('t-all').hidden = !s.hidden.size; $('t-hidden').textContent = `Hidden parts (${s.offCount})`; $('t-hidden').setAttribute('aria-pressed', String(s.showHidden)); $('t-marks').setAttribute('aria-pressed', String(s.showMarks));
    $('isolate')?.setAttribute('aria-pressed', String(s.isolate));
  }

  /** Panel toggle: a tap takes a panel off or puts it back, nothing opens. */
  panels(on) {
    const s = this.stage; if (on && s.selected) this.clear(); s.toggling = on; s.hover(null); s.apply(); this.press(); $('tip').hidden = true;
    if (on) { this.sheet('peek'); toast('Tap a panel to hide it. Tap its outline to show it again.'); }
  }

  // damage marking
  startPin() { if (this.stage.toggling) this.panels(false); this.stage.pinMode = true; $('pinbar').hidden = false; document.body.classList.add('pinning'); this.sheet('peek'); }
  stopPin() { this.stage.pinMode = false; $('pinbar').hidden = true; document.body.classList.remove('pinning'); }
  pinForm(hit) {
    this.stopPin(); const zone = ZONES[hit.zone] ? hit.zone : 'floor';
    const input = h('input', { type: 'file', accept: 'image/jpeg,image/png,image/webp', multiple: true, id: 'np-photo' });
    const f = h('form', {}, h('p', { class: 'muted' }, `On: ${zoneName(zone)}`),
      h('div', { class: 'grid2' }, field('Type', select('np-kind', DAMAGE, 'dent')), field('How bad', select('np-sev', { 1: 'Minor', 2: 'Medium', 3: 'Bad' }, 1)), field('Size (mm)', h('input', { id: 'np-size', inputMode: 'numeric', value: '40' })), field('First seen', h('input', { id: 'np-date', type: 'date', value: today() }))),
      field('Notes', h('textarea', { id: 'np-note', rows: 2, maxLength: 4000 })), field('Photos', input), h('footer', {}, h('button', { type: 'submit', class: 'primary' }, 'Save mark')));
    const d = dialog('New damage mark', f), v = id => f.querySelector(id).value.trim(), r = n => Math.round(n * 1e4) / 1e4;
    f.addEventListener('submit', guard(async () => {
      const p = await api.addPin({ zone, kind: v('#np-kind'), severity: +v('#np-sev'), size_mm: parseInt(v('#np-size'), 10) || null, found_on: v('#np-date') || null, note: v('#np-note'), title: '', status: 'open', pos: hit.point.toArray().map(r), normal: hit.normal.toArray().map(r) });
      d.close(); this.panel.show({ name: 'pin', id: p.id }); this.sheet('half');
      if (input.files.length) await api.uploadPhotos([...input.files], 'pin', p.id);
      toast('Mark saved');
    }));
  }

  // chrome
  closeSearch() { $('q').value = ''; this.panel.show(this.stage.selected ? { name: 'zone', zone: this.stage.selected } : { name: 'work' }); }
  sheet(s) { this.bottom.to(s); }
  controls() {
    const s = this.stage;
    $('layers').append(...LAYERS.map(l => h('button', { type: 'button', data: { layer: l.id }, onclick: () => { if (s.selected) this.clear(); this.layer(l.id); } }, l.label)));
    const toggle = (id, key) => $(id).addEventListener('click', () => { s[key] = !s[key]; s.apply(); this.press(); });
    $('t-ghost').addEventListener('click', () => { s.wire = false; });
    $('t-panels').addEventListener('click', () => this.panels(!s.toggling)); $('t-all').addEventListener('click', () => { s.hidden.clear(); s.apply(); this.press(); if (this.panel.view.name === 'zone') this.panel.render(true); });
    toggle('t-ghost', 'ghost'); toggle('t-wire', 'wire'); toggle('t-shield', 'shields'); toggle('t-wheels', 'wheelsOff'); toggle('t-status', 'showStatus'); toggle('t-hidden', 'showHidden'); $('t-marks').addEventListener('click', () => { this.skin.set({ marks: !s.showMarks }); this.press(); }); this.press();
    s.addEventListener('pick', e => { const p = e.detail; if (s.toggling) { if (p) { s.flip(p); this.press(); $('tip').hidden = true; } } else if (p?.zone && ZONES[p.zone]) this.select(p.zone, { node: p.node }); else if (s.selected) this.clear(); });
    s.addEventListener('callout', e => { this.panel.open.add(e.detail.id); this.panel.show({ name: 'zone', zone: s.selected }); this.reveal(e.detail.node); this.sheet('half'); });
    s.addEventListener('pin', e => this.pinForm(e.detail)); s.addEventListener('pinpick', e => this.openPin(e.detail));
    const tip = $('tip'); s.addEventListener('hover', e => { const d = e.detail; tip.hidden = !d; if (d) { tip.textContent = s.toggling ? `${d.off ? 'Show' : 'Hide'} ${/^(wheel|tyre)$/.test(d.zone) ? 'this wheel' : zoneName(d.zone).toLowerCase()}` : d.pin ? d.pin.title || DAMAGE[d.pin.kind] : zoneName(d.zone); tip.style.transform = `translate(${d.x + 14}px,${d.y + 16}px)`; } });
    $('pincancel').addEventListener('click', () => this.stopPin());
    $('tabs').append(...[['work', 'Work list'], ['shopping', 'Shopping'], ['damage', 'Damage'], ['catalog', 'Catalogue'], ['car', 'Car']].map(([t, l]) => h('button', { type: 'button', data: { tab: t }, onclick: () => { this.panel.show({ name: t }); if (document.body.dataset.sheet === 'peek') this.sheet('half'); } }, l)));
    const menu = $('views-open'), open = on => menu.setAttribute('aria-expanded', String(on)); menu.append(icon('chevron')); menu.addEventListener('click', () => open(menu.getAttribute('aria-expanded') !== 'true'));
    $('views').addEventListener('keydown', e => { if (e.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') { e.stopPropagation(); open(false); menu.focus(); } });
    let timer; $('q').addEventListener('input', e => { clearTimeout(timer); const q = e.target.value.trim(); timer = setTimeout(() => { if (q.length > 1) { this.panel.show({ name: 'search', q }); this.sheet('half'); } else if (this.panel.view.name === 'search') this.closeSearch(); }, 140); });
    $('searchform').addEventListener('submit', e => { e.preventDefault(); $('q').blur(); });
    addEventListener('keydown', e => { if (e.target.closest?.('input,textarea,select,dialog')) return; if (e.key === '/') { e.preventDefault(); $('q').focus(); } else if (e.key === 'Escape') { if (s.pinMode) this.stopPin(); else if (s.toggling) this.panels(false); else if (s.selected) this.clear(); } else if (e.key === 'i' && s.selected) this.isolate(); });
    this.bottom = new Sheet(s, $('side'), [$('grip'), $('tabs')]); $('grip').addEventListener('click', () => this.bottom.next()); s.home();
    this.tune = new Tune(this); $('t-tune').addEventListener('click', () => { if (s.layer !== 'body') this.layer('body'); this.panel.show({ name: 'tune' }); this.sheet('half'); });
    this.skin = new Look(s); $('t-look').addEventListener('click', () => { this.panel.show({ name: 'look' }); this.sheet('half'); });
    this.settings = new Settings(this);
    const page = name => () => { this.panel.show({ name }); this.sheet('half'); };
    $('b-settings').append(icon('gear')); $('b-settings').addEventListener('click', page('settings'));
    $('b-profile').append(icon('user')); $('b-profile').addEventListener('click', page('profile'));
    const theme = () => $('b-theme').replaceChildren(icon(this.skin.icon)); theme(); $('b-theme').addEventListener('click', () => this.skin.cycle()); this.skin.onTheme = theme;
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => this.skin.theme());
  }
}
window.app = new App(); window.app.start();
