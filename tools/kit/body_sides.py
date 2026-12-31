"""Side skirts, wide arches and wing vents. python3 -P tools/kit/body_sides.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; from body_boot import put, slab, split_edges
from scipy.ndimage import gaussian_filter1d, median_filter
def smooth(v, k): m = int(np.ceil(4 * k)); return gaussian_filter1d(np.pad(np.asarray(v, float), m, mode='reflect', reflect_type='odd'), k)[m:-m]
def filled(t, v): k = np.isfinite(v); return np.interp(t, t[k], v[k])
def flat(p, node, mat, L, nrm, u, v, mir=True):
    """flat cap over the closed loop L; u, v: the two directions of its plane"""
    q = np.stack([L @ np.asarray(u, float), L @ np.asarray(v, float)], 1); P = Polygon(q).buffer(0); T = Delaunay(q + np.random.default_rng(0).normal(0, 1e-8, q.shape)).simplices; T = T[shapely.contains(P, shapely.points(q[T].mean(1)))]; (p.both if mir else p.add)(node, mat, L, np.tile(unit(np.asarray(nrm, float)), (len(L), 1)), T)

# ---------- openings and inserts on a body surface ----------
class Patch:
    """smooth copy of a piece of body: o + a e1 + b e2 + h(a, b) n, a polynomial through rays shot against n = e1 x e2"""
    def __init__(s, rays, o, e1, e2, a, b, deg=6, tol=2.5e-3):
        s.o, s.e = np.array(o, float), np.array([unit(np.array(e1, float)), unit(np.array(e2, float))]); s.n = np.cross(*s.e); s.deg = deg; s.lo, s.hi = np.array([a[0], b[0]], float), np.array([a[1], b[1]], float)
        q = np.stack(np.meshgrid(np.linspace(*a, 34), np.linspace(*b, 34)), -1).reshape(-1, 2); h = (rays.hit(s.o + q @ s.e + s.n * .4, -s.n) - s.o) @ s.n; k = np.isfinite(h) & (np.abs(h) < .12); s.c = np.linalg.lstsq(s.mon(q[k]), h[k], rcond=None)[0]
        e = np.percentile(np.abs(s.mon(q[k]) @ s.c - h[k]), 97); assert e < tol, f'patch is off by {e * 1e3:.1f} mm'
    def mon(s, q): t = (q - s.lo) / (s.hi - s.lo) * 2 - 1; return np.stack([t[..., 0] ** i * t[..., 1] ** j for i in range(s.deg + 1) for j in range(s.deg + 1 - i)], -1)
    def nrm(s, q): d = 1e-4; g = [(s.mon(q + np.eye(2)[k] * d) @ s.c - s.mon(q - np.eye(2)[k] * d) @ s.c) / (2 * d) for k in (0, 1)]; return unit(s.n - g[0][..., None] * s.e[0] - g[1][..., None] * s.e[1])
    def at(s, q, d=0.): q = np.asarray(q, float); return s.o + q @ s.e + (s.mon(q) @ s.c)[..., None] * s.n + s.nrm(q) * np.asarray(d, float)[..., None]
    def flat(s, P): return (P - s.o) @ s.e.T
    def ring(s, p, node, mat, L, prof, add=None):
        """frame round the loop L (a, b); prof = [(outwards, height)...] from the outside in"""
        t = unit(np.roll(L, -1, 0) - np.roll(L, 1, 0)); o = np.stack([t[:, 1], -t[:, 0]], 1) * (1 if Polygon(L).exterior.is_ccw else -1); G = np.stack([s.at(L + o * a, np.full(len(L), h)) for a, h in prof], 1); V, N, F = gridmesh(G, True); N3 = N.reshape(G.shape); w = o @ s.e * .5 + s.nrm(L); N = N * np.sign((N3[:, 1] * w).sum()); (add or p.both)(node, mat, V, N, F)
    def floor(s, p, node, mat, L, depth, add=None):
        P = Polygon(L); x0, y0, x1, y1 = P.bounds; g = np.stack(np.meshgrid(np.arange(x0, x1, .02), np.arange(y0, y1, .02)), -1).reshape(-1, 2); g = g[shapely.contains(P.buffer(-.006), shapely.points(g))]; q = np.concatenate([L, g]); T = Delaunay(q + np.random.default_rng(1).normal(0, 1e-7, q.shape)).simplices; T = T[shapely.contains(P, shapely.points(q[T].mean(1)))]; (add or p.both)(node, mat, s.at(q, np.full(len(q), -depth)), s.nrm(q), T)
    def slat(s, p, node, mat, a, b, across, sec, n=8, add=None):
        """bar from a to b with the flat-sided section sec = [(across, height)...] (closed)"""
        c = np.array(a) + (np.array(b) - np.array(a)) * np.linspace(0, 1, n + 1)[:, None]; G = np.stack([s.at(c + np.array(across) * u, np.full(n + 1, h)) for u, h in [*sec, sec[0]]], 1); m = G[:, :-1].mean((0, 1))
        for k in range(len(sec)): E = G[:, [k, k + 1]]; w = unit(np.cross(E[-1, 0] - E[0, 0], E[0, 1] - E[0, 0])); w = w * np.sign((E.mean((0, 1)) - m) @ w); Q, _, F = gridmesh(E); (add or p.both)(node, mat, Q, np.tile(w, (len(Q), 1)), F)
        for e, w in ((G[0], c[0] - c[-1]), (G[-1], c[-1] - c[0])): (add or p.both)(node, mat, e[:-1], np.tile(unit(w) @ s.e, (len(sec), 1)), [(0, i, i + 1) for i in range(1, len(sec) - 1)])
def merged(node, mat='paint'):
    """the car's mesh with shared corners: V, N, F"""
    V, F, N = car()[(node, mat)]; key = np.concatenate([np.round(V * 1e4), np.round(N * 40)], 1).astype(int); _, i, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); return V[i], N[i], inv.ravel()[F]
def cut(p, node, holes, size=.013):
    """the car's own panel with holes = [(patch, loop, side)]; side -1 mirrors the loop"""
    V, N, F = merged(node)
    def sd(V):
        d = np.full(len(V), -1.)
        for W, L, m in holes: Q = V * [m, 1, 1]; q = W.flat(Q); skin = np.abs((Q - W.at(np.clip(q, W.lo, W.hi))) @ W.n) < .012; P = Polygon(L); g = shapely.points(q); e = shapely.distance(P.exterior, g); d = np.maximum(d, np.where(skin, np.where(shapely.contains(P, g), e, -e), -1.))
        return d
    V, N, F = split_edges(V, N, F, lambda q: np.where(np.abs(sd(q)) < .03, size, .09)); d = sd(V); hole = d[F] > 0; p.add(node, 'paint', V, N, F[~hole.any(1)])
    for t in F[hole.any(1) & ~hole.all(1)]:   # triangles across the outline are clipped, the frame covers the cut
        o, q = [], []
        for i in range(3):
            a, b = t[i], t[(i + 1) % 3]
            if d[a] <= 0: o.append(V[a]); q.append(N[a])
            if (d[a] > 0) != (d[b] > 0): w = d[a] / (d[a] - d[b]); o.append(V[a] + (V[b] - V[a]) * w); q.append(N[a] + (N[b] - N[a]) * w)
        p.add(node, 'paint', o, unit(np.array(q)), [(0, i, i + 1) for i in range(1, len(o) - 1)])
def across(L, q, d):
    """the two ends of the line through q along d inside the loop L"""
    q, d = np.array(q, float), unit(np.array(d, float)); g = LineString([q - d, q + d]).intersection(Polygon(L)); g = max(getattr(g, 'geoms', [g]), key=lambda x: x.length); return (np.array(g.coords[0]), np.array(g.coords[-1])) if not g.is_empty and g.length > .012 else None

# ---------- wing vents ----------
ROLL = [(.0070, -.0008), (.0052, .0002), (.0030, .0006), (.0012, .0002), (0, -.0008), (-.0014, -.0026), (-.0022, -.0056), (-.0024, -.0260)]   # painted edge that rolls into the opening
WINGS = ['fender-fl__panel', 'fender-fr__panel']
def wing(): return Patch(Rays(['fender-fl'], ('paint',)), (.85, -.88, .72), (0, 1, 0), (0, 0, 1), (-.150, .118), (-.092, .095))
def vents_m3():
    p = Part(); W = wing(); f = lambda q: np.array(q) - [-.88, .72]; L = rounded(f([(-.962, .7345), (-.776, .7510), (-.774, .6900), (-.905, .6765)]), [.012, .008, .008, .020], .006, 8); d = unit(np.array([.170, .015])); u = np.array([-d[1], d[0]])
    for n, m in zip(WINGS, (1, -1)): cut(p, n, [(W, L, m)])
    W.ring(p, 'fender-fl__vent', 'paint', L, ROLL); I = np.array(Polygon(L).buffer(-.0024).exterior.coords)[:-1]; W.ring(p, 'fender-fl__vent', 'lip', I, [(.0004, -.0058), (-.0012, -.0050), (-.0024, -.0058), (-.0028, -.0240)]); W.floor(p, 'fender-fl__vent', 'gap', I, .0225)
    for k in range(5):   # five bars, bright on the edge
        e = across(I, f((-.86, .6920 + .0112 * k)), d)
        if e: W.slat(p, 'fender-fl__vent', 'trim', *e, u, [(-.0018, -.0200), (.0018, -.0200), (.0018, -.0048), (-.0018, -.0048)]); W.slat(p, 'fender-fl__vent', 'chrome', *e, u, [(-.0022, -.0050), (.0022, -.0050), (.0019, -.0018), (.0008, -.0008), (-.0008, -.0008), (-.0019, -.0018)])
    p.write('vents-m3', 'vents', 'M3 style wing vents', WINGS, 'The wing has to be cut; the M3 grilles are sold with a frame and a template for normal wings'); return p
def vents_long():
    p = Part(); W = wing(); f = lambda q: np.array(q) - [-.88, .72]; L = rounded(f([(-1.014, .796), (-.898, .6535), (-.775, .6400), (-.775, .6455), (-.874, .6690), (-.984, .8000)]), [.006, .040, .0020, .0020, .026, .006], .006, 9)
    for n, m in zip(WINGS, (1, -1)): cut(p, n, [(W, L, m)], .009)
    W.ring(p, 'fender-fl__vent', 'paint', L, [(a * .8, h) for a, h in ROLL[:-2]] + [(-.0018, -.0045), (-.0019, -.0240)]); I = np.array(Polygon(L).buffer(-.0012).exterior.coords)[:-1]; W.floor(p, 'fender-fl__vent', 'gap', I, .0220)
    c = rounded(f([(-1.006, .7935), (-.8965, .6590), (-.782, .6432)]), .042, .007, 9, closed=False); t = unit(np.gradient(c, axis=0)); u = np.stack([-t[:, 1], t[:, 0]], 1); sec = [(-.0010, -.0190), (-.0010, -.0030), (.0006, -.0010), (.0050, -.0024), (.0058, -.0050), (.0058, -.0190)]; G = np.stack([W.at(c + u * a, np.full(len(c), h)) for a, h in sec], 1); V, N, F = gridmesh(G); N *= np.sign((N.reshape(G.shape)[:, 2] * W.nrm(c)).sum()); p.both('fender-fl__vent', 'chrome', V, N, F)   # bright blade along the front edge
    p.write('vents-long', 'vents', 'Long slit in the wing', WINGS, 'Needs a cut wing or a wing made for it; stays clear of the side indicator'); return p
def vents_gtr():
    p = Part(); W = Patch(Rays(['fender-fl'], ('paint',)), (.757, -1.375, .803), (0, 1, 0), (-.71, 0, .70), (-.215, .205), (-.052, .046), deg=8, tol=4e-3); L = rounded([(-.180, -.032), (.170, -.042), (.170, .019), (-.150, .016)], [.016, .014, .014, .016], .009, 7)
    for n, m in zip(WINGS, (1, -1)): cut(p, n, [(W, L, m)])
    W.ring(p, 'fender-fl__vent', 'lip', L, [(.0135, -.0010), (.0130, .0010), (.0120, .0020), (.0010, .0026), (-.0008, .0020), (-.0014, .0004), (-.0016, -.0240)]); W.floor(p, 'fender-fl__vent', 'gap', L, .0225); inn = Polygon(L).buffer(-.0010)
    for a in np.linspace(-.150, .150, 7):   # the rear edge stands up: the air of the wheel arch leaves to the rear
        e = across(np.array(inn.exterior.coords), (a, 0), (0, 1))
        if e: W.slat(p, 'fender-fl__vent', 'lip', *e, (1, 0), [(-.026, -.0100), (-.024, -.0112), (.0200, .0068), (.0196, .0086), (.0176, .0086)], n=4)
    for q in ((-.150, -.0400), (0, -.0443), (.150, -.0485), (.145, .0259), (0, .0245), (-.128, .0233)): p.both('fender-fl__vent', 'steelbolt', *lathe([(.0036, 0), (.0034, .0012), (.0020, .0020), (0, .0022)], W.at(np.array(q), .0018), W.nrm(np.array(q)), (0, 1, 0), n=10))
    p.write('vents-gtr', 'vents', 'Louvres on top of the wings', WINGS, 'Lets the air out of the wheel arch; the wing has to be cut'); return p

# ---------- wide arches ----------
YC = {'f': -1.3625, 'r': 1.3625}; ZC = .325
class Arch:
    """wheel opening in polar form: angles a (0 = to the rear, 90 = up), radius of the edge re, body x over (angle, distance from the edge)"""
    def __init__(s, w, a0, a1, n):
        s.yc = YC[w]; s.a = a = np.radians(np.linspace(a0, a1, n * D + 1)); s.n = n; B = Rays(['fender-fl', 'bumper-front__cover'] if w == 'f' else ['quarter-l', 'door-rl__panel', 'bumper-rear__cover'], ('paint',)); pt = lambda r: np.stack([np.full(len(a), 1.3), s.yc + np.cos(a) * r, ZC + np.sin(a) * r], 1)
        rs = np.arange(.34, .42, .001); X = np.stack([B.hit(pt(r), [-1, 0, 0])[:, 0] for r in rs], 1); s.re = smooth(rs[(X > .74).argmax(1)], 16); rho = np.arange(.004, .216, .004); xb = np.stack([B.hit(pt(s.re + r), [-1, 0, 0])[:, 0] for r in rho], 1); xb[~(xb > .66)] = np.nan
        for i in range(len(a)): xb[i] = filled(rho, xb[i])
        xb = median_filter(xb, (7, 3), mode='nearest')
        for j in range(len(rho)): xb[:, j] = smooth(xb[:, j], 2.5)
        s.f = RectBivariateSpline(a, rho, xb)
    def x(s, r): return s.f.ev(s.a, np.clip(r - s.re, .004, .212))
    def slope(s, r): return s.f.ev(s.a, np.clip(r - s.re, .004, .212), dy=1)
    def surface(s, q):
        """sections q (n, rows, 2) = (radius, x) round the wheel"""
        s.R = q[..., 0]; S = Surface(np.stack([q[..., 1], s.yc + np.cos(s.a)[:, None] * s.R, ZC + np.sin(s.a)[:, None] * s.R], -1)); S.sg = np.sign(S.nrm(np.stack([np.full(S.nv, S.nu // 2), np.arange(S.nv)], 1))[:, 0].mean()); return S
    def cap(s, p, node, S, i, j0=0., j1=None):
        """closes the end of the section at column i between two rows"""
        j1 = S.nv if j1 is None else j1; j = np.r_[j0, np.arange(np.floor(j0) + 1, np.ceil(j1)), j1]; L = S.at(np.stack([np.full(len(j), float(i)), j], 1)); x0 = min(L[0, 0], L[-1, 0]) - .012; L = np.concatenate([L, [[x0, *L[-1, 1:]], [x0, *L[0, 1:]]]]); a = s.a[int(i * D)]; r = np.array([0, np.cos(a), np.sin(a)]); flat(p, node, 'paint', L, np.array([0, np.sin(a), -np.cos(a)]) * (1 if i == 0 else -1), r, (1, 0, 0))
    def split(s, p, S, line, node, door, gap=.0044):
        """meshes the surface in two pieces along the shut line of the rear door, each with a folded edge"""
        a = s.a; k = (a >= line[0].min()) & (a <= max(line[0].max(), a[-1])); r = np.interp(a, *line); lip = s.R.argmin(1).min() - 2 * D; j = np.array([[np.interp(-(v + g), -R[:lip], S.j[:lip]) if R[0] > v + g else -1 for g in (-gap / 2, gap / 2)] for v, R in zip(r, s.R)]); e = [np.flatnonzero(k & (j[:, c] > .02)) for c in (0, 1)]; c = []
        for w, ix in zip((0, 1), e): assert (np.diff(ix) == 1).all(); ix = ix[::2] if (len(ix) % 2) else np.r_[ix[0], ix[1::2]]; c.append(np.c_[S.i[ix], j[ix, w]])
        q, d = c; q = np.r_[[[q[0, 0] - .05, 0]], q]; d = np.r_[[[d[0, 0] - .05, 0]], d]; nu, nv = S.nu, S.nv; row = lambda j0, j1, i: np.stack([np.full(max(int(abs(j1 - j0)), 1), float(i)), np.linspace(j0, j1, max(int(abs(j1 - j0)), 1) + 1)[1:]], 1)
        dom = np.concatenate([np.stack([np.arange(0, np.floor(q[0, 0])), np.zeros(int(np.floor(q[0, 0])))], 1), q, row(q[-1, 1], nv, nu), np.stack([np.arange(nu - 1., -1, -1), np.full(nu, float(nv))], 1), np.stack([np.zeros(nv - 1), np.arange(nv - 1., 0, -1)], 1)]); V, N, F, _ = trimmed(S, dom, []); p.both(node, 'paint', V, N, F)
        dom = np.concatenate([d, row(d[-1, 1], 0, nu), np.stack([np.arange(nu - 1., np.ceil(d[0, 0]), -1), np.zeros(int(nu - 1 - np.ceil(d[0, 0])))], 1)]); V, N, F, _ = trimmed(S, dom, []); p.both(door, 'paint', V, N, F)
        for nd, C, far in ((node, q, .01), (door, d, -.01)):
            m = len(C) // 2; o = unit(np.array([0, s.yc, ZC]) - S.at(C[m:m + 1])[0]) * np.sign(far); G, N, t = edge(S, C, .0012, .013, 1, closed=False, back=(-1, 0, 0), steps=3)
            if t[m] @ o > 0: G, N, t = edge(S, C, .0012, .013, -1, closed=False, back=(-1, 0, 0), steps=3)
            V, n, F = gridmesh(G); n = n.reshape(G.shape); n *= np.sign((n[:, 0] * N).sum(1).mean()); n[:, 0] = N; p.both(nd, 'paint', V, n.reshape(-1, 3), F)
        s.cap(p, node, S, 0); s.cap(p, node, S, nu, q[-1, 1]); s.cap(p, door, S, nu, 0., d[-1, 1])
def shutline():
    """lower rear edge of the rear door as (angle, radius) round the rear wheel"""
    B = boundary('door-rl__panel').mean(1)[:, 1:]; B = B[(B[:, 0] > .857) & (B[:, 1] < .95)]; d = B - [YC['r'], ZC]; a = np.arctan2(d[:, 1], d[:, 0]); o = np.argsort(a); a, r = a[o], np.hypot(*d[o].T); g = np.linspace(a[0], a[-1], 40); return g, smooth(np.interp(g, a, r), 1)
def shorten(p, node, w, ro):
    """the car's side moulding, ended at the arch"""
    V, F, N = car()[(node, 'trim')]; d = V[:, 1:] - [YC[w], ZC]; a = np.arctan2(d[:, 1], d[:, 0]); r = np.interp(a, *ro) + .003; m = np.hypot(*d.T) < r; V, N = V.copy(), N.copy(); y = YC[w] + np.sign(d[:, 0]) * np.sqrt(np.maximum(r ** 2 - d[:, 1] ** 2, 0)); V[m, 1] = y[m]; N[m] = [0, np.sign(d[m, 0].mean()) * -1, 0]; p.add(node, 'trim', V, N, F)
def arches_bolt():
    p = Part(); w = .056; line = shutline(); out = {'f': [(3, .548), (14, .528), (27, .488), (38, .474), (55, .470), (75, .446), (92, .436), (115, .440), (140, .432), (160, .430), (184, .438)], 'r': [(-6, .435), (12, .440), (28, .430), (42, .430), (60, .455), (85, .478), (105, .492), (125, .505), (150, .520), (165, .528), (173.4, .532)]}
    for c, a0, a1, node in (('f', 3, 184, 'fender-fl__flare'), ('r', -6, 173.4, 'quarter-l__flare')):
        A = Arch(c, a0, a1, 58); a, re = A.a, A.re; t = np.array(out[c]).T; ro = PchipInterpolator(np.radians(t[0]), t[1])(a); e = (a if c == 'r' else -a); e = np.minimum(e - e.min(), 9) / np.radians(40); k = .62 + .38 * ss(0, 1, e); nf = np.sqrt(1 + A.slope(ro - .010) ** 2).clip(1, 2.2); rf = ro - .021; xe = np.maximum(A.x(re + .004), A.x(re + .012)); xl = xe + w * k
        rs = np.maximum(rf - .42 * (xl - A.x(rf)), re + .016); xs = xl - .16 * (rs - re) - .003; Q = np.stack([np.stack([r, x], 1) for r, x in ((ro + .0004, A.x(ro) - .010), (ro, A.x(ro) + .0040 * nf), (rf, A.x(rf) + .0040 * nf), (rs, xs), (re, xl), (re - .0035, xl - .0035), (re - .0040, xe - .020))], 1)
        S = A.surface(fillets(Q, [.0016, .009, .016, .004, .0022], [1, 2, 2, 2, 2, 4, 3, 2, 1, 1, 3]))
        if c == 'f': put(p, node, 'paint', S, (1, 0, 0), [S.nu / 2, 9.], mir=True); A.cap(p, node, S, 0); A.cap(p, node, S, S.nu)
        else: A.split(p, S, line, node, 'door-rl__flare')
        for v in np.linspace(3.5, S.nu - 3.5, 11):
            r = np.interp(v, S.i, np.interp(a, *line)) if c == 'r' else 9; g = np.array([[v, 4.]]); o, m = S.at(g)[0], S.nrm(g)[0]; on_door = c == 'r' and np.interp(v, S.i, a) > line[0][0] and np.hypot(o[1] - A.yc, o[2] - ZC) > r
            p.both('door-rl__flare' if on_door else node, 'steelbolt', *lathe([(.0088, -.001), (.0088, .0010), (.0084, .0014), (.0062, .0015), (.0060, .0036), (.0050, .0046), (.0028, .0046), (.0026, .0026), (0, .0026)], o, m, (0, 1, .1), n=12))
        for n in (('fender-fl__strip', 'fender-fr__strip') if c == 'f' else ('door-rl__strip', 'door-rr__strip')): shorten(p, n, c, (a, ro))
    p.write('arches-bolt', 'arches', 'Pandem style bolt-on arches', ['fender-fl__strip', 'fender-fr__strip', 'door-rl__strip', 'door-rr__strip'], '+55 mm per side, needs wide wheels and an entry in the papers; the rear pair is split so that the doors open'); return p
def arches_gtr():
    # Taper the shoulder below the GTR louvre frame. Keep the 38 mm extension at the wheel opening.
    p = Part(); w = .038; line = shutline(); out = {'f': [(3, .520), (22, .500), (36, .490), (60, .462), (75, .439), (90, .430), (105, .440), (120, .458), (150, .455), (184, .450)], 'r': [(-6, .455), (25, .455), (45, .470), (70, .510), (95, .530), (125, .530), (150, .525), (173.4, .520)]}
    for c, a0, a1, node in (('f', 3, 184, 'fender-fl__flare'), ('r', -6, 173.4, 'quarter-l__flare')):
        A = Arch(c, a0, a1, 60); a, re = A.a, A.re; t = np.array(out[c]).T; ro = PchipInterpolator(np.radians(t[0]), t[1])(a); e = np.minimum(a - a[0], a[-1] - a) / np.radians(55); k = .22 + .78 * ss(0, 1, e); xe = np.maximum(A.x(re + .004), A.x(re + .012)); xl = xe + w * k; L = ro - re; m = np.clip(A.slope(ro), -1.6, .3)
        B = [np.stack([r, x], 1) for r, x in ((ro, A.x(ro) - .0012), (ro - .40 * L, A.x(ro) - .0012 - m * .40 * L), (re + .42 * L, xl - .10 * L), (re, xl))]; t = np.linspace(0, 1, 11 * D + 1)[None, :, None]; b = B[0][:, None] * (1 - t) ** 3 + 3 * B[1][:, None] * t * (1 - t) ** 2 + 3 * B[2][:, None] * t * t * (1 - t) + B[3][:, None] * t ** 3
        for j in range(b.shape[1]):   # never under the body: a soft maximum of both
            v = min(j / (3 * D), 1); under = A.x(b[:, j, 0]) - .0012 + .0030 * v; d = b[:, j, 1] - under; b[:, j, 1] = under + (d + np.sqrt(d * d + (.010 * v) ** 2)) / 2; b[:, j, 1] = smooth(b[:, j, 1], 1 + 8 * v)
        h = np.linspace(0, np.pi / 2, 2 * D + 1)[1:]; arc = np.stack([re[:, None] - .0045 * np.sin(h), xl[:, None] - .0045 * (1 - np.cos(h))], -1); g = np.linspace(0, 1, 3 * D + 1)[1:]; ret = np.stack([re[:, None] - .0045 - 0 * g, (xl - .0045)[:, None] * (1 - g) + (xe - .020)[:, None] * g], -1); S = A.surface(np.concatenate([b, arc, ret], 1))
        if c == 'f': put(p, node, 'paint', S, (1, 0, 0), [S.nu / 2, 8.], mir=True); A.cap(p, node, S, 0); A.cap(p, node, S, S.nu)
        else: A.split(p, S, line, node, 'door-rl__flare')
    p.write('arches-gtr', 'arches', 'M3 GTR style flared arches', [], '+38 mm per side; needs wheels with a low ET and an entry in the papers', facts='arches-bolt'); return p

# ---------- skirts ----------
def sill(y, z=.330): B = Rays(['sill', 'fender-fl', 'quarter-l'], ('paint', 'trim')); x = B.hit(np.stack([0 * y + 1.3, y, 0 * y + z], 1), [-1, 0, 0])[:, 0]; x[~((x > .80) & (x < .87))] = np.nan; return smooth(filled(y, x), 24)
def skirt(p, y, Q, rad, cells, shear, mat='paint', r=.004):
    """sections Q [(x, z)...] from the top edge down and under, along y; shear(t, z) moves a row in y; ends rounded with r and closed"""
    q = fillets(np.stack([np.stack(np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float), y)[:2], 1) for a, b in Q], 1), rad, cells); t = (y - y[0]) / (y[-1] - y[0]); Y = y[:, None] + shear(t[:, None], q[..., 1]); S = Surface(np.stack([q[..., 0], Y, q[..., 1]], -1)); put(p, 'sill__skirt-l', mat, S, (1, 0, 0), [S.nu / 2, S.nv * .5], mir=True)
    for i, m in ((0, -1), (S.nu, 1)):
        c = np.stack([np.full(S.nv + 1, float(i)), np.arange(S.nv + 1.)], 1); G, N, o = edge(S, c, r, r, 1, closed=False)
        if o[:, 1].mean() * m < 0: G, N, o = edge(S, c, r, r, -1, closed=False)
        V, n, F = gridmesh(G[:, :-1]); n = n.reshape(-1, 6, 3); n *= np.sign((n[:, 0] * N).sum(1).mean()); n[:, 0] = N; p.both('sill__skirt-l', mat, V, n.reshape(-1, 3), F); flat(p, 'sill__skirt-l', mat, G[:, -2], (0, m, 0), (1, 0, 0), (0, 0, 1))
    return S
def runs(n, y0=-.984, y1=.990): return np.linspace(y0, y1, n * D + 1)
def skirts_street():
    p = Part(); y = runs(72); t = (y - y[0]) / np.ptp(y); b = sill(y); zt = .335 + .021 * t; zb = .130 - .008 * t; k = ss(.55, 1, t); end = ss(.86, 1, t) ** 1.4
    Q = [(b - .010, zt + .0005), (b + .0035, zt), (b + .030 + .006 * t, zt - .046), (b + .022 + .012 * k + .008 * end, zb + .070 + .004 * k), (b + .028 + .024 * k + .022 * end, zb), (b - .070, zb + .006)]
    skirt(p, y, Q, [.0030, .008, .05 * (1 - k) + .010, .0060], [1, 2, 3, 3, 4, 2, 4, 3, 3], lambda t, z: ss(.80, 1, t) * .040 * ss(.262, .125, z) - ss(.20, 0, t) * .010 * ss(.26, .13, z))
    p.write('skirts-street', 'skirts', 'Deep street skirts', [], 'Glued and screwed over the original sill; about 35 mm less ground clearance'); return p
def skirts_m3():
    p = Part(); y = runs(72); t = (y - y[0]) / np.ptp(y); b = sill(y); zt = .335 + .021 * t; zb = .153 + .008 * t; w = ss(0, .10, t) * (1 - ss(.90, 1, t)); f = 1 - w
    Q = [(b - .010, zt + .0005), (b + .0035, zt), (b + .0050, zt - .010), (b + .0235, zt - .034 + .004 * f), (b + .0215 - .004 * w, zt - .070), (b + .0165 + .004 * f, zb + .020), (b + .0110, zb), (b - .070, zb + .005)]
    skirt(p, y, Q, [.0025, .012, .012, .060, .040, .0070], [1, 1, 1, 2, 2, 3, 2, 3, 2, 2, 1, 3, 3], lambda t, z: ss(.90, 1, t) * .016 * ss(.30, .15, z) - ss(.10, 0, t) * .004 * ss(.30, .15, z))
    p.write('skirts-m3', 'skirts', 'M3 style side skirts', [], 'Sold for the four-door as M3 look in ABS; clips and glue over the original sill'); return p
def skirts_blade():
    p = Part(); y = runs(70, -.960, .985); t = (y - y[0]) / np.ptp(y); U = Rays(['sill', 'fender-fl', 'quarter-l'], ('paint', 'trim')); u = U.hit(np.stack([0 * y + .797, y, 0 * y + .02], 1), [0, 0, 1])[:, 2]; u[~(u < .23)] = np.nan; z = smooth(filled(y, u), 26) - .0065; b = sill(y, .262)
    e0, e1 = np.clip((y - y[0]) / .10, 0, 1), np.clip((y[-1] - y) / .045, 0, 1); xo = b - .006 + (.052 + .018 * t) * np.sqrt(1 - (1 - e0) ** 2.0) - .016 * (1 - np.sqrt(1 - (1 - e1) ** 2)); th = .0055
    Q = [(.765, z), (b - .012, z), (xo - .006, z + .0015), (xo, z + .0068), (xo + .0022, z + .0052), (xo - .001, z - th), (.765, z - th)]
    skirt(p, y, Q, [.02, .010, .0010, .0012, .0035], [2, 1, 3, 2, 1, 1, 1, 1, 2, 2, 3], lambda t, z: 0 * z, 'carbon', .0015)
    at = lambda v, a: float(np.interp(v, y, a)); zr, xr = at(.88, z), at(.88, xo); slab(p, 'sill__skirt-l', 'carbon', rounded([(.775, zr - .002), (.972, zr + .001), (.984, zr + .074), (.900, zr + .066)], [.004, .008, .014, .030], .010, 6), xr - .0035, .0050)
    zf, xf = at(-.80, z), at(-.80, xo); slab(p, 'sill__skirt-l', 'carbon', rounded([(-.880, zf - .002), (-.720, zf - .002), (-.735, zf + .034), (-.800, zf + .030)], [.004, .004, .010, .020], .010, 6), xf - .0045, .0045)
    for v in (-.52, -.06, .40, .70):   # stays between the sill and the blade
        x0, x1, z0 = at(v, b) - .008, at(v, xo) - .012, at(v, z); L = np.array([(x0, z0), (x1, z0), (x1 - .004, z0 + .006), (x0 + .004, z0 + .040), (x0, z0 + .040)])
        for s in (-1, 1): flat(p, 'sill__skirt-l', 'carbon', np.c_[L[:, 0], np.full(5, v + s * .002), L[:, 1]], (0, s, 0), (1, 0, 0), (0, 0, 1))
        for i in range(1, 4): a, c = L[i], L[i + 1]; m = unit(np.array([c[1] - a[1], a[0] - c[0]])) * (1 if i else -1); p.both('sill__skirt-l', 'carbon', [(q[0], v + s * .002, q[1]) for q in (a, c) for s in (-1, 1)], np.tile([m[0], 0, m[1]], (4, 1)), [(0, 1, 3), (0, 3, 2)])
        p.both('sill__skirt-l', 'steelbolt', *lathe([(.0055, 0), (.0055, .0016), (.0040, .0028), (0, .0030)], (x1 - .010, v + .022, at(v, z) + .0002), (0, 0, 1), (0, 1, 0), n=12))
    p.write('skirts-blade', 'skirts', 'Side blades with winglets', [], 'Flat extensions screwed under the original sill'); return p
ALL = {'skirts-street': skirts_street, 'skirts-m3': skirts_m3, 'skirts-blade': skirts_blade, 'arches-bolt': arches_bolt, 'arches-gtr': arches_gtr, 'vents-m3': vents_m3, 'vents-long': vents_long, 'vents-gtr': vents_gtr}
if __name__ == '__main__':
    for k in sys.argv[1:] or ALL: ALL[k]()
