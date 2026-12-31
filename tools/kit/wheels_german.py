"""German and Italian classics people fit to the E46: mesh wheels, split rims, deep dishes. Counts and proportions are measured from photos of the real wheels.   python3 -P tools/kit/wheels_german.py [id-prefix ...]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wheels import *
RIM = 'wheel__rim'

# ---------- shared by these wheels ----------
def centre(M, z, wins, pts, rm, t=24, hub=74, r_in=34.2, pockets=(), seat=None, bowl=0, **kw):
    """the face up to radius rm. seat: angle of the first wheel bolt, None when a cover hides them; bowl: depth of a round well for the hub. Returns the front profile and x of its back at the edge"""
    fr = Prof(pts); bk = back_of(z, fr, t, hub); xs = z.et + 13; st = seats(xs, a0=seat) if seat is not None else []
    if bowl:
        h = float(fr(r_in)); low = Prof([(0, h - bowl), (90, h - bowl)]); face(M, RIM, 'rim', [], low, bk, r_in, 76, pockets=st, back_side=False, edge=2, crown=0, cw=5, n_in=40, n_out=60, tol=.3); lathe(M, RIM, 'rim', fillet([(76, h - bowl), (77, h, 1.5), (80, h)], 1.5, .6), 60); fr0, r_in, st = h - bowl, 80, []; lathe(M, RIM, 'rim', [(38, fr0 - 9), (38, fr0)], 40)
    face(M, RIM, 'rim', wins, fr, bk, r_in, rm, pockets=st + list(pockets), **kw)
    if not bowl: lathe(M, RIM, 'rim', [(r_in, float(fr(r_in)) - 12), (r_in, float(fr(r_in)))], 48)
    lathe(M, RIM, 'rim', [(BORE, z.et), (BORE, z.et + 12)], 36)
    if seat is not None: bolts(M, xs, seat)
    return fr, float(bk(np.array([rm - 1.]))[0])
def bed(M, z, lip, xb, r_from, xw, mat='lip', n=64):
    """rim bed for deep lips: lip = visible profile up to the flange, xw = where the drop centre starts, so that it stays behind the lip"""
    S, F, W, X = z.S, z.F, z.W, z.X; xw = min(xw, W - 34, xb - 10); xr = xb + 4; x1 = xw; r0 = r_from - 1.5; well = S - 21.5
    lathe(M, RIM, mat, fillet(lip + [(F - 4.2, X - 1, 3.5), (F, X - 1.2, 2.6), (F + .1, W + 1, 0), (S + 4.5, W - .5, 0), (S + .3, W - 5)], 1.5, 1.), n)
    lathe(M, RIM, 'rim', [(S + .3, W - 5), (S, xw + 13), (S - 17, xw), (S - 17, xw - 34), (S - 1, xw - 50), (S, 5 - W), (S + 4.5, .5 - W), (F, -W - 1), (F, 1.2 - X), (F - 4, 1 - X)], 36)
    lathe(M, RIM, 'rim', fillet([(F - 4, 1 - X), (S + 3, 4 - X, 5), (S - 6, 14 - X, 8), (S - 8.5, x1 - 50, 10), (well, x1 - 36, 10), (well, x1, 10), (r0, xr, 4), (r0 + 6, xr + 3)], 2, .9), 42)
def flange(z, rm, xf, wide=15, wall=9, step=12):
    """lip of a three-piece wheel: a flat ring in front of the disc, a wall, a second step, then the barrel out to the edge"""
    r = rm + wide; e = z.S - step; return [(rm + .5, xf - 8), (rm + .5, xf, 1), (r, xf, 3.5), (r + 2.5, xf + wall, 3.5), (e, xf + wall + 2.5, 6), (e + 2.5, z.X - 12, 7), (z.F - 10, z.X - 7.5, 4)]
def studs(M, r, x, n, s=1., mat='chrome', a0=UP):
    """assembly bolts: washer and round head"""
    for k in range(n): lathe(M, RIM, mat, np.array([(.01, 5.6), (3.5, 4.8), (3.8, 1.7), (5.5, 1.4), (5.9, 0)]) * s + [0, x], 6, r * ang(a0 + k * TAU / n), k)
def pad(M, poly, base, top, e=3., mat='rim', tol=.25, grid=12., arcs=(0, 30, 60, 90), holes=()):
    """a raised solid: poly = outline, base = profile it stands on, top = profile or relief of its surface, e = radius of the edge, holes = [(centre, radius)]"""
    p, n = resample(poly, tol, 24.); m = len(p); i = np.arange(m); P, N = [np.c_[p, base.at(p) - 1.5]], [np.c_[n, np.zeros(m)]]
    for a in np.radians(arcs): q = p - n * e * (1 - math.cos(a)); P.append(np.c_[q, top.at(q) - e * (1 - math.sin(a))]); N.append(unit(np.c_[n * math.cos(a) - top.grad(q) * math.sin(a), np.full(m, math.sin(a))]))
    M.add(RIM, mat, np.concatenate(P), np.concatenate(N), np.concatenate([strip(i + k * m, i + k * m + m) for k in range(len(arcs))])); L = [P[-1][:, :2]] + [c + r * np.c_[np.cos(b), np.sin(b)] for c, r in holes for b in [np.arange(20) * TAU / 20]]
    g = Polygon(L[0], L[1:]).buffer(0); shapely.prepare(g); b = g.bounds; o = np.cumsum([0] + [len(l) for l in L]); s = np.array([(x, y) for x in np.arange(b[0], b[2], grid) for y in np.arange(b[1], b[3], grid)]).reshape(-1, 2); k = shapely.points(s); s = s[shapely.contains(g, k) & (shapely.distance(g.boundary, k) > grid * .45)]
    V, T, _ = cdt(np.r_[np.concatenate(L), s], [np.arange(o[k], o[k + 1]) for k in range(len(L))], lambda c: shapely.contains(g, shapely.points(c))); M.add(RIM, mat, np.c_[V, top.at(V)], unit(np.c_[-top.grad(V), np.ones(len(V))]), T)
def nut(M, x, r, R, q, h=15., mat='machined', mid='trim'):
    """big hexagonal centre nut on a round collar (r), R = corner radius, q = radius of the plain cap in it"""
    cap_lathe(M, mat, fillet([(r, x - 5), (r, x + 1.5, 1.2), (R + .5, x + 4, 1.5), (.85 * R, x + 4.4)], 1, .9), 32); a = np.arange(6) * TAU / 6 + UP; k = np.arange(6); t = x + h
    for j in range(6):
        d = ang(a[j] + TAU / 12); A, B = R * ang(a[j]), R * ang(a[j] + TAU / 6); c = .945; s = unit(np.array([*d, .75]))
        M.add('wheel__cap', mat, [[*A, x + 2], [*B, x + 2], [*B, t - 2.2], [*A, t - 2.2]], [[*d, 0]] * 4, [(0, 1, 2), (0, 2, 3)]); M.add('wheel__cap', mat, [[*A, t - 2.2], [*B, t - 2.2], [*(B * c), t], [*(A * c), t]], [s] * 4, [(0, 1, 2), (0, 2, 3)])
    H = .945 * R * np.c_[np.cos(a), np.sin(a)]; m = 36; b = np.arange(m) * TAU / m; I = q * np.c_[np.cos(b), np.sin(b)]; V, T, _ = cdt(np.r_[H, I], [k, np.arange(6, 6 + m)], lambda c: np.hypot(*c.T) > q * .985); M.add('wheel__cap', mat, np.c_[V, np.full(len(V), t)], [[0, 0, 1]] * len(V), T)
    cap_lathe(M, mat, [(q, t), (q - .5, t - 1.6)], m); w = np.linspace(q - .5, .01, 5); cap_lathe(M, mid, np.c_[w, t - 1.6 + 2.4 * (1 - (w / q) ** 2)], m)
def rib(pts, w, n, a0=UP):
    """one rib of a lattice, pts = [(r, phase in steps of the pattern)], smooth, and its mirror image, n times round"""
    r = np.array(pts, float); q = np.linspace(r[0, 0], r[-1, 0], 10) if len(r) > 2 else r[:, 0]; c = (PchipInterpolator(*r.T)(q) if len(r) > 2 else r[:, 1]) * TAU / n
    return [LineString(np.c_[q * np.cos(a0 + k * TAU / n + s * c), q * np.sin(a0 + k * TAU / n + s * c)]).buffer(w / 2, cap_style='flat', join_style='round') for k in range(n) for s in (1, -1)]
def cells(r0, r1, ribs, rc): return polys(rounded(disc(r1).difference(disc(r0)).difference(unary_union(ribs)), rc))
def soft(ws, rf, rc, big):
    """windows whose bend at the fork of the spokes (radius rf) and inner end get a wide radius, the corners at the rim a small one"""
    return [w for g in ws for w in polys(rounded(g, big).union(rounded(g, rc).difference(disc(rf))) if far(g) < rf + 14 else g)]
def far(g): return math.hypot(*g.centroid.coords[0])

# ---------- the wheels ----------
def bbs_rs(M, z):
    """waffle centre with two rings of blind pockets, a flower of petals, crossing spokes, hex nut"""
    n = 16; rm = z.S - 48; r1 = rm - 5; h = z.et + 36; xf = z.et + 33; q = (r1 - 90) / 77; rf = 90 + 31 * q
    ribs = rib([(46, .5), (63, .5)], 5.2, n) + rib([(62, .5), (76, 0)], 5.2, n) + rib([(75, 0), (104, .5)], 6., n) + rib([(98, .5), (rf + 2, .5)], 9.2, n)
    ribs += rib([(rf, .5), (r1 + 8, 0)], 6.8, n); g = cells(51, r1, ribs, 2.2); blind = [c for c in g if far(c) < 95]; wins = [c for c in g if far(c) > 95]; assert len(blind) == len(wins) == 2 * n, (len(blind), len(wins))
    pts = [(0, h), (86, h), (rf, h - 1.5), (rm, xf - 2)]; p0 = Prof(pts); fl = lambda p: p0.at(p) - 4.6
    fr, xb = centre(M, z, wins, pts, rm, t=20, r_in=50, pockets=[(c, fl, 1.6) for c in blind], arcs=(0, 38, 90), edge=3.2, crown=0, full=True, cw=5, tol=.42, mx=70, grid=16, n_in=40, n_out=64)
    nut(M, h, 51, 45, 36, 17); bed(M, z, flange(z, rm, xf), xb, rm - 2, xf - 7); studs(M, rm + 8, xf, 2 * n); valve(M, z.S - 21, xf + 9, UP + TAU / 4 / n, .1)
    a = np.arange(361) * TAU / 360; c = 92 * np.c_[np.cos(a), np.sin(a)]; free = shapely.distance(unary_union(g).boundary, shapely.points(c)) > 1.3; hole = shapely.contains(unary_union(wins), shapely.points(c)); low = shapely.contains(unary_union(blind), shapely.points(c))   # joint of the cover plate
    for i in np.nonzero(free[:-1] & free[1:] & ~hole[:-1] & ~hole[1:] & (low[:-1] == low[1:]))[0]: x = float(fr(92)) + (.2 if not low[i] else -4.4); s = 92.5 / 91.5; M.add(RIM, 'trim', [[*c[i], x], [*c[i + 1], x], [*(c[i + 1] * s), x], [*(c[i] * s), x]], [[0, 0, 1]] * 4, [(0, 1, 2), (0, 2, 3)])
def bbs_lm(M, z):
    """ten Y-spokes, hub in a round bowl, twenty bolts on the edge of the disc, one per spoke end"""
    n = 10; rd = z.S - 27; r1 = rd - 21; h = z.et + 33; xd = z.et + 37; k = r1 - 78; rf = 78 + .36 * k
    sp = fan(n, lambda a: spoke([(66, 0, 38), (84, 0, 29), (.5 * (84 + rf), 0, 23), (rf + 4, 0, 19)], a), UP + TAU / 20) + rib([(rf - 14, .025), (rf + 4, .055), (rf + .45 * k, .175), (r1 + 6, .25)], 10., n, UP + TAU / 20)
    fr, xb = centre(M, z, soft(windows(83, r1, sp, 3), .5 * (rf + r1), 3, 10), [(0, h), (80, h), (rf, h + 1), (r1, xd), (rd, xd)], rd, t=25, r_in=38, bowl=7, seat=UP, arcs=(0, 38, 90), edge=2.8, crown=.7, cw=7, tol=.26, mx=60, grid=14)
    x0 = float(fr(rd)); lathe(M, RIM, 'rim', fillet([(rd, x0), (rd + 1.8, x0 - 1.8), (rd + 1.8, x0 - 6)]), 80); st = x0 - 4.5
    bed(M, z, [(rd - 3, st), (z.S - 11, st + 2, 7), (z.S - 6, z.X - 15, 8), (z.F - 10, z.X - 8, 5)], xb, rd - 4, st - 8); studs(M, rd - 9.5, x0, 2 * n, 1., a0=UP + TAU / 40); cap(M, h - 5, 37.8, 'dome', 'rim', 'trim'); valve(M, z.S - 19, st - 1, UP, .1)
def bbs_rc(M, z):
    """twenty petals: curved crossing spokes that run out over the lip, no bolts to be seen"""
    n = 20; rd = z.S + 2; r1 = rd - 7; h = z.et + 34; x = z.X - 9; rf = 128; u = np.linspace(0, 1, 10)
    ribs = fan(n, lambda a: spoke([(84, 0, 22), (100, 0, 9.5), (114, 0, 7.2), (rf + 3, 0, 8)], a), UP + TAU / 40) + rib([(rf + (r1 + 7 - rf) * q, .5 - .5 * q ** 1.55) for q in u], 5.6, n)
    pits = [(disc(4.6, 78 * ang(UP + (k + .5) * TAU / n)), h - 3.5, 1.2) for k in range(n)]
    fr, xb = centre(M, z, cells(92, r1, ribs, 2.2), [(0, h), (88, h), (rf, h + 4), (r1 - 22, x - 5), (r1, x), (rd, x + 1)], rd, t=20, r_in=52, pockets=pits, arcs=(0, 38, 90), edge=3, crown=0, full=True, cw=5, tol=.32, mx=60, grid=14, n_in=40)
    bed(M, z, [(rd, float(fr(rd)) - 3), (rd + 1, float(fr(rd)) + .8, .8), (z.F - 9, z.X - 5, 5)], xb, rd - 6, z.W - 32)
    L = lambda m, q: cap_lathe(M, m, fillet(q, 1, .8), 40); L('rim', [(52, h - 6), (51.6, h + 4, 2), (44, h + 6, 3), (41, h + 13, 3), (33, h + 15, 2), (31.5, h + 12.5)]); q = np.linspace(31.5, .01, 5); cap_lathe(M, 'rim-dark', np.c_[q, h + 12.5 + 2.4 * (1 - (q / 31.5) ** 2)], 40); valve(M, z.rw - 9, xb - 6, UP)
def bbs_chr(M, z):
    """seven Y-spokes in one piece with a steel ring on the edge"""
    n = 7; r1 = z.rw + 3; h = z.et + 32; x = z.X - 7; k = r1 - 84; rf = 84 + .33 * k; w = 1 + .1 * (z.inch - 18)
    sp = fan(n, lambda a: spoke([(60, 0, 74), (88, 0, 50), (.5 * (88 + rf), 0, 32 * w), (rf, 0, 27 * w), (rf + 12, 0, 20)], a), UP + TAU / 14)
    sp += rib([(rf - 18, .022), (rf + 4, .055), (rf + .45 * k, .17), (r1 + 8, .245)], 11 * w, n, UP + TAU / 14)
    pits = [(disc(7.5, 60 * ang(UP + (j + .5) * TAU / 5)), h - 12, 1.5) for j in range(5)]
    one(M, z, soft(windows(86, r1, sp, 5), .5 * (rf + r1), 5, 16), [(0, h - 2), (74, h - 2), (92, h - 1.5), (R(z, .5), h + .32 * (x - h)), (R(z, .85), x - 5), (z.rw + 6, x)], arcs=(0, 38, 90), t=30, edge=2.4, crown=2.6, cw=11, pockets=pits, capx=h - 1, r_out=z.rw + 7, tol=.26, mx=60, grid=14, n_out=64, valve_at=UP)
    F, X = z.F, z.X; lathe(M, RIM, 'machined', fillet([(F - 10.5, X - 6), (F - 9.4, X - .2, 1.2), (F + .2, X, 1.2), (F + .7, X - 4)], 1, .9), 80)
def schnitzer(M, z):
    """five pillow-shaped spokes, wheel bolts between them"""
    rm = z.S - 44; r1 = rm - 6; h = z.et + 29; xf = z.et + 32; k = z.k; w = 80 + 4 * (z.inch - 17); pts = [(0, h), (92, h), (r1, xf - 2), (rm, xf - 2)]
    sp = fan(5, lambda a: spoke([(60, 0, w + 6), (rm, 0, w - 2)], a)); fr, xb = centre(M, z, windows(93, r1, sp, 6), pts, rm, t=30, seat=UP + TAU / 10, edge=2.6, crown=0, cw=9, tol=.25, mx=30, grid=12)
    q = Prof([(0, h + 7), (92, h + 9), (.5 * (92 + r1), h + 14), (r1 + 3, xf + 8)])
    for k in range(5): a = UP + k * TAU / 5; pad(M, rounded(Polygon(rot([(82, -32), (r1 + 3, 12 - w / 2), (r1 + 3, w / 2 - 12), (82, 32)], a)).intersection(unary_union([disc(32, (82 + 32) * ang(a)), Polygon(rot([(110, -40), (rm, -40), (rm, 40), (110, 40)], a))])), 9), fr, Relief(q, lambda p, d=ang(a + UP): -4 * (p @ d / 31) ** 2), e=8, arcs=(0, 22, 45, 68, 90), grid=10)
    bed(M, z, flange(z, rm, xf, wall=11), xb, rm - 2, xf - 7); studs(M, rm + 8, xf, 30); cap(M, h + 1.5, 33.8, 'dome', 'rim', 'machined'); valve(M, z.S - 20, xf + 11, UP + TAU / 60, .1)
def oz_futura(M, z):
    """five broad flat spokes, a big round cover with a black ring, 35 bolts"""
    rm = z.S - 45; r1 = rm - 5; h = z.et + 34; xf = z.et + 32
    sp = fan(5, lambda a: spoke([(60, 0, 74), (88, 0, 66), (r1 + 5, 0, 52 + 4 * z.k)], a)); fr, xb = centre(M, z, soft(windows(88, r1, sp, 11), 118, 11, 17), [(0, h), (84, h), (.5 * (84 + r1), h + 1.5), (r1, xf - 2), (rm, xf - 2)], rm, t=30, r_in=75, edge=4.5, crown=.7, cw=12, tol=.2, n_in=60)
    L = lambda m, p: cap_lathe(M, m, fillet(p, 1, .8), 48); L('rim', [(74.4, h - 4), (74.2, h + 1.4, 1.2), (70, h + 1.7), (47, h + 2.4), (44, h + 2.5)]); L('trim', [(44, h + 1), (43.6, h + 4, 1), (29, h + 4.4, .8), (28.6, h + 3)]); q = np.linspace(28.6, .01, 4); cap_lathe(M, 'rim', np.c_[q, h + 3.4 + 2.2 * (1 - (q / 28.6) ** 2)], 48)
    for k in range(5): cap_lathe(M, 'chrome', np.array([(2.7, 0), (2.4, 1.1), (1.1, 1.1), (.9, .4), (.01, .4)]) + [0, h + 4.1], 8, 36.4 * ang(UP + (k + .5) * TAU / 5))
    bed(M, z, flange(z, rm, xf, wall=12, step=11), xb, rm - 2, xf - 7); studs(M, rm + 8, xf, 35); valve(M, z.S - 19.5, xf + 12, UP, .1)
def hartge(M, z):
    """eleven tapered blades from a big flat cap"""
    n = 11; r1 = z.rw + 1; h = z.et + 34; x = z.X - 11; sp = fan(n, lambda a: spoke([(70, 0, 44), (84, 0, 35), (R(z, .22), 0, 26.5), (R(z, .6), 0, 17.5), (R(z, .92), 0, 12.5), (r1 + 6, 0, 15)], a))
    fr, xb = centre(M, z, windows(83, r1, sp, 4.5), [(0, h), (80, h), (R(z, .3), h + .22 * (x - h)), (R(z, .85), x - 2), (z.rw + 4, x)], z.rw + 4, t=36, r_in=70, edge=2.6, crown=4.2, cw=13, draft=4)
    ring_n(M, z, fr, z.rw + 4, xb, None, 'rim'); valve(M, z.rw - 6, xb - 9, UP + TAU / 22)
    cap_lathe(M, 'rim', fillet([(73.5, h - 3), (73.2, h + 5, 2.4), (66, h + 6.6, 5), (61, h + 6.8), (18, h + 7.6), (15, h + 7.7), (14.5, h + 9.6, .8), (12.5, h + 9.8, .6), (12, h + 8.8)], 1, .8), 64); cap_lathe(M, 'rim-dark', [(12, h + 8.8), (7, h + 9.7), (.01, h + 10)], 24)
def hamann(M, z):
    """five flat bars that end square on the wall of a deep one-piece dish"""
    r1 = z.S - 27; rd = z.S - 12; h = z.et + 31; low = h - 4; xs = z.et + 13; w = 29 + z.k; re = rd + 4; star = rounded(unary_union([disc(80)] + fan(5, lambda a: Polygon(rot([(40, -w - 2), (re, -w), (re, w), (40, w + 2)], a)))), 2, 4); top = Prof([(0, h), (84, h), (re, h + 6)])
    c5 = [PCD * ang(UP + k * TAU / 5) for k in range(5)]; pit = [55 * ang(UP + (k + .5) * TAU / 5) for k in range(5)]; pad(M, star, Prof([(0, h - 32), (r1 - 4, h - 28), (r1 + 6, low - 3), (300, low - 3)]), top, e=2.6, holes=[(c, 13.4) for c in c5] + [(c, 5.2) for c in pit] + [((0, 0), 34.2)], tol=.2, grid=13)
    for c in c5: lathe(M, RIM, 'rim', fillet([(12.4, xs), (12.6, h - 1.4), (13.4, h)], 0), 20, c)
    for c in pit: lathe(M, RIM, 'rim-dark', [(.01, h - 14), (5.2, h - 14), (5.2, h)], 10, c)
    bolts(M, xs); lathe(M, RIM, 'rim', [(BORE, z.et), (BORE, z.et + 12)], 36); bed(M, z, [(r1, low - 26), (r1, low - 1, 2), (rd - 2, low + 1.5, 7), (rd + 5, low + 14, 9), (z.S - 3, z.X - 15, 9), (z.F - 10, z.X - 7, 5)], low - 26, r1, low - 8, 'rim'); cap(M, h + 1.5, 33.8, 'dome', 'rim', 'rim'); valve(M, r1 + 7, low, UP + TAU / 10, .2)
def borbet(M, z):
    """flat five-pointed star deep in a smooth dish, cover plate with a big hexagon"""
    rd = z.S - 10; r1 = rd - 4; h = z.et + 32; tip = 28.; q = []
    for k in range(5): a = UP + k * TAU / 5; q += [*rot([(r1 + 8, -tip), (r1 + 8, tip)], a), 106 * ang(a + TAU / 10)]
    fr, xb = centre(M, z, [w for w in polys(rounded(disc(r1).difference(Polygon(q)), 3.5))], [(0, h), (100, h), (rd, h - 1)], rd, t=34, r_in=78, edge=3, crown=0, cw=10, tol=.25, mx=30, n_in=60)
    # Recessed seat under the cover closes the 1 mm seam above the back of the hub.
    lathe(M, RIM, 'rim', [(76.8, h - 4), (78.2, h - 4)], 60)
    cap_lathe(M, 'rim', fillet([(77, h - 4), (76.6, h + 1, 1.2), (72, h + 1.2), (44, h + 1.7)], 1, .8), 60); nut(M, h + 1.5, 47, 43, 28, 26, 'rim'); cap_lathe(M, 'steelbolt', [(4.4, h + 1.4), (4.1, h + 2.8), (2, h + 2.8), (1.8, h + 1.8), (.01, h + 1.8)], 10, 61 * ang(-UP))
    bed(M, z, [(rd, float(fr(rd))), (z.S - 3, z.X - 16, 10), (z.F - 10, z.X - 7, 5)], xb, rd - 3, h - 8, 'rim'); valve(M, z.S - 17, h, -UP + TAU / 10 * .8, .3)

S = {   # size: (width, et, tyre[, rear (width, et, tyre)])
 'bbs-rs': (bbs_rs, 'BBS RS style', ['gold', 'silver', 'white', 'black', 'graphite', 'chrome'], {17: (8.5, 40, '225/45 R17', (9.5, 38, '245/40 R17')), 18: (8.5, 38, '225/40 R18', (9.5, 35, '255/35 R18'))}, 'Three pieces: the lips can be changed for deeper ones.'),
 'bbs-lm': (bbs_lm, 'BBS LM style', ['silver', 'gold', 'black', 'graphite', 'white', 'bronze'], {18: (8.5, 38, '225/40 R18', (9.5, 35, '255/35 R18')), 19: (8.5, 35, '225/35 R19', (9.5, 35, '255/30 R19'))}, 'Two pieces, forged.'),
 'bbs-rc': (bbs_rc, 'BMW style 5 (BBS RC)', ['silver', 'graphite', 'black', 'gold', 'white'], {17: (7.5, 41, '225/45 R17')}, 'Also made for the E39, with another offset and a bigger bore: check both before you buy.'),
 'bbs-chr': (bbs_chr, 'BBS CH-R style', ['black', 'silver', 'graphite', 'white', 'gold'], {18: (8, 40, '225/40 R18'), 19: (8.5, 35, '225/35 R19', (9.5, 35, '255/30 R19'))}, 'The steel ring on the edge can be replaced after a kerb.'),
 'schnitzer': (schnitzer, 'AC Schnitzer Type 1 style', ['silver', 'graphite', 'black', 'white', 'gold'], {17: (8.5, 40, '225/45 R17', (9.5, 38, '245/40 R17')), 18: (8.5, 38, '225/40 R18', (9.5, 35, '255/35 R18'))}, 'Racing version in three pieces.'),
 'oz-futura': (oz_futura, 'OZ Futura style', ['silver', 'white', 'gold', 'black', 'graphite'], {17: (8.5, 40, '225/45 R17', (9.5, 38, '245/40 R17')), 18: (8.5, 38, '225/40 R18', (9.5, 35, '255/35 R18'))}, 'Three pieces with 35 bolts; the cover hides the wheel bolts.'),
 'hartge': (hartge, 'Hartge Classic style', ['silver', 'graphite', 'black', 'white'], {18: (8.5, 45, '225/40 R18')}, 'The flat cap hides the wheel bolts.'),
 'hamann': (hamann, 'Hamann HM2 style', ['silver', 'black', 'graphite', 'chrome', 'white'], {18: (8.5, 43, '225/40 R18', (9.5, 38, '255/35 R18'))}, 'A heavy wheel, made for the look.'),
 'borbet-a': (borbet, 'Borbet A style', ['silver', 'white', 'black', 'gold', 'graphite'], {17: (8.5, 40, '225/45 R17', (9.5, 38, '245/40 R17'))}, 'One piece with a very deep dish.'),
}
LIP = {'bbs-rs', 'bbs-lm', 'bbs-rc', 'schnitzer', 'oz-futura'}
KINDS = {'bbs-rs': ['mesh', 'split'], 'bbs-lm': ['mesh', 'split'], 'bbs-rc': ['mesh', 'split'], 'bbs-chr': ['mesh', 'spoke'], 'schnitzer': ['spoke', 'split'], 'oz-futura': ['spoke', 'split'], 'hartge': ['multi']}
ROLL = 'Wide at the rear: the arches need rolling, and camber.'
TIGHT = {(f, 18): ROLL for f in ('bbs-rs', 'bbs-lm', 'schnitzer', 'oz-futura', 'hamann')} | {(f, 19): 'Very tight: ride height and camber decide if it rubs.' for f in ('bbs-lm', 'bbs-chr')}
if __name__ == '__main__': build(S, sys.argv[1:], LIP, KINDS, TIGHT)
