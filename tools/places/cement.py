"""Cement works at dusk. python3 cement.py [width] [samples]"""
import sys; sys.path.insert(0, '/home/claude/e46/tools/places')
import river_lib
from river_lib import *
ID = 'cement'; W = int(sys.argv[1]) if len(sys.argv) > 1 else 1024; SPP = int(sys.argv[2]) if len(sys.argv) > 2 else 16; WK = kit.ROOT + f'work/places/{ID}/'; os.makedirs(kit.ROOT + f'static/places/{ID}', exist_ok=True); river_lib.TEX = WK + 'tex/'
s = kit.reset(); g = np.random.default_rng(5); P = []
# ---- sky: gradient measured in the photo; faint veils and a pale glow low over the works are invented
SW = 2560; D, el, _ = dirs(SW); e = np.abs(el)[..., None]; xs = [0, 5, 12, 18, 28, 37, 46, 54, 61, 67, 72, 90]; key = lin([[186, 190, 206], [178, 192, 216], [168, 192, 226], [162, 191, 229], [152, 185, 228], [139, 172, 217], [126, 158, 203], [114, 145, 190], [105, 136, 177], [97, 126, 168], [93, 118, 158], [84, 108, 148]])
sky = np.stack([np.interp(np.abs(el[:, 0]), xs, key[:, i]) for i in range(3)], 1).astype(np.float32)[:, None] * np.ones((1, SW, 1), np.float32); az = np.arctan2(D[..., 1], D[..., 0]).astype(np.float32); dg = (np.clip(np.cos(az - math.radians(150)) * .5 + .5, 0, 1) ** 4)[..., None]
sky += (lin([255, 196, 150]) * .30 * dg * np.exp(-(e / 9) ** 1.2)).astype(np.float32); sky *= (.86 + .2 * dg); zz = D[..., 2].clip(0) + .10; x, y = D[..., 0] / zz, D[..., 1] / zz; q = fbm(x * .4, y * .4, 3, 4); c1 = fbm(x * .7 + 2 * q, y * 2.2 + 3 * q, 15, 8, .55); cl = (np.clip((c1 - .52) * 4.5, 0, 1) * np.clip((q - .42) * 5, 0, 1) * np.clip((el - 2) / 8, 0, 1))[..., None]
sky = sky * (1 - .4 * cl) + (lin([206, 208, 222]) * (1 - dg) + lin([255, 214, 190]) * dg).astype(np.float32) * .4 * cl; world(sky, None); del sky, D, el, e, az, dg, zz, x, y, q, c1, cl
# ---- road
def asphalt():
    m, t, o = nodes('asphalt'); P_ = N(t, 'NewGeometry').outputs['Position']; sx = N(t, 'SeparateXYZ'); ln(t, P_, sx.inputs[0]); u, v = sx.outputs[0], sx.outputs[1]; st = N(t, 'Mapping'); st.inputs['Scale'].default_value = (1, .16, 1); ln(t, P_, st.inputs[0])
    A0 = np.array([.285, .285, .27]); k = lambda f: tuple(A0 * f); lane = noise(t, st.outputs[0], .75, 5, .6); mid = noise(t, P_, 1.6, 8, .68, .3); st3 = noise(t, P_, 7, 8, .7); gr = N(t, 'TexVoronoi', Scale=120.); ln(t, P_, gr.inputs[0]); gr2 = noise(t, P_, 260, 3, .8)
    c = mix(t, ramp(t, lane, .36, .64), k(.84), k(1.14)); c = mix(t, mth(t, 'MULTIPLY', ramp(t, mid, .52, .7), .45), c, k(.66)); c = mix(t, mth(t, 'MULTIPLY', ramp(t, mid, .4, .28), .4), c, k(1.3)); c = mix(t, mth(t, 'MULTIPLY', ramp(t, st3, .56, .7), .4), c, k(.6))
    sc = N(t, 'SeparateColor'); ln(t, gr.outputs[1], sc.inputs[0]); c = mix(t, mth(t, 'MULTIPLY', ramp(t, sc.outputs[0], .72, .9), .5), c, k(1.75)); c = mix(t, mth(t, 'MULTIPLY', ramp(t, sc.outputs[1], .7, .9), .55), c, k(.4)); c = mix(t, mth(t, 'MULTIPLY', ramp(t, gr2, .55, .7), .4), c, k(.45))
    wp = N(t, 'VectorMath', _operation='ADD'); wn = N(t, 'TexNoise', Scale=1.4, Detail=6); ln(t, P_, wn.inputs[0]); ln(t, P_, wp.inputs[0]); ln(t, wn.outputs[1], wp.inputs[1]); vo = N(t, 'TexVoronoi', _feature='DISTANCE_TO_EDGE', Scale=.27); ln(t, wp.outputs[0], vo.inputs[0]); cr = mth(t, 'MULTIPLY', ramp(t, vo.outputs[0], .0045, .0012), ramp(t, mid, .47, .55)); c = mix(t, cr, c, k(.16))
    edge = mth(t, 'MAXIMUM', ramp(t, u, -5.6, -7.8), ramp(t, u, 7.2, 9.4)); de = noise(t, P_, 2.6, 8, .75, .5); c = mix(t, mth(t, 'MULTIPLY', ramp(t, mth(t, 'ADD', mth(t, 'MULTIPLY', edge, .42), de), .66, .8), .85), c, (.045, .034, .026))      # leaves and dirt along the kerb
    bp = N(t, 'Bump', Strength=.7, Distance=.004); ln(t, mth(t, 'ADD', gr.outputs[0], mth(t, 'MULTIPLY', gr2, .5)), bp.inputs['Height']); b = N(t, 'BsdfPrincipled', Roughness=.62); b.inputs['IOR'].default_value = 1.4; ln(t, c, b.inputs['Base Color']); ln(t, bp.outputs[0], b.inputs['Normal']); ln(t, b.outputs[0], o.inputs[0]); return m
mesh('road', [(-300, -300, 0), (300, -300, 0), (300, 300, 0), (-300, 300, 0)], [(0, 1, 2, 3)], asphalt())
def pw(*a, **k): o = wall(*a, **k); P.append((o, False)); return o
kerb = plain('kerb', (.34, .34, .33), .9, var=.3, scale=3); pave = plain('pave', (.27, .27, .26), .95, var=.42, scale=1.6); cap = plain('cap', (.3, .28, .23), .9, var=.35, scale=2); steel = plain('steel', (.10, .10, .105), .6, var=.3, scale=.6); galv = plain('galv', (.33, .35, .37), .45, var=.1); dark = plain('dark', (.012, .012, .013), .9); mint = plain('mint', (.42, .52, .42), .8, var=.12, scale=1); bark = plain('bark', (.05, .04, .03), .9)
low, yel, conv, green, scrub, silo, silob, silog = (photo(n, n, 1, .12) for n in ('low', 'yellow', 'conv', 'green', 'scrub', 'silo', 'silob', 'silog'))
fence = plain('fence', (.165, .185, .215), .55, var=.3, scale=1.1, ribs=.21); LX = -10.; Y0, Y1 = -46, 24
box('walk', ((LX - 7.75) / 2, (Y0 + Y1) / 2, .07), (LX * -1 - 7.75, Y1 - Y0, .14), pave); 
for i in range(70): box('kerb', (-7.68, Y0 + .5 + i, .075), (.16, .985, .16 + g.normal(0, .004)), kerb)
for i in range(24): box('slot', ((LX - 7.75) / 2, Y0 + 1 + i * 2.9 + g.normal(0, .1), .141), (2.2, .025, .004), dark)
def fenced(a, b, z=1.25, h=2.6, u=0.):
    a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b - a); d = (b - a) / L; n = np.array([-d[1], d[0]]); P.append((wall('low', a, b, 0, z, low, u, u + L / 50, 0, .98), False)); P.append((wall('fence', a + n * .14, b + n * .14, z, z + h, fence, u, u + L / 48), False)); c = (a + b) / 2 + n * .14; box('cap', (*c, z + .03), (L, .42, .07), cap, math.atan2(d[1], d[0])); box('capf', (*c, z + h + .03), (L, .09, .05), steel, math.atan2(d[1], d[0]))
fenced((LX, Y0), (LX, Y1)); wall('steps', (LX + .28, Y0), (LX + .28, Y1), 0, .3, kerb); box('ledge', (LX + .16, (Y0 + Y1) / 2, .15), (.3, Y1 - Y0, .3), cap)
# ---- the works, straight from the photo; graffiti wall in front of it
X0, X1, Z0, Z1 = -.94, .42, .06, 1.32; KB, VB = 32., 75.; zz = lambda z: 1.5 + VB * .074 + (z - .127) * KB; wall('plant', (X0 * KB, VB), (X1 * KB, VB), zz(Z0), zz(Z1), photo('plant', 'plant', 1.0, 0, alpha=True)); BX = X0 * KB
pw('wall', (-8.6, 31), (8.4, 31), 0, 3.95, photo('wall', 'wall', 1., .15)); pw('wall2', (8.4, 31), (24, 33.5), 0, 2.7, photo('wall2', 'wall2', 1., .15)); pw('wall3', (24, 33.5), (70, 47), 0, 2.7, yel, .1, .6); box('capw', (-.1, 31.15, 3.98), (17, .3, .08), steel)
fenced((LX, Y1), (-9.7, 28.4), u=.3); pw('kiosk', (-11.4, 28.4), (-8.6, 28.6), 0, 4.3, mint); box('kioskr', (-10, 29.6, 4.4), (3.2, 2.7, .2), mint, .07); wall('kioskd', (-9.6, 28.5), (-8.7, 28.57), .1, 2.2, plain('door', (.2, .26, .22), .6))
soil = plain('soil', (.035, .028, .02), .95, var=.5, scale=1.5); mesh('terr', [(-8.6, 31.1, 1.9), (8.4, 31.1, 1.9), (8.4, 31.2, 2.66), (24, 33.7, 2.66), (70, 47.2, 2.66), (150, 140, 3), (-150, 140, 3), (-8.6, 60, 2)], [(0, 1, 2, 3, 4, 5, 6, 7)], soil)
br = [plain('b%d' % i, c, .9) for i, c in enumerate([(.02, .028, .016), (.035, .04, .02), (.05, .034, .02), (.028, .022, .016), (.075, .055, .032)])]; pick = lambda p: br[g.choice(5, p=p)]
def pine(x, y, z, h, r, sd):
    q = np.random.default_rng(sd); struts('tr', [((x, y, z), (x, y, z + h * .8), (.12, .05))], bark)
    for k in range(7): f = k / 6; shrub((x + q.normal(0, .15) * r, y + q.normal(0, .15) * r, z + h * (.12 + .72 * f)), r * (1.05 - .72 * f), br[int(q.integers(0, 2))], sd * 10 + k, int(1500 * (1.1 - .7 * f)), (.05, .15), .8)
for i in range(16): x = g.uniform(-8.4, -1.5); shrub((x, 30.5 - g.uniform(0, .8), 0), g.uniform(.35, .8), pick([.1, .1, .35, .35, .1]), 40 + i, 1100, (.03, .09), .7)
pine(-7.6, 30.2, 0, 4.6, 1.5, 3); pine(9.2, 33, 2.4, 3.6, 1.2, 4); pine(13, 35.5, 2.6, 2.4, 1.3, 5); pine(19.5, 38, 2.6, 6.2, 2., 6); pine(26, 41, 2.6, 5, 1.8, 7)
for i, (x, y, h, r) in enumerate([(-15, 36, 9, 2.4), (-19, 41, 11, 2.8), (-24, 45, 11.5, 3), (-29, 47, 13, 3.2), (-13, 24, 6, 1.7), (-16, 12, 8, 2.2), (-15, -6, 6.5, 1.8), (-18, -26, 9, 2.4)]): pine(x, y, 0, h, r, 20 + i)
# ---- scrub mound on the right (photo), the road bends round it
MB = curve([(46, 33), (30, 27.5), (17, 24.2), (11.6, 21), (9.7, 15), (9.2, 6), (9.3, -6), (9.8, -18), (12, -27), (20, -33.5), (44, -38)], .8); mo = band('mound', MB, [(0, -.02), (.8, .3), (2.4, 1.0), (5, 1.7), (12, 2.1), (40, 2.3)], scrub, 30, 0, v=[0, .15, .45, .8, .97, .99]); P.append((mo, False))
nr = lambda j: (lambda d: np.array([-d[1], d[0]]) / np.linalg.norm(d))(MB[min(j + 1, len(MB) - 1)] - MB[max(j - 1, 0)])
for i in range(150): j = g.integers(1, len(MB) - 1); o_ = g.uniform(.5, 9); r = g.choice([.35, .6, 1., 1.6], p=[.35, .3, .22, .13]) * (.6 + .08 * o_); p = MB[j] + nr(j) * o_; shrub((*p, np.interp(o_, [0, .8, 2.4, 5, 12], [0, .3, 1., 1.7, 2.1]) - .1), r, pick([.24, .16, .28, .2, .12]), 100 + i, int(1500 * r + 500), (.03, .11), .95)
reeds([(*(MB[j] + nr(j) * o_), .25 + o_ * .3) for j, o_ in zip(g.integers(2, len(MB) - 2, 60), g.uniform(.4, 4, 60))], plain('dry', (.16, .12, .075), .9), (.4, 1.3), 26, spread=.35, r=.007)
for i in range(9): j = int(6 + i * 9.5); p = MB[min(j, len(MB) - 2)] + nr(min(j, len(MB) - 2)) * g.uniform(6, 12); (pine(*p, 1.6, g.uniform(4, 7), g.uniform(1.4, 2.1), 60 + i) if i % 2 else tree((*p, 1.6), g.uniform(5, 7), bark, 60 + i, br[2], depth=8, leaves=.3))
# ---- conveyor bridges: out of the transfer tower to the right (photo), one more across the road behind (invented)
win = plain('cwin', (.6, .5, .2), .6, emit=1.5, ecol=(1, .74, .22))
def bridge(a, b, h=3., w=2.6, u=0., legs=(), wins=()):
    a, b = np.array(a, float), np.array(b, float); d = b - a; L = np.linalg.norm(d); n = np.array([-d[1], d[0], 0]); n /= np.linalg.norm(n); up_ = np.array([0, 0, h]); q = n * w / 2; V = [a - q, b - q, b - q + up_, a - q + up_, a + q, b + q, b + q + up_, a + q + up_]; t1 = u + L / 60
    o1 = mesh('conv', V, [(0, 1, 2, 3), (5, 4, 7, 6)], conv, [(u, 0), (t1, 0), (t1, 1), (u, 1), (t1, 0), (u, 0), (u, 1), (t1, 1)]); o2 = mesh('convb', V, [(0, 4, 5, 1), (3, 2, 6, 7), (0, 3, 7, 4), (1, 5, 6, 2)], steel); P.extend([(o1, False), (o2, False)] if min(np.hypot(*a[:2]), np.hypot(*b[:2])) < 45 else [])
    for f in wins: c = a + d * f; e_ = d / L * 1.; mesh('w', [c - e_ + s_ * (q * 1.01) + [0, 0, z] for s_ in (-1, 1) for z in (.9, 2.1)] + [c + e_ + s_ * (q * 1.01) + [0, 0, z] for s_ in (-1, 1) for z in (.9, 2.1)], [(0, 4, 5, 1), (2, 3, 7, 6)], win)
    for f in legs:
        c = a + d * f; S = []; tp = c[2]; ft = [np.array([c[0], c[1], 0]) + n * s_ * w * .75 + d / L * t_ * .8 for s_ in (-1, 1) for t_ in (-1, 1)]; hd = [np.array([c[0], c[1], tp]) + n * s_ * w * .45 + d / L * t_ * .5 for s_ in (-1, 1) for t_ in (-1, 1)]; k = max(2, int(tp / 2.2)); S += [(x_, y_, .11) for x_, y_ in zip(ft, hd)]
        for i in range(k):
            f0, f1 = i / k, (i + 1) / k; at = lambda j, f_: ft[j] + (hd[j] - ft[j]) * f_
            for i0, i1 in ((0, 1), (2, 3), (0, 2), (1, 3)): S += [(at(i0, f0), at(i1, f1), .05), (at(i1, f0), at(i0, f1), .05), (at(i0, f1), at(i1, f1), .05)]
        struts('leg', S, steel)
ux = lambda x: x * KB
bridge((ux(.262), VB - 1.2, zz(.205)), (44, 41, 15.5), 3.8, 3, .1, (.45, .85), ()); bridge((44, 41, 15.5), (66, 26, 21), 3.8, 3, .7, (.8,)); bridge((ux(.262), VB, zz(.165)), (72, 66, 10.2), 2.6, 3, .4, (.35, .7), (.3, .62)); bridge((58, -31, 8.5), (-46, -41, 13.5), 3., 3, .25, (.22, .42, .84), (.6, .3))
# ---- behind the car: silos and halls of the same works (photo textures, invented place)
def cyl(x, y, r, z0, z1, m, rot=0, n=48, top=True):
    a = np.linspace(0, 2 * np.pi, n + 1) + rot; V = [(x + r * math.cos(t), y + r * math.sin(t), z) for t in a for z in (z0, z1)]; F = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)]; U = [c for i in range(n) for c in ((i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1))]; o = mesh('cyl', V, F, m, U, True)
    if top: S = []; [S.extend([((x + r * .97 * math.cos(t), y + r * .97 * math.sin(t), z1), (x + r * .97 * math.cos(t), y + r * .97 * math.sin(t), z1 + 1.1), .03), ((x + r * .97 * math.cos(t), y + r * .97 * math.sin(t), z1 + 1.1), (x + r * .97 * math.cos(u_), y + r * .97 * math.sin(u_), z1 + 1.1), .03)]) for t, u_ in zip(a, a[1:])]; struts('rl', S, steel); cyl(x, y, r * 1.03, z1 - .5, z1, cap, 0, n, False); mesh('lid', [(x + r * math.cos(t), y + r * math.sin(t), z1) for t in a[:-1]], [tuple(range(n))], cap)
    return o
def hall(x, y, L, Wd, h, m=green, rot=0, k=26.):
    c, s_ = math.cos(rot), math.sin(rot); R = lambda a, b: (x + a * c - b * s_, y + a * s_ + b * c); q = [R(-L / 2, -Wd / 2), R(L / 2, -Wd / 2), R(L / 2, Wd / 2), R(-L / 2, Wd / 2)]; t = 0
    for i in range(4): a, b = q[i], q[(i + 1) % 4]; l = L if i % 2 == 0 else Wd; wall('hall', a, b, 0, h, m, t, t + l / k); t += l / k
    mesh('hr', [(*p, h) for p in q] + [(*R(-L / 2, 0), h + Wd * .14), (*R(L / 2, 0), h + Wd * .14)], [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)], steel)
cyl(-34, -74, 7, 7, 33, silo, .9); cyl(-34, -74, 7.3, 0, 7.4, cap, 0, 48, False); cyl(-14, -82, 4.2, 6, 24, silob, 2.1); cyl(-14, -82, 4.6, 0, 6.2, cap, 0, 40, False); cyl(-23.5, -80, 2.9, 5, 20, silog, .4); cyl(-23.5, -80, 3.2, 0, 5.2, cap, 0, 40, False); bridge((-31, -73, 26), (-14, -82, 24.6), 2.2, 2, .5); box('head', (-34, -74, 35.5), (6, 5, 5), galv, .3); box('head2', (-14, -82, 26), (3.4, 3.4, 4), mint, .2)
hall(3, -78, 24, 18, 11, green, .06); hall(32, -62, 26, 16, 8, yel, -.18, 60); hall(-48, -18, 18, 40, 9, green, .04); hall(-44, 38, 20, 24, 12, yel, .1, 60); hall(58, -8, 20, 34, 10, green, -.1); hall(-54, -44, 20, 20, 19, yel, .1, 48); hall(65, -32, 16, 18, 14, green, .05); cyl(-41, 8, 3.6, 0, 15, silob, 1.2); cyl(-41, 16, 3.6, 0, 15, silob, 3.0); cyl(49, 14, 4.2, 0, 17, silog, 2.7); struts('stk', [((-60, -8, 0), (-60, -8, 38), (1.3, .9)), ((72, -30, 0), (72, -30, 30), (1., .7))], cap)
fenced((-10, -52), (14, -54), u=.6); fenced((14, -54), (40, -46), u=.1); wall('gate', (-14.5, -47.5), (-10, -52), 0, 3, plain('gate', (.1, .13, .14), .6, ribs=.25))
# hills with trees
n = 420; a = np.radians(np.linspace(88, 330, n)); hh = 20 + 118 * np.clip(fbm(np.linspace(0, 7, n)[None].astype(np.float32), np.zeros((1, n), np.float32), 33, 8, .48)[0] - .22, 0, 1); hm, t, o = nodes('hill'); c_ = N(t, 'NewGeometry').outputs['Position']; f1 = noise(t, c_, .06, 8, .75); e_ = N(t, 'Emission'); ln(t, mix(t, ramp(t, f1, .38, .66), tuple(lin([22, 29, 25])), tuple(lin([66, 74, 66]))), e_.inputs[0]); ln(t, e_.outputs[0], o.inputs[0])
mesh('hill', [(520 * math.cos(x), 520 * math.sin(x), 0) for x in a] + [(600 * math.cos(x), 600 * math.sin(x), z) for x, z in zip(a, hh)], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], hm)
# ---- lamps: the pair at the kiosk is part of the photo cut-out (off); three along the road behind are already burning
def post(x, y, h, lit, dx, z=.14):
    p = np.array([x, y, z]); t_ = p + [0, 0, h]; S = [(p, t_, (.085, .05))]; c0 = t_ - [0, 0, .5]; 
    for i in range(6): f0, f1 = i / 6, (i + 1) / 6; S.append((c0 + [dx * f0, 0, 1.0 * math.sin(f0 * 1.5)], c0 + [dx * f1, 0, 1.0 * math.sin(f1 * 1.5)], .03))
    struts('post', S, galv); e = c0 + np.array([dx * 1.13, 0, .98]); box('hd', e, (.62, .24, .12), galv); 
    if lit: mesh('lens', [e + [i * .24, j * .09, -.065] for i, j in ((-1, -1), (-1, 1), (1, 1), (1, -1))], [(0, 1, 2, 3)], glow('lens', (1, .6, .26), 160)); light(e - [0, 0, .25], (1, .60, .28), 520, .12)
    return e
LP = [post(-9.3, -13, 7., True, 2.), post(-9.3, -38, 7., True, 2.), post(11.2, 4, 7., True, -2.2, .4)]
WL = np.array([-20, -68.5, 6.]); bpy.ops.mesh.primitive_uv_sphere_add(radius=.28, location=WL); bpy.context.object.data.materials.append(glow('wl', (1, .62, .25), 60)); light(WL + [0, 1, 0], (1, .6, .26), 1500, .3); RD = np.array([ux(.115), VB - .3, zz(.135)]); OR = np.array([ux(-.86), VB - .3, zz(.48)]); light((21, 30.5, 2.2), (1, .55, .22), 90, .2)
# ---- render and finish
P = [(o, m_, {'wall': 18, 'wall2': 19.3, 'wall3': 19.3, 'kiosk': 17.7, 'fence': 19}.get(o.name.split('.')[0], 0)) for o, m_ in P]; P.append((wall('left', (-75, 50), (-11.4, 28.4), 0, 22, None), False)); P[-1][0].hide_render = True; P.append((wall('gap', (-8.62, 28.5), (-8.58, 31.05), 0, 22, None), False)); P[-1][0].hide_render = True; camera(); go = mesh('gp', [(-55, -55, 0), (55, -55, 0), (55, 55, 0), (-55, 55, 0)], [(0, 1, 2, 3)]); proxy([(go, False)] + P, kit.ROOT + f'static/places/{ID}/place.glb'); bpy.data.objects.remove(go); kit.render(WK + 'r', W, SPP, exr=True)
i = read_exr(WK + 'r.exr')
for p in LP: flare(i, p - [0, 0, 1.55], (1, .56, .2), .7, .9, .1)
flare(i, WL - [0, 0, 1.5], (1, .58, .22), .6, .8, .08); flare(i, RD - [0, 0, 1.5], (1, .12, .05), .35, .7); flare(i, OR - [0, 0, 1.5], (1, .6, .15), .5, .6)
cv2.imwrite(WK + 'pano.png', np.clip(srgb(i) + np.random.default_rng(1).normal(0, 1.2, i.shape[:2])[..., None], 0, 255).astype(np.uint8)[..., ::-1]); L = lambda p, sz, c_, k: dict(dir=to_app(np.array(p) - [0, 0, 1.5]), size=sz, color=c_, power=k)
kit.finish(ID, WK + 'pano.png', dict(id=ID, name='Cement works', eye=[0, 1.5, 0], far=110, gain=1.12, shadow=.8, sun=dict(dir=to_app((-.75, .45, .55)), color=[1, .9, .8], intensity=.8), lights=[L(LP[0], 2., [1, .62, .3], 50), L(LP[1], 1.4, [1, .62, .3], 40), L(LP[2], 2.2, [1, .62, .3], 50), L(WL, 1.3, [1, .6, .28], 30), L(OR, 1.2, [1, .6, .2], 25)], view=dict(pos=[3.3, .65, 5.3], target=[0, .62, 0]), start='dark'))
