// How the app looks: the place around the car and the theme. Kept with the data, not in the browser:
// the Android app serves itself from a new port at every start, so browser storage is empty each time.
import { h, icon, toast } from './ui.js';
import * as api from './api.js';
import { lenses } from './glass.js';

const THEMES = { frost: 'Frosted', liquid: 'Liquid', dark: 'Dark', light: 'Light' }, GLASS = new Set(['frost', 'liquid']);
const DEFAULT = { place: 'garage', theme: 'liquid', clear: 60, clear_buttons: 60, mode: 'auto', marks: true }, root = document.documentElement;
export class Look {
  constructor(stage) { this.stage = stage; this.now = { ...DEFAULT }; this.list = []; lenses(); }
  /** The saved look, before the car is there. */
  restore(saved) {
    if (saved && !saved.theme) {   // from before there were themes
      const { glass, ...old } = saved, light = old.mode === 'light' || old.mode === 'auto' && !matchMedia('(prefers-color-scheme: dark)').matches;
      saved = { ...old, theme: glass ? 'frost' : light ? 'light' : 'dark', clear_buttons: Math.min(old.clear, 66) };
    }
    this.now = { ...DEFAULT, ...saved }; this.restored = true; this.theme();
  }
  async start() {
    this.list = await fetch('/places/index.json').then(r => r.ok ? r.json() : []).catch(() => []);
    await this.go(this.now.place, true);
  }
  theme() {
    const { theme, clear, clear_buttons, mode, marks } = this.now, glass = GLASS.has(theme); this.stage.showMarks = marks; if (glass) root.dataset.glass = theme; else delete root.dataset.glass;
    // liquid glass is clearer than frosted glass at the same setting, but just as solid at 100 %
    const solid = k => `${theme === 'liquid' ? (100 - k) ** 1.5 / 10 : 100 - k}%`; root.style.setProperty('--solid', solid(clear)); root.style.setProperty('--solid-chip', solid(clear_buttons));
    root.style.colorScheme = theme === 'light' ? 'light' : theme === 'frost' ? mode === 'auto' ? '' : mode : 'dark';
    const b = document.getElementById('b-theme'); b.title = `Theme: ${THEMES[theme]}`; b.setAttribute('aria-label', `Theme: ${THEMES[theme]}. Change`);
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
  cycle() { if (!this.restored) return; const all = Object.keys(THEMES), theme = all[(all.indexOf(this.now.theme) + 1) % all.length]; this.set({ theme }); toast(`Theme: ${THEMES[theme]}`); }
  get icon() { return this.now.theme; }
  set(change) {
    if (!this.restored) return;   // it would save the defaults over the saved look
    Object.assign(this.now, change); if ('place' in change) this.go(change.place); if (Object.keys(change).some(k => k !== 'place')) this.theme(); if (change.theme || change.mode) this.redraw?.();
    clearTimeout(this.timer); this.timer = setTimeout(() => api.saveLook(this.now).catch(e => toast(e.message)), 400);
  }
  /** the page behind the Background button */
  view() {
    const n = this.now, mark = e => { for (const b of e.currentTarget.parentElement.children) b.setAttribute('aria-pressed', String(b === e.currentTarget)); };
    return [h('h1', {}, 'Background'),
      h('section', {}, h('h2', {}, 'Place'), h('div', { class: 'places' }, [{ id: 'studio', name: 'Studio' }, ...this.list].map(p => h('button', { type: 'button', 'aria-pressed': String(n.place === p.id), onclick: e => { this.set({ place: p.id }); mark(e); } },
        p.id === 'studio' ? h('i', { class: 'studio' }) : h('img', { src: `/places/${p.id}/thumb.webp`, alt: '', loading: 'lazy' }), h('span', {}, p.name)))))];
  }
  /** the first section of the settings page */
  appearance() {
    const box = h('section', {}), slide = (key, label) => {
      const out = h('output', { for: `op-${key}` }, `${100 - this.now[key]} %`);
      return h('label', { class: 'slide' }, h('span', {}, label), out, h('input', { type: 'range', id: `op-${key}`, min: 5, max: 100, value: 100 - this.now[key], oninput: e => { this.set({ [key]: 100 - e.target.value }); out.textContent = `${e.target.value} %`; } }));
    };
    const pick = (key, options, cls) => h('div', { class: `seg ${cls ?? ''}`, role: 'group' }, options.map(([v, ...label]) => h('button', { type: 'button', id: `${key}-${v}`, 'aria-pressed': String(this.now[key] === v), onclick: () => this.set({ [key]: v }) }, label)));
    this.redraw = () => {
      const { theme } = this.now, focus = box.contains(document.activeElement) && document.activeElement.id;
      box.replaceChildren(...[h('h2', {}, 'Theme'), pick('theme', Object.entries(THEMES).map(([id, l]) => [id, icon(id), l]), 'themes'),
        theme === 'frost' && pick('mode', [['auto', 'As the phone'], ['dark', 'Dark'], ['light', 'Light']]),
        GLASS.has(theme) && [slide('clear_buttons', 'Opacity of the buttons'), slide('clear', 'Opacity of the panels')]].flat().filter(Boolean));
      if (focus) document.getElementById(focus)?.focus();
    };
    this.redraw(); return [box];
  }
}
