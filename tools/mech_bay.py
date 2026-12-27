# Run by mech.py in its namespace: engine and everything else in the bay
# ---- extra materials (clean but aged; the app's dirt shader works on top) and helpers for the bay
import mech_lib as ML
for _k, _n, _v in (
    ('cv', 'cover-black',      ((.020, .021, .024), 0, .36)),
    ('ap', 'plastic-aged',     ((.047, .0475, .049), 0, .62)),
    ('gp', 'plastic-grey',     ((.105, .108, .112), 0, .58)),
    ('gb', 'reservoir-black',  ((.014, .014, .016), 0, .24)),
    ('rb', 'cover-rib-alu',    ((.43, .43, .42), .55, .42)),
    ('bp', 'body-paint-bay',   ((.013, .014, .017), .20, .28)),
    ('sl', 'seal-rubber',      ((.040, .040, .041), 0, .78)),
    ('wt', 'washer-tank',      ((.47, .43, .28), 0, .50)),
    ('wf', 'washer-fluid',     ((.13, .27, .25), 0, .42)),
    ('rd', 'handle-red',       ((.46, .035, .018), 0, .45)),
    ('zn', 'zinc-cup',         ((.25, .24, .20), .45, .50)),
    ('ac', 'cast-aged',        ((.36, .345, .32), .70, .55)),
    ('bd', 'bolt-dull',        ((.27, .26, .25), .80, .46)),
    ('is', 'insulation-hose',  ((.40, .40, .39), .50, .62))):
    MATS[_n] = _v; ALIAS[_k] = _n
def ss(a, b, x):
    t = max(0, min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t)
# underside of the bonnet, sampled from body.blend: everything in the bay stays below it
HX = [0, .1, .2, .3, .4, .5, .55, .6, .65, .7, .74]; HY = [-1.95, -1.9, -1.85, -1.8, -1.7, -1.6, -1.5, -1.4, -1.3, -1.2, -1.1, -1.0]
HZ = [[.742, .756, .770, .785, .813, .841, .869, .894, .909, .924, .940, .952], [.736, .750, .764, .778, .807, .835, .860, .883, .898, .914, .929, .949], [.730, .744, .758, .772, .800, .824, .849, .872, .887, .903, .918, .940],
      [.723, .738, .752, .764, .789, .813, .837, .860, .876, .892, .907, .923], [.711, .728, .740, .753, .777, .801, .825, .849, .865, .881, .896, .912], [.698, .712, .727, .741, .766, .790, .813, .837, .854, .870, .885, .899],
      [.691, .705, .719, .734, .760, .784, .807, .831, .848, .864, .878, .892], [.68, .697, .711, .726, .754, .778, .801, .825, .843, .858, .872, .886], [.67, .688, .703, .718, .748, .772, .796, .819, .837, .851, .865, .879],
      [.66, .68, .695, .712, .744, .770, .793, .814, .830, .844, .858, .873], [.65, .67, .688, .705, .737, .763, .786, .807, .825, .842, .853, .867]]
def hood_z(x, y): return interp(abs(x), [(a, interp(y, list(zip(HY, r)))) for a, r in zip(HX, HZ)])
def rpoly(pts, r=.02, n=4):
    """Closed polygon with filleted corners; a point may carry its own radius."""
    o = []; m = len(pts)
    for i in range(m):
        a, b, c = (V((*pts[(i + k) % m][:2], 0)) for k in (-1, 0, 1)); q = pts[i][2] if len(pts[i]) > 2 else r
        u, w = (a - b), (c - b); lu, lw = u.length, w.length; u.normalize(); w.normalize(); th = u.angle(w); t = min(q / math.tan(th / 2), lu * .48, lw * .48)
        for k in range(n + 1): s = k / n; p = (1 - s) ** 2 * (b + u * t) + 2 * s * (1 - s) * b + s * s * (b + w * t); o.append((p.x, p.y))
    return o
def blob(poly, top, bot, mat, er=.008, mids=(), erb=None, inner=(.4, .75), split=None):
    """Moulded box over a plan outline: top/bot are heights or functions of (x, y). mids = [(height fraction or z, outward offset)].
    split=(z, material) repaints the faces below z."""
    ft = top if callable(top) else (lambda x, y: top); fb = bot if callable(bot) else (lambda x, y: bot); erb = er * .5 if erb is None else erb
    cx, cy = sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)
    def off(p, d): l = math.hypot(p[0] - cx, p[1] - cy); k = 1 + d / l; return cx + (p[0] - cx) * k, cy + (p[1] - cy) * k
    bm = bmesh.new(); rings = []
    def add(f, d=None, k=None): 
        r = []
        for p in poly: x, y = off(p, d) if k is None else (cx + (p[0] - cx) * k, cy + (p[1] - cy) * k); r.append(bm.verts.new((x, y, f(x, y))))
        rings.append(r)
    for k in inner: add(ft, k=k)
    add(ft, -er); add(lambda x, y: ft(x, y) - er * .3, -er * .3); add(lambda x, y: ft(x, y) - er, 0)
    for h, d in mids: add((lambda x, y, h=h: max(fb(x, y) + erb * 1.01, min(ft(x, y) - er * 1.01, h if h > 0 else ft(x, y) + (fb(x, y) - ft(x, y)) * -h))), d)
    add(lambda x, y: fb(x, y) + erb, 0); add(fb, -erb)
    for k in inner[::-1]: add(fb, k=k)
    m = len(poly)
    for A, B in zip(rings, rings[1:]):
        for j in range(m): bm.faces.new((A[j], A[(j + 1) % m], B[(j + 1) % m], B[j]))
    for g, f in ((rings[0], ft), (rings[-1], fb)):
        c = bm.verts.new((cx, cy, f(cx, cy)))
        for j in range(m): bm.faces.new((g[j], g[(j + 1) % m], c))
    n0 = len(ML._cur[0]['f']); emit(bm, mat)
    if split:
        P = ML._cur[0]
        for i in range(n0, len(P['f'])):
            if sum(P['v'][k].z for k in P['f'][i]) / len(P['f'][i]) < split[0]: P['m'][i] = ALIAS[split[1]]
def solid(ft, fb, us, vs, mat, keep=None, extra=None):
    """Closed body under a grid surface: ft(u,v)->point; fb the same, or a height for a flat bottom.
    keep masks top cells that extra(bm) fills with its own faces (shared points weld in emit)."""
    bm = bmesh.new(); A = [[bm.verts.new(V(ft(u, v))) for v in vs] for u in us]; nu, nv = len(us), len(vs)
    for i in range(nu - 1):
        for j in range(nv - 1):
            if not keep or keep((us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2): bm.faces.new((A[i][j], A[i + 1][j], A[i + 1][j + 1], A[i][j + 1]))
    bmesh.ops.delete(bm, geom=[q for r in A for q in r if keep and not q.link_faces], context='VERTS')
    if extra: extra(bm)
    rim = [(i, 0) for i in range(nu)] + [(nu - 1, j) for j in range(1, nv)] + [(i, nv - 1) for i in range(nu - 2, -1, -1)] + [(0, j) for j in range(nv - 2, 0, -1)]
    if callable(fb):
        B = [[bm.verts.new(V(fb(u, v))) for v in vs] for u in us]
        for i in range(nu - 1):
            for j in range(nv - 1): bm.faces.new((B[i][j], B[i][j + 1], B[i + 1][j + 1], B[i + 1][j]))
        low = [B[i][j] for i, j in rim]
    else: low = [bm.verts.new((A[i][j].co.x, A[i][j].co.y, fb)) for i, j in rim]; bm.faces.new(low[::-1])
    n = len(rim)
    for k in range(n): a, b = rim[k], rim[(k + 1) % n]; bm.faces.new((A[b[0]][b[1]], A[a[0]][a[1]], low[k], low[(k + 1) % n]))
    emit(bm, mat)
def ribs(f, xs, ys, w, h, mat='rb', end=None):
    """Parallel raised strips on the surface z=f(x,y); end(x) moves the front end."""
    for x in xs:
        Y = [(end(x) if end else ys[0])] + [y for y in ys[1:] if y > (end(x) if end else ys[0]) + .004]
        loft([[(x + a, y, f(x + a, y) + b) for a, b in ((-w / 2, -.001), (-w / 2, h * .6), (-w * .28, h), (w * .28, h), (w / 2, h * .6), (w / 2, -.001))] for y in Y], mat)
def hose(pts, r, mat='ru', n=12, rib=None, k=5, amp=.0022):
    """Smooth hose; rib=(t0,t1,count) corrugates that stretch."""
    P = spline(pts, k)
    if rib:
        L = [0]
        for a, b in zip(P, P[1:]): L.append(L[-1] + (b - a).length)
        def at(s):
            for i in range(len(P) - 1):
                if L[i + 1] >= s: return P[i].lerp(P[i + 1], (s - L[i]) / max(1e-9, L[i + 1] - L[i]))
            return P[-1]
        T_ = L[-1]; a, b = rib[0] * T_, rib[1] * T_; c = rib[2] * 2; S = [(s, 0) for s in L if s < a - .002] + [(a + (b - a) * i / c, amp if i % 2 else 0) for i in range(c + 1)] + [(s, 0) for s in L if s > b + .002]
        sweep([at(s) for s, _ in S], [circ(r + d, n) for _, d in S], mat)
    else: sweep(P, circ(r, n), mat)
def clamp(p, d, r): p, d = V(p), V(d).normalized(); ring(p - d * .005, p + d * .005, r + .0022, r - .001, 'st', 22); box(p + frame(d)[1] * (r + .004), (.010, .010, .008), 'st', bevel=.001)

# =====================================================================  BAY SHEET METAL
with part('floor__bulkhead'):
    def bz(u, v): return (u, -.848 + .0 * v, v)
    us = [-.70, -.40, -.21, -.10, 0, .10, .21, .40, .70]; vs = [.50, .575, .64, .72, .80, .845]
    sheet(bz, us, vs, .0025, 'un', keep=lambda u, v: not (abs(u) < .21 and v < .575) and v > .57)
def arch_z(y): return .317 + math.sqrt(max(.0009, .404 ** 2 - (y - F) ** 2))      # wheel housing, just above the liner
def wing_z(x, y): a = max(arch_z(y), .50); return interp(x, [(.44, .533), (.475, .540), (.555, .575), (.590, max(.58, a - .008)), (.615, a), (.700, a + .004), (.722, a + .012)])
FE = [(-1.80, .682, .722), (-1.75, .690, .741), (-1.65, .700, .769), (-1.55, .714, .789), (-1.45, .725, .806), (-1.35, .732, .820), (-1.25, .740, .834), (-1.15, .746, .845), (-1.05, .751, .856), (-.92, .753, .872)]   # inner edge of the fender
fex = lambda y: interp(y, [(a, b) for a, b, c in FE]); fez = lambda y: interp(y, [(a, c) for a, b, c in FE])
TC = (.512, F + .022)       # strut tower foot centre
# plan of the partition that closes the rear corner compartments, inner junction -> outer corner
PQ = [(.318, -1.118), (.330, -1.150), (.372, -1.176), (.450, -1.196), (.540, -1.226), (.620, -1.262), (.686, -1.284)]
seal_z = lambda x, y: hood_z(x, y) - .017
for s, n in ((1, 'l'), (-1, 'r')):
    with xf(Matrix.Diagonal((s, 1, 1, 1))):
        with part('floor__strut-tower-' + n):
            SEG = 44; top = V((.490, F + .031, .804)); RG = []
            def wall(q, dr):     # q 0 shoulder .. 1 foot
                r = interp(q, [(0, .1110), (.20, .1175), (.48, .1225), (.53, .1300), (.86, .1355), (.94, .1410), (1, .157)]) + dr; g = []
                for i in range(SEG):
                    a = 2 * math.pi * i / SEG; c, e = math.cos(a), math.sin(a); k = 1 - .15 * max(0, -c) ** 2; t = min(1, q * 1.1); cx = top.x + (TC[0] - top.x) * t; cy = top.y + (TC[1] - top.y) * t
                    x, y = cx + c * r * k, cy + e * r * (1 if e > 0 else 1 - .08 * min(1, -1.4 * e)); zf = wing_z(x, y) + .003 + .027 * ss(.455, .400, x); h = interp(q, [(0, 0), (.94, .955), (1, 1)]); g.append((x, y, .762 + (zf - .762) * h + (dr if q > .95 else 0)))
                return g
            def deck(r, z): return [(top.x + r * math.cos(2 * math.pi * i / SEG), top.y + r * math.sin(2 * math.pi * i / SEG), z - .012 * max(0, (r - .06) / .04) * 0) for i in range(SEG)]
            Q = (0, .10, .22, .36, .48, .53, .66, .80, .90, .96, 1)
            O = [deck(.0335, .792), deck(.0335, .807), deck(.0365, .8085), deck(.041, .8045), deck(.066, .8040), deck(.078, .8020), deck(.0885, .7962), deck(.0970, .7880), deck(.1045, .7780), deck(.1090, .7690)] + [wall(q, 0) for q in Q]
            I = [wall(q, -.003) for q in Q[::-1]] + [deck(.1010, .7770), deck(.0940, .7870), deck(.0850, .7950), deck(.066, .8005), deck(.0365, .8005), deck(.0365, .792)]
            bm = bmesh.new(); vr = [[bm.verts.new(p) for p in g] for g in O + I]
            for A, B2 in zip(vr, vr[1:] + vr[:1]):
                for j in range(SEG): bm.faces.new((A[j], A[(j + 1) % SEG], B2[(j + 1) % SEG], B2[j]))
            emit(bm, 'bp')
            for a in (88, 210, 330): p = top + V((.056 * math.cos(math.radians(a)), .056 * math.sin(math.radians(a)), 0)); cyl(p, p + V((0, 0, .022)), .0045, 'bd', seg=8); bolt(p, (0, 0, 1), .0095, 'bd', h=.010)
        with part('floor__inner-wing-' + n):
            UX = [.44, .475, .515, .555, .575, .590, .615, .645, .675, .700]
            def iw(u, y):
                if u < 10: return (UX[u], y, wing_z(UX[u], y))
                e, z = fex(y), fez(y) - .014; a = arch_z(y); return [(e - .036, y, max(.5, a) + .012), (e - .036, y, z - .014)][u - 10]
            ys = [-1.632, -1.60, -1.57, -1.54, -1.51, -1.48, -1.45, -1.42, -1.39, -1.36, -1.33, -1.30, -1.27, -1.24, -1.20, -1.16, -1.12, -1.08, -1.03, -.98, -.93]
            sheet(iw, list(range(12)), ys, .002, 'bp', keep=lambda u, y: u > 9 or math.hypot(interp(u, list(enumerate(UX))) - TC[0], y - TC[1]) > .098 and (y < -1.21 or u > 4))
            sheet(lambda k, y: (fex(y) + (-.046, -.045, -.041, -.006, .004 if y < -1.21 else -.004, .005 if y < -1.21 else -.003)[k], y, fez(y) - .014 + (-.016, -.004, 0, .001, .001, -.010)[k]), list(range(6)), [-1.795, -1.76, -1.72] + ys, .002, 'bp')
            for y in (-1.74, -1.66): cyl((fex(y) - .024, y, fez(y) - .0135), (fex(y) - .024, y, fez(y) - .0122), .0075, 'ru', seg=14, ch=.0002)
            for y in (-1.70, -1.58, -1.44, -1.32, -1.19, -1.08): cyl((fex(y) - .022, y, fez(y) - .0135), (fex(y) - .022, y, fez(y) - .0100), .0080, 'bp', seg=12)
            # pressed plateau in front of the tower, with its two studs
            blob(rpoly([(.60, -1.605), (.690, -1.590), (.692, -1.505), (.665, -1.488), (.60, -1.500)], .018), lambda x, y: arch_z(y) + .010, lambda x, y: arch_z(y) - .001, 'bp', .006)
            for p in ((.585, -1.600), (.575, -1.520)): blob(rpoly([(p[0] - .030, p[1] - .020), (p[0] + .022, p[1] - .020), (p[0] + .022, p[1] + .020), (p[0] - .030, p[1] + .020)], .012, 3), arch_z(p[1]) + .026, arch_z(p[1]) - .012, 'bp', .004); bolt((p[0], p[1], arch_z(p[1]) + .026), (0, 0, 1), .009, 'bd')
        with part('floor__partition-' + n):
            W = spline([(x, y, 0) for x, y in PQ], 4)
            zt = lambda p: seal_z(p.x, p.y) - .008
            zb = lambda p: max(.60, wing_z(p.x, p.y)) if p.x > .44 else (.525 if s > 0 else .43)
            sheet(lambda u, v: (W[u].x, W[u].y + .010 * math.sin(v * 3.14), zb(W[u]) + (zt(W[u]) - zb(W[u])) * v), list(range(len(W))), [0, .3, .6, .88, 1], .003, 'ap')
            sheet(lambda u, v: (.318 + .022 * u, -1.118 + .150 * u, .775 + (seal_z(.318 + .022 * u, -1.118 + .150 * u) - .783) * v), [0, .33, .66, 1], [0, 1], .003, 'ap')      # inner end, above the brake booster
        with part('floor__compartment-' + n):      # rear corner compartment under the cowl
            z0 = .485 if s > 0 else .672; y1 = -.868 if s > 0 else -.94
            def fl(u, y): x = .345 + .345 * u; return (x, y, max(z0, wing_z(x, y) - .001 if x > .56 else z0))
            W2 = [(x, y) for x, y in PQ]
            sheet(fl, [0, .15, .3, .45, .6, .7, .78, .86, 1], [-1.27, -1.23, -1.19, -1.14, -1.09, -1.004] + [y1] * (y1 > -1), .002, 'bp', keep=lambda u, y: y > interp(.345 + .345 * u, W2) - .004 and (y < -1.0 or s < 0 or u > .45))
            zc = lambda x: hood_z(x, -1.0) - .012; zl = .765 if s > 0 else z0
            sheet(lambda u, v: (.345 + .335 * u, -.940 - .012 * math.sin(v * 3.14), zl + (zc(.345 + .335 * u) - zl) * v), [0, .1, .3, .5, .7, .9, 1], [0, .25, .5, .75, 1], .002, 'bp')
            if s > 0: sheet(lambda u, v: (.345 + .345 * u, -.866, .487 + .32 * v), [0, .5, 1], [0, .5, 1], .002, 'bp')      # panel behind the booster
            sheet(lambda u, v: (.684, -1.275 + .335 * u, .700 + (hood_z(.684, -1.275 + .335 * u) - .030 - .700) * v), [0, .25, .5, .75, 1], [0, .5, 1], .002, 'ap')
        with part('headlight-' + n + '__housing'):   # plastic frame on the back of the lamp, seen from above
            fy = lambda x: interp(x, [(.36, -1.905), (.50, -1.870), (.60, -1.825), (.67, -1.770)]); by = lambda x: interp(x, [(.36, -1.815), (.50, -1.782), (.60, -1.742), (.67, -1.705)])
            X = [.360, .378, .386, .430, .438, .452, .460, .520, .528, .542, .550, .600, .608, .622, .630, .655, .670]; LN = [0, 1, 1, -1, -1, 1, 1, -1, -1, 1, 1, -1, -1, 1, 1, 0, 0]; hz = lambda x, y: min(.7165, hood_z(x, y) - .007)
            sheet(lambda i, v: (X[i] + .014 * (v - .45) * LN[i], fy(X[i]) + (by(X[i]) - fy(X[i])) * v, hz(X[i], fy(X[i]) + (by(X[i]) - fy(X[i])) * v)), list(range(17)), [0, .14, .20, .45, .72, .78, 1], .0030, 'ap', keep=lambda i, v: not (.2 < v < .72 and int(i) in (2, 6, 10, 14)))
            sheet(lambda x, v: (x, fy(x) + (by(x) - fy(x)) * v, hz(x, fy(x)) - .009), [.37, .45, .55, .66], [.05, .5, .95], .001, 'gp')
            for x in (.405, .585): box((x, by(x) + .004, .7155), (.034, .030, .010), 'ap', R(-24, 'Z'), .003); bolt((x, by(x) + .004, .7205), (0, 0, 1), .0075, 'bd', h=.004)
            cyl((.50, -1.755, .650), (.50, -1.722, .650), .040, 'ap', seg=24); cyl((.60, -1.735, .640), (.60, -1.700, .640), .030, 'ap', seg=22); box((.55, -1.725, .600), (.05, .03, .03), 'gp')
        with part('floor__lamp-tray-' + n):       # closes the view to the ground below the lamp
            ye = lambda x: interp(x, [(.30, -1.985), (.45, -1.96), (.62, -1.88), (.70, -1.80), (.79, -1.70)])
            sheet(lambda x, v: (x, ye(x) + (-1.640 - ye(x)) * v, .548 + .010 * v + .02 * ss(.62, .79, x)), [.405, .45, .52, .58, .64, .70, .76, .79], [0, .3, .6, 1], .002, 'ap')
            sheet(lambda x, v: (.405 - .003 * v, -1.965 + .385 * x, .25 + .30 * v), [0, .5, .85, 1], [0, 1], .002, 'ap')
with part('floor__slam-panel'):
    SP = [(0, -1.810, .050, .689), (.24, -1.810, .050, .690), (.32, -1.799, .050, .698), (.40, -1.770, .044, .708), (.47, -1.737, .039, .7125), (.55, -1.703, .036, .716), (.62, -1.668, .036, .719), (.665, -1.636, .036, .721), (.690, -1.612, .036, .722)]
    sp = lambda x, i: interp(abs(x), [(q[0], q[i]) for q in SP])
    PV = [(-1, -.036), (-.985, -.010), (-.93, -.003), (-.86, 0), (-.72, 0), (-.62, -.0075), (.34, -.0075), (.44, -.001), (.56, -.001), (.68, -.014), (.985, -.015), (1, -.024)]
    X = [i * .02 for i in range(17)] + [.345, .37, .40, .43, .47, .51, .55, .585, .62, .645, .665, .690]; X = [-x for x in X[:0:-1]] + X
    def sl(x, k): v, dz = PV[k]; t = math.copysign(.45 * ss(.33, .45, abs(x)), x); w = sp(x, 2); return (x + v * w * t, sp(x, 1) + v * w, sp(x, 3) + dz)
    sheet(sl, X, list(range(len(PV))), .0022, 'bp', keep=lambda x, k: not (5 < k < 6 and any(abs(abs(x) - h) < .009 for h in (.30,))))
    for s in (1, -1):
        for x, dy, r in ((.345, -.006, .0135), (.655, .000, .0085), (.615, -.004, .0085)): p = V((s * x, sp(x, 1) + dy, sp(x, 3) - .006)); ring(p, p + V((0, 0, .003)), r * 1.55, r * .5, 'bk', 22); bolt(p + V((0, 0, .001)), (0, 0, 1), r, 'bd', h=r * .45, washer=False)
        for x, dy in ((.672, -.018), (.44, .0), (.53, .002)): p = V((s * x, sp(x, 1) + dy, sp(x, 3) - .0062)); cyl(p + V((0, 0, -.001)), p + V((0, 0, .0007)), .0068, 'ru', seg=14, ch=.0002)
        for x in (.40, .575): p = V((s * x, sp(x, 1) + sp(x, 2) - .004, sp(x, 3) - .013)); box(p, (.022, .018, .008), 'bk', R(-s * 25, 'Z'), .002); ring(p + V((0, 0, .004)), p + V((0, 0, .006)), .006, .003, 'bd', 12)
        # front plate with the bonnet catch cup
        blob(rpoly([(s * .185, -1.842), (s * .185, -1.905), (s * .235, -1.925), (s * .325, -1.905), (s * .345, -1.828)][::s], .014), .692, .684, 'bp', .003)
        c = V((s * .272, -1.876, .692)); ring(c, c + V((0, 0, .004)), .0255, .0105, 'zn', 36); ring(c + V((0, 0, .003)), c + V((0, 0, .0075)), .0262, .0205, 'zn', 36); cyl(c + V((0, 0, -.004)), c + V((0, 0, .0020)), .0110, 'ru', seg=18)
        bolt((s * .205, -1.895, .692), (0, 0, 1), .006, 'bd'); box((s * .335, -1.860, .690), (.006, .070, .018), 'bp', R(-s * 20, 'Z'), .002)
# the upper mount in mech_under draws its own three studs through the tower: these ones replace them
for n in 'lr':
    q = PARTS.get('strut-front__top-mount-' + n)
    if q:
        c = V(((.490 if n == 'l' else -.490), F + .031)); adj = {}; seen = {}
        for f in q['f']:
            for i in f: adj.setdefault(i, set()).update(f)
        for i in adj:
            if i in seen: continue
            g, st = {i}, [i]
            while st:
                for k in adj[st.pop()] - g: g.add(k); st.append(k)
            v = [q['v'][k] for k in g]; bad = max(p.z for p in v) > .80 and all(.036 < (p.xy - c).length < .074 for p in v)
            for k in g: seen[k] = bad
        K = [i for i, f in enumerate(q['f']) if not seen[f[0]]]; q['f'] = [q['f'][i] for i in K]; q['m'] = [q['m'][i] for i in K]
        used = sorted({i for f in q['f'] for i in f}); mp = {a: b for b, a in enumerate(used)}; q['v'] = [q['v'][i] for i in used]; q['f'] = [[mp[i] for i in f] for f in q['f']]

# =====================================================================  ENGINE (tilted frame: x across, z along the cylinders)
with xf(ENG):
    Y0, Y1 = -1.495, -.918; YM = (Y0 + Y1) / 2; LY = Y1 - Y0
    with part('engine-block__block'):
        def sec(y): return [(-.140, -.056), (.128, -.056), (.128, -.006), (.112, .030), (.092, .060), (.090, .208), (-.092, .208), (-.094, .060), (-.120, .030), (-.140, -.006)]
        loft([[(x, y, z) for x, z in sec(y)] for y in (Y0, Y1)], 'ir', .004)
        for s, x in ((1, .091), (-1, -.093)):
            for y in CYL: cyl((x - s * .004, y, .130), (x + s * .006, y, .130), .0365, 'ir', seg=24, ch=.004); cyl((x, y + .045, .085), (x + s * .008, y + .045, .085), .015, 'st', seg=16) if y < CYL[5] else None
            for i in range(7): box((x + s * .003, Y0 + .012 + i * .0925, .125), (.012, .007, .15), 'ir', bevel=.002)
            box((x + s * .003, YM, .055), (.014, LY - .02, .008), 'ir', bevel=.003); box((x + s * .003, YM, .197), (.014, LY, .014), 'ir', bevel=.003)
        for y, w in ((Y1 - .006, .014),): yloft([(y - w / 2, -.004, .075, .300, .262, .06), (y + w / 2, -.004, .075, .300, .262, .06)], 'ir')
    with part('engine-block__timing-cover'):
        loft([[(x, y, z) for x, z in ((-.125, -.056), (.115, -.056), (.112, -.0), (.095, .05), (.088, .12), (.088, .208), (-.088, .208), (-.090, .12), (-.10, .05), (-.122, 0))] for y in (-1.519, -1.496)], 'al', .003); ring((0, -1.527, 0), (0, -1.515, 0), .046, .030, 'al', 26)
        for x, z in ((-.10, -.03), (.095, -.03), (.09, .07), (-.092, .07), (.078, .19), (-.078, .19), (.08, .13), (-.08, .13)): bolt((x, -1.519, z), (0, -1, 0), .006)
    with part('engine-block__crank-seal-front'): ring((0, -1.5285, 0), (0, -1.522, 0), .034, .022, 'ru', 26)
    with part('engine-block__crankshaft-end'): cyl((0, -1.56, 0), (0, -1.50, 0), .0215, 'st'); cyl((0, -.920, 0), (0, -.908, 0), .036, 'st')
    with part('cylinder-head__head'):
        loft([[(x, y, z) for x, z in ((-.095, .2115), (.095, .2115), (.112, .235), (.112, .296), (.120, .306), (.120, .333), (-.120, .333), (-.120, .312), (-.124, .300), (-.124, .240))] for y in (-1.518, -.905)], 'al', .003)
        for y in CYL: plate((.115, y, .266), (0, 1, 0), (0, 0, 1), [(-.036, -.026), (.036, -.026), (.036, .028), (-.036, .028)], .012, 'al'); 
        for i in range(6): box((.114, CYL[i] + .0455, .318), (.014, .008, .028), 'al', bevel=.002); box((-.122, CYL[i] + .0455, .318), (.010, .008, .028), 'al', bevel=.002)
        yloft([(-.905, 0, .272, .14, .09, .02), (-.897, 0, .272, .13, .08, .02)], 'al')
    with part('cylinder-head__gasket'): yloft([(-1.515, 0, .2097, .194, .0030, .001), (-.908, 0, .2097, .194, .0030, .001)], 'st', 1)
    with part('valve-cover__gasket'): yloft([(-1.520, 0, .3345, .246, .0032, .001), (-.903, 0, .3345, .246, .0032, .001)], 'ru', 1)
    for i, y in enumerate(CYL):
        with part(f'ignition__coil-{i + 1}'):
            box((0, y, .392), (.040, .066, .020), 'pl', bevel=.004); box((0, y - .022, .4035), (.030, .022, .007), 'pl', bevel=.002); cyl((0, y, .28), (0, y, .386), .0115, 'ru', seg=14); bolt((.012, y + .025, .402), (0, 0, 1), .0045, h=.004); box((.024, y - .022, .3995), (.022, .020, .014), 'pl', bevel=.002)
        with part(f'ignition__spark-plug-{i + 1}'): cyl((0, y, .215), (0, y, .245), .0065, 'st', seg=12); lathe((0, y, .240), (0, 0, 1), [(0, .009), (.012, .009)], 'st', 6); cyl((0, y, .252), (0, y, .285), .005, 'pl', seg=12)
    with part('sensors__camshaft-intake'): cyl((.105, -1.485, .286), (.142, -1.485, .286), .0095, 'pl'); box((.150, -1.485, .286), (.020, .018, .016), 'pl')
    with part('sensors__camshaft-exhaust'): cyl((-.115, -1.505, .305), (-.150, -1.505, .312), .0095, 'pl'); box((-.157, -1.505, .313), (.018, .018, .016), 'pl')
    with part('sensors__crankshaft'): cyl((.120, -.965, .005), (.150, -.965, -.004), .0095, 'pl'); box((.158, -.965, -.006), (.022, .018, .016), 'pl')
    for k, y in (('front', -1.294), ('rear', -1.112)):
        with part('sensors__knock-' + k): lathe((.090, y, .100), (1, 0, 0), [(0, .014), (.004, .014), (.018, .012), (.018, 0)], 'pl', 18); bolt((.107, y, .100), (1, 0, 0), .007); box((.098, y + .02, .100), (.014, .022, .014), 'pl')
    with part('sensors__coolant-temp'): cyl((.112, -.935, .250), (.140, -.935, .250), .009, 'st'); box((.150, -.935, .250), (.022, .020, .018), 'pl')
    # front accessory drive
    WP, ALT, PS, TN, AC, AT = (0, .135), (.205, .085), (.200, -.062), (.112, .152), (-.205, .058), (-.105, .068)
    with part('belts__crank-damper'):
        pulley(0, -1.606, 0, .076, .060, 'bk', 7); [bolt((.028 * math.cos(a), -1.604, .028 * math.sin(a)), (0, -1, 0), .0065, washer=False) for a in (i * math.pi / 3 for i in range(6))]; bolt((0, -1.600, 0), (0, -1, 0), .0125)
    with part('belts__main-belt'): belt([(0, 0, .076), (*WP, .056), (*ALT, .029), (*PS, .062), (*TN, .032)], -1.570, -1.549, .0042)
    with part('belts__ac-belt'): belt([(0, 0, .076), (*AC, .054), (*AT, .030)], -1.601, -1.585, .0042)
    with part('belts__tensioner-main'): pulley(*[TN[0], -1.572, TN[1]], .032, .025, 'pl', 0); cyl((TN[0], -1.578, TN[1]), (TN[0], -1.530, TN[1]), .009, 'st'); bar([(TN[0], -1.538, TN[1]), (.09, -1.536, .105), (.075, -1.530, .075)], [.03, .034, .05], .016, 'al', up=(0, 1, 0), r=.005)
    with part('belts__tensioner-ac'): pulley(AT[0], -1.603, AT[1], .030, .020, 'pl', 0); cyl((AT[0], -1.608, AT[1]), (AT[0], -1.52, AT[1]), .009, 'st'); bar([(AT[0], -1.570, AT[1]), (-.075, -1.56, .095), (-.06, -1.535, .115)], [.03, .03, .04], .016, 'al', up=(0, 1, 0), r=.005)
    with part('water-pump__pump'):
        lathe((WP[0], -1.520, WP[1]), (0, -1, 0), [(0, .058), (.012, .058), (.016, .042), (.026, .030), (.040, .022), (.058, .018), (.060, 0)], 'al', 28); cyl((-.03, -1.527, .150), (-.085, -1.527, .180), .020, 'al'); [bolt((WP[0] + .050 * math.cos(a), -1.531, WP[1] + .050 * math.sin(a)), (0, -1, 0), .0055) for a in (.5, 2.1, 3.7, 5.2)]
    with part('water-pump__pulley'): pulley(WP[0], -1.573, WP[1], .056, .028, 'pl', 5); [bolt((WP[0] + .024 * math.cos(a), -1.571, WP[1] + .024 * math.sin(a)), (0, -1, 0), .0045, washer=False) for a in (.8, 2.37, 3.94, 5.5)]
    with part('water-pump__thermostat'):
        a = V((-.052, -1.560, .212)); lathe(a, (.1, 1, .12), [(0, .024), (.004, .036), (.032, .038), (.040, .034)], 'al', 24); cyl(a, a + V((-.012, -.048, .010)), .020, 'al'); [bolt(a + V((.034 * math.cos(q), .002, .034 * math.sin(q))), (0, -1, 0), .0055) for q in (.6, 2.2, 3.9, 5.4)]
    with part('alternator__alternator'):
        lathe((ALT[0], -1.532, ALT[1]), (0, 1, 0), [(0, .030), (.004, .050), (.012, .060), (.045, .063), (.046, .060), (.052, .060), (.053, .063), (.088, .063), (.100, .054), (.106, .04), (.106, 0)], 'al', 36)
        for i in range(18): a = 2 * math.pi * i / 18; box((ALT[0] + .0565 * math.cos(a), -1.522, ALT[1] + .0565 * math.sin(a)), (.013, .010, .004), 'al', R(-math.degrees(a), 'Y'), .001)
        for a in (.6, 3.7): q = (ALT[0] + .062 * math.cos(a), ALT[1] + .062 * math.sin(a)); cyl((q[0], -1.526, q[1]), (q[0], -1.470, q[1]), .012, 'al'); bolt((q[0], -1.526, q[1]), (0, -1, 0), .007)
        cyl((ALT[0] + .02, -1.430, ALT[1] + .02), (ALT[0] + .02, -1.408, ALT[1] + .02), .005, 'cu')
    with part('alternator__pulley'): pulley(ALT[0], -1.573, ALT[1], .029, .028, 'st', 5); cyl((ALT[0], -1.548, ALT[1]), (ALT[0], -1.530, ALT[1]), .012, 'st'); bolt((ALT[0], -1.570, ALT[1]), (0, -1, 0), .008)
    with part('power-steering__pump'): lathe((PS[0], -1.545, PS[1]), (0, 1, 0), [(0, .018), (.012, .030), (.018, .040), (.060, .040), (.070, .034), (.078, .034), (.080, .030), (.080, 0)], 'al', 28); cyl((PS[0] + .02, -1.500, PS[1] + .03), (PS[0] + .035, -1.500, PS[1] + .058), .010, 'al'); bar([(PS[0] - .02, -1.49, PS[1] + .02), (.13, -1.49, .0)], .05, .03, 'al', r=.008, smooth=False)
    with part('power-steering__pulley'): pulley(PS[0], -1.573, PS[1], .062, .028, 'bk', 5); [bolt((PS[0] + .022 * math.cos(a), -1.571, PS[1] + .022 * math.sin(a)), (0, -1, 0), .005, washer=False) for a in (.5, 2.6, 4.7)]
    with part('ac__compressor'):
        lathe((AC[0], -1.570, AC[1]), (0, 1, 0), [(0, .024), (.004, .046), (.050, .048), (.052, .051), (.060, .051), (.062, .048), (.118, .048), (.120, .051), (.128, .051), (.130, .046), (.146, .042), (.146, 0)], 'al', 32); box((AC[0] - .01, -1.452, AC[1] + .046), (.045, .040, .022), 'al', bevel=.004)
        for dx in (-.040, .040): cyl((AC[0] + dx, -1.545, AC[1] - .042), (AC[0] + dx, -1.44, AC[1] - .042), .011, 'al')
        bar([(AC[0] + .03, -1.50, AC[1] - .02), (-.13, -1.50, -.01)], .08, .05, 'al', r=.01, smooth=False)
    with part('ac__clutch-pulley'): pulley(AC[0], -1.603, AC[1], .054, .030, 'bk', 5); lathe((AC[0], -1.606, AC[1]), (0, 1, 0), [(0, .010), (0, .036), (.003, .038), (.006, .038), (.006, 0)], 'st', 24)
    # starter on the left, under the manifold
    with part('starter__starter'):
        a = V((.150, -.925, .012)); lathe(a, (0, -1, 0), [(0, .034), (.030, .036), (.034, .042), (.060, .040), (.062, .038), (.150, .038), (.152, .035), (.175, .033), (.178, 0)], 'al', 28); cyl(a + V((.022, -.045, .052)), a + V((.022, -.140, .052)), .021, 'bk'); cyl(a + V((.022, -.140, .052)), a + V((.022, -.155, .052)), .014, 'pl'); [cyl(a + V((.022 + s * .008, -.150, .052)), a + V((.022 + s * .008, -.170, .052)), .004, 'cu') for s in (1, -1)]
        plate(a + V((0, -.004, 0)), (1, 0, 0), (0, 0, 1), [(-.055, -.03), (.04, -.045), (.05, .05), (-.02, .075)], .012, 'al'); bolt(a + V((.035, -.012, -.032)), (0, -1, 0), .008); bolt(a + V((-.012, -.012, .056)), (0, -1, 0), .008)

# =====================================================================  INTAKE / FUEL RAIL / BAY (car frame)
with part('intake__gaskets'), xf(ENG):
    for y in CYL: ring((.1205, y, .268), (.1222, y, .268), .030, .021, 'ru', 20, .0003)
with part('injectors__fuel-rail'):
    q = e2w(.128, 0, .356); q = V((-.020, 0, .748)); box((q.x, -1.2025, q.z), (.019, .545, .019), 'st', R(TILT, 'Y'), .003); cyl((q.x, -.930, q.z), (q.x, -.908, q.z), .006, 'st'); cyl((q.x, -1.475, q.z), (q.x, -1.495, q.z), .006, 'st')
    for y in (CYL[1] + .045, CYL[4] - .045): bar([(q.x, y, q.z), (q.x + .010, y, q.z - .035)], .018, .004, 'st', r=.001, smooth=False)
for i, y in enumerate(CYL):
    with part(f'injectors__injector-{i + 1}'):
        a, b = q + V((.004, y, -.010)), V((.016, y, .694)); cyl(a, lerp(a, b, .30), .0070, 'ru', seg=12); cyl(lerp(a, b, .25), lerp(a, b, .80), .0080, 'pl', seg=14); cyl(lerp(a, b, .75), b, .0055, 'st', seg=12); box(lerp(a, b, .45) + V((.014, 0, .008)), (.018, .014, .012), 'pl', R(TILT, 'Y'), .002)
with part('ccv__separator'): lathe((.105, -1.375, .470), (0, 0, 1), [(0, .010), (.02, .016), (.045, .030), (.095, .032), (.10, .036), (.112, .036), (.118, .028), (.118, 0)], 'pl', 28); cyl((.105, -1.375, .565), (.140, -1.375, .575), .010, 'pl')
with part('ccv__return-pipe'): tube([(.105, -1.375, .472), (.118, -1.402, .445), (.165, -1.415, .425), (.176, -1.412, .398)], .0065, 'ru', 10, smooth=True)

with part('radiator__radiator'):
    box((0, -1.832, .470), (.530, .028, .330), 'al', bevel=.002)
    for s in (1, -1): box((s * .285, -1.832, .470), (.050, .044, .350), 'pl', bevel=.008); [box((s * .285, -1.8095, .330 + .035 * i), (.044, .006, .006), 'pl', bevel=.001) for i in range(9)]
    for i in range(24): box((0, -1.8172, .315 + .0135 * i), (.528, .003, .003), 'al', bevel=0)
    cyl((.285, -1.812, .340), (.285, -1.772, .340), .020, 'pl'); cyl((-.285, -1.812, .610), (-.285, -1.772, .610), .020, 'pl')
with part('radiator__fan-shroud'):
    fc = V((0, 0, .470)); N = 48; ci = [(fc.x + .190 * math.cos(2 * math.pi * i / N), fc.z + .190 * math.sin(2 * math.pi * i / N)) for i in range(N)]
    def sq(i):
        a = 2 * math.pi * i / N; c, s = math.cos(a), math.sin(a); k = min((( .262 if c > 0 else .262) - fc.x * (1 if c > 0 else -1)) / max(abs(c), 1e-6), (.165 + (.470 - fc.z) * (1 if s > 0 else -1)) / max(abs(s), 1e-6)); return (fc.x + c * max(k, .191), fc.z + s * max(k, .191))
    bm = bmesh.new(); L = [[bm.verts.new((x, y, z)) for x, z in pts] for pts, y in (([sq(i) for i in range(N)], -1.814), ([sq(i) for i in range(N)], -1.775), (ci, -1.752), (ci, -1.708), ([(fc.x + (x - fc.x) * .985, fc.z + (z - fc.z) * .985) for x, z in ci], -1.708), ([(fc.x + (x - fc.x) * .985, fc.z + (z - fc.z) * .985) for x, z in ci], -1.752), ([(x * .985, .47 + (z - .47) * .975) for x, z in (sq(i) for i in range(N))], -1.779), ([(x * .985, .47 + (z - .47) * .975) for x, z in (sq(i) for i in range(N))], -1.814))]
    for i in range(8):
        for j in range(N): bm.faces.new((L[i][j], L[i][(j + 1) % N], L[(i + 1) % 8][(j + 1) % N], L[(i + 1) % 8][j]))
    emit(bm, 'pl')
with part('radiator__electric-fan'):       # the only fan on this car: electric, in the shroud behind the radiator
    c = V((0, -1.745, .470)); ring(c - V((0, .010, 0)), c + V((0, .016, 0)), .182, .178, 'pl', 52); lathe(c - V((0, .020, 0)), (0, 1, 0), [(0, .040), (.004, .052), (.034, .056), (.036, .044), (.070, .042), (.074, .036), (.074, 0)], 'pl', 36)
    for i in range(9):
        with xf(T(*c) @ R(40 * i, 'Y')): loft([[(r, o[1] + o[0] * math.sin(tw), sk + o[0] * math.cos(tw)) for o in ((-w, 0), (0, .004), (w, 0), (0, .0010))] for r, w, tw, sk in ((.052, .016, .55, 0), (.09, .021, .48, .006), (.14, .025, .40, .018), (.1795, .027, .34, .034))], 'pl')
    for a in (20, 90, 160, 235, 305): e = V((math.cos(math.radians(a)), 0, math.sin(math.radians(a)))); bar([c + V((0, .034, 0)) + e * .040, c + V((0, .033, 0)) + e * .190], .013, .007, 'pl', r=.002, smooth=False)
with part('radiator__hose-upper'): tube([(-.285, -1.775, .610), (-.285, -1.745, .612), (-.270, -1.690, .625), (-.215, -1.660, .600), (e2w(-.064, 0, .222).x, -1.610, e2w(-.064, 0, .222).z)], .0195, 'ru', 16, smooth=True)
with part('radiator__hose-lower'): tube([(.285, -1.775, .340), (.285, -1.735, .335), (.262, -1.690, .325), (.15, -1.665, .295), (.02, -1.655, .288), (-.115, -1.635, .300), (-.215, -1.625, .385), (e2w(-.085, 0, .180).x - .03, -1.560, .470), (e2w(-.085, 0, .180).x, -1.527, e2w(-.085, 0, .180).z)], .0165, 'ru', 14, smooth=True)
with part('ac__condenser'):
    box((0, -1.872, .470), (.560, .014, .320), 'al', bevel=.002); [box((0, -1.8795, .320 + .020 * i), (.560, .004, .006), 'al', bevel=0) for i in range(16)]
    for s in (1, -1): cyl((s * .288, -1.872, .315), (s * .288, -1.872, .625), .011, 'al')
with part('ac__drier'): cyl((-.345, -1.850, .330), (-.345, -1.850, .540), .027, 'al', seg=26); cyl((-.345, -1.850, .540), (-.345, -1.850, .556), .020, 'al')
with part('brake-booster__booster'):
    lathe((.440, -.874, .625), (0, -1, 0), [(0, .05), (.004, .100), (.044, .118), (.046, .122), (.052, .122), (.054, .116), (.090, .098), (.102, .070), (.106, .034), (.106, 0)], 'bk', 40); cyl((.440, -.86, .625), (.440, -.80, .625), .010, 'st')
    for a in (45, 225): bolt((.440 + .048 * math.cos(math.radians(a)), -.9725, .625 + .048 * math.sin(math.radians(a))), (0, -1, 0), .007)
with part('brake-booster__master-cylinder'): lathe((.440, -.972, .625), (0, -1, 0), [(0, .022), (.008, .022), (.010, .019), (.140, .018), (.148, .012), (.148, 0)], 'al', 24); plate((.440, -.976, .625), (1, 0, 1), (-1, 0, 1), [(-.058, -.018), (.058, -.018), (.058, .018), (-.058, .018)], .008, 'al'); [cyl((.440, y, .64), (.440, y, .655), .010, 'al') for y in (-1.01, -1.07)]
with part('battery__battery'):
    box((-.590, 1.915, .535), (.165, .270, .165), 'pl', bevel=.004); box((-.590, 1.915, .624), (.170, .275, .020), 'pl', bevel=.004)
    for y, m in ((1.82, 'st'), (2.01, 'st')): cyl((-.545, y, .630), (-.545, y, .652), .0095, m, .0085)
    for i in range(6): cyl((-.60, 1.81 + .042 * i, .632), (-.60, 1.81 + .042 * i, .637), .011, 'pl', seg=14)
with part('battery__cables'): tube([(-.545, 1.82, .645), (-.52, 1.80, .665), (-.50, 1.78, .60), (-.49, 1.77, .48)], .006, 'ru', 10, smooth=True); tube([(-.545, 2.01, .645), (-.515, 2.04, .66), (-.495, 2.07, .60), (-.495, 2.08, .47)], .006, 'ru', 10, smooth=True); [box((-.545, y, .643), (.026, .030, .014), 'st') for y in (1.82, 2.01)]
with part('battery__hold-down'): bar([(-.68, 1.915, .47), (-.68, 1.915, .642), (-.50, 1.915, .642), (-.50, 1.915, .47)], .020, .004, 'bk', up=(0, 1, 0), smooth=False, bend=.01, r=.001)

# =====================================================================  WHAT YOU SEE WITH THE BONNET UP (laid out from the owner's photos)
with xf(ENG):
    with part('valve-cover__cover'):
        prof = [(-.123, .336), (.123, .336), (.123, .343), (.114, .345), (.110, .376), (.096, .394), (.040, .398), (.034, .384), (-.034, .384), (-.040, .398), (-.090, .394), (-.106, .378), (-.112, .345), (-.123, .343)]
        loft([[(x * k, y, .336 + (z - .336) * k2) for x, z in prof] for y, k, k2 in ((-1.480, 1, 1), (-.904, 1, 1), (-.902, 1, .30))], 'cv', .002)
        for y in [c + .0455 for c in CYL]:
            for s in (1, -1): bolt((s * .1165, y, .343), (0, 0, 1), .0055, h=.008); box((s * .100, y, .362), (.020, .006, .040), 'cv', bevel=.002)
        # sloped, rounded front hood over the timing chain
        def nose(y, wr, wl, h, r):      # wr/wl: reach to the car's right and left; the left front corner is cut away over the VANOS casting
            m, w = (wl - wr) / 2, (wl + wr) / 2; r = min(r, (h - .336) * .75, w * .6); o = [(-w, .3362), (-w - .0005 + .004 * (h - .336) / .08, .336 + (h - .336) * .45)]
            for sx, a0 in ((-1, 180), (1, 90)):
                for i in range(7): a = math.radians(a0 - 90 * i / 6); o.append((sx * (w - .006 - r) + r * math.cos(a), h - r + r * math.sin(a)))
            return [(x + m, y, z) for x, z in o + [(w + .0005 - .004 * (h - .336) / .08, .336 + (h - .336) * .45), (w, .3362)]]
        loft([nose(*q) for q in ((-1.468, .117, .117, .4125, .030), (-1.480, .117, .117, .4125, .030), (-1.505, .117, .117, .4090, .032), (-1.530, .117, .112, .4035, .034), (-1.562, .1170, .094, .3960, .036), (-1.590, .1160, .068, .3875, .036), (-1.611, .1130, .044, .3790, .032), (-1.625, .1080, .024, .3685, .026), (-1.633, .1010, .008, .3560, .015), (-1.636, .0950, -.002, .3440, .006))], 'cv')
        rim = rpoly([(-.1235, -1.462), (-.1235, -1.612), (-.100, -1.643), (-.004, -1.643), (.1235, -1.548), (.1235, -1.462)], .018)
        blob(rim, .3425, .3352, 'cv', .002)
        for i in range(5): box((-.090 + .018 * i, -1.6395, .3435), (.0035, .006, .006), 'cv', bevel=.001)
        for s in (1, -1):
            for y in (-1.49, -1.525): box((s * .1195, y, .3435), (.006, .0035, .006), 'cv', bevel=.001)
        for x, y in ((-.050, -1.636), (.080, -1.576), (.119, -1.486), (-.119, -1.500)): lathe((x, y, .337), (0, 0, 1), [(0, .0135), (.016, .0125), (.018, .011)], 'cv', 18); bolt((x, y, .352), (0, 0, 1), .0068, h=.007)
        lathe((.080, -1.502, .372), (.75, -.25, .28), [(0, .016), (.028, .015), (.030, .013)], 'cv', 20)     # breather spigot
    rz = lambda x, y=0: .4170 - .034 * ss(-.103, -.121, x) - .024 * ss(.082, .094, x)
    with part('valve-cover__cover-right'):
        xs = [-.1215, -.120, -.117, -.112, -.107, -.103, -.05, 0, .05, .082, .086, .090, .093, .094]
        solid(lambda x, y: (x, y, rz(x) - (.004 if y < -1.4675 or y > -.909 else 0)), lambda x, y: (x, y, rz(x) - .0065), xs, [-1.468, -1.4665, -1.2, -.910, -.908], 'cv')
        ribs(rz, [-.1015 + .0099 * i for i in range(8)], [-1.4665, -.912], .0066, .0026)
        ribs(rz, [-.1060, -.0215], [-1.4665, -.912], .0022, .0030, 'cv')
    with part('valve-cover__oil-cap'):
        c = V((.050, -1.395, .4165)); cyl(c - V((0, 0, .026)), c + V((0, 0, .002)), .027, 'cv', seg=24); lathe(c, (0, 0, 1), [(0, .034), (.005, .034), (.007, .031), (.010, .031), (.012, .029), (.012, 0)], 'cv', 32)
        blob(rpoly([(c.x - .031, c.y - .026), (c.x + .031, c.y - .026), (c.x + .031, c.y + .026), (c.x - .031, c.y + .026)], .012), c.z + .034, c.z + .010, 'ap', .006, mids=((-.5, .001),))
    with part('vanos__unit'):
        yloft([(-1.520, 0, .281, .222, .100, .02), (-1.548, 0, .281, .218, .096, .02), (-1.556, 0, .281, .204, .084, .02)], 'ac')
        for s in (1, -1):
            cyl((s * .062, -1.553, .282), (s * .062, -1.580, .282), .037, 'ac', seg=28, ch=.004); cyl((s * .062, -1.579, .282), (s * .062, -1.586, .282), .020, 'bd', seg=6)
            for a in (45, 135, 225, 315): bolt((s * .062 + .030 * math.cos(math.radians(a)), -1.580, .282 + .030 * math.sin(math.radians(a))), (0, -1, 0), .0045, 'bd', washer=False)
        for x, z in ((-.096, .246), (.096, .246), (0, .318), (0, .245), (.098, .316), (-.098, .316)): bolt((x, -1.553, z), (0, -1, 0), .006, 'bd')
        # cast end piece at the intake side: block with three torx screws, barrel, lifting eye
        blob(rpoly([(.088, -1.612), (.142, -1.606), (.150, -1.560), (.128, -1.535), (.088, -1.540)], .010), .322, .238, 'ac', .009)
        cyl((.112, -1.604, .284), (.108, -1.634, .280), .0245, 'ac', seg=24, ch=.004); [bolt((.110 + .014 * math.cos(a), -1.633, .281 + .014 * math.sin(a)), (0, -1, 0), .0052, 'bd', washer=False) for a in (.5, 2.6, 4.7)]
        cyl((.140, -1.578, .300), (.190, -1.572, .304), .0150, 'ac', .0145, seg=22, ch=.003); ring((.150, -1.577, .301), (.158, -1.576, .3017), .0180, .013, 'ac', 22)
        cyl((.120, -1.580, .318), (.121, -1.582, .336), .0130, 'ac', seg=20)
        plate((.150, -1.592, .312), (1, 0, .1), (0, -.35, 1), rpoly([(-.012, -.030), (.012, -.030), (.017, .026), (.006, .040), (-.010, .036)], .007, 3), .004, 'bd')
        cyl((.112, -1.590, .240), (.116, -1.592, .214), .0105, 'bd', seg=6); cyl((.116, -1.592, .216), (.118, -1.593, .200), .0125, 'zn', seg=16)
    with part('vanos__solenoid-intake'): cyl((.182, -1.573, .3035), (.206, -1.570, .306), .0135, 'bk'); box((.213, -1.569, .3065), (.018, .020, .018), 'ap')
    with part('vanos__solenoid-exhaust'): cyl((-.106, -1.545, .262), (-.140, -1.545, .262), .013, 'bk'); box((-.146, -1.545, .262), (.018, .018, .018), 'ap')
    with part('vanos__oil-line'): tube([(-.09, -1.562, .236), (-.115, -1.560, .195), (-.105, -1.545, .10), (-.06, -1.535, .06)], .0045, 'st', 8, smooth=True); bolt((-.09, -1.562, .236), (0, -1, 0), .009)

# ---- centre cover over injectors and fuel rail, and the manifold beside it
czf = lambda x, y=0: .7895 + .145 * (x + .09) - .34 * max(0, -1.445 - y) - .012 * ss(-.080, -.093, x)
cend = lambda x: interp(x, [(-.093, -1.500), (0, -1.522), (.088, -1.464)])
with part('injectors__rail-cover'):
    us = [-.093, -.0915, -.088, -.083, -.078, -.04, 0, .03, .06, .080, .0855, .088]; vs = [0, .004, .012, .03, .075, .13, .5, .996, 1]
    cy = lambda x, v: cend(x) + (-.912 - cend(x)) * v
    drop = lambda x, v: -.006 * (v == 0) - .0018 * (v == .004) - .003 * (v == 1) - .004 * (x in (-.093, .088))
    solid(lambda x, v: (x, cy(x, v), czf(x, cy(x, v)) + drop(x, v)), lambda x, v: (x, cy(x, v), czf(x, cy(x, v)) - .020), us, vs, 'cv')
    ribs(czf, [-.0725 + .0112 * i for i in range(7)], [-1.5, -1.445, -1.2, -.918], .0070, .0028, end=lambda x: cend(x) + .010)
    ribs(czf, [-.0780, .0000], [-1.5, -1.445, -1.2, -.918], .0022, .0032, 'cv', end=lambda x: cend(x) + .007)
PK = [(CYL[i] + CYL[i + 1]) / 2 for i in range(5)]
with part('intake__manifold'):
    XA, XB = .1335, .2215
    def mz(x, y):
        z = interp(x, [(.108, .7690), (.128, .7690), (.1335, .7685), (.160, .7600), (.185, .7440), (.205, .7260), (.2175, .7120), (.2215, .7090), (.2240, .7130), (.228, .7145), (.254, .7130), (.259, .7090), (.262, .7000)])
        d = min((y - p for p in PK), key=abs); k = math.cos(max(-1, min(1, d / .0455)) * math.pi)
        z += -.0040 * k * ss(XA, XA + .02, x) * ss(XB, XB - .014, x)      # runners stand proud between the openings
        e = ss(-1.4665, -1.440, y) * ss(-.930, -.944, y)
        return z - .050 * (1 - math.sqrt(max(0, 1 - (1 - e) ** 2)))
    NX, NY = 10, 8; CXP = [XA + (XB - XA) * i / NX for i in range(NX + 1)]
    def pockets(bm):        # five deep rounded openings, meshed as rings so that their edges stay clean
        hx, hy = (XB - XA) / 2, .0455; cx = (XA + XB) / 2
        per = [(-1 + 2 * i / NX, -1) for i in range(NX)] + [(1, -1 + 2 * i / NY) for i in range(NY)] + [(1 - 2 * i / NX, 1) for i in range(NX)] + [(-1, 1 - 2 * i / NY) for i in range(NY)]
        for p in PK:
            R_ = [[bm.verts.new((cx + u * hx, p + v * hy, mz(cx + u * hx, p + v * hy))) for u, v in per]]
            def loop(ax, ay, dz, mix=0, n=3.6):
                g = []
                for u, v in per:
                    k = (abs(u) ** n + abs(v) ** n) ** (-1 / n); x, y = cx + .001 + (u * k * ax * (1 - mix) + u * hx * mix), p + (v * k * ay * (1 - mix) + v * hy * mix); g.append(bm.verts.new((x, y, mz(x, y) - dz)))
                R_.append(g)
            loop(.0420, .0310, .0, .35); loop(.0405, .0300, .0006); loop(.0390, .0286, .0028); loop(.0378, .0274, .0080); loop(.0366, .0262, .024); loop(.0345, .0245, .060); loop(.0290, .0200, .080); loop(.0150, .0110, .088)
            for A, B4 in zip(R_, R_[1:]):
                for j in range(len(per)): bm.faces.new((A[j], A[(j + 1) % len(per)], B4[(j + 1) % len(per)], B4[j]))
            bm.faces.new(R_[-1])
    vy = [-1.4665, -1.4645, -1.461, -1.456, -1.449, -1.440] + [p - .0455 + .091 * i / NY for p in PK for i in range(NY)] + [PK[4] + .0455, -.962, -.950, -.943, -.937, -.932, -.930]
    solid(lambda x, y: (x, y, mz(x, y)), .632, [.108, .120] + CXP + [.2240, .228, .241, .254, .259, .262], vy, 'ap', keep=lambda x, y: not (XA < x < XB and PK[0] - .0455 < y < PK[4] + .0455), extra=pockets)
    # chamfered strip along the edge of the centre cover
    st_ = [(.0920, .775), (.0920, .8035), (.0955, .8070), (.1085, .8055), (.1110, .8035), (.1275, .7835), (.1290, .7810), (.1290, .775)]
    loft([[(.110 + (x - .110) * k, y, .775 + (z - .775) * h) for x, z in st_] for y, k, h in ((-1.4625, .80, .45), (-1.4600, .92, .75), (-1.4540, 1, .95), (-1.4440, 1, 1), (-.915, 1, 1))], 'ap', .0012)
    for y in (-1.43, -1.20, -.97): box((.1335, y, .7710), (.014, .012, .010), 'ap', bevel=.002)
    yloft([(-1.418, .205, .618, .080, .070, .03), (-1.410, .205, .618, .112, .104, .035), (-1.400, .205, .618, .118, .112, .035), (-.965, .205, .618, .118, .112, .035), (-.950, .205, .618, .100, .092, .035)], 'ap')      # plenum
    for y in (-1.33, -1.10, -1.01): ring((.205, y - .003, .612), (.205, y + .003, .612), .0665, .05, 'ap', 24)
    for i in range(7): box((.2625, -1.40 + .0755 * i, .690), (.006, .012, .018), 'ap', bevel=.002)      # clips below the outer rail
    for x, y in ((.243, -1.438), (.243, -1.205), (.243, -.965)): bolt((x, y, .7125), (0, 0, 1), .0055, h=.004)
    for y in CYL:
        p = e2w(.118, y, .268); o = e2w(1, 0, 0) - e2w(0, 0, 0); sweep(spline([p, p + o * .042, (.055, y, .708), (.100, y, .716), (.150, y, .690)], 3), rrect(.050, .036, .014, 2), 'ap', up=(0, 1, 0))
    with xf(ENG): box((.127, -1.2025, .266), (.012, .52, .050), 'ap', bevel=.004)
with part('intake__disa-valve'): box((.281, -1.055, .632), (.034, .085, .060), 'ap', bevel=.006); cyl((.296, -1.055, .632), (.325, -1.055, .632), .023, 'ap'); box((.312, -1.092, .632), (.022, .020, .020), 'gp')
TB, TD = V((.262, -1.200, .618)), V((1, 0, 0))
with part('throttle__body'):
    ring(TB, TB + TD * .058, .0400, .0325, 'al', 32); box(TB + TD * .008, (.009, .096, .092), 'al', bevel=.006); [bolt(TB + TD * .012 + V((0, s * .039, t * .037)), TD, .005) for s in (1, -1) for t in (1, -1)]
    ring(TB + TD * .054, TB + TD * .060, .0430, .0325, 'al', 32); m = TB + TD * .032; cyl(m + V((0, -.036, 0)), m + V((0, -.066, 0)), .022, 'ap'); box(m + V((0, -.052, -.030)), (.045, .032, .030), 'ap', bevel=.004); cyl(m - V((0, .031, 0)), m + V((0, .031, 0)), .004, 'st'); lathe(m, TD, [(-.001, .0318), (.001, .0318)], 'cu', 26)
with part('throttle__gasket'): ring(TB - TD * .003, TB, .041, .0325, 'ru', 28, .0005)
with part('throttle__idle-control-valve'): cyl((.165, -1.33, .512), (.165, -1.235, .512), .021, 'al'); cyl((.165, -1.36, .512), (.165, -1.33, .512), .014, 'al'); box((.165, -1.222, .512), (.030, .026, .026), 'pl'); cyl((.165, -1.285, .512), (.196, -1.285, .568), .012, 'ru')
with part('ccv__vent-hose'):
    a = e2w(.096, -1.509, .380); hose([a, a + V((.022, -.010, .008)), (-.030, -1.532, .752), (.000, -1.524, .742), (.032, -1.480, .722), (.064, -1.455, .690), (.094, -1.425, .640), (.105, -1.388, .588)], .0112, 'ap', 14, rib=(.24, .46, 9), k=6)
    clamp(a + V((.014, -.007, .005)), (.022, -.010, .008), .0125); clamp((-.034, -1.532, .7525), (1, .1, -.1), .0118)
with part('ccv__connecting-line'): tube([(.140, -1.375, .575), (.152, -1.365, .580), (.166, -1.350, .592)], .0085, 'ru', 10, smooth=True)

# ---- between engine and radiator
OF, PR = V((.070, -1.532, 0)), V((.180, -1.516, 0))
with part('oil-filter__housing'):
    lathe((OF.x, OF.y, .618), (0, 0, 1), [(0, .030), (.006, .040), (.036, .043), (.038, .047), (.047, .047), (.049, .044), (.049, 0)], 'ac', 36); bar([(OF.x, OF.y + .01, .640), (.030, -1.490, .605), (.010, -1.470, .575)], [.06, .055, .05], [.040, .05, .05], 'ac', r=.012, smooth=False)
with part('oil-filter__cap'):
    lathe((OF.x, OF.y, .664), (0, 0, 1), [(0, .0475), (.003, .0490), (.012, .0490), (.014, .0475), (.044, .0470), (.053, .0440), (.061, .0370), (.066, .0260), (.067, .0180), (.067, 0)], 'ap', 44); lathe((OF.x, OF.y, .730), (0, 0, 1), [(0, .0175), (.014, .0175), (.016, .0155)], 'gp', 6); cyl((OF.x, OF.y, .7455), (OF.x, OF.y, .7472), .0110, 'gp', seg=16, ch=.0004)
    for i in range(24): a = math.pi * i / 12; box((OF.x + .0490 * math.cos(a), OF.y + .0490 * math.sin(a), .670), (.0025, .005, .011), 'ap', R(math.degrees(a), 'Z'), 0)
with part('oil-filter__pressure-switch'): lathe((OF.x + .036, OF.y - .018, .640), (1, -.5, 0), [(0, .010), (.008, .010)], 'st', 6); cyl((OF.x + .043, OF.y - .0215, .640), (OF.x + .060, OF.y - .030, .640), .009, 'pl')
with part('power-steering__reservoir'):
    lathe((PR.x, PR.y, .628), (0, 0, 1), [(0, .014), (.004, .030), (.016, .043), (.034, .0485), (.044, .0485), (.0455, .0505), (.0500, .0505), (.0515, .0485), (.066, .0460), (.078, .0385), (.084, .031), (.090, .0295), (.090, 0)], 'gb', 44)
    lathe((PR.x, PR.y, .716), (0, 0, 1), [(0, .0300), (.003, .0315), (.012, .0315), (.016, .0290), (.0175, .0150), (.0195, .0140), (.0195, 0)], 'gb', 32)
    for i in range(8):
        a = math.pi * i / 4 + .2; c, e = math.cos(a), math.sin(a); box((PR.x + c * .0265, PR.y + e * .0265, .7285), (.020, .0105, .017), 'gb', R(math.degrees(a), 'Z'), .0025)
with part('power-steering__hoses'):
    ps = e2w(PS[0] + .035, 0, PS[1] + .058); tube([(PR.x + .010, PR.y, .634), (.228, -1.514, .604), (.236, -1.508, .555), (ps.x, -1.50, ps.z)], .0085, 'ru', 12, smooth=True)
    p2 = e2w(PS[0], 0, PS[1] - .038); tube([(p2.x, -1.485, p2.z + .01), (p2.x - .002, -1.475, .345), (.205, -1.468, .300), (.175, F - .11, .285)], .0055, 'ru', 10, smooth=True)
    tube([(PR.x + .024, PR.y - .018, .640), (.250, -1.560, .600), (.290, -1.600, .500), (.310, -1.615, .40), (.30, -1.62, .30), (.24, -1.56, .262), (.17, F - .115, .262)], .0055, 'ru', 10, smooth=True)
with part('sump__dipstick'):      # red ring handle beside the manifold
    P0 = PARTS['sump__dipstick']; P0['v'].clear(); P0['f'].clear(); P0['m'].clear()
    tube([(.108, -1.24, .262), (.178, -1.255, .335), (.215, -1.275, .420), (.262, -1.318, .520), (.274, -1.350, .620), (.276, -1.362, .700)], .0050, 'bk', 10, smooth=True)
    c = V((.276, -1.363, .698)); cyl(c, c + V((0, -.002, .016)), .0085, 'rd', seg=14); cyl(c + V((0, -.002, .014)), c + V((0, -.004, .030)), .0045, 'rd', seg=10); q = c + V((0, -.012, .042)); sweep([q + V((math.cos(a) * .0160, math.sin(a) * .0145, math.sin(a) * .0075)) for a in (2 * math.pi * i / 26 for i in range(26))] + [q + V((.0160, 0, 0)), q + V((.01596, .0004, .0002))], rrect(.0062, .0085, .002, 2), 'rd', up=(0, -.45, .9))

# ---- airbox, air mass meter, boot, intake duct
with part('airbox__housing'):
    LP = [(.268, -1.454), (.470, -1.454), (.499, -1.482), (.506, -1.586), (.480, -1.598), (.350, -1.598), (.268, -1.572)]
    blob(rpoly([(.282, -1.462), (.462, -1.466), (.490, -1.492), (.494, -1.580), (.472, -1.590), (.355, -1.590), (.282, -1.566)], .014), .672, .555, 'ap', .004, mids=((-.5, -.002),))
    blob(rpoly([(x + (x - .385) * .035, y + (y + 1.52) * .06) for x, y in LP], .014), .681, .667, 'ap', .002)
    def lz(x, y): return .7600 - .030 * max(0, x - .30) - .05 * max(0, -1.50 - y)
    blob(rpoly(LP, .010), lz, .680, 'ap', .006, mids=((-.45, .0015), (-.9, .004)))
    # rounded snout reaching down towards the headlight
    def sn(y, x0, x1, zt, zb, r): return [(cx, y, cz) for cx, cz in [(x0, zb), (x1, zb)] + [(x1 - r + r * math.cos(a), zt - r + r * math.sin(a)) for a in (math.radians(90 * i / 7) for i in range(8))] + [(x0 + r + r * math.cos(a), zt - r + r * math.sin(a)) for a in (math.radians(90 + 90 * i / 7) for i in range(8))]]
    loft([sn(-1.540, .350, .486, .7535, .600, .012), sn(-1.566, .351, .485, .7518, .600, .018), sn(-1.588, .354, .484, .7470, .600, .025), sn(-1.606, .361, .482, .7375, .600, .034), sn(-1.622, .370, .480, .7210, .600, .042), sn(-1.636, .378, .479, .6960, .600, .046), sn(-1.646, .384, .477, .6720, .600, .040), sn(-1.652, .390, .473, .6440, .600, .022), sn(-1.654, .396, .468, .6260, .604, .010)], 'ap')
    blob(rpoly([(.341, -1.600), (.488, -1.600), (.486, -1.640), (.470, -1.662), (.392, -1.662), (.368, -1.636)], .010), .606, .592, 'ap', .002)
    for x, y, a in ((.262, -1.50, 0), (.262, -1.545, 0), (.5095, -1.50, 0), (.5110, -1.555, 0)): box((x, y, .678), (.006, .018, .040), 'st', bevel=.001)
    for x in (.40, .455): box((x, -1.6635, .600), (.018, .006, .030), 'st', bevel=.001)
    for y in (-1.475, -1.570): bar([(.500, y, .655), (.525, y, .660), (.548, y - .004, arch_z(y) - .02)], .030, .012, 'ap', r=.003, smooth=False); bolt((.530, y, .666), (0, 0, 1), .0085, 'bd')
    cyl((.341, -1.470, .690), (.341, -1.440, .690), .0430, 'ap', seg=30)
with part('airbox__filter'): box((.385, -1.522, .678), (.190, .110, .030), 'hs', bevel=.004)
with part('airbox__intake-snorkel'):       # neck from the lid, ribbed duct, wide flat duct over the radiator support
    A = V((.312, -1.552, .7140))
    N = [A, V((.262, -1.598, .7170)), V((.234, -1.627, .7190))]; sweep(N, [rrect(.124, .066, .020, 3), rrect(.094, .063, .022, 3), rrect(.080, .062, .026, 3)], 'ap', up=(0, 0, 1))
    P = [V((.236, -1.625, .7190)).lerp(V((.180, -1.675, .7240)), i / 19) for i in range(20)]; sweep(P, [rrect(.080 + d, .062 + d, .027, 4) for d in (.0055 if i % 2 else -.001 for i in range(20))], 'ap', up=(0, 0, 1))
    ring_ = [V((.185, -1.6708, .7236)), V((.162, -1.6905, .7255))]; sweep(ring_, rrect(.088, .068, .028, 4), 'ap', up=(0, 0, 1))
    sweep([V((.174, -1.680, .7245)), V((.142, -1.708, .7265)), V((.095, -1.742, .7270)), V((.050, -1.785, .7230))], [rrect(.080, .060, .024, 4), rrect(.090, .058, .024, 4), rrect(.115, .052, .022, 4), rrect(.120, .040, .016, 4)], 'ap', up=(0, 0, 1))
    box((.2890, -1.5700, .7480), (.0065, .100, .014), 'ap', R(40, 'Z'), .002)
def fcz(x, y): return min(.770 - .22 * max(0, -1.750 - y) - .55 * max(0, -1.905 - y), hood_z(x, y) - .009) - .010 * (abs(x + .04) / .2) ** 4
with part('airbox__fan-cover'):
    FCp = rpoly([(-.246, -1.742), (.118, -1.736), (.182, -1.772), (.176, -1.858), (.130, -1.874), (.122, -1.968), (-.205, -1.968), (-.212, -1.868), (-.246, -1.850)], .012)
    blob(FCp, fcz, lambda x, y: min(.704, fcz(x, y) - .020), 'ap', .007, mids=((-.6, .001),), inner=(.25, .5, .75, .9))
    for x, y in ((-.212, -1.806), (.150, -1.818)): z = fcz(x, y); ring((x, y, z - .004), (x, y, z + .0022), .0165, .0110, 'ap', 26); cyl((x, y, z - .002), (x, y, z + .0010), .0112, 'pl', seg=20, ch=.0003); lathe((x, y, z), (0, 0, 1), [(0, .0062), (.0035, .0055)], 'gp', 12)
with part('airbox__maf'):
    ring((.341, -1.448, .690), (.341, -1.372, .694), .0405, .035, 'gp', 34); [ring((.345, y, .690), (.345, y + .006, .690), .0435, .035, 'gp', 34) for y in (-1.442, -1.415)]; box((.341, -1.408, .7345), (.040, .038, .016), 'gp', bevel=.003); box((.351, -1.396, .7450), (.030, .022, .012), 'pl', bevel=.002); hose([(.366, -1.396, .745), (.384, -1.392, .748), (.392, -1.360, .742), (.388, -1.320, .72)], .0055, 'ru', 8)
    clamp((.341, -1.444, .690), (0, 1, 0), .0425)
with part('airbox__intake-boot'):
    P = spline([(.341, -1.388, .6935), (.341, -1.360, .6945), (.343, -1.318, .6950), (.344, -1.272, .690), (.348, -1.236, .672), (.348, -1.212, .644), (.338, -1.201, .624), (.318, -1.200, .618), (.306, -1.200, .618)], 7); m = len(P)
    sweep(P, [circ(.0405 + (.0045 if i % 2 and 9 < i < m - 18 else 0), 24) for i in range(m)], 'ap')
    clamp(P[3], P[5] - P[1], .0405); clamp(P[-4], P[-1] - P[-6], .0405)

# ---- expansion tank beside the radiator
with part('expansion-tank__tank'):
    blob(rpoly([(.270, -1.728), (.372, -1.728), (.380, -1.660), (.270, -1.660)], .016), lambda x, y: .682 - .10 * max(0, x - .31), .430, 'ap', .010, mids=((-.42, 0), (-.425, .004), (-.45, .004), (-.455, 0)))
    lathe((.271, -1.703, .660), (0, 0, 1), [(0, .030), (.030, .030), (.032, .027)], 'ap', 28); blob(rpoly([(.300, -1.716), (.332, -1.716), (.332, -1.682), (.300, -1.682)], .006), .698, .672, 'ap', .004)
    blob(rpoly([(.322, -1.722), (.374, -1.716), (.370, -1.662), (.318, -1.668)], .007), lambda x, y: .7130 + .12 * (x - .34), .684, 'ap', .004)      # level block
    for k in (0, 1): bar([(.339 + .014 * k, -1.700, .7142 + .0015 * k), (.339 + .014 * k, -1.680, .7142 + .0015 * k)], .004, .003, 'gp', r=.001, smooth=False)
    lathe((.352, -1.728, .640), (.2, -.3, 1), [(0, .018), (.030, .018), (.032, .021), (.044, .021), (.046, 0)], 'gp', 24)
with part('expansion-tank__cap'):
    c = V((.271, -1.703, .692)); lathe(c, (0, 0, 1), [(0, .0345), (.003, .0360), (.021, .0360), (.0245, .0335), (.0250, .0220), (.0240, .0215), (.0240, 0)], 'gp', 40)
    for a in (20, 140, 260): q = math.radians(a); box(c + V((.0365 * math.cos(q), .0365 * math.sin(q), .012)), (.006, .016, .018), 'gp', R(a, 'Z'), .002)
with part('expansion-tank__bleed-screw'): bolt((.306, -1.722, .682), (0, 0, 1), .006, 'pl')
with part('expansion-tank__level-sensor'): cyl((.330, -1.700, .432), (.330, -1.700, .405), .014, 'pl'); box((.330, -1.700, .398), (.022, .026, .016), 'pl')
with part('expansion-tank__hose'): tube([(.300, -1.690, .435), (.300, -1.688, .405), (.296, -1.700, .365), (.287, -1.738, .345)], .010, 'ru', 12, smooth=True)
with part('radiator__air-guide'):       # black panels that close the gaps beside the radiator
    for s in (1, -1): sheet(lambda u, v: (s * (.312 + .086 * u), -1.838 + .012 * u, .30 + .385 * v), [0, .5, 1], [0, .5, 1], .002, 'ap'); sheet(lambda u, v: (s * (.258 + .136 * u), -1.812 + .215 * v, .384), [0, .5, 1], [0, .5, 1], .002, 'ap')
with part('radiator__hose-heater'):       # coolant hose passing below the ribbed duct
    hose([(-.060, -1.612, .565), (-.030, -1.634, .612), (.020, -1.646, .640), (.100, -1.650, .645), (.180, -1.646, .635), (.245, -1.655, .610), (.276, -1.668, .585)], .0170, 'ru', 16); clamp((.060, -1.6485, .6435), (1, -.05, .06), .0170); clamp((.215, -1.6505, .624), (1, -.15, -.35), .0170)

# ---- right front corner: washer tank
with part('wipers__washer-tank'):
    WP2 = rpoly([(-.668, -1.560), (-.650, -1.578), (-.560, -1.602), (-.552, -1.612), (-.462, -1.620), (-.432, -1.600), (-.412, -1.530), (-.412, -1.500), (-.500, -1.432), (-.512, -1.424), (-.600, -1.448), (-.668, -1.462)], .013, 4)
    wt = lambda x, y: min(.7480 + .16 * (y + 1.50) - .10 * max(0, x + .47) + .012 * ss(-.60, -.50, x), hood_z(x, y) - .018) - .007 * ss(-1.555, -1.570, y) - .004 * ss(.012, 0, abs(x + .575)) * ss(-1.47, -1.50, y)
    blob(WP2, wt, lambda x, y: max(.500, wing_z(-x, y) + .006), 'wt', .014, mids=((-.22, 0), (.702, .0008), (.700, .0045), (.692, .0045), (.690, 0), (.655, -.002), (.6262, -.003), (.6260, -.003), (.58, -.004), (.54, -.005)), erb=.008, split=(.6261, 'wf'))
    c = V((-.522, -1.452, wt(-.522, -1.452))); lathe(c - V((0, 0, .004)), (0, 0, 1), [(0, .030), (.010, .029), (.011, .031), (.019, .031), (.021, .029), (.0215, 0)], 'wt', 30); box(c + V((0, 0, .0190)), (.040, .008, .006), 'wt', R(30, 'Z'), .002); box(c + V((-.034, .012, .012)), (.014, .012, .006), 'wt', R(-20, 'Z'), .002)
    bar([(-.440, -1.612, .665), (-.424, -1.606, .60), (-.424, -1.604, .54)], .012, .008, 'wt', r=.002, up=(1, 0, 0))
with part('wipers__washer-pump'): cyl((-.436, -1.630, .518), (-.436, -1.630, .580), .0125, 'pl', seg=16); box((-.436, -1.632, .588), (.026, .024, .018), 'pl', bevel=.003); hose([(-.436, -1.640, .525), (-.430, -1.655, .55), (-.385, -1.640, .60), (-.375, -1.50, .60), (-.385, -1.20, .66)], .0045, 'ru', 8)

# ---- bulkhead: cabin filter housing, seals, rear corner compartments
def cfz(x, y): return min(.8720 + .245 * (y + 1.150) - .20 * max(0, abs(x) - .12) ** 1.6, hood_z(x, max(y, -1.0)) - .026)
with part('cabin-filter__housing'):
    CP = rpoly([(-.312, -1.118), (-.268, -1.158), (.268, -1.158), (.312, -1.118), (.318, -1.028), (.300, -1.014), (-.300, -1.014), (-.318, -1.028)], .022, 5)
    blob(CP, lambda x, y: cfz(x, y) - .012, lambda x, y: .834, 'gp', .005, mids=((-.4, 0),), inner=(.3, .6, .88))
    # step and front lip of the housing, clips along the edge
    blob(rpoly([(-.262, -1.128), (.262, -1.128), (.278, -1.050), (-.278, -1.050)], .016), lambda x, y: cfz(x, y) - .006, lambda x, y: cfz(x, y) - .020, 'gp', .004, inner=(.3, .6, .88))
    for x in (-.255, .255): blob(rpoly([(x - .022, -1.062), (x + .022, -1.062), (x + .022, -1.030), (x - .022, -1.030)], .005), cfz(x, -1.045) - .003, cfz(x, -1.045) - .020, 'gp', .003)
    lathe((-.02, -1.072, cfz(0, -1.072) - .013), (0, .2, 1), [(0, .009), (.012, .008), (.018, .004), (.018, 0)], 'bd', 14)
with part('cabin-filter__cable-duct'):       # long wiring duct below the front lip, over the rear of the engine
    cd = lambda x: (x, -1.182 + .030 * (abs(x) / .30) ** 2, .8440 - .20 * max(0, abs(x) - .10) ** 1.5)
    bar([cd(x) for x in (-.310, -.24, -.16, -.08, 0, .08, .16, .24, .310)], .030, .022, 'ap', r=.005); bar([V(cd(x)) + V((0, .010, .012)) for x in (-.305, -.20, -.10, 0, .10, .20, .305)], .010, .006, 'ap', r=.002)
    for x in (-.25, -.155, -.05, .05, .155, .25): p = V(cd(x)); box(p + V((0, -.010, .010)), (.024, .018, .009), 'ap', bevel=.002); box(p + V((0, -.0165, .002)), (.013, .005, .016), 'pl', bevel=.001)
with part('cabin-filter__element'): box((0, -1.082, .846), (.50, .090, .020), 'hs', bevel=.002)
with part('cabin-filter__seal'):
    def lip(pts, closed=False, k=5):      # rubber profile: round bead on a flat foot
        P = spline(pts, k); 
        if closed: P = P[:-1] + [P[0].lerp(P[1], .0), P[0].lerp(P[1], .02)]
        q = [(-.0105, -.012), (.0105, -.012), (.0105, -.004), (.0070, -.002)] + [(.0088 * math.cos(math.radians(a)), .003 + .0086 * math.sin(math.radians(a))) for a in range(-10, 191, 25)] + [(-.0070, -.002), (-.0105, -.004)]
        sweep(P, q, 'sl', up=(0, 0, 1))
    at = lambda x, y, d=0: (x, y, seal_z(x, y) - d)
    # main loop round the filter housing
    FL = [(.318, -1.118), (.300, -1.150), (.262, -1.172), (.18, -1.180), (0, -1.183), (-.18, -1.180), (-.262, -1.172), (-.300, -1.150), (-.318, -1.118), (-.326, -1.070), (-.330, -1.010)]
    fz = lambda x, y: min(.8780 + .24 * (y + 1.170) - .20 * max(0, abs(x) - .12) ** 1.6, seal_z(x, max(y, -1.0)))
    lip([(x, y, fz(x, y)) for x, y in [(.330, -1.010), (.326, -1.070)] + FL])
    lip([(x, -1.005, min(.8945, seal_z(x, -1.0))) for x in (-.655, -.58, -.45, -.33, -.18, 0, .18, .33, .45, .58, .655)])      # rear run in front of the wipers
    for s in (1, -1):
        lip([(s * x, y, min(seal_z(x, y), fz(x, y) + 9 * max(0, x - .322))) for x, y in PQ[::1]] + [(s * .690, -1.268, seal_z(.69, -1.268)), (s * .688, -1.20, seal_z(.688, -1.20)), (s * .682, -1.10, seal_z(.682, -1.10)), (s * .664, -1.025, seal_z(.664, -1.025)), (s * .650, -1.003, seal_z(.65, -1.003))])
with part('cabin-filter__cowl-panel'):       # plastic panel between the seal and the windscreen
    cp = lambda x, v: (x, -.996 + (.106 + .0 * x) * v - .012 * v * 0, min(.893, hood_z(x, -1.0) - .015) - .008 * ss(.33, .40, abs(x)) + (.050 - .16 * max(0, abs(x) - .1) ** 1.3) * v)
    sheet(cp, [-.40, -.36, -.30, -.24, -.12, 0, .06, .12, .20, .30, .36, .40], [0, .12, .16, .5, .8, 1], .0025, 'ap')
    ct = lambda x: interp(abs(x), [(.38, .8925), (.40, .8890), (.55, .8660), (.65, .8540), (.71, .8450)])      # outer ends, below the painted cowl of the shell
    for s in (1, -1): sheet(lambda x, v: (s * x, -1.002 + .085 * v, ct(x) - .004 + .012 * v), [.38, .46, .54, .62, .70], [0, .5, 1], .0025, 'ap')

# ---- left rear compartment: brakes and engine electronics
with part('brake-booster__reservoir'):
    zloft([(.652, .440, -1.040, .026, .100, .010), (.700, .440, -1.040, .040, .105, .012), (.712, .436, -1.045, .078, .120, .018), (.745, .436, -1.045, .084, .126, .018), (.747, .436, -1.045, .090, .132, .018), (.752, .436, -1.045, .090, .132, .018), (.754, .436, -1.045, .084, .126, .018), (.785, .436, -1.045, .076, .116, .020), (.794, .436, -1.045, .056, .096, .020)], 'wt')
    lathe((.430, -1.052, .790), (0, 0, 1), [(0, .030), (.004, .0325), (.020, .0325), (.022, .0300), (.022, .0240), (.0195, .0235), (.0195, 0)], 'pl', 32); cyl((.430, -1.052, .8090), (.430, -1.052, .8110), .0225, 'wt', seg=26, ch=.0004)
    box((.430, -1.104, .770), (.030, .018, .020), 'pl', bevel=.003)
with part('brake-booster__vacuum-hose'): hose([(.470, -.970, .690), (.486, -.984, .770), (.478, -.985, .830), (.440, -.975, .848), (.400, -.968, .825), (.372, -.970, .750), (.325, -.956, .690), (.275, -.946, .630), (.240, -.947, .600)], .0085, 'ru', 12)
with part('dme__box'):
    DP = rpoly([(.512, -1.186), (.648, -1.206), (.652, -1.040), (.566, -1.018), (.512, -1.060)], .010)
    blob(DP, .775, lambda x, y: max(.690, arch_z(y) + .008 if x > .56 else .690), 'ap', .003); blob([(x + (x - .585) * .05, y + (y + 1.11) * .05) for x, y in DP], lambda x, y: .8080 - .10 * max(0, x - .60) + .05 * (y + 1.11), .772, 'cv', .006)
with part('dme__control-unit'): box((.578, -1.110, .744), (.035, .130, .070), 'al', bevel=.003); box((.556, -1.110, .735), (.012, .110, .045), 'pl')
with part('dme__harness-box'):       # engine wiring box beside the manifold
    blob(rpoly([(.266, -1.330), (.297, -1.330), (.297, -1.186), (.266, -1.186)], .005), .7480, .670, 'cv', .005, mids=((.735, 0), (.7345, .0025), (.729, .0025), (.7285, 0))); cyl((.284, -1.190, .715), (.284, -1.165, .715), .013, 'ru', seg=16)
with part('dme__wiring-loom'):
    hose([(-.300, -1.158, .842), (-.330, -1.180, .822), (-.336, -1.205, .775), (-.330, -1.225, .715), (-.318, -1.232, .655), (-.306, -1.222, .600)], .0125, 'ru', 12, rib=(.42, .97, 20))
    hose([(.284, -1.170, .715), (.288, -1.120, .735), (.296, -1.135, .790), (.292, -1.155, .835)], .0110, 'ru', 12, rib=(.1, .7, 10))
    hose([(.398, -1.215, .770), (.392, -1.240, .755), (.384, -1.262, .690), (.374, -1.290, .620), (.372, -1.310, .570)], .0165, 'ap', 14, rib=(.10, .97, 16), amp=.003)
    hose([(.310, -1.165, .805), (.352, -1.200, .790), (.341, -1.250, .770), (.360, -1.330, .742), (.368, -1.372, .738)], .0042, 'ru', 8)
    hose([(-.420, -1.215, .800), (-.408, -1.228, .77), (-.392, -1.240, .70), (-.378, -1.260, .60), (-.372, -1.40, .57), (-.375, -1.60, .56)], .0075, 'ru', 10, rib=(.05, .95, 40), amp=.0014)
    for s in (1, -1): hose([(s * .640, -1.292, .812), (s * .668, -1.330, .775), (s * .694, -1.410, .748), (s * .698, -1.500, .738), (s * .684, -1.560, .705), (s * .650, -1.600, .665)], .0055, 'ru', 8)
with part('battery__jump-terminal'):       # B+ terminal on the bulkhead, cable along to the engine
    blob(rpoly([(-.470, -1.252), (-.398, -1.232), (-.390, -1.200), (-.462, -1.214)], .006), .8380, .775, 'ap', .004); cyl((-.402, -1.216, .8300), (-.378, -1.206, .8330), .0105, 'rd', seg=16)
    hose([(-.380, -1.207, .8330), (-.355, -1.196, .8400), (-.320, -1.184, .8420), (-.285, -1.176, .8420)], .0078, 'ap', 10); box((-.345, -1.192, .8400), (.012, .022, .022), 'pl', bevel=.002)
with part('ac__lines'):
    w = e2w(AC[0] - .01, 0, AC[1] + .056)
    tube([(w.x, -1.452, w.z), (w.x - .03, -1.455, w.z + .02), (-.375, -1.52, .42), (-.372, -1.70, .50), (-.345, -1.83, .575), (-.30, -1.868, .60)], .0065, 'al', 10, smooth=True)
    hose([(-.350, -.900, .690), (-.345, -1.000, .672), (-.342, -1.150, .650), (-.342, -1.300, .628), (-.336, -1.440, .610), (-.326, -1.540, .590), (-.318, -1.600, .565)], .0165, 'is', 16, rib=(.03, .97, 46), amp=.0010)
    hose([(-.318, -1.598, .566), (-.322, -1.640, .555), (-.340, -1.690, .575), (-.352, -1.722, .590)], .0105, 'al', 12); hose([(-.330, -1.560, .580), (-.352, -1.500, .540), (w.x - .02, -1.46, w.z + .05), (w.x + .012, -1.442, w.z)], .0095, 'al', 10)
    ring((-.334, -1.668, .562), (-.342, -1.692, .576), .0145, .009, 'al', 18); lathe((-.346, -1.700, .580), (-.8, -.2, .5), [(0, .007), (.020, .007), (.022, .010), (.034, .010), (.034, 0)], 'pl', 14)
