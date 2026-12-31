"""Rally wheels, OZ and BMW M styles: glb + json in static/kit/.   python3 -P tools/kit/wheels_rally.py [id-prefix ...]
Outlines are measured on photos of the real wheels: radius as a share of the flange radius F, half width of a window in degrees."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from wheels import *

def win(F, half, a, rc=4):
    """window symmetrical about the angle a. half: [(radius / F, half angle in degrees)] from the hub outwards; starts at angle 0 for a round bottom"""
    r, t = np.array(half, float).T; t = np.radians(t); p = np.c_[r * F * np.cos(t), r * F * np.sin(t)]
    if half[0][1] == 0: p = np.r_[p[:0:-1] * [1, -1], p]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; c = PchipInterpolator(s, p)(np.linspace(0, s[-1], 180)) if len(half) > 2 else p; e = np.linspace(t[-1], -t[-1], 24)[1:-1]; top = r[-1] * F * np.c_[np.cos(e), np.sin(e)]
    return rounded(Polygon(rot(np.r_[c, top] if half[0][1] == 0 else np.r_[c, top, c[::-1] * [1, -1]], a)), rc)
def walls(M, m, k, F, bk, foot, draft):
    """the sides of the first k windows of the face m, denser towards the rim so that they follow the lip. foot(r): slope of the floor at the hub end"""
    for j, (P, N, T) in enumerate(m.p.pop(('wheel__rim', 'wall'), [])):
        if j >= k: M.add('wheel__rim', 'rim', P, N, T); continue
        n = len(P) // 3; p, u = P[:n], -N[:n]; r = np.hypot(*p[:, :2].T); i = np.arange(n); nx = np.roll(i, -1); c = np.where(np.maximum(r, r[nx]) > .84 * F, np.ceil(abs(r[nx] - r) / 7), 1).clip(1).astype(int); a = np.repeat(i, c); f = np.concatenate([np.arange(q) / q for q in c])[:, None]
        p = p[a] * (1 - f) + p[nx[a]] * f; u = unit(u[a] * (1 - f) + u[nx[a]] * f); r = np.hypot(*p[:, :2].T); z = bk(r); b = np.c_[p[:, :2] - u[:, :2] * draft + p[:, :2] * (foot(r) * (p[:, 2] - z) / r)[:, None], z]; w = unit(np.cross(np.c_[-u[:, 1], u[:, 0], 0 * z], b - p)); w = w * np.sign(-(w * u).sum(1))[:, None]; i = np.arange(len(p)); M.add('wheel__rim', 'rim', np.r_[p, b], np.r_[w, w], strip(i, i + len(p)))
def cast(M, z, wins, pts, ramp, t=30, xs=13, a0=UP, mat='rim', foot=lambda r: 0 * r, draft=3, r_in=34.2, r_out=None, low=None, bowl=None, capx=None, capk='dome', mid='rim-dark', bolt='steelbolt', va=-UP, soft=False, **kw):
    """one-piece wheel. ramp: the slope between the inner barrel and the lip, seen through the windows (soft: one smooth curve); where pts dips under it the spokes run out in the lip.
    low: (r, x) of a second, lower face for the hub, with the bolts. bowl: turned wall from there up to the face"""
    r_out = r_out or z.F - 5; cr = 34.2; r_in = bowl[-1][0] if bowl else r_in; fr = Prof(pts); fl = Prof(low) if low else fr; rp = Prof([p[:2] for p in ramp], 1.5 if soft else 1); b = back_of(z, fr, t); up = 5 if low and not bowl else 0; st = seats(z.et + xs, a0=a0)
    bk = lambda r: np.minimum(np.where(np.asarray(r) > z.rw - 2, np.maximum(b(r), rp(r) - 2.5), b(r) + up * (1 - ss(78, 110, r))), fr(r) - .5); m = Mesh()
    face(m, 'wheel__rim', mat, wins, fr, bk, r_in, r_out, pockets=st if r_in == cr and not low else [], wall_mat='wall', n_in=72, n_out=90, draft=draft, **kw); walls(M, m, len(wins), z.F, bk, foot, draft)
    for k, l in m.p.items(): M.p.setdefault(k, []).extend(l)
    if low:
        r1 = low[-1][0]; x1 = float(fl(r1)); face(M, 'wheel__rim', 'rim', [], fl, back_of(z, fl, 14), cr, r1, pockets=st, edge=1.2, crown=0, tol=.3, grid=13, back_side=not bowl, n_out=72); lathe(M, 'wheel__rim', 'rim', fillet(bowl or [(r1, x1), (r1 + 1.5, x1 - 1.5, 1), (r1 + 1.5, x1 - 14)], 3.9, .3), 72)
    if capk: x = float(fl(cr)); lathe(M, 'wheel__rim', 'rim', [(cr, x - 12), (cr, x)], 48); cap(M, x + 2 if capx is None else capx, cr - .4, capk, 'rim', mid)
    lathe(M, 'wheel__rim', 'rim', [(BORE, z.et), (BORE, z.et + 12)], 48); barrel(M, z, (ramp[0][0] - 1, ramp[0][1] - 7), ramp[0][1] - 6, n=90, dish=[(r, float(rp(r)), 0) for r in ramp[0][0] + (ramp[-1][0] - ramp[0][0]) * np.linspace(0, 1, 11)] if soft else [p if len(p) > 2 else (*p, 3) for p in ramp]); bolts(M, z.et + xs, a0, mat=bolt); valve(M, z.rw - 8, ramp[0][1] - 11, va)
def flat(z, r):
    """ramp of a wheel with a flat flange that starts at the radius r"""
    return [(z.rw - 4, z.X - 34), (z.rw + 1, z.X - 26), (r + 2, z.X - 10), (z.F - 6, z.X - 5), (z.F - 5, z.X - .9, 0)]
def fields(z, r):
    """the same with shallow fields on the flange: the spokes run over it to the edge"""
    return [(z.rw - 4, z.X - 34), (z.rw + 1, z.X - 25), (r - 1.5, z.X - 10), (r, z.X - 3.6), (z.F - 7.5, z.X - 3.4), (z.F - 5, z.X - 3, 0)]
def pins(M, x):
    """the five small holes between the bolts of a BMW wheel"""
    for k in range(5): lathe(M, 'wheel__rim', 'trim', [(.01, x + .5), (4.6, x + .5), (5.4, x - 1)], 12, 58 * ang(UP + (k + .5) * TAU / 5))
def bars(M, st, a, b=1.8):
    """straight bar with flat facets on top of a face. st: [(r, width, top, bottom)]"""
    q = [np.array([[r, -w / 2, y], [r, -w / 2, x - b], [r, b - w / 2, x], [r, w / 2 - b, x], [r, w / 2, x - b], [r, w / 2, y]]) for r, w, x, y in st]; o = np.array([(st[0][0] + st[-1][0]) / 2, 0, min(s[3] for s in st) - 40.])
    f = [(A[i], A[i + 1], B[i + 1], B[i]) for A, B in zip(q[:-1], q[1:]) for i in range(5)] + [(e[i], e[i + 1], e[4 - i], e[5 - i]) for e in (q[0], q[-1]) for i in (0, 1)]
    for v in f: v = np.array(v); n = unit(np.cross(v[2] - v[0], v[3] - v[1])); n = n * np.sign(n @ (v.mean(0) - o)); M.add('wheel__rim', 'rim', np.c_[rot(v[:, :2], a), v[:, 2]], [[*rot(n[:2], a), n[2]]] * 4, [(0, 1, 2), (0, 2, 3)])

# 1  silver wheel with five V pairs of spokes, under a bolted-on aero ring in the colour of the car
def aeroring(M, z):
    F, X = z.F, z.X; h = z.et + 27; r1, r2 = .52 * F, .67 * F; xr = X - 9; w = [win(F, q, UP + math.radians(c) + k * TAU / 5, 6) for k in range(5) for q, c in (([(.5, 6), (.68, 13.2), (.8, 15.9), (.912, 17.3)], 0), ([(.5, 22), (.68, 17.7), (.8, 15.5), (.912, 14.4)], 36))]
    cast(M, z, w, [(0, xr - 9), (.5 * F, xr - 9), (.68 * F, xr - 4), (.85 * F, X - 2), (.93 * F, X - .9), (.945 * F, X - .9)], flat(z, .912 * F)[:3] + [(.94 * F, X - 5), (.945 * F, X - .9, 0), (.953 * F, X - .9, 0), (.956 * F, X - 2.8, 0), (.962 * F, X - 2.8, 0), (.965 * F, X - .7, 0)], r_in=.42 * F, r_out=.945 * F, edge=1.7, crown=1.2, cw=7, tol=.35, mx=50, grid=17, arcs=(0, 40, 90), capk=None, bolt='trim')
    L = lambda m, q, n: lathe(M, 'wheel__rim', m, fillet(q), n); L('trim', [(z.rw - 7.5, X - 37), (.912 * F - 6, X - 33), (.912 * F - 2.6, X - 9, 0), (.912 * F + 2, X - 8.5)], 90); L('paint', [(r1 - 1, xr - 5), (r1 - 1, xr, 1.2), (r1 + 1.5, xr, 0), (r2 - 2.5, xr, 0), (r2, xr, 1.2), (r2, xr - 9)], 90)
    rb = max(.325 * F, 78); L('trim', [(33, h), (rb - 5, h, 5), (rb - 1, xr - 7, 4), (rb + 4, xr - 4.5, 3), (r1 - .8, xr - 1.4)], 72); L('trim', [(.01, h + 15), (22, h + 14, 5), (32, h + 11, 4), (33.6, h - 2)], 40)

# 2  five wide spokes in a ring of twenty vents
def turbomac(M, z):
    F, X = z.F, z.X; h = z.et + 20; rb = max(.35 * F, 84); w = [win(F, [(.765, 7.4), (.93, 7.7)], UP + (k + .5) * TAU / 20, .02 * F) for k in range(20)] + [win(F, [(.38, 0), (.72, 25)], UP + (k + .5) * TAU / 5, .042 * F) for k in range(5)]
    cast(M, z, w, [(0, X - 6.5), (rb, X - 6.5), (.45 * F, X - 5), (.7 * F, X - 2.5), (.94 * F, X - .9), (F - 5, X - .9)], flat(z, .93 * F), t=26, edge=2.2, crown=0, cw=6, capx=h + 5, mid='rim', tol=.36, mx=60, grid=16, arcs=(0, 38, 90), low=[(0, h), (76.5, h)], bowl=[(76.5, h), (78, h, 2), (rb - 1.5, X - 6.5, 4), (rb + 1, X - 6.5)])

# 3  fifteen thin spokes on a hub ring, deep bowl for the bolts
def superturismo(M, z):
    F, X = z.F, z.X; h = z.et + 17; hr = min(h + 26, X - 14); r0 = max(.378 * F, 89); rb = r0 - 7.5; w = [win(F, [(r0 / F, 6.6), (.43, 7.5), (.5, 8.7), (.6, 9.6), (.7, 10.1), (.975, 10.6)], UP + (k + .5) * TAU / 15, 4.5) for k in range(15)]
    cast(M, z, w, [(0, hr), (r0, hr), (.5 * F, hr + .35 * (X - hr)), (.75 * F, X - 4), (.93 * F, X - .8), (F - 2.5, X - .6)], fields(z, .925 * F), edge=1.8, crown=2, cw=7, capx=h + 5, mid='carbon', arcs=(0, 38, 90), tol=.35, mx=50, grid=15, r_out=F - 2.5, foot=lambda r: .35 * (1 - ss(r0, .5 * F, r)), low=[(0, h), (76.5, h)], bowl=[(76.5, h), (77.5, h, 2), (rb - 2, hr, 3), (rb, hr)])

# 4  flat disc, fifteen facetted bars that lie over its edge
def ozrally(M, z):
    F, X = z.F, z.X; h = z.et + 20; xd = X - 11; rb = max(.345 * F, 84); w = [win(F, [(.675, 7.8), (.915, 8.6)], UP + (k + .5) * TAU / 15, 5) for k in range(15)]
    cast(M, z, w, [(0, xd - 1.5), (rb, xd - 1.5), (.55 * F, xd), (.7 * F, xd), (.9 * F, xd - 1), (.95 * F, X - 7), (F - 7, X - 5), (F - 5, X - 5)], flat(z, .915 * F)[:3] + [(F - 6, X - 8), (F - 5, X - 5, 0)], t=24, edge=1.6, crown=0, cw=6, capx=h + 5, mid='carbon', arcs=(0, 45, 90), tol=.3, mx=50, grid=15, low=[(0, h), (76.5, h)], bowl=[(76.5, h), (77.5, h, 2), (rb - 3, xd - 1.5, 5), (rb + 1, xd - 1.5)])
    for k in range(15): bars(M, [(.555 * F, .068 * F, xd + 2.6, xd - 14), (.765 * F, .108 * F, xd + 9.4, xd - 14), (.965 * F, .104 * F, X - 2.2, X - 14)], UP + k * TAU / 15)

# 5  eleven spokes, wide at the hub and thin at a broad flat flange
def turini(M, z):
    F, X = z.F, z.X; h = z.et + 18; hr = min(h + 22, X - 9); r0 = max(.41 * F, 91); rb = r0 - 9; u = lambda q: (r0 + (q - .41) / .53 * (.94 * F - r0)) / F
    w = [win(F, [(r0 / F, 0), (u(.42), 3.6), (u(.45), 6.4), (u(.5), 9), (u(.6), 11.4), (u(.7), 12.6), (u(.8), 13.4), (u(.94), 13.9)], UP + (k + .5) * TAU / 11, 5) for k in range(11)]
    cast(M, z, w, [(0, hr), (r0, hr), (.6 * F, hr + .5 * (X - hr)), (.88 * F, X - 1.5), (.94 * F, X - .9), (F - 5, X - .9)], flat(z, .94 * F), edge=2.4, crown=1.4, cw=10, capx=h + 5, tol=.25, arcs=(0, 38, 90), foot=lambda r: .3 * (1 - ss(r0, .55 * F, r)), low=[(0, h), (76.5, h)], bowl=[(76.5, h), (77.5, h, 2), (rb - 3, hr, 4), (rb, hr)])

# 6  twelve thin spokes in six pairs
def ultraleggera(M, z):
    F, X = z.F, z.X; h = z.et + 18; hr = min(h + 22, X - 16); r0 = max(.37 * F, 88) / F; rb = r0 * F - 6; A = [win(F, [(r0, 8), (.41, 10.8), (.45, 12.6), (.5, 14.2), (.6, 15.6), (.7, 16.3), (.975, 17.2)], UP + (k + .5) * TAU / 6, 4.5) for k in range(6)]
    B = [win(F, [(r0 + .02, 0), (r0 + .03, 1.4), (.45, 5), (.5, 7), (.6, 8.6), (.7, 9.4), (.8, 9.9), (.975, 10.6)], UP + k * TAU / 6, 2.6) for k in range(6)]
    cast(M, z, A + B, [(0, hr), (r0 * F, hr), (.5 * F, hr + .3 * (X - hr)), (.78 * F, X - 5), (.93 * F, X - .8), (F - 2.5, X - .6)], fields(z, .925 * F), edge=1.8, crown=2.2, cw=8, capx=h + 5, mid='carbon', arcs=(0, 38, 90), tol=.25, grid=14, r_out=F - 2.5, foot=lambda r: .45 * (1 - ss(r0 * F, .5 * F, r)), low=[(0, h), (76.5, h)], bowl=[(76.5, h), (77.5, h, 2), (rb - 2, hr, 3), (rb, hr)])

# 7  domed disc with a deep bowl and twenty slots
def compomotive(M, z):
    F, X = z.F, z.X; h = z.et + 18; q = [(.67, 7.4), (.92, 7.4)]; rb = .6 * F; w = [rounded(win(F, q, a, .036 * F).union(win(F, q, a, .012 * F).difference(disc(.8 * F))), 2.5) for a in (UP + (k + .5) * TAU / 20 for k in range(20))]
    cast(M, z, w, [(0, X - 2.8), (rb, X - 2.8), (.93 * F, X - .9), (F - 5, X - .9)], flat(z, .92 * F), t=20, edge=2, crown=0, cw=6, capx=h + 4, capk='cup', arcs=(0, 38, 90), tol=.3, mx=50, low=[(0, h), (76.5, h)], bowl=[(76.5, h), (.35 * F, h, 8), (.435 * F, X - 5.5, 22), (rb, X - 2.8)])

# 8  M double spoke 135: ten pairs of thin blades that widen into the lip
def bmw135(M, z):
    F, X = z.F, z.X; h = z.et + 32; D = X - h; w = [win(F, [(.328, 0), (.332, 3), (.345, 6), (.37, 8.3), (.4, 9.8), (.45, 11.4), (.5, 12.4), (.6, 13.1), (.7, 13.1), (.8, 12.8), (.9, 12.1), (.985, 11.4)], UP + (k + .5) * TAU / 10, 2) for k in range(10)]
    w += [win(F, [(.385, 2.6), (.40, 3.6), (.45, 3.7), (.5, 3.3), (.6, 2.55), (.7, 2.05), (.8, 1.8), (.9, 1.9), (.985, 2.3)], UP + k * TAU / 10, 2) for k in range(10)]
    cast(M, z, w, [(0, h - 3), (70, h - 3), (82, h - 2.5), (.5 * F, h + .26 * D), (.7 * F, h + .60 * D), (.88 * F, X - 4), (.94 * F, X - 2), (.965 * F, X - 1.5), (.98 * F, X - 2.5), (F - 2.5, X - 5)], [(z.rw - 4, X - 36), (.93 * F, X - 23), (.952 * F, X - 11), (.97 * F, X - 4), (F - 5, X - 1.6)],
         edge=1.7, crown=2.2, cw=8, capx=h - 1, mid='trim', arcs=(0, 38, 90), tol=.35, mx=44, grid=15, r_out=F - 2.5, foot=lambda r: (.85 - .3 * ss(.33 * F, .39 * F, r) - .55 * ss(.38 * F, .55 * F, r)) * ss(74, 80, r), va=UP + TAU * .45, soft=True); pins(M, h - 3)

# 9  M double spoke 313: five pairs, diamond cut face, painted flanks, bolts in the foot of the pair
def bmw313(M, z):
    F, X = z.F, z.X; h = z.et + 35; D = X - h; sl = [(.26, 15), (.3, 14.6), (.35, 12.4), (.4, 10.4), (.5, 7.8), (.6, 6.2), (.7, 5.2), (.8, 4.5), (.9, 4.1), (.974, 4)]
    w = [win(F, [(.322, 0), (.325, 4), (.335, 7.5), (.35, 10.5), (.4, 16), (.45, 19.4), (.5, 21.9), (.6, 25), (.7, 27), (.8, 28.4), (.9, 29.3), (.974, 29.2)], UP + (k + .5) * TAU / 5, 5) for k in range(5)] + [rounded(win(F, sl, UP + k * TAU / 5, 4).union(disc(17.5, PCD * ang(UP + k * TAU / 5))), 4, 3) for k in range(5)]
    cast(M, z, w, [(0, h - 2), (70, h - 2), (84, h - 1), (.5 * F, h + .30 * D), (.7 * F, h + .62 * D), (.88 * F, X - 4), (.96 * F, X - .6), (F - 1.5, X + .2)], [(z.rw - 4, X - 36), (.905 * F, X - 29), (.925 * F, X - 25), (.955 * F, X - 13), (.975 * F, X - 5), (F - 5, X - 3, 0)],
         low=[(0, h - 11), (74, h - 11), (78.5, h - 8), (.336 * F, h - 7.5)], foot=lambda r: .75 * (1 - ss(.32 * F, .47 * F, r)) * ss(76, 80, r), mat='machined', edge=1.2, crown=1, cw=6, capx=h - 1, mid='trim', arcs=(0, 45, 90), tol=.3, mx=40, grid=14, draft=5, r_out=F - 1.5)
    q = np.linspace(0, 1, 6)[:, None]; b = np.linspace(-13, 13, 7); r = (.334 + (.068 + .035 * (b / 11) ** 2) * q) * F; x = h - 7.5 - 13 * q ** 1.5 + 0 * r; d = 19.5 * q ** .5 / (.075 * F) + 0 * r; i = np.arange(42).reshape(6, 7); i = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)   # sloped floor between the spokes of a pair
    for k in range(5): a = UP + k * TAU / 5 + np.radians(b); C, W = np.cos(a), np.sin(a); M.add('wheel__rim', 'rim', np.stack([r * C, r * W, x], -1), np.stack([d * C, d * W, 0 * d + 1], -1), np.r_[i[:, [0, 1, 2]], i[:, [0, 2, 3]]])
    pins(M, h - 2); lathe(M, 'wheel__rim', 'machined', fillet([(F - 1.5, X + .2), (F + .3, X - .4, 1), (F + .3, X - 5)]), 96)

# 10  M Y-spoke 359: eight flat Y-spokes, sixteen sharp tips on the lip
def bmw359(M, z):
    F, X = z.F, z.X; h = z.et + 36; D = X - h; w = [win(F, [(.332, 0), (.334, 4), (.342, 9), (.36, 13.6), (.385, 16), (.42, 16.8), (.46, 15.9), (.5, 14.6), (.55, 13), (.6, 11.9), (.7, 10.3), (.8, 9.1), (.9, 8.2), (.985, 8.1)], UP + k * TAU / 8, 5) for k in range(8)]
    w += [win(F, [(.512, 0), (.516, 1.6), (.53, 2.5), (.56, 3.8), (.6, 5.6), (.7, 8.9), (.8, 11.1), (.9, 12.6), (.985, 13.2)], UP + (k + .5) * TAU / 8, 2.5) for k in range(8)]
    cast(M, z, w, [(0, h - 2), (72, h - 2), (90, h - 1), (.5 * F, h + .33 * D), (.7 * F, h + .66 * D), (.88 * F, X - 4), (.94 * F, X - 2), (.965 * F, X - 1.5), (.98 * F, X - 2.5), (F - 2.5, X - 5)], [(z.rw - 4, X - 38), (.90 * F, X - 29), (.915 * F, X - 26), (.945 * F, X - 14), (.967 * F, X - 4.5), (F - 5, X - 1.6)],
         t=28, edge=2.2, crown=1.2, cw=9, capx=h, mid='trim', tol=.3, mx=44, grid=14, draft=4, arcs=(0, 38, 90), r_out=F - 2.5, soft=True); pins(M, h - 2)

S = {   # size: (width, et, tyre[, rear (width, et, tyre)])
 'aeroring': (aeroring, 'Aero ring', ['silver', 'graphite', 'black', 'white', 'gold', 'bronze'], {17: (8.5, 40, '225/45 R17'), 18: (8.5, 38, '225/40 R18')}, 'The ring takes the colour of the car. It bolts on to a normal wheel; the bolts stay free.'),
 'turbomac': (turbomac, 'fifteen52 Turbomac style', ['white', 'gold', 'silver', 'black', 'graphite'], {17: (7.5, 40, '225/45 R17'), 18: (8.5, 42, '225/40 R18')}, 'Also sold in 5x120.'),
 'superturismo': (superturismo, 'OZ Superturismo style', ['white', 'graphite', 'silver', 'black', 'bronze'], {17: (7.5, 40, '225/45 R17'), 18: (8, 45, '225/40 R18')}, ''),
 'oz-rally': (ozrally, 'OZ Rally Racing style', ['white', 'graphite', 'black', 'gold'], {17: (8, 40, '225/45 R17')}, 'The closed disc keeps stones off the brakes.'),
 'turini': (turini, 'Speedline Turini style', ['white', 'gold', 'silver', 'black', 'graphite'], {15: (7, 42, '205/60 R15'), 17: (8, 40, '225/45 R17')}, 'The real 17 inch for 5x120 has ET20 and stands 20 mm further out.'),
 'ultraleggera': (ultraleggera, 'OZ Ultraleggera style', ['bronze', 'white', 'graphite', 'black', 'silver'], {17: (8, 40, '225/45 R17'), 18: (8, 45, '225/40 R18')}, ''),
 'compomotive': (compomotive, 'Compomotive TH style', ['silver', 'white', 'gold', 'black', 'graphite'], {16: (7.5, 40, '205/55 R16'), 17: (8, 35, '225/45 R17')}, ''),
 'style-135': (bmw135, 'BMW style 135 M', ['silver', 'graphite', 'black'], {18: (8, 47, '225/40 R18', (8.5, 50, '255/35 R18'))}, 'Factory size of the E46.'),
 'style-313': (bmw313, 'BMW style 313 M', ['graphite', 'black', 'silver'], {18: (8, 34, '225/40 R18', (8.5, 37, '255/35 R18'))}, 'E90 wheel: sits about 13 mm further out than the factory 18 inch.'),
 'style-359': (bmw359, 'BMW style 359 M', ['silver', 'black', 'graphite'], {18: (8.5, 38, '225/40 R18', (9.5, 35, '255/35 R18')), 19: (8.5, 35, '225/35 R19', (9.5, 40, '255/30 R19'))}, ''),
}
LIP = set(); KINDS = {'aeroring': ['aero'], 'turbomac': ['aero', 'spoke'], 'superturismo': ['multi'], 'oz-rally': ['aero'], 'turini': ['multi'], 'ultraleggera': ['multi'], 'compomotive': ['aero'], 'style-135': ['multi'], 'style-313': ['spoke'], 'style-359': ['mesh', 'multi']}
TIGHT = {('style-359', 18): 'The M3 original is too wide for a normal body; these are narrower. Rear arches need rolling.', ('style-359', 19): 'The M3 original is too wide for a normal body; these are narrower. Very tight all the same.'}
if __name__ == '__main__': build(S, sys.argv[1:], LIP, KINDS, TIGHT)
