"""Pictures for the place `flyover`: rectified graffiti wall out of the photo (light taken out), completed with own pieces; paving, dirt, concrete."""
import sys, math; sys.path.insert(0, '/home/claude/e46/tools/places')
from natur import *
from PIL import Image, ImageDraw, ImageFont
W = ROOT = '/home/claude/e46/work/places/flyover/'; FD = '/home/claude/e46/work/places/fonts/'; PP = .0125
U0, U1, HT = -50., 60., 10.2                                                    # wall texture: metres along the street, height
def s2l(x): x = x.astype(np.float32) / 255; return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
def l2s(x): x = np.clip(x, 0, 1); return (np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055) * 255 + .5).astype(np.uint8)
def rect_wall(u0, u1, h0, h1, pp=PP, v=27, a=33):
    """the photo seen square on to the wall (camera found from columns, bollard and paving: 2.19 m high, f 1190 px)"""
    i = cv2.imread('/home/claude/e46/work/places/photos/flyover.png'); f, cx, cy, hy, H = 1190., 594.5, 791.5, 872, 2.19; p = math.atan((hy - cy) / f); a = math.radians(a); d = (math.sin(a), math.cos(a)); n = (-math.cos(a), math.sin(a))
    U, Y = np.meshgrid(np.arange(u0, u1, pp), np.arange(h1, h0, -pp)); X = U * d[0] + v * n[0]; Z = U * d[1] + v * n[1]; Yd = H - Y; zc = Z * math.cos(p) - Yd * math.sin(p); yc = Yd * math.cos(p) + Z * math.sin(p)
    return cv2.remap(i, (cx + f * X / zc).astype(np.float32), (cy + f * yc / zc).astype(np.float32), cv2.INTER_LANCZOS4), U, Y
def photo_piece(u0, u1, h0, h1, split=True, warm=(1., .71, .40), sh=(.20, .19, .165), auto=True, k=1.):
    i, U, Y = rect_wall(u0, u1, h0, h1); x = s2l(i)[..., ::-1]
    lit = np.clip((7.02 + (U - 17.45) * .142 - Y) / .22 + .5, 0, 1)[..., None] if split else np.ones(U.shape)[..., None]
    if split: # light colour from two patches of bare concrete, one in the sun, one in the shade
        c = np.array([.25, .235, .20]); pat = lambda a, b, lo, hi: np.median(x[(U > a) & (U < b) & (Y > lo) & (Y < hi)], 0); Li, Sh = pat(23.4, 24.7, 7.2, 7.75) / c, pat(23., 25.3, 8.3, 8.9) / c; Li = Li.mean() * (Li / Li.mean()) ** .62; Sh = Sh.mean() * (Sh / Sh.mean()) ** .8 * 1.3
    else: Li = Sh = np.array(warm) * 1.55 * k
    ill = Li * lit + Sh * (1 - lit); r = np.clip(x / ill, 0, .9)
    y = r.mean(-1, keepdims=True); r = y + (r - y) * 1.15; b = cv2.GaussianBlur(r, (0, 0), 1.6); return np.clip(r + (r - b) * .8, .01, .9)
def warp(m, g, amp=6, s=60):
    h, w = m.shape[:2]; f = lambda: cv2.GaussianBlur(g.normal(0, 1, (h, w)).astype(np.float32), (0, 0), s) * s * 3.5 * amp; X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)); return cv2.remap(m, X + f(), Y + f(), cv2.INTER_LINEAR)
def letters(txt, font, hpx, g, squeeze=1., gap=0, jit=.06, rot=6):
    """white letters on black, each a little turned and shifted"""
    f = ImageFont.truetype(font, int(hpx * 1.25)); P = int(hpx * .5); im = Image.new('L', (int(hpx * 1.3 * len(txt)) + 2 * P, int(hpx * 2.2)), 0); x = P
    for c in txt:
        b = f.getbbox(c); t = Image.new('L', (b[2] - b[0] + 20, b[3] - b[1] + 20), 0); ImageDraw.Draw(t).text((10 - b[0], 10 - b[1]), c, 255, font=f); t = t.resize((int(t.width * squeeze), int(t.height * hpx / max(1, b[3] - b[1])))).rotate(g.normal(0, rot), expand=True, resample=3)
        z = Image.new('L', im.size, 0); z.paste(t, (x, int(hpx * (.55 + g.normal(0, jit))))); im = Image.fromarray(np.maximum(np.array(im), np.array(z))); x += int(t.width - 20 - hpx * .10 + gap)
    a = np.array(im); ys, xs = np.nonzero(a > 40); return np.pad(a[ys.min():ys.max() + 1, xs.min():xs.max() + 1], int(hpx * .22))
def dil(m, r): return cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2))
def piece(txt, font, h, g, cols, line=(.02, .02, .03), back=None, shadow=(.05, .03, .08), squeeze=1., gap=0, amp=5, hi=True, worn=.12):
    """painted letters: fill with gradient, outline, block shadow, highlights -> colour, alpha"""
    n = int(h / PP); m = warp(letters(txt, FD + font if '/' not in font else font, n, g, squeeze, gap), g, amp); m = (m > 110).astype(np.uint8) * 255; H, Wd = m.shape; t = max(2, n // 26); gy = np.linspace(0, 1, H)[:, None, None]
    C = np.array(cols, np.float32); k = np.clip(gy * (len(C) - 1) + cv2.GaussianBlur(g.normal(0, 1, (H, Wd)).astype(np.float32), (0, 0), 25)[..., None] * 14, 0, len(C) - 1.001); q = k.astype(int)[..., 0]; col = C[q] * (1 - (k % 1)) + C[q + 1] * (k % 1) if len(C) > 1 else np.ones((H, Wd, 1), np.float32) * C[0]
    out = np.zeros((H, Wd, 3), np.float32); al = np.zeros((H, Wd), np.float32)
    def lay(mask, c): mk = cv2.GaussianBlur(mask, (0, 0), .8).astype(np.float32)[..., None] / 255; out[:] = out * (1 - mk) + np.asarray(c, np.float32) * mk; al[:] = np.maximum(al, mk[..., 0])
    if back is not None: lay(dil(m, int(n * .16)), back)
    if shadow is not None:
        s = m.copy(); [np.maximum(s, np.roll(m, (j, -j), (0, 1)), out=s) for j in range(1, int(n * .11))]; lay(dil(s, t), shadow)
    lay(dil(m, t), line); lay(cv2.erode(m, np.ones((3, 3))), col)
    if hi: e = cv2.subtract(cv2.erode(m, np.ones((2 * t + 1,) * 2)), np.roll(cv2.erode(m, np.ones((2 * t + 1,) * 2)), (t, -t), (0, 1))); lay((e * .8).astype(np.uint8), (.85, .85, .8))
    w = cv2.GaussianBlur(g.normal(0, 1, (H, Wd)).astype(np.float32), (0, 0), 2) * 7; return out, al * np.clip(1 - worn * (w > 1.1), 0, 1)
def wall_tex():
    g = np.random.default_rng(5); w, h = int((U1 - U0) / PP), int(HT / PP); n = 2048
    a = np.tile(1 + .09 * fbm(n, 2.2, 1) + .035 * fbm(n, .6, 2, 60), (1, w // n + 1))[:h, :w]; st = np.tile(fbm(n, 1.6, 3, ax=.06), (1, w // n + 1))[:h, :w] * np.linspace(1, .25, h)[:, None]
    t = np.array([.27, .25, .215], np.float32)[None, None] * (a * (1 - .16 * np.clip(st, -.6, 2.5)))[..., None]; X = U0 + np.arange(w) * PP
    for j in np.arange(U0, U1, 2.6): x = int((j - U0) / PP); t[:, x:x + 2] *= .35; t[:, x + 2:x + 4] *= 1.15
    t[:int(.5 / PP)] *= .8
    def paste(c, u, h0, al=None, fe=.10, k=1.):
        H, Wd = c.shape[:2]; x = int((u - U0) / PP); y = int((HT - h0) / PP) - H; al = np.ones((H, Wd), np.float32) if al is None else al
        if fe: f = max(1, int(fe / PP)); al = al * np.clip(np.minimum.reduce([np.arange(Wd)[None].repeat(H, 0), np.arange(Wd)[None, ::-1].repeat(H, 0), np.arange(H)[:, None].repeat(Wd, 1), np.arange(H)[::-1, None].repeat(Wd, 1)]) / f, 0, 1)
        y0, x0 = max(0, -y), max(0, -x); y1, x1 = min(H, h - y), min(Wd, w - x)
        if y1 <= y0 or x1 <= x0: return
        s = t[y + y0:y + y1, x + x0:x + x1]; m = al[y0:y1, x0:x1, None] * k; s[:] = s * (1 - m) + c[y0:y1, x0:x1] * m
    P = lambda *a, **k: photo_piece(*a, **k); G0 = .58                          # wall foot in the photo's frame
    # --- from the photo, same order as there
    A = P(17.5, 28.05, G0, 9.15); paste(A, 6.3, 0, fe=.05)
    # portrait and its white field: paint over it
    pw = int(2.12 / PP); g2 = np.random.default_rng(3); base = np.array([.20, .11, .22]) * (1 + .1 * fbm(1024, 2, 9)[:int(4.98 / PP), :pw, None]); paste(base.astype(np.float32), 6.2, 0, fe=.04)
    c, al = piece('OK', 'rubik-bubbles.woff', 1.35, g2, [(.75, .55, .12), (.75, .2, .1)], back=(.05, .25, .3), squeeze=.62); paste(c, 6.12, 2.7, al, 0)
    c, al = piece('LUA', 'modak.woff', 1.3, g2, [(.1, .5, .55), (.75, .75, .7)], back=(.35, .05, .2), squeeze=.52); paste(c, 6.1, .35, al, 0)
    def join(a, b, f=.35): k = int(f / PP); r = np.linspace(0, 1, k)[None, :, None]; return np.concatenate([a[:, :-k], a[:, -k:] * (1 - r) + b[:, :k] * r, b[:, k:]], 1)
    lo, mi, warm2 = (G0 - .1, 3.18), (3.18, 5.65), (1., .72, .42)
    B = lambda r: join(P(32.15, 33.95, *r, split=False, warm=warm2), P(35.75, 39.35, *r, split=False, warm=warm2)); C_ = lambda r: P(44.1, 48.55, *r, split=False, warm=(.62, .5, .36))
    wh, rc, ye, pu = B(lo), B(mi), C_(lo), C_(mi); q = lambda c, m: np.clip(c * np.array(m, np.float32), 0, .9)
    x = 17.0; paste(wh, 16.8, 0); paste(rc, 16.8, 2.62); paste(ye, 21.8, 0); paste(pu, 21.8, 2.62); paste(wh[:, ::-1] * .9, 26.15, 0); paste(q(rc[:, ::-1], (.8, .9, 1.1)), 26.15, 2.62); paste(q(ye[:, ::-1], (.4, .8, 1.3)), 31.1, 0); paste(q(pu, (1.1, .9, .8)), 31.1, 2.62)
    paste(q(A[int(3.6 / PP):, int(2.25 / PP):][:, :, [2, 1, 0]], (1, 1.1, .8)), 38.3, 0, fe=.06); paste(wh, 49, 0); paste(rc, 49, 2.62)
    paste(q(ye, (1.1, .75, .7)), 1.7, 0); paste(q(pu[:, ::-1], (.8, .9, 1.2)), 1.75, 2.62)
    # --- own pieces for the rest of the wall
    for u, z, a, b, c in ((-9.2, 0, 10.6, 5.4, (.16, .19, .24)), (-19.6, 0, 9.6, 5.2, (.22, .13, .12)), (-32.5, 5.4, 9, 2.3, (.16, .16, .15)), (1.4, 5.3, 5.2, 2.0, (.2, .19, .17))):
        s_ = np.ones((int(b / PP), int(a / PP), 3), np.float32) * np.array(c, np.float32); e = warp(np.pad(np.full((s_.shape[0] - 40, s_.shape[1] - 40), 255, np.uint8), 20), g, 7, 25) / 255.; paste(s_, u, z, (cv2.GaussianBlur(e, (0, 0), 3)).astype(np.float32), 0, .88)
    AB = '/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf'; AN = '/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf'
    def own(txt, f, hh, u, z, cols, **k): c, al = piece(txt, f, hh, g, cols, **k); m = c.mean(-1, keepdims=True); c = cv2.GaussianBlur(.03 + .74 * (m + (c - m) * .8), (0, 0), 1.1); paste(c, u, z, al, 0)
    roll = dict(shadow=None, hi=False, worn=.35, amp=2.5)
    own('NORDS', AB, 1.75, 17.6, 5.75, [(.62, .6, .52)], line=(.05, .05, .07), squeeze=.8, **roll); own('KOMA', AN, 1.6, 28.5, 5.6, [(.12, .2, .42)], line=(.6, .6, .55), squeeze=1.4, **roll); own('DELS', AB, 1.7, 37, 7.3, [(.5, .12, .1)], squeeze=.9, **roll)
    own('BRISA', AB, 1.9, -8.6, 5.75, [(.66, .64, .56)], line=(.04, .05, .10), squeeze=.86, **roll); own('RUTS', AN, 1.5, 2.2, 5.6, [(.10, .28, .30)], line=(.62, .6, .5), squeeze=1.0, **roll); own('VENT', AB, 1.6, -19, 6.0, [(.45, .1, .09)], line=(.6, .58, .5), squeeze=.95, **roll)
    own('SOLKE', 'rubik-bubbles.woff', 2.3, -8.4, .15, [(.85, .8, .3), (.85, .4, .1), (.6, .08, .15)], back=(.08, .22, .35), squeeze=.85, gap=-14); own('MISTRA', 'bangers.woff', 1.9, -8.8, 2.95, [(.3, .7, .75), (.12, .25, .6), (.35, .1, .5)], back=(.7, .7, .62), squeeze=1.05, gap=-8)
    own('PEIX', 'chango.woff', 2.1, -18.6, .15, [(.8, .78, .72), (.7, .35, .5)], back=(.12, .3, .12), squeeze=.75, gap=-16); own('ROC', 'modak.woff', 2.3, -18, 2.9, [(.15, .5, .25), (.75, .75, .2)], back=(.15, .06, .2), squeeze=.8, gap=-20)
    paste(q(wh, (.95, .8, .75)), -26, 0); paste(rc, -26, 2.62); paste(q(A[int(3.6 / PP):, int(2.25 / PP):][:, :, [1, 0, 2]], (.9, 1, .8)), -36, 0, fe=.06); own('TRAM', AB, 2., -32, 5.5, [(.62, .6, .52)], squeeze=.9, **roll); paste(ye, -45, 0); paste(pu, -45, 2.62)
    for _ in range(40):                                                        # small tags with the spray can and the marker
        txt = ''.join(g.choice(list('aeiorstklmnzx'), g.integers(3, 6))); f = g.choice(['sedgwick-ave-display.woff', 'permanent-marker.woff']); n = int((.3 + .35 * g.random()) / PP); m = warp(letters(txt, FD + f, n, g, 1, -n // 12), g, 3, 30); c = np.ones(m.shape + (3,), np.float32) * np.array([(.02, .02, .03), (.5, .05, .06), (.6, .6, .58), (.05, .12, .4)][g.integers(4)], np.float32)
        paste(c, g.uniform(-45, 55), g.uniform(.5, 5.2), (cv2.GaussianBlur(m, (0, 0), .7) / 255.).astype(np.float32), 0, .9)
    d = np.clip((np.arange(h)[::-1] * PP) / .35, 0, 1)[:, None, None]; t *= .55 + .45 * d; t *= np.tile(1 - .07 * np.clip(fbm(n if (n := 2048) else 0, 1.6, 8, ax=.1), 0, 3), (1, w // 2048 + 1))[:h, :w, None]
    cv2.imwrite(W + 'wall.png', l2s(np.clip(t, .008, .85))[..., ::-1])
def paving(n=6144, m=16.8, cell=.20 / 3, seed=0, name='pav'):
    """pads of 6.7 cm, three by three on 20 cm tiles; colour and height, tileable, m must be a multiple of .2"""
    g = np.random.default_rng(seed); u = ((np.arange(n) + .5) / n * m).astype(np.float32); k = np.floor(u / cell).astype(int); f = u - k * cell; d = np.minimum(f, cell - f); D = np.minimum(d[:, None], d[None]); q = np.floor(u / .2 + 1e-6).astype(int); fq = u - q * .2; dq = np.minimum(fq, .2 - fq); DQ = np.minimum(dq[:, None], dq[None])
    D = D.astype(np.float32); DQ = DQ.astype(np.float32); two = lambda b, sd, *a: np.tile(fbm(n // 2, b, sd, *a), (2, 2)); big = cv2.resize(fbm(1024, 2.4, seed + 1, 1, 60), (n, n), interpolation=cv2.INTER_CUBIC)
    pad = np.clip((D - .0035) / .003, 0, 1); del D; T = int(round(m / .2)); tone = 1 + .042 * g.normal(0, 1, (T, T)); odd = g.random((T, T)); tone[odd > .985] *= .80; tone[odd < .02] *= 1.15; hue = g.normal(0, .007, (T, T)).astype(np.float32); K = k.max() + 1; pt = (1 + .025 * g.normal(0, 1, (K, K))).astype(np.float32)
    v = tone.astype(np.float32)[q[:, None], q[None]]; v *= pt[k[:, None], k[None]]; v *= 1 + .055 * big; fine = two(.4, seed + 2, 350); v *= 1 + .05 * fine; v *= 1 + .05 * two(1.2, seed + 3, 20, 450); v *= .50 + .50 * pad; v *= np.where(DQ < .0022, np.float32(.72), np.float32(1)); del DQ, big
    v *= 1 - .22 * cv2.GaussianBlur((two(1., seed + 5, 30, 130) > 3.35).astype(np.float32), (0, 0), 1.5); out = np.empty((n, n, 3), np.uint8); hu = hue[q[:, None], q[None]]
    for i, (a, b) in enumerate(((112, -1), (120, 0), (126, 1))): out[..., i] = np.clip(v * (1 + b * hu) * np.float32(a), 0, 255).astype(np.uint8)
    cv2.imwrite(W + name + '.png', out); del out, v, hu; pad *= (.80 + .05 * g.normal(0, 1, (K, K))).astype(np.float32)[k[:, None], k[None]]; pad += .035 * fine; cv2.imwrite(W + name + '_h.png', np.clip(pad * 230, 0, 255).astype(np.uint8))
def soil(n=4096):
    """trodden earth with small stones and dry leaves, 8 m"""
    g = np.random.default_rng(4); b = fbm(n, 2.1, 1); f = fbm(n, .5, 2, 200); v = 1 + .11 * b + .09 * f + .06 * fbm(n, 1.1, 3, 30); c = v[..., None] * np.array([62, 78, 96], np.float32); h = .5 + .12 * f + .05 * b
    for _ in range(9000):
        x, y = g.integers(0, n, 2); r = g.uniform(1, 6 if g.random() < .1 else 3.2); s = g.uniform(.8, 1.6); cv2.ellipse(c, (int(x), int(y)), (max(1, int(r * 1.3)), max(1, int(r))), g.uniform(0, 180), 0, 360, (95 * s, 108 * s, 118 * s), -1, cv2.LINE_AA); cv2.circle(h, (int(x), int(y)), int(r), float(.8), -1)
    pal = [(38, 66, 104), (48, 84, 128), (30, 50, 82), (62, 104, 146), (28, 74, 88)]
    for _ in range(15000):
        x, y = g.uniform(0, n, 2); a = g.uniform(0, 6.3); L = g.uniform(8, 22); w = L * g.uniform(.25, .5); d = np.array([math.cos(a), math.sin(a)]); e = np.array([-d[1], d[0]]); p = np.array([x, y]); q = np.array([p - d * L, p - d * L * .2 + e * w, p + d * L, p - d * L * .1 - e * w]).astype(np.int32); s = g.uniform(.7, 1.35); k = pal[g.integers(5)]; cv2.fillPoly(c, [q], tuple(float(z * s) for z in k), cv2.LINE_AA); cv2.fillPoly(h, [q], float(g.uniform(.7, 1)))
    cv2.imwrite(W + 'soil.png', np.clip(c, 0, 255).astype(np.uint8)); cv2.imwrite(W + 'soil_h.png', np.clip(h * 255, 0, 255).astype(np.uint8))
def concrete(n=2048):
    """formwork boards for the deck underside: boards along x, 8 m; and a plain worn one, 4 m"""
    g = np.random.default_rng(6); y = np.arange(n); bw = 32; q = y // bw; tone = 1 + .10 * g.normal(0, 1, n // bw + 1); grain = fbm(n, 1.1, 1, 8, ay=.045); v = tone[q][:, None] * (1 + .075 * grain + .10 * fbm(n, 2.2, 2) + .03 * fbm(n, .4, 3, 200)); e = (y % bw); v[e < 2] *= .72; v[e == 2] *= 1.12
    for r in range(n // bw): x = g.integers(0, n); v[r * bw:(r + 1) * bw, x:x + 2] *= .65
    cv2.imwrite(W + 'board.png', rgb((132, 124, 112), v)); v = 1 + .10 * fbm(n, 2.1, 7) + .045 * fbm(n, .5, 8, 100) - .06 * np.clip(fbm(n, 1.5, 9, ax=.08), 0, 3); cv2.imwrite(W + 'conc.png', rgb((146, 140, 128), v))
    v = 1 + .10 * fbm(n, 1.9, 11) + .13 * fbm(n, .2, 12, 150); crack = np.abs(fbm(n, 2.6, 13)) < .012; v[crack] *= .75; cv2.imwrite(W + 'asph.png', rgb((88, 87, 86), v))
if __name__ == '__main__':
    for f in (sys.argv[1:] or ['wall_tex', 'paving', 'soil', 'concrete']): globals()[f]()
