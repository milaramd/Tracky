// How the app looks: the place around the car, glass or solid panels, light or dark. Kept with the data, not in the browser:
// the Android app serves itself from a new port at every start, so browser storage is empty each time.
import { h, toast } from './ui.js';
import * as api from './api.js';

const DEFAULT = { place: 'garage', glass: true, clear: 60, mode: 'auto', marks: true }, root = document.documentElement;
export class Look {
  constructor(stage) { this.stage = stage; this.now = { ...DEFAULT }; this.list = []; }
  async start(saved) {
    this.now = { ...DEFAULT, ...saved }; this.theme();
    this.list = await fetch('/places/index.json').then(r => r.ok ? r.json() : []).catch(() => []);
    await this.go(this.now.place, true);
  }
  theme() {
    const { glass, clear, mode, marks } = this.now; this.stage.showMarks = marks; root.toggleAttribute('data-glass', glass); root.style.setProperty('--solid', `${100 - clear}%`); root.style.colorScheme = mode === 'auto' ? '' : mode;
    this.stage.behind = glass; this.stage.cache?.clear(); if (this.stage.ready) this.stage.apply(); this.stage.resize(); this.onTheme?.();
  }
  async go(id, first) {
    const p = this.list.find(x => x.id === id), ticket = this.ticket = {}; document.body.classList.toggle('placing', !!p);
    try {
      const base = `/places/${id}/`, made = p ? await this.stage.places.open(await fetch(base + 'place.json').then(r => r.json()), base, this.stage.shade) : null;
      if (ticket !== this.ticket) { if (made) this.stage.places.close(made); return; }
      this.stage.setPlace(made); if (first || this.stage.layer === 'body') this.stage.home(!first);
    } catch (e) { toast('This place could not be loaded'); console.error(e); } finally { if (ticket === this.ticket) document.body.classList.remove('placing'); }
  }
  /** the theme button */
  cycle() { const m = ['auto', 'dark', 'light']; this.set({ mode: m[(m.indexOf(this.now.mode) + 1) % 3] }); }
  get icon() { return { auto: 'frost', dark: 'dark', light: 'light' }[this.now.mode]; }
  set(change) {
    Object.assign(this.now, change); if ('place' in change) this.go(change.place); if (Object.keys(change).some(k => k !== 'place')) this.theme();
    clearTimeout(this.timer); this.timer = setTimeout(() => api.saveLook(this.now).catch(e => toast(e.message)), 400);
  }
  /** the page behind the Background button */
  view() {
    const n = this.now, mark = e => { for (const b of e.currentTarget.parentElement.children) b.setAttribute('aria-pressed', String(b === e.currentTarget)); };
    return [h('h1', {}, 'Background'),
      h('section', {}, h('h2', {}, 'Place'), h('div', { class: 'places' }, [{ id: 'studio', name: 'Studio' }, ...this.list].map(p => h('button', { type: 'button', 'aria-pressed': String(n.place === p.id), onclick: e => { this.set({ place: p.id }); mark(e); } },
        p.id === 'studio' ? h('i', { class: 'studio' }) : h('img', { src: `/places/${p.id}/thumb.webp`, alt: '', loading: 'lazy' }), h('span', {}, p.name)))))];
  }
  /** the first sections of the settings page */
  appearance() {
    const n = this.now, pick = (key, options) => h('div', { class: 'seg', role: 'group' }, options.map(([v, l]) => h('button', { type: 'button', 'aria-pressed': String(n[key] === v), onclick: e => { this.set({ [key]: v }); mark(e); } }, l)));
    const mark = e => { for (const b of e.currentTarget.parentElement.children) b.setAttribute('aria-pressed', String(b === e.currentTarget)); if (range) range.disabled = !this.now.glass; };
    const range = h('input', { type: 'range', id: 'clear', min: 0, max: 95, step: 1, value: n.clear, disabled: !n.glass, 'aria-label': 'Transparency', oninput: e => { this.set({ clear: +e.target.value }); out.textContent = `${e.target.value} %`; } }), out = h('output', { for: 'clear' }, `${n.clear} %`);
    return [h('section', {}, h('h2', {}, 'Panels'), pick('glass', [[true, 'Glass'], [false, 'Solid']]), h('label', { class: 'slide' }, h('span', {}, 'Transparency'), out, range)),
      h('section', {}, h('h2', {}, 'Colours'), pick('mode', [['auto', 'As the phone'], ['dark', 'Dark'], ['light', 'Light']]))];
  }
}
