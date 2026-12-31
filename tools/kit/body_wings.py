"""Boot spoilers, wings and rear window parts: spoiler-m3-gt, spoiler-gtc, spoiler-race-low, spoiler-swan, spoiler-duck, spoiler-schnitzer, spoiler-m-perf, roof-schnitzer, roof-louvre. python3 -P tools/kit/body_wings.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; from body_boot import lid_edge, along, put, foil, slab, spl
from scipy.ndimage import gaussian_filter1d
N_ = 'trunk__spoiler'
def smooth(v, k): return gaussian_filter1d(np.pad(v, [(4 * k, 4 * k)] + [(0, 0)] * (v.ndim - 1), mode='reflect', reflect_type='odd'), k, axis=0)[4 * k:-4 * k]
def paths(A, B, n, sig=9, corner=None, tight=3., both=True):
    """two curves with matching points, from the centre to the side -> corners rounded (sig in mm, or one for each), sampled together, closer near point number `corner`, with their mirror image if both. Returns A, B, signed length along A, its end"""
    A, B = np.array(A, float), np.array(B, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1))]; L = s[-1]; sig = np.broadcast_to(sig, 2); f = np.linspace(-L * both, L, (1 + both) * int(L * 1000) + 1); ip = lambda P: np.stack([np.interp(np.abs(f), s, P[:, k]) * (np.sign(f) if k == 0 and both else 1) for k in range(P.shape[1])], 1)
    c = L if corner is None else s[corner]; u = spaced(-L * both, L, n, lambda t: 1 + tight * np.exp(-((np.abs(t) - c) / .035) ** 2)); at = lambda P, k: CubicSpline(f, smooth(ip(P), k))(u); return at(A, sig[0]), at(B, sig[1]), u, L
def strip(E, I, Q, rad, cells):
    """sections Q (n, k, 2) = (distance from E towards I, z) along the edge curve E"""
    q = fillets(Q, rad, cells); d = unit(I - E); return Surface(np.stack([E[:, None, 0] + d[:, None, 0] * q[..., 0], E[:, None, 1] + d[:, None, 1] * q[..., 0], q[..., 1]], -1))
def end(p, node, mat, S, i, out, mir=False):
    """flat end of a strip at column i"""
    L = S.at(np.stack([np.full(S.nv + 1, float(i)), np.arange(S.nv + 1.)], 1)); out = unit(np.array(out, float)); a = np.cross([0, 0, 1.], out); q = np.c_[L @ a, L[:, 2]]; P = Polygon(q).buffer(0); T = Delaunay(q + np.random.default_rng(0).normal(0, 1e-8, q.shape)).simplices; T = T[shapely.contains(P, shapely.points(q[T].mean(1)))]; (p.both if mir else p.add)(node, mat, L, np.tile(out, (len(L), 1)), T)
class Top:
    """outer skin seen from above: height z(points)"""
    def __init__(s, names, mats=('paint',)): s.r = Rays(names, mats)
    def z(s, P, k=0): P = np.asarray(P, float); h = s.r.hit(np.c_[P[:, :2], np.full(len(P), 1.9)], [0, 0, -1])[:, 2]; i = np.isfinite(h); h = np.interp(np.arange(len(h)), np.flatnonzero(i), h[i]); return smooth(h, k) if k else h
class Boot(Top):
    """the boot: trailing edge y(x), z(x) and side x(y) of the lid"""
    def __init__(s): s.ye, s.ze, s.r = lid_edge()
    def side(s, y): return np.interp(y, [1.84, 1.90, 1.98, 2.04, 2.10, 2.16, 2.20, 2.24], [.610, .608, .604, .600, .595, .591, .589, .587])
    def around(s, over, depth, y1, w, taper=1.):
        """edge and inner curve along the trailing edge and on along the side of the lid to y1, w wide there, taper * w at its end; corner = point 14"""
        yc = float(s.ye(.585)) + over; x1 = lambda y: s.side(y) + .0005; X = x1(yc); xs = np.linspace(0, X - .035, 14); Yi = float(s.ye(X - w)) - depth
        return [(x, s.ye(x) + over) for x in xs] + [(X, yc)] + [(x1(y), y) for y in np.linspace(yc - .035, y1, 12)], [(x * (X - w) / X, s.ye(x) - depth) for x in xs] + [(x1(Yi) - w, Yi)] + [(x1(y) - w * np.interp(y, [y1, Yi], [taper, 1]), y) for y in np.linspace(Yi - .01, y1, 12)]
def brim(b, E, I, over, high, side, u=None, L=0, tip=0, yc=0., under=.008, edge=.0028, ramp=.45, lift=.38, mid=.5, leg=(.78, .97), step=.003):
    """lip on the boot: over = overhang past the lid, high(x) = height of its edge, side(y) = the same where it runs along the side (y < yc), ramp, lift = where and how far the top has risen (leg: along the side), tip = length of the fading ends, step = how far its lower edge stands out from the back of the lid"""
    k = np.sqrt(1 - (1 - np.clip((L - np.abs(u)) / tip, .0004, 1)) ** 2) if tip else np.ones(len(E)); I = E + (I - E) * (.22 + .78 * k)[:, None]; W = np.linalg.norm(I - E, axis=1); m = ss(yc - .004, yc - .095, E[:, 1]) if yc else 0 * W; rear = 1 - m; d = unit(I - E); at = lambda t: E + d * np.broadcast_to(t, len(E))[:, None]
    zi, zo = b.z(I, 6), b.z(at(over * rear + .004), 6); X = np.abs(E[:, 0]); zt = smooth(zo + ((b.ze(np.minimum(X, .585)) + high(X)) * rear + (zo + side(E[:, 1])) * m - zo) * k, 5); r = ramp * rear + leg[0] * m; zm = b.z(at(W * r), 6); lift = lift * rear + leg[1] * m
    f = (over - step) * rear + .0015; z5 = zo - under * rear * k; Q = [(W, zi - .0012), (W - .0035 * k, zi + .0021 * k), (W * r, zm + (zt - zm) * lift), (0 * W, zt), (edge * 1.6 * rear + .0002, zt - edge * 2.2 * k), (f * mid, (zt + z5) / 2 - (.0010 + edge * 1.1) * k), (f, z5), (f + (.011 + step) * rear * k, z5 - .003 * m - .0005)]   # last corner: the step where the lip ends on the back of the lid
    P = strip(E, I, np.stack([np.stack(q, 1) for q in Q], 1), [.0012, .03 * rear + .007, edge * .8, edge * .8, .03, .0012], [1, 2, 2, 3, 3, 2, 1, 1, 1, 1, 1, 1, 1]).P
    for j in range(2 * D, 9 * D): z = b.z(P[:, j], 6); h = P[:, j, 2] - z; P[:, j, 2] = z + (h + np.hypot(h, .002 * k)) / 2   # the lid is crowned: stay above it
    return Surface(P), zt
def lipped(p, b, mat, over, high, depth, y1, side, n, sig, tip, **k):
    """one-piece lip over the whole width of the lid"""
    E, I, u, L = paths(*b.around(over, depth, y1, k.pop('w', depth), k.pop('taper', 1.)), n, sig, 14); S, zt = brim(b, E, I, over, high, side, u, L, tip, float(b.ye(.585)) + over, **k); put(p, N_, mat, S, at=[S.nu / 2, 5.]); return lambda y: np.interp(y, E[u > 0][::-1, 1], zt[u > 0][::-1])
def m3gt():
    p = Part(); b = Boot(); h = lipped(p, b, 'paint', .024, lambda x: .033 - .003 * (x / .58) ** 2, .088, 1.862, lambda y: np.interp(y, [1.87, 2.17], [.013, .038]), 66, 7, .06, under=.003, step=.010, edge=.0045)
    # wedge with four edges, each a curve from the middle of the blade over the shoulder to the lid side: top rear, bottom rear, nose bottom, nose top
    A = [(0, 2.270, 1.175), (.20, 2.2665, 1.175), (.40, 2.253, 1.174), (.512, 2.238, 1.172), (.550, 2.190, 1.102), (.588, 2.141, h(2.141) - .006)]
    B = [(0, 2.255, 1.119), (.20, 2.2515, 1.119), (.38, 2.240, 1.118), (.477, 2.227, 1.117), (.517, 2.180, 1.074), (.557, 2.132, h(2.132) - .006)]
    C = [(0, 2.114, 1.101), (.20, 2.111, 1.101), (.38, 2.101, 1.100), (.500, 2.082, 1.103), (.541, 1.980, 1.080), (.575, 1.880, h(1.880) - .006)]
    N0 = [(0, 2.109, 1.120), (.20, 2.106, 1.120), (.39, 2.095, 1.119), (.520, 2.076, 1.123), (.557, 1.974, 1.097), (.587, 1.872, h(1.872) - .006)]
    A_, B_, C_, N_t = [paths(A, q, 60, (32, k), 3, 3.)[j] for q, k, j in ((B, 10, 0), (B, 10, 1), (C, 24, 1), (N0, 24, 1))]; Q = np.stack([(B_ + C_) / 2, B_, A_, N_t, C_, (B_ + C_) / 2], 1)[::D]; cells = [2, 1, 2, 1, 4, 1, 1, 1, 2]; G = fillets(Q, [.0045, .0035, .0065, .0065], cells)[:, :-1]
    i = np.arange(6 * D, 10 * D + 1); n = unit(np.cross(Q[:, 1] - Q[:, 2], Q[:, 3] - Q[:, 2])); n *= np.sign(((Q[:, 2] - Q[:, 4]) * n).sum(1))[:, None]; G[:, i] += np.sin(np.linspace(0, np.pi, len(i)))[None, :, None] * .006 * n[:, None]   # the top is slightly convex
    V, N, F = gridmesh(G, close_other=True); N *= np.sign((N.reshape(G.shape) * (G - G.mean(1, keepdims=True))).sum()); p.add(N_, 'paint', V, N, F)
    p.write('spoiler-m3-gt', 'spoiler', 'M3 GT style wing', [], 'Lip and raised wing for the standard boot lid, painted in the car colour'); return p
def duck():
    p = Part(); lipped(p, Boot(), 'lip', .046, lambda x: .056 + .006 * (x / .58) ** 2, .150, 2.00, lambda y: np.interp(y, [2.00, 2.12, 2.21], [.005, .022, .050]), 66, (13, 26), .16, w=.105, taper=.3, under=.014, edge=.0022, ramp=.42, lift=.30, mid=.80, leg=(.45, .36)); p.write('spoiler-duck', 'spoiler', 'Ducktail', [], 'Satin black, glued on; sticks out 45 mm behind the edge of the lid'); return p
def mperf():
    p = Part(); lipped(p, Boot(), 'carbon', .011, lambda x: .0165 + .0075 * (x / .58) ** 4, .066, 2.08, lambda y: np.interp(y, [2.08, 2.20], [.003, .020]), 60, (9, 18), .10, w=.058, taper=.3, edge=.0020, ramp=.40, lift=.30, leg=(.42, .34)); p.write('spoiler-m-perf', 'spoiler', 'M Performance style carbon lip', [], 'Low carbon lip, glued on', facts='spoiler-lip'); return p
def schnitzer():
    p = Part(); b = Boot(); over, dep = .015, .105; high = lambda x: .034 + .004 * (x / .6) ** 2; side = lambda y: np.interp(y, [1.98, 2.16], [.006, .032]); xs = np.linspace(0, 1, 14)
    E, I, *_ = paths([(x, b.ye(x) + over) for x in xs * .5865], [(x, b.ye(x) - dep) for x in xs * .5915], 44, 5); S, _ = brim(b, E, I, over, high, side, ramp=.50, lift=.38, leg=(.50, .40)); put(p, N_, 'paint', S, at=[S.nu / 2, 5.]); end(p, N_, 'paint', S, 0, (-1, 0, 0)); end(p, N_, 'paint', S, S.nu, (1, 0, 0))
    y0 = float(b.ye(.592)); A = [(.592, y0 + over), (.612, 2.2065 + over), (.630, 2.196 + over), (.650, 2.180 + over), (.654, 2.140), (.656, 2.08), (.657, 2.03), (.657, 1.965)]; B = [(.5975, y0 - dep), (.600, 2.108), (.602, 2.106), (.605, 2.098), (.607, 2.085), (.608, 2.055), (.609, 2.02), (.622, 1.965)]
    E, I, u, L = paths(A, B, 26, 5, 3, 2., False); S, _ = brim(b, E, I, over, high, side, u, L, .09, 2.195, ramp=.50, lift=.38, leg=(.50, .40)); put(p, 'quarter-l__spoiler', 'paint', S, at=[2., 5.], mir=True); end(p, 'quarter-l__spoiler', 'paint', S, 0, (-1, 0, 0), True)
    p.write('spoiler-schnitzer', 'spoiler', 'AC Schnitzer style three-part spoiler', [], 'Glued on in three parts, so the boot still opens: the lid and both rear wings', facts='spoiler-lip'); return p
# ---------- wings on stands ----------
def flat(p, node, mat, G):
    """closed sections (n, k, 3) with sharp corners -> flat faces along the length"""
    c = G.mean(1, keepdims=True)
    for j in range(G.shape[1]): E = G[:, [j, (j + 1) % G.shape[1]]]; V, N, F = gridmesh(E); N *= np.sign((N.reshape(E.shape) * (E - c)).sum()); p.add(node, mat, V, N, F)
class Wing:
    """straight wing, half span W, chord c, nose at (y0, z0), tail up by ang degrees; gurney = height of the strip on the tail"""
    def __init__(s, p, mat, W, c, y0, z0, ang, th, camber, gurney=.012, n=20):
        a = np.radians(ang); R_ = np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]); s.R, s.o = R_, np.array([y0, z0]); f = foil(c, th, camber); s.f = f @ R_ + s.o; s.k = len(f) // 2; x = np.linspace(-W, W, n + 1); G = np.concatenate([np.broadcast_to(x[:, None, None], (n + 1, len(f), 1)), np.broadcast_to(s.f, (n + 1, *f.shape))], 2)
        V, N, F = gridmesh(G); N *= np.sign((N.reshape(G.shape) * (G - G.mean(1, keepdims=True))).sum()); p.add(N_, mat, V, N, F); q = s.at([(c - .002, f[0, 1] + gurney), (c + .0016, f[0, 1] + gurney), (c + .0016, f[-1, 1]), (c - .002, f[-1, 1])]); flat(p, N_, mat, np.stack([np.c_[np.full(4, v), q] for v in (-W, W)]))
    def at(s, q): return np.array(q, float) @ s.R + s.o
    def under(s, y): g = s.f[s.k:]; return np.interp(y, g[:, 0], g[:, 1])
    def over(s, y): g = s.f[:s.k + 1][::-1]; return np.interp(y, g[:, 0], g[:, 1])
def dense(q, step=.012): L = Polygon(q).exterior; return np.array([L.interpolate(v, normalized=True).coords[0] for v in np.linspace(0, 1, int(L.length / step), endpoint=False)])
def windows(outline, wall, r, bars=(), bw=.010):
    """what a laser cuts out of a plate: the inside less the bars, corners rounded"""
    P = Polygon(outline).buffer(-wall)
    for l in bars: P = P.difference(LineString(l).buffer(bw / 2, cap_style='flat'))
    P = P.buffer(-r).buffer(r, quad_segs=4); return [dense(g, .008) for g in getattr(P, 'geoms', [P]) if g.area > 1e-4]
def bolt(p, c, axis, r=.0062, node=N_): p.both(node, 'steelbolt', *lathe([(r, -.002), (r, .0025), (r * .93, .0040), (r * .72, .0050), (0, .0053)], c, axis, (.3, 1, .2), n=12))
def pad(p, b, mat, x, y0, y1, w, h, bolts=()):
    """foot plate that follows the lid, with bolts at (dx, y)"""
    q = rounded([(x - w, y0), (x + w, y0), (x + w, y1), (x - w, y1)], .010, .02, 5); z = b.z(q); g = np.linalg.lstsq(np.c_[q, np.ones(len(q))], z, rcond=None)[0]; n = unit(np.array([-g[0], -g[1], 1.]))
    # Offset each perimeter vertex inwards, keeping the top and the bevel one-to-one.
    edges = unit(np.roll(q, -1, 0) - q)
    bisector = unit(edges + np.roll(edges, 1, 0))
    inn = q + .0015 * np.c_[-bisector[:, 1], bisector[:, 0]] / (bisector * edges).sum(1)[:, None]; T = np.c_[inn, b.z(inn) + h]; M = np.c_[q, z + h - .0015]; fillp = Delaunay(inn + np.random.default_rng(3).normal(0, 1e-8, inn.shape)).simplices; p.both(N_, mat, T, np.tile(n, (len(T), 1)), fillp)
    V, N, F = gridmesh(np.stack([T, M, np.c_[q, z - .002]], 1), True); c = np.array([x, (y0 + y1) / 2, 0]); N *= np.sign((N * (V - c) * [1, 1, 0]).sum()); p.both(N_, mat, V, N, F)
    for dx, y in bolts: bolt(p, (x + dx, y, b.z([(x + dx, y)])[0] + h), n)
def gtc():
    p = Part(); b = Boot(); w = Wing(p, 'carbon', .790, .270, 2.110, 1.372, 7., .105, .055); X = .405; A = lambda y: np.c_[y, b.z(np.c_[np.full(len(y), X), y]) - .006]
    ft = A(np.linspace(2.030, 2.200, 6)); ty = np.linspace(2.262, 2.150, 5); O = np.concatenate([ft, np.c_[ty, w.under(ty) + .003]]); f, r, t0, t1 = ft[0], ft[-1], O[-1], O[6]; F_, R_ = lambda v: f + (t0 - f) * v, lambda v: r + (t1 - r) * v
    slab(p, N_, 'lip', dense(O), X, .008, windows(O, .013, .006, [(F_(.10), R_(.12)), (R_(.12), F_(.47)), (F_(.47), R_(.76)), (R_(.76), F_(.90))], .011)); pad(p, b, 'trim', X, 2.018, 2.212, .016, .004)
    for v in ((2.165, .012), (2.243, .012)): c = (v[0], w.under(v[0]) - v[1]); [bolt(p, (X + s * .004, *c), (s, 0, 0), .0055) for s in (1, -1)]
    slab(p, N_, 'lip', rounded([(2.092, 1.262), (2.330, 1.250), (2.384, 1.292), (2.394, 1.434), (2.092, 1.400)], [.030, .022, .022, .012, .022], .014, 6), .7925, .005)
    for q in (.09, .19): bolt(p, (.795, *w.at((q, 0))), (1, 0, 0), .0055)
    p.write('spoiler-gtc', 'spoiler', 'High GT wing on chassis stands', [], 'The stands go through the lid and bolt to the chassis; track use'); return p
def low():
    p = Part(); b = Boot(); w = Wing(p, 'lip', .660, .235, 2.048, 1.112, 5., .085, .030, .009); X = .455; ty = np.linspace(2.232, 2.098, 7); fy = np.linspace(2.055, 2.202, 6); O = np.concatenate([np.c_[fy, b.z(np.c_[np.full(6, X), fy]) + .003], np.c_[ty, w.under(ty) + .003]]); slab(p, N_, 'lip', dense(O), X, .008, windows(O, .014, .010)); pad(p, b, 'lip', X, 2.042, 2.213, .026, .005, [(s * .0165, y) for s in (1, -1) for y in (2.06, 2.127, 2.195)])
    slab(p, N_, 'lip', rounded([(2.022, 1.066), (2.286, 1.044), (2.318, 1.066), (2.326, 1.194), (2.022, 1.154)], [.012, .014, .014, .012, .012], .014, 5), .6630, .006)
    for q in (.07, .165): bolt(p, (.666, *w.at((q, 0))), (1, 0, 0), .0055)
    p.write('spoiler-race-low', 'spoiler', 'Low race wing with big end plates', [], 'Flat wing on short stands, bolted through the boot lid', facts='spoiler-gtc'); return p
def swan():
    p = Part(); b = Boot(); w = Wing(p, 'carbon', .760, .275, 2.110, 1.268, 9., .118, .070); X = .400; fy = np.linspace(1.965, 2.110, 5); zf = b.z(np.c_[np.full(5, X), fy]) + .003; ty = np.linspace(2.142, 2.268, 7); top = w.over(ty) - .002
    front = spl([(ty[-1], top[-1]), (2.232, top[-1] + .022), (2.160, 1.356), (2.085, 1.352), (2.028, 1.308), (1.998, 1.210), (1.965, zf[0])], 26)[1:-1]; back = spl([(2.110, zf[-1]), (2.080, 1.130), (2.070, 1.210), (2.072, 1.265), (2.092, 1.300), (2.142, top[0])], 18)[1:-1]; O = np.concatenate([np.c_[fy, zf], back, np.c_[ty, top], front])
    slab(p, N_, 'lip', dense(O, .010), X, .009, windows(O, .017, .010, [((1.93, 1.125), (2.15, 1.150)), ((1.93, 1.200), (2.15, 1.225))], .014)[:2]); pad(p, b, 'lip', X, 1.952, 2.123, .027, .006, [(s * .017, y) for s in (1, -1) for y in (1.97, 2.037, 2.105)])
    q = rounded([(X - .020, 2.140), (X + .020, 2.140), (X + .020, 2.272), (X - .020, 2.272)], .006, .02, 4); T = np.c_[q, w.over(q[:, 1]) + .0045]; n = unit(np.array([0, -np.sin(np.radians(12)), np.cos(np.radians(12))])); p.both(N_, 'lip', T, np.tile(n, (len(T), 1)), Delaunay(q + np.random.default_rng(3).normal(0, 1e-8, q.shape)).simplices); V, N, F = gridmesh(np.stack([T, T - [0, 0, .006]], 1), True); N *= np.sign((N * (V - [X, 2.206, 0]) * [1, 1, 0]).sum()); p.both(N_, 'lip', V, N, F)
    for s in (1, -1): [bolt(p, (X + s * .0125, y, w.over(y) + .0045), n, .0050) for y in (2.165, 2.247)]
    e = rounded([(2.080, 1.195), (2.225, 1.195), (2.262, 1.232), (2.418, 1.248), (2.430, 1.372), (2.385, 1.384), (2.092, 1.330)], [.030, .018, .018, .016, .014, .020, .024], .014, 5); cuts = [rounded([(y, 1.300 + k * .008), (y + .040, 1.305 + k * .008), (y + .043, 1.313 + k * .008), (y + .003, 1.308 + k * .008)], .0035, .012, 3) for k, y in enumerate((2.125, 2.180, 2.235))]; slab(p, N_, 'carbon', e, .7625, .005, cuts)
    for q in (.09, .20): bolt(p, (.765, *w.at((q, .002))), (1, 0, 0), .0055)
    p.write('spoiler-swan', 'spoiler', 'Swan neck carbon wing', [], 'Hangs from two curved stands, so the underside stays clean; track use', facts='spoiler-gtc'); return p
# ---------- rear window ----------
def rschnitzer():
    p = Part(); t = Top(['roof__panel', 'rear-window', 'quarter'], ('paint', 'glass', 'trim')); n = 74
    A = [(0, 1.468), (.10, 1.467), (.20, 1.463), (.30, 1.456), (.38, 1.447), (.462, 1.434), (.492, 1.480), (.514, 1.540), (.535, 1.600), (.556, 1.660), (.580, 1.725)]; B = [(0, 1.321), (.11, 1.3165), (.22, 1.311), (.33, 1.302), (.43, 1.2905), (.530, 1.272), (.556, 1.340), (.576, 1.435), (.593, 1.530), (.608, 1.625), (.618, 1.725)]
    E, I, u, L = paths(A, B, n, 11, 5, 2.); k = np.sqrt(1 - (1 - np.clip((L - np.abs(u)) / .22, .0004, 1)) ** 2); I = E + (I - E) * (.35 + .65 * k)[:, None]; W = np.linalg.norm(I - E, axis=1); d = unit(I - E); at = lambda q: E + d * (W * q)[:, None]; m = ss(1.44, 1.53, E[:, 1]); zi, zg = np.maximum(t.z(I, 8), t.z(I - d * -.010, 8) - .003 * (1 - m)), t.z(E, 8); h = (.028 - .012 * m) * k; zt = zg + h; z2 = np.maximum(t.z(at(.55), 8) + .003 * k, (zi + zt) / 2 + .0055 * k)
    Q = [(W, zi - .0015), (W * .985, zi + .0022 * k), (W * .5, z2), (0 * W, zt), (.0012 * k, zt - .0065 * k), (W * .45, t.z(at(.45), 8) - .002)]; S = strip(E, I, np.stack([np.stack(q, 1) for q in Q], 1), [.002, .16, .0022, .002], [1, 2, 4, 5, 4, 2, 1, 2, 3]); put(p, 'roof__spoiler', 'paint', S, at=[S.nu / 2, 6.]); p.write('roof-schnitzer', 'roof', 'AC Schnitzer style roof spoiler', [], 'Shades the rear window and runs down both sides of the glass; glued on', facts='roof-spoiler'); return p
def louvre():
    p = Part(); t = Top(['rear-window', 'roof__panel', 'trunk__lid'], ('glass', 'trim', 'paint')); nd = 'rear-window__louvre'; n = 6; xs = lambda y: np.interp(y, [1.30, 1.40, 1.50, 1.60, 1.70, 1.78], [.528, .553, .573, .591, .606, .610]); bow = lambda x, v: -(.045 + .070 * v) * (np.abs(x) / .55) ** 2.2; y0, y1 = 1.345, 1.850; pitch = (y1 - y0) / n; g = lambda x, y: t.z(np.c_[x, y], 6)
    for i in range(n):
        v = i / n; ya, yb = y0 + i * pitch, y0 + (i + 1.12) * pitch if i < n - 1 else y1 + .012; X = xs((ya + yb) / 2 + bow(.55, v)) - .004; x = np.linspace(-X, X, 24 * D + 1); a, b = ya + bow(x, v), yb + bow(x, v + 1 / n); za, zb = g(x, a) + .010, g(x, b) + (.044 if i < n - 1 else .020)
        S = along(x, lambda x: [(a, za), (b - .008, zb + .0010), (b, zb - .0015), (b - .0015, zb - .012), (b - .005, zb - .011), (a + .003, za - .004)], [.004, .003, .0008, .003], [3, 1, 1, 1, 1, 1, 1, 1, 2]); put(p, nd, 'lip', S, at=[S.nu / 2, 1.])
    y = np.linspace(1.292, 1.768, 24 * D + 1); X = xs(y); z = g(X, y); h = .046 * np.sqrt(1 - (1 - np.clip(np.minimum((y - y[0]) / 2, y[-1] - y) / .06, .0004, 1)) ** 2); Q = np.stack([np.stack(q, 1) for q in ((X + .011, z - .0025), (X + .008, z + h), (X - .010, z + h + .001), (X - .012, z - .004))], 1); q = fillets(Q, [.005, .004], [2, 2, 2, 2, 2]); S = Surface(np.stack([q[..., 0], y[:, None] * np.ones(q.shape[1]), q[..., 1]], -1)); put(p, nd, 'lip', S, at=[S.nu / 2, 5.], mir=True)
    yy = np.linspace(1.352, 1.846, 14); z = g(0 * yy, yy); slab(p, nd, 'lip', np.concatenate([np.c_[yy, z + .002], np.c_[yy, z + np.interp(yy, [1.352, 1.43, 1.76, 1.846], [.012, .046, .046, .020])][::-1]]), 0., .010, mir=False)
    p.write('roof-louvre', 'roof', 'Rear window louvres', [], 'Black slats over the glass, 1980s look; the view to the rear gets worse'); return p
ALL = {'spoiler-m3-gt': m3gt, 'spoiler-gtc': gtc, 'spoiler-race-low': low, 'spoiler-swan': swan, 'spoiler-duck': duck, 'spoiler-schnitzer': schnitzer, 'spoiler-m-perf': mperf, 'roof-schnitzer': rschnitzer, 'roof-louvre': louvre}
if __name__ == '__main__':
    for k in sys.argv[1:] or ALL: ALL[k]()
