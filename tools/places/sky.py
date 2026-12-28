"""Overcast skies as linear equirectangular pictures (row 0 = zenith side), app azimuth: centre = +z, right = -x"""
import numpy as np, cv2
from texkit import noise, sstep
def overcast(W=3072, zenith=(.62, .66, .72), horizon=(.86, .86, .84), glow=None, contrast=.35, seed=1, scale=1., breaks=0, blue=(.25, .42, .75)):
    """RGB linear. glow: (dir app, colour, strength, width in degrees): light place in the clouds"""
    H = W // 2; el = (np.pi / 2 - (np.arange(H) + .5) / H * np.pi)[:, None]; az = ((np.arange(W) + .5) / W - .5)[None] * 2 * np.pi; d = np.stack([-np.sin(az) * np.cos(el), np.sin(el) * np.ones_like(az), np.cos(az) * np.cos(el)], -1)
    N = 2048; f = [noise(N, N, c * scale, seed + k, 7, .55) for k, c in enumerate((620, 260))]; up = np.maximum(d[..., 1], 0) + .16; u = (d[..., 0] / up * 170 + N / 2).astype(np.float32); v = (d[..., 2] / up * 230 + N / 2).astype(np.float32); s = lambda i: cv2.remap(i, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    n = .6 * s(f[0]) + .4 * s(f[1]); e = np.clip(d[..., 1:2], 0, 1); fade = sstep(.02, .30, e); c = np.array(horizon) * (1 - e ** .55) + np.array(zenith) * e ** .55; c = c * (1 + contrast * 2.2 * (n[..., None] - .5) * fade)
    if breaks: b = sstep(.60 - .1 * breaks, .72, s(f[1]))[..., None] * fade; c = c * (1 - b * .85) + np.array(blue) * b * .85
    if glow:
        g, col, st, wd = glow; g = np.array(g, float); g /= np.linalg.norm(g); a = np.degrees(np.arccos(np.clip(d @ g, -1, 1)))[..., None]; c = c + np.array(col) * st * (np.exp(-(a / wd) ** 2) + .3 * np.exp(-a / (wd * 2))) * (.55 + .9 * n[..., None])
    c[d[..., 1] < 0] = np.array(horizon) * .5; return c.astype(np.float32)
def save_exr(p, rgb):
    import OpenEXR; OpenEXR.File({'compression': OpenEXR.ZIP_COMPRESSION, 'type': OpenEXR.scanlineimage}, {'RGB': rgb.astype(np.float32)}).write(p)
