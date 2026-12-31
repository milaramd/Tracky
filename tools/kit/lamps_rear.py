"""Rear lamps. Everything is drawn on the unrolled lens: a = metres round the corner (0 at the inner end, grows to the wing), z = height; h = height over the glass, negative into the lamp. python3 -P tools/kit/lamps_rear.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *
from scipy.interpolate import RBFInterpolator; from shapely.ops import unary_union
from shapely import box
# ---------- the opening, taken from the lamp on the car ----------
def opening():
    """smooth glass surface S(a, z) and the outlines of the outer (wing) and inner (boot lid) lens"""
    T, N = (np.concatenate([car()[('taillight-l__lens', m)][k][car()[('taillight-l__lens', m)][1]] for m in ('tail', 'tailamber', 'tailclear')]) for k in (0, 2)); c = np.array([.30, 1.80]); th = np.arctan2(T[..., 0] - c[0], T[..., 1] - c[1]); r = np.hypot(T[..., 0] - c[0], T[..., 1] - c[1])
    q = np.stack([th * .5, T[..., 2]], -1); U = unary_union([Polygon(t).buffer(2e-5) for t in q]); f = q.reshape(-1, 2); m = (shapely.distance(U.boundary, shapely.points(f)) > .006) & ((N[..., 0] * np.sin(th) + N[..., 1] * np.cos(th)).ravel() > .8)
    g = np.unique(np.round(np.c_[f, r.ravel()][m], 5), axis=0); g = g[np.random.default_rng(0).permutation(len(g))[:900]]; F = RBFInterpolator(g[:, :2], g[:, 2], smoothing=1e-7); t = np.linspace(.06, .57, 90); z = np.linspace(.705, .960, 40); R_ = F(np.stack(np.meshgrid(t, z, indexing='ij'), -1).reshape(-1, 2)).reshape(90, 40)
    k = R_[:, 15]; x, y = c[0] + k * np.sin(t / .5), c[1] + k * np.cos(t / .5); a = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]; P = np.stack([c[0] + R_ * np.sin(t / .5)[:, None], c[1] + R_ * np.cos(t / .5)[:, None], np.tile(z, (90, 1))], -1); G = sorted((shapely.transform(p, lambda v: np.c_[np.interp(v[:, 0], t, a), v[:, 1]]) for p in U.geoms), key=lambda p: p.centroid.x); a0 = G[0].bounds[0]
    return [RectBivariateSpline(a - a0, z, P[..., i]) for i in range(3)], [shapely.transform(Polygon(p.exterior), lambda v: v - [a0, 0]).buffer(.003).buffer(-.006).buffer(.003).simplify(.0002) for p in G]
S, (IN, OUT) = opening()
SPLIT = .8715; UP, LOW = box(-1, SPLIT, 1, 1), box(-1, 0, 1, SPLIT); TOP, RED = OUT & UP, OUT & LOW; FULL = box(-1, 0, 1, 1); DEEP = -.034
def at(q, h=0.):
    """glass coordinates -> point and outward normal"""
    q = np.asarray(q, float); a, z = q[..., 0], q[..., 1]; P = np.stack([f.ev(a, z) for f in S], -1); N = unit(np.cross(np.stack([f.ev(a, z, dy=1) for f in S], -1), np.stack([f.ev(a, z, dx=1) for f in S], -1))); return P + N * (h(q) if callable(h) else np.broadcast_to(h, a.shape))[..., None], N
def polys(g): return [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 1e-6]
def ring(c, st): n = max(12, int(c.length / st)); return shapely.get_coordinates(shapely.line_interpolate_point(c, np.arange(n) / n, normalized=True))
def disc(a, z, r): return Point(a, z).buffer(r, 24)
def soft(g, r): return g.buffer(-r).buffer(2 * r).buffer(-r)      # corners rounded
def line(*p, r=.02, st=.006): return LineString(rounded(p, r, st, closed=False))
class Lamp(Part):
    """a left lamp and its mirror image"""
    def put(s, mat, V, N, F, node='inner'): s.both('taillight-l__' + node, mat, V, N, F)
    def sheet(s, mat, g, h, st=.014, node='inner'):
        """area at height h (number or function of the glass coordinates)"""
        for p in polys(g):
            e = [ring(c, min(st, .007)) for c in (p.exterior, *p.interiors)]; x0, y0, x1, y1 = p.bounds; m = np.stack(np.meshgrid(np.arange(x0, x1, st), np.arange(y0, y1, st), indexing='ij'), -1).reshape(-1, 2); q = np.concatenate(e + [m[shapely.contains(p.buffer(-st * .4), shapely.points(m))]])
            T = Delaunay(q + np.random.default_rng(1).normal(0, 1e-7, q.shape)).simplices; T = T[shapely.contains(p.buffer(1e-5), shapely.points(q[T].mean(1)))]
            # Jitter breaks ties for Delaunay. Discard its collinear faces before wrapping
            # the sheet round the quarter panel, where they would span the curved reflector.
            a, b, c = q[T].transpose(1, 0, 2)
            T = T[np.abs(np.linalg.det(np.stack([b - a, c - a], 1))) > 1e-10]
            e = 2e-4; d = [at(q + v, h)[0] for v in ((e, 0), (-e, 0), (0, e), (0, -e))]; s.put(mat, at(q, h)[0], unit(np.cross(d[2] - d[3], d[0] - d[1])), T, node)
    def rim(s, mat, g, *runs, st=.007, node='inner'):
        """strips along every edge of an area; run = [(distance into the area, height), ...], smooth inside a run"""
        for p in polys(g):
            for k, c in enumerate((p.exterior, *p.interiors)):
                q = ring(c, st); t = unit(np.roll(q, -1, 0) - np.roll(q, 1, 0)); n = np.stack([-t[:, 1], t[:, 0]], 1) * (1 if c.is_ccw == (k == 0) else -1)
                for r in runs: s.put(mat, *gridmesh(np.stack([at(q + n * d, (lambda v, h=h, q=q: h(q)) if callable(h) else h)[0] for d, h in r], 1), True), node)
    def solid(s, mat, g, h0, h1, r=.0012, side=None, st=.014):
        """raised piece with a rounded edge; h1 may be a function"""
        f = h1 if callable(h1) else lambda q: np.full(np.shape(q)[:-1], h1); s.rim(side or mat, g, [(0, h0), (0, lambda q: f(q) - r)]); s.rim(mat, g, [(r * (1 - np.cos(v)), lambda q, v=v: f(q) - r * (1 - np.sin(v))) for v in np.linspace(0, np.pi / 2, 4)]); s.sheet(mat, g.buffer(-r), f, st)
    def tube(s, mat, g, w, h, rise=None, foot=.004, st=.009):
        """light guide of width w along a line, h = height of its flanks"""
        g = getattr(g, 'geoms', [g]); rise = w * .5 if rise is None else rise
        for c in g:
            shut = c.is_ring; st = min(st, c.length / 30) if shut else st; d = np.linspace(0, c.length, max(8, int(c.length / st)) + 1); d = d[:-1] if shut else np.unique(np.r_[w * np.array([0, .04, .16, .32, .5]), d[(d > w * .6) & (d < c.length - w * .6)], c.length - w * np.array([0, .04, .16, .32, .5])])
            q = shapely.get_coordinates(shapely.line_interpolate_point(c, d)); e = [shapely.get_coordinates(shapely.line_interpolate_point(c, (d + v) % c.length if shut else np.clip(d + v, 0, c.length))) for v in (4e-4, -4e-4)]; t = unit(e[0] - e[1]); n = np.stack([-t[:, 1], t[:, 0]], 1); x = np.minimum(d, c.length - d) / (w / 2); k = np.ones(len(d)) if shut else np.sqrt(np.clip(1 - (1 - np.minimum(x, 1)) ** 2, .0025, 1))
            f = np.linspace(0, np.pi, 5); sec = [(1, -foot)] + [(np.cos(v), rise * np.sin(v)) for v in f] + [(-1, -foot)]; s.put(mat, *gridmesh(np.stack([at(q + n * (o * k * w / 2)[:, None], h + (y * k if y > 0 else y))[0] for o, y in sec], 1), shut))
    def cells(s, mat, g, size, h, bulge=(.5, .5)):
        """optics: every cell a small pillow (normals only), bulge = (across, up); (x, 0) makes upright flutes, (0, x) level ribs"""
        if g.is_empty: return
        x0, y0, x1, y1 = g.bounds; w, l = size
        for i in range(int((x1 - x0) / w) + 1):
            for j in range(int((y1 - y0) / l) + 1):
                c = np.array([x0 + (i + .5) * w, y0 + (j + .5) * l])
                for p in polys(box(*(c - [w / 2, l / 2]), *(c + [w / 2, l / 2])) & g):
                    q = np.concatenate([[c if p.contains(Point(c)) else np.array(p.representative_point().coords[0])], shapely.get_coordinates(p.exterior)[:-1]]); k = len(q) - 1
                    if k > 14: q = np.concatenate([q[:1], shapely.get_coordinates(p.simplify(.0006).exterior)[:-1]]); k = len(q) - 1
                    P, N = at(q, h); u = unit(at(q + [1e-3, 0])[0] - at(q)[0]); v = np.cross(u, N); o = (q - c) / [w / 2, l / 2] * np.array(bulge); I = np.arange(k); s.put(mat, P, unit(N + u * o[:, :1] + v * o[:, 1:]), np.stack([0 * I, 1 + I, 1 + (I + 1) % k], 1))
    def turned(s, mat, c, R, rows, n=28):
        """round part at c: rows = (share of R, height)"""
        t = np.linspace(0, 2 * np.pi, n, endpoint=False); o = np.stack([np.cos(t), np.sin(t)], 1); s.put(mat, *gridmesh(np.stack([at(np.asarray(c) + o * R * max(r, 1e-3), h)[0] for r, h in rows], 1), True, flip=True))
    def fresnel(s, mat, c, R, h, n=4, bulb=.26, seg=32, top=None):
        """round optic with fine rings and a bulb cap in the middle"""
        e = np.linspace(.96, bulb, n + 1); s.turned(mat, c, R, [(1, top or h + .003), (.96, h)], seg)
        for a, b in zip(e[:-1], e[1:]): m = b + (a - b) * .16; s.turned(mat, c, R, [(a, h), (m, h - .0045)], seg); s.turned(mat, c, R, [(m, h - .0045), (b, h)], seg)
        s.turned('reflector', c, R * bulb, [(1, h), (.9, h + .002), (.55, h + .0035), (0, h + .0042)], 14)
    def leds(s, mat, pts, h, r=.0024, cup=.0058, ring='reflector', dome=None):
        """LED chips in small dishes, dome = material of a clear cap"""
        for c in pts:
            if cup: s.turned(ring, c, cup, [(1, h + .0045), (.72, h + .001), (.3, h)], 10)
            s.turned(mat, c, r, [(1, h), (.75, h + r * .9), (0, h + r * 1.2)], 8)
            if dome: s.turned(dome, c, cup * .62, [(1, h + .001), (.86, h + .0045), (.45, h + .0065), (0, h + .007)], 10)
    def glass(s, *areas):
        """the lens, cut into (material, area); round rim, a millimetre proud of the paint, and the black gap round it"""
        for g in (IN, OUT):
            b = g.exterior; crown = lambda q: -.0030 * np.exp(-shapely.distance(b, shapely.points(q)) / .0016); x = [shapely.line_locate_point(b, k) for _, a in areas for k in shapely.get_parts(b & a.boundary) if k.geom_type == 'Point']
            q = shapely.get_coordinates(shapely.line_interpolate_point(b, np.unique(np.round(np.r_[np.linspace(0, b.length, int(b.length / .007))[:-1], x], 5)))); t = unit(np.roll(q, -1, 0) - np.roll(q, 1, 0)); n = np.stack([-t[:, 1], t[:, 0]], 1) * (1 if b.is_ccw else -1); d = np.array([0, .0006, .0014, .0028]); k = len(d)
            V, N, F = gridmesh(np.stack([at(q + n * v, -.0030 * np.exp(-v / .0016))[0] for v in d], 1), True); m = shapely.points(((q + np.roll(q, -1, 0)) / 2 + n * .001)[F[:, 0] // k])
            for mat, a in areas: s.put(mat, V, N, F[shapely.contains(a, m)], 'lens'); s.sheet(mat, g.buffer(-.0028) & a, crown, .020, node='lens')
            s.rim('housing', g, [(0, -.0030), (.0003, -.0110)], node='lens'); s.rim('gap', g, [(-.0048, -.0048), (0, -.0048)])
    def shell(s, wall='housing', back='housing', deep=DEEP):
        for g in (IN, OUT): s.rim(wall, g, [(.0003, -.0110), (.0030, deep)]); s.sheet(back, g.buffer(-.0030), deep, .03)
def rows(g, z, pitch, inset, shift=.0):
    """points along level lines inside an area"""
    g = g.buffer(-inset); out = []
    for k, v in enumerate(np.atleast_1d(z)):
        for c in getattr(LineString([(-1, v), (1, v)]) & g, 'geoms', [LineString([(-1, v), (1, v)]) & g]):
            if c.is_empty or c.length < pitch / 2: continue
            n = int(c.length / pitch) + 1; o = (c.length - (n - 1) * pitch) / 2; out += [c.interpolate(o + i * pitch).coords[0] for i in range(n)]
    return out
def level(g, z, inset, a0=-1, a1=1): return LineString([(-1, z), (1, z)]) & g.buffer(-inset) & box(a0, 0, a1, 1)
def frame(p, mat, g, holes, h, deep, back=None, size=(.0095, .0095), bulge=(.5, .5)):
    """panel at height h with pockets sunk to deep, optics on their floor"""
    p.sheet(mat, g - holes, h, .02); p.rim(mat, holes, [(0, h), (.0006, h - .0012), (.0018, deep)])
    if back: p.cells(back, holes.buffer(-.0015), size, deep, bulge)
WINDOW = soft(IN.buffer(-.017) & box(0, .815, 1, 1), .005)      # reversing light
# ---------- the lamps ----------
def led_bar():
    """the lamp in the owner's photo: dots in chrome boxes above, two sweeping bars with dots under them below"""
    p = Lamp(); p.glass(('tailclear', UP | WINDOW), ('lens-red', LOW - WINDOW)); p.shell('reflector', 'red'); pts = [(a, z) for z, r in ((.9170, (.2240, .2590, .2940)), (.8890, (.2110, .2460, .2810, .3160))) for a in r]; b = unary_union([soft(box(a - .0155, z - .0115, a + .0155, z + .0115), .003) for a, z in pts])
    frame(p, 'reflector', TOP.buffer(-.002), b, -.010, -.021, 'reflector', (.0104, .0077), (.6, .6)); p.leds('led-amber', pts, -.0205, .0034, .0088, dome='projector')
    k = soft(box(.150, .7580, .368, .8640) & RED.buffer(-.010), .008); frame(p, 'red', RED.buffer(-.002), k, -.010, -.029, 'housing', (.012, .012), (.1, .7))
    p.tube('led-red', line((.186, .8490), (.306, .8490)), .0165, -.014, .006); p.tube('led-red', line((.168, .8060), (.332, .8060), (.356, .8560), r=.030), .0175, -.013, .006)
    p.leds('led-red', [(a, .8285) for a in np.arange(.190, .315, .0165)] + [(a, .7760) for a in np.arange(.172, .345, .0165)], -.024, .0036, .0070)
    f = soft(IN.buffer(-.017) & box(0, 0, 1, .807), .005); frame(p, 'red', IN.buffer(-.002), WINDOW | f, -.010, -.026); p.cells('reflector', WINDOW, (.0070, .0600), -.0255, (.7, 0)); p.cells('red', f, (.030, .0070), -.0255, (.2, .9)); return p
def celis():
    """light guides along the outline and round the bulbs, chrome behind"""
    p = Lamp(); f = soft(IN.buffer(-.012) & box(0, 0, 1, .808), .006); p.glass(('lens-dark', UP), ('tailclear', WINDOW), ('lens-red', LOW - WINDOW)); p.shell('reflector', 'housing')
    for g, o, c in ((RED, soft(RED.buffer(-.012), .012), ((.224, .795, .035), (.374, .795, .035))), (IN, f, ((.0725, .7650, .0210),))):
        i = unary_union([disc(*q) for q in c]); p.sheet('red', g.buffer(-.002) - o - WINDOW.buffer(.002), -.0150, .02); p.cells('housing', o - i, (.0600, .0110), -.0220, (0, .8)); p.tube('led-red', o.exterior, .0075, -.013, foot=.010)
        for x, z, r in c: q = (x, z); p.fresnel('reflector', q, r, -.0230); p.tube('led-red', disc(x, z, r + .001).exterior, .0060, -.0165); p.tube('led-red', disc(x, z, r * .60).exterior, .0048, -.0215, foot=.006)
    p.rim('housing', WINDOW.buffer(.0015), [(0, -.008), (.0015, -.024)]); p.cells('reflector', WINDOW, (.0070, .0600), -.024, (.7, 0))
    p.cells('reflector', TOP.buffer(-.003), (.0090, .0300), -.026, (.6, .1)); [p.tube('led-amber', level(TOP, z, .012), .0062, -.014) for z in (.8850, .9040, .9230)]; return p
def smoke_led():
    """smoked glass, round LEDs in black: a brake cluster, two arcs along the side, amber above"""
    p = Lamp(); p.shell(); hexa = lambda x, z, d, n: [(x, z)] + [(x + d * k * np.cos(t), z + d * k * np.sin(t)) for k in range(1, n + 1) for t in np.arange(6 * k) * np.pi / 3 / k + .26 * (k - 1)]
    b = hexa(.2300, .7960, .0175, 2); e = soft(RED.buffer(-.0150), .018).exterior; e2 = soft(RED.buffer(-.0330), .010).exterior; arcs = [q for c, d in ((e, .0195), (e2, .0195)) for q in ring(c, d) if q[0] > .318]; t = rows(TOP, (.8900, .9130), .0212, .0125); f = hexa(.0700, .7660, .0170, 1); w = WINDOW
    k = unary_union([disc(.2300, .7960, .0475), disc(.0700, .7660, .0290), *[(v & box(.318, 0, 1, 1)).buffer(.0115) for v in (e, e2)]]); p.glass(('lens', k), ('lens-dark', FULL - k))
    for g, m, pts, r in ((OUT, 'led-red', b + [tuple(q) for q in arcs], .0070), (OUT, 'led-amber', t, .0070), (IN, 'led-red', f, .0070)): p.leds(m, pts, -.0215, .0042, r, ring='steelbolt')
    p.sheet('housing', OUT.buffer(-.002) - unary_union([disc(*q, .0070) for q in b + [tuple(q) for q in arcs] + t]), -.0170, .035); frame(p, 'housing', IN.buffer(-.002) - unary_union([disc(*q, .0070) for q in f]), w, -.0170, -.028, 'reflector', (.0070, .0600), (.7, 0))
    [p.tube('reflector', v.exterior, .0035, -.0165, .003) for v in (disc(.2300, .7960, .0475), disc(.0700, .7660, .0290))]; return p
def fan(p, path, n, s0, s1, w, area, lo=-.030, hi=-.0085, skew=.016, gap=.0028):
    """n thin blades along a path, each one tilted so that its end stands over the start of the next"""
    e = (s1 - s0) / n; f = lambda s: (np.array(path.interpolate(s).coords[0]), unit(np.array(path.interpolate(s + 1e-3).coords[0]) - np.array(path.interpolate(s - 1e-3).coords[0])))
    for k in range(n):
        a = s0 + k * e; h = lambda q, a=a: lo + (hi - lo) * np.clip((shapely.line_locate_point(path, shapely.points(q)) - a + skew * .5) / (e + skew), 0, 1)
        for u0, u1 in ((-1, .10), (.17, 1)):
            u = np.linspace(u0, u1, 6); side = lambda s: [(lambda c, t: c + np.array([-t[1], t[0]]) * v * w / 2)(*f(s + skew * (v * .8 + .6 * v * v - .3))) for v in u]
            for g in polys(soft(Polygon(side(a) + side(a + e - gap)[::-1]).buffer(0) & area, .0012)):
                if g.area > 1.2e-4: p.solid('led-red', g, lambda q, h=h: h(q) - .0016, h, .0006, 'trim')
def gts():
    """fan of thin blades in an L, floating in black"""
    p = Lamp(); w = soft(IN.buffer(-.012) & box(0, .842, 1, 1), .003); p.glass(('lens-dark', UP), ('tailclear', w), ('lens-red', LOW - w)); p.shell()
    path = line((.4240, .8900), (.4660, .7660), (.1000, .7600), r=.045, st=.004); fan(p, path, 13, .010, path.length - .010, .046, RED.buffer(-.009)); fan(p, line((.200, .7600), (-.020, .7600), st=.004), 6, .024, .206, .046, IN.buffer(-.009) & box(0, 0, 1, .806), -.022, -.0105, gap=.0040)
    g = max(polys(soft(RED.buffer(-.006) - path.buffer(.029), .008)), key=lambda k: k.area); p.solid('trim', g, DEEP, lambda q: -.009 - .012 * ss(.866, .790, q[..., 1]), .004); p.tube('led-red', soft(g.buffer(-.0045), .006).exterior & box(0, 0, 1, .806), .0022, -.0175, .0015)
    p.solid('trim', soft(TOP.buffer(-.004) - level(TOP, .8980, .010).buffer(.009), .003), DEEP, -.010, .003); p.tube('led-amber', level(TOP, .8980, .018), .0080, -.015); g = soft(IN.buffer(-.002) & box(0, .808, 1, 1), .003); p.rim('housing', g, [(0, -.010), (0, DEEP)]); frame(p, 'housing', g, w, -.010, -.022, 'reflector', (.0070, .0600), (.7, 0)); return p
def l_shape():
    """one thick light tube through both lamps, up at the corner"""
    p = Lamp(); p.glass(('lens-dark', UP), ('tailclear', WINDOW), ('lens-red', LOW - WINDOW)); p.shell(); L = line((.146, .7600), (.4700, .7600), (.4270, .8560), r=.040), line((.166, .7960), (.4180, .7960), (.3940, .8500), r=.024)
    I = line((.022, .7600), (.108, .7600)), line((.040, .7960), (.124, .7960)); k = unary_union([v.buffer(.0125 - .0035 * (i % 2)) for i, v in enumerate((*L, *I))]); frame(p, 'housing', RED.buffer(-.002), k & RED, -.009, -.024); frame(p, 'housing', IN.buffer(-.002), (k & IN) | WINDOW, -.009, -.024)
    for i, v in enumerate((*L, *I)): p.tube('led-red', v, .0170 - .0070 * (i % 2), -.015, .007 - .003 * (i % 2)); p.sheet('reflector', (v.buffer(.0112 - .0035 * (i % 2)) - v.buffer(.0080 - .0035 * (i % 2))) & (RED if i < 2 else IN), -.0235)
    b = soft(RED.buffer(-.009) & box(0, .8120, .3830, 1), .006); p.solid('red', b, -.009, -.0065, .0015); p.cells('red', b.buffer(-.003), (.0085, .0085), -.0062, (.8, .8)); p.cells('reflector', WINDOW, (.0070, .0600), -.0235, (.7, 0)); t = soft(level(TOP, .8900, .014).buffer(.0065), .002); frame(p, 'housing', TOP.buffer(-.002), t, -.009, -.017); p.sheet('reflector', t.buffer(-.001), -.017); p.tube('led-amber', level(TOP, .8900, .016), .0075, -.013); return p
def cherry():
    """all red bulb lamp: level ribs and round chambers"""
    p = Lamp(); p.glass(('tailclear', WINDOW), ('tail', FULL - WINDOW)); p.shell('red', 'red')
    for g, c in ((OUT, ((.224, .795, .043), (.374, .795, .043), (.264, .9060, .024))), (IN, ((.0720, .7650, .028),))):
        i = unary_union([disc(*q) for q in c]); g = (g.buffer(-.003) - WINDOW if g is IN else g.buffer(-.003)) - i; [p.cells('red', g & box(-1, y, 1, y + .0085), (.05, .0085), -.0105, (.1, .9)) for y in np.arange(.718, .944, .0085)]
        for x, z, r in c: p.fresnel('red', (x, z), r, -.0170, 5, top=-.0100)
    p.rim('reflector', WINDOW, [(0, -.004), (.001, -.024)]); p.cells('reflector', WINDOW, (.0070, .0600), -.024, (.7, 0)); return p
def crystal():
    """clear glass over chrome, coloured round chambers"""
    p = Lamp(); p.glass(('tailclear', FULL)); p.shell('reflector', 'reflector')
    for g, c in ((OUT, (('tail', .222, .795, .046), ('tail', .370, .795, .046), ('tailamber', .262, .9010, .028))), (IN, (('tail', .0700, .7660, .0285), ('projector', .1000, .8290, .0225)))):
        i = unary_union([disc(*q[1:]) for q in c]); p.sheet('reflector', g.buffer(-.002) - i.buffer(.004), -.0105, .02)
        for m, x, z, r in c:
            q = (x, z); p.turned('chrome', q, r + .004, [(1, -.0105), (.985, -.0085), (.955, -.0070), (.925, -.0085), (.915, -.016)], 36); p.fresnel({'tail': 'red', 'tailamber': 'led-amber'}.get(m, 'reflector'), q, r, -.0215, 5 if r > .03 else 3, top=-.014); p.turned(m, q, r, [(1, -.012), (.96, -.0095), (.8, -.0062), (.5, -.0038), (0, -.003)], 32)
    return p
def rings():
    """round LED rings in a row, black"""
    p = Lamp(); p.shell(); w = soft(IN.buffer(-.010) & box(0, .8480, 1, 1), .003)
    C = (OUT, (('led-red', .222, .795, .050), ('led-red', .374, .795, .050), ('led-amber', .262, .9040, .024))), (IN, (('led-red', .0790, .7830, .044),)); k = unary_union([disc(x, z, r + .004) for _, c in C for _, x, z, r in c]); p.glass(('lens', k), ('lens-dark', FULL - k))
    for g, c in C:
        i = unary_union([disc(x, z, r + .004) for _, x, z, r in c]); p.sheet('housing', g.buffer(-.002) - i - w.buffer(.0005), -.012, .02)
        for m, x, z, r in c:
            q = (x, z); p.turned('chrome', q, r + .004, [(1, -.012), (.985, -.0085), (.965, -.0085), (.955, -.012), (.950, -.022)], 40); p.turned('housing', q, r + .004, [(.95, -.022), (.62, -.024), (.60, -.016), (.56, -.0145), (.52, -.017), (.3, -.026), (0, -.028)], 32); p.tube(m, disc(x, z, r * .85).exterior, r * .19, -.016)
            p.leds(m, [q] + ([(x + r * .32 * np.cos(t), z + r * .32 * np.sin(t)) for t in np.arange(6) * np.pi / 3] if r > .03 else []), -.0235, .0036, .0066)
    p.rim('housing', w, [(0, -.012), (.0005, -.022)]); p.cells('reflector', w, (.0070, .0600), -.022, (.7, 0)); return p
ALL = {'tail-led-bar': (led_bar, 'LED bar style, red and clear', 'Sold for the sedan of 1998 to 2001; look for the E-mark on every lamp'),
       'tail-celis': (celis, 'Hella Celis style', 'Light guides round the bulbs; a design idea, no such lamp was found for the sedan'),
       'tail-smoke-led': (smoke_led, 'Smoked LED style', 'Road legal only with an E-mark; tinting film or spray on a lamp is not allowed'),
       'tail-gts': (gts, 'M4 GTS style LED blades', 'After the OLED lamps of the M4 GTS; a design idea, not sold for the E46'),
       'tail-l-shape': (l_shape, 'Modern BMW style L bars', 'The light signature of newer BMWs; a design idea, not sold for the E46'),
       'tail-cherry': (cherry, 'All red style', 'Not for the road in Europe: rear indicators must flash amber'),
       'tail-clear': (crystal, 'Crystal style, chrome', 'Plain bulbs; needs an E-mark and red reflectors for the road'),
       'tail-rings': (rings, 'LED rings, black', 'Show car look; needs an E-mark and red reflectors for the road')}
if __name__ == '__main__':
    for k in sys.argv[1:] or ALL: f, name, note = ALL[k]; p = f(); assert p.tris() < 25000, (k, p.tris()); p.write(k, 'taillights', name, ['taillight-l', 'taillight-r'], note)
