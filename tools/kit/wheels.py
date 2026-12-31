"""Wheels to try on: glb + json per style and size in static/kit/.   python3 -P tools/kit/wheels.py [id-prefix ...]
Each style is drawn from the real rim sizes, so every diameter gets its own proportions: the hub stays, the spokes grow."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wheel_lib import *
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
UP = math.pi / 2
def back_of(z, fr, t=30, hub=74):
    return lambda r: z.et + ss(hub, hub + 26, r) * np.maximum(fr(np.asarray(r, float)) - t - z.et, 0)
def one(M, z, wins, pts, t=30, xs=13, capx=None, a0=UP, sig=2.5, relief=None, capk='dome', capr=34.2, capring='rim', capmid='rim-dark', pockets=(), ring_x=None, valve_at=None, dish=None, lipmat='rim', seat=True, r_out=None, **kw):
    """a wheel in one piece: front profile through pts, windows, bolts, cap, rim bed"""
    r_out = r_out or z.rw + 4; fr = Prof(pts, sig); f = Relief(fr, relief) if relief else fr; bk = back_of(z, fr, t); xs = z.et + xs
    face(M, 'wheel__rim', 'rim', wins, f, bk, capr, r_out, pockets=(seats(xs, a0=a0) if seat else []) + list(pockets), **kw)
    lathe(M, 'wheel__rim', 'rim', [(capr, float(fr(capr))), (capr, float(fr(capr)) - 12)][::-1], 48); lathe(M, 'wheel__rim', 'rim', [(BORE, z.et), (BORE, z.et + 12)], 48)
    ring_n(M, z, fr, r_out, float(bk(np.array([z.rw]))[0]), dish, lipmat); bolts(M, xs, a0); cap(M, float(fr(capr)) + 2 if capx is None else capx, capr - .4, capk, capring, capmid)
    a = UP + math.pi / 5 if valve_at is None else valve_at; valve(M, z.rw - 6, float(bk(np.array([z.rw]))[0]) - 9, a)
    return fr
def ring_n(M, z, fr, r_out, xb, dish, lipmat):
    """rim bed that leaves the face with the slope the face has there"""
    x0 = float(fr(r_out)); barrel(M, z, (r_out, x0), xb, lip=lipmat, dish=dish)
def lipend(z, x0, drop=3.):  # profile points of the outer ring: rises to the lip like a cast rim
    return [(z.rw - 4, x0), (z.rw + 4, x0 + 1.5)]
R = lambda z, q: 78 + q * (z.rw - 78)     # radius at a share of the spoke length

# 1  factory ten-hole
def holes(M, z):
    h = z.et + 32; x = z.X - 17
    w = []
    for k in range(10):
        a = UP + (k + .5) * TAU / 10; r0, r1 = R(z, .32), z.rw - 4; w0, w1 = r0 * TAU / 10 * .60, r1 * TAU / 10 * .70; w += [rounded(Polygon(rot([(r0, -w0 / 2), (r1, -w1 / 2), (r1, w1 / 2), (r0, w0 / 2)], a)), 9)]
    one(M, z, w, [(0, h - 3), (74, h - 3), (R(z, .28), h + 1), (R(z, .65), x - 1), (z.rw - 6, x - 1), (z.rw + 4, x)], edge=5, crown=2.2, cw=13, capx=h - 1)
# 1b factory seven-spoke
def seven(M, z):
    h = z.et + 31; x = z.X - 9; sp = fan(7, lambda a: spoke([(60, 0, 50), (R(z, .25), 0, 47 + 3 * z.k), (R(z, .7), 0, 53 + 6 * z.k), (z.rw + 6, 0, 66 + 9 * z.k)], a))
    one(M, z, windows(82, z.rw, sp, 9), [(0, h - 3), (72, h - 3), (86, h - 1), (R(z, .4), h + .45 * (x - h)), (R(z, .8), x - 2), (z.rw + 4, x)], t=34, edge=4.5, crown=3.6, cw=27, capx=h - 1)
def mixed(M, z):
    # Broad, flat spokes with five reliefs between the wheel bolts, then a smaller dished rear.
    h = z.et + 32
    if z.inch == 16:
        sp = fan(7, lambda a: spoke([(61, 0, 68), (107, 0, 58), (165, 0, 61), (220, 0, 66)], a))
        pockets = [(disc(5.7, 60 * ang(UP + (k + .5) * TAU / 5)), h - 15, 1) for k in range(5)]
        one(M, z, windows(96, z.rw, sp, 14), [(0, h), (64, h), (88, h + 6), (119, h + 11),
            (170, z.X - 7), (z.rw + 4, z.X - 7)], edge=4, crown=1.5, cw=20, capx=h + 1, pockets=pockets)
    else:
        slot = rounded(Polygon([(103, -20), (168, -27), (168, 27), (103, 20)]), 17)
        wins = [Polygon(rot(list(slot.exterior.coords), UP + TAU * k / 10 + .14)) for k in range(10)]
        one(M, z, wins, [(0, h), (74, h + 3), (98, z.X - 3), (134, z.X - 6),
            (170, z.X - 17), (z.rw + 4, z.X - 19)], edge=5, crown=2, cw=15, capx=h + 1,
            a0=UP + .14 + TAU / 20, valve_at=-.77)

# 2  classic round spokes
def rounds(M, z):
    h = z.et + 33; x = z.X - 13; n = 20; sp = fan(n, lambda a: spoke([(60, 0, 11.5), (R(z, .4), 0, 10.5), (z.rw - 14, 0, 12.5), (z.rw + 6, 0, 19)], a))
    one(M, z, windows(83, z.rw - 2, sp, 4.2), [(0, h - 3), (74, h - 3), (82, h - 2), (R(z, .35), h + 3), (R(z, .8), x - 1), (z.rw - 3, x), (z.rw + 4, x + 1)], arcs=(0, 38, 90), t=24, edge=6.5, crown=0, full=True, cw=7, capx=h - 1, tol=.3, mx=36, grid=13)
# 3  five double spokes
def double(M, z):
    h = z.et + 32; x = z.X - 10; g = 14 + 3 * z.k; w = 15.5 + 2 * z.k; sp = []
    for k in range(5):
        a = UP + k * TAU / 5
        for s in (1, -1): sp.append(spoke([(50, s * (g + 1), w + 5), (R(z, .3), s * (g + 2), w), (R(z, .75), s * (g + 7), w), (z.rw + 6, s * (g + 13), w + 10)], a))
    one(M, z, windows(80, z.rw, sp, 5.5), [(0, h - 3), (74, h - 3), (R(z, .12), h - 1), (R(z, .5), h + .5 * (x - h)), (R(z, .85), x - 1), (z.rw + 4, x + .5)], a0=UP + math.pi / 5, t=33, edge=4, crown=4, cw=10, capx=h - 1, valve_at=UP + math.pi / 5)
# 4  M-package star: waisted spokes with a recess that opens towards the rim
def star(M, z):
    h = z.et + 34; x = z.X - 7; fl = []; w = []; rm = R(z, .56); a_r = (z.rw - 88) / 2 
    for k in range(5):
        a = UP + (k + .5) * TAU / 5; t = np.linspace(0, TAU, 160, endpoint=False); c = np.cos(t); s = np.sin(t); e = 2.5; q = np.c_[np.sign(c) * abs(c) ** (2 / e), np.sign(s) * abs(s) ** (2 / e)]
        r = 86 + a_r * (1 + q[:, 0]); th = q[:, 1] * (.36 + .045 * q[:, 0]); w.append(rounded(Polygon(rot(np.c_[r * np.cos(th), r * np.sin(th)], a)).intersection(disc(z.rw)), 13))
    pk = []
    for k in range(5):
        a = UP + k * TAU / 5; g = spoke([(R(z, .20), 0, 5), (R(z, .5), 0, 30), (z.rw, 0, 88 + 20 * z.k)], a).intersection(disc(z.rw - 3)); g = g.difference(unary_union(w).buffer(8.6 + z.k)); pk += [rounded(q, 4.5) for q in polys(g)]
    prof = [(0, h - 3), (74, h - 3), (90, h - 3), (R(z, .5), h + .38 * (x - h)), (R(z, .85), x - 3), (z.rw + 4, x)]; fr = Prof(prof)
    dp = lambda p: fr.at(p) - 1.5 - 12 * ss(R(z, .20), R(z, .62), np.hypot(*p.T))
    one(M, z, w, prof, t=36, edge=4.5, crown=3, cw=14, capx=h - 1, a0=UP + math.pi / 5, pockets=[(p, dp, 3.) for p in pk], valve_at=UP + math.pi / 5)
# 5  ten twin spokes in five pairs
def mdouble(M, z):
    h = z.et + 32; x = z.X - 7; sp = []
    for k in range(5):
        a = UP + k * TAU / 5
        for s in (1, -1):
            b = a + s * TAU / 20 * .86
            for q in (1, -1): sp.append(spoke([(62, q * 5.6, 10), (R(z, .22), q * 7, 8.4), (R(z, .68), q * 7.8 + s * 1.5, 8.2), (R(z, .9), q * 9 + s * 6, 9), (z.rw + 6, q * 10.5 + s * 12, 12)], b))
    hub = [disc(82)]; one(M, z, windows(82, z.rw + 1, sp, 2.2), [(0, h - 3), (74, h - 3), (84, h - 3), (R(z, .5), h + .33 * (x - h)), (R(z, .85), x - 4), (z.rw + 4, x)], arcs=(0, 38, 90), t=30, edge=2.6, crown=1.6, cw=6, capx=h - 1, a0=UP + math.pi / 5, tol=.3, mx=36, grid=13)
# 6  thin Y-spokes
def csl(M, z):
    h = z.et + 32; x = z.X - 6; sp = []; rs = R(z, .34); dth = TAU / 40
    for k in range(10):
        a = UP + (k + .5) * TAU / 10; sp.append(spoke([(60, 0, 19), (rs, 0, 14.5)], a))
        for s in (1, -1):
            e = (z.rw + 6) * math.sin(dth); p0 = np.array([rs - 12, s * 2.5]); p1 = np.array([(z.rw + 6) * math.cos(dth), s * e]); d = unit(p1 - p0); n = np.array([-d[1], d[0]]); L = np.linalg.norm(p1 - p0); sp.append(Polygon(rot([p0 + n * 4.6, p1 - d * 16 + n * 3.9, p1 + n * 7.5, p1 - n * 7.5, p1 - d * 16 - n * 3.9, p0 - n * 4.6], a)))
    one(M, z, windows(83, z.rw + 2, sp, 3.4), [(0, h - 3), (74, h - 3), (84, h - 3.5), (R(z, .5), h + .3 * (x - h)), (R(z, .85), x - 5), (z.rw + 4, x)], arcs=(0, 38, 90), t=26, edge=2.4, crown=1.6, cw=6, capx=h - 1, a0=UP, tol=.3, mx=36, grid=13)
# 7  cross-spoke centre bolted into a polished lip
def pieces(M, z, wins, pts, rd, xd, dish_bolts, t=24, lipx=None, edge=3, crown=2, cw=9, capk='dome', nb=30, a0=UP, relief=None, capr=34.2, **kw):
    """centre disc (rd: its radius) in a separate polished outer lip"""
    fr = Prof(pts); f = Relief(fr, relief) if relief else fr; bk = back_of(z, fr, t); xs = z.et + 13; pk = kw.pop('pockets', []); capx = kw.pop('capx', None)
    face(M, 'wheel__rim', 'rim', wins, f, bk, capr, rd, pockets=seats(xs, a0=a0) + pk, edge=edge, crown=crown, cw=cw, **kw)
    x0 = float(fr(rd)); lathe(M, 'wheel__rim', 'rim', fillet([(rd, x0), (rd + 1.6, x0 - 1.6), (rd + 1.6, x0 - 9)]), 96)
    lathe(M, 'wheel__rim', 'rim', [(capr, float(fr(capr)) - 12), (capr, float(fr(capr)))], 48); lathe(M, 'wheel__rim', 'rim', [(BORE, z.et), (BORE, z.et + 12)], 48)
    st = x0 - 4; S, F, W, X = z.S, z.F, z.W, z.X
    barrel(M, z, (rd - 3, st), float(bk(np.array([rd - 14]))[0]), r_from=rd - 13, lip='lip', dish=[(S - 8, st, 5), (S - 4.5, X - 13, 7), (F - 10, X - 8.5, 5)]); rimbolts(M, rd - 5.2, x0 - .4, nb); bolts(M, xs, a0)
    cap(M, float(fr(capr)) + 2 if capx is None else capx, capr - .4, capk); valve(M, (rd - 14) * 0 + z.S - 13, st - 11, UP + TAU / nb * 6, .15)
def mesh(M, z):
    rd = z.S - 14; n = 15; h = z.et + 30; xd = max(h + 6, z.X - 42 - 5 * z.k); r0, r1 = 80, rd - 12; D = TAU / n; sp = []
    for k in range(n):
        a = UP + (k + .5) * TAU / n
        for s in (1, -1): p, q = (r0 - 6) * ang(a - s * D * .02), (r1 + 6) * ang(a + s * D); sp.append(LineString([p, q]).buffer(4.1, cap_style='flat'))
    pieces(M, z, windows(r0, r1, sp, 2.4), [(0, h - 2), (75, h - 2), (R(z, .1), h), (R(z, .5), xd - 1), (r1, xd), (rd, xd)], rd, xd, True, arcs=(0, 38, 90), edge=5, crown=0, full=True, cw=5.5, capk='hex', capx=min(h, z.X - 20), nb=30, tol=.45, mx=70, grid=13, t=22)
# 8  deep-dish five spoke
def deep(M, z):
    rd = z.S - 14; h = z.et + 27; xd = h + 5; sp = fan(5, lambda a: spoke([(52, 0, 62), (R(z, .2), 0, 50 + 2 * z.k), (R(z, .7), 0, 43 + 3 * z.k), (rd, 0, 50 + 4 * z.k)], a)); fr0 = None
    pk = []
    pieces(M, z, windows(81, rd - 13, sp, 11), [(0, h - 2), (76, h - 2), (R(z, .16), h + 2), (R(z, .55), xd + 2), (rd - 12, xd - 2), (rd, xd - 3)], rd, xd, True, edge=5, crown=6.5, cw=23, nb=30, t=28, a0=UP + math.pi / 5)
# 9  light six-spoke
def six(M, z):
    h = z.et + 33; x = z.X - 12; sp = fan(6, lambda a: spoke([(56, 0, 50), (R(z, .16), 0, 37), (R(z, .55), 0, 31 + z.k), (R(z, .86), 0, 33 + z.k), (z.rw + 6, 0, 50 + 3 * z.k)], a)); pk = []
    for k in range(6): pk.append((rounded(Polygon(rot([(R(z, .36), -4.5), (R(z, .80), -6), (R(z, .80), 6), (R(z, .36), 4.5)], UP + k * TAU / 6)), 4.2), None))
    prof = [(0, h - 3), (74, h - 3), (R(z, .12), h - 1), (R(z, .45), h + .30 * (x - h)), (R(z, .8), x - 5), (z.rw, x - 1), (z.rw + 4, x)]; fr = Prof(prof); fl = lambda p: fr.at(p) - 6.5
    one(M, z, windows(80, z.rw + 1, sp, 11), prof, t=36, edge=3.6, crown=4.5, cw=15, capk='cup', capx=h - 8, capr=33, capring='rim-dark', pockets=[(p, fl, 2.5) for p, _ in pk], valve_at=UP + TAU / 12)
# 10  aero disc
def turbofan(M, z):
    n = 20; h = z.et + 33; x = z.X - 9.5; r0, r1 = R(z, .50), z.rw - 1; w = []
    for k in range(n):
        a = UP + k * TAU / n; q = np.linspace(0, 1, 14); r = r0 + (r1 - r0) * q; th = .30 * q ** 1.2; hw = (r * TAU / n) * (.19 + .03 * q); c = np.c_[r * np.cos(th), r * np.sin(th)]; d = unit(np.gradient(c, axis=0)); m = np.c_[-d[:, 1], d[:, 0]]; w.append(rounded(Polygon(rot(np.r_[c + m * hw[:, None], (c - m * hw[:, None])[::-1]], a)), 4.6))
    def rel(p):   # each blade leans: high on one side of the slot, low on the other
        r = np.hypot(*p.T); q = np.clip((r - r0) / (r1 - r0), 0, 1); t = (np.arctan2(p[:, 1], p[:, 0]) - UP - .30 * q ** 1.2) / TAU * n; t = t - np.floor(t); return (7 * (t - .5)) * ss(r0 - 12, r0 + 14, r) * (1 - ss(r1 - 1, r1 + 6, r)) * (ss(0, .12, t) * (1 - ss(.88, 1, t)))
    prof = [(0, h - 6), (76, h - 6), (86, h - 2), (R(z, .28), h + .42 * (x - h)), (R(z, .52), x - 5), (R(z, .8), x), (z.rw + 9, x + 1)]
    one(M, z, w, prof, t=13, arcs=(0, 38, 90), relief=rel, edge=2.2, crown=.6, cw=8, capk='cup', capx=h - 7, capr=34, capring='rim-dark', draft=1.5, tol=.3, mx=30, grid=13, r_out=z.rw + 9)
# 11  thin ten-spoke
def ten(M, z):
    h = z.et + 32; x = z.X - 5; sp = fan(10, lambda a: spoke([(60, 0, 25), (R(z, .12), 0, 18), (R(z, .5), 0, 14.5), (R(z, .88), 0, 13.5 + z.k), (z.rw + 9, 0, 23 + 2 * z.k)], a))
    one(M, z, windows(80, z.rw + 3, sp, 6), [(0, h - 3), (74, h - 3), (86, h - 2.5), (R(z, .5), h + .34 * (x - h)), (R(z, .85), x - 4), (z.rw + 5, x)], t=32, edge=1.8, crown=6, cw=9, ridge=True, capx=h - 1, a0=UP + math.pi / 10 * 0, r_out=z.rw + 6)
# 12  parallel spokes, star of blades
def parallel(M, z):
    h = z.et + 33; x = z.X - 7; sp = []; g = 15 + 2 * z.k
    for k in range(5):
        a = UP + k * TAU / 5
        for s in (1, -1): sp.append(spoke([(40, s * g, 19), (R(z, .15), s * g, 17.5), (R(z, .92), s * g, 12.5 + z.k), (z.rw + 8, s * g, 14 + z.k)], a))
        sp.append(Polygon(rot([(40, -46), (R(z, .13), -g), (R(z, .13), g), (40, 46)], a)))
    one(M, z, windows(81, z.rw + 1, sp, 3.6), [(0, h - 3), (74, h - 3), (R(z, .15), h - 1), (R(z, .5), h + .40 * (x - h)), (R(z, .88), x - 3), (z.rw + 4, x)], t=34, edge=1.7, crown=6.5, cw=9.5, ridge=True, capx=h - 1, a0=UP + math.pi / 5, valve_at=UP + math.pi / 5)
# 13  rally wheel, four pairs of spokes
def rally(M, z):
    h = z.et + 32; x = z.X - 15; sp = []; g = 17.5 + 2.5 * z.k; w = 20 + 2 * z.k
    for k in range(4):
        a = UP + (k + .5) * TAU / 4
        for s in (1, -1): sp.append(spoke([(48, s * g, w + 5), (R(z, .3), s * g, w), (R(z, .75), s * (g + 1), w), (z.rw + 6, s * (g + 4), w + 13)], a))
    one(M, z, windows(83, z.rw - 4, sp, 7), [(0, h - 2), (74, h - 2), (R(z, .15), h), (R(z, .55), h + .6 * (x - h)), (R(z, .85), x), (z.rw - 5, x), (z.rw + 4, x + .5)], t=34, edge=4.2, crown=2.4, cw=10, capk='cup', capx=h - 8, capr=33.5, capring='rim-dark', valve_at=UP)
# 14  pressed steel wheel
def steel(M, z):
    e = z.et; n = 15; rh = R(z, .74); w = fan(n, lambda a: disc(9.6 + 1.2 * z.k, rh * ang(a)).union(disc(9.6 + 1.2 * z.k, (rh + 5) * ang(a))).convex_hull, UP + TAU / 2 / n)
    pts = [(0, e + 14), (33, e + 14), (41, e + 8), (48, e + 4.5), (73, e + 4.5), (82, e + 9), (R(z, .30), e + 27), (R(z, .46), e + 31), (R(z, .60), e + 25), (R(z, .92), e + 17), (z.rw - 3, e + 8), (z.rw + 4, e + 4)]
    fr = Prof(pts, 3.2); bk = lambda r: fr(np.asarray(r, float)) - 4.; r_out = z.rw + 1; dimple = lambda p: sum(2.2 * np.exp(-(np.hypot(*(p - PCD * ang(UP + k * TAU / 5)).T) / 9.) ** 4) for k in range(5))
    face(M, 'wheel__rim', 'rim', w, Relief(fr, dimple), bk, 34.2, r_out, edge=3., crown=0, cw=6, arcs=(0, 40, 90), draft=.4, tol=.12, grid=9.5, n_out=80)
    S, F, W, X = z.S, z.F, z.W, z.X
    lathe(M, 'wheel__rim', 'rim', fillet([(S - 19.5, W - 43), (S - 19.5, W - 31, 6), (S - 4, W - 19, 7), (S - 3.2, W - 6, 6), (F - 7, W + 1.5, 5), (F - 3, X - 3, 3), (F, X - 3.4, 2), (F, W + 1, 3), (S + 4.5, W - 7, 4), (S + .3, W - 12)], 2, .6), 80)
    lathe(M, 'wheel__rim', 'rim', fillet([(S + .3, W - 12), (S, W - 20, 3), (S - 16, W - 31, 6), (S - 16, W - 66, 6), (S - 1, W - 82, 5), (S, 5 - W, 4), (F - 2, -W - 2, 4), (F, -X + 2, 2), (F - 3, -X + 2, 2), (S - 3.2, 6 - W, 5), (S - 4.4, W - 82, 5), (S - 19.5, W - 67, 6), (S - 19.5, W - 43)], 2, .9), 80)
    bolts(M, e + 4.6); cap(M, e + 15, 33.8, 'dome', 'rim-dark'); valve(M, z.S - 8, z.W - 21, UP + TAU / 2 / n * 2, .5)

S = {   # size: (width, et, tyre[, rear (width, et, tyre[, inch])])
 'mixed': (mixed, 'Seven-spoke / ten-hole rear', ['silver', 'graphite', 'black'], {16: (7, 47, '205/55 R16', (6.5, 42, '195/65 R15', 15))}, 'Front diameter 16 inches. Other dimensions are visual estimates.'),
 'holes': (holes, 'Factory ten-hole', ['silver', 'graphite', 'black'], {15: (6.5, 42, '195/65 R15'), 16: (7, 47, '205/55 R16')}, ''),
 'seven': (seven, 'Factory seven-spoke', ['silver', 'graphite', 'black', 'bronze'], {15: (6.5, 42, '195/65 R15'), 16: (7, 47, '205/55 R16'), 17: (8, 47, '225/45 R17')}, ''),
 'round': (rounds, 'Round-spoke', ['silver', 'graphite', 'gold', 'white'], {16: (7, 47, '205/55 R16'), 17: (7, 47, '205/50 R17')}, ''),
 'double': (double, 'Five double spokes', ['silver', 'graphite', 'black', 'white', 'bronze'], {16: (7, 47, '205/55 R16'), 17: (8, 47, '225/45 R17')}, ''),
 'star': (star, 'M-package star', ['silver', 'graphite', 'black'], {17: (7.5, 41, '225/45 R17', (8.5, 50, '245/40 R17'))}, ''),
 'm-double': (mdouble, 'M3-type twin spokes', ['graphite', 'silver', 'black'], {18: (8, 47, '225/40 R18', (8.5, 50, '255/35 R18'))}, 'Widths for the normal body, not the M3.'),
 'csl': (csl, 'Thin Y-spoke', ['silver', 'graphite', 'black', 'gold'], {18: (8.5, 38, '225/40 R18', (9, 42, '255/35 R18')), 19: (8.5, 35, '225/35 R19', (9.5, 40, '255/30 R19'))}, ''),
 'mesh': (mesh, 'Cross-spoke, two-piece', ['silver', 'gold', 'graphite', 'black', 'white', 'bronze'], {16: (7, 46, '205/55 R16'), 17: (8.5, 40, '225/45 R17', (9, 42, '255/40 R17'))}, ''),
 'deep': (deep, 'Deep-dish five-spoke', ['silver', 'black', 'gold', 'graphite', 'white'], {17: (8.5, 40, '225/45 R17', (9, 42, '255/40 R17')), 18: (8.5, 38, '225/40 R18', (9.5, 35, '255/35 R18'))}, ''),
 'six': (six, 'Motorsport six-spoke', ['bronze', 'white', 'black', 'graphite', 'gold', 'silver'], {16: (7, 47, '225/50 R16'), 17: (9, 42, '245/40 R17')}, ''),
 'turbofan': (turbofan, 'Aero disc', ['white', 'silver', 'black', 'gold', 'graphite'], {17: (8.5, 40, '225/45 R17', (9, 42, '255/40 R17'))}, ''),
 'ten': (ten, 'Thin ten-spoke', ['graphite', 'silver', 'black', 'bronze'], {17: (8.5, 40, '235/45 R17'), 18: (8.5, 38, '225/40 R18', (9, 42, '255/35 R18'))}, ''),
 'parallel': (parallel, 'Throwing star', ['silver', 'graphite', 'black'], {17: (8, 47, '225/45 R17'), 18: (8, 47, '225/40 R18', (8.5, 50, '255/35 R18'))}, ''),
 'rally': (rally, 'Rally four-pair', ['white', 'gold', 'silver', 'black', 'graphite'], {15: (7, 47, '205/60 R15'), 16: (7, 47, '205/55 R16'), 17: (8, 47, '225/45 R17')}, ''),
 'steel': (steel, 'Steel wheel', ['black', 'silver'], {15: (6.5, 42, '195/65 R15'), 16: (7, 47, '205/55 R16')}, 'For winter tyres.'),
}
LIP = {'mesh', 'deep'}; REPL = ['wheel']
# sizes in the table for this very car (E46 320i 110 kW, 03/1998-09/2000): club.autodoc.co.uk/tyres/bmw/3-series/3-e46
FACTORY = {(6.5, 42, '195/65 R15'), (7, 47, '205/60 R15'), (7, 46, '205/55 R16'), (7, 47, '205/55 R16'), (7, 46, '225/50 R16'), (7, 47, '225/50 R16'), (8, 47, '225/45 R17'), (7, 47, '205/50 R17'), (7.5, 41, '225/45 R17', (8.5, 50, '245/40 R17')), (8, 47, '225/40 R18', (8.5, 50, '255/35 R18'))}
TIGHT = {('csl', 19): 'Very tight: ride height and camber decide if it rubs.', ('deep', 18): 'Rear arches need rolling, and camber.', ('six', 17): 'Wide in front: check the strut.'}
KINDS = {'mesh': ['mesh', 'split'], 'deep': ['spoke', 'split'], 'csl': ['mesh', 'multi'], 'turbofan': ['aero'], 'steel': ['aero'], 'rally': ['aero'], 'mixed': ['spoke', 'multi'], 'holes': ['multi'], 'round': ['multi'], 'm-double': ['multi'], 'ten': ['multi']}
def build(S, want=(), lips=(), kinds={}, tight={}):
    """S as above. kinds: groups for the filter in the app: mesh, spoke (5 to 7), multi (8 and more), split (two or three pieces), aero"""
    for fam, (fn, name, cols, sizes, note) in S.items():
        for inch, v in sizes.items():
            i = f'wheel-{fam}-{inch}'
            if want and not any(i.startswith('wheel-' + w.replace('wheel-', '')) for w in want): continue
            m = Mesh(); fn(m, Size(inch, v[0], v[1])); triangles = m.save(OUT + i + '.glb')
            j = dict(id=i, slot='wheels', family=fam, name=f'{name} {inch}"', inch=inch, width=v[0], et=v[1], tyre=v[2], colours=cols, lip=fam in lips, factory=v in FACTORY, kinds=kinds.get(fam, ['spoke']), bolts='5x120', bore=72.6, replaces=REPL, note=tight.get((fam, inch), note), triangles=triangles)
            if len(v) > 3:
                r = v[3]; q = Mesh(); fn(q, Size(r[3] if len(r) > 3 else inch, r[0], r[1])); rear_triangles = q.save(OUT + i + '-rear.glb')
                j['rear'] = dict(width=r[0], et=r[1], tyre=r[2], file=i + '-rear', triangles=rear_triangles)
            json.dump(j, open(OUT + i + '.json', 'w'), indent=1, ensure_ascii=False); print(i, triangles, j.get('rear', {}).get('triangles', ''), flush=True)
if __name__ == '__main__': build(S, sys.argv[1:], LIP, KINDS, TIGHT)
