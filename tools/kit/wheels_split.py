"""Japanese and American show wheels in two and three pieces: deep polished lips, exposed assembly bolts.   python3 -P tools/kit/wheels_split.py [id-prefix ...]
Drawn after product photos: Work Meister S1 3P, VS-XX, VS-KF and Equip 03, SSR Professor SP5, Leon Hardiritt Bugel, Weds Kranze LXZ, CCW Classic, Rotiform BLQ."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from wheels import *
from scipy.ndimage import distance_transform_edt
RIM = 'wheel__rim'; T5 = TAU / 5
def rib(M, a, r0, r1, x0, x1, w=1.7, h=2.6):
    """small raised ridge along a radius"""
    d = ang(a); n = np.array([-d[1], d[0]]); b = np.linspace(0, math.pi, 5); r = [r0, r0 + 3, r1 - 6, r1]; P = [[*(d * q + n * w * math.cos(t)), x0 + (x1 - x0) * (q - r0) / (r1 - r0) + (h * math.sin(t) if 0 < i < 3 else 0) - .2] for i, q in enumerate(r) for t in b]
    N = [[*(n * math.cos(t)), math.sin(t) + .01] for _ in r for t in b]; M.add(RIM, 'rim', P, N, [f for i in range(3) for j in range(4) for f in ((i * 5 + j, i * 5 + j + 1, i * 5 + j + 6), (i * 5 + j, i * 5 + j + 6, i * 5 + j + 5))])
def even(n, a0=UP): return [a0 + (k + .5) * TAU / n for k in range(n)]
def groups(mid, n, step): return [a + (i - (n - 1) / 2) * step for a in mid for i in range(n)]     # n bolts around every angle in mid
def studs(M, r, x, at, R=5., H=4.4, mat='chrome', hole=True, n=6):
    """assembly bolts: washer, round head, socket"""
    q = [(.01, x + H - 1.6), (R * .36, x + H), (R * .62, x + H), (R * .72, x + H * .36)] if hole else [(.01, x + H), (R * .7, x + H - .5)]
    for a in at: lathe(M, RIM, mat, q + [(R, x + H * .26), (R + .3, x - .5)], n, r * ang(a))
def rim(M, z, q, xb, rb, mat='lip', n=60):
    """outer lip (q: its outline from the disc outwards), bed under the tyre with the well behind the disc, barrel up to the back of the disc (radius rb, height xb)"""
    S, F, W, X = z.S, z.F, z.W, z.X; w = xb - 8
    lathe(M, RIM, mat, fillet(q + [(F - 4.2, X - 1, 3.5), (F, X - 1.2, 2.6), (F + .1, W + 1, 0), (S + 4.5, W - .5, 0), (S + .3, W - 5)]), n)
    lathe(M, RIM, mat, np.array([(S + .3, W - 5), (S, W - 18), (S, w + 10), (S - 17, w - 4), (S - 17, w - 34), (S - 1, w - 50), (S, 5 - W), (S + 4.5, .5 - W), (F, -W - 1), (F, 1.2 - X), (F - 4, 1 - X)]), 36)
    lathe(M, RIM, mat, fillet([(F - 4, 1 - X), (S + 3, 4 - X, 5), (S - 6, 14 - X, 8), (S - 8.5, w - 56, 10), (S - 21.5, w - 40, 10), (S - 21.5, w - 8, 10), (rb - 1, xb + 3, 4), (rb + 5, xb + 6)], 2, .75), 48)
def flat_ring(M, r0, r1, x, t): lathe(M, RIM, 'rim', fillet([(r0, x - t), (r0, x, 1.3), (r1, x)]), 64)
class Sunk:
    """lowers the thin outer edge of the disc between the spokes by d, so that only the spokes reach the lip"""
    def __init__(s, wins, ro, d):
        a = np.arange(3600) * TAU / 3600; c = (ro - 2.7) * np.c_[np.cos(a), np.sin(a)]; k = shapely.contains(unary_union(wins), shapely.points(c)); e = distance_transform_edt(np.tile(k, 3))[3600:7200] * ro * TAU / 3600; s.m = ss(0, 1.6, e); s.ro, s.d = ro, d
    def __call__(s, p): return -s.d * ss(s.ro - 2.6, s.ro - 1.7, np.hypot(*p.T)) * np.interp(np.arctan2(p[:, 1], p[:, 0]) % TAU, np.arange(3601) * TAU / 3600, np.r_[s.m, s.m[0]])
def centre(M, z, wins, pts, ro, a0=UP, t=28, xs=13, capr=34.2, relief=None, pockets=(), sig=2.5, edge_ring=True, bowl=None, **kw):
    """the bolted-in disc: spokes, seats, bore, outer edge. bowl: height of a sunk hub inside radius 85. returns its profile and the height of its back at the edge"""
    fr = Prof(pts, sig); f = Relief(fr, relief) if relief else fr; bk = back_of(z, fr, t)
    st = seats(z.et + xs, a0=a0) + list(pockets); x = float(fr(capr)) if bowl is None else bowl; e = float(fr(ro))
    if bowl is None: face(M, RIM, 'rim', wins, f, bk, capr, ro, pockets=st, **kw)
    else:
        face(M, RIM, 'rim', [], Prof([(0, x), (90, x)]), bk, capr, 74.8, pockets=st, edge=1.2, crown=0, cw=4, back_side=False, n_out=60, arcs=(0, 45, 90))
        face(M, RIM, 'rim', wins, f, bk, 86, ro, n_in=60, **kw); y, g = float(fr(86)), float(fr(87) - fr(86)); lathe(M, RIM, 'rim', fillet([(74.8, x), (76.5, x, 2), (81, y - 5 * g, 3), (86, y)], 2, .8), 48)
    lathe(M, RIM, 'rim', [(capr, x - 14), (capr, x)], 48); lathe(M, RIM, 'rim', [(BORE, z.et), (BORE, z.et + 12)], 48); bolts(M, z.et + xs, a0)
    if edge_ring: lathe(M, RIM, 'rim', [(ro, e), (ro + 1.5, e - 1.5), (ro + 1.5, e - 9)], 60)
    return fr, float(bk(np.array([ro - 12.]))[0])
def wide(z, ro, sp, r0, rc): return [p for q in windows(r0, ro + 25, sp, rc) for p in polys(q.intersection(disc(ro - 1.6)))]     # windows that run out under the lip, sharp corners there
D = lambda z, ro, q: 78 + q * (ro - 78)     # radius at a share of the spoke length

# 1  five thick spokes, polished flange with a full ring of bolts, stepped lip
def meister(M, z):
    S, X, e = z.S, z.X, z.et; ri = S - 45; x = e + 27; R_ = lambda q: D(z, ri, q); k = (ri - 78) / 105
    sp = fan(5, lambda a: spoke([(50, 0, 84), (R_(.06), 0, 66), (R_(.40), 0, 59 + 3 * k), (R_(.75), 0, 65 + 5 * k), (ri + 4, 0, 82 + 7 * k)], a))
    fr, xb = centre(M, z, windows(91, ri - 6, sp, 13), [(0, e + 33), (90, e + 33), (R_(.3), e + 34.5), (R_(.62), x + 7.5), (R_(.86), x + 3), (ri - 4, x - 2.5), (ri + 3, x - 3)], ri + 3, sig=1.8, bowl=e + 19, t=30, edge=5.5, crown=4, cw=26, edge_ring=False)
    ro = S - 23; rim(M, z, [(ri + 1, x - 8), (ri, x - 5, .8), (ri, x, 1.2), (ro, x, 5), (ro + 2, X - 31, 3.5), (S - 8.5, X - 27, 5), (S - 6, X - 9, 5)], xb, ri - 6)
    studs(M, (ri + ro) / 2 - .5, x, even(40), 5, 4.8, hole=False); cap(M, e + 16, 33.8, 'dome', 'rim-dark', 'trim'); valve(M, S - 15, X - 32, UP + math.pi, .5)
# 2  ten forked spokes on a broad ring with forty black bolts
def vsxx(M, z):
    S, X, e = z.S, z.X, z.et; ro = S - 16; x = e + 29; ri = ro - 20; R_ = lambda q: D(z, ri, q); sp = []
    for k in range(10):
        a = UP + k * TAU / 10
        for s in (1, -1): sp.append(spoke([(64, s * 5, 17), (R_(.16), s * 5.5, 12.5), (R_(.42), s * 10, 10.5), (R_(.7), s * 19, 9), (ri + 6, s * (ri + 6) * math.sin(TAU / 40), 10.5)], a))
    fr, xb = centre(M, z, [rounded(q, 9.5) if q.area > 3000 else q for q in windows(90, ri, sp, 4.2)], [(0, e + 33), (88, e + 33), (R_(.3), e + 34), (R_(.75), x + 4), (ri - 3, x + 1), (ri + 5, x), (ro, x)], ro, sig=1.6, bowl=e + 20, t=28, edge=2.4, crown=2.6, cw=8, tol=.45, mx=48, grid=18, arcs=(0, 42, 90), pockets=[(disc(3.6, PCD * ang(UP + (k + .5) * T5)), e + 10, .8) for k in range(5)])
    rim(M, z, [(ro - 2, x - 7), (ro + 3, x - 7, 1.5), (ro + 4.5, X - 27, 9), (S - 4.5, X - 14, 9)], xb, ri)
    studs(M, (ri + ro) / 2 + 1, x, even(40), 5.4, 3.6, 'trim', False); cap(M, e + 25, 33.8, 'dome', 'rim', 'trim'); valve(M, S - 13, x, UP + math.pi, .3)
# 3  ten slim straight spokes that widen where they step over the ring
def professor(M, z):
    S, X, e = z.S, z.X, z.et; ro = S - 17; x = e + 25; ri = ro - 17; R_ = lambda q: D(z, ro, q); k = z.k
    sp = fan(10, lambda a: spoke([(66, 0, 42), (R_(.08), 0, 25), (R_(.28), 0, 15.5), (R_(.6), 0, 12.5 + k), (R_(.84), 0, 15 + k), (ro - 5, 0, 26 + 2 * k), (ro + 4, 0, 31 + 2 * k)], a)); w = wide(z, ro, sp, 92, 8)
    fr, xb = centre(M, z, w, [(0, e + 34), (88, e + 34), (R_(.3), e + 36), (R_(.6), x + 11), (R_(.86), x + 9), (ro + 4, x + 8)], ro, relief=Sunk(w, ro, 8.6), sig=1.8, bowl=e + 20, t=30, edge=2., crown=4.5, cw=9, ridge=True, edge_ring=False, tol=.3, mx=36, grid=14, arcs=(0, 42, 90))
    flat_ring(M, ri, ro, x, 11); rim(M, z, [(ro - .5, x - 3), (ro + .3, x + 3, .5), (ro + 2, X - 25, 5), (S - 6.5, X - 19, 4), (S - 5, X - 9, 5)], xb, ri + 3)
    studs(M, ri + 8.3, x, groups(even(10), 3, math.radians(8)), 4.8, 3.8); [rib(M, a, 84, 104, float(fr(86)), float(fr(104))) for a in even(10, UP + TAU / 20)]; cap(M, e + 17, 33.8, 'dome', 'rim-dark', 'trim'); valve(M, S - 12, x + 4, UP + math.pi + TAU / 20, .5)
# 4  star of straight bars in a wide polished flange, few black bolts
def equip(M, z):
    S, X, e = z.S, z.X, z.et; ri = S - 45; x = e + 26; n = 10; sp = []; c = .61 * ri; h = TAU / n / 2
    for k in range(n):
        a = UP + (k + .5) * TAU / n
        for s in (1, -1): p = np.array([ri + 3, s * 4.2]); q = c * ang(s * h); d = unit(q - p); sp.append(LineString([rot(p, a), rot(q + d * 38, a)]).buffer(4.1, cap_style='flat'))
    fr, xb = centre(M, z, windows(77.5, ri - 6, sp, 1.2), [(0, e + 29), (78, e + 29), (c + 8, x + 5), (ri - 14, x + 2.5), (ri - 4, x - 1), (ri + 3, x - 2)], ri + 3, t=22, edge=2.2, crown=.6, cw=5, arcs=(0, 38, 90), tol=.22, mx=60, grid=14, edge_ring=False)
    ro = S - 25; rim(M, z, [(ri + 1, x - 8), (ri, x - 5, .8), (ri, x, 1.2), (ro - 2, x, 6), (ro, X - 38, 4), (S - 15, X - 34, 4), (S - 13.5, X - 18, 5), (S - 5.5, X - 12, 5)], xb, ri - 6)
    studs(M, (ri + ro) / 2 - 1.5, x, even(n * 2, UP + TAU / 40), 4.8, 6, 'trim', False); lathe(M, 'wheel__cap', 'trim', fillet([(.01, e + 47), (27.5, e + 47, 1.6), (30, e + 44, 1.6), (31, e + 27)]), 32); lathe(M, 'wheel__cap', 'chrome', [(23.4, e + 47.25), (25, e + 47.25)], 32); valve(M, S - 19, X - 36, UP + math.pi, .5)
# 5  five groups of four fine legs with leaf-shaped openings
def hardiritt(M, z):
    S, X, e = z.S, z.X, z.et; ro = S - 12; x = e + 26; ri = ro - 19; R_ = lambda q: D(z, ro, q); sp = []; o = [ro * math.sin(math.radians(q)) for q in (17.9, 9.4)]
    for k in range(5):
        a = UP + math.pi + math.pi / 5 + k * T5
        for s in (1, -1):
            sp.append(spoke([(58, s * 35, 34), (R_(.12), s * 38, 17), (R_(.4), s * 45.5, 12.5), (R_(.72), s * 55.5, 11.5), (ro + 5, s * o[0], 14)], a)); sp.append(spoke([(60, s * 1, 20), (R_(.14), s * 1.5, 11), (R_(.42), s * 3.5, 9.5), (R_(.7), s * 16.5, 9), (ro + 5, s * o[1], 12)], a))
    w = wide(z, ro, sp, 80, 3.4); oval = [(rounded(spoke([(42, 0, 8), (58, 0, 8)], UP + math.pi + math.pi / 5 + k * T5), 3.8), e + 24, 1.6) for k in range(5)]
    fr, xb = centre(M, z, w, [(0, e + 29), (62, e + 29), (80, e + 30.5), (R_(.35), e + 34), (R_(.7), x + 9.5), (ro + 5, x + 7.5)], ro, a0=UP + math.pi, relief=Sunk(w, ro, 8.1), t=30, edge=2.6, crown=3., cw=9, edge_ring=False, pockets=oval, tol=.42, mx=44, grid=15, arcs=(0, 42, 90))
    flat_ring(M, ri, ro, x, 10); rim(M, z, [(ro - .5, x - 3), (ro + .3, x + 3, .5), (ro + 3, X - 22, 12), (S - 2.5, X - 8, 9)], xb, ri + 3)
    studs(M, ri + 9.5, x, groups([UP + math.pi + k * T5 for k in range(5)], 4, math.radians(8.2)), 5, 4); cap(M, e + 28, 30, 'dome', 'rim', 'rim'); valve(M, S - 12, x + 3, UP + math.pi, .3)
# 6  ten broad blades in five V, the ends stepped over the ring
def kranze(M, z):
    S, X, e = z.S, z.X, z.et; ro = S - 11; x = e + 25; ri = ro - 22; R_ = lambda q: D(z, ro, q); sp = []; k_ = z.k
    for k in range(5):
        a = UP + (k + .5) * T5
        for s in (1, -1): sp.append(spoke([(56, s * 9, 42), (R_(.10), s * 18, 29), (R_(.35), s * 34, 25), (R_(.68), s * 54.5, 30 + k_), (ro - 14, s * 71, 37 + 2 * k_), (ro + 5, s * 77, 40 + 2 * k_)], a))
    w = wide(z, ro, sp, 82, 6); fr, xb = centre(M, z, w, [(0, e + 28), (64, e + 28), (80, e + 30), (R_(.35), e + 34), (R_(.72), x + 11.5), (ro - 12, x + 11), (ro + 5, x + 10)], ro, relief=Sunk(w, ro, 10.6), t=32, edge=2.6, crown=1.6, cw=14, edge_ring=False, tol=.28, mx=30, grid=13, arcs=(0, 28, 58, 90))
    flat_ring(M, ri, ro, x, 10); rim(M, z, [(ro - .5, x - 3), (ro + .3, x + 3, .5), (ro + 3, X - 24, 14), (S - 2, X - 8, 9)], xb, ri + 3)
    studs(M, ri + 10, x, groups([UP + (k + .5) * T5 for k in range(5)], 4, math.radians(7)) + groups([UP + k * T5 for k in range(5)], 2, math.radians(7)), 5.2, 4); cap(M, e + 28, 33.8, 'dome', 'chrome', 'rim'); valve(M, S - 13, x + 2, UP + math.pi, .3)
# 7  five flowing spokes, slim at the hub and wide at the lip
def vskf(M, z):
    S, X, e = z.S, z.X, z.et; ro = S - 10; x = e + 25; ri = ro - 20; R_ = lambda q: D(z, ro, q); k = z.k
    sp = fan(5, lambda a: spoke([(40, 0, 50), (R_(.08), 0, 42), (R_(.35), 0, 41 + 2 * k), (R_(.62), 0, 53 + 4 * k), (R_(.85), 0, 82 + 7 * k), (ro + 4, 0, 122 + 12 * k)], a)); w = wide(z, ro, sp, 80, 12); low = Sunk(w, ro, 13.6)
    def shape(p):   # the spokes run on as ridges between the wheel bolts, up to the cap
        r = np.hypot(*p.T); t = (np.arctan2(p[:, 1], p[:, 0]) - UP + T5 / 2) % T5 - T5 / 2; return low(p) + 4 * np.exp(-(r * np.sin(t) / 19) ** 2) * ss(30, 50, r) * (1 - ss(80, 130, r))
    fr, xb = centre(M, z, w, [(0, e + 23), (60, e + 23), (80, e + 27), (R_(.25), e + 32), (R_(.6), x + 9), (R_(.85), x + 13), (ro + 4, x + 13)], ro, a0=UP + math.pi / 5, relief=shape, t=32, edge=5., crown=6.5, cw=24, edge_ring=False, grid=7.5)
    flat_ring(M, ri, ro, x, 10); rim(M, z, [(ro - .5, x - 3), (ro + .3, x + 3, .5), (ro + 3, X - 24, 14), (S - 2, X - 8, 9)], xb, ri + 3)
    studs(M, ri + 9.5, x, groups(even(5), 4, 27 / ro), 5.2, 4); cap(M, e + 25, 33.8, 'dome', 'rim', 'trim'); valve(M, S - 13, x + 2, UP + math.pi, .3)
# 8  flat milled race disc: ten long slots, ten short ones, bolts all around, double-stepped lip
def ccw(M, z):
    S, X, e = z.S, z.X, z.et; ro = S - 33; x = e + 29; ri = ro - 19; w = []
    for k in range(10):
        a = UP + (k + .5) * TAU / 10; w.append(rounded(spoke([(94, 0, 30), (ri + 9, 0, 34)], a), 14).intersection(disc(ri)).buffer(-3).buffer(3)); b = a + TAU / 20
        w.append(rounded(Polygon(rot([(124, -6), (ri + 9, -19.5), (ri + 9, 19.5), (124, 6)], b)).intersection(disc(ri)), 4))
    hole = [(disc(8.6, 61 * ang(UP + (k + .5) * T5)), e + 6, 1.) for k in range(5)]
    fr, xb = centre(M, z, w, [(0, x), (60, x), (ro, x)], ro, capr=37., t=22, edge=1.6, crown=.3, cw=6, pockets=hole, arcs=(0, 40, 90), tol=.3, mx=60, grid=18)
    rim(M, z, [(ro - 2, x - 6), (ro + 5, x - 6, 1), (ro + 7.5, X - 50, 5), (S - 15, X - 46, 4), (S - 13.5, X - 16, 7), (S - 5.5, X - 10, 4)], xb, ri)
    studs(M, ri + 10, x, even(30), 6, 5, 'steelbolt')
    for a in even(30, UP + TAU / 60): lathe(M, RIM, 'trim', [(.01, x + .3), (4.8, x + .3)], 10, (ri + 11.5) * ang(a))     # lightening holes, drawn flush
    lathe(M, 'wheel__cap', 'trim', fillet([(.01, e + 15), (24, e + 15, 2), (27, e + 11), (36.9, e + 9)]), 32); valve(M, S - 21, X - 47, UP + math.pi, .5)
# 9  crossing flat bars up to the edge, one piece, with a stepped ledge behind them
def rotiform(M, z):
    S, X, e = z.S, z.X, z.et; ro = S + 4; h = e + 30; x = X - 5; r1 = .55 * ro; sp = []; q2 = .354 * ro
    for k in range(10):
        a = UP + (k + .5) * TAU / 10
        for s in (1, -1): p, q = np.array([r1, 0]), q2 * ang(-s * TAU / 20); d = unit(p - q); sp.append(LineString([rot(q - d * 25, a), rot(p + d * (ro - r1 + 25), a)]).buffer(8 + .5 * z.k, cap_style='flat'))
    R_ = lambda q: D(z, ro, q); wn = windows(76, ro - 4.5, sp, 4); fr, xb = centre(M, z, wn, [(0, h), (76, h), (R_(.2), h + 2), (R_(.5), h + .42 * (x - h)), (R_(.8), x - 6), (ro - 6, x), (ro + 2, x)], ro, t=30, edge=1.4, crown=.4, cw=6, arcs=(0, 40, 90), tol=.3, mx=50, grid=14, edge_ring=False)
    flat_ring(M, S - 17, ro - 3, X - 13, 9); flat_ring(M, S - 30, S - 15, X - 24, 20)     # above the bead of the tyre, which ends at S - 6
    rim(M, z, [(ro, x), (z.F - 6, X - 2.5, 4)], X - 45, S - 27, 'rim'); cap(M, h + 1, 33.8, 'dome', 'rim', 'rim'); valve(M, S - 23, X - 38, UP + math.pi, .3)

F18, R18 = (8.5, 38, '225/40 R18'), (9.5, 35, '255/35 R18'); F17, R17 = (8.5, 38, '225/45 R17'), (9, 35, '245/40 R17')
S = {   # size: (width, et, tyre, rear (width, et, tyre))
 'meister': (meister, 'Work Meister S1 style', ['silver', 'white', 'black', 'bronze', 'gold', 'graphite'], {17: (*F17, R17), 18: (*F18, R18)}, 'Three-piece, built to order in many offsets.'),
 'vsxx': (vsxx, 'Work VS-XX style', ['gold', 'silver', 'black', 'graphite', 'bronze'], {18: (*F18, R18)}, ''),
 'professor': (professor, 'SSR Professor SP5 style', ['silver', 'bronze', 'graphite', 'black', 'white'], {17: (*F17, R17), 18: (*F18, R18)}, ''),
 'equip': (equip, 'Work Equip 03 style', ['gold', 'silver', 'black', 'white'], {17: (*F17, R17)}, 'The real one is made in 14 and 15 inch for four bolts.'),
 'hardiritt': (hardiritt, 'Leon Hardiritt Bugel style', ['silver', 'chrome', 'black', 'gold', 'graphite'], {18: (*F18, R18)}, ''),
 'kranze': (kranze, 'Weds Kranze LXZ style', ['chrome', 'silver', 'black', 'gold', 'graphite'], {18: (*F18, R18)}, ''),
 'vskf': (vskf, 'Work VS-KF style', ['silver', 'chrome', 'black', 'gold', 'graphite'], {18: (8.5, 35, '225/40 R18', R18), 19: (8.5, 38, '225/35 R19', (9.5, 35, '255/30 R19'))}, ''),
 'ccw': (ccw, 'CCW Classic style', ['silver', 'black', 'graphite', 'gold', 'bronze'], {18: (*F18, R18)}, ''),
 'rotiform': (rotiform, 'Rotiform BLQ style', ['silver', 'black', 'graphite', 'bronze', 'white'], {18: (8.5, 45, '225/40 R18'), 19: (8.5, 35, '225/35 R19', (9.5, 40, '255/30 R19'))}, ''),
}
LIP = set(S) - {'rotiform'}; ROLL = 'Rear arches need rolling, and camber.'
TIGHT = {**{(f, i): ROLL for f, v in S.items() for i, s in v[3].items() if len(s) > 3 and s[3][0] > 9}, ('rotiform', 18): 'Sold in exactly this size for BMW.', ('ccw', 18): 'Rear arches need rolling. On an M3 it runs 9 and 11 inch wide.'}
KINDS = {'meister': ['spoke', 'split'], 'vsxx': ['mesh', 'multi', 'split'], 'professor': ['multi', 'split'], 'equip': ['mesh', 'split'], 'hardiritt': ['mesh', 'multi', 'split'], 'kranze': ['multi', 'split'], 'vskf': ['spoke', 'split'], 'ccw': ['mesh', 'split'], 'rotiform': ['mesh', 'multi']}
if __name__ == '__main__': build(S, sys.argv[1:], LIP, KINDS, TIGHT)
