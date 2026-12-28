"""Textures for the cement works, cut out of the owner's photo. up() gives the photo as if the camera had stood level (x = right, z = up, in units of the distance)."""
import sys; sys.path.insert(0, '/home/claude/e46/tools/places')
import cv2, numpy as np, os, math, importlib.util
P = '/home/claude/e46/work/places/'; O = P + 'cement/tex/'; os.makedirs(O, exist_ok=True); b = cv2.imread(P + 'photos/cement.png'); H, W = b.shape[:2]; F, PI = 712, math.radians(25.5); rng = np.random.default_rng(3)
src = open(os.path.dirname(os.path.abspath(__file__)) + '/river_tex.py').read(); exec(src[src.index('def seam'):src.index('def save')])      # quilt() and crisp()
def save(n, i): cv2.imwrite(O + n + '.png', i)
def up(X, Z, img=b):
    X, Z = np.broadcast_arrays(np.asarray(X, float), np.asarray(Z, float)); c, s = math.cos(PI), math.sin(PI); y = -c * Z + s; z = s * Z + c; return cv2.remap(img, (F * X / z + W / 2).astype(np.float32), (F * y / z + H / 2).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
def patch(x0, x1, z0, z1, w, h): return up(np.linspace(x0, x1, w)[None], np.linspace(z1, z0, h)[:, None])
def quad(q, w, h):
    """q: four corners in (x, z), top left, top right, bottom right, bottom left; seen in perspective"""
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(q)); X, Y = np.meshgrid(np.arange(w) + .5, np.arange(h) + .5); p = np.stack([X, Y, np.ones_like(X)], -1) @ M.T; return up(p[..., 0] / p[..., 2], p[..., 1] / p[..., 2])
if __name__ == '__main__':
    # ---- the works as one cut-out: x -.94 .. .42, z .06 .. 1.32
    X0, X1, Z0, Z1 = -.94, .42, .06, 1.32; w, h = 1900, int(1900 * (Z1 - Z0) / (X1 - X0)); i = patch(X0, X1, Z0, Z1, w, h).astype(np.float32); X, Z = np.meshgrid(np.linspace(X0, X1, w), np.linspace(Z1, Z0, h))
    j = cv2.GaussianBlur(i, (0, 0), 1.0); d = j[..., 0] - j[..., 2]; a = 1 - np.clip((d - 26) / 24, 0, 1); sky = np.stack([np.interp(np.arange(h), np.arange(0, h, 20), [np.median(i[y, d[y] > 45, k]) if (d[y] > 45).sum() > 20 else np.nan for y in range(0, h, 20)]) for k in range(3)], 1); 
    for k in range(3): v = sky[:, k]; ok = ~np.isnan(v); sky[:, k] = np.interp(np.arange(h), np.flatnonzero(ok), v[ok])
    f = np.where((a > .05)[..., None], (i - (1 - a[..., None]) * sky[:, None]) / np.maximum(a[..., None], .25), i); f = np.clip(f, 0, 255)
    top = np.interp(X, [.24, .42], [.305, .42]); a[(X > .255) & (Z < top)] = 0; a[(X > .30) & (Z > .5)] = 0; a[(X < -.44) & (Z < np.interp(X, [-.95, -.58, -.535, -.44], [.55, .18, .135, .13]) + .014)] = 0      # conveyors and the fence on the left become real geometry
    a[(X < -.63) & (X > -.695) & (Z > .37)] *= (a[(X < -.63) & (X > -.695) & (Z > .37)] > .8);
    cut = np.interp(X[0], [-.95, -.58, -.535, -.44], [.55, .18, .135, .13]) + .016      # what the fence hid: the tower and the hill go on downwards
    for q in np.flatnonzero(X[0] < -.44):
        r0 = int(np.searchsorted(-Z[:, q], -cut[q])); y = np.arange(r0, h); 
        if r0 < h: k = (y - r0) % 160; k = np.where(k < 80, k, 159 - k); f[y, q] = f[np.maximum(r0 - 3 - k, 0), q] * np.interp(y - r0, [0, 300], [.97, .6])[:, None]; a[y, q] = 1
    qs = np.flatnonzero(X[0] < -.744); wl = int(np.searchsorted(X[0], -.738)); wd = int(np.searchsorted(X[0], -.700)) - wl; rc = int(np.searchsorted(-Z[:, wl + wd - 1], -cut[wl + wd - 1])) - 4      # plain wall below the machinery instead of its mirror image
    for q in qs:
        r0 = int(np.searchsorted(-Z[:, q], -cut[q])); t = (q - qs[0]) % (2 * wd); t = t if t < wd else 2 * wd - 1 - t; n_ = h - r0; src = np.clip(rc - np.abs((np.arange(n_) % 220) - 110), 0, h - 1); f[r0:, q] = f[src, wl + t] * np.interp(np.arange(n_), [0, 14, 400], [.45, .84, .6])[:, None]
    a[Z < .132] = 0; f = f + .5 * (f - cv2.GaussianBlur(f, (0, 0), 1.6)); save('plant', np.dstack([np.clip(f, 0, 255), a * 255]).astype(np.uint8))
    # ---- walls
    R = lambda q, w_, h_: cv2.warpPerspective(b, cv2.getPerspectiveTransform(np.float32(q), np.float32([[0, 0], [w_, 0], [w_, h_], [0, h_]])), (w_, h_), flags=cv2.INTER_CUBIC)
    save('wall', crisp(R([(333, 1024), (711, 1038), (717, 1149), (333, 1163)], 1020, 312), 2, .6, 4)); save('wall2', crisp(R([(719, 1089), (985, 1096), (985, 1147), (719, 1149)], 840, 156), 2, .6, 4))
    fe = quad([(-.715, .305), (-.60, .19), (-.60, .0), (-.715, -.022)], 330, 200); save('fence', crisp(quilt([fe[4:-4]], 3000, (120, 280), 40, False), 2, .6, 4)); lo = R([(722, 1092), (850, 1094), (850, 1148), (722, 1150)], 330, 110); lo2 = R([(488, 1097), (556, 1097), (556, 1146), (488, 1147)], 180, 110); save('low', crisp(quilt([lo, lo2], 3000, (90, 170), 50, False), 2, .6, 4))
    yw = R([(480, 1062), (711, 1064), (715, 1146), (480, 1151)], 620, 230); pl = yw[:92]; save('yellow', crisp(quilt([pl[:, 60:600]], 4000, (120, 320), 50), 2, .6, 4))
    cv_ = quad([(.44, .378), (.85, .515), (.85, .345), (.44, .243)], 760, 150); save('conv', crisp(quilt([cv_[6:-6]], 3000, (180, 420), 50, False), 2, .6, 4))
    gs = quad([(.05, .245), (.205, .275), (.205, .17), (.05, .20)], 300, 90); save('green', crisp(quilt([gs], 1200, (100, 220), 40), 2, .5, 4))
    # ---- silos, unrolled: half a turn each
    t = np.linspace(-1.35, 1.35, 700)[None]
    cs = up(-.385 +   .137 * np.sin(t), np.linspace(.99, .345, 1100)[:, None]); save('silo', np.hstack([crisp(cs, 1, .6, 3), crisp(cs, 1, .6, 3)[:, ::-1]])); bs = up(.122 + .077 * np.sin(t), np.linspace(.665, .345, 700)[:, None]); save('silob', np.hstack([crisp(bs, 1, .6, 3), crisp(bs, 1, .6, 3)[:, ::-1]])); gr = up(-.06 + .042 * np.sin(t), np.linspace(.55, .285, 700)[:, None]); save('silog', np.hstack([crisp(gr, 1, .5, 3), crisp(gr, 1, .5, 3)[:, ::-1]]))
    # ---- scrub with alpha
    s1 = b[1050:1185, 1010:1189]; s1 = cv2.resize(s1, None, fx=1.6, fy=1.6, interpolation=cv2.INTER_CUBIC); save('scrub', crisp(quilt([s1], 4000, (100, 250), 60), 2, .6, 4))
    pv = quad([(-.62, -.10), (-.40, -.075), (-.27, -.33), (-.60, -.33)], 400, 700); save('pave', pv)
    for y in range(40, 1000, 120): print(y, [tuple(int(v) for v in np.median(b[y - 5:y + 5, x - 8:x + 8].reshape(-1, 3), 0)[::-1]) for x in (60, 300, 600, 900, 1150)])
    print('asphalt', [np.median(b[y:y + 20, x:x + 20].reshape(-1, 3), 0)[::-1] for x, y in ((700, 1200), (700, 1350), (900, 1500), (300, 1250))])
