"""Car park below the railway. python3 carpark.py [width] [samples] [comp] [ground] [strip]"""
import sys; sys.path.insert(0, '/home/claude/e46/tools/places')
from open_air import *
W = int(sys.argv[1]) if len(sys.argv) > 1 else 1024; SPP = int(sys.argv[2]) if len(sys.argv) > 2 else 24; COMP = 'comp' in sys.argv
if not COMP or 'ground' in sys.argv: take()      # one turn in the queue for textures, scene, render and composite
D = P + 'carpark/'; os.makedirs(D, exist_ok=True); ph = load(P + 'photos/carpark.png'); F, CX, HY = 802., 594., 231.; AL = math.atan((992 - 594) / F); YAW = 180 - deg(AL); f32 = np.float32; YW = 30.; FOOT = 21.; SUN = (331., 9.5)
A, E = grid(W)

# ---------- wall and bank: the photo straightened onto the plane Y = 30, continued to both sides. 28 px per metre, x -120..120, z 8.6..-1
S = 28; X0, X1, Z1, Z0 = -120., 120., 8.6, -1.
def rect(x0, x1, z1, z0):
    T, Z = np.meshgrid(np.arange(x0, x1, 1 / S) + .5 / S, np.arange(z1, z0, -1 / S) - .5 / S); dep = YW * math.cos(AL) - T * math.sin(AL); lat = YW * math.sin(AL) + T * math.cos(AL); u, v = CX + F * lat / np.maximum(dep, .1), HY - F * (Z - EYE) / np.maximum(dep, .1); ok = (u > 1) & (u < 1187) & (v > 1) & (dep > 1); return cv2.remap(ph, u.astype(f32), v.astype(f32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), ok
def quilt2(srcs, H, Wd, pick, n=30, ov=12, seed=0):
    """fills H x Wd from the pictures srcs; pick(x, r) says which one is used at x"""
    r = np.random.default_rng(seed); st = n - ov; out = np.zeros((H + n, Wd + n, 3), f32); wt = np.zeros((H + n, Wd + n, 1), f32); q = np.minimum(np.arange(n), np.arange(n)[::-1]) + 1.; w1 = np.clip(q / ov, 0, 1); w = (w1[:, None] * w1[None])[..., None].astype(f32) ** 2
    for y in range(0, H, st):
        for x in range(0, Wd, st):
            s = srcs[pick(x, r)]; best = None; cur = out[y:y + n, x:x + n]; cw = wt[y:y + n, x:x + n]
            for _ in range(24):
                j, i = int(r.integers(0, s.shape[0] - n + 1)), int(r.integers(0, s.shape[1] - n + 1)); p = s[j:j + n, i:i + n]; p = p[:, ::-1] if r.random() < .5 else p; e = float((((cur / np.maximum(cw, 1e-6) - p) ** 2) * (cw > .02)).mean())
                if best is None or e < best[0]: best = (e, p)
            k = w / (w + cw * 1.0 + 1e-6); out[y:y + n, x:x + n] = (cur / np.maximum(cw, 1e-6) * (1 - k) + best[1] * k); wt[y:y + n, x:x + n] = np.maximum(cw, w); out[y:y + n, x:x + n] *= wt[y:y + n, x:x + n]
    return (out / np.maximum(wt, 1e-6))[:H, :Wd]
def strip_picture():
    R, ok = rect(-62, 8, 12, 2); c = lambda x: int((x + 62) * S); G = [R[207:237, 980 + a:980 + b] for a, b in ((20, 690),)] + [R[206:252, 980 + 236:980 + 364], R[206:250, 980 + 528:980 + 655]]; BU = [R[160:250, 980 + 712:980 + 900]]; src = [g for g in G] + BU
    H, L = int((Z1 - Z0) * S), int((X1 - X0) * S); xs = lambda x: (x + 120) * S; right = lambda x: smooth(xs(-4), xs(6), x) * .62
    B = quilt2(src, H, L, lambda x, r: 3 if r.random() < right(x) + .06 else int(r.choice([0, 1, 1, 2])), 30, 12, 2); big = fbm(H, L, 90, 3, 3); B = B * np.clip(1 + .10 * big, .7, 1.3)[..., None]; z = Z1 - (np.arange(H) + .5) / S; B *= (1 - .45 * (1 - smooth(-.6, .9, z)))[:, None, None]
    piv = [112, 205, 298, 395, 492, 587, 681, 775, 868, 962, 1052, 1147, 1238, 1327, 1418, 1508, 1597, 1672]; top = 130; r = np.random.default_rng(12); pan = [R[top:top + 80, a:b] for a, b in zip(piv[:-1], piv[1:])]; i7 = int((Z1 - (12 - top / S)) * S); al = np.zeros((H, L), f32); al[int((Z1 - 4.75) * S):] = 1
    edge = lambda x: 4.75 + .22 * np.sin(x * .9) + .16 * np.sin(x * 2.3 + 1) + .10 * np.sin(x * 5.1)      # ragged grass line in front of the wall
    def wall(x0, x1, seq, up=0):
        x = x0; last = -1
        while x < x1:
            k = seq(r, last); last = k; p = pan[k]; w = p.shape[1]; a = int(xs(x)); b = min(L, a + w); y0 = i7 - int(up * S); B[y0:y0 + 80, a:b] = p[:, :b - a] * (.97 + .06 * r.random()); al[y0:, a:b] = 1; x += w / S
            if up: B[y0 + 80:y0 + 80 + int(up * S) + 2, a:b] = B[y0 + 80 - 1:y0 + 80, a:b]
    recent = []
    def seqL(r, l):
        while True:
            k = int(r.choice(len(pan), p=(q := np.array([1] * 9 + [.8, .5, .5, .35, .2, .2, .35, .35])) / q.sum()))
            if abs(k - l) > 1: return k
    def seqR(r, l):
        while True:
            k = int(r.choice([7, 8, 9, 10, 11, 12, 14, 15, 16]))
            if k != l and k not in recent[-3:]: recent.append(k); return k
    wall(-120, -58.2, seqL); wall(5.6, 119, seqR)
    X = np.arange(L) / S - 120; g = quilt2(src, 60, L, lambda x, r: 3 if r.random() < right(x) else int(r.choice([0, 1, 1, 2])), 30, 12, 9); h_ = edge(X)
    zz = z[:, None]; m = smooth(.12, -.12, 0) * 0 + np.clip((h_[None] - zz) / .12 + .25 * fbm(H, L, 5, 8, 3), 0, 1); j0 = int((Z1 - 5.6) * S); G2 = B.copy(); G2[j0:j0 + 60] = g; outside = ((X < -57.5) | (X > 5.2)).astype(f32)[None]; mm = (m * outside * (1 - smooth(j0 + 38, j0 + 59, np.arange(H)[:, None])))[..., None]; B[:] = B * (1 - mm) + G2 * mm
    # low wall at the foot of the bank, right part, as in the photo
    zt = lambda q: EYE + (q - EYE) * YW / FOOT; a, b = int((Z1 - zt(2.35)) * S), int((Z1 - zt(-.1)) * S); x = 3.2; last = -1
    while x < 60: k = seqR(r, last); last = k; p = cv2.resize(pan[k][4:74], (int(pan[k].shape[1] * 1.25), b - a), interpolation=cv2.INTER_CUBIC); w = p.shape[1]; i = int(xs(x)); B[a:b, i:i + w] = p[:, :max(0, min(w, L - i))] * .86; B[a:a + 5, i:i + w] = np.array([.72, .60, .42]) * (.9 + .1 * r.random((5, 1, 1))); x += w / S
    B[int((Z1 - zt(0)) * S) - 6:, :] *= .8
    # the photo itself where it shows the wall
    q, ok = rect(X0, X1, Z1, Z0); q, ok = q[:H, :L], ok[:H, :L]; u, v = strip_uv(H, L); pm = photo_mask()[..., None]; pm = cv2.remap(np.repeat(pm, 3, 2), u, v, cv2.INTER_LINEAR)[..., :1] * ok[..., None]; keep = pm * ((X > -58.4) & (X < 5.9))[None, :, None]; B = B * (1 - keep) + q * keep; inw = ((X > -58.3) & (X < 5.8)); al[int((Z1 - 8.4) * S):, (X > -2.2) & (X < 5.8)] = 1; al[int((Z1 - 7.33) * S):, (X > -58.3) & (X <= -2.2)] = 1
    np.savez_compressed(D + 'strip.npz', c=(np.clip(B, 0, 1) * 255).astype(np.uint8), a=(al * 255).astype(np.uint8)); save(D + 'strip.png', np.vstack([B[:, k * L // 4:(k + 1) * L // 4] for k in range(4)]))
def strip_uv(H, L): T, Z = np.meshgrid((np.arange(L) + .5) / S + X0, Z1 - (np.arange(H) + .5) / S); dep = np.maximum(YW * math.cos(AL) - T * math.sin(AL), .1); lat = YW * math.sin(AL) + T * math.cos(AL); return (CX + F * lat / dep).astype(f32), (HY - F * (Z - EYE) / dep).astype(f32)
def photo_mask():
    """1 where the photo shows wall, bank, trees and sky without cars in front"""
    m = np.zeros(ph.shape[:2], f32); p = [(0, -5), (1189, -5), (1189, 184), (1010, 188), (975, 186), (880, 182), (800, 196), (786, 194), (745, 188), (735, 184), (622, 186), (604, 206), (560, 216), (520, 212), (506, 200), (440, 190), (380, 180), (345, 170), (290, 170), (240, 170), (155, 174), (145, 180), (70, 182), (40, 196), (0, 199)]; cv2.fillPoly(m, [np.array(p, np.int32)], 1.); m = cv2.erode(m, np.ones((5, 5))); m = cv2.GaussianBlur(m, (0, 0), 2.2); x = np.arange(1189)[None]; return m * smooth(0, 26, x) * (1 - smooth(1160, 1188, x))

# ---------- sky: the photo's pale evening sky, bluer higher up, thin clouds, warm around the sun
def sky(A, E):
    c = np.array([[-90, .93, .92, .90], [0, .95, .945, .93], [4, .93, .945, .955], [10, .90, .925, .955], [18, .84, .89, .945], [32, .66, .77, .89], [55, .47, .62, .80], [90, .36, .52, .73]]); o = np.stack([np.interp(E, c[:, 0], c[:, k]) for k in (1, 2, 3)], -1).astype(f32); H, W_ = A.shape; d = np.hypot(diff(A, SUN[0]) * np.cos(rad(E)), E - SUN[1])
    s = W_ / 1024; el = np.clip(E, 1.5, 90); n = np.zeros((H, W_), f32); az = rad(A); hgt = 1 / np.tan(rad(el) * .92 + .10); px_, py_ = hgt * np.sin(az), hgt * np.cos(az); T = fbm(1024, 1024, 170, 5, 7, .55, aspect=2.6); n = cv2.remap(T, ((px_ * 95) % 1000).astype(f32) if 0 else (512 + px_ * 90).astype(f32), (512 + py_ * 90).astype(f32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT); cl = smooth(.0, 1.7, n + .15) * smooth(2, 9, E) * .75
    warm = np.exp(-(d / 38) ** 2); o = mix(o, mix(np.array([.985, .975, .965]), np.array([1., .93, .80]), warm), cl); o = mix(o, np.array([1., .90, .68]), .55 * np.exp(-(d / 24) ** 2) + .25 * np.exp(-np.abs(diff(A, SUN[0])) / 50) * np.exp(-np.maximum(E, 0) / 9)); return np.clip(o + np.array([1, .9, .65]) * (.9 * np.exp(-(d / 4.2) ** 2))[..., None], 0, 1).astype(f32)
SKY = sky(A, E)

LX = [-.17 + 2.67 * k for k in range(-13, 14)]
def ground_pictures():
    far = None
    for name, size, n in (('far', 90, 4096), ('near', 16, 4096)):
        img = asphalt(size, n, 31 if far is None else 32, .20, (1., 1., .99), macro=None if far is None else (far, 90), grit=.42); px = size / n; c = Canvas(img, size); N = lambda s, k: fbm(n, n, s / px, k, 5, .6)
        # older and newer patches, a light concrete slab, tar seams
        r = np.random.default_rng(4)
        for (x, y, w, h, v) in [(-6.5, -1.6, 3.4, 2.6, 1.55), (5.2, -4.2, 5, 1.5, .78), (-14, 7, 7, 4, .85), (13, -9, 6, 5, 1.2), (3, 12, 9, 2.2, .82), (-3, -14, 8, 3, .86), (20, 4, 5, 7, 1.15), (-24, -6, 6, 8, 1.2)]:
            a = r.normal() * .06; R_ = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]); p = np.array([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]) @ R_ + [x, y]; m = c.mask([p]); multi(img, 1 + (v - 1) * m); e = c.mask([strip(np.r_[p[k:k + 1], p[(k + 1) % 4:(k + 1) % 4 + 1]], .035) for k in range(4)]); c.blend(e * np.clip(.55 + .3 * N(.4, 3), 0, 1), (.03, .03, .03))
        if far is not None: c.blend(cracks(n, px, 23, 14, 6.) * .85, (.03, .03, .031))
        ed = c.mask([]) ; o = c.mask([[(x + .16 * math.cos(t) * (1 + .3 * math.sin(3 * t)), y + .12 * math.sin(t)) for t in np.linspace(0, 6.28, 20)] for x, y in [(-1.3, 6.2), (-1.55, 5.7), (4.1, 7.0), (-6.9, 6.6), (9.2, 6.1), (1.3, -7.4), (6.7, -8.2)]]); c.blend(cv2.GaussianBlur(o, (0, 0), max(.8, .02 / px)) * .75, (.035, .035, .038))
        L = []
        for x in LX: L += [strip([(x, 4.0), (x, 14.3)], .125), strip([(x - .52, 4.0), (x + .52, 4.0)], .125), strip([(x - .45, 9.2), (x + .45, 9.2)], .11), strip([(x - .52, 14.3), (x + .52, 14.3)], .125), strip([(x, -5.6), (x, -10.7)], .125), strip([(x - .52, -5.6), (x + .52, -5.6)], .125), strip([(x - .52, -10.7), (x + .52, -10.7)], .125), strip([(x, -14.8), (x, -19.8)], .125), strip([(x - .52, -14.8), (x + .52, -14.8)], .125), strip([(x, 17.2), (x, 20.9)], .12)]
        c.paint(L, .62, (1, 1, .98), .42)
        leaf = np.zeros((n, n), f32); q = np.random.default_rng(8)       # fallen leaves
        for x, y in np.c_[q.uniform(-size / 2, size / 2, 2600), q.uniform(-size / 2, size / 2, 2600)]:
            if q.random() < (.05 if abs(y) < 14 else .6): cv2.ellipse(leaf, (int(x / px + n / 2), int(n / 2 - y / px)), (max(1, int(.035 / px)), max(1, int(.02 / px))), q.random() * 360, 0, 360, 1., -1, cv2.LINE_AA)
        c.blend(leaf * .9, (.30, .15, .04)); store(D + f'g_{name}.png', img); far = img if far is None else far

def facade(w, h, seed, base):
    """apartment front, linear colours, 20 px per metre"""
    r = np.random.default_rng(seed); k = 20; i = np.ones((int(h * k), int(w * k), 3), f32) * np.array(base, f32); i *= (1 + .06 * fbm(*i.shape[:2], 60, seed, 4))[..., None]; f = 3.0; bay = r.choice([3.0, 3.4, 3.8])
    for s in range(int(h / f)):
        y1 = i.shape[0] - int((s * f + .5) * k); i[y1 - 3:y1 + 3] *= .75
        for b in range(int(w / bay)):
            x = int((b * bay + (bay - 1.7) / 2) * k); ww = int(1.7 * k); y = y1 - int(2.2 * k); g = np.array([.035, .045, .06]) * (.6 + r.random()); t = r.random(); g = np.array([.9, .55, .22]) * (.35 + .5 * r.random()) if t < .10 else g; i[y:y1 - 4, x:x + ww] = g; bl = r.random()
            if bl < .45: i[y:y + int(2.0 * k * r.random()), x:x + ww] = np.array([.30, .28, .24]) * (.8 + .4 * r.random())
            if b % 2 == seed % 2: i[y1 - 22:y1 - 1, max(0, x - 10):x + ww + 10] = np.array(base) * .62; i[y1 - 22:y1 - 20, max(0, x - 10):x + ww + 10] = np.array(base) * 1.1
    return np.clip(i, 0, 1)
def vehicle(name, paint, glass, black, lights, kind):
    """anonymous car or van, front to -Y; no badge, no plates"""
    if kind == 'van': L, w = 5.4, .98; pt = [(0, .55), (.03, .95), (.18, 1.12), (.75, 1.28), (1.55, 2.12), (1.9, 2.28), (3.5, 2.33), (5.2, 2.3), (5.36, 2.15), (5.4, .5)]; belt = [(0, 1.0), (.75, 1.25), (5.4, 1.32)]; pillars = [1.62, 2.72, 2.78, 2.84, 2.9, 3.0]; ge = 2.75
    elif kind == 'hatch': L, w = 4.0, .87; pt = [(0, .5), (.03, .68), (.25, .82), (1.0, .98), (1.75, 1.42), (2.3, 1.50), (3.3, 1.45), (3.75, 1.15), (3.97, .95), (4.0, .45)]; belt = [(0, .8), (1.0, .95), (4.0, 1.02)]; pillars = [2.35, 3.2]; ge = 3.6
    else: L, w = 4.5, .88; pt = [(0, .5), (.03, .66), (.3, .78), (1.25, .93), (2.05, 1.36), (2.6, 1.43), (3.2, 1.38), (3.85, 1.02), (4.42, .95), (4.5, .5)]; belt = [(0, .76), (1.25, .90), (4.5, .96)]; pillars = [2.62, 3.35]; ge = 3.7
    pt, belt = np.array(pt), np.array(belt); xs = np.unique(np.r_[np.linspace(0, L, 70), pt[:, 0]]); top = np.interp(xs, pt[:, 0], pt[:, 1]); top = np.convolve(np.pad(top, 1, 'edge'), [.2, .6, .2], 'valid'); be = np.minimum(np.interp(xs, belt[:, 0], belt[:, 1]), top - .02); hw = w * (1 - .16 * np.clip(1 - xs / .55, 0, 1) ** 2 - .10 * np.clip(1 - (L - xs) / .45, 0, 1) ** 2); cab = np.clip((top - be) / .42, 0, 1); rw = hw * (1 - (.10 if kind == 'van' else .24) * cab)
    sec = lambda i: [(-hw[i] * .9, .22), (-hw[i], .34), (-hw[i] * 1.0, .62), (-hw[i] * .985, be[i]), (-rw[i], top[i] - .07 * cab[i]), (-rw[i] + .12, top[i]), (0, top[i] + .02), (rw[i] - .12, top[i]), (rw[i], top[i] - .07 * cab[i]), (hw[i] * .985, be[i]), (hw[i], .62), (hw[i], .34), (hw[i] * .9, .22)]
    V = np.array([[(a, x - L / 2, z) for a, z in sec(i)] for i, x in enumerate(xs)]); n, m = V.shape[:2]; idx = np.arange(n * m).reshape(n, m); Fq = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1); mi = np.zeros(Fq.shape[:2], np.int32); xm = (xs[1:] + xs[:-1]) / 2; dz = np.gradient(top, xs); dm = (dz[1:] + dz[:-1]) / 2
    for i, x in enumerate(xm):
        c = cab[i]; pil = any(abs(x - p) < .055 for p in pillars)
        if c > .45 and not pil and x < ge: mi[i, 3] = mi[i, 8] = 1
        if c > .05 and dm[i] > .42: mi[i, 5] = mi[i, 6] = 1; mi[i, 4] = mi[i, 7] = 0
        if c > .05 and dm[i] < -.5 and x > L * .7: mi[i, 5] = mi[i, 6] = 1
        mi[i, 0] = mi[i, 11] = 2
    fs = list(Fq.reshape(-1, 4)); ms = list(mi.ravel()); V = V.reshape(-1, 3); parts = [(V, np.array(fs))]; mats = [np.array(ms)]; e0, e1 = idx[0], idx[-1]
    for e, s in ((e0, 1), (e1, -1)): f_ = [(e[k], e[k + 1], e[m - 2 - k], e[m - 1 - k])[::s] for k in range(m // 2)]; parts.append((np.zeros((0, 3)), np.array(f_) - len(V))); mats.append(np.zeros(len(f_), int))
    for y in (.82, L - .85):
        for sx in (-1, 1): a = np.linspace(0, 2 * math.pi, 24, endpoint=False); rr = .33; c0 = np.c_[np.full(24, sx * (w * .99 + .012)), y - L / 2 + rr * np.cos(a), rr + rr * np.sin(a)]; c1 = c0.copy(); c1[:, 0] = sx * w * .6; k = np.arange(24); j = np.roll(k, -1); parts.append((np.r_[c0, c1, [[sx * (w * .99 + .012), y - L / 2, rr]]], np.r_[np.c_[k, j, j + 24, k + 24], np.c_[k, j, np.full(24, 48), np.full(24, 48)]])); mats.append(np.full(48, 2)); b = np.c_[np.full(24, sx * (w * .99 + .02)), y - L / 2 + .2 * np.cos(a), rr + .2 * np.sin(a)]; parts.append((np.r_[b, [[sx * (w * .99 + .02), y - L / 2, rr]]], np.c_[k, j, np.full(24, 24), np.full(24, 24)])); mats.append(np.full(24, 3))
    h1, h2 = (.78, .98) if kind == 'van' else (.56, .70)
    for sx in (-1, 1): parts.append((np.array([(sx * w * .5, -L / 2 - .012, h1), (sx * w * .84, -L / 2 + .035, h1), (sx * w * .84, -L / 2 + .035, h2), (sx * w * .5, -L / 2 - .012, h2), (sx * w * .62, L / 2 + .012, h1 + .15), (sx * w * .88, L / 2 - .02, h1 + .15), (sx * w * .88, L / 2 - .02, h2 + .2), (sx * w * .62, L / 2 + .012, h2 + .2)]), np.array([[0, 1, 2, 3], [4, 5, 6, 7]]))); mats.append(np.array([4, 5]))
    v = []; f_ = []; k = 0
    for i, (a, b) in enumerate(parts): v.append(a); f_.append(b + (k if len(a) else k)); k += len(a)
    f_[1] = parts[1][1] + len(V); f_[2] = parts[2][1] + len(V); o = mesh(name, np.concatenate(v), np.concatenate(f_), paint, smooth_=False); [o.data.materials.append(x) for x in (glass, black, lights[0], lights[1], lights[2])]; o.data.polygons.foreach_set('material_index', np.concatenate(mats).astype(np.int32)); sm = np.zeros(len(o.data.polygons), bool); sm[:len(fs)] = True; o.data.polygons.foreach_set('use_smooth', sm); return o

CARS = [(kind, col, (1.17 + 2.67 * k), y, turn) for kind, col, k, y, turn in [      # all close to the bank or to the hedge, so that nothing is seen behind them
    ('van', (.60, .60, .58), 3, 18.2, 0), ('sedan', (.10, .13, .16), -4, 18.6, 1), ('van', (.045, .05, .055), -7, 18.2, 1), ('hatch', (.45, .43, .40), 6, 18.8, 0), ('hatch', (.28, .03, .025), -10, 18.8, 1), ('sedan', (.30, .32, .34), 8, 18.6, 1),
    ('van', (.55, .55, .54), 10, -17.0, 1), ('hatch', (.05, .08, .15), -8, -17.6, 0), ('sedan', (.42, .41, .38), -3, -17.4, 1), ('hatch', (.12, .12, .125), 4, -17.6, 0), ('sedan', (.02, .03, .05), -5, -17.4, 0), ('hatch', (.33, .34, .36), 7, -17.6, 1)]]
def build():
    import bpy, kit; kit.reset(); a, e = grid(1024); L = lin(sky(a, e)); L = np.where((e < 0)[..., None], np.array([.12, .11, .10]), L); world_pano(L.astype(f32), .62); sd = bdir(*SUN); lamp('SUN', (0, 0, 0), 5.0, (1, .66, .33), to=tuple(-sd), angle=rad(.9)); far = []
    gm = Mat('ground', .78, .3); f = gm.tex_xy(picture(D + 'g_far.png'), 90, ext='MIRROR'); ne = gm.tex_xy(picture(D + 'g_near.png'), 16); g = gm.n('NewGeometry'); sx = gm.n('SeparateXYZ'); gm.l(g.outputs['Position'], sx.inputs[0]); ab = [gm.n('Math', operation='ABSOLUTE') for _ in '12']; gm.l(sx.outputs[0], ab[0].inputs[0]); gm.l(sx.outputs[1], ab[1].inputs[0]); mx = gm.n('Math', operation='MAXIMUM'); gm.l(ab[0].outputs[0], mx.inputs[0]); gm.l(ab[1].outputs[0], mx.inputs[1]); mr = gm.n('MapRange'); mr.inputs[1].default_value = 7.3; mr.inputs[2].default_value = 7.8; gm.l(mx.outputs[0], mr.inputs[0]); m = gm.n('Mix', data_type='RGBA'); gm.l(mr.outputs[0], m.inputs[0]); gm.l(ne, m.inputs[6]); gm.l(f, m.inputs[7]); gm.base(m.outputs[2])
    mesh('ground', [(-130, -70, 0), (130, -70, 0), (130, FOOT, 0), (-130, FOOT, 0)], [[0, 1, 2, 3]], gm.m)
    # wall and bank as a picture on the plane Y = 30 (already lit: it is the photo)
    z = np.load(D + 'strip.npz'); c = lin(z['c'].astype(f32) / 255); H, Lx = c.shape[:2]; arr = np.zeros((H, Lx, 3), f32); arr[:] = c; bm = bpy.data.materials.new('strip'); bm.use_nodes = True; t = bm.node_tree; [t.nodes.remove(x) for x in list(t.nodes) if x.type == 'BSDF_PRINCIPLED']; o_ = t.nodes['Material Output']; ti = t.nodes.new('ShaderNodeTexImage'); ti.image = image(arr, 'strip'); ti.extension = 'EXTEND'; em = t.nodes.new('ShaderNodeEmission'); t.links.new(ti.outputs[0], em.inputs[0]); t.links.new(em.outputs[0], o_.inputs[0]); al = z['a'] > 128; topz = Z1 - al.argmax(0) / S; xe = np.arange(0, Lx, 14); V, Fq, U = [], [], []
    for a_ in xe:
        b_ = min(Lx, a_ + 14); q = topz[min(a_ + 7, Lx - 1)]; k = len(V); x0, x1 = a_ / S + X0, b_ / S + X0; V += [(x0, YW, Z0), (x1, YW, Z0), (x1, YW, q), (x0, YW, q)]; Fq.append((k, k + 1, k + 2, k + 3)); v1 = (q - Z0) / (Z1 - Z0); U += [(a_ / Lx, 0), (b_ / Lx, 0), (b_ / Lx, v1), (a_ / Lx, v1)]
    st = mesh('strip', V, Fq, bm, uv=U); st.visible_shadow = False
    # plants
    bark = Mat('bark', .9, .1, (.11, .085, .065)).m; aut = [leafmat('a0', [(.10, .035, .008), (.30, .115, .025), (.52, .25, .05)], .45), leafmat('a1', [(.14, .07, .012), (.40, .21, .04), (.60, .38, .09)], .45), leafmat('a2', [(.05, .05, .012), (.17, .13, .03), (.36, .24, .05)], .45)]
    T = [tree(f't{k}', bark, aut[k], 9., 20 + k, 15000, .10, .55, 4, .17, .32, 0, .75) for k in range(3)]; q = np.random.default_rng(3); up = [(x, 35.5 + q.random() * 5, 5.2 if x < -58 else 6.) for x in np.r_[np.arange(-118, -62, 7.), [-19, -12, -6, 0, 5, 10.5], np.arange(17, 118, 6.5)] + q.normal(size=len(np.r_[np.arange(-118, -62, 7.), [-19, -12, -6, 0, 5, 10.5], np.arange(17, 118, 6.5)])) * 1.3]
    street = [(x, -23.2 + .4 * q.normal(), 0.) for x in (-58, -49, -40, -31.5, -23, -15, -7.5, .5, 8, 18.5, 26, 34, 42.5, 51, 60)]; side = [(s * (36 + 3 * q.random()), y, 0.) for s in (-1, 1) for y in (-14, -5, 5, 14)]
    for k in range(3):
        p = np.array((up + street + side)[k::3]); s = np.where(p[:, 2] > 1, q.uniform(.8, 1.15, len(p)), q.uniform(.78, .98, len(p))); s = np.where((p[:, 2] > 1) & (p[:, 0] > -20) & (p[:, 0] < 12), 1.12, s); far.append(scatter(f'tt{k}', T[k], p, s, k))
    dry = leafmat('dry', [(.14, .075, .02), (.36, .21, .075), (.58, .40, .18)], .5); gr = leafmat('gr', [(.05, .055, .012), (.14, .13, .03), (.30, .22, .06)], .5)
    for k in range(3): n = 2200; x = q.uniform(-60, 3 if k < 2 else 60, n); far.append(scatter(f'fg{k}', clump(f'fc{k}', [dry, dry, gr][k], 60, .75, .2, .008, .7, k, .3), np.c_[x, FOOT - .1 + 1.6 * q.random(n) ** 1.5 * (x < 3), np.maximum(0, 0 * x)], q.uniform(.5, 1.2, n) * np.where(x > 3, .55, 1), k))
    n = 900; x = q.uniform(-64, 64, n); far.append(scatter('hedge', bush('hb', gr, .75, 2200, .05, 4, 8, 1.1), np.c_[x, -20.9 + .25 * q.normal(size=n), 0 * x], q.uniform(.7, 1.15, n) * (np.abs(x - 4) > 4.) + 1e-3, 5))
    # kerb, buildings, fence, lamps
    con = Mat('con', .85, .2, (.38, .36, .33)).m; steel = Mat('steel', .45, .5, (.22, .22, .22)).m; box('kerb', (-130, -21.9, 0), (130, -19.9, .14), con); box('street', (-130, -60, .0), (130, -24.6, .02), Mat('st', .85, .2, (.10, .10, .10)).m)
    for k, (x, w, h, dp, y, col) in enumerate([(-74, 34, 19, 14, -44, (.46, .33, .24)), (-37, 26, 16, 14, -46, (.55, .48, .38)), (-8, 24, 22, 14, -47, (.42, .27, .20)), (46, 30, 17, 14, -46, (.52, .45, .37)), (79, 28, 23, 14, -44, (.45, .31, .23)), (-108, 26, 13, 60, -10, (.5, .42, .33)), (112, 26, 14, 60, -10, (.5, .40, .31))]):
        m_ = Mat(f'fa{k}', .85, .25); nt = m_.n('TexImage', image=image(facade(max(w, dp), h, k + 1, col), f'f{k}'), extension='REPEAT'); uvn = m_.n('TexCoord'); m_.l(uvn.outputs['UV'], nt.inputs[0]); m_.base(nt.outputs[0]); fr = [(x - w / 2, y + dp / 2), (x + w / 2, y + dp / 2), (x + w / 2, y - dp / 2), (x - w / 2, y - dp / 2)]; V, Fq, U = [], [], []
        for i in range(4): p, q_ = fr[(i + 1) % 4], fr[i]; j = len(V); V += [(*p, 0), (*q_, 0), (*q_, h), (*p, h)]; Fq.append((j, j + 1, j + 2, j + 3)); r_ = math.dist(p, q_) / max(w, dp); U += [(0, 0), (r_, 0), (r_, 1), (0, 1)]
        j = len(V); V += [(*p, h) for p in fr]; Fq.append((j + 3, j + 2, j + 1, j)); U += [(0, 0), (.02, 0), (.02, .02), (0, .02)]; mesh(f'bld{k}', V, Fq, m_.m, uv=U); box('roofbits', (x - 3, y - 2, h), (x + 2, y + 2, h + 2.4), con)
    P_ = [tube([(x, -19.6, 0), (x, -19.6, 1.9)], [.025, .025], 6) for x in np.arange(-64, 65, 2.5) if abs(x - 4) > 3.8] + [tube([(a_, -19.6, h), (b_, -19.6, h)], [.018, .018], 5) for h in (.15, 1.0, 1.88) for a_, b_ in ((-64, .2), (7.8, 64))]; mesh('fence', *join(P_), steel)
    def pole(x, y, h, dx): pts = [(x, y, 0), (x, y, h - .5)] + [(x + dx * 1.4 * (1 - math.cos(t)), y, h - .5 + .5 * math.sin(t)) for t in np.linspace(.2, 1.57, 6)]; mesh('pole', *tube(pts, np.r_[.09, .06, np.full(6, .04)], 10), steel, smooth_=True); box('head', (-.35, -.13, 0), (.35, .13, .09), steel, 0, (x + dx * 1.7, y)).location.z = h
    pole(-23.5, 20.7, 8.5, 1); pole(22.5, 20.7, 8.5, -1); pole(-20.5, -20.8, 8.5, 1); pole(25, -20.8, 8.5, -1)
    # overhead line masts beyond the photo's own
    Ms = []; Ws = []; mx_ = [-112, -84, 12, 38, 64, 92, 116]
    for x in mx_:
        for dx in (-.22, .22): Ms.append(tube([(x + dx, 33, 4.5), (x + dx, 33, 14)], [.05, .05], 4))
        for z_ in np.arange(5, 14, .55): Ms.append(tube([(x - .22, 33, z_), (x + .22, 33, z_ + .5)], [.018, .018], 4))
        Ms += [tube([(x, 33, 12.2), (x, 37.5, 12.6)], [.05, .035], 5), tube([(x, 33, 13.6), (x, 37.5, 12.7)], [.02, .02], 4), tube([(x, 33, 10.8), (x, 37, 11.0)], [.035, .03], 5)]
    for a_, b_ in zip(mx_[2:-1], mx_[3:]):
        for y, z_, sg in ((37.4, 12.6, .9), (36.9, 11., .1), (33, 14, .8), (34, 9.3, .5)): t = np.linspace(0, 1, 9); Ws.append(tube(np.c_[a_ + (b_ - a_) * t, 0 * t + y, z_ - 4 * sg * t * (1 - t)], np.full(9, .017), 4))
    far.append(mesh('masts', *join(Ms), Mat('mast', .6, .4, (.16, .13, .10)).m)); mesh('wires', *join(Ws), Mat('wire', .5, .4, (.05, .045, .04)).m)
    # a few anonymous vehicles at the edges
    gl = Mat('glass', .06, .6, (.012, .014, .016)).m; bk = Mat('black', .7, .3, (.018, .018, .018)).m; li = [Mat('rim', .35, .6, (.42, .42, .43)).m, Mat('lampw', .15, .7, (.62, .62, .60)).m, Mat('lampr', .25, .6, (.35, .012, .01)).m]
    def paint(c, k): m_ = Mat(f'paint{k}', .3, .5, c); m_.b.inputs['Coat Weight'].default_value = 1; m_.b.inputs['Coat Roughness'].default_value = .04; return m_.m
    for k, (kind, col, x, y, turn) in enumerate(CARS):
        v = vehicle(f'car{k}', paint(col, k), gl, bk, li, kind); v.location = (x, y, 0); v.rotation_euler = (0, 0, math.pi * turn + .02 * math.sin(k * 7))
    return [st] + far

if 'strip' in sys.argv or not os.path.exists(D + 'strip.npz'): strip_picture()
if 'ground' in sys.argv or not os.path.exists(D + 'g_near.png'): ground_pictures()
if not COMP:
    import bpy; o = build(); shoot(D + 'render', W, SPP, None); bpy.ops.wm.read_factory_settings(use_empty=True)
R, _ = read_exr(D + 'render.exr'); assert R.shape[1] == W
al = np.clip(R[..., 3:], 0, 1); _, x, y = project(ph[:8, :8], A, E, YAW, F, CX, HY); wob = 26 * fbm(W // 2, W, W / 90, 5, 4); al = al * (1 - (x > -30) * (1 - smooth(792, 838, x + wob)) * (1 - smooth(30, 60, y)))[..., None].astype(f32)      # above the photo's own trees no second row of crowns
# wheels of the parked vehicles: rims darker, with spokes
S4 = 4; rim = np.zeros((W // 2, W), f32); k_ = W / 360
for kind, _, cx_, cy_, turn in CARS:
    L, w = dict(van=(5.4, .98), hatch=(4.0, .87), sedan=(4.5, .88))[kind]; s = -1 if turn else 1
    for v in (.82, L - .85):
        for sx in (-1, 1):
            px_, py_ = cx_ + sx * (w * .99 + .02), cy_ + s * (v - L / 2)
            if sx * -px_ < .3: continue      # this side looks away
            def at(rr, t): X_, Y_, Z_ = px_, py_ + rr * np.cos(t), .33 + rr * np.sin(t) - EYE; return np.stack([((deg(np.arctan2(-X_, -Y_)) + 180) % 360) * k_ - .5, (90 - deg(np.arctan2(Z_, np.hypot(X_, Y_)))) * k_ - .5], -1)
            cv2.fillPoly(rim, [np.round(at(.215, np.linspace(0, 6.283, 28)) * 16).astype(np.int32)], .62, cv2.LINE_AA, 4)
            for j in range(5): t = j * 1.2566 + v; cv2.fillPoly(rim, [np.round(at(np.array([.06, .18, .18, .06]), np.array([t - .25, t - .34, t + .34, t + .25])) * 16).astype(np.int32)], .9, cv2.LINE_AA, 4)
R[..., :3] *= (1 - rim[..., None]) ** 1.4
O = SKY * (1 - al) + srgb(np.clip(R[..., :3], 0, None) / np.maximum(al, 1e-3)) * al
v, x, y = project(ph, A, E, YAW, F, CX, HY); m, _, _ = project(np.repeat(photo_mask()[..., None], 3, 2), A, E, YAW, F, CX, HY, cv2.BORDER_CONSTANT); m = np.clip(m[..., 0], 0, 1) * smooth(0, 34, y) * (E > -3); O = mix(O, v, m)
O = polish(np.clip(O, 0, 1), .25, .005); save(D + f'pano_{W}.png', O); contact(O, D + 'look.jpg'); print('ok'); give()

# ---------- simple geometry for the projection: ground, sloping bank, wall, hedge, buildings
import bpy, kit; kit.reset(); xs = np.linspace(-40, 40, 17); g = terrain('g', xs, np.linspace(-22, FOOT, 12), lambda X, Y: 0 * X, smooth_=False)
def sec(name, pts, x0=-90, x1=90, n=46): X = np.linspace(x0, x1, n); v = [(x, y, z) for y, z in pts for x in X]; k = len(pts); i = np.arange(k * n).reshape(k, n); return mesh(name, v, np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4))
bank = sec('bank', [(FOOT, 0), (24, 1.7), (27, 3.4), (29.8, 4.7), (YW, 7.33)], -90, 3); bank2 = sec('bank2', [(FOOT, 0), (FOOT, 2.35), (24, 3.3), (29.8, 5.4), (YW, 7.5)], 3, 90)
def upright(a, b, h=13., n=14): p = np.linspace(a, b, n); return mesh('up', np.r_[np.c_[p, 0 * p[:, 0]], np.c_[p, 0 * p[:, 0] + h]], [[i, i + 1, i + n + 1, i + n] for i in range(n - 1)])      # street front and both sides as upright pictures
h = [upright((40, -22), (-40, -22)), upright((40, FOOT), (40, -22)), upright((-40, -22), (-40, FOOT))]
for kind, col, x, y, turn in CARS:      # the parked vehicles: body and cabin
    L, w, zb, zt = dict(van=(5.4, .98, 1.3, 2.32), hatch=(4.0, .88, .98, 1.5), sedan=(4.5, .88, .95, 1.43))[kind]; s = -1 if turn else 1; Y_ = lambda v: y + s * (v - L / 2); q0, q1 = (.15, 1.75) if kind == 'van' else (1.15, 1.95); e0, e1 = (L, L - .05) if kind != 'sedan' else (3.9, 3.2)
    ring = lambda ya, yb, wd, z: [(x - wd, min(Y_(ya), Y_(yb)), z), (x + wd, min(Y_(ya), Y_(yb)), z), (x + wd, max(Y_(ya), Y_(yb)), z), (x - wd, max(Y_(ya), Y_(yb)), z)]
    v = ring(0, L, w, 0) + ring(0, L, w, zb * .8) + ring(q0, e0, w * .97, zb) + ring(q1, e1, w * .84, zt); fq = [[a + k, a + (k + 1) % 4, a + 4 + (k + 1) % 4, a + 4 + k] for a in (0, 4, 8) for k in range(4)] + [[12, 13, 14, 15]]; h.append(mesh('veh', v, fq))
os.makedirs(kit.ROOT + 'static/places/carpark', exist_ok=True); kit.export_proxy([g, bank, bank2] + h, kit.ROOT + 'static/places/carpark/place.glb')
info = dict(id='carpark', name='Car park', eye=[0, 1.5, 0], far=130, gain=1.0, shadow=.8, sun=dict(dir=adir(*SUN), color=[1, .74, .44], intensity=2.6), lights=[dict(dir=adir(*SUN), size=2.4, color=[1, .78, .5], power=60), dict(dir=adir(*SUN), size=11, color=[1, .75, .45], power=1.8)], view=dict(pos=[4.5, .85, 5.2], target=[0, .62, 0]), start='light'); kit.finish('carpark', D + f'pano_{W}.png', info)
high_quality('carpark', O)
