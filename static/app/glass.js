// The bent edge of the liquid glass: a picture that says, for each point, from where the light comes, and the SVG filter that uses it.
// Only Chromium can put such a filter behind an element; elsewhere the glass is blurred and has the same rim and depth.
const NS = 'http://www.w3.org/2000/svg';
const make = (tag, attrs, ...kids) => { const el = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v); el.append(...kids); return el; };

/** Rounded slab of w x h, thinning out over the last `edge` px: red is the shift to the side, green the shift up or down, grey stays. */
function map(w, h, r, edge) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'), I = x.createImageData(w, h);
  for (let i = 0; i < w * h; i++) {
    const px = i % w + .5 - w / 2, py = Math.floor(i / w) + .5 - h / 2, qx = Math.abs(px) - w / 2 + r, qy = Math.abs(py) - h / 2 + r;
    const corner = Math.hypot(Math.max(qx, 0), Math.max(qy, 0)), inside = r - corner - Math.min(Math.max(qx, qy), 0), t = Math.min(1, Math.max(0, 1 - inside / edge)), k = 1 - Math.sqrt(1 - t * t);
    const [nx, ny] = corner ? [Math.max(qx, 0) / corner, Math.max(qy, 0) / corner] : qx > qy ? [1, 0] : [0, 1];
    I.data.set([128 - 127 * k * nx * Math.sign(px), 128 - 127 * k * ny * Math.sign(py), 128, 255], i * 4);
  }
  x.putImageData(I, 0, 0); return c.toDataURL();
}
/** One map for all sizes, stretched over the element: its proportions only have to be about right. */
const lens = (id, scale, ...size) => make('filter', { id, x: 0, y: 0, width: 1, height: 1, primitiveUnits: 'objectBoundingBox', 'color-interpolation-filters': 'sRGB' },
  make('feImage', { href: map(...size), x: 0, y: 0, width: 1, height: 1, preserveAspectRatio: 'none', result: 'm' }), make('feDisplacementMap', { in: 'SourceGraphic', in2: 'm', scale, xChannelSelector: 'R', yChannelSelector: 'G' }));

export function lenses() {
  if (!/Chrome\//.test(navigator.userAgent) || !CSS.supports('backdrop-filter', 'url(#a)')) return;
  document.body.append(make('svg', { width: 0, height: 0, 'aria-hidden': 'true', style: 'position:absolute' }, lens('lens-chip', .24, 220, 88, 44, 30), lens('lens-pane', .12, 212, 388, 12, 14)));
  document.documentElement.dataset.lens = '';
}
