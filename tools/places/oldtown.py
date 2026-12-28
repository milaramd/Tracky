"""Place `oldtown`: old street at night. Street frame: u up the street (as the photo looks), v towards the church wall. `python3 oldtown.py [width] [samples] [stage]`; stage tex|all|proxy|finish"""
import sys; sys.path.insert(0, '/home/claude/e46/tools/places')
import kit; from natur import *; from flyover_tex import letters, warp, FD
W = '/home/claude/e46/work/places/oldtown/'; ROT = 104.; LV, RV = 6.4, -5.7; KL, KR = 3.3, -3.1        # walls left and right, edges of the cobbled lane
width, spp = (int(a) for a in (sys.argv[1:3] + ['1024', '24'][len(sys.argv) - 1:])[:2]); stage = sys.argv[3] if len(sys.argv) > 3 else 'all'

# ------------------------------------------------------------------ pictures
def stones(n, m, row, length, r, wob, seed, gap=.004, jl=.25, jr=.12):
    """courses of stones, tileable over m metres -> per pixel: distance to the joint, id, random numbers"""
    g = np.random.default_rng(seed); k = int(round(m / row)); y = np.cumsum(np.r_[0, 1 + jr * g.uniform(-1, 1, k)]); y *= m / y[-1]; B, Y0, Y1 = [], [], []
    for i in range(k): c = int(round(m / length)); x = np.cumsum(np.r_[0, 1 + jl * g.uniform(-1, 1, c)]); x *= m / x[-1]; B.append(x[:-1]); 
    off = g.uniform(0, length, k); u = ((np.arange(n) + .5) / n * m).astype(np.float32); wx = cv2.resize(fbm(1024, 2.0, seed + 1, 12, 260), (n, n), interpolation=cv2.INTER_CUBIC) * wob; wy = cv2.resize(fbm(1024, 2.0, seed + 2, 12, 260), (n, n), interpolation=cv2.INTER_CUBIC) * wob * .7
    Y = np.mod(u[:, None] + wy, m); X = u[None] + wx; ro = np.clip(np.searchsorted(y, Y) - 1, 0, k - 1); X = np.mod(X + off.astype(np.float32)[ro], m); c = len(B[0]); b = np.stack([np.r_[q, m] for q in B]).astype(np.float32)
    key = (b[:, :-1] + 2 * m * np.arange(k)[:, None]).ravel(); j = np.searchsorted(key, X + 2 * m * ro) - 1; co = np.clip(j - ro * c, 0, c - 1); x0, x1 = b[ro, co], b[ro, co + 1]; y0, y1 = y.astype(np.float32)[ro], y.astype(np.float32)[ro + 1]
    a, h = (x1 - x0) / 2, (y1 - y0) / 2; px = np.maximum(np.abs(X - (x0 + x1) / 2) - (a - r), 0); py = np.maximum(np.abs(Y - (y0 + y1) / 2) - (h - r), 0); return (r - np.hypot(px, py) - gap).astype(np.float32), (ro * c + co).astype(np.int32), k * c, g
def tex():
    n = 4096; d, i, k, g = stones(n, 8., .105, .21, .034, .0042, 1); dome = np.clip(d / .026, 0, 1); dome = dome * (2 - dome); f = fbm(n, .7, 9, 100); m = fbm(n, 1.6, 8, 20, 400)
    tone = (1 + .17 * g.normal(0, 1, k)).astype(np.float32)[i]; hue = g.normal(0, .032, k).astype(np.float32)[i]; v = tone * (1 + .06 * f + .08 * m) * (.16 + .84 * np.clip(d / .010, 0, 1)); c = np.stack([v * (1 - 1.3 * hue), v, v * (1 + hue)], -1) * np.array([114, 119, 122], np.float32); cv2.imwrite(W + 'cob.png', np.clip(c, 0, 255).astype(np.uint8))
    h = dome * (.72 + .10 * g.normal(0, 1, k).astype(np.float32)[i]) + .05 * m * dome + .015 * f; cv2.imwrite(W + 'cob_h.png', np.clip(h * 240, 0, 255).astype(np.uint8))
    d, i, k, g = stones(n, 7.2, .30, .60, .006, .0008, 4, .002, 0, 0); q = g.random(k); base = np.array([(84, 90, 142)] * 7 + [(92, 98, 150), (74, 80, 126), (104, 106, 110), (112, 114, 116), (98, 132, 164)], np.float32)[(q * 12).astype(int)]; c = base[i] * ((1 + .06 * g.normal(0, 1, k)).astype(np.float32)[i] * (1 + .05 * fbm(n, .5, 5, 150) + .10 * fbm(n, 2, 6)) * (.35 + .65 * np.clip(d / .003, 0, 1)))[..., None]
    cv2.imwrite(W + 'slab.png', np.clip(c, 0, 255).astype(np.uint8)); cv2.imwrite(W + 'slab_h.png', np.clip((np.clip(d / .006, 0, 1) * .8 + .03 * fbm(n, .8, 7, 60)) * 230, 0, 255).astype(np.uint8))
    d, i, k, g = stones(n, 9., .34, .66, .03, .006, 11, .003); er = np.clip(fbm(n, 2.2, 12) * .9 + .45, 0, 1); e = fbm(n, 1.2, 13, 30); j = 1 - .55 * er * (1 - np.clip(d / .012, 0, 1)); pit = np.clip(fbm(n, 1.0, 14, 60, 500) - 1.7, 0, 2); st = np.clip(fbm(n, 1.7, 15, ax=.12), 0, 3)
    tone = 1 + er * (.10 * g.normal(0, 1, k)).astype(np.float32)[i]; v = tone * j * (1 + .09 * fbm(n, 2.1, 16) + .05 * e - .22 * pit - .07 * st); w = np.clip(fbm(n, 2.3, 17) * .5 + .5, 0, 1)[..., None]; c = v[..., None] * (np.array([112, 152, 178], np.float32) * w + np.array([134, 160, 176], np.float32) * (1 - w)); cv2.imwrite(W + 'church.png', np.clip(c, 0, 255).astype(np.uint8))
    cv2.imwrite(W + 'church_h.png', np.clip((.55 + .28 * er * np.clip(d / .016, 0, 1) * (1 + .25 * g.normal(0, 1, k).astype(np.float32)[i]) - .16 * pit + .05 * e) * 230, 0, 255).astype(np.uint8))
    n = 2048; crack = np.exp(-np.abs(fbm(n, 2.5, 21)) / .008) * (fbm(n, 2, 22) > .5); v = 1 + .08 * fbm(n, 2.2, 23) + .035 * fbm(n, .6, 24, 80) - .09 * np.clip(fbm(n, 1.6, 25, ax=.08), 0, 3) - .25 * crack; cv2.imwrite(W + 'plas.png', rgb((205, 205, 205), v))
    y = np.arange(n); r = np.abs((y % 64) / 64 - .5) * 2; v = (.55 + .45 * np.sqrt(np.clip(1 - r ** 4, 0, 1)))[:, None] * (1 + .06 * fbm(n, 1.8, 26) - .08 * np.clip(fbm(n, 1.5, 27, ax=.08), 0, 3)); cv2.imwrite(W + 'shut.png', rgb((180, 180, 180), v))
    x = np.arange(n); b = x // 128; g = np.random.default_rng(3); v = (1 + .12 * g.normal(0, 1, 17))[b][None] * (1 + .12 * fbm(n, 1.2, 28, 4, ax=.04)); v[:, x % 128 < 5] *= .35; cv2.imwrite(W + 'wood.png', rgb((150, 112, 78), v))
if stage == 'tex': tex(); sys.exit()

s = kit.reset(); root = link(bpy.data.objects.new('root', None)); root.rotation_euler[2] = R(ROT); g = np.random.default_rng(2); LAMPS = []
def world(u, v, z=0): a = R(ROT); return np.array([u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a), z])
T = lambda n, d=False: image(W + n + '.png', data=d)
# ------------------------------------------------------------------ materials
cob = M('cob', .4, .5); a = cob.tex(T('cob'), 8, proj='FLAT', rot=(0, 0, math.pi / 2)); wet = cob.noise(.45, 5, .40, .62); cob.color(cob.mix(cob.mix(a, (.55, .55, .57, 1), wet, 'MULTIPLY'), (.72, .7, .68, 1), cob.noise(.17, 3, .45, .6), 'MULTIPLY')).bump(cob.tex(T('cob_h', 1), 8, proj='FLAT', rot=(0, 0, math.pi / 2)), .017, .85); cob.rough(cob.math('SUBTRACT', .44, cob.math('MULTIPLY', wet, .24)))
slab = M('slab', .5, .4); a = slab.tex(T('slab'), 7.2, proj='FLAT', rot=(0, 0, math.pi / 2)); wet = slab.noise(.5, 5, .42, .62); slab.color(slab.mix(a, (.62, .60, .60, 1), wet, 'MULTIPLY')).bump(slab.tex(T('slab_h', 1), 7.2, proj='FLAT', rot=(0, 0, math.pi / 2)), .004, .8); slab.rough(slab.math('SUBTRACT', .55, slab.math('MULTIPLY', wet, .27)))
kst = M('kst', .5, .4); kst.color(kst.mix(kst.tex(T('plas'), 1.3), lin((172, 168, 152)), 1., 'MULTIPLY')).bump(kst.tex(T('plas'), .7), .01, .6)
church = M('church', .85, .2); church.color(church.mix(church.tex(T('church'), 9), (.72, .68, .62, 1), church.noise(.3, 5, .45, .7), 'MULTIPLY')).bump(church.tex(T('church_h', 1), 9), .03, .8)
carved = M('carved', .85, .2); carved.color(carved.mix(carved.tex(T('church'), 5), (.78, .72, .66, 1), 1., 'MULTIPLY')).bump(carved.tex(T('church_h', 1), 3.1), .02, .5)
_pl = {}
def plaster(c):
    if c not in _pl: m = M('pl', .88, .2); k = m.mix(m.tex(T('plas') if not _pl else _pl['im'], 5), lin(c), 1., 'MULTIPLY'); _pl.setdefault('im', [n for n in m.n if n.type == 'TEX_IMAGE'][0].image); z = m.node('ShaderNodeSeparateXYZ'); m.go(m.tc.outputs['Object'], z.inputs[0]); lo = m.math('SUBTRACT', 1.1, m.math('ADD', z.outputs[2], m.math('MULTIPLY', m.noise(1.3, 4, 0, 1), .9))); m.color(m.mix(k, (.62, .58, .54, 1), m.math('MINIMUM', m.math('MAXIMUM', lo, 0), 1.), 'MULTIPLY')).bump(m.tex(_pl['im'], 2), .006, .5); _pl[c] = m.m
    return _pl[c]
shut = M('shut', .5, .4); shut.color(shut.mix(shut.tex(T('shut'), 2.6), lin((150, 156, 150)), 1., 'MULTIPLY')).bump(shut.tex(T('shut'), 2.6), .02, .6)
wood = M('wood', .6, .35); wood.color(wood.mix(wood.tex(T('wood'), 2.), lin((128, 112, 98)), 1., 'MULTIPLY')); green = M('green', .5, .35, lin((38, 58, 46))); iron = M('iron', .45, .5, lin((26, 26, 28))); glass = M('glass', .08, .7, lin((14, 17, 22))); stone = kst; frame = M('fr', .6, .3, lin((96, 82, 66))); dirt = M('dirt', .95, .1, lin((44, 34, 26)))
litw = []
for c, k in (((1., .62, .26), 1.5), ((1., .74, .42), 2.4), ((1., .55, .22), .8)): # lit rooms: brighter towards the ceiling, curtain folds
    m = M('lit'); e = m.node('ShaderNodeEmission'); w = m.node('ShaderNodeTexWave'); w.inputs['Scale'].default_value = 2.2; w.inputs['Distortion'].default_value = 1.5; m.go(m.coord(), w.inputs[0]); m.go(m.mix((c[0] * .55, c[1] * .5, c[2] * .4, 1), (*c, 1), w.outputs[0]), e.inputs[0]); e.inputs[1].default_value = k; m.go(e.outputs[0], m.n['Material Output'].inputs[0]); m.m.cycles.emission_sampling = 'NONE'; litw.append(m.m)
leafy = leafmat('leafy', (40, 66, 26), (92, 116, 44), .3, .4)
def em(n, c, k): m = emit(n, c, k); m.cycles.emission_sampling = 'NONE'; return m
bulb = em('bulb', (1., .80, .50), 26); disc = em('disc', (.95, 1., .84), 45); lant = em('lant', (1., .88, .66), 14)

# ------------------------------------------------------------------ ground
L0, L1 = -75, 85
def lane(u): return 0 * u
plane('cob', L0, L1, KR, KL, 0, cob.m, root); plane('slabL', L0, L1, KL + .24, LV + 14, .012, slab.m, root); plane('slabR', L0, L1, RV - 14, KR - .24, .012, slab.m, root)
q = np.random.default_rng(5)
for v0, v1 in ((KL, KL + .24), (KR - .24, KR)):
    u = L0
    while u < L1: l = q.uniform(.55, 1.05); box('k', u + .006, u + l - .006, v0 + .004, v1 - .004, -.2, .014 + q.uniform(-.004, .004), kst.m, root, .014); u += l
for u in (24.5, -27): plane('band', u, u + 3.2, KR - .1, KL + .1, .008, slab.m, root) # slab bands across the lane, as in the photo
box('mh', 5.6, 6.25, -.9, -.25, -.02, .012, iron.m, root)

# ------------------------------------------------------------------ house fronts. Local frame: x along the wall, -y out of it, z up
class Front:
    def __init__(s, u, v, ang, w, h, mat, parent=root): s.o = link(bpy.data.objects.new('F', None), parent); s.o.location = (u, v, 0); s.o.rotation_euler[2] = R(ang); s.w, s.h, s.m = w, h, mat; s.holes = []; PRO.append((s, []))
    def box(s, *a, bevel=0): *b, m = a; return box('b', *b, m, s.o, bevel)
    def tube(s, L, m, k=8): return mesh('t', *tubes([(np.array(p, float), r if np.ndim(r) else [r] * len(p)) for p, r in L], k), m, root=s.o, smooth=True)
    def hole(s, x0, x1, z0, z1): s.holes.append((x0, x1, z0, z1))
    def build(s, depth=.28):
        X = sorted({0, s.w, *[a for h in s.holes for a in h[:2]]}); Z = sorted({-.1, s.h, *[a for h in s.holes for a in h[2:]]}); V, F = [], []
        def quad(*p): V.extend(p); F.append([len(V) - 4 + i for i in range(4)])
        for x0, x1 in zip(X, X[1:]):
            for z0, z1 in zip(Z, Z[1:]):
                if not any(h[0] <= x0 and x1 <= h[1] and h[2] <= z0 and z1 <= h[3] for h in s.holes): quad((x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1))
        for a, b, c, d in s.holes: e = depth; quad((a, 0, c), (a, e, c), (a, e, d), (a, 0, d)); quad((b, e, c), (b, 0, c), (b, 0, d), (b, e, d)); quad((a, 0, d), (a, e, d), (b, e, d), (b, 0, d)); quad((a, e, c), (a, 0, c), (b, 0, c), (b, e, c))
        mesh('front', V, np.array(F), s.m, root=s.o)
    def window(s, x, z, w=1.0, h=1.5, lit=None, blinds=0., sur=True, bal=False, grille=False):
        a, b, c, d = x - w / 2, x + w / 2, z, z + h; s.hole(a, b, c, d); y = .2; mesh('p', [(a, y, c), (b, y, c), (b, y, d), (a, y, d)], [(0, 1, 2, 3)], glass.m if lit is None else litw[lit], root=s.o)
        for k in ((a, a + .06, c, d), (b - .06, b, c, d), (a, b, c, c + .07), (a, b, d - .06, d), (x - .035, x + .035, c, d)): s.box(k[0], k[1], y - .05, y + .01, k[2], k[3], frame.m)
        if blinds: s.box(a + .02, b - .02, y - .09, y - .06, d - h * blinds, d, green.m)
        if sur: k = .14; [s.box(*t, stone.m) for t in ((a - k, a, -.035, .02, c, d + k), (b, b + k, -.035, .02, c, d + k), (a - .001, b + .001, -.04, .02, d, d + k))]; (not bal) and s.box(a - .2, b + .2, -.12, .02, c - .1, c, stone.m)
        if bal: s.balcony(x, z, w + .9)
        if grille: s.tube([([(q, .05, c), (q, .05, (c + d) / 2), (q, .05, d)], .011) for q in np.arange(a + .1, b, .14)] + [([(a, .05, q), (x, .05, q), (b, .05, q)], .012) for q in np.arange(c + .2, d, .45)], iron.m, 5)
    def balcony(s, x, z, w, out=.75, plants=None):
        s.box(x - w / 2, x + w / 2, -out, 0, z - .13, z - .02, stone.m, bevel=.02); s.box(x - w / 2 + .08, x + w / 2 - .08, -out + .1, 0, z - .2, z - .13, stone.m); a, b, o = x - w / 2 + .05, x + w / 2 - .05, -out + .05; L = [([(a, 0, z + h), (a, o, z + h), (b, o, z + h), (b, 0, z + h)], .018) for h in (.08, 1.02)]
        L += [([(q, o, z), (q, o, z + .5), (q, o, z + 1.02)], .008) for q in np.arange(a, b + .01, .115)] + [([(e, q, z), (e, q, z + .5), (e, q, z + 1.02)], .008) for e in (a, b) for q in np.arange(o, 0, .115)]; s.tube(L, iron.m, 5)
        for q in (x - w * .32, x + w * .32): s.tube([([(q, 0, z - .75), (q, -out * .45, z - .45), (q, -out * .85, z - .2)], .025)], iron.m, 6)
        PRO[[p[0] for p in PRO].index(s)][1].append((x - w / 2, x + w / 2, -out, 0, z - .2, z + .02))
        if plants if plants is not None else g.random() < .45: c = np.c_[g.uniform(a, b, 900), g.normal(o - .05, .09, 900), z + g.normal(.55, .28, 900)]; mesh('pl', *leafcards(g, c, .05)[:2], leafy, attr={'rnd': np.repeat(g.random(900), 4)}, root=s.o)
    def door(s, x, w=1.2, h=2.5, m=None, arch=False):
        s.hole(x - w / 2, x + w / 2, -.1, h); s.box(x - w / 2, x + w / 2, .2, .25, 0, h, (m or wood).m); k = .2; [s.box(*t, stone.m) for t in ((x - w / 2 - k, x - w / 2, -.05, .02, 0, h + k), (x + w / 2, x + w / 2 + k, -.05, .02, 0, h + k), (x - w / 2, x + w / 2, -.055, .02, h, h + k))]
        if m is None: [s.box(x + e * w * .25 - w * .17, x + e * w * .25 + w * .17, .17, .2, z0, z1, wood.m, bevel=.015) for e in (-1, 1) for z0, z1 in ((.2, 1.0), (1.15, h - .2))]
    def top(s, over=.45): s.box(-.05, s.w + .05, -over, .3, s.h, s.h + .12, frame.m); s.box(-.05, s.w + .05, -over * .5, .3, s.h - .16, s.h, stone.m); s.box(-.05, s.w + .05, -over - .1, .4, s.h + .12, s.h + .2, stone.m); s.tube([([(0, -over - .08, s.h + .06), (s.w / 2, -over - .08, s.h + .05), (s.w, -over - .08, s.h + .04)], .07)], iron.m, 8)
    def pipe(s, x): s.tube([([(x, -.07, 0), (x, -.07, s.h / 2), (x, -.07, s.h - .1)], .045)], kst.m, 8)
    def cable(s, z): x = np.linspace(0, s.w, 24); s.tube([(np.c_[x, np.full(24, -.03), z + .05 * np.sin(x * 2.1) + g.normal(0, .01, 24)], .011), (np.c_[x, np.full(24, -.035), z - .07 + .04 * np.sin(x * 1.7 + 1)], .009)], iron.m, 5)
PRO = []
def house(u, v, ang, w, h, col, seed, lit=.25, ground=None, floors=None):
    """an ordinary old house: door, shop shutter, balconies"""
    global g; g = np.random.default_rng(seed); f = Front(u, v, ang, w, h, plaster(col)); n = max(2, int(w / 2.6)); xs = (np.arange(n) + .5) * w / n; fl = floors or max(2, int((h - 3.4) / 2.9 + .5)); fh = (h - 3.6) / fl
    for i, x in enumerate(xs):
        k = ground[i % len(ground)] if ground else g.choice(['door', 'door', 'win', 'shop'])
        if k == 'door': f.door(x, 1.15, 2.6)
        elif k == 'shop': f.door(x, min(1.75, w / n - .8), 2.6, shut)
        elif k == 'win': f.window(x, 1.0, 1.0, 1.4, lit=int(g.integers(3)) if g.random() < lit else None, grille=True)
    for q in range(fl):
        z = 3.75 + q * fh; b = g.random() < .6
        for x in xs: l = int(g.integers(3)) if g.random() < lit else None; bb = b and g.random() < .8; f.window(x, z if bb else z + .55, 1.0, 2.15 if bb else 1.4, lit=l, blinds=g.choice([0, 0, .35, .6, 1.]) if l is None else g.choice([0, .3]), bal=bb)
    f.build(); f.top(); f.pipe(w - .25); f.cable(3.35); return f

# left, first house in the photo: yellow plaster with street name and tag, standing back at the little square
YEL = (212, 198, 156); f = Front(-9.2, LV + .2, 0, 9.4, 10.5, plaster(YEL)); g = np.random.default_rng(1)
f.door(1.3, 1.1, 2.5, shut); f.window(3.6, 3.9, 1., 2.2, bal=True, blinds=.5, sur=False); f.window(.9, 4.2, .9, 1.5, blinds=1.); f.window(6.3, 1.9, .8, 1.5, blinds=1., sur=False); f.window(6.6, 4.4, .9, 1.4, lit=1, blinds=.3); f.window(3.6, 7.2, 1., 1.6, lit=0); f.window(6.6, 7.2, .9, 1.4, blinds=.7); f.window(.9, 7.2, .9, 1.4); f.build(); f.top(); f.pipe(4.9); f.cable(3.75)
from PIL import Image, ImageDraw, ImageFont
def decal(f, img, x0, x1, z0, z1, y=-.012, alpha=None, rough=.4):
    m = M('dec', rough, .4); t = m.node('ShaderNodeTexImage', image=image(np.dstack([img, alpha]) if alpha is not None else img, f'd{len(bpy.data.images)}')); m.go(m.tc.outputs['UV'], t.inputs[0]); m.color(t.outputs[0]); alpha is not None and m.go(t.outputs[1], m.b.inputs['Alpha']); mesh('decal', [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [(0, 1, 2, 3)], m.m, uv=[(0, 0), (1, 0), (1, 1), (0, 1)], root=f.o)
im = Image.new('RGB', (900, 580), (24, 26, 30)); d = ImageDraw.Draw(im); d.rectangle((14, 14, 885, 565), outline=(214, 214, 208), width=10); F_ = lambda z: ImageFont.truetype('/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-SemiBold.ttf', z); d.polygon([(130, 60), (185, 115), (130, 170), (75, 115)], outline=(214, 214, 208), width=12); d.text((330, 55), 'Plaça', (226, 226, 220), font=F_(120)); d.text((70, 245), 'dels Fanalets', (226, 226, 220), font=F_(112)); d.text((70, 390), 'de Sant Jaume', (226, 226, 220), font=F_(112))
f.box(7.45, 8.45, -.03, 0, 2.98, 3.62, iron.m); decal(f, np.array(im)[..., ::-1].copy(), 7.47, 8.43, 3.0, 3.6, -.034)
def tag(f, txt, font, x, z, h, col, seed): m = warp(letters(txt, FD + font, 220, np.random.default_rng(seed), 1, -10), np.random.default_rng(seed), 4, 40); m = cv2.GaussianBlur(m, (0, 0), 2.5); decal(f, np.full(m.shape + (3,), col[::-1], np.uint8), x, x + h * m.shape[1] / m.shape[0], z, z + h, alpha=m, rough=.6)
tag(f, 'OC', 'sedgwick-ave-display.woff', 6.9, .95, 1.15, (150, 22, 30), 3); tag(f, 'NIL', 'permanent-marker.woff', 2.3, 1.2, .5, (30, 34, 50), 4)
nd = np.zeros((400, 400, 3), np.uint8); nd[:] = (150, 150, 150); cv2.circle(nd, (200, 200), 198, (40, 34, 190), -1); cv2.circle(nd, (200, 200), 150, (170, 80, 36), -1); cv2.line(nd, (96, 96), (304, 304), (40, 34, 190), 44); al = np.zeros((400, 400), np.uint8); cv2.circle(al, (200, 200), 197, 255, -1)
f.tube([([(7.3, -.55, 0), (7.3, -.55, 1.4), (7.3, -.55, 2.75)], .03)], kst.m); decal(f, nd, 7.0, 7.6, 2.1, 2.7, -.59, al); f.box(7.05, 7.55, -.6, -.585, 1.8, 2.03, stone.m)
# ------------------------------------------------------------------ the church wall
C0, CL, CH = .2, 19.8, 13.; c = Front(C0, LV, 0, CL, CH, church.m); g = np.random.default_rng(4); BL = carved.m
c.hole(3.0, 4.1, .15, 3.6); c.box(3.0, 4.1, .24, .29, .15, 3.6, wood.m); c.box(2.85, 4.25, -.18, .3, -.05, .15, stone.m); c.hole(11.3, 11.7, 2.9, 5.6); c.box(11.3, 11.7, .25, .28, 2.9, 5.6, glass.m); c.hole(9.0, 9.35, 7.4, 9.2); c.box(9., 9.35, .25, .28, 7.4, 9.2, glass.m)
def lathe(prof, x, y, m, n=28, fl=0):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); P = np.array(prof, float); k = 1 - fl * np.abs(np.sin(a * n / 8)); V = np.concatenate([np.c_[x + r * k * np.cos(a), y + r * k * np.sin(a), np.full(n, z)] for r, z in P]); i = (np.arange(len(P) - 1)[:, None] * n + np.arange(n)).ravel(); j = (np.arange(len(P) - 1)[:, None] * n + (np.arange(n) + 1) % n).ravel(); return mesh('lathe', V, np.stack([i, j, j + n, i + n], 1), m, root=c.o, smooth=True)
# portal with columns, oval medallion and niche
px = 7.4; pw = 1.75; c.hole(px - .62, px + .62, .9, 3.15); c.box(px - .62, px + .62, .24, .3, .9, 3.2, iron.m); c.box(px - pw - .5, px + pw + .5, -.16, .0, 0, .9, BL); c.box(px - pw - .1, px - .64, -.10, .02, .9, 8.0, BL); c.box(px + .64, px + pw + .1, -.10, .02, .9, 8.0, BL); c.box(px - .7, px + .7, -.10, .02, 3.95, 8., BL)
th = np.linspace(0, np.pi, 19); arch = lambda r, x, z, y: np.c_[x + r * np.cos(th), np.full(19, y), z + r * np.sin(th)]
V, F = [], []; r = .62 # spandrel round the niche arch
for t0, t1 in zip(th, th[1:]): b_ = len(V); V += [(px + r * math.cos(t0), -.10, 3.15 + r * math.sin(t0)), (px + r * math.cos(t1), -.10, 3.15 + r * math.sin(t1)), (px + r * 1.06 * math.cos(t1), -.10, 3.97), (px + r * 1.06 * math.cos(t0), -.10, 3.97)]; F.append((b_ + 1, b_, b_ + 3, b_ + 2))
mesh('sp', V, F, BL, root=c.o); V = [(px + r * math.cos(t), .02, 3.15 + r * math.sin(t)) for t in th]; mesh('ni', V, [tuple(range(18, -1, -1))], iron.m, root=c.o); c.tube([(arch(.66, px, 3.15, -.13), .06), (arch(.80, px, 3.15, -.11), .045), ([(px - .66, -.13, .9), (px - .66, -.13, 2), (px - .66, -.13, 3.15)], .06), ([(px + .66, -.13, .9), (px + .66, -.13, 2), (px + .66, -.13, 3.15)], .06)], BL)
c.box(px - 1.0, px + 1.0, -.38, 0, 1.0, 1.22, BL, bevel=.03); c.box(px - .85, px + .85, -.26, 0, .82, 1.0, BL, bevel=.03); c.box(px - 1.15, px + 1.15, -.34, 0, 4.3, 4.5, BL, bevel=.03); c.box(px - 1.0, px + 1.0, -.24, 0, 4.15, 4.3, BL, bevel=.02)
tt = np.linspace(0, 2 * np.pi, 41); el = lambda a, b, y: np.c_[px + a * np.cos(tt), np.full(41, y), 6.15 + b * np.sin(tt)]; c.tube([(el(.62, 1.25, -.16), .09), (el(.78, 1.42, -.13), .05), (el(.48, 1.08, -.14), .035)], BL); o = lathe([(.46, -.02), (.40, .05), (.26, .1), (.01, .12)], 0, 0, plaster((222, 210, 180))); o.rotation_euler[0] = R(90); o.location = (px, -.12, 6.15); o.scale = (1, 2.4, 1)
for q in np.linspace(0, 2 * np.pi, 16, endpoint=False): c.tube([([(px + .82 * math.cos(q), -.13, 6.15 + 1.46 * math.sin(q)), (px + .92 * math.cos(q + .12), -.17, 6.15 + 1.58 * math.sin(q + .12)), (px + .98 * math.cos(q + .3), -.13, 6.15 + 1.62 * math.sin(q + .3))], [.05, .06, .015])], BL, 6)
for e in (-1, 1):
    x = px + e * (pw + .02); c.box(x - .42, x + .42, -.86, 0, 0, .35, BL, bevel=.03); c.box(x - .35, x + .35, -.78, 0, .35, 1.75, BL, bevel=.03); c.box(x - .42, x + .42, -.86, 0, 1.75, 1.95, BL, bevel=.03)
    lathe([(.33, 1.95), (.36, 2.02), (.33, 2.10), (.28, 2.14), (.31, 2.22), (.265, 2.32), (.27, 3.4), (.25, 5.2), (.225, 7.0), (.26, 7.05), (.23, 7.12), (.25, 7.2), (.30, 7.42), (.40, 7.62), (.42, 7.7)], x, -.42, BL, 40, .10); c.box(x - .43, x + .43, -.86, 0, 7.7, 7.85, BL, bevel=.03)
    c.tube([(np.c_[x + e * (.62 + .22 * np.sin(np.linspace(0, 5.5, 20))), np.full(20, -.12), np.linspace(2.2, 6.6, 20)], np.linspace(.12, .05, 20))], BL)
c.box(px - pw - .6, px + pw + .6, -.92, 0, 7.85, 8.15, BL, bevel=.03); c.box(px - pw - .5, px + pw + .5, -.72, 0, 8.15, 8.6, BL, bevel=.02); c.box(px - pw - .75, px + pw + .75, -1.05, 0, 8.6, 8.8, BL, bevel=.04)
for e in (-1, 1): a = np.linspace(0, 1.25, 12); c.tube([(np.c_[px + e * (2.1 - 1.7 * np.sin(a)), np.full(12, -.5), 8.85 + 1.5 * (1 - np.cos(a))], np.linspace(.2, .12, 12))], BL); lathe([(.12, 8.8), (.2, 8.95), (.1, 9.1), (.22, 9.4), (.05, 9.75), (.01, 9.8)], px + e * 2.05, -.5, BL)
# pointed portal in the pink part
gx = 15.4; gw = 1.25; c.hole(gx - gw, gx + gw, -.1, 3.0); c.box(gx - gw, gx + gw, .24, .28, 0, 5.3, iron.m); [c.box(gx + e * gw / 2 - gw * .46, gx + e * gw / 2 + gw * .46, .16, .22, .05, 3.0, wood.m) for e in (-1, 1)]
def ogive(w, z0, rise, y, n=14): R_ = (w * w + rise * rise) / (2 * w); a1 = math.asin(rise / R_); a = np.linspace(0, a1, n); l = np.c_[gx + w - R_ + R_ * np.cos(a), np.full(n, y), z0 + R_ * np.sin(a)]; m = l.copy(); m[:, 0] = 2 * gx - m[:, 0]; return np.r_[l, m[::-1][1:]]
O = ogive(gw, 3.0, 2.0, .0); mesh('tym', np.c_[O[:, 0], np.full(len(O), -.02), O[:, 2]], [tuple(range(len(O)))[::-1]], plaster((206, 176, 150)), root=c.o)
for k, (w, y, r) in enumerate(((1.30, -.06, .08), (1.52, -.16, .10), (1.78, -.26, .11), (2.06, -.34, .12))): P = ogive(w, 3.0, 2.0 + (w - 1.25) * 1.3, y); c.tube([(P, r)] + [([(gx + e * w, y, .5), (gx + e * w, y, 1.8), (gx + e * w, y, 3.0)], r * .8) for e in (-1, 1)], BL); [c.box(gx + e * w - .15, gx + e * w + .15, y - .14, 0, 2.86, 3.08, BL, bevel=.03) for e in (-1, 1)]; [c.box(gx + e * w - .16, gx + e * w + .16, y - .15, 0, 0, .5, BL, bevel=.03) for e in (-1, 1)]
c.tube([([(gx, -.4, 6.0), (gx, -.42, 6.6), (gx, -.4, 7.1)], [.12, .16, .03])], BL); lathe([(.05, 6.4), (.25, 6.55), (.1, 6.7), (.2, 6.85), (.02, 7.15)], gx, -.42, BL)
for e in (-1, 1): # twisted columns
    t = np.linspace(0, 1, 60); c.tube([(np.c_[gx + e * 2.55 + .07 * np.cos(t * 26 + p), -.32 + .07 * np.sin(t * 26 + p), .6 + 3.6 * t], .085) for p in (0, 2.09, 4.19)], BL, 8); c.box(gx + e * 2.55 - .22, gx + e * 2.55 + .22, -.55, 0, 0, .6, BL, bevel=.03); lathe([(.15, 4.2), (.24, 4.45), (.26, 4.6), (.12, 4.7), (.1, 5.2), (.18, 5.35), (.02, 5.9)], gx + e * 2.55, -.32, BL)
c.tube([([(q, .05, 0), (q, .05, 1.5), (q, .05, 3.)], .012) for q in np.arange(gx - gw + .1, gx + gw, .16)] + [([(gx - gw, .05, z), (gx, .05, z), (gx + gw, .05, z)], .014) for z in (.6, 1.6, 2.5)], iron.m, 5); c.box(12.3, 12.7, -.02, .3, 0, 2.6, iron.m)
c.build(.3); c.window(18.9, 6.2, 1., 2.1, bal=True, blinds=1., sur=False); c.box(0, CL, -.35, .3, CH, CH + .3, BL); c.box(0, CL, -.2, .3, CH - .3, CH, BL); c.cable(5.1); c.box(1.0, 1.35, -.14, 0, 3.6, 4.05, stone.m); c.tube([([(1.1, -.05, 4.05), (1.12, -.05, 7), (1.0, -.05, 12.9)], .02)], iron.m); c.box(0, 1.3, -.02, .02, 0, .8, stone.m)
# ------------------------------------------------------------------ the other houses; the street bends to the right far up and to the left behind
OC, ROSE, GREY, CRE = (190, 164, 122), (182, 146, 128), (164, 160, 150), (208, 196, 170)
house(23., LV - .3, -7, 9, 11, GREY, 11, .2); house(32., LV - 1.5, -14, 9, 12.5, OC, 12, .3); house(40.8, LV - 3.8, -24, 10, 11, CRE, 13, .3); house(50, LV - 8.0, -40, 12, 12, ROSE, 14, .35); house(59.3, -16, -75, 14, 12, OC, 15, .4)
house(20.05, LV + 6.2, -90, 6, 12, GREY, 16, 0) # side lane beside the church
for u, w, h, col, sd in ((-1.8, 8.6, 11.5, CRE, 21), (7.2, 9.0, 10.5, ROSE, 22), (15.8, 8.6, 12.5, OC, 23), (24.6, 8.8, 11, GREY, 24), (-10.8, 9., 12, OC, 25), (-20, 9.2, 10.5, ROSE, 26), (-29.6, 9.6, 12, CRE, 27)): house(u, RV, 180, w, h, col, sd, .26)
house(33.6, RV - .9, 172, 9, 12, CRE, 28, .3); house(42.4, RV - 2.8, 164, 9, 11, OC, 29, .3); house(51, RV - 6.2, 156, 9, 12, ROSE, 30, .3); house(59, RV - 11, 148, 9.5, 11, GREY, 32, .3)
house(-18.6, LV, 0, 9.4, 12, ROSE, 41, .3); house(-28.4, LV, 0, 9.8, 11, GREY, 42, .3); house(-38, LV - 1.0, 6, 9.8, 12.5, CRE, 43, .3); house(-47.5, LV - 2.6, 10, 9.8, 11, OC, 44, .3); house(-39, RV + 1.2 - 1.2, 186, 9.6, 11, OC, 45, .3); house(-48.4, RV + 1.1, 188, 9.6, 12, GREY, 46, .3); house(-58, 9, -95, 18, 12, CRE, 47, .45)
# ------------------------------------------------------------------ lamps
def light(kind, p, power, col, size=.1, aim=None, cone=120, blend=.6):
    l = bpy.data.lights.new('l', kind); l.energy = power; l.color = col; l.shadow_soft_size = size
    if kind == 'SPOT': l.spot_size = R(cone); l.spot_blend = blend
    o = link(bpy.data.objects.new('l', l), root); o.location = p; aim is not None and setattr(o, 'rotation_euler', (Vector(aim) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()); return o
HANG = [(-31, .3), (-19.5, .1), (-8.6, .5), (4.2, .3), (14.5, .3), (26, .2), (38, -.6)]
for u, v in HANG: # green lamps on wires
    z = 6.3; a = np.linspace(0, 2 * np.pi, 24, endpoint=False); P = [(.03, .42), (.07, .40), (.09, .26), (.16, .20), (.40, .02), (.42, 0), (.39, -.005), (.14, .16)]; n = 24; V = np.concatenate([np.c_[u + r * np.cos(a), v + r * np.sin(a), np.full(n, z + h)] for r, h in P]); i = (np.arange(7)[:, None] * n + np.arange(n)).ravel(); j = (np.arange(7)[:, None] * n + (np.arange(n) + 1) % n).ravel()
    mesh('hl', V, np.stack([i, j, j + n, i + n], 1), green.m, root=root, smooth=True); V = np.r_[[(u, v, z + .03)], np.c_[u + .27 * np.cos(a), v + .27 * np.sin(a), np.full(n, z + .03)]]; mesh('hd', V, [(0, 1 + (k + 1) % n, 1 + k) for k in range(n)], disc, root=root); mesh('wire', *tubes([(np.array([(u, RV, z + 1.1), (u, v - 2, z + .62), (u, v, z + .5), (u, v + 2, z + .62), (u, LV, z + 1.1)]), [.009] * 5)], 5), iron.m, root=root)
    light('SPOT', (u, v, z - .02), 420, (.98, 1., .80), .16, (u, v, 0), 112, .7); LAMPS.append(((u, v, z), .42, (.98, 1., .82), 60))
for u, k, col, e in ((-3.4, 120, (1., .84, .5), 1.), (1.5, 240, (1., .80, .42), 1.), (4.9, 330, (1., .80, .38), .8), (10.4, 330, (1., .76, .34), .9), (12.6, 420, (1., .43, .30), .9), (15.6, 330, (1., .40, .30), 1.7), (18.6, 380, (1., .38, .30), 1.), (7.6, 150, (1., .74, .4), 2.)): light('SPOT', (u, LV - 1.15 * e, 8.6), k * 3.9, col, .06, (u + .1, LV + .1, 1.6), 52, .8); box('spotb', u - .06, u + .06, LV - .3, LV, 8.7, 8.85, iron.m, root)
def lantern(u, v, side, z=4.1, k=60, col=(1., .84, .58)): # wall lantern on a bracket
    o = v - side * .62; box('la', u - .13, u + .13, o - .13, o + .13, z, z + .36, lant, root); boxes('lf', [(u + a - .012, u + a + .012, o + b - .012, o + b + .012, z - .02, z + .4) for a in (-.14, .14) for b in (-.14, .14)] + [(u - .17, u + .17, o - .17, o + .17, z + .37, z + .42), (u - .1, u + .1, o - .1, o + .1, z + .42, z + .52), (u - .15, u + .15, o - .15, o + .15, z - .05, z - .01)], iron.m, root); mesh('br', *tubes([(np.array([(u, v, z + .1), (u, v - side * .3, z + .55), (u, o, z + .5)]), [.018] * 3)], 6), iron.m, root=root)
    light('POINT', (u, o - side * .2, z + .1), k, col, .12); LAMPS.append(((u, o, z + .18), .3, col, 34))
for u, sd in ((-5.9, 1), (-15, -1), (-24, 1), (-34, -1), (9.4, -1), (22.5, -1), (33, 1), (45, -1), (-44, 1), (.4, -1)): lantern(u, (LV + .2 if u == -5.9 else LV) if sd > 0 else RV, sd)
light('POINT', (57, -4, 4), 420, (1., .74, .46), .3); light('POINT', (-54, 0, 4), 420, (1., .72, .42), .3); light('POINT', (21.5, LV + 2.5, 3), 40, (1., .8, .55), .2)
# strings of small lights
BU = []
def string(p, q, sag, n=None):
    p, q = np.array(p, float), np.array(q, float); L = np.linalg.norm(q - p); n = n or int(L / .42); t = np.linspace(0, 1, n * 2 + 1); P = p + (q - p) * t[:, None]; P[:, 2] -= sag * 4 * t * (1 - t); mesh('st', *tubes([(P, np.full(len(P), .007))], 4), iron.m, root=root); BU.extend(P[1::2] - [0, 0, .07])
Z = 6.4
for a, b, sg in (((-22, LV), (-15, RV), 1.1), ((-15, RV), (-9.4, LV + .1), 1.2), ((-9.2, LV + .1), (-3.6, RV), 1.1), ((-3.4, RV), (2.6, LV), 1.2), ((2.8, LV), (8.6, RV), 1.1), ((8.8, RV), (14.5, LV), 1.2), ((14.7, LV), (20.5, RV), 1.2), ((20.7, RV), (27, LV - .2), 1.2), ((27.2, LV - .3), (33, RV - .6), 1.2), ((33, RV - .6), (40, LV - 2), 1.2), ((9, RV), (24, LV), 2.3), ((-28, RV), (-22, LV), 1.1), ((-34, LV - .2), (-28, RV), 1.1)): string((*a, Z + .4 * math.sin(a[0])), (*b, Z + .4 * math.sin(b[0])), sg)
B = np.array(BU); ico = np.array([(0, 0, 1), (.8, 0, .2), (0, .8, .2), (-.8, 0, .2), (0, -.8, .2), (0, 0, -.9)]) * .042; fi = np.array([(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (5, 2, 1), (5, 3, 2), (5, 4, 3), (5, 1, 4)]); mesh('bulbs', (B[:, None] + ico[None]).reshape(-1, 3), (fi[None] + 6 * np.arange(len(B))[:, None, None]).reshape(-1, 3), bulb, root=root); print('bulbs', len(B))
for i in range(0, len(B), 7): light('POINT', B[i] - [0, 0, .1], 3.5, (1., .78, .48), .05)
# ------------------------------------------------------------------ planters
PL = [(-6.0, 4.5, 0), (7.4, -4.1, 0), (9.6, -4.1, 0), (-9.6, -4.2, 0), (-13.5, 4.6, 0), (17, -4.1, 0), (-20, -4.2, 0), (22, 4.7, 0)]
for u, v, _ in PL:
    g = np.random.default_rng(int(u * 10) % 99); box('pb', u - .62, u + .62, v - .3, v + .3, .03, .58, iron.m, root, .015); box('pe', u - .58, u + .58, v - .26, v + .26, .5, .57, dirt.m, root); n = 2600; q = g.integers(0, 4, n); cen = np.array([(-.35, 0, .72), (.38, .02, .75), (.0, 0, .70), (.05, 0, 1.15)])[q]; sc = np.array([(.17, .15, .10), (.17, .14, .13), (.2, .15, .1), (.24, .2, .24)])[q]
    c_ = cen + g.normal(0, 1, (n, 3)) * sc + [u, v, 0]; mesh('pf', *leafcards(g, c_, .045)[:2], leafy, attr={'rnd': np.repeat(g.random(n), 4)}, root=root); mesh('ps', *tubes([(np.array([(u + .05, v, .5), (u + .05 + a, v + b, .9), (u + .05 + 2 * a, v + 2 * b, 1.3)]), [.014, .01, .005]) for a, b in g.normal(0, .07, (6, 2))], 5), bark.m if 'bark' in globals() else frame.m, root=root)
# ------------------------------------------------------------------ sky
def sky(w=1024): d = world_dirs(w); e = np.clip(d[..., 2], 0, 1)[..., None]; c = np.array([.030, .024, .022]) * (1 - e) ** 2 + np.array([.0028, .0034, .0060]); c = c * (1 + .25 * np.clip(fbm(1024, 2.4, 5)[:w // 2, :, None], -2, 2) * (e > .02)); write_hdr(W + 'sky.hdr', np.maximum(c, .001))
sky(); world_image(W + 'sky.hdr', 1.)
# ------------------------------------------------------------------ proxy, picture
def proxy():
    P = [grid('g', -56, 60, RV - 13, LV + 6, 0, root, 40)]; bpy.context.view_layer.update()
    for f, bal in PRO:
        P.append(mesh('f', [(0, 0, 0), (f.w, 0, 0), (f.w, 0, f.h + .1), (0, 0, f.h + .1)], [(0, 1, 2, 3)], root=f.o))
        for b in bal: P.append(pbox('b', *b, f.o, 'xXyzZ'))
        if f.h > 9 and f is not c: P.append(pbox('e', -.05, f.w + .05, -.5, 0, f.h - .05, f.h + .2, f.o, 'xXyz'))
    for e in (-1, 1): x = px + e * (pw + .02); P += [pbox('c', x - .42, x + .42, -.86, 0, 0, 1.95, c.o, 'xXyZ'), pcyl('c', x, -.42, .29, .25, 1.95, 7.6, c.o, 14)]
    P += [pbox('c', px - pw - .7, px + pw + .7, -1., 0, 7.75, 8.8, c.o, 'xXyzZ')] + [pbox('p', u - .62, u + .62, v - .3, v + .3, 0, .58, root, 'xXyYZ') for u, v, _ in PL]
    bpy.context.view_layer.update(); os.makedirs(kit.ROOT + 'static/places/oldtown', exist_ok=True)
    for o in P: m = o.matrix_world.copy(); o.parent = None; o.matrix_world = m
    kit.export_proxy(P, kit.ROOT + 'static/places/oldtown/place.glb'); print('proxy triangles', sum(len(p.vertices) - 2 for o in P for p in o.data.polygons)); [bpy.data.objects.remove(o) for o in P]
def finish():
    x = read_exr(W + f'r{width}.exr'); f = lambda v, a, b: np.clip((v - a) / (b - a), 0, 1); y = cv2.GaussianBlur(x, (0, 0), 1.2) # night sky darker than the haze of the lamps
    k = f(y[..., 2] / (y[..., 0] + 1e-5), .68, .84) * f(-y.max(-1), -.09, -.05) * f(dirs(width)[..., 2], .02, .06); x = x * (1 - .72 * k[..., None]); x = bloom(x, .10, (3, 14, 70), 30); d = curve(x, 2.25, .0085, .60, 9.); d = grade(d, .84, 1.10, .32, (1.0, 1., 1.0)); b = cv2.GaussianBlur(d, (0, 0), 1.0 * width / 4096 + .3); save(W + 'pano.png', np.clip(d + (d - b) * .45, 0, 1), .010)
    L = []; eye = np.array([0, 0, 1.5])
    for (p, r, col, k) in sorted(LAMPS, key=lambda l: np.hypot(l[0][0], l[0][1])): D = world(*p) - eye; n = np.linalg.norm(D); n < 48 and L.append(dict(dir=kit.app_dir(D / n), size=round(max(1.1, 2 * math.degrees(r / n)), 2), color=list(col), power=round(k * min(1.4, 9 / n + .35), 1)))
    D = world(3, .2, 6.2); kit.finish('oldtown', W + 'pano.png', dict(id='oldtown', name='Old town, night', eye=[0, 1.5, 0], far=80, gain=1.25, shadow=.9, sun=dict(dir=kit.app_dir(D / np.linalg.norm(D)), color=[.98, 1, .84], intensity=.9), lights=L[:12], view=dict(pos=[4.7, 1.15, 5.0], target=[0, .62, 0]), start='light'))
if stage in ('all', 'proxy', 'render'): kit.pano_cam(); proxy()
s.cycles.adaptive_threshold = .035; s.cycles.adaptive_min_samples = 8
if stage in ('all', 'render'): kit.render(W + f'r{width}', width, spp, exr=True)
if stage != 'proxy': finish()
