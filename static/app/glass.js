// What the glass themes need besides style.css: the bent edges of the liquid glass and the light that follows the pointer.
const NS = 'http://www.w3.org/2000/svg', root = document.documentElement, calm = matchMedia('(prefers-reduced-motion:reduce)');
const make = (tag, attrs, ...kids) => { const el = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v); el.append(...kids); return el; };
/** Only Chromium can put an SVG filter behind an element; elsewhere liquid glass is blurred like frosted glass. */
export const bends = /Chrome\//.test(navigator.userAgent) && CSS.supports('backdrop-filter', 'url(#a)');

/** Rounded slab that bends the light over its last `depth` px: red is the shift to the side, green the shift up or down, grey stays. */
function map(w, h, r, depth) {
  const k = Math.min(1, 360 / Math.max(w, h)), c = document.createElement('canvas'), W = c.width = Math.round(w * k), H = c.height = Math.round(h * k), x = c.getContext('2d'), I = x.createImageData(W, H);
  for (let i = 0; i < W * H; i++) {
    const px = (i % W + .5) / k - w / 2, py = (Math.floor(i / W) + .5) / k - h / 2, qx = Math.abs(px) - w / 2 + r, qy = Math.abs(py) - h / 2 + r, ox = Math.max(qx, 0), oy = Math.max(qy, 0), out = Math.hypot(ox, oy);
    const t = Math.min(1, Math.max(0, 1 - (r - out - Math.min(Math.max(qx, qy), 0)) / depth)), m = 127 * t * t * (3 - 2 * t), [nx, ny] = out ? [ox / out, oy / out] : qx > qy ? [1, 0] : [0, 1];
    I.data.set([128 - m * nx * Math.sign(px), 128 - m * ny * Math.sign(py), 128, 255], i * 4);
  }
  x.putImageData(I, 0, 0); return c.toDataURL();
}
const lenses = new Map(), svg = make('svg', { width: 0, height: 0, 'aria-hidden': 'true', style: 'position:absolute' }); let timer;   // element -> its filter
function build() {
  for (const [el, f] of lenses) {
    const w = el.offsetWidth, h = el.offsetHeight; if (!w || !h || f.size === `${w} ${h}`) continue;
    const depth = Math.min(26, h * .4), r = Math.min(parseFloat(getComputedStyle(el).borderTopLeftRadius), w / 2, h / 2); f.size = `${w} ${h}`;
    f.firstChild.setAttribute('href', map(w, h, r, depth)); f.lastChild.setAttribute('scale', depth * 1.85); el.style.setProperty('--lens', `url(#${f.id}) brightness(1.06)`);
  }
}
// The sheet on phones changes size every frame: the filter stretches with it, and gets its new map when it rests.
const sizes = new ResizeObserver(() => { clearTimeout(timer); timer = setTimeout(build, 120); });
export function bend(on) {
  if (!bends || on === lenses.size > 0) return;
  if (!on) { sizes.disconnect(); clearTimeout(timer); for (const el of lenses.keys()) el.style.removeProperty('--lens'); lenses.clear(); svg.replaceChildren(); return; }
  document.body.append(svg);
  for (const el of document.querySelectorAll('#side,#layers button')) {
    const f = make('filter', { id: `lens-${lenses.size}`, x: 0, y: 0, width: 1, height: 1, 'color-interpolation-filters': 'sRGB' }, make('feImage', { preserveAspectRatio: 'none', result: 'm' }), make('feDisplacementMap', { in: 'SourceGraphic', in2: 'm', xChannelSelector: 'R', yChannelSelector: 'G' }));
    svg.append(f); lenses.set(el, f); sizes.observe(el);
  }
}

let last, frame;
function light() {
  frame = 0; const el = last.target.closest?.('#side'); if (!el) return;
  const b = el.getBoundingClientRect(), x = last.clientX - b.left, y = last.clientY - b.top, put = (k, v) => el.style.setProperty(k, v);
  put('--mx', `${x}px`); put('--my', `${y}px`); put('--lit', `${Math.round(Math.atan2(y - b.height / 2, x - b.width / 2) * 180 / Math.PI + 270)}deg`);   // the bright edge faces the pointer
}
addEventListener('pointermove', e => { if (e.pointerType === 'touch' || !root.dataset.glass || calm.matches) return; last = e; frame ||= requestAnimationFrame(light); }, { passive: true });
addEventListener('pointerdown', e => {
  const el = root.dataset.glass && e.target.closest?.('#stage button'); if (!el) return;
  const b = el.getBoundingClientRect(); el.style.setProperty('--px', `${e.clientX - b.left}px`); el.style.setProperty('--py', `${e.clientY - b.top}px`);
}, { passive: true });
