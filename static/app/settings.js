// The settings page and what it changes. Kept with the data for the same reason as look.js; the server knows the defaults.
import { h, toast, guard, field, select, setMiles } from './ui.js';
import * as api from './api.js';
import * as shopping from './shopping.js';
import { LAYERS } from './zones.js';

const TABS = { work: 'Work list', shopping: 'Shopping', damage: 'Damage', catalog: 'Catalogue', car: 'Car' };
const IDLE = 60e3, root = document.documentElement;

export class Settings {
  constructor(app) {
    this.app = app;
    for (const e of ['pointerdown', 'pointermove', 'wheel', 'keydown']) addEventListener(e, () => this.now?.turntable && this.idle(), { passive: true });
    document.addEventListener('visibilitychange', () => this.now?.awake && this.awake());   // the browser lets go of the screen when the page is hidden
  }
  /** Called when the data is there, and again when the car is. */
  start() {
    this.begin();
    if (this.app.stage.ready && this.now.layer !== 'body' && !location.hash) this.app.layer(this.now.layer);
  }
  begin() {
    if (this.now) return;
    this.now = { ...api.store.state.prefs }; this.apply(this.now);
    if (this.app.panel.view.name === 'work' && this.now.tab !== 'work') this.app.panel.show({ name: this.now.tab });
  }
  set(change) {
    Object.assign(this.now, change); this.apply(change);
    clearTimeout(this.timer); this.timer = setTimeout(() => api.savePrefs(this.now).catch(e => toast(e.message)), 400);
  }
  /** Puts the changed settings to work. */
  apply(change) {
    const n = this.now, s = this.app.stage;
    root.toggleAttribute('data-no-names', !n.names); setMiles(n.distance === 'mi');
    if (n.text === 'normal') delete root.dataset.text; else root.dataset.text = n.text;
    s.calm = !n.glide; s.ctl.rotateSpeed = .8 * n.speed / 100; s.ctl.zoomSpeed = n.speed / 100; s.ctl.autoRotateSpeed = .5;
    const ratio = { saver: Math.min(devicePixelRatio * .75, 1), balanced: Math.min(devicePixelRatio, 2), sharp: Math.min(devicePixelRatio * 1.5, 3) }[n.sharpness];
    if (s.r.getPixelRatio() !== ratio) { s.r.setPixelRatio(ratio); s.sized = ''; s.resize(); }
    if ('status' in change) { s.showStatus = n.status; if (s.ready) s.apply(); this.app.press(); }
    if ('turntable' in change) this.idle();
    if ('awake' in change) this.awake();
  }
  /** Any input stops the turntable and starts the wait again. */
  idle() {
    const s = this.app.stage; s.ctl.autoRotate = false; clearTimeout(this.rest); if (!this.now.turntable) return;
    const turn = () => { if (s.ctl.autoRotate) { s.draw(); requestAnimationFrame(turn); } };   // its first steps are too small for the 'change' event that draws
    this.rest = setTimeout(() => { if (s.selected || s.pinMode || document.querySelector('dialog[open]')) return this.idle(); s.ctl.autoRotate = true; turn(); }, IDLE);
  }
  awake() {
    this.lock?.then(l => l?.release()); this.lock = null;
    if (this.now.awake && !document.hidden) this.lock = navigator.wakeLock?.request('screen').catch(() => null);
  }

  view() {
    this.begin(); const n = this.now;
    const pick = (key, label, options) => h('div', { class: 'field' }, h('span', {}, label), h('div', { class: 'seg', role: 'group', 'aria-label': label }, Object.entries(options).map(([v, l]) => h('button', { type: 'button', 'aria-pressed': String(n[key] === v), onclick: e => { this.set({ [key]: v }); for (const b of e.currentTarget.parentElement.children) b.setAttribute('aria-pressed', String(b === e.currentTarget)); } }, l))));
    const flip = (key, label, hint) => h('label', { class: 'switch' }, h('input', { type: 'checkbox', id: `pf-${key}`, checked: n[key], onchange: e => this.set({ [key]: e.target.checked }) }), h('span', {}, label, hint && h('small', {}, hint)));
    const choose = (key, label, options) => field(label, select(`pf-${key}`, options, n[key], e => this.set({ [key]: e.target.value })));
    const speed = h('output', { for: 'pf-speed' }, `${n.speed} %`);
    return [h('h1', {}, 'Settings'), ...this.app.skin.appearance(),
      h('section', { class: 'prefs' }, h('h2', {}, 'When the app opens'),
        h('div', { class: 'grid2' }, choose('tab', 'Page', TABS), choose('layer', 'Part of the car', Object.fromEntries(LAYERS.map(l => [l.id, l.label])))),
        flip('status', 'Status colours on the car')),
      h('section', { class: 'prefs' }, h('h2', {}, '3D view'),
        pick('sharpness', 'Sharpness', { saver: 'Save battery', balanced: 'Balanced', sharp: 'Sharp' }),
        h('label', { class: 'slide' }, h('span', {}, 'Turning and zooming speed'), speed, h('input', { type: 'range', id: 'pf-speed', min: 40, max: 200, step: 10, value: n.speed, oninput: e => { this.set({ speed: +e.target.value }); speed.textContent = `${e.target.value} %`; } })),
        flip('glide', 'Fly between views', 'Off: the camera jumps'),
        matchMedia('(hover: hover)').matches && flip('names', 'Part names under the mouse'),
        flip('turntable', 'Turntable', 'After a minute without input the car turns slowly. Uses more battery')),
      h('section', { class: 'prefs' }, h('h2', {}, 'Reading'),
        pick('text', 'Text in panels', { normal: 'Normal', large: 'Large', larger: 'Larger' }),
        pick('distance', 'Distances', { km: 'Kilometres', mi: 'Miles' }),
        'wakeLock' in navigator && flip('awake', 'Keep the screen on', 'While the app is open, for work on the car')),
      h('div', { class: 'prefs' }, h('button', { type: 'button', id: 'pf-reset', onclick: guard(() => this.reset()) }, 'Reset to defaults'), h('p', { class: 'muted' }, 'From “When the app opens” to “Reading”. The theme stays.')),
      shopping.priceSettings(), this.app.panel.backup(),
      h('p', { class: 'muted', id: 'version' }, `App version ${api.store.state.version.replace(/\.0$/, '')}`)];
  }
  async reset() {
    clearTimeout(this.timer); const was = this.now, show = () => this.app.panel.render(true);
    this.now = await api.savePrefs({}); this.apply(this.now); show();
    toast('Settings reset', { label: 'Undo', run: () => { this.set({ ...was }); show(); } });
  }
}
