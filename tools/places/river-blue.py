"""River, blue hour. python3 river-blue.py [width] [samples] [final]"""
import sys; sys.path.insert(0, '/home/claude/e46/tools/places')
from river_lib import *
from river_lib import ln as link
ID = 'river-blue'; W = int(sys.argv[1]) if len(sys.argv) > 1 else 1024; SPP = int(sys.argv[2]) if len(sys.argv) > 2 else 16; WK = kit.ROOT + f'work/places/{ID}/'
s = kit.reset(); bpy.context.preferences.filepaths.use_relative_paths = False
Z = -.03                                      # water level = ground level, walls start a little below

# ---- sky: colours measured in the photo, dusk glow downriver (left) invented
D, el, _ = dirs(2560); e = el[..., None]; t = np.interp(el[:, 0], [-90, 0, 5, 10, 18, 26, 45, 90], np.arange(8)); key = lin([[120, 132, 172], [128, 142, 184], [131, 150, 195], [133, 158, 205], [132, 164, 214], [133, 170, 222], [131, 171, 224], [96, 138, 202]]); sky = np.stack([np.interp(t, np.arange(8), key[:, i]) for i in range(3)], 1)[:, None] * np.ones((1, 2560, 1), np.float32)
az = np.arctan2(D[..., 1], D[..., 0]); dg = np.cos(az - math.radians(192))[..., None]; up = np.clip(D[..., 2:3], 0, 1); g1 = np.clip(dg * .5 + .5, 0, 1) ** 5 * np.exp(-(np.abs(e) / 7.5) ** 1.3); g2 = np.clip(dg * .5 + .5, 0, 1) ** 2.5 * np.exp(-(np.abs(e) / 20) ** 1.5)
sky = sky * (1 - .55 * g2) + .55 * g2 * lin([206, 160, 176]); sky = sky * (1 - .85 * g1) + .85 * g1 * lin([255, 176, 122]); sky *= 1 - .22 * np.clip(-dg, 0, 1) * np.exp(-np.abs(e) / 25)
zz = np.abs(D[..., 2]) + .11; x, y = D[..., 0] / zz, D[..., 1] / zz; q = fbm(x * .5, y * .5, 3, 4); c1 = fbm(x * .8 + q * 3, y * 2.6 + q * 4 + .3 * x, 5, 8, .55); c2 = fbm(x * 3 + q * 2, y * 6 + q * 3, 8, 6, .6); cl = np.clip((c1 - .5) * 5, 0, 1) * np.clip((c2 - .3) * 2.6, .25, 1); cover = np.clip((q - .44) * 5, 0, 1); cl = (cl * (.25 + .75 * cover) * np.clip((el - 1) / 9, 0, 1))[..., None]
warm = np.clip(dg * .5 + .5, 0, 1) ** 2 * np.exp(-np.abs(e) / 28); cc = lin([178, 186, 214]) * (1 - warm) + lin([255, 186, 160]) * warm; sky = sky * (1 - .55 * cl) + cc * .55 * cl
world(sky, WK + 'sky.exr')

# ---- ground and water
SDF, EXT, GP = slab((4.7, 4.5), 1.9, .5); gm = ground(SDF, EXT, ripple=.0012); mesh('ground', [(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)], [(0, 1, 2, 3)], gm)
E_, D_ = .92, .0; P = []                      # P = proxy geometry (object, mirrored too?)
def pw(*a, **k): o = wall(*a, **k); P.append((o, True)); return o
main, block, side, rome, conc = (photo(n, n, .95, .25) for n in ('main', 'block', 'side', 'rome', 'conc')); cop = plain('coping', (.2, .22, .26), .8, var=.3, scale=2); steel = plain('steel', (.055, .06, .085), .55, var=.25, scale=.5); rail = plain('railm', (.12, .14, .18), .5); wire = plain('wire', (.02, .022, .035), .6); bark = plain('bark', (.045, .04, .042), .9); dry = plain('dry', (.17, .13, .085), .9)
# graffiti wall with door block (photo), upper wall behind, lower wall with the big black letters (photo)
pw('main', (-2.5, 27), (10, 25), Z, 5.2, main); pw('block', (-4.9, 26.6), (-2.5, 27), Z, 5.2, block); pw('side', (-6.2, 28.8), (-4.9, 26.6), Z, 5.2, side)
band('cop', [(-6.3, 28.9), (-4.95, 26.5), (-2.5, 26.9), (12.2, 24.55)], [(0, 5.12), (-.08, 5.12), (-.08, 5.32), (.6, 5.32)], cop, 10, smooth=False)
pw('upper', (-28, 37), (-6, 31), 2, 5.2, photo('upper', 'upper', .92, .2)); wall('ledge', (-28, 37), (-6, 31), -.1, 2.02, plain('dark', (.02, .02, .02))); band('cop2', [(-60, 46), (-28, 36.9), (-6, 30.9)], [(0, 5.12), (-.1, 5.12), (-.1, 5.3), (.6, 5.3)], cop, 10, smooth=False); pw('upper2', (-60, 46), (-28, 37), Z, 5.2, conc, .3, .75)
LO = [(-16.8, 23.4), (-6, 28.4)]; pw('rome', *LO, Z, 2.2, rome); band('cop3', [(-22.5, 22.9), (-16.8, 23.3), (-6, 28.3)], [(0, 2.16), (-.05, 2.16), (-.05, 2.3), (.45, 2.3)], cop, 10, smooth=False); mesh('fill', [(-16.8, 23.4, 2.2), (-6, 28.4, 2.2), (-6, 31, 2.1), (-28, 37, 2.1), (-60, 46, 2.1), (-60, 29, 2.2), (-22.4, 23, 2.2)], [(0, 1, 2, 3, 4, 5, 6)], plain('soil', (.05, .045, .035), .95, var=.4, scale=1.5))
pw('nuest', (-22.4, 23), (-16.8, 23.4), Z, 2.2, photo('nuest', 'nuest', .92, .2)); far = curve([(-150, 60), (-100, 38), (-60, 29), (-40, 24.6), (-22.4, 23)], 4); P.append((band('left', far, [(0, Z), (0, 2.2)], conc, 100), True)); band('left', far, [(0, 2.16), (-.05, 2.16), (-.05, 2.3), (.45, 2.3)], cop, 10, smooth=False)
for x0, x1, n, k in ((-30, -25.8, 'n_ma', 3.2), (-35.6, -31.8, 'n_tk', 3.4), (-45, -39.5, 'n_al', 3.)): yy = lambda x: np.interp(x, far[:, 0], far[:, 1]) - .06; wall('g', (x0, yy(x0)), (x1, yy(x1)), Z, 2.14, photo(n + 'd', n, k, 0, (.66, .95, 1.5)))
# right bank: stairs, sloped lining with dead grass, bushes (photo)
B = curve([(6.2, 22.5), (9, 20.6), (14, 17), (20.5, 11), (24, 3), (24.6, -5), (21.5, -12), (14, -15.2), (4, -16.3), (-4, -16.7), (-7.4, -17.3)], .8)[::-1]      # walking left to right seen from the car = away on its left hand
B = B[::-1]; bank = photo('bank', 'bank', .6, .6); bush = photo('bush', 'bush', .95, 1.2, alpha=True); bush2 = photo('bush2', 'bush', .7, .8, alpha=True)
SL = [(0, Z), (1.4, .75), (3.2, 1.75), (5.2, 2.7), (7.5, 3.1), (16, 3.6)]; P.append((band('bank', B, SL, bank, 95, .02, v=[0, .27, .6, .97, .99, .995]), True))
def hedge(line, off, z, h, mat, u, ul=70, amp=.14):
    L = band('hedge', line, [(off, z), (off + .6, z + h)], mat, ul, u); n = len(line); f = fbm(np.linspace(0, n / 5, n)[None].astype(np.float32), np.full((1, n), off, np.float32), 9, 4)[0]
    for i in range(n): L.data.vertices[2 * i + 1].co.z += h * amp * 4 * (f[i] - .5)
    return L
hedge(B, 5.6, 2.1, 4.4, bush, .1); hedge(B, 8.5, 2.6, 4.9, bush2, .45, 80); hp = band('hp', B, [(5.6, 2.1), (6.2, 5.9)], None, 1); P.append((hp, True)); hp.hide_render = True
g = np.random.default_rng(12); shr = [plain('shr%d' % i, c, .85) for i, c in enumerate([(.02, .032, .022), (.035, .042, .024), (.05, .04, .025)])]
for i in range(34): j = g.integers(3, len(B) - 2); n_ = np.array([-(B[j + 1] - B[j - 1])[1], (B[j + 1] - B[j - 1])[0]]); n_ /= np.linalg.norm(n_); r = g.choice([1.2, 1.7, 2.4, 3.1], p=[.35, .3, .2, .15]); shrub((*(B[j] + n_ * g.uniform(8.6, 12)), 4.6 + g.uniform(-.4, 1.)), r, shr[g.integers(3)], 100 + i, int(1500 * r), (.08, .2), 1.3)
S0, S1 = np.array([6., 22.3, 0]), np.array([12.6, 28.6, 5.2]); d = S1 - S0
for off in ((-.35, .25), (.75, -.65)): o = np.array([*off, 0]); railing([(S0 + o)[:2], (S1 + o)[:2]], .15, rail, 1.05, .2, .028, 5.3)
stp = plain('steps', (.12, .13, .15), .9, var=.3, scale=3)
for i in range(26): c = S0 + d * (i + .5) / 26; box('st', c + [.2, -.2, -.08], (1.5, .36, .22), stp, math.atan2(d[1], d[0]) - math.pi / 2)
mesh('stbank', [(6, 22.3, 0), (12.6, 28.6, 5.1), (24, 24, 3.6), (9, 20.6, 0)], [(0, 1, 2), (0, 2, 3)], plain('stb', (.03, .03, .028), .95, var=.5, scale=2))
# railings and grass on the walls
railing([(-6.2, 28.95), (-4.8, 27), (-2.5, 27.3), (10, 25.3), (13, 25)], 5.3, rail, 1.15, .15, .014); railing([(-60, 46.4), (-28, 37.4), (-6.2, 31.4)], 5.3, rail, 1.1, .25, .016)
gb = photo('grass', 'bush', .9, .6, alpha=True); band('grass', curve([(10, -19), (-5.5, -17.6), (-40, -18.6), (-60, -20.3)], 1), [(0, 3.3), (.1, 4.3)], gb, 24, .1)
for ln_, z in (([(-6, 29.6), (-2.5, 28), (14, 25.6)], 5.0), ([(-60, 47.5), (-28, 38.4), (-6, 32.2)], 4.9)): band('grass', curve(ln_, 1), [(0, z), (.1, z + 1.15)], gb, 26, .2)
reeds([(-12 + i * 1.1, 27.5 - i * .1 + rng.uniform(0, 3), 2.1) for i in range(6)] + [(-16.5, 30, 2.1), (-17.2, 30.5, 2.1), (-22, 26, 2.1), (-30, 27, 2.1)], dry, (1.2, 2.6), 60, spread=.6)
# far side: sheds, blank container stacks, trees, palms
shed = plain('shed', (.3, .32, .36), .7, var=.15, scale=.3, ribs=.5); roof = plain('roof', (.16, .17, .2), .6, var=.2, scale=.4); white = plain('white', (.52, .55, .6), .6, var=.12, scale=.4, ribs=.45); cont = [white, plain('c1', (.05, .08, .17), .6, var=.2, ribs=.45), plain('c2', (.25, .1, .07), .6, var=.2, ribs=.45), plain('c3', (.2, .23, .25), .6, var=.2, ribs=.45), plain('c4', (.3, .2, .1), .6, var=.2, ribs=.45)]
def hall(x, y, L, W_, h, rot=0, zb=4.6): box('hall', (x, y, zb + h / 2), (L, W_, h), shed, rot); o = mesh('roof', [(-L / 2 - .4, -W_ / 2 - .5, 0), (L / 2 + .4, -W_ / 2 - .5, 0), (L / 2 + .4, 0, W_ * .13), (-L / 2 - .4, 0, W_ * .13), (L / 2 + .4, W_ / 2 + .5, 0), (-L / 2 - .4, W_ / 2 + .5, 0)], [(0, 1, 2, 3), (3, 2, 4, 5)], roof); o.location = (x, y, zb + h); o.rotation_euler.z = rot
def stack(x, y, nx, nz, rot=0, z0=2, seed=0):
    g = np.random.default_rng(seed); c, s_ = math.cos(rot), math.sin(rot)
    for i in range(nx):
        for k in range(max(1, nz - int(g.integers(0, 3)))): u = i * 12.4 + g.normal(0, .1); box('cont', (x + u * c, y + u * s_, z0 + 1.3 + k * 2.6), (12.2, 2.4, 2.58), cont[g.choice(5, p=[.38, .2, .14, .16, .12])], rot)
hall(-34, 74, 58, 18, 7, -.12); hall(20, 92, 34, 16, 6, .05); hall(-100, 78, 60, 20, 8, .1); stack(-92, 58, 3, 4, .12, 2, 3); stack(-90, 62, 3, 5, .12, 2, 5); stack(-140, 50, 3, 3, .15, 2, 6)
lf = plain('leaf', (.32, .2, .05), .8, emit=.05, ecol=(.8, .5, .12)); lg = plain('leafg', (.03, .045, .028), .8); dk = plain('leafd', (.016, .024, .018), .85)
for i, (x, y, h) in enumerate([(-13, 38, 9), (-17.5, 41, 11), (-10, 42, 7.5), (-40, 50, 9), (-52, 40, 8), (30, 24, 8)]): tree((x, y, 4.2), h, bark, i + 3, depth=8)
tree((-7.5, 36, 4.5), 5, bark, 31, lf, depth=6, leaves=.8); tree((-9.6, 35.5, 4.5), 4.2, bark, 32, lf, depth=6, leaves=.7)
for i, (x, y, h) in enumerate([(-1.5, 47, 3.4), (1.5, 50, 2.6), (5, 48, 2.2), (16, 40, 4), (19, 43, 3), (-48, 60, 6), (-70, 48, 7)]): palm((x, y, 3), h, bark, dk, i)
for i in range(26): shrub((-24 - i * 4.6 + rng.normal(0, 1), 25.5 + i * i * .045 + rng.uniform(0, 3), 1.9), rng.uniform(.9, 2.3), dk, i, 1800)
# bank behind the car: river wall with the pieces of the night photo, street, lamps, halls
wl = [(-6, -16.6), (-40, -17.4)]; P.append((mesh('back', [(*wl[0], Z), (*wl[1], Z), (*wl[1], 3.4), (*wl[0], 3.4)], [(0, 1, 2, 3)], conc, [(.1, 0), (.42, 0), (.42, 1), (.1, 1)]), True)); bl = curve([(-40, -17.4), (-60, -19), (-100, -30), (-160, -60)], 4); P.append((band('back2', bl, [(0, Z), (0, 3.4)], conc, 100, .42), True))
band('cop4', [(-5.8, -16.5), (-40, -17.3), (-60, -18.9), (-100, -29.9)], [(-.02, 3.3), (-.1, 3.3), (-.1, 3.5), (.6, 3.5)], cop, 10, smooth=False)
dx = -(17.4 - 16.6) / 34
for x0, w, n, k in ((-9.6, 3.9, 'n_tk', 3.3), (-15.6, 4.1, 'n_ma', 3.2), (-21.8, 4.5, 'n_al', 2.7), (-31, 8, 'n_low', 3.2)): y = lambda x: -16.6 + (x + 6) * -dx * -1 + .05; wall('g', (x0, -16.6 + (x0 + 6) * .0235 + .05), (x0 - w, -16.6 + (x0 - w + 6) * .0235 + .05), Z, 3.3, photo(n + 'b', n, k, .8, (.66, .95, 1.5)))
for x in (-7.2, -13.6, -19.9, -26.6, -30.2): o = box('pier', (x, -16.6 + (x + 6) * .0235 + .22, 1.7), (1.3, .7, 3.5), plain('pierm', (.24, .25, .27), .9, var=.35, scale=1.2)); P.append((o, True))
P.append((mesh('deck', [(-6, -16.7, 3.42), (-40, -17.5, 3.42), (-160, -60, 3.42), (-160, -160, 3.6), (40, -160, 3.6), (-6, -30, 3.6)], [(0, 1, 2, 3, 4, 5)], plain('deck', (.1, .1, .085), .95, var=.4, scale=.6)), False))
pw('wing', (-5.9, -26), (-5.9, -16.55), Z, 3.5, conc, .5, .6); railing([(-6, -17), (-40, -17.9), (-60, -19.6)], 3.45, rail, 1.1, .16, .014); L2 = curve([(-4, -21), (-40, -22), (-90, -32), (-150, -60)], 1); hedge(L2[::-1][::-1], 1.2, 3.2, 3.2, bush, .3); hedge(L2, 5, 3.2, 4.6, bush2, .7)
hall(-30, -52, 46, 18, 8, .06); hall(28, -58, 40, 18, 7, -.1); stack(-76, -44, 3, 4, .2, 3.4, 9); stack(-6, -46, 2, 3, 0, 3.4, 11)
for i, (x, y, h) in enumerate([(-12, -24, 8), (3, -27, 9), (-36, -25, 9), (-50, -27, 7), (18, -25, 8)]): tree((x, y, 3.3), h, bark, i + 13, depth=8)
for i, (x, y, h) in enumerate([(-22, -26, 6), (-25, -28, 4.6), (12, -26, 5)]): palm((x, y, 3.3), h, bark, dk, i + 20)
# lights: twin floodlight right of the big pylon (photo), two street lamps behind (invented)
head = glow('head', (1, .8, .5), 90); FL = [np.array([13.2, 31, 8.6]), np.array([14.5, 31, 8.65])]; struts('mast', [((13.8, 31.2, 3), (13.8, 31.2, 8.6), .07), (FL[0] + [0, .2, 0], FL[1] + [0, .2, 0], .05)], steel)
for f in FL:
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.3, location=f); bpy.context.object.data.materials.append(head); light(f + np.array([0, -.5, -.1]), (1, .68, .33), 2200, .3)
LP = [lamp((-3.5, -19, 3.4), 6.2, rail, glow('sodium', (1, .55, .2), 60), (0, 1.4), (1, .58, .24), 1700, .16), lamp((-28, -19.6, 3.4), 6.2, rail, glow('sodium2', (1, .55, .2), 60), (0, 1.4), (1, .58, .24), 1700, .16)]
farl = glow('farl', (1, .75, .45), 30); farw = glow('farw', (.9, .95, 1), 26); g = np.random.default_rng(3)
for i in range(46): a = math.radians(g.uniform(150, 215)); r = g.uniform(150, 260); bpy.ops.mesh.primitive_ico_sphere_add(radius=g.uniform(.12, .3), location=(r * math.cos(a), r * math.sin(a), g.uniform(3, 11)), subdivisions=1); bpy.context.object.data.materials.append(farl if g.random() < .7 else farw)
sil = glow('sil', lin([60, 68, 98]), 1)
for i in range(60): a = math.radians(145 + i * 1.3 + g.normal(0, .5)); r = 265 + g.normal(0, 12); h = g.choice([4, 5, 6, 9, 13], p=[.3, .3, .2, .13, .07]) + g.uniform(0, 2); box('sil', (r * math.cos(a), r * math.sin(a), h / 2), (g.uniform(8, 26), g.uniform(8, 26), h), sil, a)
# road bridge far downriver
br = plain('bridge', (.13, .14, .17), .8)
for i in range(9): box('pile', (-175, -75 + i * 22, 3), (2.4, 2.4, 7), br)
box('deckb', (-175, 0, 7.2), (9, 260, 1.5), br); railing([(-171, -110), (-171, 110)], 8, br, 1.1, 1.5, .05)
hills = curve([(-900, -700), (-1000, -200), (-1000, 250), (-800, 600), (-300, 900), (300, 950), (800, 600)], 12); hz = 30 + 75 * fbm(np.arange(len(hills)) / 26., np.zeros(len(hills)), 21, 6)[:len(hills)] ** 1.2 if False else None
n = len(hills); hh = 14 + 85 * np.clip(fbm(np.linspace(0, 9, n)[None].astype(np.float32), np.zeros((1, n), np.float32), 21, 7)[0] - .3, 0, 1); mesh('hills', [(*p, 0) for p in hills] + [(*p, z) for p, z in zip(hills, hh)], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], glow('hill', lin([92, 104, 142]), 1))
# ---- pylons and their wires
T1 = pylon((19, 74, 3.5), 40, 8.5, .12, steel, r=.1); T2 = pylon((10.5, 80, 3.5), 31, 4.2, .1, steel, ((.6, .13), (.74, .13), (.88, .13)), False, .07, False, True); T3 = pylon((-3, 100, 3.5), 31, 6, .5, steel, ((.6, .16), (.74, .14), (.88, .1)), False, .085, False); T4 = pylon((-27, 60, 3.5), 37, 7, -.35, steel, r=.09)
T5 = pylon((-75, -34, 3.4), 38, 8, .9, steel, r=.095); T6 = pylon((58, -22, 3), 38, 8, 1.2, steel, r=.095); T7 = pylon((-120, 82, 3), 36, 7.5, .2, steel, r=.1); T8 = pylon((-150, -70, 3), 36, 7.5, .9, steel, r=.1); T9 = pylon((34, -92, 3), 38, 8, .4, steel, r=.1); T10 = pylon((110, 70, 3), 38, 8, 1.3, steel, r=.1); T11 = pylon((-60, 150, 3), 34, 7, .5, steel, r=.1); T12 = pylon((42, 160, 3), 34, 7, .2, steel, r=.1)
W_ = []
for a, b in ((T4, T1), (T1, T10), (T4, T7), (T5, T4), (T6, T1), (T5, T8), (T6, T9), (T3, T11), (T1, T12), (T6, T10)): W_ += list(zip(a, b))
W_ += list(zip(T2, T3)); W_ += [(p, np.array(p) + [130, -26, 6]) for p in T2]; wires(W_, wire, .032, .03)
# ---- done
if 'nopan' not in sys.argv:
    P.append((ring([(-150, 70), (-60, 46.1), (-28, 37.1), (-7, 31.3), (-5, 28.6), (-2.5, 27.1), (10, 25.1), (14, 26), (20, 22), (27, 14), (30.6, 4), (31, -6), (27, -16), (18, -21.5), (4, -22.6), (-5, -19.5), (-6.2, -16.8), (-40, -17.6), (-60, -19.2), (-100, -30.2), (-160, -60.2)]), True)); camera(); go = mesh('gproxy', [(x, y, 0) for x, y in GP], [tuple(range(len(GP)))]); os.makedirs(kit.ROOT + f'static/places/{ID}', exist_ok=True); P.append((skirt(GP), False)); proxy([(go, False)] + P, kit.ROOT + f'static/places/{ID}/place.glb'); bpy.data.objects.remove(go)
    import gc; del sky, D, el, e, zz, x, y, q, c1, c2, cl, cover, warm, cc, g1, g2, dg, az, up; gc.collect(); kit.render(WK + 'r', W, SPP, exr=True)
i = read_exr(WK + 'r.exr'); w = i.shape[1]
for f in FL: flare(i, f - [0, 0, 1.5], (1, .62, .25), 1., 1.4, .12)
for f in LP: flare(i, f - [0, 0, 1.5], (1, .5, .16), .8, .9, .06)
o = np.clip(srgb(i) + np.random.default_rng(1).normal(0, 1.1, i.shape[:2])[..., None], 0, 255).astype(np.uint8)[..., ::-1]; cv2.imwrite(WK + 'pano.png', o)
kit.finish(ID, WK + 'pano.png', dict(id=ID, name='River, blue hour', eye=[0, 1.5, 0], far=130, gain=1.05, shadow=.85, sun=dict(dir=to_app(FL[0]), color=[1, .72, .42], intensity=.5),
    lights=[dict(dir=to_app(f - [0, 0, 1.5]), size=1.6, color=[1, .7, .38], power=60) for f in FL] + [dict(dir=to_app(f - [0, 0, 1.5]), size=1.4, color=[1, .58, .24], power=40) for f in LP], view=dict(pos=[4.0, .95, 4.9], target=[0, .62, 0]), start='light'))
