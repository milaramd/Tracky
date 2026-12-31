// How the app looks: the place around the car and the theme. Kept with the data, not in the browser:
// the Android app serves itself from a new port at every start, so browser storage is empty each time.
import { h, icon, toast, bright, readable } from './ui.js';
import * as api from './api.js';
import { bend, bends } from './glass.js';

const THEMES = { frost: 'Frosted', liquid: 'Liquid', dark: 'Dark', light: 'Light' }, FROST = { blur: 22, blur_buttons: 16 }, GLASS = { frost: FROST, liquid: bends ? { blur: 6, blur_buttons: 6 } : FROST };   // blur in px, until the owner changes it
const ACCENTS = { Blue: null, Purple: '#bf5af2', Pink: '#ff375f', Orange: '#ff9f0a', Green: '#30d158', Lime: '#d4f25b' }, BLUE = '#0a84ff';   // of glassyWeb; without a choice the colours in style.css stay
const DEFAULT = { place: 'garage', theme: 'liquid', clear: 60, clear_buttons: 60, mode: 'auto', marks: true }, root = document.documentElement;
export class Look {
  constructor(stage) { this.stage = stage; this.now = { ...DEFAULT }; this.list = []; }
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
    const { theme, clear, clear_buttons, mode, marks } = this.now, glass = theme in GLASS; this.stage.showMarks = marks; if (glass) root.dataset.glass = theme; else delete root.dataset.glass;
    // text stays readable over any picture at the default setting: 60 % clear is a tint of 81 % on panels, 73 % on buttons
    const put = (k, v) => root.style.setProperty(k, v), solid = (k, bow) => `${100 - 100 * (k / 100) ** bow}%`;
    put('--solid', solid(clear, 3.3)); put('--solid-chip', solid(clear_buttons, 2.6)); bend(theme === 'liquid'); if (glass) { put('--b-pane', `${this.blur('blur')}px`); put('--b-chip', `${this.blur('blur_buttons')}px`); }
    this.tint(this.now.accent);
    root.style.colorScheme = theme === 'light' ? 'light' : glass ? mode === 'auto' ? '' : mode : 'dark';
    const b = document.getElementById('b-theme'); b.title = `Theme: ${THEMES[theme]}`; b.setAttribute('aria-label', `Theme: ${THEMES[theme]}. Change`);
    this.stage.behind = glass; this.stage.cache?.clear(); if (this.stage.ready) this.stage.apply(); this.stage.resize(); this.onTheme?.();
  }
  /** The chosen colour, and what keeps text readable with it: --strong with --on-strong for filled buttons, --select for text and outlines, --wash for less of a pale colour behind white text. */
  tint(c) {
    const pale = c && bright(c) > .4, all = c ? { '--accent': c, '--strong': pale ? c : readable(c, '#000000', '#ffffff', 5.4), '--on-strong': pale ? '#14181c' : '#ffffff', '--wash': pale ? .4 : 1, '--select': `light-dark(${readable(c, '#000000', '#ffffff', 5.8)},${readable(c, '#ffffff', '#1c1e26', 8)})` } : {};
    for (const k of ['--accent', '--strong', '--on-strong', '--wash', '--select']) if (all[k]) root.style.setProperty(k, all[k]); else root.style.removeProperty(k);
  }
  async go(id, first) {
    const p = this.list.find(x => x.id === id), ticket = this.ticket = {}; document.body.classList.toggle('placing', !!p);
    try {
      const base = `/places/${id}/`, made = p ? await this.stage.places.open(await fetch(base + 'place.json').then(r => r.json()), base, this.stage.shade) : null;
      if (ticket !== this.ticket) { if (made) this.stage.places.close(made); return; }
      this.stage.setPlace(made); if (first || this.stage.layer === 'body') this.stage.home(!first);
    } catch (e) { toast('This place could not be loaded'); console.error(e); } finally { if (ticket === this.ticket) document.body.classList.remove('placing'); }
  }
  blur(key) { return this.now[key] ?? GLASS[this.now.theme][key]; }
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
    const box = h('section', {}), slide = (key, label, value, max, unit, store) => {
      const out = h('output', { for: `op-${key}` }, `${value} ${unit}`);
      return h('label', { class: 'slide' }, h('span', {}, label), out, h('input', { type: 'range', id: `op-${key}`, min: 0, max, value, oninput: e => { this.set({ [key]: store(+e.target.value) }); out.textContent = `${e.target.value} ${unit}`; } }));
    };
    const opacity = (key, label) => slide(key, label, 100 - this.now[key], 100, '%', v => 100 - v), blur = (key, label) => slide(key, label, this.blur(key), 40, 'px', v => v);
    const pick = (key, options, cls) => h('div', { class: `seg ${cls ?? ''}`, role: 'group' }, options.map(([v, ...label]) => h('button', { type: 'button', id: `${key}-${v}`, 'aria-pressed': String(this.now[key] === v), onclick: () => this.set({ [key]: v }) }, label)));
    const colour = accent => { this.set({ accent }); this.redraw(); };
    this.redraw = () => {
      const { theme, accent } = this.now, focus = box.contains(document.activeElement) && document.activeElement.id;
      box.replaceChildren(...[h('h2', {}, 'Theme'), pick('theme', Object.entries(THEMES).map(([id, l]) => [id, icon(id), l]), 'themes'),
        theme in GLASS && pick('mode', [['auto', 'As the phone'], ['dark', 'Dark'], ['light', 'Light']]),
        h('h2', {}, 'Colour of what is selected'), h('div', { class: 'swatches accents', role: 'group' }, Object.entries(ACCENTS).map(([name, hex]) => h('button', { type: 'button', id: `accent-${name}`, 'aria-pressed': String((accent ?? null) === hex), onclick: () => colour(hex) }, h('i', { style: `background:${hex ?? BLUE}` }), h('span', {}, name)))),
        h('label', { class: 'field' }, h('span', {}, 'Any colour'), h('input', { type: 'color', id: 'accent-any', value: accent ?? BLUE, oninput: e => this.set({ accent: e.target.value }), onchange: () => this.redraw() })),
        theme in GLASS && [opacity('clear_buttons', 'Opacity of the buttons'), blur('blur_buttons', 'Blur behind the buttons'), opacity('clear', 'Opacity of the panels'), blur('blur', 'Blur behind the panels')]].flat().filter(Boolean));
      if (focus) document.getElementById(focus)?.focus();
    };
    this.redraw(); return [box];
  }
}
