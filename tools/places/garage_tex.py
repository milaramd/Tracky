"""Textures of the garage, all grown from the owner's photo (garage2.jpg) after calibrating its camera. Writes work/places/garage/tex/*.png"""
import sys, os; sys.path.insert(0, '/home/claude/e46/tools/places')
from texkit import *
W0 = '/home/claude/e46/work/places/garage/'; T = W0 + 'tex/'; os.makedirs(T, exist_ok=True)
if not os.path.exists(W0 + 'r_floor.png'): os.chdir(W0); exec(open(W0 + 'calib.py').read()); exec(open(W0 + 'rect.py').read())
def poly(s, *ps):
    m = np.zeros(s, np.uint8); [cv2.fillPoly(m, [np.array(p)], 1) for p in ps]; return m > 0
def once(name, f):
    if not os.path.exists(T + name + '.png'): save(T + name + '.png', f())
    return load(T + name + '.png')
F = load(W0 + 'r_floor.png'); fs = F.shape[:2]
def orange():
    o = poly(fs, [(600,1290),(560,1240),(640,1140),(715,1115),(740,1200),(850,1265),(875,1180),(845,1080),(1130,1050),(1150,1290),(765,1475)])
    o &= ~poly(fs, [(735,1385),(800,1350),(815,1460),(750,1475)], [(715,1225),(765,1225),(765,1285),(715,1285)], [(1080,1060),(1112,1060),(1112,1095),(1080,1095)])
    return quilt(delight(F, o, 22, (.22, .40, .62)), o, 3000, 3000, P=84, O=30, seed=1, tol=.25)
def cream():
    c = poly(fs, [(955,350),(1010,330),(1055,640),(1108,740),(1125,900),(1015,925),(1010,985),(958,985)], [(545,815),(640,790),(740,720),(795,650),(838,560),(838,920),(780,920)]) & ~poly(fs, [(675,870),(715,870),(715,915),(675,915)])
    return quilt(delight(F, c, 30, (.64, .71, .76)), c, 2400, 2400, P=72, O=26, seed=2, tol=.35)
def rubble():
    R = load(W0 + 'r_rubble.png'); s = R.shape[:2]; m = poly(s, [(75,318),(885,318),(885,440),(690,440),(480,438),(300,440),(180,470),(80,500)], [(1118,318),(1180,318),(1195,560),(1118,540)])
    g = np.dstack([R @ np.array([.45, .35, .2], np.float32)] * 3); return quilt(delight(g, m, 18, (.50, .46, .47)), m, 600, 3000, P=80, O=30, seed=3, tol=.25)
def concrete():
    A = load(W0 + 'r_beamF.png'); B = cv2.resize(load(W0 + 'r_beamL.png'), None, fx=.833, fy=.833, interpolation=cv2.INTER_AREA); o = []
    for i, r in ((A, (150, 64, 552, 274)), (B, (38, 56, 395, 234))):
        m = np.zeros(i.shape[:2], bool); m[r[1]:r[3], r[0]:r[2]] = True; o.append(cv2.resize(delight(i, m, 34, (.67, .70, .72))[r[1]:r[3], r[0]:r[2]], (r[2] - r[0], 210)))
    s = np.hstack([o[0], np.zeros((210, 8, 3), np.float32), o[1]]); m = np.ones(s.shape[:2], bool); m[:, o[0].shape[1]:o[0].shape[1] + 8] = False
    return quilt(s, m, 215, 3000, P=84, O=30, seed=4, rowlock=20, tol=.3)
def yellow():
    B = load(W0 + 'r_pLs.png'); s = B.shape[:2]; m = poly(s, [(15,262),(235,255),(235,560),(15,575)]); return quilt(delight(B, m, 30, (.10, .69, .87)), m, 1000, 1000, P=84, O=30, seed=5, tol=.3)
if __name__ == '__main__':
    OR, CR, RU, CO, YE = [once(n, f) for n, f in (('orange', orange), ('cream', cream), ('rubble', rubble), ('concrete', concrete), ('yellow', yellow))]
    # --- pillars, 400 px/m, .32 m wide, 3.3 m high (row 0 = top)
    P = load(W0 + 'r_pRf.png')[80:1400, 25:151]; save(T + 'pillar_photo.png', P)
    def pillar(wm, seed, arrow=None, ppm=400):
        h, w = int(3.3 * ppm), int(wm * ppm); y = 3.3 - (np.arange(h)[:, None] + .5) / ppm * np.ones((1, w)); x = (np.arange(w)[None] + .5) / w * np.ones((h, 1)); rng = np.random.default_rng(seed)
        ye = np.vstack([YE, YE[::-1]])[:h]; o = rng.integers(0, 1000 - w); ye = ye[:, o:o + w]
        c = cv2.resize(CO, None, fx=1.6, fy=1.6); o = rng.integers(0, c.shape[1] - w); c = np.vstack([c, c[::-1], c, c[::-1], c])[:h, o:o + w] * 1.08
        e = noise(h, w, 60, seed) * .02 - .01; i = mix(c, ye, sstep(-.004, .004, 2.31 + e * .6 - y) * sstep(-.004, .004, y - .17 - e))
        if arrow:
            u = x if arrow > 0 else 1 - x; yy = y + e * .3; a = (np.abs(yy - 1.085) < .33 * u + .0) & (np.abs(yy - 1.085) > .33 * (u - .47)); a = cv2.GaussianBlur((a & (np.abs(yy - 1.085) < .315)).astype(np.float32), (0, 0), 1.1); i = mix(i, c * 1.12, a * (.86 + .14 * (noise(h, w, 25, seed + 9) > .42)))
        d = sstep(.45, 1., noise(h, w, 140, seed + 3, 6, .65) + .35 * np.exp(-y / .35)); return i * (1 - .3 * d[..., None]) * (1 - .25 * np.exp(-y / .06))[..., None]
    for k in range(3): save(T + f'pillarA{k}.png', pillar(.34, 20 + k, 1)); save(T + f'pillarB{k}.png', pillar(.34, 30 + k, -1)); save(T + f'side{k}.png', pillar(1., 40 + k))
    # --- floor: x -12..14, z -8..13 at 300 px/m; row = z, column = x
    q = 300; X0, Z0, WX, WZ = -12, -8, 26, 21; H, W = WZ * q, WX * q
    h2, w2 = H // 2, W // 2; N = lambda c, sd, o, p=.5: noise(h2, w2, c / 2, sd, o, p)
    fld = dict(rag=(N(420, 50, 6, .62) - .5) * 2, rag2=(N(160, 51, 6, .7) - .5) * 2, big=N(900, 52, 3), wear=N(260, 53, 5, .6), gn=N(300, 54, 6, .6), rn=N(120, 56, 5, .6), dn=N(220, 55, 6, .7))
    d = np.zeros((H // 4, W // 4), np.float32); rng = np.random.default_rng(7)      # tyre marks
    for k in range(16):
        cx, cz, r = rng.uniform(-9, 9), rng.choice([-5.5, 9.5]) + rng.uniform(-1, 1), rng.uniform(4.2, 7.5)
        for dr in (0, 1.45): cv2.ellipse(d, (int((cx - X0) * q / 4), int((cz - Z0) * q / 4)), (int((r + dr) * q / 4),) * 2, 0, rng.uniform(0, 360), rng.uniform(0, 360), float(rng.uniform(.25, .6)), 12)
    for zz in (.6, 2.1, 3.4, 4.9): cv2.line(d, (0, int((zz - Z0) * q / 4)), (W // 4, int((zz + rng.uniform(-.3, .3) - Z0) * q / 4)), .45, 26)
    fld['tyre'] = cv2.resize(cv2.GaussianBlur(d, (0, 0), 5), (w2, h2)); fld = {k: v.astype(np.float16) for k, v in fld.items()}; OUT = np.zeros((H, W, 3), np.uint8); RO = np.zeros((h2, w2), np.uint8)
    st = delight(F, poly(fs, [(842,372),(948,372),(944,955),(842,950)]), 60, (.14, .67, .83))[374:952, 842:946]; st = cv2.resize(st, (int(.32 * q), int(1.86 * q)), interpolation=cv2.INTER_CUBIC)
    SM = np.zeros((H, W), np.uint8); ST = {}
    for k, (a, b) in enumerate([(2.1, -3.98), (-2.42, -3.98), (6.72, -3.98), (11.25, -3.98)] + [(a, 5.5) for a in (-11.5, -7.1, -2.45, 2.12, 6.72, 11.2)]):
        a, b = int((a - X0) * q), int((b - Z0) * q); hh, ww = st.shape[:2]; m = np.full((hh, ww), 255, np.uint8); m[:3] = m[-3:] = 128; m[:, :2] = m[:, -2:] = 128; SM[b:b + hh, a:a + ww] = m; OUT[b:b + hh, a:a + ww] = np.clip([st, st[:, ::-1], st[::-1, ::-1], st[::-1]][k % 4] * 255, 0, 255)
    xs = X0 + (np.arange(W, dtype=np.float32) + .5) / q; sm = lambda v: cv2.GaussianBlur(v[None].astype(np.float32), (0, 0), 90)[0][None]
    zc = sm(np.interp(xs, [-14, -3.2, -2.4, -1.2, .4, 1.5, 3, 7, 14.], [-5.0, -4.6, -4.1, -3.2, -2.45, -2.02, -1.75, -1.7, -1.9])); kf = sm(np.interp(xs, [-14, -3, 0, 4, 14.], [6.6, 6.5, 6.7, 6.5, 6.9])); bw = sm(np.interp(xs, [-14, -4, -1.5, 0, 2, 5, 14.], [2.6, 2.4, 1.6, .85, .42, .22, .5]))
    refl = lambda n, L: np.abs((n + L) % (2 * L) - L).clip(0, L - 1)
    for b in range(0, H, 300):
        e = b + 300; f = {}; lo, hi = max(0, b // 2 - 2), min(h2, e // 2 + 2)
        for k, v in fld.items(): f[k] = cv2.resize(v[lo:hi].astype(np.float32), (W, (hi - lo) * 2), interpolation=cv2.INTER_LINEAR)[b - lo * 2:e - lo * 2]
        z = (Z0 + (np.arange(b, e, dtype=np.float32) + .5) / q)[:, None]; T_ = lambda t: t[refl(np.arange(b, e), len(t))][:, refl(np.arange(W), t.shape[1])]
        rag, rag2, big, wear = f['rag'], f['rag2'], f['big'], f['wear']; O = T_(OR) * (.86 + .28 * big[..., None]); O *= (1 - .15 * sstep(.45, .95, wear))[..., None]
        grey = np.array([.215, .200, .190], np.float32) * (.75 + .5 * f['gn'])[..., None] * (.55 + .45 * O.mean(2) / .41)[..., None]
        back = zc - z; front = z - kf; cr = np.maximum(back, front)
        g = np.maximum(np.maximum(sstep(-.012, .012, back + bw + rag * .55 + rag2 * .12), sstep(-.012, .012, front + .3 + rag * .5 + rag2 * .1)), sstep(0, .02, rag * .6 + rag2 * .45 - .62))
        g *= 1 - sstep(0, .03, rag2 * .7 - rag * .3 - .52) * .95; I = mix(O, grey, g)
        c = sstep(-.004, .004, cr) * (1 - sstep(0, .02, rag2 * .8 - .50 - np.clip(cr, 0, 2) * .22)); I = mix(I, T_(CR) * (.84 + .3 * big[..., None]), c)
        s_ = SM[b:e].astype(np.float32) / 255 * (1 - sstep(.05, .12, rag2 * .8 - .42)); I = mix(I, OUT[b:e].astype(np.float32) / 255, s_)
        I *= (1 - .30 * np.clip(f['tyre'] * sstep(.35, .7, f['dn']), 0, 1))[..., None]; OUT[b:e] = np.clip(I * 255 + .5, 0, 255)
        r = .07 + .12 * wear + .16 * c + .10 * sstep(.5, .8, f['rn']); RO[b // 2:e // 2] = cv2.resize(r, (w2, 150), interpolation=cv2.INTER_AREA) * 255
    cv2.imwrite(T + 'floor.png', OUT); cv2.imwrite(T + 'floor_rough.png', RO); cv2.imwrite(T + 'v_floor.png', cv2.resize(OUT, None, fx=.2, fy=.2, interpolation=cv2.INTER_AREA))
    # curved light lines of the headlamps on the floor in front of the car, drawn like those in the photo: sharp on one side, fading on the other
    x0, z0, wx, wz = -2.2, 2.3, 5.6, 2.7; a, b = int((x0 - X0) * q), int((z0 - Z0) * q); fl = OUT[b:b + int(wz * q), a:a + int(wx * q)].astype(np.float32) / 255; h, w = fl.shape[:2]; u = (np.arange(w)[None] + .5) / q; v = (np.arange(h)[:, None] + .5) / q; L = np.zeros((h, w), np.float32)
    rng = np.random.default_rng(12)
    def curve(p, wd, line, amp, lo, hi):
        """p: control points (u, v); light falls off to larger v"""
        p = np.array(p); from scipy.interpolate import CubicSpline as CS; y = CS(p[:, 0], p[:, 1])(u[0])[None]; d = v - y; f = sstep(lo, lo + .7, u) * (1 - sstep(hi - .9, hi, u)); n = .7 + .6 * noise(h, w, 260, int(amp * 100), 3)
        return amp * f * n * (np.where(d > 0, np.exp(-d / wd) * .5, np.exp(-(d / .012) ** 2) * .5) + line * np.exp(-(d / .011) ** 2))
    L += curve([(0, 1.35), (.8, .75), (1.6, .62), (2.4, .95), (3.4, 1.02), (4.6, .80), (5.6, .7)], .16, .55, .50, .1, 5.2)
    L += curve([(0, .55), (.7, .62), (1.5, 1.02), (2.3, 1.12), (3.2, .72), (4.2, .55), (5.6, .62)], .10, .45, .34, 0, 4.9)
    L += curve([(0, 1.9), (1.0, 1.35), (2.0, 1.12), (3.0, 1.45), (4.2, 1.62), (5.6, 1.4)], .26, .25, .30, .3, 5.4)
    for cu in (1.55, 2.9): L += .42 * np.exp(-((u - cu - .10 * (v - 1.2)) / .26) ** 2) * sstep(.55, 1.1, v) * np.exp(-np.maximum(v - 1.1, 0) / .75)      # the lamps mirrored in the paint
    edge = sstep(0, .3, v) * (1 - sstep(wz - .5, wz, v)); st_ = .8 + .4 * noise(h, w, 9, 77, 3); t = (fl / .5) ** 1.2; g = L * edge * st_
    save(T + 'swirl.png', np.clip(g[..., None] * (.7 + .3 * t.mean(2, keepdims=True) / t.mean()) * np.array([.60, .82, 1.], np.float32), 0, 1))
