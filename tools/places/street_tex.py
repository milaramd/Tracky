"""Textures of the industrial street, from street.png (calibrated in work/places/street/rect.py)"""
import sys, os, runpy; sys.path.insert(0, '/home/claude/e46/tools/places')
from texkit import *
import sky
W0 = '/home/claude/e46/work/places/street/'; T = W0 + 'tex/'; os.makedirs(T, exist_ok=True)
if not os.path.exists(W0 + 'r_ground.png'): os.chdir(W0); runpy.run_path('rect.py', run_name='__main__')
def poly(s, *ps):
    m = np.zeros(s, np.uint8); [cv2.fillPoly(m, [np.array(p, int)], 1) for p in ps]; return m > 0
def once(name, f):
    if not os.path.exists(T + name + '.png'): save(T + name + '.png', f())
    return load(T + name + '.png')
def asphalt():
    G = load(W0 + 'r_ground.png'); s = G.shape[:2]; m = poly(s, [(130,280),(560,280),(720,420),(720,900),(735,1240),(690,1440),(240,1470),(130,1230)]) & ~poly(s, [(580,980),(705,980),(705,1080),(580,1080)], [(640,1160),(730,1160),(730,1240),(640,1240)], [(425,1370),(495,1370),(495,1440),(425,1440)], [(345,705),(400,705),(400,760),(345,760)], [(325,575),(365,575),(365,620),(325,620)], [(570,650),(605,650),(605,690),(570,690)], [(325,325),(465,325),(465,470),(325,470)])
    return quilt(delight(G, m, 30, (.445, .455, .462)), m, 7200, 4800, P=100, O=34, seed=2, tol=.25)
def wall():
    I = load(W0 + 'r_wallnear.png'); s = I.shape[:2]; m = poly(s, [(300,75),(1235,75),(1235,520),(900,540),(620,535),(480,560),(300,500)], [(1305,75),(1760,75),(1765,640),(1305,650)]); D = delight(I, m, 150, (.36, .325, .30)); return quilt(D, m, 640, 3600, P=130, O=44, seed=3, rowlock=60, tol=.2)
def louvre():
    I = load(W0 + 'r_wall.png'); a = I[414:606, 1130:1230]; b = I[414:606, 1010:1260]; return b
if __name__ == '__main__':
    A = once('asphalt', asphalt); once('wall', wall)
    G2 = load(W0 + 'r_ground2.png')      # pavement: 20 cm tiles in the photo, drawn again at 300 px/m with colours of the photo
    q = 300; n = 6 * q; pv = np.array([.50, .545, .57], np.float32) * (.86 + .28 * noise(n, n, 300, 4, 6, .65))[..., None] * (.93 + .14 * noise(n, n, 8, 5, 3))[..., None]; rng = np.random.default_rng(2); u, v = np.meshgrid((np.arange(n) + .5) / q, (np.arange(n) + .5) / q); tl = rng.normal(1, .055, (31, 31)); pv *= tl[(v / .2).astype(int), (u / .2).astype(int)][..., None]
    w = (noise(n, n, 40, 6, 4) - .5) * .003; g = lambda t, p, k: sstep(k, k * .35, np.abs(((t + w) + p / 2) % p - p / 2)); pv *= (1 - .55 * np.maximum(g(u, .2, .008), g(v, .2, .008)))[..., None] * (1 - .22 * np.maximum(g(u + .1, .2, .006), g(v + .1, .2, .006)))[..., None]; st = sstep(.40, .95, noise(n, n, 160, 7, 6, .65)); pv *= (1 - .30 * st)[..., None]; save(T + 'pavement.png', pv)
    k = G2[410:700, 252:312]; k = np.median(k, axis=(0, 1)); n2 = 1800; c = k[None, None] * 1.12 * (.85 + .3 * noise(300, n2, 200, 8, 6, .7))[..., None] * (.94 + .12 * noise(300, n2, 5, 9, 2))[..., None]; save(T + 'kerb.png', c); y = np.array([.16, .58, .72], np.float32); wear = sstep(.50, .62, noise(300, n2, 45, 10, 7, .8)); save(T + 'kerb_yellow.png', mix(y * (.8 + .4 * noise(300, n2, 90, 11, 5, .6))[..., None], c, wear * .9))
    # ground: x -3..13, z -12..12 at 300 px/m. The car stands at x = 0; kerb at x = -1.28, dashes at 1.1
    N, M = 24 * q, 16 * q; O = np.zeros((N, M, 3), np.uint8); h2, w2 = N // 2, M // 2; f = {k: noise(h2, w2, c / 2, s, o, p).astype(np.float16) for k, c, s, o, p in (('big', 1300, 1, 4, .5), ('rag', 80, 2, 6, .75), ('mid', 300, 3, 5, .6))}; idx = lambda a, n: np.abs(a % (2 * n) - n).clip(0, n - 1); A8 = (np.clip(A, 0, 1) * 255).astype(np.uint8); xs = (-3 + (np.arange(M, dtype=np.float32) + .5) / q)[None]
    sp = [(rng.uniform(-1, 6), rng.uniform(-11, 11), rng.uniform(.02, .07)) for _ in range(60)] + [(rng.uniform(-.8, 2.5), rng.uniform(-8, 9), rng.uniform(.08, .17)) for _ in range(16)]
    dash = [(1.10, z, 1.22, .115) for z in np.arange(-13.4, 14, 2.42)] + [(4.45, z, 1.9, .12) for z in np.arange(-13, 14, 4.6)] + [(7.7, -30, 60, .12)]
    for b in range(0, N, 300):
        e = b + 300; lo, hi = max(0, b // 2 - 2), min(h2, e // 2 + 2); g = {k: cv2.resize(v[lo:hi].astype(np.float32), (M, (hi - lo) * 2), interpolation=cv2.INTER_LINEAR)[b - 2 * lo:e - 2 * lo] for k, v in f.items()}; z = (-12 + (np.arange(b, e, dtype=np.float32) + .5) / q)[:, None]
        I = A8[b:e, :M].astype(np.float32) / 255; lum = I.mean(2) / .454; I *= (.80 + .40 * (.6 * g['big'] + .4 * g['mid']))[..., None]
        pvz = sstep(3.62, 3.50, z); gut = pvz * sstep(-.85, -1.25, xs + (g['rag'] - .5) * .25); I = mix(I, I * np.array([.86, .93, 1.0], np.float32) * .84, gut); I *= (1 - .55 * pvz * sstep(-1.17, -1.27, xs + (g['rag'] - .5) * .05))[..., None]
        lane = np.exp(-((xs - 2.0) / .5) ** 2) + np.exp(-((xs - 3.6) / .5) ** 2) + np.exp(-((xs - 5.3) / .5) ** 2) + np.exp(-((xs - 6.9) / .5) ** 2); I *= (1 + .06 * lane)[..., None]
        cr = np.abs(xs + .98 + .05 * np.sin(z * 2.1) + (g['rag'] - .5) * .22); I *= (1 - .6 * sstep(.007, .002, cr) * sstep(.38, .5, g['mid']))[..., None]
        yl = sstep(3.6, 3.65, z) * sstep(9.6, 9.5, z) * sstep(-.93, -.95, xs) * sstep(-1.75, -1.72, xs) * sstep(-.02, .08, g['rag'] - .44 + (lum - 1) * .3); I = mix(I, np.array([.18, .56, .68], np.float32) * (.7 + .3 * lum[..., None]), yl * .85)
        for cx, z0, L, wd in dash:
            m = sstep(wd / 2 + .004, wd / 2 - .004, np.abs(xs - cx + .006 * (g['mid'] - .5))) * sstep(z0 - .005, z0 + .005, z) * sstep(z0 + L + .005, z0 + L - .005, z)
            if m.max() > 0: I = mix(I, np.array([.80, .83, .84], np.float32) * (.8 + .22 * lum[..., None]), m * sstep(-.05, .12, .22 + (g['rag'] - .5) * .9 + (lum - 1) * 1.0) * .93)
        for cx, cz, r in sp:
            if abs(cz - z.mean()) < .6 + r: d2 = np.sqrt((xs - cx) ** 2 + ((z - cz) * 1.15) ** 2) / r + (g['rag'] - .5) * 1.3; I *= (1 - .27 * sstep(1.05, .6, d2))[..., None]
        O[b:e] = np.clip(I * 255 + .5, 0, 255)
    cv2.imwrite(T + 'ground.png', O); cv2.imwrite(T + 'v_ground.png', cv2.resize(O, None, fx=1 / 6, fy=1 / 6, interpolation=cv2.INTER_AREA))
    # grass, and two plain house fronts for the far background
    n = 1500; g = np.array([.055, .20, .13], np.float32) * (.5 + 1.0 * noise(n, n, 200, 21, 6, .7))[..., None] * (.6 + .8 * noise(n, n, 5, 22, 2))[..., None]; e = sstep(.58, .78, noise(n, n, 170, 23, 6, .7)); g = mix(g, np.array([.16, .24, .30], np.float32) * (.7 + .6 * noise(n, n, 6, 24, 2))[..., None], e * .8); save(T + 'grass.png', g * 1.7)
    def flats(col, name, bal, seed):
        r = np.random.default_rng(seed); ppm = 40; H, W = 18 * ppm, 30 * ppm; i = np.array(col, np.float32) * (.88 + .24 * noise(H, W, 200, seed, 5))[..., None] * (.95 + .1 * noise(H, W, 3, seed + 1, 2))[..., None]
        for fl in range(6):
            y1 = int((fl + 1) * 3 * ppm); i[y1 - 8:y1] *= 1.18
            for b in range(10):
                x = int((b * 3 + .8) * ppm); w, h = int(1.35 * ppm), int(1.4 * ppm); y = y1 - int(2.4 * ppm); i[y - 4:y + h + 4, x - 4:x + w + 4] = np.array([.66, .68, .69]); sh = r.uniform(0, 1); gl = np.array([.24, .22, .19]) * r.uniform(.6, 1.5); i[y:y + h, x:x + w] = gl; i[y:y + h, x + w // 2 - 1:x + w // 2 + 2] = .6; i[y:y + int(h * sh * .8), x:x + w] = np.array([.58, .62, .64]) * r.uniform(.7, 1.05); i[y + h + 4:y + h + 16, x - 4:x + w + 4] *= .72
                if bal and b % 3 == 1: i[y1 - int(1.05 * ppm):y1 - 6, x - 20:x + w + 20] = np.array(col) * 1.25; i[y1 - 6:y1 + 6, x - 20:x + w + 20] *= .55
        save(T + name + '.png', i)
    flats((.42, .48, .54), 'flats1', True, 5); flats((.60, .67, .70), 'flats2', False, 9)
    s = sky.overcast(3072, (.60, .62, .66), (.64, .655, .67), ((.55, .75, -.3), (1, .98, .95), .35, 32), .16, 9, 1.3, 0); sky.save_exr(T + 'sky.exr', s); save(T + 'v_sky.png', np.clip(s[..., ::-1], 0, 1) ** (1 / 2.2))
