"""Texture helpers: remove baked light, image quilting, noise, ragged masks. Images are float32 BGR 0..1."""
import numpy as np, cv2
def load(p): return cv2.imread(p).astype(np.float32) / 255
def save(p, i): cv2.imwrite(p, (np.clip(i, 0, 1) * 255 + .5).astype(np.uint8))
def mblur(i, m, s):
    m = m.astype(np.float32); a = cv2.GaussianBlur(i * (m[..., None] if i.ndim == 3 else m), (0, 0), s); b = cv2.GaussianBlur(m, (0, 0), s) + 1e-4
    return a / (b[..., None] if i.ndim == 3 else b)
def delight(i, m, s, target=None, color=True):
    """divide by the blurred picture (per channel: also removes coloured light) and set the mean colour to target (BGR 0..1)"""
    b = mblur(i, m, s) if color else mblur(i.mean(2), m, s)[..., None]
    o = i / np.maximum(b, .02)
    if target is not None: o = o * np.array(target, np.float32)
    return o
def quilt(src, mask, H, W, P=128, O=32, seed=0, rowlock=None, tol=.12, tries=None, sc=4):
    """Efros/Freeman quilting. mask: usable source pixels. rowlock: max. vertical distance (px) between source and target row (for layered textures)."""
    rng = np.random.default_rng(seed); sh, sw = src.shape[:2]; out = np.zeros((H + P, W + P, 3), np.float32); S = P - O
    bad = cv2.boxFilter((~mask).astype(np.float32), -1, (P, P), normalize=False, anchor=(0, 0), borderType=cv2.BORDER_CONSTANT)[:sh - P + 1, :sw - P + 1] > .5
    ok = ~bad; assert ok.any(), 'no usable patch'
    ss = cv2.resize(src, None, fx=1 / sc, fy=1 / sc, interpolation=cv2.INTER_AREA); used = np.zeros(ok.shape, np.float32)
    ko = ok[::sc, ::sc]
    for y in range(0, H, S):
        for x in range(0, W, S):
            dst = out[y:y + P, x:x + P]; m = np.zeros((P, P), np.float32)
            if x: m[:, :O] = 1
            if y: m[:O] = 1
            valid = ko.copy()
            if rowlock is not None:
                r = np.arange(ko.shape[0]) * sc; k = np.abs(r - min(y, sh - P)) <= rowlock; valid &= k[:, None]
                if not valid.any(): valid = ko.copy()
            pen = used[::sc, ::sc][:ko.shape[0], :ko.shape[1]]
            if x or y:
                t = cv2.resize(dst, (P // sc, P // sc), interpolation=cv2.INTER_AREA); mm = cv2.resize(m, (P // sc, P // sc), interpolation=cv2.INTER_AREA)
                e = cv2.matchTemplate(ss, t, cv2.TM_SQDIFF, mask=np.dstack([mm] * 3)); h2, w2 = min(e.shape[0], ko.shape[0]), min(e.shape[1], ko.shape[1])
                e = np.maximum(e[:h2, :w2], 0); v = valid[:h2, :w2]; e = np.where(v, e, np.inf); mn = e[v].min(); c = np.argwhere(e <= mn * (1 + tol) + 1e-6 + pen[:h2, :w2] * 0)
                q = e + pen[:h2, :w2] * (np.median(e[v]) * .35 + 1e-6); q = np.where(v, q, np.inf); mn = q[v].min(); c = np.argwhere(q <= mn * (1 + tol) + 1e-6)
            else: c = np.argwhere(valid)
            cy, cx = c[rng.integers(len(c))] * sc; cy = min(cy, sh - P); cx = min(cx, sw - P)
            used[max(0, cy - P // 3):cy + P // 3, max(0, cx - P // 3):cx + P // 3] += 1
            p = src[cy:cy + P, cx:cx + P]; a = np.ones((P, P), np.float32)
            err = ((p - dst) ** 2).sum(2)
            if x: a *= _cut(err[:, :O], P, O)
            if y: a *= _cut(err[:O].T, P, O).T
            a = cv2.GaussianBlur(a, (0, 0), 1.2) if (x or y) else a
            a = a[..., None] if (x or y) else np.ones((P, P, 1), np.float32); e0 = (dst.sum(2) == 0)[..., None]; out[y:y + P, x:x + P] = np.where(e0, p, p * a + dst * (1 - a))
    return out[:H, :W]
def _cut(e, P, O):
    c = e.copy()
    for i in range(1, P):
        b = c[i - 1]; c[i] += np.minimum(b, np.minimum(np.r_[np.inf, b[:-1]], np.r_[b[1:], np.inf]))
    a = np.ones((P, P), np.float32); j = int(np.argmin(c[-1]))
    for i in range(P - 1, -1, -1):
        a[i, :j] = 0
        if i: lo = max(0, j - 1); j = lo + int(np.argmin(c[i - 1, lo:j + 2]))
    return a
def noise(H, W, cell, seed=0, octaves=4, pers=.5):
    """smooth noise 0..1 (mean .5), cell in px"""
    rng = np.random.default_rng(seed); o = np.zeros((H, W), np.float32); amp = 1; tot = 0
    for k in range(octaves):
        c = max(2., cell / 2 ** k); g = rng.normal(size=(int(H / c) + 5, int(W / c) + 5)).astype(np.float32)
        n = cv2.resize(g, None, fx=c, fy=c, interpolation=cv2.INTER_CUBIC); oy, ox = rng.integers(0, int(c) + 1, 2); o += amp * n[oy:oy + H, ox:ox + W]; tot += amp ** 2; amp *= pers
    return np.clip(.5 + o / np.sqrt(tot) * .22, 0, 1)
def sstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, m): m = m[..., None] if m.ndim == 2 else m; return a * (1 - m) + b * m
def inpaint(i, m, r=5):
    """small holes"""
    return cv2.inpaint((np.clip(i, 0, 1) * 255).astype(np.uint8), m.astype(np.uint8) * 255, r, cv2.INPAINT_TELEA).astype(np.float32) / 255
