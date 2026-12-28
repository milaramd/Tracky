// Bottom sheet on phones: follows the finger, then falls to the nearest stop. The two ends bounce, the middle one swings in.
const STOPS = ['peek', 'half', 'full'], GRAVITY = 3800, REBOUND = .56, SLOP = 6;

export class Sheet {
  constructor(stage, side, handles) {
    this.stage = stage; this.body = document.body; this.side = side; this.body.dataset.sheet = 'half';
    this.phone = matchMedia('(max-width: 860px)'); this.calm = matchMedia('(prefers-reduced-motion: reduce)');
    for (const el of handles) this.bind(el);
    addEventListener('resize', () => { if (!this.moving) this.settle(); }); this.settle();
  }
  get stop() { return this.body.dataset.sheet; }
  /** Height of a stop in px, the same values as in style.css */
  height(stop) { return { peek: 128, half: innerHeight * .52, full: innerHeight - 120 }[stop]; }

  /** Moves to a stop, starting at speed v (px/s, up is positive). */
  to(stop, v = 0) {
    if (!this.phone.matches) return;
    const from = this.moving ? this.h : this.height(this.stop), end = this.height(stop); this.body.dataset.sheet = stop;
    if (this.calm.matches || Math.abs(from - end) < 1 && Math.abs(v) < 60) return this.settle();
    this.start(from);
    // d is the distance from the stop, positive on the open side; w is its speed
    const way = stop === 'full' ? -1 : 1, free = stop === 'half'; let d = (this.h - end) * way, w = v * way, last = performance.now(), hits = 0;
    const step = now => {
      let t = Math.min(.034, Math.max(0, (now - last) / 1000)); last = now;
      for (; t > 0; t -= .004) {
        const dt = Math.min(t, .004);
        if (free || d < 0) w += (-190 * d - (free ? 15 : 9) * w) * dt; else w -= GRAVITY * dt;
        const was = d; d += w * dt;
        if (!free && was >= 0 && d < 0) {   // the first rebound is always one you can see, however softly it landed
          d = 0; w = -w * REBOUND; if (!hits++) w = Math.min(640, Math.max(480, w)); if (w < 85) { this.settle(); return; }
        }
      }
      if (free && Math.abs(d) < .5 && Math.abs(w) < 12) { this.settle(); return; }
      this.set(end + d * way); this.raf = requestAnimationFrame(step);
    };
    this.raf = requestAnimationFrame(step);
  }
  start(h) { cancelAnimationFrame(this.raf); this.moving = true; this.set(h); }
  set(h) { this.h = h; this.body.style.setProperty('--sheet', `${h.toFixed(1)}px`); this.stage.inset.bottom = h; this.stage.resize(true); }
  settle() { cancelAnimationFrame(this.raf); this.moving = false; this.body.style.removeProperty('--sheet'); this.place(); this.stage.resize(true); }
  /** Tells the 3D view which part of the window the panel covers. */
  place() { const phone = this.phone.matches; this.stage.inset = phone ? { right: 0, bottom: this.height(this.stop) } : { right: this.side.offsetWidth, bottom: 0 }; }

  bind(el) {
    let g = null;
    el.addEventListener('pointerdown', e => {
      if (!this.phone.matches || e.button) return;
      const h = this.moving ? this.h : this.height(this.stop); if (this.moving) this.start(h);
      g = { id: e.pointerId, y: e.clientY, h, caught: this.moving, drag: false, track: [[e.timeStamp, e.clientY]] };
    });
    addEventListener('pointermove', e => {   // on the window: a fast mouse leaves the handle before it is captured
      if (!g || e.pointerId !== g.id) return;
      const dy = g.y - e.clientY; g.track.push([e.timeStamp, e.clientY]); if (g.track.length > 6) g.track.shift();
      if (!g.drag) { if (Math.abs(dy) < SLOP) return; g.drag = true; el.setPointerCapture(g.id); this.start(g.h); }
      const lo = this.height('peek'), hi = this.height('full'), h = g.h + dy, pull = x => 60 * (1 - Math.exp(-x / 160));   // resistance past the ends
      this.set(h < lo ? lo - pull(lo - h) : h > hi ? hi + pull(h - hi) : h);
    });
    const release = e => {
      if (!g || e.pointerId !== g.id) return;
      const { drag, caught, track } = g, [t0, y0] = track[0], quick = e.timeStamp - track.at(-1)[0] < 60; g = null;
      if (!drag) { if (caught) this.to(this.stop); return; }
      const v = quick && e.timeStamp > t0 ? Math.max(-3500, Math.min(3500, (y0 - e.clientY) / (e.timeStamp - t0) * 1000)) : 0, goal = this.h + v * .16;
      addEventListener('click', stop, { capture: true, once: true }); setTimeout(() => removeEventListener('click', stop, { capture: true }), 60);   // a drag is not a tap
      this.to(STOPS.reduce((a, b) => Math.abs(this.height(b) - goal) < Math.abs(this.height(a) - goal) ? b : a), v);
    };
    const stop = e => { e.stopPropagation(); e.preventDefault(); };
    addEventListener('pointerup', release); addEventListener('pointercancel', release);
  }
  next() { this.to(STOPS[(STOPS.indexOf(this.stop) + 1) % 3]); }
}
