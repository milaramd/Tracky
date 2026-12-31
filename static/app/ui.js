// Small DOM toolkit. Everything that reaches the page goes through text nodes, never innerHTML.

export function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props ?? {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'class') el.className = v;
    else if (k === 'data') Object.assign(el.dataset, v);
    else if (k in el && k !== 'list' && k !== 'form') el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  el.append(...kids.flat(9).filter(k => k != null && k !== false));
  if (el.type === 'range') {   // CSS cannot read the value, and the glass themes fill the track up to it
    const fill = () => el.style.setProperty('--val', `${(el.value - el.min) / (el.max - el.min) * 100}%`);
    fill(); el.addEventListener('input', fill);
  }
  return el;
}

const ICONS = {
  search: 'M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13ZM15.5 15.5 20 20', close: 'M6 6l12 12M18 6 6 18', back: 'M14 6l-6 6 6 6', chevron: 'M9 6l6 6-6 6',
  camera: 'M4 8h3l1.6-2.5h6.8L17 8h3v11H4zM12 10.2a3.3 3.3 0 1 0 0 6.6 3.3 3.3 0 0 0 0-6.6Z', copy: 'M9 9h10v11H9zM5 15V4h10', pin: 'M12 21s6.5-6 6.5-11a6.5 6.5 0 0 0-13 0c0 5 6.5 11 6.5 11ZM12 7.6a2.4 2.4 0 1 0 0 4.8 2.4 2.4 0 0 0 0-4.8Z',
  target: 'M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14ZM12 2v5M12 17v5M2 12h5M17 12h5', layers: 'M12 4 3.5 8.5 12 13l8.5-4.5zM4 13l8 4.3L20 13', trash: 'M5 7h14M10 7V4.5h4V7M7 7l1 13h8l1-13', plus: 'M12 5v14M5 12h14', menu: 'M4 7h16M4 12h16M4 17h16', link: 'M13 5h6v6M19 5l-9 9M10 6H5v13h13v-5',
  gear: 'M10.2 5.2L10.4 2.8L13.6 2.8L13.8 5.2L15.5 5.9L17.4 4.4L19.6 6.6L18.1 8.5L18.8 10.2L21.2 10.4L21.2 13.6L18.8 13.8L18.1 15.5L19.6 17.4L17.4 19.6L15.5 18.1L13.8 18.8L13.6 21.2L10.4 21.2L10.2 18.8L8.5 18.1L6.6 19.6L4.4 17.4L5.9 15.5L5.2 13.8L2.8 13.6L2.8 10.4L5.2 10.2L5.9 8.5L4.4 6.6L6.6 4.4L8.5 5.9ZM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z',
  user: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM4.5 20.5a7.5 7.5 0 0 1 15 0', pencil: 'M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19zM13.5 7l3.5 3.5', car: 'M3 16.5v-4l3-1 2.5-4.5h7L18.5 11l2.5 1.2v4.3h-2.5M15.5 16.5h-7M3 16.5h2.5M7 15a1.7 1.7 0 1 0 0 3.4A1.7 1.7 0 0 0 7 15ZM17 15a1.7 1.7 0 1 0 0 3.4 1.7 1.7 0 0 0 0-3.4Z',
  // themes
  frost: 'M12 3v18M4.2 7.5l15.6 9M19.8 7.5l-15.6 9M9.5 4.5 12 7l2.5-2.5M9.5 19.5 12 17l2.5 2.5', liquid: 'M12 3.5s6.2 6.6 6.2 11a6.2 6.2 0 0 1-12.4 0c0-4.4 6.2-11 6.2-11ZM9 14.8a3 3 0 0 0 2.6 2.7', dark: 'M19.5 14.2A8 8 0 0 1 9.8 4.5a8 8 0 1 0 9.7 9.7Z', light: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4',
};
export function icon(name) {
  const NS = 'http://www.w3.org/2000/svg', s = document.createElementNS(NS, 'svg'), p = document.createElementNS(NS, 'path');
  s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', 'icon'); s.setAttribute('aria-hidden', 'true'); p.setAttribute('d', ICONS[name]); s.append(p); return s;
}

let toastTimer;
export function toast(message, action) {
  const t = document.getElementById('toast'); clearTimeout(toastTimer);
  t.replaceChildren(h('span', {}, message), ...(action ? [h('button', { type: 'button', onclick: () => { t.hidden = true; action.run(); } }, action.label)] : [])); t.hidden = false;
  t.hidePopover?.(); t.showPopover?.();   // on top of a dialog that opened after the last message
  toastTimer = setTimeout(() => { t.hidden = true; }, action ? 7000 : 4000);
}
/** Run an async action, report failures, keep the button from being pressed twice. */
export const guard = fn => async e => {
  const b = e?.currentTarget; e?.preventDefault?.(); if (b?.disabled) return; if (b && 'disabled' in b) b.disabled = true;
  try { await fn(e, b); } catch (err) { toast(err.message); } finally { if (b && 'disabled' in b) b.disabled = false; }
};

export function dialog(title, body, { wide } = {}) {
  const d = h('dialog', { class: wide ? 'wide' : '' }, h('header', {}, h('h2', {}, title), h('button', { type: 'button', class: 'plain', 'aria-label': 'Close', onclick: () => d.close() }, icon('close'))), body);
  d.addEventListener('close', () => d.remove()); d.addEventListener('click', e => { if (e.target === d) d.close(); });
  document.body.append(d); d.showModal(); return d;
}
export const confirmBox = (text, yes) => new Promise(ok => {
  const d = dialog(text, h('footer', {}, h('button', { type: 'button', onclick: () => d.close() }, 'Cancel'), h('button', { type: 'button', class: 'danger', onclick: () => { ok(true); d.close(); } }, yes)));
  d.addEventListener('close', () => ok(false));
});

export const field = (label, control, hint) => h('label', { class: 'field' }, h('span', {}, label), control, hint && h('small', {}, hint));
export const select = (id, options, value, onchange) => h('select', { id, onchange }, Object.entries(options).map(([v, l]) => h('option', { value: v, selected: String(v) === String(value) }, l)));
export const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
// distances are stored in km, whatever is shown
const KM_PER_MILE = 1.609344; let miles = false;
export const setMiles = on => { miles = on; };
export const distanceUnit = () => miles ? 'mi' : 'km';
export const fromKm = n => n == null ? '' : miles ? Math.round(n / KM_PER_MILE) : n;
/** what was typed -> km, or null; a number left as it was shown gives back exactly the stored one */
export const toKm = (text, was) => { const n = parseInt(String(text ?? '').replace(/\D/g, ''), 10) || null; return n && miles ? n === fromKm(was) ? was : Math.round(n * KM_PER_MILE) : n; };
export const km = n => n == null ? '' : `${fromKm(n).toLocaleString('en-GB').replaceAll(',', ' ')} ${distanceUnit()}`;
export const euro = c => c == null ? '' : new Intl.NumberFormat('en-IE', { style: 'currency', currency: 'EUR' }).format(c / 100);
/** "12,50", "12.5 €" and "1.234,56" -> cents; null when it is not a price */
export const cents = v => {
  let t = String(v).replace(/[€\s]/g, ''); const last = Math.max(t.lastIndexOf(','), t.lastIndexOf('.'));
  if (last >= 0 && /[.,]/.test(t.slice(0, last))) t = t.slice(0, last).replace(/[.,]/g, '') + t.slice(last);
  t = t.replace(',', '.'); return /^\d+(\.\d*)?$|^\.\d+$/.test(t) ? Math.round(+t * 100) : null;
};
// colours: "#rrggbb" -> how bright it is (WCAG), mixed with another one, and how well two can be told apart
const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
export const bright = c => rgb(c).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
export const contrast = (a, b) => { const [lo, hi] = [bright(a), bright(b)].sort((x, y) => x - y); return (hi + .05) / (lo + .05); };
/** the colour itself, or as much darker (to '#000000') or lighter (to '#ffffff') as it takes to be read on `back` */
export function readable(colour, to, back, goal) {
  const a = rgb(colour), b = rgb(to);
  for (let k = 0; ; k += .02) { const c = `#${a.map((v, i) => Math.round(v + (b[i] - v) * Math.min(1, k)).toString(16).padStart(2, '0')).join('')}`; if (k >= 1 || contrast(c, back) >= goal) return c; }
}
/** 31126758513 -> 31 12 6 758 513, the way BMW prints it */
export const fmtRef = r => r && r.length === 11 ? `${r.slice(0, 2)} ${r.slice(2, 4)} ${r.slice(4, 5)} ${r.slice(5, 8)} ${r.slice(8)}` : r;
export async function copy(text) {
  const done = () => toast(text.includes('\n') ? 'List copied' : `Copied ${text}`);
  try { await navigator.clipboard.writeText(text); return done(); } catch { /* not a secure origin, or refused */ }
  const t = h('textarea', { value: text, class: 'vh', readOnly: true }); document.body.append(t); t.select();
  const ok = document.execCommand('copy'); t.remove();
  if (ok) done(); else toast(`Could not copy. The number is ${text}`);
}
