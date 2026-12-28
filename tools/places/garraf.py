"""Garraf coast road. python3 garraf.py [width] [samples] [comp]   ('comp' reuses the last render)"""
import sys; sys.path.insert(0, '/home/claude/e46/tools/places')
from open_air import *
W = int(sys.argv[1]) if len(sys.argv) > 1 else 1024; SPP = int(sys.argv[2]) if len(sys.argv) > 2 else 24; COMP = 'comp' in sys.argv
if not COMP or 'ground' in sys.argv: take()      # one turn in the queue for textures, scene, render and composite
D = P + 'garraf/'; ph = load(P + 'photos/garraf.png'); YAW, F, CX, HY = 222., 1900., 594., 1055.; GLOW = 200.
A, E = grid(W)

# ---------- sky from the photo's colours: glow side = photo, away from it = invented dusk
def sky(A, E, features=True):
    el = np.r_[0, deg(np.arctan((HY - np.arange(1048, -1, -8)) / F))]; s = np.array([np.median(ph[max(0, int(y) - 4):int(y) + 5, 560:900].reshape(-1, 3), 0) for y in np.r_[1049, np.arange(1048, -1, -8)]])
    s = np.stack([np.convolve(np.pad(s[:, k], 3, 'edge'), np.ones(7) / 7, 'valid') for k in range(3)], 1); el = np.r_[-90, el, 40, 60, 90]; s = np.vstack([s[:1], s, [[.185, .262, .352], [.125, .19, .285], [.085, .14, .23]]]); g = np.stack([np.interp(E, el, s[:, k]) for k in range(3)], -1)
    n = np.array([[-90, .26, .24, .30], [0, .26, .24, .30], [3, .31, .27, .33], [8, .30, .29, .37], [16, .22, .27, .37], [29, .165, .23, .335], [50, .115, .175, .275], [90, .085, .14, .23]]); b = np.stack([np.interp(E, n[:, 0], n[:, k]) for k in (1, 2, 3)], -1)
    d = np.abs(diff(A, GLOW)); w = np.exp(-(np.maximum(d - 25, 0) / 62) ** 2); o = mix(b, g, w); red = np.exp(-((d - 75) / 40) ** 2) * np.exp(-np.maximum(E, 0) / 6); o = o * mix(np.ones(3), np.array([1.03, .84, .80]), red)   # deeper red at the sides of the glow
    if not features: return o
    bg = cv2.GaussianBlur(cv2.medianBlur((ph[:1056] * 255).astype(np.uint8), 91).astype(np.float32) / 255, (0, 0), 12); ra = np.clip(ph[:1056] / np.maximum(bg, .02), .1, 1.6); m = np.zeros(ra.shape[:2], np.float32)
    for x0, y0, x1, y1 in [(38, 978, 185, 1012), (480, 966, 615, 994), (702, 918, 740, 944), (726, 984, 912, 1014), (925, 984, 1000, 1016), (832, 914, 912, 936), (1005, 885, 1040, 899), (1152, 878, 1189, 906)]: m[y0:y1, x0:x1] = 1
    m = cv2.GaussianBlur(m, (0, 0), 3) * smooth(0, 6, np.arange(1056)[::-1])[:, None] * smooth(2, 14, np.arange(1189))[None] * (1 - smooth(1170, 1184, np.arange(1189)))[None]; ra = np.clip(1 + (ra - 1) * m[..., None], 0, 1)
    rb = ra.copy(); rb[910:950, 695:750] = 1
    for yaw, f, flip, cut in [(YAW, F, 0, 0), (190, 2300, 1, 0), (163, 1500, 0, 0), (128, 2000, 1, 0), (96, 1500, 0, 0)]:
        i = ra if yaw == YAW else rb; i = i[:, ::-1] if flip else i; v, x, y = project(i, A, E, yaw, f, CX, HY - 2, cv2.BORDER_CONSTANT); ok = (x > 6) & (x < 1180) & (y > 2) & (y < 1053); o = np.where(ok[..., None], o * np.clip(v, 0, 1), o)
    for x0, y0, x1, y1 in [(187, 512, 212, 548), (488, 683, 505, 699)]:       # moon and evening star
        c = np.zeros_like(ph); q = ph[y0:y1, x0:x1]; c[y0:y1, x0:x1] = np.clip(q - np.median(q.reshape(-1, 3), 0) - .03, 0, 1) * 1.5; v, x, y = project(c, A, E, YAW, F, CX, HY, cv2.BORDER_CONSTANT); o = o + np.clip(v, 0, 1)
    r = np.random.default_rng(4); return o
SKY = sky(A, E)

# ---------- hill: how high it stands above the horizon in each direction, and where its foot runs
FOOT = np.array([(-500, 105), (-260, 48), (-150, 22), (-90, 9), (-55, 4), (-35, -1), (-22, -8), (-12, -12.5), (0, -13.5), (9, -12.5), (14.5, -8), (17, 0), (19.5, 9.5), (22.5, 13.5), (34, 22), (46, 34), (56, 52), (58, 80)], float)
TOP = np.array([(0, 21), (25, 18.5), (50, 12), (70, 7.5), (84, 3.6), (93, 1.2), (99, .2), (101, -1), (225, -1), (232, 1.2), (239.4, 2.6), (247, 6.5), (258, 11), (275, 16), (300, 21), (330, 23), (360, 21)], float)
def foot_dist(X, Y):
    """distance to the hill foot, positive inland"""
    best = np.full(X.shape, 1e9); sg = np.zeros(X.shape)
    for p, q in zip(FOOT[:-1], FOOT[1:]):
        v = q - p; t = np.clip(((X - p[0]) * v[0] + (Y - p[1]) * v[1]) / (v @ v), 0, 1); dx, dy = X - p[0] - t * v[0], Y - p[1] - t * v[1]; d = np.hypot(dx, dy); s = -(v[0] * dy - v[1] * dx); c = d < best - 1e-9; best = np.where(c, d, best); sg = np.where(c, np.sign(s), sg)
    return best * sg
def nz(X, Y, s, seed):
    r = np.random.default_rng(seed); o = np.zeros(X.shape)
    for k in range(7): a = r.random() * 6.283; f = 2 * math.pi / s * (1 + 1.7 * r.random()); o += np.sin(X * math.cos(a) * f + Y * math.sin(a) * f + r.random() * 6.283)
    return o / 1.9
def road_z(X, Y): return -.95 * smooth(8.2, 17, Y)
def inland(X, Y):      # directions in which the hill stands (the rest is sea or photo)
    a = deg(np.arctan2(-X, -Y)) % 360; return (a < 100) | (a > 236)
def hill(X, Y):
    d = foot_dist(X, Y); r = np.hypot(X, Y); a = (deg(np.arctan2(-X, -Y))) % 360; top = np.interp(a, TOP[:, 0], TOP[:, 1]); z0 = road_z(X, Y); lim = EYE + r * np.tan(rad(top)); cl = lambda v: np.clip(v, -1, 1); h1 = 2.6 + .8 * cl(nz(X, Y, 13, 1)); w1 = 1.25 + .3 * cl(nz(X, Y, 4, 2)); q = np.clip((d + .15 + .22 * nz(X, Y, 1.7, 11)) / w1, 0, 1); q = q + .055 * np.sin(q * 15 + 1.5 * nz(X, Y, 6, 12)) * (q > 0) * (q < 1); c = h1 * np.clip(q, 0, 1) ** .8 + (.13 * nz(X, Y, 2.4, 3) + .06 * nz(X, Y, .9, 4)) * smooth(.1, .8, d) * (1 - smooth(4, 9, d)); z = c + np.maximum(lim - 1.0 - c, 0) * smooth(1, 75, d) ** .8 + .5 * nz(X, Y, 14, 5) * smooth(3, 15, d) * np.clip(top / 8, 0, 1); z = np.minimum(z, np.maximum(lim - .3, z0 + .4)); return np.where(d < -.25, z0 - .4 - .3 * np.abs(d), z0 + np.maximum(z - z0, -.2))

def ground_pictures():
    """lay-by asphalt, gravel at the edges, road with its lines; written as pictures so that Blender holds them as bytes"""
    far = None
    for name, size, n in (('far', 90, 4096), ('near', 15, 4096)):
        img = asphalt(size, n, 1 if far is None else 2, .085, (1, .97, .93), macro=None if far is None else (far, 90)); px = size / n; c = Canvas(img, size); F_ = lambda f: full(f, size, n)
        wob = F_(lambda X, Y: .5 * nz(X, Y, 1.6, 7) + .35 * nz(X, Y, .5, 8)); d = F_(foot_dist); isl = F_(lambda X, Y: np.where(X < -30, -1, np.minimum(np.minimum(Y - 5.75, 8.0 - Y), 5.6 - X)))
        soil = np.maximum(smooth(-1.7, -.5, d + wob), smooth(-.25, .15, isl + .5 * wob)); fi = fbm(n, n, .12 / px, 9, 4) if px < .01 else fbm(n, n, .5 / px, 9, 4); dust = np.exp(-np.maximum(-d - 1, 0) / 1.8) * .55 + .5 * np.exp(-np.maximum(-isl, 0) / .35)
        multi(img, F_(lambda X, Y: 1 - .4 * smooth(8.0, 8.3, Y) * (1 - smooth(16.5, 17, Y)))); c.blend(np.clip(dust * (.6 + .5 * fi), 0, .8), (.13, .1, .07)); c.blend(soil, (.105, .08, .052)); multi(img, np.where(soil > .5, np.exp(.3 * fi), 1))
        for x_, y_, w_, h_, a_, v_ in [(-5.2, -3.8, 4.6, 1.3, .1, .62), (6.4, .8, 1.5, 5.2, -.06, .7), (2.2, -8.2, 6., 1.2, .03, 1.3), (-10, 1.5, 3, 4, .1, 1.25), (-3.5, 3.9, 2.6, 1.0, .0, .66)]:
            p = np.array([(-w_ / 2, -h_ / 2), (w_ / 2, -h_ / 2), (w_ / 2, h_ / 2), (-w_ / 2, h_ / 2)]) @ np.array([[math.cos(a_), math.sin(a_)], [-math.sin(a_), math.cos(a_)]]) + [x_, y_]; multi(img, 1 + (v_ - 1) * c.mask([p]) * (1 - soil)); c.blend(c.mask([strip(np.r_[p[k:k + 1], p[(k + 1) % 4:(k + 1) % 4 + 1]], .04) for k in range(4)]) * .8 * (1 - soil), (.018, .017, .016))
        c.paint([strip([(x_, 5.15), (x_ + 1.2, 5.15)], .1) for x_ in np.arange(-24, 5, 2.4)] + [strip([(x_, -8.4), (x_ + .9, -4.4)], .1) for x_ in np.arange(-10, 11, 2.9)], .42, wear=.6)
        if far is not None: c.blend(cracks(n, px, 3, 16, 6.) * .75 * (1 - soil), (.018, .017, .016))
        l1, l2 = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32); rr = np.random.default_rng(6)      # litter: small leaves and bits as in the photo's foreground
        for x, y in rr.random((2600 if far is not None else 5000, 2)) * size - size / 2:
            j, i = int((x + size / 2) / px), int((size / 2 - y) / px); den = math.exp(-max(0, -d[i, j] - .8) / 2.2) + .8 * math.exp(-max(0, -isl[i, j]) / .6) + .03
            if rr.random() < den: cv2.ellipse(l1 if rr.random() < .7 else l2, (j, i), (max(1, int(.016 / px * (.5 + rr.random()))), max(1, int(.007 / px))), rr.random() * 360, 0, 360, .85, -1, cv2.LINE_AA)
        c.blend(l1, (.03, .022, .012)); c.blend(l2, (.16, .10, .045))
        c.paint([strip([(-45, 8.25), (5.6, 8.25)], .16), strip([(-45, 15.7), (12, 15.7)], .15), strip([(-45, 11.6), (10, 11.6)], .12)], .5)
        # give-way line and STOP of the side road, on the spot of the photo
        o = lambda lat, dep: np.array([.669 * dep + .743 * lat, .743 * dep - .669 * lat]); p = o(1.52, 8.33); q = o(5.0, 9.05); u = (q - p) / np.linalg.norm(q - p); v = np.array([-u[1], u[0]]); T = lambda s: [p + u * x + v * y for x, y in s]; t = .13; w_, h_ = .52, 1.1
        def letter(ch, x):
            R = lambda x0, y0, x1, y1: T([(x + x0, y0), (x + x1, y0), (x + x1, y1), (x + x0, y1)])
            if ch == 'S': return [R(0, 0, w_, .17), R(0, .46, w_, .63), R(0, .93, w_, h_), R(w_ - t, .1, w_, .55), R(0, .55, t, 1.0)]
            if ch == 'T': return [R(0, .93, w_, h_), R(w_ / 2 - t / 2, 0, w_ / 2 + t / 2, 1.)]
            if ch == 'O': return [R(0, 0, w_, .17), R(0, .93, w_, h_), R(0, .1, t, 1.), R(w_ - t, .1, w_, 1.)]
            return [R(0, 0, t, h_), R(0, .93, w_, h_), R(0, .42, w_, .58), R(w_ - t, .5, w_, 1.)]
        c.paint(sum([letter(ch, k * .82) for k, ch in enumerate('STOP')], []), .5); s0, s1 = o(.2, 8.9), o(3.9, 12.3); c.paint([strip([s0, s1, s1 + (s1 - s0) * .9], .3)], .52); store(D + f'g_{name}.png', img); far = img if far is None else far

def build():
    import bpy, kit; from mathutils import Vector; kit.reset(); r = np.random.default_rng(1)
    a, e = grid(1024); L = lin(sky(a, e, False)); L = np.where((e < 0)[..., None], np.array([.028, .034, .042]), L); world_pano(L, 1.)
    gm = Mat('ground', .62, .35); f = gm.tex_xy(picture(D + 'g_far.png'), 90); ne = gm.tex_xy(picture(D + 'g_near.png'), 15); g = gm.n('NewGeometry'); sx = gm.n('SeparateXYZ'); gm.l(g.outputs['Position'], sx.inputs[0]); ab = [gm.n('Math', operation='ABSOLUTE') for _ in '12']; gm.l(sx.outputs[0], ab[0].inputs[0]); gm.l(sx.outputs[1], ab[1].inputs[0]); mx = gm.n('Math', operation='MAXIMUM'); gm.l(ab[0].outputs[0], mx.inputs[0]); gm.l(ab[1].outputs[0], mx.inputs[1]); mr = gm.n('MapRange'); mr.inputs[1].default_value = 7.0; mr.inputs[2].default_value = 7.4; gm.l(mx.outputs[0], mr.inputs[0]); m = gm.n('Mix', data_type='RGBA'); gm.l(mr.outputs[0], m.inputs[0]); gm.l(ne, m.inputs[6]); gm.l(f, m.inputs[7]); gm.base(m.outputs[2])
    xs = np.unique(np.r_[np.linspace(-500, -60, 60), np.linspace(-60, 60, 121)]); ys = np.unique(np.r_[np.linspace(-20, 8, 15), np.linspace(8, 18, 21), np.linspace(18, 120, 40)])
    def gz(X, Y): return road_z(X, Y) - np.where(Y > 17.4 + np.maximum(-X - 60, 0) * .13, 12., 0)      # behind the barrier the ground falls to the sea
    ground = terrain('ground', xs, ys, gz, gm.m, keep=lambda c: (c[:, 1] < 17.4 + np.maximum(-c[:, 0] - 60, 0) * .13) & ~((c[:, 0] > 15) & (c[:, 1] > 17)))
    # hill
    hm = Mat('hill', .9, .1); g = hm.n('NewGeometry'); s = hm.n('SeparateXYZ'); hm.l(g.outputs['Normal'], s.inputs[0]); n1 = hm.n('TexNoise'); n1.inputs['Scale'].default_value = 1.3; n1.inputs['Detail'].default_value = 9; n1.inputs['Roughness'].default_value = .65; hm.l(g.outputs['Position'], n1.inputs['Vector']); cr = hm.n('ValToRGB'); cr.color_ramp.elements[0].position = .32; cr.color_ramp.elements[0].color = (.06, .045, .03, 1); cr.color_ramp.elements[1].position = .68; cr.color_ramp.elements[1].color = (.36, .30, .23, 1); hm.l(n1.outputs[0], cr.inputs[0]); mr = hm.n('MapRange'); mr.inputs[1].default_value = .72; mr.inputs[2].default_value = .9; hm.l(s.outputs[2], mr.inputs[0]); m = hm.n('Mix', data_type='RGBA'); hm.l(mr.outputs[0], m.inputs[0]); hm.l(cr.outputs[0], m.inputs[6]); m.inputs[7].default_value = (.075, .06, .035, 1); hm.base(m.outputs[2]); vo = hm.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); vo.inputs['Scale'].default_value = 1.15; vm = hm.n('Mapping'); vm.inputs['Scale'].default_value = (1, 1, 1.7); dn = hm.n('MixRGB', _0=.16); hm.l(g.outputs['Position'], dn.inputs[1]); hm.l(n1.outputs[1], dn.inputs[2]); hm.l(dn.outputs[0], vm.inputs[0]); hm.l(vm.outputs[0], vo.inputs['Vector']); jm = hm.n('MapRange'); jm.inputs[1].default_value = .0; jm.inputs[2].default_value = .07; jm.inputs[3].default_value = .42; jm.inputs[4].default_value = 1; hm.l(vo.outputs[0], jm.inputs[0]); sc = hm.n('VectorMath', operation='SCALE'); hm.l(cr.outputs[0], sc.inputs[0]); hm.l(jm.outputs[0], sc.inputs['Scale']); hm.l(sc.outputs[0], m.inputs[6]); bp = hm.n('Bump'); bp.inputs['Strength'].default_value = .9; bp.inputs['Distance'].default_value = .25; hm.l(n1.outputs[0], bp.inputs['Height']); hm.l(bp.outputs[0], hm.b.inputs['Normal'])
    kp = lambda lo, hi: (lambda c: (lambda d: (d > lo) & (d < hi) & inland(c[:, 0], c[:, 1]))(foot_dist(c[:, 0], c[:, 1])))
    terrain('hill1', np.arange(-60, 62, .3), np.arange(-40, 60, .3), hill, hm.m, keep=kp(-.6, 12)); terrain('hill2', np.arange(-520, 200, 4.), np.arange(-170, 130, 4.), lambda X, Y: hill(X, Y) - .25, hm.m, keep=kp(6, 400))
    # plants of the garrigue
    green = leafmat('shrub', [(.018, .024, .01), (.05, .062, .024), (.10, .105, .05)]); dry = leafmat('dry', [(.10, .075, .035), (.24, .18, .09), (.36, .29, .16)]); gr = leafmat('grass', [(.04, .055, .016), (.10, .115, .035), (.22, .19, .085)])
    B1 = [bush(f'b{k}', green, .7, 2600, .045, k, 7 + k, .9 + .2 * k) for k in range(4)]; c1 = [clump(f'g{k}', [gr, dry][k % 2], 70, .42, .14, .005, .8, k, .1) for k in range(4)]
    def onhill(n, seed, lo, hi, X=(-62, 62), Y=(-75, 60)):
        q = np.random.default_rng(seed); p = np.stack([q.uniform(*X, n), q.uniform(*Y, n)], 1); d = foot_dist(p[:, 0], p[:, 1]); a = deg(np.arctan2(-p[:, 0], -p[:, 1])) % 360; k = (d > lo) & (d < hi) & (np.interp(a, TOP[:, 0], TOP[:, 1]) > 1.); p = p[k]; return np.c_[p, hill(p[:, 0], p[:, 1])]
    for k, b in enumerate(B1): p = onhill(1500, 20 + k, 1.6, 70); q = np.random.default_rng(k); w = np.hypot(p[:, 0], p[:, 1]); s = q.uniform(.5, 1.5, len(p)) * (1 + w / 70); scatter(f'sb{k}', b, p, s, k)
    for k, (lo, hi, n_, s0, s1) in enumerate([(-.45, .7, 1500, .3, .95), (1.3, 3.2, 3400, .6, 1.25)]): p = onhill(n_, 80 + k, lo, hi, (-60, 42), (-26, 24)); q = np.random.default_rng(k + 5); keep = nz(p[:, 0], p[:, 1], 7, 21) > (.15 if k == 0 else -.6); p = p[keep]; scatter(f'edge{k}', bush(f'eb{k}', [dry, green][k], .7, 2200, .04, 70 + k, 8, .9), p, q.uniform(s0, s1, len(p)), k)
    p = onhill(5200, 40, 25, 330, (-420, 160), (-165, 110)); scatter('sbf', bush('bf', green, .9, 900, .12, 9), p, np.random.default_rng(3).uniform(1.2, 3.6, len(p)), 9)
    for k, c in enumerate(c1): p = onhill(3500, 60 + k, -.5, 7, (-40, 40), (-24, 24)); scatter(f'sg{k}', c, p, np.random.default_rng(k).uniform(.6, 1.5, len(p)), k)
    bark = Mat('bark', .9, .1, (.05, .035, .025)).m; pine = leafmat('pine', [(.012, .02, .008), (.035, .05, .02), (.07, .085, .035)])
    trees = [tree(f'p{k}', bark, pine, 6.5, k + 3, 9000, .085, .62, 3, .15, .55, -.0, .9) for k in range(2)]
    pts = np.array([(-13, -21), (6, -23), (21, -9), (-24, -19), (-31, -13), (17, -24), (-46, -12), (30, 1)], float); 
    for k in range(2): q = pts[k::2]; scatter(f'pines{k}', trees[k], np.c_[q, hill(q[:, 0], q[:, 1]) - .1], np.random.default_rng(k).uniform(.8, 1.25, len(q)), k)
    # verge between lay-by and road, in front of the photo's painted block
    fg = []; q = np.random.default_rng(8)
    for k in range(4): n = 1500; x = 5.7 - 31 * q.random(n) ** 1.35; y = 6.75 + .95 * (q.random(n) - .5) * 2 * np.clip((6.2 - x) / 2, .3, 1); s = q.uniform(.45, 1.15, n) * (.75 + .3 * np.sin(x * 1.3) * np.sin(x * .37 + 2)); fg.append(scatter(f'v{k}', clump(f'vg{k}', [gr, dry, gr, gr][k], 60, .42, .12, .0045, .85, 30 + k, .12), np.c_[x, y, 0 * x], s, k, tilt=.1))
    q = np.random.default_rng(12); n = 260; x = -26 * q.random(n); fg.append(scatter('vb', bush('vbush', green, .35, 900, .03, 77), np.c_[x, 7.2 + .4 * q.random(n), 0 * x], q.uniform(.5, 1.3, n) * (q.random(n) < .25) + .01, 5))
    # concrete barrier along the sea side
    con = Mat('concrete', .75, .3); t = con.n('TexNoise'); t.inputs['Scale'].default_value = 2.2; t.inputs['Detail'].default_value = 8; g = con.n('NewGeometry'); con.l(g.outputs['Position'], t.inputs['Vector']); cr = con.n('ValToRGB'); cr.color_ramp.elements[0].position = .3; cr.color_ramp.elements[0].color = (.13, .115, .095, 1); cr.color_ramp.elements[1].position = .7; cr.color_ramp.elements[1].color = (.33, .30, .26, 1); con.l(t.outputs[0], cr.inputs[0]); con.base(cr.outputs[0])
    prof = np.array([(-.30, 0), (-.30, .08), (-.17, .30), (-.09, .85), (.09, .85), (.17, .30), (.30, .08), (.30, 0)]); V, Fc = [], []; x = 11.2; k = 0
    while x > -420:
        y = 16.6 + max(-x - 60, 0) * .13; L = 2.96; z = -.95; v = [(xx, y + p[0] * (1) + (j == 1) * (-(-x > 60) * 0), z + p[1]) for j, xx in enumerate((x, x - L)) for p in prof]; V += v; m = len(prof); Fc += [(k + i, k + i + 1, k + m + i + 1, k + m + i) for i in range(m - 1)] + [(k + 0, k + 3, k + 4, k + 7), (k + 0, k + 1, k + 2, k + 3), (k + m, k + m + 3, k + m + 4, k + m + 7), (k + m, k + m + 1, k + m + 2, k + m + 3)]; k += 2 * m; x -= 3.0
    bar = mesh('barrier', V, Fc, con.m); blk = Mat('slot', .9, .1, (.01, .01, .01)).m; mesh('slots', np.concatenate([np.array([(xx - .14, 16.6 - .155, -.95 + .5), (xx + .14, 16.6 - .155, -.95 + .5), (xx + .14, 16.6 - .14, -.95 + .58), (xx - .14, 16.6 - .14, -.95 + .58)]) for xx in np.arange(9.7, -60, -3.0)]), np.arange(4 * len(np.arange(9.7, -60, -3.0))).reshape(-1, 4), blk)
    # dark bushes and rocks at the cliff edge behind the barrier
    q = np.random.default_rng(5); n = 130; x = -q.random(n) ** 1.2 * 120 + 11; scatter('cliff', bush('cb', green, .6, 1500, .05, 88), np.c_[x, 18.1 + q.random(n) * 1.5 + np.maximum(-x - 60, 0) * .13, -1.9 + q.random(n) * .55], q.uniform(.6, 1.7, n), 6); 
    # street lamps: one in the lay-by (the photo's warm light from the right), some along the coast road
    steel = Mat('steel', .5, .5, (.12, .12, .12)).m; glow = bpy.data.materials.new('glow'); glow.use_nodes = True; e_ = glow.node_tree.nodes; em = e_.new('ShaderNodeEmission'); em.inputs[0].default_value = (1, .66, .3, 1); em.inputs[1].default_value = 40; glow.node_tree.links.new(em.outputs[0], e_['Material Output'].inputs[0])
    def street(x, y, dx, dy, h, pw):
        z = float(road_z(np.array(x), np.array(y))); a = math.atan2(dy, dx); arm = 1.5; pts = [(x, y, z), (x, y, z + h - .6)] + [(x + dx * arm * (1 - math.cos(t)), y + dy * arm * (1 - math.cos(t)), z + h - .6 + .6 * math.sin(t)) for t in np.linspace(.2, 1.57, 6)]; mesh('post', *tube(pts, np.r_[.085, .06, np.full(6, .04)], 10), steel, smooth_=True); hx, hy = x + dx * (arm + .25), y + dy * (arm + .25); box('head', (-.35, -.13, 0), (.35, .13, .1), steel, a, (hx, hy)).location.z = z + h; box('bulb', (-.26, -.09, -.02), (.26, .09, 0), glow, a, (hx, hy)).location.z = z + h - .005; lamp('SPOT', (hx, hy, z + h - .1), pw, (1, .56, .22), .12, (hx + dx * .8, hy + dy * .8, 0), 150); return hx, hy, z + h
    S = [street(9.6, -8.2, -.75, .66, 7.2, 3200), street(-12.2, -9.4, .7, .7, 7.2, 2600)] + [street(x, 7.4 + max(-x - 60, 0) * .13, 0, 1, 8, 2600) for x in (-30, -58, -88, -122, -160)]
    lamp('SPOT', (25, 14.2, -.2), 700, (1, .78, .45), .15, (3, 16, -.75), 50)      # the oncoming cars' headlights reach the barrier
    print('LAMPS', S); return dict(fg=fg, S=S)

if 'ground' in sys.argv or not os.path.exists(D + 'g_near.png'): ground_pictures()
if not COMP:
    import bpy, kit; o = build(); np.save(D + 'lamps.npy', np.array(o['S'])); shoot(D + 'render', W, SPP, o['fg']); bpy.ops.wm.read_factory_settings(use_empty=True)
R, G = read_exr(D + 'render.exr'); assert R.shape[1] == W

# ---------- sea: the photo's water, quilted around the coast (its look depends only on the row)
src = ph[1057:1170, 40:365].copy(); lowx = cv2.GaussianBlur(src, (0, 0), sigmaX=60, sigmaY=6); prof = src.mean(1, keepdims=True); prof = cv2.GaussianBlur(prof, (1, 0), sigmaX=1, sigmaY=5) if 0 else prof; src = src / lowx * cv2.GaussianBlur(np.repeat(prof, 9, 1), (0, 0), 3)[:, :1]
Q = quilt_rows(src, int(2 * math.pi * F), 90, 30, 2); y_ = np.arange(0, 260); t = np.clip(y_ / 230, 0, 1); ys_ = (112 * (t * 1.75 - .75 * t * t)); Q = cv2.remap(Q, np.tile(np.arange(Q.shape[1], dtype=np.float32), (260, 1)), np.repeat(ys_.astype(np.float32)[:, None], Q.shape[1], 1), cv2.INTER_LINEAR) if Q.shape[1] < 32000 else Q
k = 2 * math.pi * F / W; q = cv2.resize(Q, (W, max(8, int(260 / k))), interpolation=cv2.INTER_AREA); yy = np.tan(rad(np.clip(-E, 0, 60))) * F / k; xx = np.tile((np.arange(W) + .0).astype(np.float32), (W // 2, 1)); SEA = cv2.remap(q, xx, np.clip(yy - .5, 0, q.shape[0] - 1).astype(np.float32), cv2.INTER_LINEAR)
d = np.abs(diff(A, GLOW)); w = np.exp(-(np.maximum(d - 30, 0) / 60) ** 2); SEA = SEA * mix(np.array([.62, .72, .86]), np.array([1.1, 1.02, .98]), w) * (1 + .25 * np.exp(-(d / 22) ** 2)[..., None] * np.exp(E / 3)[..., None]); hz = np.exp(np.minimum(E, 0) / .35); SEA = mix(SEA, sky(A, np.zeros_like(E) + .3, False) * .42, hz * .8)

# ---------- photo parts: the road with the bend, barrier, rock, hillside, and the painted block (continued to its left by its own mirror image)
pad = 420; cv = np.concatenate([np.zeros((ph.shape[0], pad, 3), np.float32), ph], 1); m = np.zeros(cv.shape[:2], np.float32)
def poly(p, v=1.): cv2.fillPoly(m, [np.round((np.array(p, float) + [pad, 0]) * 8).astype(np.int32)], v, cv2.LINE_AA, 3)
poly([(566, 1139), (580, 1135), (584, 1118), (607, 1104), (632, 1104), (650, 1080), (670, 1112), (668, 1132), (722, 1115), (738, 1110), (800, 1106), (860, 1112), (870, 1102), (912, 1104), (915, 1117), (973, 1120), (974, 1085), (988, 1056), (1009, 1031), (1034, 995), (1075, 987), (1110, 982), (1152, 975), (1168, 960), (1189, 952), (1189, 1272), (1000, 1335), (640, 1396), (480, 1396), (330, 1300), (232, 1217), (380, 1206), (440, 1190), (520, 1168), (545, 1150)])
soft = cv2.GaussianBlur(m, (0, 0), 1.2); edge = 1 - smooth(1105, 1188, np.arange(1189) + 0.)[None] * 1.; line = np.interp(np.arange(1189), [0, 480, 640, 1189], [1384, 1384, 1388, 1296]); low = 1 - smooth(-6, 14, np.arange(ph.shape[0])[:, None] - line[None]); soft[:, pad:] *= edge * low
blk = np.array([(44, 1206), (150, 1199), (205, 1200), (240, 1216), (285, 1254), (330, 1298), (392, 1345), (392, 1372), (44, 1372)], float); bm = np.zeros(ph.shape[:2], np.float32); cv2.fillPoly(bm, [np.round(blk * 8).astype(np.int32)], 1., cv2.LINE_AA, 3); face = ph[:1420].copy()
tag = np.zeros(face.shape[:2], np.uint8); cv2.fillPoly(tag, [np.array([(198, 1246), (236, 1246), (262, 1264), (280, 1256), (344, 1312), (330, 1362), (280, 1362), (236, 1310), (200, 1296)])], 255); clean = face.copy(); yy_, xx_ = np.mgrid[0:1420, 0:1189]; hole = (tag > 0) | (yy_ > 1322); cx_ = clean[1225:1318, 60:195].mean(1); cx_ = cv2.GaussianBlur(cx_[:, None], (1, 31), 9)[:, 0]
for y in range(1190, 1420):
    c = cx_[min(max(y - 1225, 0), 92)] * (1 - .35 * smooth(1310, 1400, y)); rel = 1 - .35 * smooth(60, 380, np.arange(1189)); base = c[None] * rel[:, None]; h = hole[y][:, None]; clean[y] = np.where(h, base * (1 + .05 * np.random.default_rng(y).standard_normal((1189, 1))), clean[y])
for tgt, s in ((clean, tag > 0),): bl = cv2.GaussianBlur(tgt, (0, 0), 5); mm = cv2.GaussianBlur(s.astype(np.float32), (0, 0), 6)[..., None]; clean = tgt * (1 - mm) + bl * mm
fy = smooth(1318, 1340, yy_)[..., None]; face = face * (1 - fy) + clean * fy                       # below: hidden by the new grass
mir = clean[:, 44:44 + pad + 0][:, ::-1]; mb = bm[:, 44:44 + pad][:, ::-1]; x1 = pad + 44; bmask = np.zeros_like(m); bcol = np.zeros_like(cv); bcol[:1420, x1 - pad:x1] = mir; bmask[:, x1 - pad:x1] = mb; bcol[:1420, x1:x1 + 380] = face[:, 44:424]; bmask[:, x1:x1 + 380] = bm[:, 44:424]; bmask = cv2.GaussianBlur(bmask, (0, 0), 1.); j = slice(x1 - 40, x1 + 40); wj = np.exp(-(np.arange(-40, 40) / 14.) ** 2)[None, :, None]; bcol[:1420, j] = bcol[:1420, j] * (1 - wj) + cv2.GaussianBlur(bcol[:1420], (0, 0), 14)[:, j] * wj
def lay(img, mask): v, x, y = project(np.dstack([img, mask])[..., :3], A, E, YAW, F, CX + pad, HY); mm, _, _ = project(np.dstack([mask] * 3), A, E, YAW, F, CX + pad, HY, cv2.BORDER_CONSTANT); return v, np.clip(mm[..., 0], 0, 1)

O = np.where((E > 0)[..., None], SKY, SEA); hb = np.clip(E / (180 / (W / 2)) + .5, 0, 1)[..., None]; O = SEA * (1 - hb) + SKY * hb
# far coast with its lights
rr = np.random.default_rng(9); az = A[0]; ridge = np.zeros(W)
for c, wd, h in ((99, 9, 1.5), (107, 9, .85), (116, 10, .42)): ridge = np.maximum(ridge, h * np.exp(-(diff(az, c) / wd) ** 4) * (1 + .12 * noise1(W, W / 260, int(c)) + .06 * noise1(W, W / 900, 3)))
cm = np.clip((ridge[None] - E) / (180 / (W / 2)) + .5, 0, 1) * (E > -.25); O = mix(O, np.array([.10, .085, .10]) * np.ones(3) + .25 * sky(A, np.zeros_like(E) + 1, False), cm * .92 * (ridge[None] > .05))
pt = np.zeros((W // 2, W, 3), np.float32)
pk = (W / 4096) ** 2
for _ in range(60):
    a = rr.normal(106, 7); 
    if not 97 < a < 124: continue
    j = int(((a + 180) % 360) / 360 * W) % W; i = int((90 - rr.uniform(-.12, .28)) / 180 * W / 2); pt[i, j] += np.array([[1, .72, .4], [1, .85, .65], [1, .55, .25]][rr.integers(3)]) * rr.uniform(.4, 1.6)
O = O + (cv2.GaussianBlur(pt, (0, 0), .7 * W / 4096 + .25) * 3 * pk ** .5 + cv2.GaussianBlur(pt, (0, 0), 4 * W / 4096) * 5 * pk)
al = np.clip(R[..., 3:], 0, 1); C = srgb(R[..., :3] / np.maximum(al, 1e-3)); C = C * (1 - .45 * smooth(233, 238, A) * (1 - smooth(243, 262, A)) * (E > -4.5))[..., None]; O = O * (1 - al) + C * al; full = O.copy()
v, mm = lay(cv, soft); g = G * smooth(0, .6, G); fgk = 1 - g; O = mix(O, v, mm * fgk); v, mm = lay(bcol, bmask); O = mix(O, v, mm * fgk)
# the road's far end: low dark scrub where the hill model stops
k_ = W / 4096; m_ = np.zeros((W // 2, W), np.float32); cv2.fillPoly(m_, [np.round(np.array([(3119, 1013), (3128, 1015), (3137, 1014.5), (3146, 1017), (3160, 1019), (3170, 1022.5), (3180, 1026), (3189, 1031), (3193, 1035), (3119, 1035.5)]) * k_ * 16).astype(np.int32)], 1., cv2.LINE_AA, 4); m_[:, int(3152.5 * k_):int(3156.5 * k_)] = 0; O = mix(O, np.array([.066, .056, .054], np.float32) * (1 + .22 * np.random.default_rng(6).standard_normal((W // 2, W, 1)).astype(np.float32)), m_)
# lamp halos
for x, y, z in np.load(D + 'lamps.npy'):
    r3 = math.sqrt(x * x + y * y + (z - EYE) ** 2); a = deg(math.atan2(-x, -y)) % 360; e = deg(math.asin((z - .02 - EYE) / r3)); dd = np.hypot(diff(A, a) * math.cos(rad(e)), E - e); O = O + np.array([1, .62, .28]) * (.55 * np.exp(-(dd / (7 / r3 + .12)) ** 2) + .16 * np.exp(-dd / (22 / r3 + .3)))[..., None]
O = polish(np.clip(O, 0, 1), .3, .006); save(D + f'pano_{W}.png', O); contact(O, D + 'look.jpg'); print('ok'); give()

# ---------- simple geometry for the projection
import bpy, kit; kit.reset(); xs = np.unique(np.r_[-130, np.linspace(-90, 48, 47)]); ys = np.unique(np.r_[-16, -8, 0, 8.2, np.linspace(9, 17, 9)]); far = 140
sec_ = lambda c: (lambda a: (a > 212) & (a < 262))(deg(np.arctan2(-c[:, 0], -c[:, 1])) % 360); xs = np.unique(np.r_[xs, np.linspace(6, 26, 21)]); ys = np.unique(np.r_[ys, np.linspace(17, 24, 8)])
g = terrain('g', xs, ys, road_z, smooth_=False, keep=lambda c: ((c[:, 1] < 17) & ~sec_(c)) | (sec_(c) & (np.hypot(c[:, 0], c[:, 1]) < 26.5)))
aa = np.linspace(211.5, 240, 16); n = len(aa); q = np.array([bdir(a)[:2] * 25.5 for a in aa]); g2 = mesh('bend', np.r_[np.c_[q, road_z(q[:, 0], q[:, 1]) - .05], np.c_[q, 0 * aa + 1.42]], [[i, i + 1, i + n + 1, i + n] for i in range(n - 1)])      # the bend with its traffic stands upright, so the cars keep their shape
X = np.unique(np.r_[np.linspace(-132, -40, 24), np.linspace(-40, 62, 70)]); Y = np.unique(np.r_[np.linspace(-120, -30, 22), np.linspace(-30, 60, 62)])
h = terrain('h', X, Y, lambda X, Y: hill(X, Y) + .6 * smooth(2, 5, foot_dist(X, Y)), smooth_=False, keep=lambda c: (foot_dist(c[:, 0], c[:, 1]) > -1.2) & inland(c[:, 0], c[:, 1]) & (np.hypot(c[:, 0], c[:, 1]) < 128))
yb = lambda x: 16.45 + np.maximum(-x - 60, 0) * .13; bx = np.r_[np.linspace(11, -4, 16), np.linspace(-5, -120, 30)]; v = np.r_[np.c_[bx, yb(bx), 0 * bx - 1.0], np.c_[bx, yb(bx), -.1 + .38 * smooth(-5, -3, bx)]]; n = len(bx); b = mesh('b', v, [[i + 1, i, i + n, i + n + 1] for i in range(n - 1)])
o_ = lambda px, t: bdir(YAW + deg(math.atan((px - CX) / F)))[:2] * t; q0, q1 = o_(-290, 7.9), o_(385, 8.7); c = mesh('blk', [(*q1, 0), (*q0, 0), (*q0, .88), (*o_(-150, 8.05), .9), (*o_(225, 8.5), .88)], [[1, 0, 4, 3], [1, 3, 2, 1]][:1]); c2 = mesh('blk2', [(*q0, 0), (*o_(-150, 8.05), .9), (*q0, .15)], [[0, 1, 2]])
cu = []
for x, y in ((9.6, -8.2), (-12.2, -9.4)):      # the two lamp posts: a narrow curtain each, so that they stand straight in front of the hill
    d = np.array([x, y]) / math.hypot(x, y); n = np.array([-d[1], d[0]]); p, q = np.array([x, y]) - n * 2., np.array([x, y]) + n * 2.; cu.append(mesh('cu', [(*p, 0), (*q, 0), (*q, 8.2), (*p, 8.2)], [[0, 1, 2, 3]]))
objs = [g, g2, h, b] + cu;      # the painted block lies on ground and barrier: a surface of its own would show it twice from above
os.makedirs(kit.ROOT + 'static/places/garraf', exist_ok=True)
for o in objs:      # faces towards the car
    me = o.data; import bmesh; bm_ = bmesh.new(); bm_.from_mesh(me); bmesh.ops.triangulate(bm_, faces=bm_.faces[:]); fl = [f for f in bm_.faces if f.normal.dot(__import__('mathutils').Vector((0, 0, EYE)) - f.calc_center_median()) < 0]; o.name != 'h' and bmesh.ops.reverse_faces(bm_, faces=fl); bm_.to_mesh(me); bm_.free()
print('tris', sum(len(o.data.polygons) for o in objs)); kit.export_proxy(objs, kit.ROOT + 'static/places/garraf/place.glb')
L = np.load(D + 'lamps.npy'); la = lambda p: (deg(math.atan2(-p[0], -p[1])) % 360, deg(math.atan2(p[2] - EYE, math.hypot(p[0], p[1]))))
info = dict(id='garraf', name='Garraf coast road', eye=[0, 1.5, 0], far=far, gain=1.5, shadow=.85, sun=dict(dir=adir(*la(L[0])), color=[1, .62, .3], intensity=.9),
    lights=[dict(dir=adir(*la(L[0])), size=2.2, color=[1, .66, .34], power=60)] + [dict(dir=adir(*la(p)), size=.9, color=[1, .66, .34], power=25) for p in L[1:4]] + [dict(dir=adir(a, 3.5), size=9, color=[1, .52, .2], power=p) for a, p in ((222, 1.2), (200, 1.6), (178, 1.5), (156, 1.1), (134, .7))],
    view=dict(pos=[-3.3, 1.35, 6.0], target=[0, .62, 0]), start='dark'); kit.finish('garraf', D + f'pano_{W}.png', info)
high_quality('garraf', O)
