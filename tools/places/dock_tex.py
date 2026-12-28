"""Textures of the loading dock, from dock.png (calibrated in work/places/dock/rect.py); fine asphalt grain from street.png"""
import sys, os, runpy; sys.path.insert(0, '/home/claude/e46/tools/places')
from texkit import *
import sky
W0 = '/home/claude/e46/work/places/dock/'; S0 = '/home/claude/e46/work/places/street/'; T = W0 + 'tex/'; os.makedirs(T, exist_ok=True)
for w in (W0, S0):
    if not os.path.exists(w + 'r_ground.png'): os.chdir(w); runpy.run_path('rect.py', run_name='__main__')
def poly(s, *ps):
    m = np.zeros(s, np.uint8); [cv2.fillPoly(m, [np.array(p, int)], 1) for p in ps]; return m > 0
def once(name, f):
    if not os.path.exists(T + name + '.png'): save(T + name + '.png', f())
    return load(T + name + '.png')
def grain_src():
    G = load(S0 + 'r_ground.png'); m = poly(G.shape[:2], [(130,640),(720,600),(740,900),(735,1240),(690,1440),(240,1470),(130,1230)]) & ~poly(G.shape[:2], [(580,980),(705,980),(705,1080),(580,1080)], [(640,1160),(730,1160),(730,1240),(640,1240)], [(425,1370),(495,1370),(495,1440),(425,1440)], [(345,705),(400,705),(400,760),(345,760)], [(325,575),(365,575),(365,620),(325,620)], [(570,650),(605,650),(605,690),(570,690)]); return G, m
def asphalt_fine(): G, m = grain_src(); return quilt(delight(G, m, 16, (.5, .5, .5)), m, 1800, 1800, P=84, O=28, seed=2, tol=.3)
def asphalt():
    """the dock's own ground: colour, patches and cracks from its photo, sharp grain from the other photo. 300 px/m, 12 m"""
    G = load(W0 + 'r_ground.png'); m = poly(G.shape[:2], [(400,500),(1290,480),(1130,800),(900,1080),(700,1060),(500,1000),(480,1120),(245,1110),(300,850)], [(200,1190),(420,1180),(385,1265),(530,1350),(660,1330),(610,1400),(190,1250)]); D = delight(G, m, 45, (.50, .51, .52)); q = quilt(D, m, 4800, 4800, P=150, O=50, seed=4, tol=.2)
    out = np.zeros((7200, 7200, 3), np.float32); f = load(T + 'asphalt_fine.png').mean(2); f = f / f.mean() - 1; q = (np.clip(q, 0, 1) * 255).astype(np.uint8); q = cv2.resize(cv2.GaussianBlur(q, (0, 0), 1.0), (7200, 7200), interpolation=cv2.INTER_CUBIC); f = np.vstack([np.hstack([f, f[:, ::-1]]), np.hstack([f[::-1], f[::-1, ::-1]])])
    for b in range(0, 7200, 600): out[b:b + 600] = q[b:b + 600].astype(np.float32) / 255 * (1 + f[np.arange(b, b + 600) % 3600][:, np.arange(7200) % 3600])[..., None]
    return out
def facade():
    F = load(W0 + 'r_fac.png'); k = 1.06; H, W = 1210, 6600; o = np.zeros((H, W, 3), np.float32)      # 110 px/m: 60 m x 11 m, row 0 = 11 m
    y = lambda m: int(round((11 - m) * 110)); src = F[545:858, 42:1352]; m = np.ones(src.shape[:2], bool); b = mblur(src, m, 60); s = src / b * src.mean((0, 1)); s = np.hstack([s, s[:, ::-1]]); s = np.tile(s, (1, 4, 1))[:, :W]; n = noise(400, W, 900, 3, 4)[..., None]
    lo = y(7.62); hi = lo + 313; o[lo:hi] = s * (.93 + .14 * n[:313]); u = s[8:300]; r = lo - 118; t = np.vstack([u[::1], u])[-r:]; o[:r] = t[:, ::-1] * (.93 + .14 * n[:r, ::-1])
    b0, b1 = 414, 545; P = {'W': (103, 206), 'P': (206, 306), 'V': (306, 412), 'B': (800, 896), 'X': (896, 998), 'Y': (998, 1098), 'Q': (1098, 1192), 'R': (1192, 1286)}; order = 'WPVBBQBBBXYQR'; x = 0; rng = np.random.default_rng(4); seq = 'BQRB' * 1 + 'BXYQRBWPVBBQ'
    full = 'BWPQBXBR' + 'QBVPBBYQR' * 2 + order + 'BBXYBQWPVBRBQXBBYQRBVPQBBXYQ' * 2
    for c in full:
        a, e = P[c]; p = F[b0:b1, a:e].copy(); mg = (p[..., 0] > .9) & (p[..., 1] < .3); p[mg] = np.median(p[12:20], axis=(0, 1))
        if c == 'P': p[14:112, 8:-14] = np.median(p[14:30, 8:-14], axis=(0, 1)) * (.98 + .04 * noise(98, p.shape[1] - 22, 30, 3)[..., None])          # someone's reflection
        p = p / p.mean((0, 1)) * np.array([.69, .70, .705], np.float32) * (1.06 if c in 'WV' else .97 if c in 'BX' else 1) * rng.uniform(.96, 1.04); w = min(p.shape[1], W - x)
        if w <= 0: break
        o[r:r + 131, x:x + w] = cv2.resize(p, (p.shape[1], 131))[:, :w]; x += w
    o[r - 7:r] = .22; o[r - 9:r - 7] = .8; o[:26] = np.array([.60, .60, .59]); o[26:30] = .2
    c = load('/home/claude/e46/work/places/garage/tex/concrete.png'); c = cv2.resize(c, None, fx=.44, fy=.44, interpolation=cv2.INTER_AREA); c = np.vstack([c, c[::-1]] * 5); c = np.hstack([c, c[:, ::-1]] * 4)[:H - hi, :W]; c = c * np.array([.93, .90, .88]) * (.8 + .3 * n[:H - hi]) if H - hi <= 400 else c * np.array([.93, .90, .88]) * (.8 + .3 * noise(H - hi, W, 500, 5, 5)[..., None]); o[hi:] = c
    for j in range(60, W, 368): o[hi:, j:j + 3] *= .45
    o[hi:hi + 5] *= .45; return o
def fill_front(n):
    I = load(W0 + f'r_{n}.png'); I = I[20:510, 22:421] if n == 'c1' else I[16:508, 24:444]; h, w = I.shape[:2]
    if n == 'c1':
        I[300:328, 218:278] = np.where((I[300:328, 218:278, :1] - I[300:328, 218:278, 2:]) > .05, np.median(I[300:328, 218:240], axis=(0, 1)), I[300:328, 218:278]); r = 385; a = I[r:, :118].copy(); I[r:, w - 118:] = a[:, ::-1]; mid = np.median(a[:, 60:80], axis=1, keepdims=True); I[r:, 118:w - 118] = mid * (.98 + .04 * noise(h - r, w - 236, 40, 1)[..., None])
        x = 60; I[h - 44:h - 22, 118:w - 118] = I[h - 44:h - 22, 118:w - 118]
    else:
        g = I[60:90, 290:345]; I[60:90, 290:345] = np.where((g[..., :1] - g[..., 2:]) > .05, np.median(g, axis=(0, 1)), g); r = 330; c = 150; a = I[r:, :c].copy(); I[r:, w - c:] = a[:, ::-1]; t = np.linspace(0, 1, w - 2 * c)[None, :, None]; I[r:, c:w - c] = np.median(a[:, -18:], axis=1, keepdims=True) * (.985 + .03 * noise(h - r, w - 2 * c, 50, 2)[..., None]); e = 18; q = np.linspace(0, 1, e)[:, None, None]; I[r - e:r, w - c:] = I[r - e:r, w - c:] * (1 - q) + a[:1, ::-1] * q
    return cv2.resize(I, (512, 610), interpolation=cv2.INTER_CUBIC)
def side():
    S = load(W0 + 'r_side1.png'); S = S[22:500, 104:962]; m = np.ones(S.shape[:2], bool); b = mblur(S, m, 160); S = S / b * np.array([.70, .74, .76]); a = np.hstack([S[:, ::-1], S]); return cv2.resize(a, (2048, 500), interpolation=cv2.INTER_CUBIC)
if __name__ == '__main__':
    for n, f in (('asphalt_fine', asphalt_fine), ('asphalt', asphalt), ('facade', facade), ('front1', lambda: fill_front('c1')), ('front2', lambda: fill_front('c2')), ('side', side)): once(n, f); print(n)
    F = load(W0 + 'r_fac.png'); s6 = F[876:931, 620:681]; bg = np.median(s6[4:12, 4:-4], axis=(0, 1)); save(T + 'sign6.png', cv2.resize(s6, (244, 220), interpolation=cv2.INTER_CUBIC))
    from PIL import Image, ImageDraw, ImageFont; import glob
    fn = [f for f in glob.glob('/usr/share/fonts/**/*.ttf', recursive=True) if 'LiberationSans-Bold.' in f or 'Arial_Bold' in f] or [f for f in glob.glob('/usr/share/fonts/**/*.ttf', recursive=True) if 'Bold' in f and 'Oblique' not in f and 'Italic' not in f]
    for k in (3, 4, 5, 7, 8, 9):
        i = Image.new('RGB', (244, 220), tuple(int(c * 255) for c in bg[::-1])); d = ImageDraw.Draw(i); ft = ImageFont.truetype(fn[0], 180); d.text((122, 112), str(k), font=ft, fill=(228, 230, 230), anchor='mm'); i = i.resize((244, 220)); a = np.asarray(i)[..., ::-1].astype(np.float32) / 255; save(T + f'sign{k}.png', a * (.9 + .2 * noise(220, 244, 60, k)[..., None]))
    # ground 24 x 24 m around the car at 300 px/m: x -12..12, z -12..12
    q = 300; L = 24; N = L * q; A = load(T + 'asphalt.png'); A8 = (np.clip(A, 0, 1) * 255).astype(np.uint8); del A; O = np.zeros((N, N, 3), np.uint8); h2 = N // 2; f = {k: noise(h2, h2, c / 2, s, o, p).astype(np.float16) for k, c, s, o, p in (('big', 1100, 1, 4, .5), ('rag', 90, 2, 6, .75), ('mid', 260, 3, 5, .6), ('oil', 200, 5, 4, .5))}; idx = lambda a, n: np.abs((a + n) % (2 * n) - n).clip(0, n - 1); rng = np.random.default_rng(8)
    lines = [('x', 3.95, -9.5, 8.2, .11, .74), ('x', 7.6, -12, 3.6, .12, .86), ('x', 11.2, -12, 12, .12, .7)] + [('z', x, -7.2, -3.6, .11, .72) for x in (-9.9, -5.7, -1.4, 4.45, 8.7)]; sp = [(rng.uniform(-11, 11), rng.uniform(-11, 11), rng.uniform(.03, .16)) for _ in range(46)]
    xs = -12 + (np.arange(N, dtype=np.float32) + .5)[None] / q
    for b in range(0, N, 300):
        e = b + 300; lo, hi = max(0, b // 2 - 2), min(h2, e // 2 + 2); g = {k: cv2.resize(v[lo:hi].astype(np.float32), (N, (hi - lo) * 2), interpolation=cv2.INTER_LINEAR)[b - 2 * lo:e - 2 * lo] for k, v in f.items()}; z = (-12 + (np.arange(b, e, dtype=np.float32) + .5) / q)[:, None]
        I = A8[b:e].astype(np.float32) / 255; lum = I.mean(2); I *= (.80 + .40 * g['big'] * (.7 + .6 * g['mid']))[..., None]
        for ax, c, a0, a1, w, keep in lines:
            u, v = (xs, z) if ax == 'x' else (z, xs); m = sstep(w / 2 + .004, w / 2 - .004, np.abs(v - c + .004 * (g['mid'] - .5))) * sstep(a0 - .005, a0 + .005, u) * sstep(a1 + .005, a1 - .005, u); wear = sstep(-.02, .10, keep - .55 + (g['rag'] - .5) * 1.0 + (lum / .5 - 1) * .55 + (g['mid'] - .5) * .5); I = mix(I, np.array([.80, .82, .83], np.float32) * (.85 + .3 * lum[..., None]), m * wear * .92)
        for cx, cz, r in sp:
            if abs(cz - z.mean()) < .8 + r: d2 = np.sqrt((xs - cx) ** 2 + ((z - cz) * 1.2) ** 2) / r + (g['rag'] - .5) * 1.4; I *= (1 - .32 * sstep(1.05, .75, d2))[..., None]
        O[b:e] = np.clip(I * 255 + .5, 0, 255)
    cv2.imwrite(T + 'ground.png', O); cv2.imwrite(T + 'v_ground.png', cv2.resize(O, (1200, 1200), interpolation=cv2.INTER_AREA))
    s = sky.overcast(3072, (.50, .55, .62), (.80, .77, .72), ((-.76, .62, .15), (1, .84, .66), .9, 20), .5, 3, 1., .25, (.42, .52, .68)); sky.save_exr(T + 'sky.exr', s); save(T + 'v_sky.png', np.clip(s[..., ::-1], 0, 1) ** (1 / 2.2))
