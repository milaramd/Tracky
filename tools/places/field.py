"""Sunset field. python3 field.py [width] [samples] [comp] [ground]"""
import sys; sys.path.insert(0, '/home/claude/e46/tools/places')
from open_air import *
W = int(sys.argv[1]) if len(sys.argv) > 1 else 1024; SPP = int(sys.argv[2]) if len(sys.argv) > 2 else 24; COMP = 'comp' in sys.argv
if not COMP or 'ground' in sys.argv: take()      # one turn in the queue for textures, scene, render and composite
D = P + 'field/'; os.makedirs(D, exist_ok=True); ph = load(P + 'photos/field.png'); YAW, F, CX, HY = 138., 1160., 594., 1163.; SUN = (YAW + deg(math.atan((690 - 594) / F)), deg(math.atan((HY - 1050) / F)))
A, E = grid(W); HALF = deg(math.atan(594 / F)); f32 = np.float32
# lens flare spots out of the sky
m = np.zeros(ph.shape[:2], np.uint8); cv2.circle(m, (501, 572), 13, 255, -1); cv2.circle(m, (487, 577), 12, 255, -1); ph = cv2.inpaint((ph * 255).astype(np.uint8), m, 7, cv2.INPAINT_TELEA).astype(f32) / 255

x_, y_ = np.meshgrid(np.arange(1189, dtype=f32), np.arange(1583, dtype=f32)); ph = cv2.remap(ph, x_, y_ + 6.5 * (1 - smooth(0, 520, x_)).astype(f32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); del x_, y_      # level horizon

# ---------- sky: photo + its clear-sky colours continued around + its clouds laid elsewhere
def column(x0, x1):      # clear-sky profile at one side of the photo, clouds ignored
    ys = np.arange(1150, -1, -10); c = np.array([np.percentile(ph[max(0, y - 6):y + 6, x0:x1].reshape(-1, 3), 45, 0) for y in ys]); i = np.linspace(0, len(ys) - 1, 9).astype(int); return deg(np.arctan((HY - ys) / F * math.cos(rad(HALF * .9)))), c
def clear(A, E):
    out = []
    for x0, x1 in ((0, 130), (930, 1060)):
        el, c = column(x0, x1); w = np.exp(-.5 * (np.arange(-14, 15) / 6.) ** 2); w /= w.sum(); c = np.stack([np.convolve(np.pad(c[:, k], 14, 'edge'), w, 'valid') for k in range(3)], 1); el = np.r_[-90, el, 58, 90]; c = np.vstack([c[:1], c, [[.145, .255, .40], [.115, .205, .335]]]); out.append(np.stack([np.interp(E, el, c[:, k]) for k in range(3)], -1).astype(f32))
    n = np.array([[-90, .74, .70, .70], [0, .74, .70, .70], [4, .70, .71, .76], [9, .58, .67, .79], [18, .42, .57, .76], [30, .285, .45, .67], [45, .20, .345, .53], [65, .14, .255, .41], [90, .115, .205, .335]]); anti = np.stack([np.interp(E, n[:, 0], n[:, k]) for k in (1, 2, 3)], -1).astype(f32)
    d = diff(A, YAW); o = mix(out[0], out[1], smooth(-30, 30, d) * (np.abs(d) < 90) + (d >= 90)); return mix(o, anti, smooth(22, 120, np.abs(diff(A, SUN[0]))))
def background():
    """smooth sky of the photo without its clouds"""
    s = cv2.resize(ph[:1140], (149, 143), interpolation=cv2.INTER_AREA).reshape(-1, 3); y, x = np.mgrid[0:143, 0:149]; x = (x.ravel() + .5) * 8; y = (y.ravel() + .5) * 8
    def feat(x, y): u, v = (x - 594) / 594, y / 1140; r = np.hypot(x - 690, y - 1050); g = [np.exp(-r / s_) for s_ in (45, 130, 330)]; p = [u ** i * v ** j for i in range(3) for j in range(6 - i)]; return np.stack(p + g + [u * g[2], v * g[2]], 1)
    M = feat(x, y); wt = np.ones(len(x)); 
    for _ in range(25): c = np.linalg.lstsq(M * wt[:, None], s * wt[:, None], rcond=None)[0]; e = (s - M @ c); q = e @ np.array([.5, .3, .2]); wt = np.where(q > 0, 1 / (1 + (q / .018) ** 2), 1 / (1 + (q / .035) ** 2)) ** .5
    X, Y = np.meshgrid(np.arange(0, 1189, 4), np.arange(0, 1140, 4)); return cv2.resize((feat(X.ravel(), Y.ravel()) @ c).reshape(X.shape + (3,)).astype(f32), (1189, 1140), interpolation=cv2.INTER_LINEAR)
def sky(A, E, sun=True):
    BG = background(); o = clear(A, E); C = ph[:1140] - BG; r = np.hypot(np.arange(1189)[None] - 690, np.arange(1140)[:, None] - 1050); C = C * smooth(150, 330, r)[..., None] * smooth(0, 90, np.arange(1140)[::-1])[:, None, None]; C = np.where(np.abs(C) < .012, 0, C - np.sign(C) * .012).astype(f32)
    d = diff(A, YAW); half = HALF
    def put(o, x, y, k, fade=1.):      # clouds of the photo at photo position x, y
        v = cv2.remap(C, x.astype(f32), y.astype(f32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT); e = np.clip(np.minimum(x, 1188 - x) / 40, 0, 1) * np.clip(y / 80, 0, 1) * fade; return o + v * (e * k)[..., None]
    t = np.tan(rad(np.clip(E, -20, 70))) * F
    q_ = smooth(860, 1060, np.arange(1189))[None] * (1 - smooth(430, 540, np.arange(1140)))[:, None]; ph[:1140] = mix(ph[:1140], BG, q_)      # dark halo the phone drew around the big cloud
    ys = np.arange(1130, -1, -10); el = deg(np.arctan((HY - ys) / F * math.cos(rad(half))))      # the clear sky joins the photo's edge colours and leaves them slowly
    for s_, x_ in ((-1, 40), (1, 1149)):
        k_ = BG[ys, x_] - clear(np.full((1, len(ys)), YAW + s_ * half, f32), el[None].astype(f32))[0]; k_ *= (1 - smooth(30, 41, el))[:, None]; o = o + np.stack([np.interp(E, el, k_[:, j]) for j in range(3)], -1).astype(f32) * (np.where(s_ * d > 0, 1, 0) * (1 - smooth(half, half + 48, s_ * d)))[..., None]
    for side in (1, -1):               # the clouds at the photo's edges go on
        q = side * d - half; x = rad(np.maximum(q, 0)) * F * 1.2 / (3.4 if side > 0 else 1.7); w = 9 * np.sin(x / 80.) if side > 0 else 24 * np.sin(x / 70.) + 12 * np.sin(x / 31 + 1); x_ = 1188 - x if side > 0 else x; v = cv2.remap(C, x_.astype(f32), (HY - t / math.cos(rad(half)) * (1 + .0006 * x) + w * np.clip(x / 60, 0, 1)).astype(f32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT); o = o + v * ((q > -6) * smooth(-6, 0, q) * (1 - smooth(230, 330, x)))[..., None]
    for a, fx, fy, flip, x0, x1, k in [(226, 900, 900, 1, 480, 330, .8), (272, 520, 760, 0, 480, 330, .6), (345, 700, 1250, 1, 250, 0, .75), (30, 560, 1130, 0, 330, 0, .75), (76, 700, 900, 1, 480, 330, .8)]:
        x = rad(diff(A, a)) * fx * (-1 if flip else 1) + x0; o = put(o, np.where(np.abs(diff(A, a)) < 60, x, -99), HY + 14 - t / F * fy, k, (1 - smooth(540, 640, x)) * (smooth(x1, x1 + 90, x) if x1 else 1))
    x, y, ok = photo_uv(A, E, YAW, F, CX, HY); v, _, _ = project(ph, A, E, YAW, F, CX, HY); e = smooth(0, 150 + 200 * (1 - smooth(420, 640, y)), np.minimum(x, 1188 - x)) * smooth(0, 380, y); o = mix(np.clip(o, 0, 1), v, e * ok)
    return o if sun else o
SKY = sky(A, E)

# ---------- ground pictures
def ground_pictures():
    far = None
    for name, size, n in (('far', 90, 4096), ('near', 16, 4096)):
        img = asphalt(size, n, 21 if far is None else 22, .145, (1, .93, .84), macro=None if far is None else (far, 90), grit=.38); px = size / n; c = Canvas(img, size); F_ = lambda f: full(f, size, n); N = lambda s, k: fbm(n, n, s / px, k, 5, .6)
        ed = F_(lambda X, Y: np.maximum(-X - 3.35, X - 3.35)) + .13 * N(.8, 4) + .05 * N(.12, 5); gv = smooth(-.05, .06, ed)
        if far is not None:
            r = np.random.default_rng(7); g = cv2.GaussianBlur(r.standard_normal((n, n), f32), (0, 0), 1.1); g /= g.std(); b = cv2.GaussianBlur(r.standard_normal((n, n), f32), (0, 0), 3.2); b /= b.std(); peb = np.exp(.34 * g + .22 * b + .5 * smooth(1.5, 2.3, b)); del g, b
        else: peb = np.exp(.12 * N(.4, 6))
        tone = (1 + .16 * N(2.5, 8)); col = (peb * tone)[..., None] * np.array([.245, .185, .125], f32); c.blend(np.clip(.32 * np.exp(-np.maximum(-ed, 0) / .45) + .1 * smooth(.3, 1.4, N(1.5, 11)), 0, .7), (.24, .19, .13)); 
        multi(img, 1 + .10 * F_(lambda X, Y: np.exp(-((np.abs(X) - .95) / .33) ** 2)))      # wheel tracks polished lighter
        if far is not None: c.blend(cracks(n, px, 13, 16, 5.) * .8, (.03, .027, .024))
        c.paint([strip([(s * 2.98, -45), (s * 2.98, 45)], .1) for s in (1, -1)], .5, (1, .97, .9), .62); c.blend(gv, col); del col
        soil = np.maximum(smooth(5.0, 6.0, -F_(lambda X, Y: X) + .3 * N(1.2, 14)), smooth(6.3, 7.4, F_(lambda X, Y: X) + .3 * N(1.2, 15))); c.blend(soil * .85, (.17, .118, .062)); multi(img, 1 - soil * .25 * smooth(0, 1.5, N(.25, 16)))
        l = np.zeros((n, n), f32); r = np.random.default_rng(9); q = r.random((9000 if far is not None else 9000, 3))       # straw and small bits on the shoulder
        for x, y, a in q:
            x = x * size - size / 2
            if r.random() < .06 + (abs(x) > 3.6): j, i = x / px + n / 2, y * n; L = .05 / px * r.random() + 1; cv2.line(l, (int(j), int(i)), (int(j + L * math.cos(a * 6.3)), int(i + L * math.sin(a * 6.3))), .8, 1, cv2.LINE_AA)
        c.blend(l, (.42, .31, .15)); store(D + f'g_{name}.png', img); far = img if far is None else far

def build():
    import bpy, kit; kit.reset(); r = np.random.default_rng(1); a, e = grid(1024); s = sky(a, e); L = lin(s); d = np.hypot(diff(a, SUN[0]), e - SUN[1]); L = L * (1 + 3 * np.exp(-(d / 5) ** 2))[..., None]; L = np.where((e < 0)[..., None], np.array([.16, .105, .05]), L); world_pano(L.astype(f32), .8)
    sd = bdir(*SUN); lamp('SUN', (0, 0, 0), 8.0, (1, .62, .28), to=tuple(-sd), angle=rad(1.6))
    gm = Mat('ground', .8, .25); f = gm.tex_xy(picture(D + 'g_far.png'), 90, ext='MIRROR'); ne = gm.tex_xy(picture(D + 'g_near.png'), 16); g = gm.n('NewGeometry'); sx = gm.n('SeparateXYZ'); gm.l(g.outputs['Position'], sx.inputs[0]); ab = [gm.n('Math', operation='ABSOLUTE') for _ in '12']; gm.l(sx.outputs[0], ab[0].inputs[0]); gm.l(sx.outputs[1], ab[1].inputs[0]); mx = gm.n('Math', operation='MAXIMUM'); gm.l(ab[0].outputs[0], mx.inputs[0]); gm.l(ab[1].outputs[0], mx.inputs[1]); mr = gm.n('MapRange'); mr.inputs[1].default_value = 7.3; mr.inputs[2].default_value = 7.8; gm.l(mx.outputs[0], mr.inputs[0]); m = gm.n('Mix', data_type='RGBA'); gm.l(mr.outputs[0], m.inputs[0]); gm.l(ne, m.inputs[6]); gm.l(f, m.inputs[7]); gm.base(m.outputs[2])
    v = [(-60, -1500, 0), (60, -1500, 0), (60, 1500, 0), (-60, 1500, 0)]; mesh('ground', v, [[0, 1, 2, 3]], gm.m)
    gold = leafmat('gold', [(.16, .10, .035), (.42, .28, .10), (.66, .50, .25)], .5); straw = leafmat('straw', [(.24, .165, .07), (.50, .37, .17), (.72, .58, .34)], .5); weed = leafmat('weed', [(.05, .06, .012), (.15, .16, .03), (.34, .30, .08)], .5); fg = []
    C1 = [clump(f'c{k}', [gold, straw, gold, straw, weed][k], [70, 60, 80, 60, 40][k], [.72, .85, .5, .62, .75][k], .15, .0045, [.55, .45, .9, .7, .5][k], k, [.35, .5, .1, .4, .1][k], 4) for k in range(5)]
    W1 = [bush(f'w{k}', weed, .38, 1400, .026, 50 + k, 9, 1.5) for k in range(2)]
    def side(n, seed, sgn, x0, x1, ylim, dens):
        q = np.random.default_rng(seed); x = x0 + (x1 - x0) * q.random(n) ** dens; y = q.uniform(-ylim, ylim, n); wob = .55 * np.sin(y * .8 + sgn) + .35 * np.sin(y * 2.1); x = x + wob * .8; h = np.clip((x - x0 + .2) / 2.2, .28, 1.) * q.uniform(.6, 1.2, n) * (1 + .22 * np.sin(y * .55 + x)); return np.c_[sgn * x, y, 0 * x], h
    for k, c in enumerate(C1):
        n = [2600, 2200, 2600, 2400, 500][k]; a_, h1 = side(n, k, -1, 5.5, 17, 26, 1.5); b_, h2 = side(n, 9 + k, 1, 7.4, 20, 26, 1.5); p = np.r_[a_, b_]; fg.append(scatter(f'gn{k}', c, p, np.r_[h1, h2], k, tilt=.12))
        q = np.random.default_rng(70 + k); n = 2600; y = np.sign(q.random(n) - .5) * (22 + 170 * q.random(n) ** 1.6); x = (4.9 + 14 * q.random(n) ** 2 * np.clip(np.abs(y) / 60, .4, 1)) * np.sign(q.random(n) - .5); fg.append(scatter(f'gv{k}', clump(f'cv{k}', [gold, straw, gold, straw, weed][k], 40, .7, .3, .010, .6, 20 + k, .3, 3), np.c_[x, y, 0 * x], q.uniform(.6, 1.2, n), k))
        q = np.random.default_rng(90 + k); n = 700; x = 3.55 + 2.8 * q.random(n) ** .6; sg = np.sign(q.random(n) - .5); x = np.where(sg > 0, x + .7, x); y = q.uniform(-26, 26, n); fg.append(scatter(f'gs{k}', C1[2] if 0 else clump(f'cs{k}', [gold, straw, weed][k % 3], 22, .16, .07, .003, .9, 40 + k), np.c_[x * sg, y, 0 * x], q.uniform(.4, 1.2, n) * (np.sin(x * 3 + y * 1.7) > .1) + 1e-3, k))
    for k, w in enumerate(W1): a_, h1 = side(130, 30 + k, -1, 6.6, 13, 24, 1.); b_, h2 = side(130, 33 + k, 1, 8.8, 15, 24, 1.); fg.append(scatter(f'wd{k}', w, np.r_[a_, b_], np.r_[h1, h2] * 1.1, k))
    # white posts like the one in the photo
    wh = Mat('white', .6, .3, (.74, .73, .70)).m; bk = Mat('black', .5, .3, (.02, .02, .022)).m; am = Mat('amber', .3, .6, (.75, .2, .03)).m
    def post(x, y, s):
        yf = -.052 * s; o = [box('post', (-.06, -.05, 0), (.06, .05, 1.0), wh, 0, (x, y)), mesh('band', [(x - .061, y + yf, .52), (x + .061, y + yf, .66), (x + .061, y + yf, .98), (x - .061, y + yf, .84)], [[0, 1, 2, 3]], bk), mesh('refl', [(x - .027, y + yf * 1.05, .645), (x + .027, y + yf * 1.05, .67), (x + .027, y + yf * 1.05, .84), (x - .027, y + yf * 1.05, .815)], [[0, 1, 2, 3]], am)]
        t = mesh('cap', [(x - .06, y - .05, 1.0), (x + .06, y - .05, 1.0), (x + .06, y + .05, 1.0), (x - .06, y + .05, 1.0), (x + .06, y - .05, 1.06), (x + .06, y + .05, 1.06)], [[0, 1, 4, 4], [3, 2, 5, 5], [1, 2, 5, 4], [0, 4, 5, 3]], wh); return o + [t]
    for y in (-163, -113, -63, -13.5, 13, 63, 113, 163): fg += post(-4.75, y, 1 if y > 0 else -1) + post(4.9, y, 1 if y > 0 else -1)
    # telephone line on the left, wire fence posts on the right
    wood = Mat('wood', .9, .1, (.13, .085, .055)).m; T = []; Wi = []; py = np.arange(-420, 430, 42.) + 21
    for y in py: T.append(tube([(24., y, 0), (24., y, 7.6)], [.13, .09], 8)); T.append(tube([(23.1, y, 7.15), (24.9, y, 7.15)], [.05, .05], 5))
    for a_, b_ in zip(py[:-1], py[1:]):
        for x in (23.2, 24, 24.8): t = np.linspace(0, 1, 9); Wi.append(tube(np.c_[0 * t + x, a_ + (b_ - a_) * t, 7.3 - 2.6 * t * (1 - t)], np.full(9, .011), 4))
    fg.append(mesh('poles', *join(T), wood)); fg.append(mesh('wires', *join(Wi), Mat('wire', .5, .4, (.03, .03, .03)).m)); F2 = [tube([(-10.5 + .1 * math.sin(y), y, 0), (-10.5 + .1 * math.sin(y), y, 1.25)], [.03, .025], 6) for y in np.arange(-60, 60, 3.6)] + [tube([(-10.5, -60, h), (-10.5, 60, h)], [.004, .004], 4) for h in (.55, .85, 1.15)]; fg.append(mesh('fence', *join(F2), wood))
    # trees and a farm in the distance (outside the photo's own horizon)
    bark = Mat('bark', .9, .1, (.06, .042, .03)).m; lm = leafmat('tl', [(.05, .055, .015), (.12, .12, .035), (.24, .20, .06)], .4); T2 = [tree(f't{k}', bark, lm, 8, k + 1, 9000, .16, .6, 3, .2, .3, 0, 1.) for k in range(3)]; q = np.random.default_rng(15)
    def polar(a_, d_): a_ = np.asarray(a_, float); return np.c_[-np.sin(rad(a_)) * d_, -np.cos(rad(a_)) * d_, 0 * a_]
    L1 = [(205, 95), (209, 110), (214, 100), (243, 160), (246, 170), (262, 210), (266, 205), (271, 215), (300, 120), (304, 135), (322, 260), (328, 250), (341, 85), (15, 140), (22, 150), (40, 110), (44, 125), (47, 118), (66, 190), (72, 200), (92, 150), (96, 165)]; 
    for k in range(3): z = np.array(L1[k::3], float); fg.append(scatter(f'tr{k}', T2[k], polar(z[:, 0], z[:, 1]), q.uniform(.7, 1.25, len(z)), k))
    hz_ = leafmat('far', [(.07, .065, .035), (.12, .105, .055), (.18, .15, .08)], .2); n = 1500; aa = q.uniform(168, 468, n) % 360; dd = q.uniform(500, 900, n); keep = np.sin(rad(aa) * 9) + .8 * np.sin(rad(aa) * 23 + 1) + .5 * np.sin(rad(aa) * 51) > .1; fg.append(scatter('tfar', bush('fb', hz_, 1., 700, .22, 3, 7, 1.2), polar(aa[keep], dd[keep]), q.uniform(3, 8, keep.sum()), 3))
    wall = Mat('wall', .9, .1, (.52, .44, .34)).m; roof = Mat('roof', .9, .1, (.30, .13, .07)).m; dark = Mat('dark', .9, .1, (.03, .025, .02)).m
    def shed(a_, d_, w, l, h, rot): c = polar([a_], d_)[0]; R = np.array([[math.cos(rot), math.sin(rot)], [-math.sin(rot), math.cos(rot)]]); t = lambda p: [(*(np.array(q_[:2]) @ R + c[:2]), q_[2]) for q_ in p]; o = [box('sh', (-l / 2, -w / 2, 0), (l / 2, w / 2, h), wall, rot, c[:2]), mesh('rf', t([(-l / 2 - .3, -w / 2 - .4, h - .1), (l / 2 + .3, -w / 2 - .4, h - .1), (l / 2 + .3, 0, h + w * .22), (-l / 2 - .3, 0, h + w * .22), (l / 2 + .3, w / 2 + .4, h - .1), (-l / 2 - .3, w / 2 + .4, h - .1)]), [[0, 1, 2, 3], [3, 2, 4, 5]], roof), mesh('dr', t([(-1.6, -w / 2 - .03, 0), (1.6, -w / 2 - .03, 0), (1.6, -w / 2 - .03, h * .75), (-1.6, -w / 2 - .03, h * .75)]), [[0, 1, 2, 3]], dark), mesh('dr2', t([(-1.6, w / 2 + .03, 0), (-1.6, w / 2 + .03, h * .75), (1.6, w / 2 + .03, h * .75), (1.6, w / 2 + .03, 0)]), [[0, 1, 2, 3]], dark)]; return o
    fg += shed(293, 170, 11, 24, 5, .5) + shed(297.5, 185, 8, 13, 4, 2.0) + shed(33, 260, 14, 34, 6, 1.2); z = polar([290], 175)[0]; fg += [mesh('silo', *tube([(z[0], z[1], 0), (z[0], z[1], 9), (z[0], z[1], 9.01), (z[0], z[1], 10.5)], [2, 2, 2, .1], 16), Mat('silo', .4, .5, (.5, .5, .5)).m)]
    return fg

if 'ground' in sys.argv or not os.path.exists(D + 'g_near.png'): ground_pictures()
if not COMP:
    import bpy; o = build(); shoot(D + 'render', W, SPP, o); bpy.ops.wm.read_factory_settings(use_empty=True)
R, G = read_exr(D + 'render.exr'); assert R.shape[1] == W

# ---------- far field: the photo's stubble, quilted around (its look depends only on the row)
src = ph[1174:1330, 0:430].copy(); src = src / cv2.GaussianBlur(src, (0, 0), sigmaX=70, sigmaY=8) * cv2.GaussianBlur(np.repeat(src[:, 60:260].mean(1, keepdims=True), 5, 1), (0, 0), 4)[:, :1]; Q = quilt_rows(src, int(2 * math.pi * F), 110, 36, 3); k = 2 * math.pi * F / W; q = cv2.resize(Q, (W, int(156 / k)), interpolation=cv2.INTER_AREA) if k > 1 else cv2.resize(Q, (W, int(156 / k)), interpolation=cv2.INTER_LINEAR)
yy = np.tan(rad(np.clip(-E, 0, 60))) * F; FLD = cv2.remap(q, np.tile(np.arange(W, dtype=f32), (W // 2, 1)), np.clip((yy - 8) / 156 * q.shape[0] - .5, 0, q.shape[0] - 1).astype(f32), cv2.INTER_LINEAR); ds = np.abs(diff(A, SUN[0])); FLD = FLD * mix(np.array([1.12, 1.06, .95]), np.array([1.42, 1.32, 1.22]), smooth(50, 150, ds)); hz = np.exp(np.minimum(E, 0) / .45)[..., None] * .55; FLD = FLD * (1 - hz) + hz * clear(A, np.zeros_like(E) + 1) * np.array([.72, .64, .52], f32)
px = 180 / (W / 2); hb = np.clip(E / px + .5, 0, 1)[..., None]; O = FLD * (1 - hb) + SKY * hb
ridge = .16 + .10 * np.interp(np.arange(W) / W * 360, *(lambda n_: (np.linspace(0, 360, n_), np.r_[(v := np.random.default_rng(2).random(n_ - 1) * 2), v[0]]))(24)) + .035 * noise1(W, W / 500, 4) + .3 * np.exp(-(diff(A[0], 250) / 28) ** 2) + .22 * np.exp(-(diff(A[0], 40) / 20) ** 2); O = mix(O, clear(A, np.zeros_like(E) + 1) * np.array([.50, .47, .46], f32) + .03, np.clip((ridge[None] - E) / px + .5, 0, 1) * (E > -.02))
v, x, y = project(ph, A, E, YAW, F, CX, HY); O = mix(O, v, smooth(0, 80, np.minimum(x, 1188 - x)) * (1 - smooth(1245, 1300, y)) * (y > 900))
al = np.clip(R[..., 3:], 0, 1); C = srgb(R[..., :3] / np.maximum(al, 1e-3)); b = bdir; dist = EYE / np.tan(rad(np.clip(-E, .02, 90))); X = np.abs(np.sin(rad(A)) * dist); nr = (1 - smooth(13, 21, dist)) * (E < 0); rd = (1 - smooth(3.6, 5.5, X)) * (E < -.05); C = np.where(al < .06, np.minimum(C, .12), np.minimum(C, 1)); g = np.clip(G, 0, 1); O = mix(O, C, np.where(E > 0, 1, np.maximum(np.maximum(nr, rd), g)) * al[..., 0])
sd = np.hypot(diff(A, SUN[0]) * math.cos(rad(SUN[1])), E - SUN[1]); O = O + np.array([1, .72, .34]) * (.20 * np.exp(-sd / 7) * (1 - .8 * (1 - g) * (E > 0)) * (g > 0))[..., None]      # the sun's glare spills over grass in front of it
O = np.maximum(O, (1 - smooth(1.7, 2.6, sd))[..., None]); O = polish(np.clip(O, 0, 1), .25, .005); save(D + f'pano_{W}.png', O); contact(O, D + 'look.jpg'); print('ok'); give()

# ---------- simple geometry for the projection
import bpy, kit; kit.reset(); FAR = 120
sx = np.array([-17, -14, -11, -9, -7.8, -7, -6.2, -5.6, -3, 0, 3, 5, 7.6, 8.4, 9.2, 10, 12, 14, 17.5]); sz = np.array([1.25, .72, .6, .55, .5, .3, .08, 0, 0, 0, 0, 0, 0, .2, .4, .52, .6, .72, 1.25]); g = terrain('g', sx, np.linspace(-34, 34, 25), lambda X, Y: np.interp(X, sx, sz), smooth_=False); road = [terrain('r', np.linspace(-5, 5, 5), np.linspace(a_, b_, 9), lambda X, Y: 0 * X, smooth_=False) for a_, b_ in ((34, 120), (-120, -34))]
far_ = [terrain('w', xq, np.linspace(a_, b_, 9), lambda X, Y: np.interp(np.abs(X), [5, 7, 9, 17.5], [0, .35, .55, 1.25]), smooth_=False) for a_, b_ in ((34, 120), (-120, -34)) for xq in (np.array([-17., -9, -7, -5]), np.array([5., 7, 9, 17.5]))]
ps = [box('p', (-.065, -.055, 0), (.065, .055, 1.05), None, 0, (x_, y_)) for x_ in (-4.75, 4.9) for y_ in (-13.5, 13)]; 
for x_ in (-4.75, 4.9):
    for y_ in (-13.5, 13): t_ = y_ + .06 * np.sign(y_); f_ = [0, 1, 2, 3, 4, 5]; ps.append(mesh('cu', [(x_ + a_, t_, b_) for a_, b_ in ((-1.65, 0), (1.65, 0), (1.65, .72), (.8, 1.1), (-.8, 1.1), (-1.65, .72))], [f_ if y_ > 0 else f_[::-1]]))      # keeps the posts from showing a second time on the grass behind them
os.makedirs(kit.ROOT + 'static/places/field', exist_ok=True); kit.export_proxy([g] + road + far_ + ps, kit.ROOT + 'static/places/field/place.glb')
info = dict(id='field', name='Sunset field', eye=[0, 1.5, 0], far=150, gain=1.0, shadow=.8, sun=dict(dir=adir(*SUN), color=[1, .66, .32], intensity=3.2),
    lights=[dict(dir=adir(*SUN), size=3.0, color=[1, .74, .4], power=70), dict(dir=adir(*SUN), size=12, color=[1, .7, .36], power=2.2)], view=dict(pos=[3.6, 1.15, 5.7], target=[0, .62, 0]), start='light'); kit.finish('field', D + f'pano_{W}.png', info)
high_quality('field', O)
