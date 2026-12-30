"""Bonnets, kidneys and mirrors. python3 -P tools/kit/body_tops.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_sides import *
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
def pieces(node, mat='trim'):
    """the loose pieces of a mesh of the car: [(V, N, F)]"""
    V, F, N = car()[(node, mat)]; _, iv = np.unique(np.round(V, 4), axis=0, return_inverse=True); f = iv.ravel()[F]; _, l = connected_components(coo_matrix((np.ones(2 * len(f)), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), shape=(iv.max() + 1,) * 2), directed=False); l = l[iv.ravel()]
    return [(V[l == c], N[l == c], (np.cumsum(l == c) - 1)[F[l[F[:, 0]] == c]]) for c in np.unique(l)]
# ---------- bonnets ----------
def tube(p, node, mat, c, r, up=(0, 0, 1), n=8, mir=True):
    """round wire along the points c"""
    c = np.array(c, float); t = unit(np.gradient(c, axis=0)); a = unit(np.cross(t, np.array(up, float))); b = np.cross(a, t); w = np.linspace(0, 2 * np.pi, n, endpoint=False); G = np.stack([c + r * (np.cos(v) * a + np.sin(v) * b) for v in w]); V, N, F = gridmesh(G, True); N *= np.sign((N * (V - np.tile(c, (n, 1)))).sum()); (p.both if mir else p.add)(node, mat, V, N, F)
def crease(y): return .372 + .150 * (np.asarray(y, float) + 1.75)   # the line in the bonnet that runs back from the headlamp
def louvres(p, node, W, L, pitch, add, mat='lip', n=8, y=None):
    """slats across the opening, rear edge high: the air leaves to the rear"""
    I = np.array(Polygon(L).buffer(-.0010).exterior.coords); lo, hi = I[:, 1].min(), I[:, 1].max(); k = int(round((hi - lo) / pitch))
    for v in lo + (np.arange(k) + .55) * (hi - lo) / k:
        e = [across(I, (I[:, 0].mean(), np.clip(v + u * pitch, lo + .002, hi - .002)), (1, 0)) for u in (-.45, 0, .42)]
        if any(q is None for q in e): continue
        a, b = max(min(q[0][0], q[1][0]) for q in e), min(max(q[0][0], q[1][0]) for q in e); W.slat(p, node, mat, (a, v), (b, v), (0, 1), [(-.45 * pitch, -max(.0150, .42 * pitch)), (-.41 * pitch, -max(.0168, .45 * pitch)), (.42 * pitch, .0022), (.41 * pitch, .0044), (.33 * pitch, .0040)], n=n, add=add)
def hood_gtr():
    p = Part(); H = Rays(['hood__panel'], ('paint',)); W = Patch(H, (0, -1.585, .87), (1, 0, 0), (0, 1, 0), (-.28, .28), (-.15, .15)); L = rounded([(-.196, -.112), (.196, -.112), (.226, .100), (-.226, .100)], [.022, .022, .030, .030], .010, 7); f = lambda pts, o: np.array(pts) - o; g = .011
    oi, oo = np.array([.330, -1.56]), np.array([.500, -1.55]); Wi = Patch(H, (*oi, .86), (1, 0, 0), (0, 1, 0), (-.070, .055), (-.17, .15)); Wo = Patch(H, (*oo, .84), (1, 0, 0), (0, 1, 0), (-.075, .115), (-.155, .15), tol=4e-3)
    A = rounded(f([(crease(-1.665) - g, -1.665), (.283, -1.695), (.290, -1.520), (.345, -1.432), (crease(-1.432) - g, -1.432)], oi), [.010, .014, .090, .050, .010], .009, 8); B = rounded(f([(crease(-1.660) + g, -1.660), (.470, -1.628), (.560, -1.535), (.578, -1.432), (crease(-1.432) + g, -1.432)], oo), [.010, .060, .070, .022, .010], .009, 8)
    cut(p, 'hood__panel', [(W, L, 1), *[(w, l, m) for w, l in ((Wi, A), (Wo, B)) for m in (1, -1)]], .018)
    for w, l, add, nd, pitch in ((W, L, p.add, 'hood__exit', .0450), (Wi, A, p.both, 'hood__vents-l', .0265), (Wo, B, p.both, 'hood__vents-l', .0265)): w.ring(p, nd, 'paint', l, ROLL[:-1], add); I = np.array(Polygon(l).buffer(-.0022).exterior.coords)[:-1]; w.ring(p, nd, 'lip', I, [(.0004, -.0046), (-.0012, -.0040), (-.0020, -.0052), (-.0022, -.0245)], add); w.floor(p, nd, 'gap', I, .0240, add); louvres(p, nd, w, I, pitch, add, n=12 if w is W else 5)
    p.write('hood-gtr', 'hood', 'M3 GTR style bonnet', ['hood__panel'], 'Air exits in the middle and on both sides; sold in GRP and carbon, bonnet pins recommended'); return p
def bend(V, N, h):
    """raises the points by h(x, y), with exact normals"""
    d = 1e-4; g = [(h(V[:, 0] + d * (k == 0), V[:, 1] + d * (k == 1)) - h(V[:, 0] - d * (k == 0), V[:, 1] - d * (k == 1))) / (2 * d) for k in (0, 1)]; return V + np.c_[0 * V[:, :2], h(V[:, 0], V[:, 1])], unit(N - N[:, 2:] * np.c_[g[0], g[1], 0 * g[0]])
def hood_m3():
    p = Part(); half = lambda y: .176 + .125 * ss(-1.98, -1.10, y)
    def dome(x, y): e = half(y) - np.abs(x); return .0185 * ss(-.022, .026, e) * (1 - .10 * (x / .3) ** 2) * ss(-1.985, -1.60, y) * (1 - ss(-1.31, -1.055, y))
    V, N, F = merged('hood__panel'); V, N, F = split_edges(V, N, F, lambda q: np.where((np.abs(half(q[:, 1]) - np.abs(q[:, 0])) < .045) & (q[:, 1] > -2.0) & (q[:, 1] < -1.03), .016, .06)); p.add('hood__panel', 'paint', *bend(V, N, dome), F)
    for m in ('trim', 'trim-matte'): V, F, N = car()[('hood__washer-jets', m)]; p.add('hood__washer-jets', 'trim', *bend(V, N, dome), F)
    p.write('hood-m3', 'hood', 'M3 style bonnet with power dome', ['hood__panel', 'hood__washer-jets'], 'The original M3 bonnet is aluminium and listed for two-door cars; check the fit on a four-door'); return p
def hood_carbon():
    p = Part(); H = Rays(['hood__panel'], ('paint',))
    for n in ('hood__panel', 'hood__badge-seat'): V, F, N = car()[(n, 'paint')]; p.add(n, 'carbon', V, N, F)
    W = Patch(H, (.345, -1.79, .81), (1, 0, 0), (0, 1, 0), (-.045, .035), (-.05, .05), deg=4); o, m = W.at(np.zeros(2)), W.nrm(np.zeros(2)); a = unit(np.cross([0, 1., 0], m)); b = np.cross(m, a)
    p.both('hood__pins-l', 'chrome', *lathe([(.0230, -.0006), (.0230, .0010), (.0222, .0018), (.0085, .0018), (.0075, .0010), (.0060, .0010)], o, m, (0, 1, 0), n=28)); p.both('hood__pins-l', 'steelbolt', *lathe([(.0060, 0), (.0060, .0008), (.0048, .0012), (.0048, .0175), (.0042, .0190), (0, .0195)], o, m, (0, 1, 0), n=16))
    t = np.linspace(0, 1, 9); wire = np.concatenate([np.c_[-.020 + .034 * t, 0 * t], [(.0175, .0010)], np.c_[.0190 + .0062 * np.sin(np.pi * t), .0062 - .0062 * np.cos(np.pi * t)], np.c_[.016 - .034 * t, .0085 - .0022 * np.sin(np.pi * t) ** 2]]); tube(p, 'hood__pins-l', 'chrome', o + m * .0105 + wire[:, :1] * unit(a + b) + wire[:, 1:] * unit(b - a), .0012, m)   # spring clip through the pin
    p.write('hood-carbon', 'hood', 'Carbon bonnet with pins', ['hood__panel', 'hood__badge-seat'], 'Original shape; sellers recommend the pins with every light bonnet'); return p

# ---------- kidneys ----------
def kidneys(p, frame, slats):
    """the car's kidneys with another frame material; slats(node, bars) adds the bars, given from the right of the car to the left"""
    for n in ('grille__kidney-l', 'grille__kidney-r'):
        for m in ('chrome', 'gap'): V, F, N = car()[(n, m)]; p.add(n, frame if m == 'chrome' else m, V, N, F)
        slats(n, sorted(pieces(n), key=lambda b: b[0][:, 0].mean()))
def grille_m():
    p = Part(); kidneys(p, 'gloss', lambda n, B: [p.add(n, {3: 'm-blue', 4: 'm-navy', 5: 'red'}.get(k + (n[-1] == 'r') * -1, 'gloss'), *b) for k, b in enumerate(B)]); p.write('grille-m-colours', 'grille', 'Black kidneys with M colours', ['grille'], 'Three coloured bars in each kidney; the four-door before 09/2001 has its own size'); return p
def grille_dual():
    p = Part()
    def pairs(n, B):
        X = np.array([b[0][:, 0].mean() for b in B]); z = np.array([(b[0][:, 2].min(), b[0][:, 2].max()) for b in B])
        for x in np.linspace(X[0], X[-1], 7):
            k = np.abs(X - x).argmin(); V, N, F = B[k]; a, b = (np.interp(x, X, z[:, c]) for c in (0, 1)); V = V.copy(); V[:, 2] = a + (V[:, 2] - z[k, 0]) * (b - a) / np.ptp(z[k])
            for s in (-1, 1): q = V.copy(); q[:, 0] = x + s * .0040 + (V[:, 0] - X[k]) * .62; p.add(n, 'gloss', q, unit(N * [1 / .62, 1, 1]), F)
    kidneys(p, 'gloss', pairs); p.write('grille-dual', 'grille', 'Gloss black kidneys, double bars', ['grille'], 'M Performance look; buy the ones for the four-door before 09/2001'); return p
def grille_paint():
    p = Part(); kidneys(p, 'paint', lambda n, B: [p.add(n, 'trim', *b) for b in B]); p.write('grille-paint', 'grille', 'Kidneys in car colour', ['grille'], 'Frames painted, black bars'); return p

# ---------- mirrors ----------
def mirrors_dtm():
    p = Part(); C, W, Ht, Dp = np.array([.884, -.452, 1.022]), .092, .047, .105; nv = 56; t = np.linspace(-np.pi, np.pi, nv, endpoint=False); pw = lambda w, e: np.sign(w) * np.abs(w) ** (2 / e); ca, cz = pw(np.cos(t), 2.7), pw(np.sin(t), 2.5)
    def ring(ins, f, k=1.): a = ca * (W - ins) / W * k; z = cz * (Ht - ins) * k * (1 - .20 * a - .10 * a * a); d = Dp * (1 - .28 * a - .22 * a * a); fw = np.where(f > 0, f * d, f); return np.stack([C[0] + a * W - .10 * np.maximum(fw, 0), C[1] + .030 * a - fw, C[2] + z + .010 * a - .06 * np.maximum(fw, 0)], -1)
    R_ = np.array([ring(0, max(np.sin(q) ** .80, 1e-9), np.cos(q) ** .80 if q < 1.57 else 0.) for q in np.linspace(np.pi / 2, 0, 16)] + [ring(.003 * (1 - np.cos(q)), -.003 * np.sin(q)) for q in np.linspace(0, np.pi, 5)[1:]]); V, N, F = gridmesh(R_.transpose(1, 0, 2), True); N *= np.sign((N * (V - (C - [0, .03, 0]))).sum()); N[0::len(R_)] = unit(R_[0].mean(0) - C); p.both('mirror-l__housing', 'carbon', V, N, F)
    well = np.array([ring(.006, 0), ring(.0072, 0) - [0, .006, 0], ring(.0090, 0) - [0, .009, 0]]); V, N, F = gridmesh(well.transpose(1, 0, 2), True); N *= np.sign((N * (C - V)).sum()); p.both('mirror-l__housing', 'trim', V, N, F); g = np.array([ring(.0085, 0, k) - [0, .0080, 0] for k in (1, .7, .35, 0.)]); V, N, F = gridmesh(g.transpose(1, 0, 2), True); p.both('mirror-l__glass', 'mirror', V, np.tile(unit(np.array([-.06, 1, 0.])), (len(V), 1)), F)
    p.both('mirror-l__foot', 'trim', *max(pieces('mirror-l__foot'), key=lambda b: b[0][:, 2].max()))   # the triangle stays, the thick arm goes
    for y0, y1, z0, z1 in ((-.528, -.512, .972, 1.014), (-.500, -.506, .950, .988)):   # two flat blades
        s = np.linspace(0, 1, 10)[:, None]; c = np.array([.735, y0, z0]) * (1 - s) + np.array([.850, y1, z1]) * s + [0, 0, .010] * np.sin(np.pi * s); u = np.linspace(-np.pi, np.pi, 18, endpoint=False); e = np.stack([0 * u, .0230 * np.cos(u) * (1 + .15 * np.sin(u)), .0052 * np.sin(u)], 1); G = c[None] + e[:, None]; V, N, F = gridmesh(G, True); N *= np.sign((N * (V - np.tile(c, (18, 1)))).sum()); p.both('mirror-l__arm', 'carbon', V, N, F)
    p.write('mirrors-csl', 'mirrors', 'DTM style race mirrors', [f'mirror-{s}__{q}' for s in 'lr' for q in ('housing', 'glass', 'foot')], 'Small carbon housings on two blades, set by hand: no electric adjustment or heating'); return p
def mirrors_red():
    p = Part()
    for s in 'lr': V, F, N = car()[(f'mirror-{s}__housing', 'paint')]; p.add(f'mirror-{s}__housing', 'red', V, N, F); V, F, N = car()[(f'mirror-{s}__housing', 'trim')]; p.add(f'mirror-{s}__housing', 'trim', V, N, F)
    p.write('mirrors-red', 'mirrors', 'Red mirror caps', [f'mirror-{s}__housing' for s in 'lr'], 'The original caps, painted or wrapped'); return p
ALL = {'hood-gtr': hood_gtr, 'hood-m3': hood_m3, 'hood-carbon': hood_carbon, 'grille-m-colours': grille_m, 'grille-dual': grille_dual, 'grille-paint': grille_paint, 'mirrors-csl': mirrors_dtm, 'mirrors-red': mirrors_red}
if __name__ == '__main__':
    for k in sys.argv[1:] or ALL: ALL[k]()
