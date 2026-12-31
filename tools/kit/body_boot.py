"""Boot lid parts: spoiler-csl, spoiler-lip, spoiler-gt, roof-spoiler. python3 -P tools/kit/body_boot.py [id ...]"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; import body_front as BF
def split_edges(V, N, F, size):
    """conforming refinement: every edge longer than size(mid) is halved"""
    for _ in range(9):
        e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); u, inv = np.unique(np.sort(e, 1), axis=0, return_inverse=True); inv = inv.ravel().reshape(3, -1).T; mid = (V[u[:, 0]] + V[u[:, 1]]) / 2; L = np.linalg.norm(V[u[:, 0]] - V[u[:, 1]], axis=1); m = L > size(mid)
        if not m.any(): break
        k = np.full(len(u), -1); k[m] = len(V) + np.arange(m.sum()); V = np.concatenate([V, mid[m]]); N = np.concatenate([N, unit(N[u[m, 0]] + N[u[m, 1]])]); q = k[inv]; c = (q >= 0).sum(1); out = [F[c == 0]]
        for f, s in ((F[c == 1], q[c == 1]),):
            r = (s >= 0).argmax(1); i = np.arange(len(f)); a, b, d, h = f[i, r], f[i, (r + 1) % 3], f[i, (r + 2) % 3], s[i, r]; out += [np.stack([a, h, d], 1), np.stack([h, b, d], 1)]
        f, s = F[c == 2], q[c == 2]
        if len(f): r = (s < 0).argmax(1); i = np.arange(len(f)); a, b, d = f[i, r], f[i, (r + 1) % 3], f[i, (r + 2) % 3]; h1, h2 = s[i, (r + 1) % 3], s[i, (r + 2) % 3]; out += [np.stack([h1, d, h2], 1), np.stack([a, b, h1], 1), np.stack([a, h1, h2], 1)]
        f, s = F[c == 3], q[c == 3]; out += [np.stack([f[:, 0], s[:, 0], s[:, 2]], 1), np.stack([s[:, 0], f[:, 1], s[:, 1]], 1), np.stack([s[:, 2], s[:, 1], f[:, 2]], 1), s]; F = np.concatenate(out)
    return V, N, F
def lid_edge():
    """trailing edge of the lid: y(x), z(x) as even polynomials"""
    r = Rays(['trunk__lid', 'quarter'], ('paint',)); x = np.linspace(0, .60, 31); Y = np.linspace(2.10, 2.29, 191); ye, ze = [], []
    for v in x: h = r.hit(np.stack([np.full(len(Y), v), Y, np.full(len(Y), 1.6)], 1), [0, 0, -1]); k = h[:, 2] > .985 if v < .57 else h[:, 2] > .975; ye.append(Y[k].max()); ze.append(np.interp(Y[k].max() - .004, h[k, 1], h[k, 2]))
    A = np.stack([x ** 0, x ** 2, x ** 4, x ** 6], 1); a, b = np.linalg.lstsq(A, np.array(ye), rcond=None)[0], np.linalg.lstsq(A, np.array(ze), rcond=None)[0]; print('lid edge fit mm', np.abs(A @ a - ye).max() * 1e3, np.abs(A @ b - ze).max() * 1e3); f = lambda c: lambda q: sum(c[i] * np.asarray(q, float) ** (2 * i) for i in range(4)); return f(a), f(b), r
def csl():
    p = Part(); ye, ze, _ = lid_edge(); lid = Rays(['trunk__lid'], ('paint',)); V, F, N = car()[('trunk__lid', 'paint')]; k = np.round(V * 1e4).astype(int); key = np.concatenate([k, np.round(N * 40).astype(int)], 1); _, i, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); V, N, F = V[i], N[i], inv.ravel()[F]
    tw = lambda z: np.interp(z, [.69, .72, .96, 1.06], [.445, .462, .578, .615]); up = lambda q: (q[:, 1] > 1.93) & (q[:, 2] > .955) & (q[:, 2] > 1.01 - .18 * (q[:, 1] - 2.26) - .055)
    # Keep the tight 9 mm spacing on the silhouette and spend fewer faces on the broad lid.
    V, N, F = split_edges(V, N, F, lambda q: np.where(up(q), np.where((tw(q[:, 2]) - np.abs(q[:, 0]) < .03) | (q[:, 2] - ze(q[:, 0]) > -.03) & (q[:, 1] - ye(q[:, 0]) > -.03), .009, .027), 9.))
    T_ = np.max([np.nan_to_num(lid.hit(V * [1, 1, 0] + [d, e, 1.6], [0, 0, -1])[:, 2]) for d in (-.006, 0, .006) for e in (-.006, 0)], 0); outer = (V[:, 2] > T_ - .024)
    def disp(q):
        x, y, z = q.T; e, h = ye(x), ze(x); t = np.clip((y - (e - .285)) / .279, 0, 1); f = .30 * t ** 2 + .70 * t ** 3.6; face = np.clip((z - (h - .020)) / .013, 0, 1); d = np.clip((tw(z) - np.abs(x)) / .014, 0, 1); H = .047 * (1 - .20 * (np.abs(x) / .6) ** 3) * (.80 + .20 * np.sqrt(1 - (1 - d) ** 2)); g = H * np.minimum(f, face); return np.stack([0 * g, .26 * g, g], 1)
    m = outer & up(V); D0 = disp(V) * m[:, None]; h = 1e-4; J = np.stack([(disp(V + np.eye(3)[c] * h) - disp(V - np.eye(3)[c] * h)) / (2 * h) for c in range(3)], 2)   # exact normals: inverse transpose of the deformation
    A = np.eye(3) + J * m[:, None, None]; A += np.eye(3) * 1e-6; N2 = unit(np.einsum('nij,ni->nj', np.linalg.inv(A), N)); N2 = np.where(m[:, None], N2, N); W = V + D0; p.add('trunk__lid', 'paint', W, N2, F)
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)   # side walls where the raised edge stands above the wing
    kk = np.round(V * 1e4).astype(np.int64); _, iv = np.unique(kk, axis=0, return_inverse=True); iv = iv.ravel(); u, ix, c = np.unique(np.sort(iv[e], 1), axis=0, return_index=True, return_counts=True); b = e[ix[c == 1]]; b = b[(D0[b, 2].max(1) > 2e-4) & (np.abs(V[b, 0]).min(1) > .5)]
    for i, j in b: s = np.sign(V[i, 0]); lo = lambda n: V[n] - [s * .001, 0, .012]; p.add('trunk__lid', 'paint', [W[i], W[j], lo(j), lo(i)], [(s, 0, 0)] * 4, [(0, 1, 2), (0, 2, 3)])
    p.write('spoiler-csl', 'spoiler', 'Boot lid with raised tail', ['trunk__lid'], 'A complete lid, painted in the car colour'); return p
def along(xs, sec, rad, cells):
    """sections in y-z planes along x: sec(x) -> list of (y, z) arrays"""
    Q = np.stack([np.stack(np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float), xs)[:2], 1) for a, b in sec(xs)], 1); q = fillets(Q, rad, cells); return Surface(np.stack([xs[:, None] * np.ones(q.shape[1]), q[..., 0], q[..., 1]], -1))
def put(p, node, mat, S, out=(0, 0, 1), at=None, mir=False):
    G = np.stack(np.meshgrid(np.arange(S.nu + 1.), np.arange(S.nv + 1.), indexing='ij'), -1); g = np.array([at or [S.nu / 2, S.nv * .3]]); S.sg *= np.sign(S.nrm(g)[0] @ np.array(out)); V, N, F = gridmesh(S.at(G)); (p.both if mir else p.add)(node, mat, V, S.nrm(G.reshape(-1, 2)), F)
def lip():
    p = Part(); ye, ze, r = lid_edge(); X = .586; t = np.linspace(-1, 1, 80 * D + 1); x = X * np.sign(t) * (1 - (1 - np.abs(t)) ** 1.25); e = np.clip((X - np.abs(x)) / .085, .0005, 1); k = np.sqrt(1 - (1 - e) ** 2.0); H = .0265 * k; c = .078 * (.42 + .58 * k); y, z = ye(x), ze(x)
    top = r.hit(np.stack([x, y - c, np.full(len(x), 1.6)], 1), [0, 0, -1])[:, 2]; top = np.convolve(np.pad(top, 12, mode='edge'), np.ones(25) / 25, 'valid')
    sec = lambda x: [(y - c, top - .0006), (y - c * .45, z + .007 * c / .078 + .24 * H), (y + .0065 * k, z + H), (y + .0045 * k, z + H - .0065 * k - .0006), (y - .0025, z - .010 * k - .0045)]
    S = along(x, sec, [.09, .0022, .006], [5, 6, 3, 4, 1, 2, 3]); put(p, 'trunk__spoiler', 'paint', S); p.write('spoiler-lip', 'spoiler', 'Small boot lip', [], 'Glued on'); return p
def foil(c, th, camber, n=26):
    """inverted wing section, chord c: x from the nose, z; closed loop from the tail over the top"""
    s = (1 - np.cos(np.linspace(0, np.pi, n))) / 2; y = 5 * th * (.2969 * np.sqrt(s) - .126 * s - .3516 * s ** 2 + .2843 * s ** 3 - .1015 * s ** 4) + .0045 * s; m, q = camber, .42; zc = -np.where(s < q, m / q ** 2 * (2 * q * s - s * s), m / (1 - q) ** 2 * (1 - 2 * q + 2 * q * s - s * s)); return np.concatenate([np.stack([s, zc + y], 1)[::-1], np.stack([s, zc - y], 1)[1:]]) * c
def slab(p, node, mat, outline, x, th, holes=(), mir=True):
    """flat plate in the y-z plane with softened edges, centred on x"""
    L = np.array(outline); q = np.array(Polygon(L).exterior.coords)[:-1]; q = q if Polygon(q).exterior.is_ccw else q[::-1]; H = [np.array(h) for h in holes]; dirs = lambda a: unit(np.roll(a, -1, 0) - np.roll(a, 1, 0)); nrm = lambda a: np.stack([dirs(a)[:, 1], -dirs(a)[:, 0]], 1); b = .0012; add = p.both if mir else p.add
    allp = [q] + H; big = [q - nrm(q) * b] + [h - nrm(h) * b * (1 if Polygon(h).exterior.is_ccw is False else -1) for h in H]; P = np.concatenate(big); poly = Polygon(big[0], big[1:]); T = Delaunay(P + np.random.default_rng(2).normal(0, 1e-8, P.shape)).simplices; T = T[shapely.contains(poly, shapely.points(P[T].mean(1)))]
    for s in (1, -1): add(node, mat, np.c_[np.full(len(P), x + s * th / 2), P], np.tile([s, 0, 0], (len(P), 1)), T)
    for a, i in zip(allp, big):
        n = nrm(a) * (1 if (a is q) else (1 if Polygon(a).exterior.is_ccw is False else -1)); R = [np.c_[np.full(len(a), x + th / 2), i], np.c_[np.full(len(a), x + th / 2 - b), a], np.c_[np.full(len(a), x - th / 2 + b), a], np.c_[np.full(len(a), x - th / 2), i]]; N3 = np.c_[np.zeros(len(a)), n]
        for u, v, nu, nv in ((0, 1, unit(N3 + [.9, 0, 0]), N3), (1, 2, N3, N3), (2, 3, N3, unit(N3 - [.9, 0, 0]))): m = len(a); I = np.arange(m); J = (I + 1) % m; add(node, mat, np.concatenate([R[u], R[v]]), np.concatenate([nu, nv]), np.concatenate([np.stack([I, J, J + m], 1), np.stack([I, J + m, I + m], 1)]))
def gt():
    p = Part(); ye, ze, r = lid_edge(); W = .735; n = 44; s = np.linspace(-1, 1, n * 1 + 1); x = s * W; c = .262; f = foil(c, .115, .062); a = np.radians(9.); ca, sa = np.cos(a), np.sin(a); y0, z0 = 2.085, 1.268
    twist = np.radians(-3.5) * ss(.36, .66, np.abs(x)); G = []
    for v, tw_ in zip(x, twist): q = f - [.35 * c, 0]; A = a + tw_; Y = q[:, 0] * np.cos(A) - q[:, 1] * np.sin(A); Z = q[:, 0] * np.sin(A) + q[:, 1] * np.cos(A); G.append(np.stack([np.full(len(q), v), y0 + .35 * c + Y, z0 + Z], 1))
    G = np.array(G); V, N, F = gridmesh(G); N = N.reshape(G.shape); mid = G.mean(1, keepdims=True); sg = np.sign((N * (G - mid)).sum()); p.add('trunk__spoiler', 'carbon', V, (N * sg).reshape(-1, 3), F); e = G[:, [0, -1]]; w = np.cross(e[1, 0] - e[0, 0], e[0, 1] - e[0, 0]); w = unit(w) * np.sign(w[1]); p.add('trunk__spoiler', 'carbon', e.reshape(-1, 3), np.tile(w, (2 * len(e), 1)), np.concatenate([np.stack([np.arange(0, 2 * n, 2), np.arange(2, 2 * n + 2, 2), np.arange(3, 2 * n + 3, 2)], 1), np.stack([np.arange(0, 2 * n, 2), np.arange(3, 2 * n + 3, 2), np.arange(1, 2 * n + 1, 2)], 1)]))
    slab(p, 'trunk__spoiler', 'carbon', rounded([(2.062, 1.222), (2.352, 1.232), (2.366, 1.342), (2.330, 1.348), (2.072, 1.298)], [.030, .025, .018, .030, .025], .012, 6), W + .002, .006)
    # stands: bent plates from the lid up under the wing
    hz = lambda X, Y: r.hit(np.stack([np.full(len(Y), X), Y, np.full(len(Y), 1.6)], 1), [0, 0, -1])[:, 2]; X = .385; Yb = np.linspace(2.035, 2.205, 12); zb = hz(X, Yb) + .0062
    under = lambda Y: np.interp(Y, *(lambda g: (g[:, 1], g[:, 2]))(G[n // 2 + int(round(X / W * n / 2))][len(f) // 2:])) ; Yt = np.linspace(2.120, 2.245, 10); up = np.stack([Yt[::-1], under(Yt[::-1]) + .003], 1); foot = np.stack([Yb, zb], 1)
    rear = spl([(2.205, zb[-1]), (2.190, zb[-1] + .055), (2.208, 1.180), (2.245, up[0, 1])], 16)[1:-1]; frontc = spl([(2.120, up[-1, 1]), (2.098, 1.185), (2.062, 1.110), (2.035, zb[0])], 16)[1:-1]
    hole_ = rounded([(2.098, 1.095), (2.160, 1.088), (2.170, 1.165), (2.150, 1.185), (2.135, 1.180)], [.012, .012, .015, .012, .010], .010, 5); slab(p, 'trunk__spoiler', 'lip', np.concatenate([foot, rear, up, frontc]), X, .0065, [hole_])
    for i in range(1): # feet
        q = rounded([(X - .026, 2.022), (X + .026, 2.022), (X + .026, 2.218), (X - .026, 2.218)], .012, .016, 5); zf = np.array([hz(a_, np.array([b_]))[0] for a_, b_ in q]); T = np.c_[q, zf + .0055]; B = np.c_[q, zf - .001]; fill2(p, 'trunk__spoiler', 'lip', T); W2 = np.stack([T, B], 1); V, _, F = gridmesh(W2, True); c0 = q.mean(0); nn = unit(np.c_[(q - c0) * [3.8, 1], np.zeros(len(q))]); p.both('trunk__spoiler', 'lip', V, np.repeat(nn, 2, 0), F)
        for dx in (-.0165, .0165):
            for yy in (2.045, 2.120, 2.195): p.both('trunk__spoiler', 'steelbolt', *lathe([(.0062, -.002), (.0062, .0025), (.0058, .0040), (.0045, .0050), (0, .0053)], (X + dx, yy, hz(X + dx, np.array([yy]))[0] + .0055), (0, .19, 1), (0, 1, 0), n=14))
    p.write('spoiler-gt', 'spoiler', 'GT wing on stands', [], 'Drilled into the boot lid'); return p
def fill2(p, node, mat, L):
    q = L[:, :2]; T = Delaunay(q + np.random.default_rng(3).normal(0, 1e-8, q.shape)).simplices; p.both(node, mat, L, np.tile(unit(np.array([0, .19, 1.])), (len(L), 1)), T)
def spl(pts, n): p_ = np.array(pts, float); t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p_, axis=0), axis=1))]; return CubicSpline(t, p_)(np.linspace(0, t[-1], n))
if __name__ == '__main__':
    ALL = {'spoiler-csl': csl, 'spoiler-lip': lip, 'spoiler-gt': gt}
    for k in sys.argv[1:] or ALL: ALL[k]()
