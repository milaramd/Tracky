"""Headlights with real insides, all in the opening of the original lamp: angel eyes, xenon, light bars, black, yellow, race blank. python3 -P tools/kit/lamps_front.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *
from scipy.interpolate import RBFInterpolator
LAMP, TURN = 'headlight-l__', 'indicator__front-l'
class Frame:
    """upright working plane turned by th degrees: u sideways, z up, h outwards"""
    def __init__(s, th): t = np.radians(th); s.e, s.o = np.array([np.cos(t), np.sin(t), 0]), np.array([np.sin(t), -np.cos(t), 0])
    def to(s, u, z, h): u, z, h = np.broadcast_arrays(u, z, h); return u[..., None] * s.e + z[..., None] * [0, 0, 1.] + h[..., None] * s.o
    def of(s, P): return np.stack([P @ s.e, P[..., 2]], -1), P @ s.o
def outline(node, mat):
    """outer edge of a flat car node as 3D points"""
    P, F, _ = car()[(node, mat)]; g = shapely.unary_union([Polygon(P[f][:, [0, 2]]).buffer(1e-5) for f in F]); g = max(getattr(g, 'geoms', [g]), key=lambda q: q.area); q = np.array(g.exterior.simplify(2e-4).coords)[:-1]; return P[cKDTree(P[:, [0, 2]]).query(q)[1]]
MAIN, CORN = outline(LAMP + 'lens', 'lens'), outline(TURN, 'amber'); F0, FC = Frame(0), Frame(35)
rbf = lambda q, h, s=0: (lambda f: lambda u, z: f(np.stack(np.broadcast_arrays(u, z), -1).reshape(-1, 2) * 10).reshape(np.broadcast(u, z).shape))(RBFInterpolator(np.asarray(q) * 10, h, kernel='thin_plate_spline', smoothing=s))
def surfaces():
    """one smooth glass over lamp and indicator, as height in both frames; it bulges a little between its edges. The folded ends of the seam are left out"""
    rim = np.concatenate([MAIN, CORN]); q, h = FC.of(rim); both = shapely.unary_union([Polygon(FC.of(p)[0]).buffer(4e-4) for p in (MAIN, CORN)]).buffer(-4e-4); k = shapely.distance(both.exterior, shapely.points(q)) < 3e-4; q, h = q[k], h[k]; _, i = np.unique(np.round(q, 3), axis=0, return_index=True); f = rbf(q[i], h[i], 1e-4)
    def hc(u, z): p = shapely.points(u, z); return f(u, z) + .003 * ss(0, .035, np.where(shapely.contains(both, p), shapely.distance(both.exterior, p), 0))
    a, b, c, d = both.bounds; g = np.stack(np.meshgrid(np.arange(a, c, .009), np.arange(b, d, .009)), -1).reshape(-1, 2); g = np.concatenate([g[shapely.contains(both, shapely.points(g))], q[i]]); g3 = FC.to(g[:, 0], g[:, 1], hc(g[:, 0], g[:, 1])); q0, h0 = F0.of(g3); return hc, rbf(q0, h0), both
HC, H0, BOTH = surfaces()
LO, HI, RT = (.5745, .6425, 1.868), (.4165, .641, 1.935), .0600   # x, z, depth of the ring plane; tube radius

def ring_pts(poly, step): b = poly.exterior; n = np.array(b.coords)[:-1]; s = [b.project(Point(p)) for p in n]; k = np.r_[s, [v for v in np.arange(0, b.length, step) if np.abs(np.array(s) - v).min() > step * .4]]; return np.array([b.interpolate(v).coords[0] for v in np.sort(k)])
def flat(poly, sites, step=.005):
    """triangles over a 2D area: its outline, the outlines of its holes and the sites inside"""
    L = [ring_pts(Polygon(r), step) for r in (poly.exterior, *poly.interiors)]; s = np.asarray(sites, float).reshape(-1, 2); s = s[shapely.contains(poly.buffer(-step * .35), shapely.points(s))]; q = np.concatenate(L + [s]); T = Delaunay(q + np.random.default_rng(2).normal(0, 1e-8, q.shape)).simplices; a = lambda t: np.abs(np.linalg.det(np.stack([q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]]], 1))) / 2
    T = T[shapely.contains(poly, shapely.points(q[T].mean(1)))]; T = T[a(T) > 1e-9]; assert abs(a(T).sum() / poly.area - 1) < .01, 'area'; return q, T, L
def height(part, node, mat, fr, h, poly, sites, step=.005):
    """the surface h(u, z) over poly; returns its edges in 3D"""
    q, T, L = flat(poly, sites, step); u, z, e = q[:, 0], q[:, 1], 5e-4; n = fr.o - ((h(u + e, z) - h(u - e, z)) / (2 * e))[:, None] * fr.e - ((h(u, z + e) - h(u, z - e)) / (2 * e))[:, None] * [0, 0, 1.]; part.both(node, mat, fr.to(u, z, h(u, z)), unit(n), T); return [fr.to(l[:, 0], l[:, 1], h(l[:, 0], l[:, 1])) for l in L]
def grid(poly, d): a, b, c, e = poly.bounds; return np.stack(np.meshgrid(np.arange(a, c, d), np.arange(b, e, d)), -1).reshape(-1, 2)
def band(part, node, mat, *rows, closed=True): part.both(node, mat, *gridmesh(np.stack(rows, 1), closed))
def turned(part, node, mat, c, prof, n=44, fr=F0): part.both(node, mat, *lathe(prof, fr.to(c[0], c[1], c[2]), fr.o, n=n))

def panel(part, node, mat, fr, H, poly, holes, d=.007, sink=.0025, flare=.017):
    """inner frame: follows the glass, then falls into a tube at every hole (u, z, plane, radius). Returns its height function"""
    inn = poly.buffer(-.0022)
    def h(u, z):
        p = shapely.points(u, z); D_ = shapely.distance(inn.exterior, p) * np.where(shapely.contains(inn, p), 1, -1); b = H(u, z) - d - sink * ss(0, .030, D_); f = np.zeros(np.shape(b))
        for a, c, pl, R_ in holes: t = np.clip((np.hypot(u - a, z - c) - R_) / flare, 0, 1); f = np.maximum(f, (1 - t) ** 1.8 * ss(-.0005, .0055, D_) * (b - pl))
        return b - f
    t = np.linspace(0, 2 * np.pi, 60, endpoint=False); C = np.stack([np.cos(t), np.sin(t)], 1); gap = lambda q: np.stack([np.hypot(q[:, 0] - a, q[:, 1] - c) - R_ for a, c, _, R_ in holes], 1); rows = np.concatenate([ring_pts(q, .0065) for v in (.003, .0075, .013, .0195) for q in getattr(inn.buffer(-v), 'geoms', [inn.buffer(-v)])]); g = grid(inn, .0095); g = np.concatenate([rows, g[shapely.contains(inn.buffer(-.024), shapely.points(g))]]); sites = [g[gap(g).min(1) > .022]]; area = inn
    for i, (a, c, pl, R_) in enumerate(holes): area = area.difference(Polygon(C * R_ + [a, c])); s = np.concatenate([C * (R_ + v) + [a, c] for v in (.0018, .0042, .0072, .0108, .0148, .019)]); sites.append(s[gap(s).argmin(1) == i])   # rows of points round every tube
    assert len(area.interiors) == len(holes), 'a tube cuts the outline'
    E = height(part, node, mat, fr, h, area, np.concatenate(sites)); q = ring_pts(poly, .005); top = fr.to(q[:, 0], q[:, 1], H(q[:, 0], q[:, 1]) - .0003); i = ring_pts(inn, .005); i3 = fr.to(i[:, 0], i[:, 1], h(i[:, 0], i[:, 1]))
    # Several outer samples can meet a single corner. Use the continuous outer tangent
    # on both edges of the bevel so a collapsed inner edge cannot give a zero normal.
    bottom = i3[cKDTree(i3).query(top)[1]]
    tangent = np.roll(top, -1, 0) - np.roll(top, 1, 0)
    normal = unit(np.cross(tangent, bottom - top))
    if normal.mean(0) @ fr.o < 0: normal *= -1
    V, _, F = gridmesh(np.stack([top, bottom], 1), True)
    part.both(node, 'trim', V, np.repeat(normal, 2, axis=0), F)
    for e in E[1:]: x = fr.of(e)[0]; pl = min(holes, key=lambda k: np.hypot(*(x.mean(0) - k[:2])))[2]; band(part, node, mat, e, fr.to(x[:, 0], x[:, 1], pl - .005))
    return h
def glass(part, mat, corner, node):
    """cover glass with a rim that turns back"""
    poly = Polygon(FC.of(CORN if corner else MAIN)[0]).buffer(-.0005); e = height(part, node, mat, FC, HC, poly, grid(poly, .016), .009)[0]; band(part, node, mat, e, e - FC.o * .005)
def seal(part):
    """black rubber behind the joints, and between lamp and indicator"""
    q = ring_pts(BOTH, .012); o = ring_pts(BOTH.buffer(.0035, join_style='mitre'), .012); a = FC.to(q[:, 0], q[:, 1], HC(q[:, 0], q[:, 1]) - .0004); near = cKDTree(q).query(o)[1]; b = FC.to(o[:, 0], o[:, 1], HC(q[near, 0], q[near, 1]) - .0045); band(part, LAMP + 'housing', 'gap', a[near], b)
    s = np.linspace(0, 1, 14)[:, None]; m = FC.of(CORN)[0]; lo, hi = m[np.argmin(np.hypot(*(CORN[:, [0, 2]] - [.6245, .583]).T))], m[np.argmin(np.hypot(*(CORN[:, [0, 2]] - [.657, .7037]).T))]; l = lo + (hi - lo) * s; band(part, LAMP + 'housing', 'gap', *[FC.to(l[:, 0] + w, l[:, 1], HC(l[:, 0], l[:, 1]) - .0008) for w in (-.0017, .0017)], closed=False)

# ---------- what sits in the tubes: c = (x, z, plane); profiles are (radius, forward) ----------
def halo(part, c, path, sec, mat='halo', closed=True, teeth=0., node='halo'):
    """light guide: section (sideways, forward) along a path; teeth: every other row lies deeper"""
    path = np.asarray(path, float); t = unit(np.roll(path, -1, 0) - np.roll(path, 1, 0)) if closed else unit(np.gradient(path, axis=0)); n = np.stack([t[:, 1], -t[:, 0]], 1); sec = np.asarray(sec, float); q = path[:, None] + n[:, None] * sec[None, :, :1]; f = np.broadcast_to(sec[:, 1], q.shape[:2]).copy(); f[1::2, 1:-1] -= teeth
    G = F0.to(c[0] + q[..., 0], c[1] + q[..., 1], c[2] + f)
    # The guide section runs from the inside to the outside of a counterclockwise ring.
    G = G[:, ::-1]
    if teeth: [part.both(LAMP + node, mat, *gridmesh(G[[i - 1, i]])) for i in range(len(G))]
    else: band(part, LAMP + node, mat, *G.transpose(1, 0, 2), closed=closed)
    if not closed:
        for i, s in ((0, -1), (-1, 1)): m = G[i].mean(0); k = len(G[i]); part.both(LAMP + node, mat, np.concatenate([G[i], [m]]), np.tile(F0.to(t[i, 0] * s, t[i, 1] * s, 0.), (k + 1, 1)), [(j, j + 1, k) for j in range(k - 1)])
circle = lambda r, n: np.stack([np.cos(np.linspace(0, 2 * np.pi, n, endpoint=False)), np.sin(np.linspace(0, 2 * np.pi, n, endpoint=False))], 1) * r
dome = lambda w, h, n=7, back=.004: [(-w, -back)] + [(-w * np.cos(a), h * np.sin(a)) for a in np.linspace(0, np.pi, n)] + [(w, -back)]
def flutes(part, c, r0, r1, f0, f1, n, a, mat='reflector', k=3, rows=3, fr=F0, node=LAMP + 'inner', turn=0.):
    """ring of a parabolic bowl from r0 (outside, depth f0) to r1, cut into n hollow facets"""
    s = np.linspace(0, 1, k + 1); r = np.linspace(r0, r1, rows + 1); f = f1 + (f0 - f1) * (r ** 2 - r1 ** 2) / (r0 ** 2 - r1 ** 2)
    for i in range(n): t = (i + s + turn) * 2 * np.pi / n; part.both(node, mat, *gridmesh(fr.to(c[0] + np.cos(t)[:, None] * r, c[1] + np.sin(t)[:, None] * r, c[2] + f - a * (r / r0) * (1 - (2 * s[:, None] - 1) ** 2))))
def bulb(part, c, f, l=.030, r=.0056):
    turned(part, LAMP + 'inner', 'housing', c, [(.0105, f), (.0078, f + .004), (.0078, f + .004), (r, f + .005)], 16); turned(part, LAMP + 'inner', 'projector', c, [(r, f + .005), (r, f + l * .72)], 14); turned(part, LAMP + 'inner', 'steelbolt', c, [(r + .0002, f + l * .72), (r + .0002, f + l * .88), (r * .7, f + l * .97), (0, f + l)], 14)
def seat(part, c, mat, r=.0500): turned(part, LAMP + 'inner', mat, c, [(RT + .0005, -.0035), (RT - .0015, -.0045), (r + .0012, -.0045), (r + .0012, -.0045), (r, -.0035), (r - .0012, -.0045)])
def ribbed(part, c): halo(part, c, circle(.0553, 132), [(-.0050, -.0070), (-.0040, -.0030), (.0042, .0005), (.0050, -.0045)], 'reflector', teeth=.0010, node='inner')
def reflector(part, c):
    """free-form bowl with its bulb"""
    flutes(part, c, .0490, .0300, -.0045, -.0290, 30, .0016); flutes(part, c, .0300, .0115, -.0290, -.0420, 15, .0014, turn=.5); turned(part, LAMP + 'inner', 'housing', c, [(.0120, -.0415), (0, -.0420)], 15); bulb(part, c, -.0420)
def projector(part, c, r=.0315, style='bolts', mat='reflector'):
    """ellipsoid module: bezel, glass, shield and bowl behind it"""
    B = {'bolts': [(.0490, -.0045), (.0455, -.0100), (.0425, -.0110), (.0425, -.0110), (.0418, -.0072), (.0410, -.0066), (r + .0030, -.0066), (r + .0018, -.0074), (r + .0010, -.0110)],
         'plain': [(.0490, -.0045), (.0440, -.0120), (r + .0060, -.0190), (r + .0060, -.0190), (r + .0052, -.0095), (r + .0040, -.0080), (r + .0022, -.0080), (r + .0010, -.0105)],
         'steps': [v for i in range(3) for v in ((.0490 - i * .0040, -.0045 - i * .0025), (.0462 - i * .0040, -.0045 - i * .0025), (.0450 - i * .0040, -.0070 - i * .0025), (.0450 - i * .0040, -.0070 - i * .0025))] + [(r + .0006, -.0125)]}[style]
    turned(part, LAMP + 'inner', mat, c, B)
    if style == 'bolts':
        for t in np.arange(8) * np.pi / 4 + .39: turned(part, LAMP + 'inner', 'chrome', (c[0] + .0375 * np.cos(t), c[1] + .0375 * np.sin(t), c[2] - .0066), [(.0017, 0), (.0017, .0009), (.0012, .0014), (0, .0014)], 8)
    turned(part, LAMP + 'inner', 'housing', c, [(r + .0010, -.0105), (r + .0002, -.0125), (r - .0010, -.0300)]); turned(part, LAMP + 'inner', 'projector', c, [(r * np.sin(a), -.0125 + r * .62 * np.cos(a)) for a in np.linspace(np.pi / 2, 0, 7)], 36)
    flutes(part, c, r - .0010, .0060, -.0300, -.0540, 12, .0004, k=2, rows=3); a = np.linspace(np.pi, 2 * np.pi, 15); s = np.stack([np.cos(a), np.sin(a)], 1) * (r - .0012); L = F0.to(c[0] + s[:, 0], c[1] + s[:, 1] - .001, c[2] - .0270); part.both(LAMP + 'inner', 'steelbolt', L, np.tile(F0.o, (len(L), 1)), [(0, i, i + 1) for i in range(1, len(L) - 1)])

# ---------- the lamps ----------
OCT = rounded([(-.036, .0475), (-.0545, .026), (-.0545, -.024), (-.031, -.0535), (.031, -.0535), (.0545, -.024), (.0545, .026), (.036, .0475)], .009, .006, 6, closed=False)   # open at the top
RINGS = {'tooth': lambda p, c: halo(p, c, circle(.0548, 132), [(-.0036, -.0045), (-.0034, .0014), (.0032, .0014), (.0036, -.0045)], teeth=.0013),
         'slim': lambda p, c: halo(p, c, circle(.0548, 72), dome(.0019, .0019, 6)), 'tube': lambda p, c: halo(p, c, circle(.0548, 72), dome(.0043, .0036, 9)),
         'bar': lambda p, c: halo(p, c, OCT, [(-.0028, -.0045), (-.0028, .0065), (-.0020, .0075), (.0020, .0075), (.0028, .0065), (.0028, -.0045)], closed=False), 'rib': ribbed}
def corner(part, mat, cover, amber, r=.0400):
    """indicator: bowl with bulb behind its own glass"""
    a, z = -.473, .6385; pl = float(HC(np.array([a]), np.array([z]))[0]) - .028; c = (a, z, pl); panel(part, TURN, mat, FC, HC, Polygon(FC.of(CORN)[0]), [(a, z, pl, r)], flare=.011, sink=.001); inner = lambda m, prof, n=40: turned(part, TURN, m, c, prof, n, FC)
    inner('chrome', [(r + .0005, -.0045), (r - .0008, -.0010), (r - .0025, -.0010), (r - .0035, -.0035)]); flutes(part, c, r - .0035, .0100, -.0035, -.0270, 24, .0012, 'led-amber' if amber else 'reflector', fr=FC, node=TURN); inner('housing', [(.0105, -.0265), (0, -.0270)], 16)
    inner('led-amber', [(.0085, -.0270), (.0085, -.0130)] + [(.0085 * np.cos(t), -.0130 + .0085 * np.sin(t)) for t in np.linspace(.3, np.pi / 2, 5)], 18); glass(part, cover, True, TURN)
def lines(part, h):
    """fine rings on the wall between the two lamps"""
    for k in range(4):
        t = np.radians(np.linspace(-37 + 3 * k, 37 - 3 * k, 19)); r = RT + .0085 + .0052 * k; G = [(lambda u, z: F0.to(u, z, h(u, z) + .0009))(HI[0] + (r + w) * np.cos(t), HI[1] + (r + w) * np.sin(t)) for w in (.0006, -.0006)]; band(part, LAMP + 'housing', 'chrome', *G, closed=False)
def beads(part, h):
    """embossed dots on the wall between the two lamps"""
    for j in range(3):
        for i in range(-6 + j, 7 - j):
            t = np.radians((i + j % 2 / 2) * 6.4); u, z = HI[0] + (RT + .0085 + .0062 * j) * np.cos(t), HI[1] + (RT + .0085 + .0062 * j) * np.sin(t); turned(part, LAMP + 'housing', 'reflector', (u, z, float(h(np.array([u]), np.array([z]))[0])), [(.0025, -.001), (.0021, .0007), (0, .0014)], 7)
def lamp(id, name, note, inside, ring, low, high, turn=None, extra=None):
    """turn = (inside, glass, amber bowl, radius) of the indicators; None keeps the car's own, they are separate parts"""
    p = Part(); h = panel(p, LAMP + 'housing', inside, F0, H0, Polygon(MAIN[:, [0, 2]]), [(*LO, RT), (*HI, RT)])
    for c, f in ((LO, low), (HI, high)): seat(p, c, inside); f(p, c); ring and RINGS[ring](p, c)
    if extra: extra(p, h)
    seal(p); glass(p, 'lens', False, LAMP + 'lens'); turn and corner(p, *turn); p.write(id, 'lights', name, ['headlight-l', 'headlight-r'] + ['indicator__front-l', 'indicator__front-r'] * bool(turn), note)
def yellow(p, c):
    """bowl behind a domed yellow glass"""
    reflector(p, c); turned(p, LAMP + 'inner', 'yellow', c, [(0, -.0045), (.0495, -.0045), (.0495, -.0045)] + [(v, -.0030 + .0100 * (1 - (v / .0495) ** 2)) for v in np.linspace(.0495, 0, 7)])
def blank():
    """carbon plate over the whole opening with a cooling duct behind the low beam"""
    p = Part(); poly = BOTH.buffer(-.0008); c, R_ = np.array([-.6200, .6400]), .0420; at = lambda q, up=0.: FC.to(q[..., 0], q[..., 1], HC(q[..., 0], q[..., 1]) + up); nrm = lambda q: unit(np.cross(at(q + [.002, 0]) - at(q - [.002, 0]), at(q + [0, .002]) - at(q - [0, .002]))); C, n = at(c[None])[0], nrm(c[None])[0]
    e = height(p, LAMP + 'plate', 'carbon', FC, HC, poly.difference(Polygon(circle(R_, 60) + c)), np.concatenate([grid(poly, .010), circle(R_ + .008, 48) + c])); band(p, LAMP + 'plate', 'carbon', e[0], e[0] - FC.o * .004); seal(p); put = lambda mat, o, prof, k, ax=n: p.both(LAMP + 'duct', mat, *lathe(prof, o, ax, n=k))
    put('trim', C, [(.0520, -.0080), (.0520, .0020), (.0510, .0034), (.0440, .0038), (.0420, .0026), (.0410, -.0010), (.0390, -.0600)], 48); put('gap', C, [(.0400, -.0590), (0, -.0590)], 48)
    u = unit(np.cross([0, 0, 1.], n)); v = np.cross(n, u); net = Part(); bars(net, 'x', 'mesh', lambda q: (C - n * .012 + q[:, :1] * u + q[:, 1:] * v, np.tile(n, (len(q), 1))), Polygon(circle(.0405, 40)), pitch=.0100); [p.both(LAMP + 'duct', 'mesh', *m[:3]) for m in net.m[('x', 'mesh')]]
    for t in np.arange(.04, 1, .1):
        o_ = np.array(poly.buffer(-.0095).exterior.interpolate(t, normalized=True).coords[0])
        if np.hypot(*(o_ - c)) > .058: put('steelbolt', at(o_[None])[0], [(.0048, -.001), (.0048, .0008), (.0040, .0016), (.0022, .0018), (.0022, .0018), (.0020, .0008), (0, .0008)], 12, nrm(o_[None])[0])
    p.write('lights-blank', 'lights', 'Race blanks with air ducts', ['headlight-l', 'headlight-r', 'indicator__front-l', 'indicator__front-r'], 'Track only: no lights at all')
def low_oem(p, c): projector(p, c, style='plain', mat='housing'); turned(p, LAMP + 'inner', 'chrome', c, [(.0375, -.0100), (.0368, -.0074), (.0345, -.0070), (.0335, -.0090)]); turned(p, LAMP + 'inner', 'chrome', c, [(.0585, -.0040), (.0580, .0004), (.0562, .0010), (.0545, .0000), (.0535, -.0040)])
low, bi, refl = projector, lambda p, c: projector(p, c, .0355, 'steps', 'housing'), reflector
S = {   # name, note, inside, rings, low beam, high beam, indicators, extra
    'lights-angel-chrome': ('Angel eyes, chrome', 'Depo type; legal with an E-mark on the glass', 'reflector', 'tooth', low, refl, ('reflector', 'lens', True, .031), beads),
    'lights-angel-black': ('Angel eyes, black', 'Depo type; legal with an E-mark on the glass', 'housing', 'tooth', low, refl, ('housing', 'lens', True, .031)),
    'lights-angel-xenon': ('Angel eyes, twin bi-xenon', 'Custom retrofit, no approval; xenon also needs washers and self-levelling', 'housing', 'slim', bi, bi, ('housing', 'lens-dark', False, .031)),
    'lights-celis': ('Hella Celis style', 'Milky light tubes instead of ribbed rings', 'housing', 'tube', low_oem, refl, ('reflector', 'lens', False)),
    'lights-ubar': ('LED light bars', 'Modern BMW look; retrofit bars void the approval of the lamp', 'housing', 'bar', low, refl, ('housing', 'lens-dark', False, .031)),
    'lights-xenon-oem': ('Original xenon', 'Factory option; needs washers and self-levelling', 'housing', None, low_oem, lambda p, c: (reflector(p, c), ribbed(p, c)), None, lines),
    'lights-black-classic': ('Black with clear indicators', 'Plain reflectors for H7 bulbs', 'housing', 'rib', refl, refl, ('reflector', 'lens', False), lines),
    'lights-yellow': ('Yellow high beams', 'Rally look; on the road headlights have to be white', 'housing', 'rib', refl, yellow, None, lines)}
ALL = {**{k: (lambda k=k, v=v: lamp(k, *v)) for k, v in S.items()}, 'lights-blank': blank}
if __name__ == '__main__':
    for k in sys.argv[1:] or ALL: ALL[k]()
