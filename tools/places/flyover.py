"""Place `flyover`: under the motorway bridge. Street frame: u along the street, v towards the graffiti wall, car at 0. `python3 flyover.py [width] [samples] [stage]`"""
import sys; sys.path.insert(0, '/home/claude/e46/tools/places')
import kit; from natur import *
W = '/home/claude/e46/work/places/flyover/'; ROT = 94.; SUN_U, SUN_E = -47., 7.0          # degrees: sun in the street frame, height
width, spp = (int(a) for a in (sys.argv[1:3] + ['1024', '24'][len(sys.argv) - 1:])[:2]); stage = sys.argv[3] if len(sys.argv) > 3 else 'all'
s = kit.reset(); root = link(bpy.data.objects.new('root', None)); root.rotation_euler[2] = R(ROT); g = np.random.default_rng(1)
def world(u, v, z=0): a = R(ROT); return np.array([u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a), z])
sd = world(math.cos(R(SUN_U)) * math.cos(R(SUN_E)), math.sin(R(SUN_U)) * math.cos(R(SUN_E)), math.sin(R(SUN_E)))
KE, FO, WV, DZ = -6.4, 6.6, 22., 9.2                                               # kerb, end of the paving, wall, deck underside
DA, DB = (-15.5, 12.6), (15.8, 35.)                                               # the two decks along the street
COLS = [(u, 11.) for u in (-9.8, -3.7, 2.4, 8.5, 19.4, 25.6, 31.8)] + [(u, -21.5) for u in (-9.8, -3.7, 2.4, 8.5, 26., 32.)]; CR = .6

# ------------------------------------------------------------------ materials
T = lambda n, d=False: image(W + n + '.png', data=d)
pav = M('pav', .62, .35); a = pav.tex(T('pav'), 16.8, proj='FLAT'); pav.color(pav.mix(a, (.62, .60, .58, 1), pav.noise(.22, 5, .5, .72, b=.5), 'MULTIPLY')).bump(pav.tex(T('pav_h', 1), 16.8, proj='FLAT'), .004, .8)
soil = M('soil', .95, .1); a = soil.tex(T('soil'), 8, proj='FLAT', rot=(0, 0, .3)); b = soil.tex(T('soil'), 11.3, proj='FLAT', rot=(0, 0, 1.9)); soil.color(soil.mix(soil.mix(soil.mix(a, b, soil.noise(.35, 3, .42, .58)), (.17, .15, .125, 1), .45), (.55, .52, .5, 1), soil.noise(.13, 4, .45, .65), 'MULTIPLY')).bump(soil.tex(T('soil_h', 1), 8, proj='FLAT', rot=(0, 0, .3)), .02, .7)
turf = M('turf', .95, .1); a = turf.tex(T('soil'), 8, proj='FLAT', rot=(0, 0, .3)); turf.color(turf.mix(a, lin((92, 100, 50)), turf.noise(.8, 6, .40, .55)))
asph = M('asph', .8, .3); asph.color(asph.mix(asph.tex(T('asph'), 5, proj='FLAT'), (.6, .6, .6, 1), asph.noise(.2, 5, .45, .65), 'MULTIPLY')).bump(asph.tex(T('asph'), 5, proj='FLAT'), .006, .5)
conc = M('conc', .85, .2); conc.color(conc.mix(conc.tex(T('conc'), 4), (.55, .53, .5, 1), conc.noise(.35, 5, .45, .7), 'MULTIPLY')); kerb = M('kerb', .8, .25); kerb.color(kerb.mix(kerb.tex(T('conc'), 1.7), (.85, .84, .82, 1), .5, 'MULTIPLY'))
board = M('board', .8, .25); a = board.tex(T('board'), 8, proj='FLAT', rot=(0, 0, math.pi / 2)); board.color(board.mix(board.mix(a, (.50, .48, .46, 1), board.noise(.25, 6, .45, .68, stretch=(1, .25, 1)), 'MULTIPLY'), (.60, .62, .63, 1), 1., 'MULTIPLY')).bump(a, .01, .3)
wallm = M('wall', .8, .2); im = T('wall'); wallm.color(wallm.tex(im, (110., 10.2, 1), loc=(50 / 110, 0, 0), proj='FLAT', src='UV'))
colm = M('col', .8, .22); c = colm.mix(colm.tex(T('conc'), 3), (.72, .67, .60, 1), 1., 'MULTIPLY'); z = colm.node('ShaderNodeSeparateXYZ'); colm.go(colm.tc.outputs['Object'], z.inputs[0]); pz = colm.math('ADD', z.outputs[2], colm.math('MULTIPLY', colm.noise(3, 3, 0, 1), .16))
colm.color(colm.mix(colm.mix(c, (.30, .30, .285, 1), .82), c, colm.math('GREATER_THAN', pz, 3.08)))           # the grey paint up to 3 m, as in the photo
steel = M('steel', .45, .5, lin((120, 122, 120))); dark = M('dark', .5, .4, lin((44, 42, 40))); white = M('white', .7, .3, lin((225, 222, 214))); green = M('green', .5, .4, lin((22, 104, 70)))
leafm = [leafmat('leaf1', (62, 84, 26), (128, 138, 44), .5), leafmat('leaf2', (48, 70, 30), (96, 112, 48), .42), leafmat('leaf3', (104, 84, 36), (150, 110, 48), .45)]; bark = M('bark', .95, .1); bark.color(bark.mix(lin((92, 78, 62)), lin((54, 45, 36)), bark.noise(9, 4, .4, .6, stretch=(1, 1, .2)))); hedge = leafmat('hedge', (34, 52, 24), (66, 84, 34), .35)
grassm = leafmat('grass', (110, 104, 52), (92, 112, 42), .4, .1)

# ------------------------------------------------------------------ ground
plane('paving', -140, 170, KE, FO, 0, pav.m, root); plane('road', -140, 170, -17, KE - .28, -.13, asph.m, root)
plane('soil', -40, 30, FO + .16, WV, .0, soil.m, root, 60, lambda X, Y: .02 + .22 * np.clip((Y - FO - 1.5) / 14, 0, 1) + .03 * np.sin(X * .9) * np.sin(Y * 1.1) * np.clip((Y - 9) / 2, 0, 1)); plane('turf1', 30, 170, FO + .16, 90, .03, turf.m, root); plane('turf2', -140, -40, FO + .16, 60, .03, turf.m, root)
for x in np.arange(-60, 90, 1.0): # kerb stones
    box('k', x + .004, x + .996, KE - .28, KE, -.3, .004, kerb.m, root, .012); box('k2', x + .003, x + .997, FO, FO + .16, -.2, .035, kerb.m, root, .008); box('k3', x + .004, x + .996, -17.28, -17, -.3, .01, kerb.m, root, .012)
plane('paving2', -140, 170, -26, -17.28, 0, pav.m, root); plane('turf3', -140, 170, -150, -26, .0, turf.m, root)
boxes('marks', [(x, x + 2.2, -11.85, -11.72, -.13, -.1265) for x in np.arange(-100, 130, 6)], white.m, root); boxes('marks2', [(-140, 170, -7.35, -7.23, -.13, -.1265)], white.m, root)

# ------------------------------------------------------------------ bridge
def deck(a, b, v0, v1, n):
    e, h = 1.9, .55                                                              # chamfered sides as in the photo
    P = np.array([(a, DZ + h), (a + e, DZ), (b - e, DZ), (b, DZ + h), (b, DZ + h + .95), (a, DZ + h + .95)]); V = np.r_[np.c_[P[:, 0], np.full(6, v0), P[:, 1]], np.c_[P[:, 0], np.full(6, v1), P[:, 1]]]
    F = [(i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)]; o = mesh(n, V, F, board.m, root=root); o.data.materials.append(conc.m)
    for i in (3, 4, 5): o.data.polygons[i].material_index = 1
    lines = []
    for x in (a + .12, b - .12): # railing
        for z, r in ((1.0, .055), (.55, .04)): lines.append((np.array([(x, v0, DZ + h + .95 + z * .8), (x, (v0 + v1) / 2, DZ + h + .95 + z * .8), (x, v1, DZ + h + .95 + z * .8)]), [r] * 3))
        for v in np.arange(v0, v1, 2.6): lines.append((np.array([(x, v, DZ + h + .9), (x, v, DZ + h + 1.4), (x, v, DZ + h + 1.78)]), [.035] * 3))
    mesh(n + 'r', *tubes(lines, 8), steel.m, root=root, smooth=True)
deck(*DA, -75, WV, 'deckA'); deck(*DB, -75, WV, 'deckB')
def fluted(u, v, r=CR, n=30, z1=DZ + .3):
    a = np.linspace(0, 2 * np.pi, n * 6, endpoint=False); k = r - .028 * np.abs(np.sin(a * n / 2)) ** .6; zs = np.array([-.1, 3, 6, z1]); V = np.concatenate([np.c_[k * np.cos(a), k * np.sin(a), np.full(len(a), z)] for z in zs]); m = len(a); i = (np.arange(3)[:, None] * m + np.arange(m)).ravel(); j = (np.arange(3)[:, None] * m + (np.arange(m) + 1) % m).ravel()
    return V, np.stack([i, j, j + m, i + m], 1)
cm = mesh('col', *fluted(0, 0), colm.m, obj=False, smooth=True)
for u, v in COLS: inst(cm, (u, v, 0), g.random() * 6, root=root)
V = [(-50, WV, -.2), (60, WV, -.2), (60, WV, 10), (-50, WV, 10)]; mesh('wall', V, [(0, 1, 2, 3)], wallm.m, uv=[(-50, 0), (60, 0), (60, 10.2), (-50, 10.2)], root=root)
box('walltop', -50, 60, WV - .12, WV + .5, 10, 10.75, conc.m, root); plane('bank', -50, 60, WV + .4, WV + 40, 10.3, turf.m, root); V = [(60, WV, -.2), (60, WV + 40, -.2), (60, WV + 40, 10), (60, WV, 10)]; mesh('wallend', V, [(3, 2, 1, 0)], conc.m, root=root)
lines = []
for a, b in ((-50, DA[0]), (DA[1], DB[0]), (DB[1], 60)):
    for z in (11.55, 11.2): lines.append((np.array([(a, WV, z), ((a + b) / 2, WV, z), (b, WV, z)]), [.05] * 3))
    for u in np.arange(a, b, 2.4): lines.append((np.array([(u, WV, 10.7), (u, WV, 11.1), (u, WV, 11.55)]), [.035] * 3))
mesh('rail', *tubes(lines, 8), steel.m, root=root, smooth=True)
# the green road sign, places as in the photo: on the edge of the second deck and once more over the street
from PIL import Image, ImageDraw, ImageFont
im = Image.new('RGB', (1000, 620), (20, 108, 74)); dr = ImageDraw.Draw(im); dr.rounded_rectangle((14, 14, 985, 605), 30, outline=(228, 232, 228), width=9); F_ = lambda z: ImageFont.truetype('/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-SemiBold.ttf', z)
for i, l in enumerate(("L'Hospitalet", 'Cornellà', 'Avda. Carrilet', 'Zones Industrials', 'Centre Comercial')): dr.text((60, 42 + 108 * i), l, (232, 236, 232), font=F_(82))
dr.line((890, 540, 890, 150), (228, 232, 228), 24); dr.polygon([(840, 190), (940, 190), (890, 90)], (228, 232, 228))
sm = M('sign', .5, .4); sm.color(sm.tex(image(np.array(im)[..., ::-1].copy(), 'sign'), 1, proj='FLAT', src='UV')); Uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
def sign(u, v0, v1, z0, z1): # v0 = reader's left
    mesh('sign', [(u, v0, z0), (u, v1, z0), (u, v1, z1), (u, v0, z1)], [(0, 1, 2, 3)], sm.m, uv=Uv, root=root); box('signb', u + .02, u + .08, min(v0, v1), max(v0, v1), z0, z1, steel.m, root)
sign(15.62, 13.6, 9.2, 8.75, 11.5); sign(49.8, -7.2, -12.2, 5.6, 8.7)
mesh('gantry', *tubes([(np.array([(50, KE + 1, 0), (50, KE + 1, 4), (50, KE + 1, 8)]), [.16] * 3), (np.array([(50, KE + 1, 7.7), (50, -9, 7.8), (50, -12.4, 7.8)]), [.1] * 3), (np.array([(50, KE + 1, 6.3), (50, -9, 6.3), (50, -12.4, 6.3)]), [.08] * 3)], 10), steel.m, root=root, smooth=True)
# ------------------------------------------------------------------ street furniture
def bollard(u, v): box('bol', u - .055, u + .055, v - .055, v + .055, -.05, 1.0, dark.m, root, .012)
for u in list(np.arange(-34, -8, 2.2)) + list(np.arange(9.2, 48, 2.2)): bollard(u, KE + .45)
def lamp(u, v, h, arm, side):
    L = [(np.array([(u, v, 0), (u, v, h / 2), (u, v, h)]), [.075, .06, .045]), (np.array([(u, v, h - .05), (u, v + side * arm / 2, h + .08), (u, v + side * arm, h + .1)]), [.035] * 3)]; mesh('lp', *tubes(L, 8), steel.m, root=root, smooth=True); box('lh', u - .16, u + .16, v + side * arm - .35, v + side * arm + .35, h + .04, h + .16, steel.m, root, .03)
for u, v, h, a, sg_ in ((44, FO - .8, 5, .01, 1), (62, FO - .8, 5, .01, 1), (52, -18, 10, 1.6, 1), (84, -18, 10, 1.6, 1), (-28, -18, 10, 1.6, 1), (-60, -18, 10, 1.6, 1), (-26, FO - .8, 5, .01, 1), (-46, FO - .8, 5, .01, 1)): lamp(u, v, h, a, sg_)

# ------------------------------------------------------------------ houses
def tower(u0, u1, v0, v1, floors, brick, seed, fh=2.9, bal='x', base=1):
    """brick block: light floor lines, white roller blinds, balconies on one side"""
    q = np.random.default_rng(seed); H = floors * fh + 1.2; bm = M('brick', .85, .2); n = bm.mix(lin(brick), lin([c * .85 for c in brick]), bm.noise(.5, 5, .35, .65)); bm.color(bm.mix(n, (.8, .8, .8, 1), bm.noise(7, 3, .4, .6, stretch=(.4, .4, 6)), 'MULTIPLY')); box('tw', u0, u1, v0, v1, 0, H, bm.m, root)
    if base: box('twb', u0 - .06, u1 + .06, v0 - .06, v1 + .06, 0, fh * 1.4, plinth.m, root)
    ln, wi, gl, ba = [], [], [], []
    for f in range(1, floors + 1):
        z = f * fh; (f % 3 == 1) and ln.append((u0 - .04, u1 + .04, v0 - .04, v1 + .04, z - .12, z + .06))
        if f == floors: continue
        for (a, b, k) in ((u0, u1, 'v'), (v0, v1, 'u')):
            for w in np.arange(a + 1.6, b - 1.2, 3.1):
                for sd_ in (0, 1):
                    p = ((v0, v1) if k == 'v' else (u0, u1))[sd_]; o = (p - .05, p + .05); sh = q.random() * 1.0; ww = .75 if (int(w * 7) % 3) else .5; x = (w - ww, w + ww); zz = (z + .95, z + 2.25)
                    gl.append((*x, *o, *zz) if k == 'v' else (*o, *x, *zz)); o = (p - .08, p + .08); wi.append((*x, *o, zz[1] - 1.3 * sh, zz[1]) if k == 'v' else (*o, *x, zz[1] - 1.3 * sh, zz[1]))
        if bal: # balconies
            for sd_ in (0, 1):
                p = (u0, u1)[sd_]; d = (p - 1.3, p) if sd_ == 0 else (p, p + 1.3); m = (v0 + v1) / 2; ba.append((*d, m - 2.6, m + 2.6, z - .15, z)); e = (p - 1.3, p - 1.22) if sd_ == 0 else (p + 1.22, p + 1.3); ba.append((*e, m - 2.6, m + 2.6, z, z + 1.0)); p = (v0, v1)[sd_]; d = (p - 1.3, p) if sd_ == 0 else (p, p + 1.3); m = u0 + (u1 - u0) * .28; ba.append((m - 2.2, m + 2.2, *d, z - .15, z)); e = (p - 1.3, p - 1.22) if sd_ == 0 else (p + 1.22, p + 1.3); ba.append((m - 2.2, m + 2.2, *e, z, z + 1.0))
    boxes('ln', ln, white.m, root); boxes('gl', gl, glass.m, root); boxes('wi', wi, blind.m, root); ba and boxes('ba', ba, balm.m, root)
plinth = M('plinth', .8, .2, lin((158, 158, 140))); glass = M('glass', .12, .7, lin((52, 62, 74))); blind = M('blind', .7, .3, lin((214, 214, 210))); balm = M('balc', .7, .3, lin((196, 188, 172)))
BR = (150, 102, 80)
tower(86, 100, 22, 36, 13, BR, 1); tower(104, 118, 26, 40, 13, (144, 98, 78), 2); tower(112, 126, 2, 14, 5, (176, 150, 118), 9); tower(78, 90, 44, 60, 15, (176, 170, 160), 3); tower(60, 74, 62, 78, 9, BR, 4); tower(150, 170, -12, 6, 6, (170, 120, 90), 5)
tower(128, 146, -44, -28, 9, BR, 7); tower(150, 170, -52, -36, 7, (190, 172, 146), 8)
tower(-34, -18, -60, -46, 8, (186, 166, 138), 10); tower(-58, -40, -56, -42, 11, BR, 11); tower(-84, -66, -52, -36, 9, (178, 140, 108), 12); tower(-110, -92, -48, -30, 12, BR, 13); tower(-150, -128, -20, 0, 10, (180, 150, 120), 14)
tower(-86, -70, 20, 36, 10, BR, 15); tower(-116, -98, 14, 30, 7, (188, 170, 142), 16); tower(-64, -50, 40, 56, 12, (152, 108, 86), 17); tower(-10, 6, -98, -84, 9, (184, 150, 118), 18, bal=None); tower(14, 30, 70, 84, 14, BR, 19); tower(-30, -14, 74, 88, 12, (182, 160, 136), 20)
q = np.random.default_rng(8); far = M('far', .95, .1, lin((120, 112, 108))); boxes('skyline', [(u, u + w, -v - 20, -v, 0, h) for u, w, v, h in zip(np.arange(-160, 420, 13.), q.uniform(9, 16, 45), q.uniform(200, 300, 45), q.uniform(9, 21, 45))], far.m, root)
def parked(u, v, col, seed): # vague shapes of cars far away
    q = M('pc', .3, .6, lin(col)); box('p', u, u + 4.1, v, v + 1.7, .3, .95, q.m, root, .16); box('p2', u + .8, u + 3.3, v + .12, v + 1.58, .9, 1.42, glass.m, root, .22); boxes('p3', [(u + x, u + x + .6, v + y, v + y + .2, 0, .6) for x in (.55, 2.95) for y in (-.01, 1.51)], dark.m, root)
for i, u in enumerate(np.arange(58, 84, 5.2)): parked(u, 19 + .2 * i, [(200, 200, 198), (120, 30, 28), (150, 152, 155), (40, 44, 52), (205, 205, 205)][i % 5], i)
box('lowwall', 48, 58, 15.5, 15.7, 0, 2.2, plinth.m, root)

# ------------------------------------------------------------------ trees and hedges
kinds = [plant(f't{i}', broadleaf(20 + i, H=h, trunk=t, leaves=n, size=z, spread=sp), bark.m, leafm[k]) for i, (h, t, n, z, sp, k) in enumerate(((7.5, 2.4, 30000, .085, .75, 0), (6.5, 2.0, 24000, .08, .85, 0), (9, 2.8, 34000, .09, .7, 1), (7.8, 2.2, 5200, .06, .62, 2)))]
TREES = [(13.6, 14.2, 3, 1.), (22.5, 16.5, 1, .95), (27, 15, 0, .9), (37, 13, 0, 1.), (40, 17.5, 1, 1.05), (45, 11.5, 0, .95), (52, 21, 2, 1.), (-19, 14, 0, 1.), (-25.5, 12, 1, 1.), (-32, 16, 2, 1.), (-40, 12, 0, 1.1), (-52, 11, 1, 1.), (-14.5, 17.5, 3, .9)] + [(u, -19.5 + .3 * math.sin(u), int(abs(u)) % 3, 1.) for u in (-68, -58, -48, -38, -29, -20, 44, 54, 64, 74, 88, 100)] + [(u, FO + 2.2, int(u) % 2, 1.) for u in (58, 68, 78, 92, 106)] + [(-66, 9, 0, 1), (-80, 10, 2, 1), (-95, 8.8, 1, 1)]
for u, v, k, z in TREES: put(kinds[k], (u, v, -.02), g.random() * 6.28, z * (.92 + .16 * g.random()), root)
for _ in range(60): u = g.uniform(-60, 60); put(kinds[g.integers(3)], (u, WV + g.uniform(4, 30), 10), g.random() * 6.28, g.uniform(.6, 1.), root)
for _ in range(95): u, v = g.uniform(-140, 160), g.uniform(-150, -62); put(kinds[g.integers(3)], (u, v, -1.6), g.random() * 6.28, g.uniform(.8, 1.15), root)
c = np.c_[g.uniform(0, 4, 16000), g.uniform(-.45, .45, 16000), g.uniform(.1, 1.15, 16000)]; hm = mesh('hedge', *leafcards(g, c, .07)[:2], hedge, attr={'rnd': np.repeat(g.random(16000), 4)}, obj=False)
for u in np.arange(46, 90, 3.8): inst(hm, (u, 24, 0), 0, (1, 1, 1.4), root)
for u in list(np.arange(-70, -14, 3.8)) + list(np.arange(37, 110, 3.8)): inst(hm, (u, -25.6, 0), 0, (1, 1, 1.2), root)
V, F, rnd = grass(3, 1500, 1., .22, .003); gm = mesh('gr', V, F, grassm, attr={'rnd': rnd}, obj=False)
for _ in range(2600):
    u, v = g.uniform(29, 60), g.uniform(FO + .3, 21); (g.random() < 1 - .6 * (u < 34)) and inst(gm, (u, v, .02), g.random() * 6.28, g.uniform(.7, 1.4), root)
for _ in range(420): u = g.uniform(-50, 28); inst(gm, (u, WV - g.uniform(.1, .7) ** 1.5, .2), g.random() * 6.28, g.uniform(.4, 1.1), root)
for _ in range(900): u, v = g.uniform(-60, -28), g.uniform(FO + .4, 21); inst(gm, (u, v, .02), g.random() * 6.28, g.uniform(.7, 1.3), root)
mh = M('mh', .5, .5, lin((70, 68, 66))); mh.m.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = .6
for u, v in ((-6.2, 3.6), (10.5, -3.2)): box('mh', u - .32, u + .32, v - .32, v + .32, -.02, .004, mh.m, root); boxes('mhr', [(u - .28 + .08 * i, u - .245 + .08 * i, v - .28 + .08 * j, v - .245 + .08 * j, .003, .008) for i in range(7) for j in range(7)], mh.m, root)
# leaves blown on to the paving
n = 420; c = np.c_[g.uniform(-26, 32, n), FO - np.abs(g.normal(0, 2.6, n)), np.full(n, .012)]; c = c[c[:, 1] > KE]; V, F, rnd = leafcards(g, c, .055, flat=.08); V[:, 2] = np.abs(V[:, 2] - .012) * .5 + .006; mesh('fallen', V, F, leafm[2], attr={'rnd': rnd}, root=root)

# ------------------------------------------------------------------ sky and sun
def sky(w=2048):
    d = world_dirs(w); el = np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1))); k = np.clip(d @ sd.astype(np.float32), -1, 1); an = np.degrees(np.arccos(k)); e = np.clip(el, 0, 90)[..., None]
    hor, mid, top = np.array([.86, .80, .60]), np.array([.47, .60, .78]), np.array([.17, .29, .55]); t1 = 1 - np.exp(-e / 9); t2 = 1 - np.exp(-np.maximum(e - 6, 0) / 32); c = hor * (1 - t1) + mid * t1; c = c * (1 - t2) + top * t2
    c = c * (1 + .9 * np.exp(-an / 42)[..., None]) + np.array([1., .62, .25]) * (1.5 * np.exp(-an / 10) + 9 * np.exp(-an / 2.8))[..., None] + np.array([1., .5, .2]) * (.35 * np.exp(-np.abs(el) / 6) * np.exp(-an / 50))[..., None]
    x, y = d[..., 0] / np.maximum(d[..., 2] + .12, .06), d[..., 1] / np.maximum(d[..., 2] + .12, .06); f = fbm(2048, 2.3, 77, 2); f2 = fbm(2048, 1.7, 78, 6); s_ = lambda im, z, q: cv2.remap(im, ((x * z + 5) * 200 % 2047).astype(np.float32), ((y * z * q + 5) * 200 % 2047).astype(np.float32), cv2.INTER_LINEAR)
    cl = np.clip(s_(f, .55, 2.4) * .6 + s_(f2, .8, 3.) * .4 - .55, 0, 1.4) * np.clip(el / 9, 0, 1) * np.clip((80 - el) / 40, 0, 1); cl = cv2.GaussianBlur(cl.astype(np.float32), (0, 0), 1.2)[..., None]; cc = np.array([1.0, .86, .72]) * (.85 + .9 * np.exp(-an / 35)[..., None]); c = c * (1 - .42 * cl) + cc * .42 * cl
    c = np.where(el[..., None] < 0, np.array([.20, .17, .13]), c); c = c * np.array([.90, 1., 1.14]); write_hdr(W + 'sky.hdr', c)
sky(); world_image(W + 'sky.hdr', 1.35)
sun(sd, 6.4, (1., .65, .35), .7)
def shade_link(): pass

# ------------------------------------------------------------------ proxy
def proxy():
    P = []; o = grid('g', -58, 58, KE, FO, 0, root, 24); P.append(o); P += [grid('g2', -58, 58, -17, KE - .28, -.13, root, 20), grid('g3', -58, 58, -48, -17.28, 0, root, 16), grid('g4', -58, 58, FO, WV, .1, root, 30, lambda X, Y: .0 + .24 * np.clip((Y - FO - 1.5) / 14, 0, 1)), pbox('kb', -58, 58, KE - .28, KE, -.13, 0, root, 'yZ')]
    P += [mesh('w', [(-50, WV, 0), (58, WV, 0), (58, WV, 11.6), (-50, WV, 11.6)], [(0, 1, 2, 3)], root=root)]
    for (a, b), n in ((DA, 'A'), (DB, 'B')):
        e, h = 1.9, .55; Q = [(a, DZ + h + 1.75), (a, DZ + h), (a + e, DZ), (b - e, DZ), (b, DZ + h), (b, DZ + h + 1.75)]; vs = np.linspace(-46, WV, 18); V = [(u, v, z) for v in vs for u, z in Q]; F = [(6 * i + j, 6 * i + j + 1, 6 * i + j + 7, 6 * i + j + 6) for i in range(17) for j in range(5)]; P.append(mesh('d' + n, V, F, root=root))
    P += [pcyl('c', u, v, CR, CR, 0, DZ + .1, root, 20) for u, v in COLS]; P += [pcyl('t', u, v, .13 * z, .10 * z, 0, 2.3, root, 8) for u, v, k, z in TREES if math.hypot(u, v) < 42]
    P += [pbox('b', u - .06, u + .06, KE + .39, KE + .51, 0, 1, root, 'xXyYZ') for u in list(np.arange(-34, -8, 2.2)) + list(np.arange(9.2, 48, 2.2)) if abs(u) < 30]
    import os; os.makedirs(kit.ROOT + 'static/places/flyover', exist_ok=True); bpy.context.view_layer.update()
    for o in P: M_ = o.matrix_world.copy(); o.parent = None; o.matrix_world = M_
    kit.export_proxy(P, kit.ROOT + 'static/places/flyover/place.glb'); print('proxy triangles', sum(len(p.vertices) - 2 for o in P for p in o.data.polygons)); [bpy.data.objects.remove(o) for o in P]
def finish():
    x = read_exr(W + f'r{width}.exr'); d_ = dirs(width); an = np.degrees(np.arccos(np.clip(d_ @ sd.astype(np.float32), -1, 1))); vis = np.clip(x.max(-1) / 3, 0, 1)
    x = x + (np.array([1., .85, .6]) * (60 * np.clip((1.15 - an) / .25, 0, 1) * (x.max(-1) > 2.2))[..., None]).astype(np.float32); x = bloom(x, .13, (5, 22, 90), 40); x = lift(x, 1.1, .10); d = curve(x, 1.12, .003, .62, 5.5); d = grade(d, 1.04, 1.13, .38, (1.0, 1., .985))
    b = cv2.GaussianBlur(d, (0, 0), 1.0 * width / 4096 + .3); d = np.clip(d + (d - b) * .45, 0, 1); save(W + 'pano.png', d, .007)
    L = [dict(dir=kit.app_dir(sd), size=1.6, color=[1, .78, .48], power=70)]
    kit.finish('flyover', W + 'pano.png', dict(id='flyover', name='Under the flyover', eye=[0, 1.5, 0], far=95, gain=1.15, shadow=.8, sun=dict(dir=kit.app_dir(sd), color=[1, .72, .42], intensity=2.6), lights=L, view=dict(pos=[4.6, 1.2, 5.2], target=[0, .62, 0]), start='light'))
if stage in ('all', 'proxy'): kit.pano_cam(); proxy()
s.cycles.adaptive_threshold = .035; s.cycles.adaptive_min_samples = 8
if stage in ('all', 'render'): stage == 'render' and kit.pano_cam(); kit.render(W + f'r{width}', width, spp, exr=True)
if stage != 'proxy': finish()
