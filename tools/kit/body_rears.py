"""Rear bumpers: rear-street, rear-csl, rear-gt. python3 -P tools/kit/body_rears.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; import body_front as BF, body_rear as BR; from body_diffusers import PR, U_, Y_, both, loft, fin, f1_light, panel, csl_bump, M3ARCH, SATIN
COVER, X = 'bumper-rear__cover', lambda v: U_(v)
SKIN = PchipInterpolator(*np.array([(.18, -.078), (.23, -.0725), (.26, -.0655), (.28, -.057), (.30, -.0455), (.32, -.0345), (.34, -.0268), (.37, -.019), (.40, -.0125), (.43, -.007), (.46, -.0033), (.49, -.0005), (.52, .002), (.55, .0027), (.57, .0023), (.59, .0012), (.61, -.0003), (.625, -.0018)]).T)   # original bumper behind the wheel: (z, offset)
def corner(x, y, z, u):
    """next to the wheel the cover follows the original skin, because the wide arches are built on that"""
    c, n = PR(u[:, 0])[:, None], PR.n(u[:, 0])[:, None]; own = (x - c[..., 0]) * n[..., 0] + (y - c[..., 1]) * n[..., 1]; return (1 - ss(1.81, 2.03, y)) * (1 - ss(.610, .640, z)) * (SKIN(z.clip(.18, .625)) - own)
def foot(S, U, z): return lambda u: ((S.at(uz(S, U, np.c_[u, np.full(len(u), z)]))[:, :2] - PR(u)) * PR.n(u)).sum(1)   # offset of the finished cover at one height
def body(p, Lc, rad, cells, half, rr, zb, n=112, holes=(), r=.006, depth=.034, at=.30):
    """painted cover from the seam to the lower edge: half = lower edge [(x, z)...] from the corner to the middle"""
    U = spaced(-PR.L + .012, PR.L - .012, n, lambda t: 1 + 1.4 * np.exp(-((np.abs(t) - .76) / .10) ** 2) + .5 * np.exp(-((np.abs(t) - at) / .16) ** 2)); S, Q = BR.shell(Lc, rad, cells, U, corner); BR.RADII = rr + rr[::-1]; dom, path, nt = BR.outline(S, U, [(X(a), b) for a, b in both(half)], zb)
    V, N, F, B = trimmed(S, dom, [h(S, U) for h in holes]); p.add(COVER, 'paint', V, N, F); BR.lower_edge(p, S, B[0], nt, r=r, depth=depth); return S, U, B
def blade(p, mat, x0, x1, d, z, reach, node='bumper-rear__splitter', th=.006, inner=.05, n=28, fade=.05):
    """flat lip under the lower edge between two places on the bumper line (arc length), d(u) and z(u) = the edge it sits on"""
    u = np.linspace(x0, x1, n * D + 1); e = np.clip(np.minimum(u - x0, x1 - u) / fade, .02, 1); o = d(u) + reach * np.sqrt(1 - (1 - e) ** 2); zz = z(u); h = th / 2; Q = np.stack([np.stack(np.broadcast_arrays(np.asarray(i, float), np.asarray(j, float), u)[:2], 1) for i, j in ((d(u) - inner, zz), (o, zz + .001), (o, zz - th), (d(u) - inner, zz - th))], 1)
    S = sweep(PR, u, Q, [h * .9, h * .9], [2, 2, 1, 2, 2]); S.sg *= np.sign(S.nrm(np.array([[n / 2, 2.]]))[0, 2]); G = np.stack(np.meshgrid(np.arange(S.nu + 1.), np.arange(S.nv + 1.), indexing='ij'), -1); V, _, F = gridmesh(S.at(G)); p.add(node, mat, V, S.nrm(G.reshape(-1, 2)), F)
    for i in (0, S.nu): c = S.at(np.stack([np.full(S.nv + 1, i), np.arange(S.nv + 1.)], 1)); fill(p, node, mat, c, unit(c.mean(0) - S.at([[abs(i - 2), S.nv / 2]])[0]))

def street():
    p = Part()
    def Lc(u, x, y): f = ss(1.95, 2.24, y); s = 1 - f; return [(-.0005 * f, .592), (-.0125 * f - .003 * s, .478), (-.0165 * f - .0085 * s, .452), (-.0010 * f - .0015 * s, .422), (-.0035 * f - .005 * s, .330), (-.0160 * f - .030 * s, .190)]
    body(p, Lc, [.009, .35, .030, .016, .020, .25], [4, 4, 3, 1, 5, 3, 2, 3, 1, 3, 4, 2, 8], [(.752, .205), (.650, .384), (.30, .396)], [.030, .055, .9], .205)
    out = [(.668, .404), (.722, .292), (.640, .290), (.622, .3700), (.408, .3700), (.396, .300), (.374, .245), (-.664, .245), (-.724, .285), (-.668, .404)]
    panel(p, SATIN, [(.404, -.0215), (.376, -.0175), (.350, -.0120), (.312, -.0260), (.288, -.0520), (.244, -.165)], [.01, .012, .02, .03], [2, 1, 2, 2, 2, 2, 2, 2, 6], out, [.004, .03, .012, .030, .030, .02, .02, .03, .03, .004], (-.735, .735), 96, depth=lambda x, z: .030 if x > .39 and z < .385 else .010)
    P = [(-.024, .384), (.014, .374), (.054, .318), (.060, .264), (.046, .232), (-.150, .228), (-.165, .250), (-.050, .296)]
    for x in (.352, .204, .062, -.062, -.204, -.352, -.506): fin(p, SATIN, x, P, [.004, .010, .014, .012, .006, .006, .004, .02], .0085, yaw=0 if abs(x) < .1 else 3)
    f1_light(p, .047, .238, .356, w=.030, back=-.08); p.write('rear-street', 'rear', 'Smooth street bumper with finned diffuser', ['bumper-rear'], 'No rubbing strip; the red light needs an E mark for the road'); return p
def csl():
    p = Part()
    def Lc(u, x, y): f = ss(1.95, 2.24, y); s = 1 - f; return [(-.0015 * f - .0005, .634), (-.0135 * f - .0055 * s, .505), (-.0005 * f + .001 * s, .472), (-.0030 * f - .003 * s, .415), (-.0120 * f - .014 * s, .335), (-.030 * f - .040 * s, .215)]
    S, U, _ = body(p, Lc, [.010, .008, .018, .006, .20, .25], [4, 4, 1, 2, 5, 3, 1, 2, 2, 2, 3, 2, 6], [(.735, .234), (.668, .4335), (.30, .4365)], [.022, .040, .9], .234)
    A = M3ARCH; out = both([(.6625, .4310), (.7230, .258), (.640, .288), (.442, .298), A[1], A[2], (.180, .256)]); rows = [(.440, -.0050), (.415, -.0050), (.335, -.0125), (.290, -.0290), (.250, -.0800)]
    panel(p, 'carbon', rows, [.02, .10, .03], [1, 1, 10, 2, 5, 2, 5], out, [.034, .012, .06, .012, .036, .036, .012] + [.012, .036, .036, .012, .06, .012, .034], (-.725, .725), 150, csl_bump(.0070, .006, ((.468, .24), (.446, .412))), depth=lambda x, z: .034 if z < .395 and abs(x) < .45 else .006)
    BR.back(p, -.70, .70, .405, .450, 2.17)
    for x in (.110, 0, -.110): fin(p, 'carbon', x, [(-.012, .330), (.012, .310), (.022, .266), (.008, .236), (-.105, .234), (-.105, .262), (-.050, .276)], [.004, .02, .02, .010, .006, .004, .02], .008)
    a, b = U_(.722), float(u_of_y(PR, 1.80)); d = foot(S, U, .236); z = lambda u: np.full(len(u), .2325)
    blade(p, 'carbon', a, b, d, z, .040); blade(p, 'carbon', -b, -a, d, z, .040)
    for s in (1, -1):
        for x in (.2535, .3465): BR.pipe(p, s * x, 2.185, 2.3245 - (x - .25) * .10, .3255, .0385)
    p.add('exhaust-rear__cross-silencer', 'steelbolt', *lathe([(0, -.462), (.030, -.462), (.043, -.455), (.047, -.440), (.047, .440), (.043, .455), (.030, .462), (0, .462)], (0, 2.200, .348), (1, 0, 0), n=28, scale=(.75, .85))); p.add('exhaust-rear__cross-silencer', 'steelbolt', *lathe([(.027, 2.09), (.027, 2.19)], (.415, 0, .345), (0, 1, 0), n=20))
    p.write('rear-csl', 'rear', 'CSL style rear bumper, carbon diffuser', ['bumper-rear', 'exhaust-rear__tips'], 'With four pipes and side splitters; needs a matching rear silencer', facts='rear-m3'); return p
def gt():
    p = Part()
    def Lc(u, x, y): f = ss(1.98, 2.22, y); s = 1 - f; return [(.0005 * f + .011 * s, .596), (-.0090 * f + .021 * s, .490), (-.0130 * f + .018 * s, .455), (.0015 * f + .026 * s, .420), (-.0010 * f + .021 * s, .300), (-.0140 * f - .002 * s, .180)]
    win = lambda S, U: uz(S, U, rounded([(U_(x), z) for x, z in [(.664, .378), (.693, .250), (-.693, .250), (-.664, .378)]], [.030, .020, .020, .030], .014, 5)[::-1])
    q = rounded([(1.812, .584), (1.905, .584), (1.962, .296), (1.846, .296)], [.012, .016, .030, .016], .012, 5); vent = lambda s: lambda S, U: uz(S, U, np.stack([s * u_of_y(PR, q[:, 0]), q[:, 1]], 1)[::-s])
    S, U, B = body(p, Lc, [.012, .20, .030, .014, .030, .20], [4, 4, 3, 2, 5, 3, 2, 3, 1, 3, 5, 2, 6], [(.735, .200), (.30, .200)], [.10, .9], .200, 112, [win, vent(1), vent(-1)], at=.6)
    duct = 'bumper-rear__ducts'; BF.hole(p, S, B[1], COVER, r=.007, lip=.020, depth=.06, back=(0, -1, 0), sleeve=duct, cap=None); BR.back(p, -.74, .74, .200, .400, 2.125)
    for b, s in ((B[2], 1), (B[3], -1)):
        G = BF.hole(p, S, b, COVER, r=.006, lip=.014, depth=.060, back=(-s, 0, 0), sleeve=duct, cap=None); fill(p, duct, 'gap', G[:, -1] - [s * .045, 0, 0], (s, 0, 0)); W = Polygon(q)
        for z in np.arange(.325, .575, .046):   # louvres, rear edge outside: the air leaves the arch to the rear
            c = LineString([(1.7, z), (2.1, z)]).intersection(W).bounds; a, b_ = c[0] - .003, c[2] + .003; x = S.at(uz(S, U, [(s * u_of_y(PR, v), z) for v in (a, b_)]))[:, 0]; y = np.linspace(a, b_, 7); P = np.stack([s * (np.interp(y, [a, b_], np.abs(x)) - .030 + .024 * np.linspace(0, 1, 7) ** 1.5), y, np.full(7, z)], 1); sec = [(-.002, .013), (.0005, .0135), (.0030, -.0125), (.0008, -.0135), (-.002, .013)]
            for (u, v), (u1, v1) in zip(sec[:-1], sec[1:]): E = np.stack([P + [s * u, 0, v], P + [s * u1, 0, v1]], 1); V, _, F = gridmesh(E); m = np.array([s * (v - v1), 0, u1 - u]); p.add(duct, SATIN, V, np.tile(unit(m * np.sign(m @ [s * (u + u1 - .001), 0, v + v1])), (len(V), 1)), F)
    W = Polygon([(.394, .39), (.394, .245), (-.394, .245), (-.394, .39)]); place = lambda q: (lambda u: (np.c_[PR(u) - PR.n(u) * .036, q[:, 1]], np.c_[PR.n(u), 0 * u]))(u_of_x(PR, q[:, 0])); bars(p, 'bumper-rear__grille', 'mesh', place, W, pitch=.0175, w=.0013)   # open at the ends, for pipes on the left or on both sides
    for x in (.396, .140, -.140, -.396): fin(p, SATIN, x, [(-.080, .384), (-.012, .378), (.012, .300), (.020, .240), (.012, .186), (-.100, .186), (-.100, .215), (-.080, .245)], [.004, .010, .05, .03, .008, .006, .004, .02], .010, node='bumper-rear__grille')
    a = np.linspace(0, 2 * np.pi, 26, endpoint=False); C = lambda r, t: np.stack([np.full(26, -.268 + t), Y_(-.268) + .024 + r * np.cos(a), .318 + r * np.sin(a)], 1); O, o, I, i = C(.036, -.005), C(.036, .005), C(.023, .005), C(.023, -.005)
    loft(p, 'bumper-rear__tow-hook', [('red', [O, o]), ('red', [o, I]), ('red', [I, i]), ('red', [i, O])]); p.add('bumper-rear__tow-hook', 'steelbolt', *lathe([(.0095, Y_(-.268) - .10), (.0095, Y_(-.268) - .006)], (-.268, 0, .318), (0, 1, 0), n=14))
    b = float(u_of_y(PR, 1.80)); blade(p, SATIN, -b, b, foot(S, U, .202), lambda u: np.full(len(u), .1985), .034, inner=.07, n=72, fade=.09)
    p.write('rear-gt', 'rear', 'GT style wide bumper with side vents', ['bumper-rear'], 'Swells out 2 cm behind the wheels; goes with wide arches and has to be entered in the papers', facts='rear-street'); return p
ALL = {'rear-street': street, 'rear-csl': csl, 'rear-gt': gt}
if __name__ == '__main__':
    for k in sys.argv[1:] or ALL: ALL[k]()
