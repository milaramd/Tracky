"""One-piece track wheels to try on, after the real forged and flow-formed ones.   python3 -P tools/kit/wheels_track.py [id-prefix ...]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from wheels import *

def refine(M, first, fr, tol=.35):
    """splits every edge of the front surface that cuts a corner of its profile, in all meshes of the face since `first`: neighbours split alike, so nothing opens"""
    L = M.p[('wheel__rim', 'rim')]
    for k in range(first, len(L)):
        P, N, F = L[k]
        for _ in range(4):
            U, inv = np.unique(np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1), axis=0, return_inverse=True); a, b = U.T; m = (P[a, :2] + P[b, :2]) / 2; za, zb, zm = fr.at(P[a, :2]), fr.at(P[b, :2]), fr.at(m); cut = (abs(zm - (za + zb) / 2) > tol) & (abs(P[a, 2] - za) < 8) & (abs(P[b, 2] - zb) < 8)
            if not cut.any(): break
            i = np.where(cut)[0]; new = np.full(len(U), -1); new[i] = len(P) + np.arange(len(i)); a, b, m = a[i], b[i], m[i]; n = unit(N[a] + N[b]); top = (N[a, 2] > .3) & (N[b, 2] > .3); g = lambda j: -N[j, :2] / np.maximum(N[j, 2:], .3) - fr.grad(P[j, :2])
            n[top] = unit(np.c_[-(fr.grad(m) + (g(a) + g(b)) / 2), np.ones(len(m))])[top]; P = np.r_[P, np.c_[m, zm[i] + (P[a, 2] - za[i] + P[b, 2] - zb[i]) / 2]]; N = np.r_[N, n]
            e = new[inv.reshape(3, -1).T]; c = (e >= 0).sum(1); o = np.where(c == 1, (e >= 0).argmax(1), np.where(c == 2, ((e < 0).argmax(1) + 1) % 3, 0)); t = np.arange(len(F))[:, None]; F, e = F[t, (o[:, None] + [0, 1, 2]) % 3], e[t, (o[:, None] + [0, 1, 2]) % 3]
            (v0, v1, v2), (x, y, w) = F.T, e.T; T = lambda q, *l: [np.stack(p, 1)[q] for p in l]
            F = np.concatenate(T(c == 0, (v0, v1, v2)) + T(c == 1, (v0, x, v2), (x, v1, v2)) + T(c == 2, (x, v1, y), (v0, x, y), (v0, y, v2)) + T(c == 3, (v0, x, w), (x, v1, y), (w, y, v2), (x, y, w)))
        L[k] = (P, N, F)
def ledge(M, r0, x, r1, rise=1, xb=0): lathe(M, 'wheel__rim', 'rim', fillet([(r0, xb), (r0, x, 2), (r1 + 2, x + rise)], 1, 1.2), 64)   # the step behind the windows that carries the outer rim
def step(M, fr, bk, wins, depth, inset):
    """a frame inside every window, a little lower than the face: the stepped edge of forged spokes"""
    for w in wins:
        p, n = resample(w, .3, 16); m = len(p); i = np.arange(m); up = np.tile([0, 0, 1.], (m, 1)); side = np.c_[-n, np.zeros(m)]; z = fr.at(p) - depth; q = lambda d, x: np.c_[p - n * d, x]; P = [q(-1, z), q(inset - 1.4, z), q(inset, z - 1.4), q(inset + 3.4, bk(np.hypot(*p.T)) + 1)]
        M.add('wheel__rim', 'rim', np.concatenate(P), np.r_[up, up, side, side], np.r_[strip(i, i + m), strip(i + m, i + 2 * m), strip(i + 2 * m, i + 3 * m)])
def plug(M, x, r=33.8, mid='trim', ring='rim', screws=False):
    """flat motorsport cap in the bore"""
    lathe(M, 'wheel__cap', ring, fillet([(r, x - 14), (r, x, 1.6), (r - 6, x + .4, 1), (r - 7, x - 1.6)], 1, 1.2), 32); q = np.linspace(r - 7, .01, 3); lathe(M, 'wheel__cap', mid, np.c_[q, x - 1.6 + 1.6 * (1 - (q / (r - 7)) ** 2)], 32)
    if screws: rimbolts(M, r - 3.3, x + .2, 5, 1.9, 'steelbolt')
def track(M, z, wins, pts, lip, t=28, sig=2., hub=None, low=None, seat=13.6, pockets=(), a0=UP, capx=None, capr=34.2, lipmat='rim', mid='trim', ring='rim', screws=False, valve_at=UP + math.pi, **kw):
    """pts: front profile up to where the lip starts; lip: (r, x) points from there to the flange; hub: (opening, profile) sinks the bolt face into a bowl of its own; low: (inner radius, x, rise) of the ledge"""
    fr = Prof(pts, sig); bk = back_of(z, fr, t); ro = pts[-1][0]; xs = z.et + 13; rw = max(np.hypot(*np.array(w.exterior.coords).T).max() for w in wins); xb = float(bk(rw)); r0 = low[0] if low else rw + 1; bolt = seats(xs, seat, a0) if seat else []; kw = dict(dict(edge=3., crown=0, cw=12, mx=18., grid=14., tol=.2, draft=4., arcs=(0, 45, 90), n_out=72), **kw); n0 = len(M.p.get(('wheel__rim', 'rim'), [])); hf = Prof(hub[1], 1.5) if hub else fr
    face(M, 'wheel__rim', 'rim', wins + ([hub[0]] if hub else []), fr, bk, capr, ro, pockets=([] if hub else bolt) + list(pockets), **kw); refine(M, n0, fr)
    n1 = len(M.p[('wheel__rim', 'rim')])
    if hub: face(M, 'wheel__rim', 'rim', [], hf, bk, capr, hub[1][-1][0], pockets=bolt, edge=2., crown=0, cw=8, grid=12., tol=.2, arcs=(0, 45, 90), back_side=False); refine(M, n1, hf)
    x = float(hf(capr)); lathe(M, 'wheel__rim', 'rim', [(capr, x - 12), (capr, x)], 48); lathe(M, 'wheel__rim', 'rim', [(BORE, z.et + 12), (BORE, z.et)], 48)
    if low: ledge(M, r0, low[1], rw, low[2], xb)
    barrel(M, z, (ro, float(fr(ro))), xb, r_from=r0 + 1.5, lip=lipmat, dish=lip, n=72); bolts(M, xs, a0); plug(M, x + 1 if capx is None else capx, capr - .4, mid, ring, screws); valve(M, r0 - 5, xb - 7, valve_at); return fr
def openings(r0, r1, spokes, ri, ro, ra=None, rm=150):
    """windows with their own corner radius towards the hub (ri; ra: for those that start further out, in the fork of a spoke) and towards the rim (ro)"""
    out = []
    for w in polys(disc(r1).difference(disc(r0)).difference(unary_union(spokes))): k = ra if ra and np.hypot(*np.array(w.exterior.coords).T).min() > r0 + 2 else ri; out += polys(rounded(w, k).union(rounded(w, ro).difference(disc(rm))))
    return out
def sector(r0, r1, w0, w1, a, rc): return rounded(Polygon(rot([(r0, -w0 / 2), (r1, -w1 / 2), (r1 + w1 * .06, 0), (r1, w1 / 2), (r0, w0 / 2)], a)), rc)   # hub pocket
def slot(r0, r1, r, a): return LineString([r0 * ang(a), r1 * ang(a)]).buffer(r, quad_segs=12)
def mark(M, fr, a, r0, r1, w, off=.4):
    """painted field across a spoke"""
    k = 16; r = np.linspace(r0, r1, k); s = np.linspace(-.5, .5, 5); P = rot(np.concatenate([np.c_[r, np.interp(r, [r0, r1], w) * q] for q in s]), a); i = (np.arange(4)[:, None] * k + np.arange(k - 1)).ravel(); M.add('wheel__rim', 'accent', np.c_[P, fr.at(P) + off], np.c_[-fr.grad(P), np.ones(len(P))], np.r_[np.c_[i, i + 1, i + k + 1], np.c_[i, i + k + 1, i + k]])

# 1  six thick forged spokes, arched, that drop onto the rim
def sixth(M, z, crest, ring, lip, lipmat='rim', red=True):
    S, e = z.S, z.et; h = e + 28; d = crest - h; rw = S - 15; q = lambda s: 84 + s * (S - 26 - 84)
    sp = fan(6, lambda a: spoke([(56, 0, 88), (84, 0, 60), (q(.2), 0, 50), (q(.55), 0, 43 + z.k), (S - 26, 0, 41 + z.k), (S - 8, 0, 42 + z.k)], a))
    wins = openings(86, rw, sp, 15, 9); pts = [(0, h + .26 * d), (76, h + .26 * d), (84, h + .36 * d), (q(.2), h + .56 * d), (q(.5), h + .84 * d), (q(.8), crest), (S - 25, crest - 1), (S - 17, ring), (S - 7, ring)]
    fr = track(M, z, wins, pts, lip, t=30, low=(rw - 9, ring - 10, 1), hub=(disc(76), [(0, h - 4), (42, h - 4), (52, h - 5), (64, h + .04 * d), (74, h + .2 * d), (80, h + .23 * d)]), edge=3.4, draft=5, lipmat=lipmat, valve_at=UP + math.pi * 7 / 6); step(M, fr, back_of(z, fr, 30), wins, 9, 2.6)
    if red: mark(M, fr, UP - TAU / 6, 92, q(.72), (49, 35))
def te37(M, z): X, S, F = z.X, z.S, z.F; sixth(M, z, X - 6, X - 21, [(S - 4.5, X - 20, 0), (S - 3.5, X - 9, 3), (S + 6, X - 5, 3.5)])
def te37v(M, z): X, S, W = z.X, z.S, z.W; r = z.et + 40; sixth(M, z, r + 9, r, [(S - 6.5, r + 1, 3.5), (S - 4.5, W - 3, 3.5), (S + 2, W + 4, 3), (S + 5, X - 3.5, 3)], 'machined', False)
# 3  ten thin forged spokes that grow out of a star around the hub
def ce28(M, z):
    S, e, X = z.S, z.et, z.X; h = e + 36; d = X - 6 - h; rw = S - 12; q = lambda s: 84 + s * (S - 24 - 84); ring = X - 16
    sp = fan(10, lambda a: spoke([(80, 0, 66), (92, 0, 56), (100, 0, 45.5), (110, 0, 37), (126, 0, 28.5), (152, 0, 22), (S - 30, 0, 18.5), (S - 6, 0, 19)], a)); star = rounded(unary_union([disc(71)] + fan(10, lambda a: Polygon(rot([(66, -13), (88, -2), (88, 2), (66, 13)], a)))), 2, 1)
    track(M, z, openings(95, rw, sp, 8, 6), [(0, h), (76, h), (q(.12), h + .24 * d), (q(.35), h + .62 * d), (q(.6), h + .9 * d), (q(.8), X - 6), (S - 24, X - 7), (S - 15, ring), (S - 7, ring)], [(S - 4, X - 15, 0), (S - 3, X - 9, 3), (S + 7, X - 4, 3.5)], hub=(star, [(0, h - 14), (50, h - 14), (66, h - 10), (74, h - 7), (88, h - .5), (95, h - .5)]), low=(rw - 7, ring - 8, 1), t=26, edge=2.6, valve_at=UP + math.pi * 1.1)
# 4  six twin spokes in a flat face, wide plain lip
def rpf1(M, z):
    S, e, X, F = z.S, z.et, z.X, z.F; k = S / 228.2; rw = S - 27; h = e + 31; x = max(X - 34, h + 6); sp = []
    for i in range(6):
        a = UP + (i + .5) * TAU / 6; hole = rounded(Polygon(rot([(80, -16), (100, -17.5), (rw + 9, -20.5), (rw + 9, 20.5), (100, 17.5), (80, 16)], a)).intersection(disc(rw)).difference(disc(87)), 2); sp.append((a, hole))
    wins = openings(86, rw, [spoke([(56, 0, 100), (70, 0, 88), (80, 0, 77), (100, 0, 67), (120, 0, 63), (150, 0, 61), (rw + 6, 0, 64)], a) for a, _ in sp], 11, 7) + [rounded(w, 15.5).union(rounded(w, 6).difference(disc(150))) for _, w in sp]
    track(M, z, wins, [(0, h), (76, h), (100, h + 2), (rw - 20, x - 1), (rw, x), (S - 17, x + 1)], [(S - 15.5, x + 5.5, 1.2), (S - 9, x + 8, 3), (S - 3, X - 9, 2), (S + 3, X - 7, 1.2), (S + 5, X - 3.5, 1.5)], hub=(disc(76), [(0, h - 5), (80, h - 5)]), t=27, edge=2.8, crown=.7, cw=8, draft=5)
# 5  twelve blades with a brace ring in front of the rim
def nt03(M, z):
    S, e, X = z.S, z.et, z.X; h = e + 33; rw = z.rw; d = X - 11 - h; sp = fan(12, lambda a: spoke([(76, 0, 52), (90, 0, 35), (104, 0, 23), (128, 0, 14.5), (160, 0, 10.5), (rw - 8, 0, 8.5), (rw + 5, 0, 12)], a), UP + TAU / 24); a0 = UP
    pk = [(sector(41, 80, 26, 42, a0 + k * TAU / 5, 8), e + 13, 2.5) for k in range(5)] + [(sector(42, 78, 16, 28, a0 + (k + .5) * TAU / 5, 7.5), h - 13, 3.) for k in range(5)]
    track(M, z, openings(92, rw, sp, 9, 6), [(0, h - 1), (70, h - 1), (88, h), (R(z, .4), h + .42 * d), (R(z, .8), h + .92 * d), (rw - 4, X - 11), (S - 3, X - 10)], [(S + 1, X - 9, 2), (S + 4, X - 3, 3)], low=(S - 29, X - 34, 13), t=30, edge=2.4, seat=None, pockets=pk, ring='steelbolt', mid='rim', screws=True, capx=h + 2)
    r = S - 43; x = X - 21; lathe(M, 'wheel__rim', 'rim', fillet([(r - 3.4, x - 13), (r - 3.4, x, 2.6), (r + 3.4, x, 2.6), (r + 3.4, x - 13)], 1, .9), 64)
# 6  five spokes with a stepped edge, ribs around the hub
def rp03(M, z):
    S, e, X = z.S, z.et, z.X; h = e + 38; rw = S - 13; d = X - 10 - h; a0 = UP + math.pi / 5; sp = fan(5, lambda a: spoke([(60, 0, 108), (84, 0, 80), (104, 0, 60), (135, 0, 46), (R(z, .8), 0, 38), (rw + 4, 0, 34 + 2 * z.k)], a)); pk = []
    for k in range(5): pk += [(sector(43, 79, 20, 37.5, a0 + k * TAU / 5, 4), e + 13, 2.5)] + [(sector(43, 79, 12.5, 25.5, a0 + (k + .5 + s * .1465) * TAU / 5, 4), e + 16, 2.5) for s in (1, -1)]
    wins = openings(91, rw, sp, 46, 9, rm=135); fr = track(M, z, wins, [(0, h - 4), (74, h - 3), (88, h), (R(z, .35), h + .5 * d), (R(z, .75), h + .94 * d), (rw, X - 10), (S - 6, X - 10)], [(S - 2, X - 9.5, 2), (S, X - 5.5, 2), (S + 5, X - 5, 2), (S + 7, X - 2, 2)], low=(rw - 11, X - 28, 2), t=32, edge=2.6, seat=None, pockets=pk, a0=a0, screws=True, ring='steelbolt', capx=h - 1); step(M, fr, back_of(z, fr, 32), wins, 7, 5)
# 7  eight split spokes, straight, parallel windows between them
def arc8(M, z):
    S, e, X = z.S, z.et, z.X; rw = z.rw; h = e + 45; sp = []; t = math.radians(16.1); d = X - 4 - h
    for k in range(8):
        a = UP + (k + .5) * TAU / 8
        for s in (1, -1): p, q = np.array([90, s * 3]), rw * np.array([math.cos(t), s * math.sin(t)]) * 1.03; u = unit(q - p); n = np.array([-u[1], u[0]]); L = np.linalg.norm(q - p); c = [(p - u * 22, 8), (p, 6.8), (p + u * 40, 6.2), (p + u * (L - 14), 5), (q, 9)]; sp.append(Polygon(rot([x + n * w for x, w in c] + [x - n * w for x, w in c[::-1]], a)))
    track(M, z, openings(86, rw, sp, 22, 4.5, 6, 120), [(0, h), (80, h), (R(z, .3), h + .34 * d), (R(z, .7), h + .75 * d), (S - 3, X - 4)], [(S + 6, X - 1.5, 6)], hub=(disc(79), [(0, e + 30), (38, e + 30), (43, e + 24), (72, e + 25), (82, e + 28)]), low=(rw - 15, X - 24, 3), t=32, edge=2.6, draft=5.5)
# 8  seven split spokes, the arms bend like a wishbone
def ec7(M, z):
    S, e, X = z.S, z.et, z.X; rw = z.rw; h = e + 44; sp = []; a0 = UP; o = rw * math.sin(TAU / 28)
    for k in range(7):
        for s in (1, -1): sp.append(spoke([(70, s * 12, 32), (95, s * 12, 28), (115, s * 14.5, 22.5), (135, s * 21.5, 17), (160, s * 32, 14), (R(z, .77), s * (o - 7.5), 12.5), (rw, s * o, 12), (rw + 6, s * (o + 1), 16)], UP + k * TAU / 7))
    track(M, z, openings(89, rw, sp, 16, 6, 7), [(0, e + 23), (44, e + 23), (60, e + 32), (80, h - 2), (R(z, .25), h + .22 * (X - 3 - h)), (R(z, .65), h + .66 * (X - 3 - h)), (S - 3, X - 3)], [(S + 6, X - 2, 5)], low=(rw - 12, X - 26, 4), t=32, seat=None, pockets=[(slot(60, 74, 13, a0 + k * TAU / 5), e + 13, 2.) for k in range(5)], edge=3.4, crown=.7, cw=9, draft=5, capx=e + 27)
# 9  fifteen thin spokes that run on to the edge of the rim
def rs05(M, z):
    S, e, X = z.S, z.et, z.X; rw = z.rw; h = e + 34; sp = fan(15, lambda a: spoke([(80, 0, 26), (94, 0, 20), (112, 0, 13), (140, 0, 9.5), (rw - 12, 0, 7), (rw + 6, 0, 9)], a))
    track(M, z, openings(88, rw + 1, sp, 7, 5), [(0, h), (80, h + 1), (R(z, .3), h + .34 * (X - 3 - h)), (R(z, .7), h + .74 * (X - 3 - h)), (S - 2, X - 3)], [(S + 7, X - 1.5, 5)], low=(rw - 20, X - 15, 7), hub=(disc(77), [(0, h - 4), (45, h - 4), (51, h - 9), (72, h - 8), (80, h - 7)]), t=28, edge=2.2, capr=38)
# 10  five split spokes, curved, deep
def kiwami(M, z):
    S, e, X = z.S, z.et, z.X; rw = z.rw; h = e + 38; sp = []; o = rw * math.sin(math.radians(13.4))
    for k in range(5):
        for s in (1, -1): sp.append(spoke([(70, s * 22, 36), (90, s * 27, 29), (105, s * 32, 24), (125, s * 37, 20.5), (150, s * 41.5, 18.5), (R(z, .75), s * (o - 6), 17), (rw + 5, s * (o - 1), 18)], UP + k * TAU / 5))
        sp.append(spoke([(60, 0, 50), (97, 0, 50)], UP + k * TAU / 5))
    a0 = UP + math.pi / 5; track(M, z, openings(86, rw, sp, 9, 8, 15), [(0, h), (78, h), (R(z, .3), h + .30 * (X - 4 - h)), (R(z, .7), h + .74 * (X - 4 - h)), (S - 4, X - 4)], [(S - 1, X - 4, 1), (S + 1, X - 1.5, 1.5), (S + 6, X - 1.5, 2)], hub=(disc(77), [(0, e + 27), (74, e + 27), (81, e + 27)]), low=(rw - 13, X - 24, 3), t=30, edge=3.6, crown=.7, cw=8, a0=a0)

T17, T18 = '225/45 R17', '225/40 R18'
S = {
 'te37': (te37, 'Volk TE37 style', ['bronze', 'graphite', 'white', 'black', 'silver', 'gold'], {17: (8.5, 40, T17), 18: (8.5, 36, T18)}, 'Six thick forged spokes, one with a red field.'),
 'te37v': (te37v, 'Volk TE37V style', ['silver', 'bronze', 'graphite', 'black', 'white'], {18: (8.5, 35, T18, (9.5, 35, '255/35 R18'))}, ''),
 'ce28': (ce28, 'Volk CE28N style', ['bronze', 'graphite', 'white', 'silver', 'black', 'gold'], {17: (8.5, 36, T17), 18: (8.5, 38, T18)}, 'Ten thin forged spokes from a star around the hub.'),
 'rpf1': (rpf1, 'Enkei RPF1 style', ['silver', 'black', 'graphite', 'gold', 'white'], {17: (8, 45, T17), 18: (8.5, 40, T18)}, 'The 18 is sold in 5x120 with ET 40.'),
 'nt03': (nt03, 'Enkei NT03+M style', ['silver', 'graphite', 'black', 'white'], {18: (8.5, 38, T18)}, 'Sold in 5x120 with ET 38.'),
 'rp03': (rp03, 'Enkei RP03 style', ['graphite', 'silver', 'bronze', 'black', 'white'], {17: (8, 45, T17), 18: (8.5, 38, T18)}, ''),
 'arc8': (arc8, 'Apex ARC-8 style', ['graphite', 'silver', 'black', 'gold', 'bronze'], {17: (8.5, 40, '235/45 R17'), 18: (9, 42, '235/40 R18')}, 'Made for BMW: 5x120 and the right bore, no rings needed.'),
 'ec7': (ec7, 'Apex EC-7 style', ['graphite', 'silver', 'black', 'gold'], {18: (8.5, 35, T18, (9.5, 35, '255/35 R18'))}, ''),
 'rs05': (rs05, 'Enkei RS05RR style', ['graphite', 'silver', 'black', 'white'], {18: (8.5, 40, T18)}, 'Fifteen thin spokes.'),
 'kiwami': (kiwami, 'Work Emotion CR Kiwami style', ['silver', 'white', 'bronze', 'black', 'graphite'], {18: (8.5, 38, T18, (9.5, 38, '255/35 R18'))}, 'Concave: the wider, the deeper.'),
}
LIP = set(); KINDS = {f: ['multi'] for f in ('ce28', 'nt03', 'arc8', 'rs05')}
TIGHT = {('te37v', 18): 'Rear arches need rolling, and camber.', ('ec7', 18): 'Rear arches need rolling, and camber.', ('arc8', 18): 'Wide in front: check the strut.'}
if __name__ == '__main__': build(S, sys.argv[1:], LIP, KINDS, TIGHT)
