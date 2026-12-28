"""EXR -> display picture: exposure, soft shoulder, contrast, white balance, grain"""
import cv2, numpy as np
def read(p):
    """BGR float32, top row first"""
    import OpenEXR
    c = OpenEXR.File(p).channels(); k = next(k for k in c if k.endswith('RGBA') or k.endswith('RGB')); return np.maximum(np.nan_to_num(c[k].pixels[..., :3].astype(np.float32)), 0)[..., ::-1].copy()
def grade(x, exp=1, wb=(1, 1, 1), shoulder=.7, gamma=1, sat=1, black=0, bloom=0, bloom_px=30):
    """wb in RGB order. Linear below shoulder, then rolls off to 1"""
    x = x * exp * np.array(wb[::-1], np.float32)
    if bloom:
        h = np.maximum(x - 1, 0); h = np.minimum(h, 12); W = x.shape[1]; k = int(bloom_px * W / 4096 * 4); q = cv2.copyMakeBorder(h, 0, 0, k, k, cv2.BORDER_WRAP); x = x + bloom * (.6 * cv2.GaussianBlur(q, (0, 0), bloom_px * W / 4096) + .4 * cv2.GaussianBlur(q, (0, 0), bloom_px * W / 4096 * 4))[:, k:-k]
    l = (x @ np.array([.07, .72, .21], np.float32))[..., None]; x = np.maximum(l + (x - l) * sat, 0); m = x.max(2, keepdims=True); s = shoulder; t = np.where(m > s, s + (1 - s) * (1 - np.exp(-(m - s) / (1 - s))), m); x = x * t / np.maximum(m, 1e-6); w = np.clip((m - 1.6) / 6, 0, 1); x = x * (1 - w) + w
    y = np.where(x <= .0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-8), 1 / 2.4) - .055); y = np.clip((y - black) / (1 - black), 0, 1) ** gamma; return y
def grain(y, a, seed=0):
    r = np.random.default_rng(seed); n = r.normal(0, a, y.shape[:2]).astype(np.float32); n = cv2.GaussianBlur(n, (0, 0), .7) * 1.6; return y + n[..., None] * (.35 + .65 * np.sqrt(np.clip(y.mean(2, keepdims=True), 0, 1)))
def out(p, y): cv2.imwrite(p, (np.clip(y, 0, 1) * 255 + .5).astype(np.uint8))
