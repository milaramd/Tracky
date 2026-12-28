"""River, night: the same river lit by the city. python3 river-night.py [width] [samples]"""
import sys; sys.path.insert(0, '/home/claude/e46/tools/places')
from river_lib import *
ID = 'river-night'; W = int(sys.argv[1]) if len(sys.argv) > 1 else 1024; SPP = int(sys.argv[2]) if len(sys.argv) > 2 else 16; WK = kit.ROOT + f'work/places/{ID}/'; os.makedirs(WK, exist_ok=True); os.makedirs(kit.ROOT + f'static/places/{ID}', exist_ok=True)
s = kit.reset(); Z = -.03; g = np.random.default_rng(2)
# ---- sky: grey night sky with a low cloud bank lit by the city, and the photo's big lit cloud
SW = 3072; D, el, _ = dirs(SW); e = el[..., None]; key = lin([[60, 58, 62], [176, 152, 136], [150, 138, 134], [122, 118, 124], [92, 92, 104], [76, 79, 92], [58, 62, 74], [40, 43, 54]]); xs = [-90, 0, 4, 9, 16, 26, 45, 90]
sky = np.stack([np.interp(el[:, 0], xs, key[:, i]) for i in range(3)], 1).astype(np.float32)[:, None] * np.ones((1, SW, 1), np.float32); az = np.arctan2(D[..., 1], D[..., 0]).astype(np.float32)
cityw = (np.clip(np.cos(az - math.radians(120)), 0, 1) ** 2 + .8 * np.clip(np.cos(az - math.radians(190)), 0, 1) ** 4)[..., None]; sky *= (.62 + .38 * np.clip(cityw, 0, 1.1)) ; sky += lin([150, 108, 70]) * .45 * cityw * np.exp(-np.abs(e) / 3.5)
def cloudbank(az):
    cyx = az * 9; bank = fbm(cyx * .30, el * .16, 4, 8, .56); big = fbm(cyx * .11, el * .03, 9, 3); edge = 8.5 + 9 * (big - .42) + 9 * (bank - .5)      # upper edge of the low bank
    m = np.clip((edge - np.abs(el)) / 1.2, 0, 1); puff = fbm(cyx * .55 + 3 * bank, el * .34 + 2 * bank, 14, 8, .55); lit = np.clip(.5 + 2.4 * (puff - .5) + .06 * (edge - np.abs(el) < 1.8), .05, 1.2)[..., None]
    return m.astype(np.float32), lit.astype(np.float32)
m, lit = cloudbank(az); wr = np.clip((az - (np.pi - .33)) / .33, 0, 1); wr = wr * wr * (3 - 2 * wr); m2, lit2 = cloudbank(az - 2 * np.pi); m = m * (1 - wr) + m2 * wr; lit = lit * (1 - wr[..., None]) + lit2 * wr[..., None]; del m2, lit2, wr      # closes the circle without a seam
bc = lin([102, 97, 102]) * (1 - np.clip(lit, 0, 1)) + lin([186, 170, 160]) * lit; bc *= .7 + .4 * np.clip(cityw, 0, 1); sky = sky * (1 - .8 * m[..., None]) + bc * .8 * m[..., None]
zz = np.abs(D[..., 2]) + .1; hx, hy = D[..., 0] / zz, D[..., 1] / zz; q = fbm(hx * .4, hy * .4, 3, 4); hi = np.clip((fbm(hx * .7 + 2 * q, hy * 1.7 + 3 * q, 6, 7, .56) - .5) * 4, 0, 1) * np.clip((el - 9) / 10, 0, 1); sky = sky * (1 - .35 * hi[..., None]) + lin([120, 116, 122]) * .35 * hi[..., None]
c = cv2.imread(TEX + 'cloud.png', -1); al = c[..., 3].astype(np.float32) / 255; col = (lin(c[..., 2::-1]) * al[..., None]).astype(np.float32)
def put(azc, elc, wd, k=1., flip=False):
    """cloud centred on azimuth azc / elevation elc (degrees), wd degrees wide"""
    global sky
    da = (np.degrees(az) - azc + 180) % 360 - 180; u = (.5 - da / wd * np.cos(np.radians(elc))) * c.shape[1]; v = (.5 * c.shape[0] - (el - elc) / wd * c.shape[1]); u = c.shape[1] - 1 - u if flip else u
    A_ = cv2.remap(al, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR, borderValue=0)[..., None]; C_ = cv2.remap(col, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR, borderValue=(0, 0, 0)); sky = sky * (1 - A_) + C_ * k
put(101, 14, 33, 1.08)
world(sky, None); import gc; del sky, D, el, e, zz, hx, hy, q, hi, lit, bc, m, az, cityw; gc.collect()

SDF, EXT, GP = slab((4.7, 4.5), 1.9, .5); gm = ground(SDF, EXT, (.006, .006, .008), conc=(.165, .17, .175), puddle=.24, ripple=.0022, mirror=(.93, .93, .96)); mesh('ground', [(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)], [(0, 1, 2, 3)], gm); P = []
def pw(*a, **k): o = wall(*a, **k); P.append((o, True)); return o
NT = (.24, .125, .065)                        # turns the blue-hour textures into sodium-lit night
def nite(n, tex, k=1., d=.55): return photo(n, tex, k, d, NT, sat=.75)
main, block, side, rome, conc = (nite(n, n) for n in ('main', 'block', 'side', 'rome', 'conc')); cop = plain('coping', (.17, .15, .13), .85, var=.3, scale=2); steel = plain('steel', (.13, .085, .065), .6, var=.25, scale=.5, emit=.05, ecol=(.35, .2, .13)); rail = plain('railm', (.12, .11, .1), .5); wire = plain('wire', (.02, .018, .018), .6); bark = plain('bark', (.03, .025, .02), .9); dry = plain('dry', (.2, .15, .09), .9); dk = plain('dk', (.012, .016, .01), .9); dk2 = plain('dk2', (.025, .028, .014), .9); soil = plain('soil', (.03, .026, .02), .95, var=.4, scale=1)
# ---- far bank (motif of the photo with the cloud): sloped lining with pieces, low wall, dark growth
FB = curve([(15.5, 19), (13.5, 24.5), (6, 28.5), (-8, 30.5), (-30, 32.5), (-60, 38), (-110, 56), (-170, 85)], .8)[::-1]      # left to right
FB = curve(FB[::-1], .8); slope = photo('slope', 'n_slope', 1.5, .6); SL = [(0, Z), (5.6, 2.1)]; f = FB[::1]; P.append((band('far', f, [(0, Z), (-5.6, 2.1)], slope, 70, .1), True)); P.append((band('farw', f, [(-5.6, 2.05), (-5.6, 3.1)], conc, 100, .2), True)); mesh('soil', [(*(p), 0) for p in ()] or [(-200, 120, 3), (-60, 44, 3.05), (0, 36, 3.05), (22, 31, 3.05), (200, 36, 3), (200, 200, 3)], [(0, 1, 2, 3, 4, 5)], soil)
def on_slope(x0, x1, m, h0=.02, h1=1.):
    """painted piece lying on the sloped lining of the far bank"""
    yb = lambda x: np.interp(x, FB[::-1, 0], FB[::-1, 1]) - .06; f = lambda x, h: (x, yb(x) + 5.6 * h, .03 + 2.12 * h); mesh('piece', [f(x0, h0), f(x1, h0), f(x1, h1), f(x0, h1)], [(0, 1, 2, 3)], m, [(0, 0), (1, 0), (1, 1), (0, 1)])
on_slope(-19, -8.5, photo('low', 'n_low', 1.35, .6), .0, 1.02); on_slope(1.2, 8.2, nite('nuest', 'nuest', 1.1), .1, .95); on_slope(-44, -24, nite('upper', 'upper', 1.), .05, .98)
for i in range(90): x = -78 + i * 1.12 + g.normal(0, .4); y = np.interp(x, FB[::-1, 0], FB[::-1, 1]) + 6.5 + g.uniform(.3, 5); r = g.choice([.8, 1.3, 2., 2.8], p=[.35, .33, .22, .1]); shrub((x, y, 2.7), r, dk if g.random() < .7 else dk2, i, int(1300 * r), (.07, .19), 1.1)
for i, (x, y, h) in enumerate([(-7, 41, 5.6), (-26, 43, 5), (-28.5, 44, 3.6), (22, 44, 5), (-48, 46, 6)]): palm((x, y, 2.9), h, bark, dk, i)
for i, (x, y, h) in enumerate([(-16, 40, 5), (-18, 41, 6), (3, 41, 6), (-36, 44, 8), (-55, 50, 9)]): tree((x, y, 3), h, bark, i + 3, depth=8, leaf=dk, leaves=.5)
reeds([(1.5 + i * 1.3, 35.5 + g.uniform(0, 2), 3) for i in range(14)], dry, (1., 2.1), 45, spread=.7)
cont = [plain('k%d' % i, c, .65, var=.22, scale=.5, ribs=.45) for i, c in enumerate([(.42, .2, .08), (.36, .27, .17), (.09, .085, .085), (.28, .12, .06), (.3, .3, .28)])]
def stack(x, y, nx, hs, rot=0, z0=3, seed=0):
    q = np.random.default_rng(seed); c_, s_ = math.cos(rot), math.sin(rot)
    for i in range(nx):
        for k in range(hs[i % len(hs)]):
            u = i * 12.4 + q.normal(0, .1); o = box('cont', (x + u * c_, y + u * s_, z0 + 1.3 + k * 2.6), (12.2, 2.5, 2.58), cont[q.choice(5, p=[.26, .28, .18, .14, .14])], rot)
stack(9, 62, 5, [4, 3, 4, 5, 5], -.06, 3, 3); stack(12, 66, 5, [3, 5, 5, 4, 6], -.06, 3, 4); stack(-3, 60, 1, [3], 1.45, 3, 5); stack(-66, 74, 3, [3, 4, 3], .1, 3, 8)
for x, y, p in ((14, 50, 2600), (32, 48, 3000), (52, 46, 3000), (-60, 60, 1500)): light((x, y, 13), (1, .6, .3), p, .4)
# bright yard low on the left (blown out in the photo), sheds
yard = glow('yard', (1, .95, .82), 7); yard2 = glow('yard2', (1, .75, .45), 1.6); LG = []
for x, y, w, h, k in ((-27, 82, 13, 1.6, 0), (-13, 84, 7, 1.2, 0), (-39, 84, 8, 2.2, 1), (-8, 80, 5, 2.4, 1), (3, 86, 3, .8, 0)): box('yard', (x, y, 5.6 + h / 2), (w, .5, h), yard if not k else yard2)
shed = plain('shed', (.2, .19, .17), .7, var=.2, scale=.3, ribs=.5); box('hall', (-4, 92, 6), (26, 14, 6), shed, .05); box('hall', (-48, 96, 7), (40, 16, 8), shed, .05)
for x, y, z in ((-31, 80, 9.8), (-21, 80, 10.6), (-11, 78, 13), (4, 80, 8.5), (-44, 80, 9.)): LG.append(np.array([x, y, z], float))
wh = glow('wh', (1, .96, .86), 60); od = glow('od', (1, .55, .2), 45); red = glow('red', (1, .06, .03), 30)
def bulb(p, mat, r=.22): bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=p, segments=12, ring_count=8); bpy.context.object.data.materials.append(mat)
for i, p in enumerate(LG): bulb(p, wh if i % 3 else od); struts('pole', [((p[0], p[1], 3), p, .06)], steel)
# ---- right bank: the graffiti piers of the other night photo, bright factory behind
A0, B0 = np.array([15.6, 18.6]), np.array([20.6, -10.6]); dv = (B0 - A0) / np.linalg.norm(B0 - A0); nv = np.array([dv[1], -dv[0]]); nv = nv if nv @ A0 < 0 else -nv; at = lambda s_, o=0: A0 + dv * s_ + nv * o; T = np.linalg.norm(B0 - A0); pm = [photo('p%d' % i, n, 1.35, .7) for i, n in enumerate(('n_pier2', 'n_pier3', 'n_pier'))]; pa = [(photo(n, n, 1.4, .7), w) for n, w in (('n_tk', 3.7), ('n_ma', 3.9), ('n_al', 4.3))]
t = 0; seq = [('p', 0), ('g', 0), ('p', 1), ('g', 1), ('p', 2), ('g', 2), ('p', 0), ('c', 0), ('p', 1), ('c', 1), ('p', 2)]; HP = 3.9; pd = plain('pierd', (.05, .038, .03), .9, var=.3)
for k, i in seq:
    w = 2.1 if k == 'p' else pa[i][1] if k == 'g' else 3.4
    if k == 'p':
        o = .9; pw('pier', at(t, o), at(t + w, o), Z, HP, pm[i], lean=.03); wall('ps', at(t), at(t, o), Z, HP, pd); wall('ps', at(t + w, o), at(t + w), Z, HP, pd); ca, cb = at(t - .12, o + .15), at(t + w + .12, o + .15); cc_, cd = at(t + w + .12, -.3), at(t - .12, -.3)
        mesh('cap', [(*ca, HP), (*cb, HP), (*cc_, HP), (*cd, HP), (*(ca + cc_) / 2 * .4 + ca * .6, HP + .28), (*(cb + cd) / 2 * .4 + cb * .6, HP + .28), (*cc_, HP + .3), (*cd, HP + .3)] if False else [(*ca, HP), (*cb, HP), (*cc_, HP), (*cd, HP), (*ca, HP + .22), (*cb, HP + .22), (*cc_, HP + .3), (*cd, HP + .3)], [(0, 1, 5, 4), (4, 5, 6, 7), (1, 2, 6, 5), (3, 0, 4, 7), (0, 3, 2, 1)], cop)
    else: P.append((wall('pan', at(t), at(t + w), Z, HP - .15, pa[i][0] if k == 'g' else conc, *((0, 1) if k == 'g' else (.2 + i * .1, .234 + i * .1))), True)); mesh('apr', [(*at(t), .22), (*at(t + w), .22), (*at(t + w, 1.3), Z), (*at(t, 1.3), Z)], [(0, 1, 2, 3)], cop)
    t += w
print('pier wall', t, T); E1 = at(t)
band('top', np.array([at(0), at(t)]), [(0, HP - .15), (0, HP + .02), (3, HP + .05)], cop, 10, smooth=False); mesh('soilr', [(*at(-2, -1), 3.6), (*at(t, -1), 3.6), (70, -40, 3.6), (200, -40, 3.6), (200, 34, 3.6), (30, 32, 3.6)], [(0, 1, 2, 3, 4, 5)], soil)
for i in range(46): p = at(g.uniform(-2, t + 6), -g.uniform(3, 16)); r = g.choice([.7, 1.1, 1.7], p=[.45, .4, .15]); shrub((*p, 3.5), r, dk if g.random() < .6 else dk2, 300 + i, int(1300 * r), (.07, .18), 1)
for i, s_ in enumerate((-1, 23, 27)): tree((*at(s_, -9), 3.5), 7, bark, 40 + i, dk, depth=8, leaves=.6)
fac = plain('fac', (.7, .7, .58), .8, emit=.9, ecol=(.8, .84, .5), var=.05); facd = plain('facd', (.6, .6, .5), .8, emit=.42, ecol=(.8, .84, .5)); win = plain('win', (.02, .022, .025), .2); F0 = np.array([64., 8]); FL = []
def fbox(x, y, z, sx, sy, sz, m_): box('f', (F0[0] + x, F0[1] + y, z), (sx, sy, sz), m_, .12)
fbox(0, 0, 7.6, 20, 34, 8, fac); fbox(-3, 6, 12.2, 12, 12, 1.4, fac); fbox(4, -6, 12, 6, 8, .9, facd)
for j, z in enumerate((9.2, 6.2)):
    for i in range(14): fbox(-10.1 + .12 * (16 - i * 2.4) * -1 * 0, -15.6 + i * 2.4, z, .3, 1.9, 1.1, win)
for y in (-15, -7, 1, 8, 15): p = np.array([F0[0] - 11.4 - .12 * y * -1 * -1, F0[1] + y, 11.9]); FL.append(p); bulb(p, wh, .24)
FL.append(np.array([F0[0] - 6, F0[1] + 20, 14.])); bulb(FL[-1], od, .3)
mst = np.array([55, -14, 3.]); struts('mast', [(mst + [dx, dy, 0], mst + [dx, dy, 9], .06) for dx in (-.5, .5) for dy in (-.5, .5)] + [(mst + [-.5, -.5, z], mst + [.5, .5, z + 1], .04) for z in range(9)], steel); RD = mst + [0, 0, 9.5]; bulb(RD, red, .3)
# ---- behind: the graffiti wall of the blue-hour photo, now at night
pw('main', (10.2, -18.2), (-2.3, -17.4), Z, 5.2, main); pw('block', (12.6, -18.1), (10.2, -18.2), Z, 5.2, block); pw('side', (14.2, -16.6), (12.6, -18.1), Z, 5.2, side); band('cop', [(14.3, -16.5), (12.6, -18), (10.2, -18.1), (-2.3, -17.3), (-2.4, -26)], [(0, 5.12), (.08, 5.12), (.08, 5.32), (-.6, 5.32)], cop, 10, smooth=False)
pw('wing', (-2.3, -17.4), (-2.3, -19.2), Z, 5.2, conc, .5, .52); pw('rome', (-2.3, -19), (-17.3, -19.6), Z, 2.2, rome); L3 = curve([(-17.3, -19.6), (-40, -22), (-80, -32), (-130, -52)], 3); P.append((band('back2', L3, [(0, Z), (0, 2.2)], conc, 100, .1), True)); band('cop3', [(-2.3, -18.95), (-17.3, -19.55), (-40, -21.95), (-80, -31.9)], [(0, 2.16), (.05, 2.16), (.05, 2.3), (-.45, 2.3)], cop, 10, smooth=False)
NK = curve([E1, (20.2, -13.6), (17, -16), (14.3, -16.6)], .5); P.append((band('corner', NK, [(0, Z), (2.2, .8), (4.5, 2.2), (8, 3.6)], slope, 70, .5), True))
mesh('soilb', [(-130, -52, 2.2), (-40, -22.2, 2.2), (-2.3, -19.2, 2.2), (-2.3, -30, 2.4), (-40, -90, 3), (-130, -90, 3)], [(0, 1, 2, 3, 4, 5)], soil); mesh('soilb2', [(-2.3, -17.5, 5.18), (12.6, -18.2, 5.18), (14.2, -19, 5.1), (30, -60, 5), (30, -90, 5), (-2.3, -90, 5)], [(0, 1, 2, 3, 4, 5)], soil)
railing([(14.2, -17), (12.5, -18.5), (-2.1, -17.7)], 5.3, rail, 1.15, .15, .014)
for i in range(60): x = -80 + i * 1.7 + g.normal(0, .5); y = np.interp(x, [-80, -40, -17, 0, 40], [-35, -25, -23, -23, -26]) - g.uniform(0, 5); r = g.choice([.8, 1.3, 2., 2.7], p=[.3, .3, .25, .15]); shrub((x, y, 2.2 if x < -3 else 5.1), r, dk if g.random() < .6 else dk2, 500 + i, int(1300 * r), (.07, .18), 1.1)
for i, (x, y, h) in enumerate([(-9, -26, 7), (-26, -28, 5.5), (-29, -29, 4)]): palm((x, y, 2.3), h, bark, dk, 60 + i)
for i, (x, y, h) in enumerate([(3, -25, 7), (-20, -30, 9), (-46, -34, 9), (22, -26, 8)]): tree((x, y, 2.4 if x < 0 else 5), h, bark, 70 + i, dk, depth=8, leaves=.35)
sod = glow('sodium', (1, .55, .2), 60); LP = [lamp((6, -20.5, 5.2), 5.5, rail, sod, (0, 1.6), (1, .56, .22), 1500, .16), lamp((-12, -22.5, 2.2), 7.5, rail, sod, (0, 1.6), (1, .56, .22), 1300, .16), lamp((-34, -24.5, 2.2), 7.5, rail, sod, (0, 1.6), (1, .56, .22), 1100, .16), lamp((*at(12, -4), 3.6), 7, rail, sod, tuple(nv * 1.8), (1, .58, .26), 1300, .16)]
# downriver on the left: bridge and city lights
br = plain('bridge', (.09, .08, .08), .8)
for i in range(9): box('pile', (-175, -75 + i * 22, 3), (2.4, 2.4, 7), br)
box('deckb', (-175, 0, 7.2), (9, 260, 1.5), br); railing([(-171, -110), (-171, 110)], 8, br, 1.1, 1.5, .05); BL = [np.array([-172., y, 14.]) for y in (-62, -36, -10, 16, 42, 68)]
for p in BL: bulb(p, od, .35); struts('p', [(p - [0, 0, 6.5], p, .08)], br)
sil = glow('sil', lin([44, 40, 42]), 1); tiny = [glow('t%d' % i, c, 14) for i, c in enumerate([(1, .7, .35), (1, .9, .7), (.8, .9, 1)])]
for i in range(76): a = math.radians(130 + i * 1.35 + g.normal(0, .5)); r = 265 + g.normal(0, 12); h = g.choice([5, 7, 9, 14, 20], p=[.3, .3, .2, .13, .07]) + g.uniform(0, 2); box('sil', (r * math.cos(a), r * math.sin(a), h / 2), (g.uniform(8, 26), g.uniform(8, 26), h), sil, a)
for i in range(110): a = math.radians(g.uniform(130, 230)); r = 245; bulb((r * math.cos(a), r * math.sin(a), 1.5 + g.gamma(2, 2.2)), tiny[g.choice(3, p=[.6, .28, .12])], g.uniform(.1, .28))
T1 = pylon((12.5, 52, 3), 33, 6.6, .25, steel, ((.6, .2), (.76, .2), (.9, .15)), False, .085); T5 = pylon((44, -20, 3.6), 38, 8, 1.3, steel, r=.1); T6 = pylon((-75, 92, 3), 36, 7.5, .3, steel, r=.1); T7 = pylon((-72, -40, 3), 38, 8, .9, steel, r=.1); T8 = pylon((100, 60, 3), 38, 8, .9, steel, r=.1); T9 = pylon((4, -95, 5), 38, 8, 1.4, steel, r=.1); T10 = pylon((-150, 20, 0), 38, 8, 1.5, steel, r=.1)
W_ = []
for a, b in ((T6, T1), (T1, T8), (T7, T9), (T9, T5), (T5, T8), (T7, T10), (T10, T6)): W_ += list(zip(a, b))
wires(W_, wire, .032, .03)
# ---- render and finish
P.append((ring([(-170, 91), (-110, 62), (-60, 43.9), (-30, 38.3), (-8, 36.3), (6, 34.3), (14, 29), (16, 18.6), (21, -10.6), (22.6, -16), (18, -20.6), (13.6, -18.9), (12.6, -18.3), (10.2, -18.35), (-2.3, -17.55), (-2.6, -19.15), (-17.3, -19.75), (-40, -22.1), (-80, -32.1), (-130, -52.1)]), True)); camera(); go = mesh('gproxy', [(x, y, 0) for x, y in GP], [tuple(range(len(GP)))]); P.append((skirt(GP), False)); proxy([(go, False)] + P, kit.ROOT + f'static/places/{ID}/place.glb'); bpy.data.objects.remove(go); kit.render(WK + 'r', W, SPP, exr=True)
i = read_exr(WK + 'r.exr'); fl = lambda p, c_, sz, k, st=0: flare(i, np.array(p) - [0, 0, 1.5], c_, sz, k, st)
for p in FL[:5]: fl(p, (1, .97, .75), .7, .9, .22)
fl(FL[5], (1, .6, .25), .8, .9, .15); fl(RD, (1, .05, .03), .5, .7)
for p in LP: fl(p, (1, .5, .16), .9, 1., .08)
for n, p in enumerate(LG): fl(p, (1, .93, .8) if n % 3 else (1, .55, .2), .6, .8, .1)
for x in (-32, -26, -20, -13): fl((x, 82, 6.4), (1, .92, .78), 1.4, .5)
for p in BL: fl(p, (1, .55, .2), .35, .6)
grain = np.random.default_rng(1).normal(0, 1.5, i.shape[:2])[..., None]; cv2.imwrite(WK + 'pano.png', np.clip(srgb(i) + grain, 0, 255).astype(np.uint8)[..., ::-1])
L = lambda p, sz, c_, k: dict(dir=to_app(np.array(p) - [0, 0, 1.5]), size=sz, color=c_, power=k)
kit.finish(ID, WK + 'pano.png', dict(id=ID, name='River, night', eye=[0, 1.5, 0], far=140, gain=1.6, shadow=.9, sun=dict(dir=to_app(LP[0]), color=[1, .62, .32], intensity=.9),
    lights=[L(p, 1.6, [1, .58, .25], 45) for p in LP] + [L(p, 1.1, [1, .97, .8], 40) for p in FL[:5]] + [L((-23, 82, 6.4), 3.2, [1, .93, .8], 22), L(FL[5], 1.1, [1, .6, .3], 25)], view=dict(pos=[3.6, .5, 4.7], target=[0, .62, 0]), start='light'))
