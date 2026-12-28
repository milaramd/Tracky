"""Place `forest`: clearing between Aleppo pines. Polar frame: angle 0 = middle of the photo, + to its right; the opening camera looks that way. `python3 forest.py [width] [samples] [stage]`"""
import sys; sys.path.insert(0, '/home/claude/e46/tools/places')
import kit; from natur import *
W = '/home/claude/e46/work/places/forest/'; VIEW = 131.; SUN_A, SUN_E = -38., 41.            # Blender angle of the photo's axis; sun: left of the axis, height
width, spp = (int(a) for a in (sys.argv[1:3] + ['1024', '24'][len(sys.argv) - 1:])[:2]); stage = sys.argv[3] if len(sys.argv) > 3 else 'all'
def at(ang, r): a = R(VIEW - ang); return np.array([r * math.cos(a), r * math.sin(a)])
def tex():
    """needle floor: photo colours, 6 m; 200 000 drawn needles over earth, small twigs"""
    n = 4096; m = 6.; g = np.random.default_rng(1); v = 1 + .16 * fbm(n, 2.0, 1) + .10 * fbm(n, .7, 2, 60); c = v[..., None] * np.array([34, 52, 80], np.float32); h = (.25 + .06 * fbm(n, 1.2, 3)).astype(np.float32); s = n / m
    pal = np.array([(52, 88, 140), (62, 106, 164), (40, 68, 112), (84, 132, 184), (34, 54, 88), (96, 140, 176), (48, 92, 128)], float)
    for layer, k in enumerate((90000, 80000, 55000)):
        P = g.uniform(0, n, (k, 2)); a = g.uniform(0, 6.283, k) + .4 * np.sin(P[:, 0] / 500); L = g.uniform(.05, .10, k) * s / 2; D = np.c_[np.cos(a), np.sin(a)] * L[:, None]; A = ((P - D) * 8).astype(np.int32); B = ((P + D) * 8).astype(np.int32); q = pal[g.integers(0, 7, k)] * (.48 + .27 * layer) * g.uniform(.7, 1.3, (k, 1)); hh = .35 + .22 * layer + g.uniform(-.1, .1, k)
        for i in range(k): p1, p2 = (int(A[i, 0]), int(A[i, 1])), (int(B[i, 0]), int(B[i, 1])); cv2.line(c, p1, p2, q[i].tolist(), 1 if i % 3 else 2, cv2.LINE_AA, 3); cv2.line(h, p1, p2, float(hh[i]), 1 if i % 3 else 2, cv2.LINE_8, 3)
    for _ in range(420): # twigs, bark flakes
        p = g.uniform(0, n, 2); a = g.uniform(0, 6.28); L = g.uniform(.04, .22) * s; k = int(g.integers(2, 7)); e = p + L * np.array([math.cos(a), math.sin(a)]); b = float(g.uniform(.6, 1.5)); cv2.line(c, (p * 8).astype(int).tolist(), (e * 8).astype(int).tolist(), (52 * b, 66 * b, 84 * b), k, cv2.LINE_AA, 3); cv2.line(h, (p * 8).astype(int).tolist(), (e * 8).astype(int).tolist(), 1., k, cv2.LINE_8, 3)
    cv2.imwrite(W + 'needle.png', np.clip(c, 0, 255).astype(np.uint8)); cv2.imwrite(W + 'needle_h.png', np.clip(h * 230, 0, 255).astype(np.uint8))
    n = 2048; f = np.abs(fbm(n, 1.9, 5, 6, 400, ax=.28)); r = np.clip(f / .55, 0, 1); v = .42 + .58 * r + .06 * fbm(n, .8, 6, 40); t = np.clip(fbm(n, 2, 7) * .4 + .5, 0, 1)[..., None]; c = v[..., None] * (np.array([86, 98, 112]) * t + np.array([72, 88, 110]) * (1 - t)); cv2.imwrite(W + 'bark.png', np.clip(c, 0, 255).astype(np.uint8)); cv2.imwrite(W + 'bark_h.png', np.clip(r * 230, 0, 255).astype(np.uint8))
if stage == 'tex': tex(); sys.exit()
s = kit.reset(); g = np.random.default_rng(7); T = lambda n, d=False: image(W + n + '.png', data=d)
sd = np.r_[at(SUN_A, math.cos(R(SUN_E))), math.sin(R(SUN_E))]
floor = M('floor', .9, .15); a = floor.tex(T('needle'), 6, proj='FLAT'); b = floor.tex(T('needle'), 7.7, proj='FLAT', rot=(0, 0, 1.1)); c = floor.mix(a, b, floor.noise(.5, 4, .44, .56)); c = floor.mix(c, (1.12, 1.02, .82, 1), floor.noise(.3, 5, .45, .6), 'MULTIPLY'); c = floor.mix(c, (.62, .60, .58, 1), floor.noise(.7, 6, .5, .7), 'MULTIPLY'); q = floor.node('ShaderNodeVectorMath', operation='LENGTH'); floor.go(floor.tc.outputs['Object'], q.inputs[0]); q = floor.math('MULTIPLY', floor.math('SUBTRACT', q.outputs['Value'], 17.), .1); c = floor.mix(c, lin((128, 122, 78)), floor.math('MINIMUM', floor.math('MAXIMUM', q, 0), .85))
c = floor.mix(c, (.86, 1.02, 1.34, 1), 1., 'MULTIPLY'); floor.color(c).bump(floor.tex(T('needle_h', 1), 6, proj='FLAT'), .014, .9)
bark = M('bark', .92, .15); a = bark.tex(T('bark'), (1.1, 1.1, 1.5), blend=.3); bark.color(bark.mix(a, (1.25, 1.05, .9, 1), bark.noise(.8, 3, .45, .6), 'MULTIPLY')).bump(bark.tex(T('bark_h', 1), (1.1, 1.1, 1.5), blend=.3), .035, 1.)
Y = (1., .97, .5); nee = [leafmat('n1', (90, 108, 58), (142, 154, 90), .5, .25, Y), leafmat('n2', (76, 96, 56), (122, 138, 82), .5, .25, Y), leafmat('n3', (112, 134, 54), (164, 178, 84), .55, .2, (1., .97, .42))]
mast = leafmat('mast', (38, 62, 30), (84, 112, 46), .32, .5); dry = leafmat('dry', (142, 122, 88), (206, 186, 142), .4, .15, (1., .93, .75)); dry2 = leafmat('dry2', (118, 112, 74), (170, 156, 108), .4, .15, (1., .95, .65)); wood = M('twig', .9, .1); wood.color(wood.mix(lin((104, 86, 68)), lin((60, 48, 40)), wood.noise(9, 3, .4, .6))); rock = M('rock', .9, .2); rock.color(rock.mix(lin((176, 166, 148)), lin((124, 112, 96)), rock.noise(8, 5, .4, .6))).bump(rock.noise(14, 6, 0, 1), .02)
# ------------------------------------------------------------------ ground, flat within 8.5 m
def hz(X, Y): r = np.hypot(X, Y); k = np.clip((r - 8.6) / 9, 0, 1); k = k * k * (3 - 2 * k); return k * (.22 + .16 * np.sin(X * .31 + 1) * np.cos(Y * .27) + .10 * np.sin(X * .83) * np.sin(Y * .71 + 2)) + np.clip((r - 24) / 60, 0, 2) * .8
plane('floor', -90, 90, -90, 90, 0, floor.m, None, 260, hz)
Z = lambda p: float(hz(np.array(p[0]), np.array(p[1])))
# ------------------------------------------------------------------ pines: the ones of the photo at their place, others around
def mk(i, k=0, **a): p = pine(100 + i, **a); return plant(f'p{i}', p, bark.m, nee[k])
import natur
KIN, TRK = [], []
for i, a in enumerate((dict(H=16.5, r0=.25, bare=.36, crown=4.4, tufts=26000, dead=44), dict(H=15, r0=.16, bare=.40, crown=3.4, tufts=19000, dead=38), dict(H=14, r0=.15, bare=.34, crown=3.6, tufts=20000, dead=40, lean=.07), dict(H=17, r0=.20, bare=.42, crown=3.9, tufts=23000, dead=36), dict(H=12.5, r0=.10, bare=.36, crown=2.7, tufts=13000, dead=30, lean=.05), dict(H=15.5, r0=.23, bare=.30, crown=4.5, tufts=26000, dead=36, lean=.06))): KIN.append(mk(i, i % 2, needles=15, nl=.12, nw=.0026, **a)); TRK.append(natur.pine.trunk)
YOU = [mk(20 + i, 2, needles=15, nl=.12, nw=.0028, **a) for i, a in enumerate((dict(H=6.5, r0=.06, bare=.08, crown=2.2, tufts=15000, dead=4), dict(H=5., r0=.05, bare=.05, crown=1.9, tufts=12000, dead=2), dict(H=9, r0=.09, bare=.14, crown=2.7, tufts=20000, dead=8)))]
PH = [(-26, 10.4, 5, 1.1), (-22, 14.5, 1, 1.05), (-8.5, 12.6, 1, 1.12), (-3.5, 19.5, 4, 1.1), (4.2, 10.6, 0, 1.12), (13, 19, 4, 1.05), (20, 12.8, 2, 1.08), (17.5, 23, 1, .95), (31, 12, 3, 1.)]
POS = [(at(a, r), k, z) for a, r, k, z in PH]; n = 0
while len(POS) < 230 and n < 30000:
    n += 1; r = 9.9 + 42 * g.random() ** .85; p = at(g.uniform(-180, 180), r); q = math.degrees(math.atan2(p[1], p[0])); da = (VIEW - q + 180) % 360 - 180
    if min(np.hypot(*(p - o[0])) for o in POS) < (2.7 if r < 24 else 2.2) or (abs(da) < 36 and r < 17): continue
    if abs((da - SUN_A + 180) % 360 - 180) < 6 and r < 14: continue
    POS.append((p, int(g.integers(6)), g.uniform(.86, 1.14)))
TR = []
for p, k, z in POS: a = g.random() * 6.283; put(KIN[k], (*p, Z(p) - .06), a, z); np.hypot(*p) < 27 and TR.append((p, k, z, a))
n = 0; YP = []
while len(YP) < 260 and n < 20000: # young, sunny pines fill the space under the crowns
    n += 1; r = 14 + 36 * g.random() ** .85; p = at(g.uniform(-180, 180), r)
    if min(np.hypot(*(p - o)) for o in YP + [q[0] for q in POS]) < 1.7: continue
    YP.append(p); put(YOU[g.integers(3)], (*p, Z(p) - .05), g.random() * 6.283, g.uniform(.75, 1.25))
# ------------------------------------------------------------------ bushes, grass, things on the floor
def bush(seed, w=1., h=1.1, n=7000): q = np.random.default_rng(seed); L, C = [], []; [L.append(bend(q, np.array([*q.normal(0, .10, 2), 0]), unit(np.array([*q.normal(0, .75, 2), 1.])), h * q.uniform(.6, 1.1), 7, .16, .02)[0]) for _ in range(26)]; T_ = np.concatenate([l[2:] for l in L]); c = T_[q.integers(0, len(T_), n)] + q.normal(0, .085, (n, 3)) * [w, w, .8]; c[:, 2] = np.abs(c[:, 2]) + .02; return plant(f'm{seed}', (tubes([(l, np.linspace(.013, .004, len(l))) for l in L], 5), leafcards(q, c, .034, .6, 2.)), wood.m, mast)
BU = [bush(1), bush(2, 1.2, 1.3, 9000), bush(3, .9, .8, 5000)]
for i in range(170):
    r = 10.4 + 26 * g.random() ** .9; a = g.uniform(-180, 180)
    if abs(a) < 13 and r < 15: continue
    p = at(a, r); put(BU[g.integers(3)], (*p, Z(p) - .03), g.random() * 6.283, g.uniform(.7, 1.6))
for a, r, k, z in ((24, 10.6, 1, 1.35), (28, 11.4, 0, 1.4), (15, 13.2, 2, 1.2), (-31, 11.8, 1, 1.1), (-17, 13.4, 2, 1.1)): p = at(a, r); put(BU[k], (*p, Z(p) - .03), a, z)
GR = []
for i, (h, w, n_, m) in enumerate(((.62, .0030, 900, dry), (.45, .0028, 1100, dry), (.75, .0032, 650, dry2), (.30, .0030, 700, dry2))): V, F, r_ = grass(40 + i, n_, 1., h, w, .55); GR.append(mesh(f'g{i}', V, F, m, attr={'rnd': r_}, obj=False))
dens = fbm(512, 2.2, 31); n = 0
for _ in range(19000):
    r = 7.8 + 36 * g.random() ** 1.1; a = g.uniform(-180, 180); p = at(a, r); d = dens[int(p[0] * 6) % 512, int(p[1] * 6) % 512]; lim = np.clip((r - 7.9 - .9 * d) / 2.2, 0, 1) * (.75 + .25 * (d > -.4)) * (1 if r < 19 else .55)
    if g.random() < lim: inst(GR[g.integers(3) if r > 9.5 else 1 + 2 * (g.random() < .5)], (*p, Z(p) - .02), g.random() * 6.283, (g.uniform(.6, 1.1),) * 2 + (g.uniform(.6, 1.15) * (.6 + .4 * lim),)); n += 1
V, F, r_ = grass(60, 26, .22, .20, .0026, .9); tu = mesh('tuft', V, F, dry, attr={'rnd': r_}, obj=False)
for _ in range(520): r = 2.6 + 6.6 * g.random() ** .55; p = at(g.uniform(-180, 180), r); (r > 3.6 or g.random() < .4) and inst(tu, (*p, 0), g.random() * 6.283, g.uniform(.4, 1.1) * min(1, r / 5))
def stick(p, L, r0, seed, z=.02):
    q = np.random.default_rng(seed); P, _ = bend(q, np.array([*p, z]), unit(np.array([*q.normal(0, 1, 2), 0])), L, 9, .12, 0); P[:, 2] = np.clip(P[:, 2], .006, None) * .5 + r0 * .6 + np.array([Z(k) for k in P]); L_ = [(P, np.linspace(r0, r0 * .4, 10))]
    for j in q.integers(2, 9, int(q.integers(1, 4))): B, _ = bend(q, P[j], unit(P[j] - P[j - 1] + np.array([*q.normal(0, .8, 2), .12])), L * .3, 5, .15, -.01); B[:, 2] = np.maximum(B[:, 2], .006); L_.append((B, np.linspace(r0 * .5, r0 * .2, 6)))
    mesh('stick', *tubes(L_, 6), wood.m, smooth=True)
for i in range(75): r = 3.4 + 11 * g.random() ** .7; stick(at(g.uniform(-180, 180), r), g.uniform(.3, 1.5), g.uniform(.004, .013), 200 + i)
for a, r, L, z in ((-14, 8.8, 2.4, .022), (-20, 7.6, 1.6, .016), (35, 9, 2.6, .025), (110, 8.2, 2.2, .02), (-120, 8.6, 2.8, .024)): stick(at(a, r), L, z, int(a + 400))
def blob(seed, n=12): q = np.random.default_rng(seed); th, ph = np.meshgrid(np.linspace(0, np.pi, n), np.linspace(0, 2 * np.pi, 2 * n, endpoint=False), indexing='ij'); d = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], -1).reshape(-1, 3); k = 1 + sum(.14 * np.sin(d @ q.normal(0, 2.4, 3) + q.random() * 6) for _ in range(5)); V = d * k[:, None] * [1, .75, .55]; i = (np.arange(n - 1)[:, None] * 2 * n + np.arange(2 * n)).ravel(); j = (np.arange(n - 1)[:, None] * 2 * n + (np.arange(2 * n) + 1) % (2 * n)).ravel(); return mesh(f'r{seed}', V, np.stack([i, i + 2 * n, j + 2 * n, j], 1), rock.m, smooth=True, obj=False)
RO = [blob(i) for i in range(4)]
for _ in range(46): r = 3.8 + 16 * g.random() ** .8; p = at(g.uniform(-180, 180), r); z = g.uniform(.02, .075) if r < 9 else g.uniform(.05, .28); inst(RO[g.integers(4)], (*p, Z(p) + z * .15), g.random() * 6.283, z)
cone = M('cone', .8, .2, lin((116, 82, 54))); t = np.linspace(0, 1, 150); a = t * 2.39996 * 150; rr = .024 * np.sin(np.pi * (.12 + .86 * t)) ** .8; c = np.c_[t * .085, rr * np.cos(a), rr * np.sin(a)]; o = np.c_[np.full(150, -.004), .010 * np.cos(a), .010 * np.sin(a)]; w = np.c_[np.zeros(150), -.006 * np.sin(a), .006 * np.cos(a)]; V = np.stack([c - w - o, c + w - o, c + o * 1.1 + w * .7, c + o * 1.1 - w * .7], 1).reshape(-1, 3); cm = mesh('cone', V, np.arange(600).reshape(-1, 4), cone.m, obj=False)
for _ in range(60): r = 2.6 + 9 * g.random() ** .7; p = at(g.uniform(-180, 180), r); inst(cm, (*p, Z(p) + .022), g.random() * 6.283, g.uniform(.8, 1.2))
# ------------------------------------------------------------------ hill behind (right of the middle in the photo) and lower ones around
hill = M('hill', .95, .05); hill.color(hill.mix(lin((84, 100, 70)), lin((132, 134, 98)), hill.noise(.05, 6, .42, .6)))
c = g.normal(0, 1, (900, 3)); c = c / np.linalg.norm(c, axis=1, keepdims=True) * g.uniform(.6, 1, (900, 1)) * [2.6, 2.6, 2.4] + [0, 0, 2.6]; hm = [mesh('hc', *leafcards(g, c * z, .55)[:2], leafmat(f'hl{i}', *cc, .35, .1), attr={'rnd': np.repeat(g.random(900), 4)}, obj=False) for i, (z, cc) in enumerate(((1, ((82, 104, 62), (124, 140, 84))), (1.2, ((96, 116, 66), (138, 150, 90)))))]
hills = [(30, 210, 95, 46), (62, 250, 120, 58), (-70, 260, 110, 30), (150, 240, 120, 38), (-140, 280, 130, 34)]
hf = lambda x, y: sum(h * np.exp(-((x - at(a, d)[0]) ** 2 + (y - at(a, d)[1]) ** 2) / (2 * (w * .5) ** 2)) for a, d, w, h in hills)
plane('hill', -420, 420, -420, 420, 0, hill.m, None, 120, lambda X, Y: hf(X, Y) * np.clip((np.hypot(X, Y) - 85) / 40, 0, 1) - 1.5 + 5 * np.clip((np.hypot(X, Y) - 85) / 60, 0, 1) - 4 * (np.hypot(X, Y) < 86))
for _ in range(2600):
    a, r = g.uniform(0, 6.283), g.uniform(92, 330); x, y = r * math.cos(a), r * math.sin(a); z = float(hf(x, y)); (z > 4 or g.random() < .3) and inst(hm[g.integers(2)], (x, y, z * np.clip((r - 85) / 40, 0, 1) - 1.5 + 5 * np.clip((r - 85) / 60, 0, 1)), a, g.uniform(.7, 1.5))
# ------------------------------------------------------------------ light
def sky(w=2048):
    d = world_dirs(w); el = np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1))); an = np.degrees(np.arccos(np.clip(d @ sd.astype(np.float32), -1, 1))); e = np.clip(el, 0, 90)[..., None]; hor, top = np.array([.98, 1.0, 1.02]), np.array([.40, .58, .84]); t = 1 - np.exp(-e / 34); c = hor * (1 - t) + top * t; c = c * (1 + 1.1 * np.exp(-an / 26)[..., None]) + np.array([1., .95, .82]) * (.9 * np.exp(-an / 9) + 5 * np.exp(-an / 2.2))[..., None]
    x, y = d[..., 0] / np.maximum(d[..., 2] + .15, .08), d[..., 1] / np.maximum(d[..., 2] + .15, .08); f = fbm(2048, 2.2, 7, 2); cl = cv2.remap(f, ((x * .6 + 5) * 200 % 2047).astype(np.float32), ((y * .6 + 5) * 200 % 2047).astype(np.float32), cv2.INTER_LINEAR); cl = np.clip(cl * .5 + .1, 0, 1)[..., None] * np.clip(e / 10, 0, 1); c = c * (1 - .4 * cl) + np.array([1.05, 1.05, 1.05]) * .4 * cl; c = np.where(el[..., None] < 0, np.array([.16, .16, .10]), c); write_hdr(W + 'sky.hdr', c)
sky(); world_image(W + 'sky.hdr', .85); sun(sd, 10.5, (1., .91, .76), .53)
# ------------------------------------------------------------------ proxy, picture
FAR = 27.
def proxy():
    P = []; rs = np.r_[0, 4, 8.6, np.linspace(10, FAR + 1, 14)]; k = 48; a = np.linspace(0, 2 * np.pi, k, endpoint=False); V = [(0, 0, 0)]; F3, F4 = [], []
    for r in rs[1:]: V += [(r * math.cos(t), r * math.sin(t), float(hz(np.array(r * math.cos(t)), np.array(r * math.sin(t))))) for t in a]
    F3 = np.array([(0, 1 + i, 1 + (i + 1) % k) for i in range(k)]); F4 = np.array([(1 + j * k + i, 1 + (j + 1) * k + i, 1 + (j + 1) * k + (i + 1) % k, 1 + j * k + (i + 1) % k) for j in range(len(rs) - 2) for i in range(k)]); P.append(mesh('g', V, [F3, F4]))
    for p, kd, z, rz in TR:
        L, r = TRK[kd]; i = np.searchsorted(L[:, 2], 8.5); L, r = L[:i:2].copy(), r[:i:2]; V, F = tubes([(L, r * 1.04)], 8); c_, s_ = math.cos(rz), math.sin(rz); V = np.c_[V[:, 0] * c_ - V[:, 1] * s_, V[:, 0] * s_ + V[:, 1] * c_, V[:, 2]] * z + [*p, Z(p) - .06]
        q = V[F]; nrm = np.cross(q[0, 1] - q[0, 0], q[0, 2] - q[0, 0]); cen = L[:2].mean(0) * z; out = q[0].mean(0) - np.r_[p, 0] - [cen[0] * c_ - cen[1] * s_, cen[0] * s_ + cen[1] * c_, 0]; P.append(mesh('t', V, F if nrm[:2] @ out[:2] > 0 else F[:, ::-1]))
    os.makedirs(kit.ROOT + 'static/places/forest', exist_ok=True); bpy.context.view_layer.update(); kit.export_proxy(P, kit.ROOT + 'static/places/forest/place.glb'); print('proxy triangles', sum(len(p.vertices) - 2 for o in P for p in o.data.polygons)); [bpy.data.objects.remove(o) for o in P]
def finish():
    x = read_exr(W + f'r{width}.exr'); x = bloom(x, .10, (4, 18, 80), 12); x = lift(x, .5, .08); d = curve(x, 1.25, .003, .60, 5.); d = grade(d, .97, 1.14, .40, (1.0, 1., .99)); k = np.clip((d[..., 1] - np.maximum(d[..., 0], d[..., 2])) / .12, 0, 1)[..., None]; y = (d @ np.array([.3, .59, .11], np.float32))[..., None]; d = d * (1 - k) + k * np.clip((y + (d - y) * .72) * np.array([1.09, 1.0, 1.06], np.float32) + .012, 0, 1); b = cv2.GaussianBlur(d, (0, 0), 1.0 * width / 4096 + .3); save(W + 'pano.png', np.clip(d + (d - b) * .4, 0, 1), .007)
    kit.finish('forest', W + 'pano.png', dict(id='forest', name='Pine forest', eye=[0, 1.5, 0], far=FAR, gain=1.1, shadow=.82, sun=dict(dir=kit.app_dir(sd), color=[1, .93, .80], intensity=2.6), lights=[dict(dir=kit.app_dir(sd), size=1.6, color=[1, .94, .82], power=70)], view=dict(pos=[4.6, 1.2, 5.2], target=[0, .62, 0]), start='light'))
if stage in ('all', 'proxy', 'render'): kit.pano_cam(); proxy()
s.cycles.adaptive_threshold = .035; s.cycles.adaptive_min_samples = 8
if stage in ('all', 'render'): kit.render(W + f'r{width}', width, spp, exr=True)
if stage != 'proxy': finish()
