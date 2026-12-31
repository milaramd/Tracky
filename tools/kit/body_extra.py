"""roof-spoiler, grille-black, exhaust-twin, hood-vented, mirrors-m3, arches-wide"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; import body_front as BF; from body_boot import along, put, split_edges
even = lambda x, v, n=3: (lambda c: lambda q: sum(c[i] * np.asarray(q, float) ** (2 * i) for i in range(n)))(np.linalg.lstsq(np.stack([np.asarray(x) ** (2 * i) for i in range(n)], 1), np.asarray(v), rcond=None)[0])
def roof():
    p = Part(); rf = Rays(['roof__panel'], ('paint',)); gl = Rays(['rear-window'], ('glass', 'trim')); xs = np.linspace(0, .50, 26); ye = np.interp(xs, [0, .2, .4, .5], [1.300, 1.291, 1.272, 1.259]); ye = even(xs, ye)
    zr = even(xs, rf.hit(np.stack([xs, ye(xs) - .030, 0 * xs + 1.7], 1), [0, 0, -1])[:, 2]); zg = even(xs, gl.hit(np.stack([xs, ye(xs) + .040, 0 * xs + 1.7], 1), [0, 0, -1])[:, 2]); X = .528; t = np.linspace(-1, 1, 72 * D + 1); x = X * np.sign(t) * (1 - (1 - np.abs(t)) ** 1.25); e = np.clip((X - np.abs(x)) / .14, .0005, 1); k = np.sqrt(1 - (1 - e) ** 2.4)
    sec = lambda x: [(ye(x) - .030, zr(x) + .0006), (ye(x) + .012, zr(x) - .0065 + .0035 * k), (ye(x) + .040 + .050 * k, zg(x) + .001 + (zr(x) - .0125 - zg(x)) * k), (ye(x) + .040 + .0485 * k, zg(x) + (zr(x) - .0190 - zg(x)) * k - .0005), (ye(x) + .034, zg(x) - .002)]
    S = along(x, sec, [.12, .0022, .003], [5, 3, 5, 3, 1, 2, 4]); put(p, 'roof__spoiler', 'paint', S); p.write('roof-spoiler', 'roof', 'Spoiler above the rear window', [], 'Glued on'); return p
def grille():
    p = Part()
    for (n, m), (V, F, N) in car().items():
        if n.startswith('grille__kidney'): p.add(n, 'lip' if m == 'chrome' else m, V, N, F)
    p.write('grille-black', 'grille', 'Black kidneys', ['grille'], ''); return p
def exhaust():
    from body_rear import pipe
    p = Part(); q = Part()
    for x in (.4655, .5605): pipe(q, x, 2.085, 2.322, .3155, .0415, dark=.060)
    for (n, m), L in q.m.items():
        for V, N, F, _ in L: w = ss(2.20, 2.30, V[:, 1]); V = V.copy(); V[:, 1] += (V[:, 2] - .3155) * .30 * w; N = N.copy(); N[:, 2] -= .30 * w * N[:, 1]; p.add(n, m, V, unit(N), F)
    p.write('exhaust-twin', 'exhaust', 'Twin sport tips', ['exhaust-rear__tips'], 'For the original or M-Tech style rear bumper', needs=[None, 'rear-m-tech', 'rear-facelift', 'rear-street', 'rear-gt']); return p
def hood():
    p = Part(); H = Rays(['hood__panel'], ('paint',)); V, F, N = car()[('hood__panel', 'paint')]; key = np.concatenate([np.round(V * 1e4), np.round(N * 40)], 1).astype(int); _, i, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); V, N, F = V[i], N[i], inv.ravel()[F]
    vent = rounded([(.185, -1.500), (.386, -1.457), (.410, -1.257), (.205, -1.285)], .030, .010, 6); P = Polygon(vent); shapely.prepare(P); b = P.exterior
    def sd(x, y): q = shapely.points(np.abs(x), y); d = shapely.distance(b, q); return np.where(shapely.contains(P, q), d, -d)
    V, N, F = split_edges(V, N, F, lambda q: np.where((np.abs(sd(q[:, 0], q[:, 1])) < .03) & (q[:, 2] > .80), .014, .09)); top = np.nan_to_num(H.hit(V * [1, 1, 0] + [0, 0, 1.5], [0, 0, -1])[:, 2]); outer = V[:, 2] > top - .012
    d = np.where(outer, sd(V[:, 0], V[:, 1]), -1.) + .003; keep = (d[F] < 0).all(1); cutm = ~keep & (d[F] < 0).any(1); p.add('hood__panel', 'paint', V, N, F[keep])   # hole: triangles are clipped at the outline, the frame covers the cut
    for tri in F[cutm]:
        P3, N3, dd = V[tri], N[tri], d[tri]; o, q = [], []
        for i in range(3):
            j = (i + 1) % 3
            if dd[i] < 0: o.append(P3[i]); q.append(N3[i])
            if dd[i] * dd[j] < 0: w = dd[i] / (dd[i] - dd[j]); o.append(P3[i] + (P3[j] - P3[i]) * w); q.append(N3[i] + (N3[j] - N3[i]) * w)
        p.add('hood__panel', 'paint', o, unit(np.array(q)), [(0, i, i + 1) for i in range(1, len(o) - 1)])
    hz = lambda x, y: H.hit(np.stack(np.broadcast_arrays(x, y, 1.5), -1).reshape(-1, 3), [0, 0, -1])[:, 2]; inn = P.buffer(-.0032); lp = np.array(inn.exterior.coords)[:-1]; g = np.array([(a, c) for a in np.arange(.18, .44, .02) for c in np.arange(-1.52, -1.24, .02) if inn.buffer(-.006).contains(Point(a, c))]); q = np.concatenate([lp, g]); T = Delaunay(q + np.random.default_rng(1).normal(0, 1e-7, q.shape)).simplices; T = T[shapely.contains(inn, shapely.points(q[T].mean(1)))]; p.both('hood__vents-l', 'gap', np.c_[q, hz(q[:, 0], q[:, 1]) - .0235], np.tile([0, 0, 1.], (len(q), 1)), T)
    L = rounded([(.185, -1.500), (.386, -1.457), (.410, -1.257), (.205, -1.285)], .030, .007, 9); cc = L.mean(0); xy = np.stack(np.meshgrid(np.linspace(.15, .46, 16), np.linspace(-1.53, -1.22, 16)), -1).reshape(-1, 2); zz = hz(xy[:, 0], xy[:, 1]); mon = lambda q: np.stack([q[..., 0] ** i * q[..., 1] ** j for i in range(5) for j in range(5 - i)], -1); co = np.linalg.lstsq(mon(xy), zz, rcond=None)[0]; print('   bonnet fit mm', np.abs(mon(xy) @ co - zz).max() * 1e3)
    tn = unit(np.roll(L, -1, 0) - np.roll(L, 1, 0)); nr = np.stack([tn[:, 1], -tn[:, 0]], 1); nr *= np.sign(((L - cc) * nr).sum()); prof = np.stack([np.r_[.0115, .0105, .0080, .0050, .0020, -.0005, -.0025, -.0032, -.0034, -.0034, -.0034], np.r_[-.0012, .0006, .0024, .0035, .0038, .0034, .0018, -.0005, -.0040, -.0140, -.0270]], 1); G = np.stack([np.c_[L + nr * a, mon(L + nr * a) @ co + b] for a, b in prof], 1); Vq, Nq, Fq = gridmesh(G, True); Nq *= np.sign(Nq.reshape(len(L), -1, 3)[:, 4, 2].sum()); p.both('hood__vents-l', 'paint', Vq, Nq, Fq)
    for y0 in np.arange(-1.478, -1.262, .0245):   # louvres, rear edge low: the air leaves to the rear
        s = LineString([(.1, y0 - .0225), (.5, y0 + .0225)]).intersection(P.buffer(-.0030))
        if s.is_empty or s.length < .03: continue
        a, b_ = np.array(s.coords[0]), np.array(s.coords[-1]); c = a + (b_ - a) * np.linspace(0, 1, 13)[:, None]; z = hz(c[:, 0], c[:, 1]) - .001; sec = [(-.0105, .0005), (-.0085, .0022), (.0115, -.0085), (.0110, -.0105), (-.0105, .0005)]; G = np.stack([np.c_[c[:, 0], c[:, 1] + u, z + v] for u, v in sec], 1)
        for k in range(4): E = G[:, [k, k + 1]]; n = unit(np.cross(E[1, 0] - E[0, 0], E[0, 1] - E[0, 0])); ctr = G.mean((0, 1)); n = n * np.sign((E.mean((0, 1)) - ctr) @ n); Q, _, Fk = gridmesh(E); p.both('hood__vents-l', 'trim', Q, np.tile(n, (len(Q), 1)), Fk)
    p.write('hood-vented', 'hood', 'Bonnet with two vents', ['hood__panel'], ''); return p
def mirrors():
    p = Part(); C, W, Ht = np.array([.888, -.404, .990]), .108, .059; nv = 72; t = np.linspace(-np.pi, np.pi, nv, endpoint=False); pw = lambda w, e: np.sign(w) * np.abs(w) ** (2 / e); ca, cz = pw(np.cos(t), 3.4), pw(np.sin(t), 3.0)
    def ring(ins, f, k=1.):
        a = ca * (W - ins) / W * k; z = cz * (Ht - ins) * k; z = z * (1 - .15 * a - .06 * a * a) + .004 * a; D_ = .108 - .034 * a - .012 * a * a; fw = np.where(f > 0, f * D_, f)
        # Fade the shell tilt into the rim so the lower edge doesn't fold over the lip.
        return np.stack([C[0] + a * W, C[1] + .020 * a - fw - .10 * z * ss(0, .45, f), C[2] + z - .10 * np.maximum(fw, 0)], -1)
    ps = np.linspace(np.pi / 2, 0, 20); fr = [ring(0, max(np.sin(q) ** (2 / 2.7), 1e-9), np.cos(q) ** (2 / 2.7) if q < 1.57 else 0.) for q in ps]; lip = [ring(.004 * (1 - np.cos(q)), -.004 * np.sin(q)) for q in np.linspace(0, np.pi, 6)[1:]]; R_ = np.array(fr + lip); V, N, F = gridmesh(R_.transpose(1, 0, 2), True); n3 = N.reshape(nv, -1, 3); sg = np.sign((n3 * (R_.transpose(1, 0, 2) - (C + [0, -.04, 0]))).sum()); N = N * sg; N[0::R_.shape[0]] = unit(np.array([0, -1., -.06])); p.both('mirror-l__housing', 'paint', V, N, F)
    fwd = lambda r, d: r - [0, d, 0]; well = np.array([ring(.008, 0), fwd(ring(.0095, 0), .006), fwd(ring(.0125, 0), .010)]); V, N, F = gridmesh(well.transpose(1, 0, 2), True); N *= np.sign((N * (C - V)).sum()); p.both('mirror-l__housing', 'trim', V, N, F); g = np.array([fwd(ring(.0115, 0, k), .0085 - .0012 * (1 - k * k)) for k in (1, .8, .5, 0.)]); V, N, F = gridmesh(g.transpose(1, 0, 2), True); p.both('mirror-l__glass', 'mirror', V, np.tile(unit(np.array([-.06, 1, 0.])), (len(V), 1)), F)
    arm = [];
    for s in np.linspace(0, 1, 12): e = (1 - s) ** 2; u = np.linspace(-np.pi, np.pi, 26, endpoint=False); arm.append(np.stack([np.full(26, .712 + .106 * s), -.470 - .006 * (1 - s) + (.027 + .012 * e) * pw(np.cos(u), 2.4), 1.0045 + .004 * s - .012 * e + (.0072 + .004 * e) * pw(np.sin(u), 2.2)], -1))
    G = np.array(arm).transpose(1, 0, 2); V, N, F = gridmesh(G, True); N *= np.sign((N * (V - np.repeat(G.mean(0)[None], 26, 0).reshape(-1, 3))).sum()); p.both('mirror-l__arm', 'trim', V, N, F)
    p.write('mirrors-m3', 'mirrors', 'M3 style mirrors', [f'mirror-{s}__{q}' for s in 'lr' for q in ('housing', 'glass')], 'Two arms'); return p
def arches():
    p = Part(); B = Rays(['fender-fl', 'quarter-l', 'bumper-front__cover', 'bumper-rear__cover', 'sill__panel-l'], ('paint',)); smooth = lambda v, k: np.convolve(np.pad(v, k, mode='reflect', reflect_type='odd'), np.hanning(2 * k + 1) / np.hanning(2 * k + 1).sum(), 'valid')
    for yc, a0, a1, fl in ((-1.3625, 3, 193, 'fender-fl__flare'), (1.3625, -11, 176, 'quarter-l__flare')):
        n = 76; a = np.radians(np.linspace(a0, a1, n * D + 1)); c, s = np.cos(a), np.sin(a); pt = lambda r: np.stack([np.full(len(a), 1.3), yc + c * r, .325 + s * r], 1); rs_ = np.arange(.34, .42, .001); X = np.stack([B.hit(pt(r), [-1, 0, 0])[:, 0] for r in rs_], 1); re = rs_[(X > .74).argmax(1)]; re = smooth(re, 24); rho = np.arange(.004, .080, .004); xb = np.stack([B.hit(pt(re + r), [-1, 0, 0])[:, 0] for r in rho], 1)
        for j in range(xb.shape[1]): v = xb[:, j]; k = np.isfinite(v) & (v > .70); xb[:, j] = smooth(np.interp(a, a[k], v[k]), 14)
        at = lambda r: np.array([np.interp(r_, rho, row) for r_, row in zip(np.broadcast_to(r, len(a)), xb)]); e = np.minimum(a - a[0], a[-1] - a) / np.radians(26); k = .30 + .70 * ss(0, 1, e); w = .030 * k; W0 = .058 * (.62 + .38 * ss(0, .8, e)); xe = np.maximum(at(.004), at(.012))
        Q = [(W0, at(W0) - .003), (W0 - .0008, at(W0) + .0045), (W0 * .55, np.maximum(at(W0 * .55) + .006, at(W0) + .0045 + (xe + w - at(W0) - .0045) * .56)), (.004, xe + w), (-.0035, xe + w - .0035), (-.0040, xe - .020)]
        Q = np.stack([np.stack([np.broadcast_to(u, len(a)), v], 1) for u, v in Q], 1); q = fillets(Q, [.0022, .055, .006, .005], [1, 2, 3, 4, 3, 2, 1, 2, 4]); R_ = re[:, None] + q[..., 0]; S = Surface(np.stack([q[..., 1], yc + c[:, None] * R_, .325 + s[:, None] * R_], -1)); put(p, fl, 'paint', S, (1, 0, 0), [S.nu / 2, 8.], mir=True)
        for i in (0, S.nu): L = S.at(np.stack([np.full(S.nv + 1, i), np.arange(S.nv + 1.)], 1)); L = np.concatenate([L, [L[-1] * [0, 1, 1] + [L[0, 0] - .004, 0, 0]]]); nn = unit(S.at([[i, 8.]])[0] - S.at([[abs(i - 2), 8.]])[0]); r2 = unit(np.array([0, c[0 if i == 0 else -1], s[0 if i == 0 else -1]])); uv = np.c_[L @ r2, L[:, 0]]; P = Polygon(uv).buffer(0); T = Delaunay(uv + np.random.default_rng(1).normal(0, 1e-8, uv.shape)).simplices; T = T[shapely.contains(P, shapely.points(uv[T].mean(1)))]; p.both(fl, 'paint', L, np.tile(nn, (len(L), 1)), T)
        for v in np.linspace(5, S.nu - 5, 8): g = np.array([[v, 5.2]]); o, m = S.at(g)[0], S.nrm(g)[0]; p.both(fl, 'steelbolt', *lathe([(.0078, -.002), (.0078, .0012), (.0070, .0024), (.0050, .0036), (.0030, .0042), (.0030, .0042), (.0028, .0022), (0, .0022)], o, m, (0, 1, .1), n=16))
    p.write('arches-wide', 'arches', 'Bolt-on wide arches', [], '+30 mm per side; has to be entered in the papers'); return p
if __name__ == '__main__':
    ALL = {'roof-spoiler': roof, 'grille-black': grille, 'exhaust-twin': exhaust, 'hood-vented': hood, 'mirrors-m3': mirrors, 'arches-wide': arches}
    for k in sys.argv[1:] or ALL: ALL[k]()
