"""Tools for modelling wheels, used by wheels.py.
Millimetres while modelling; metres in the file. u,v: the wheel seen from outside (u right = car's rear, v up), x: outwards, 0 = middle of the rim width.
A face is a drawn 2D layout (spokes, windows, pockets) laid over a turned front profile; every edge gets a real radius and a crowned section, all normals are exact."""
import json, math, os, struct, sys, warnings, numpy as np, shapely
warnings.filterwarnings('ignore')
import bpy
from mathutils.geometry import delaunay_2d_cdt
from shapely.geometry import Polygon, LineString, Point, MultiPolygon
from shapely.ops import unary_union
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../static/kit')) + '/'; TAU = 2 * math.pi
MATS = {'rim': ((.42, .43, .45), .75, .42), 'lip': ((.80, .81, .83), 1, .13), 'rim-dark': ((.055, .057, .062), .6, .5), 'steelbolt': ((.22, .21, .20), .8, .45), 'trim': ((.012, .012, .013), 0, .55), 'chrome': ((.75, .76, .78), 1, .15), 'machined': ((.72, .73, .75), 1, .24), 'paint': ((.36, .42, .48), .6, .4), 'accent': ((.55, .02, .025), .1, .4), 'carbon': ((.018, .018, .02), .3, .3)}   # machined: diamond cut, keeps its colour; paint: the colour of the car; accent: red detail
PCD, BORE = 60., 36.3   # radius of the bolt circle (5x120), radius of the centre bore (72.6)
def ss(a, b, x): t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def ang(a): return np.array([math.cos(a), math.sin(a)])
def unit(a): return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)

class Mesh:
    def __init__(s): s.p = {}
    def add(s, node, mat, P, N, F):
        P, N, F = np.asarray(P, float).reshape(-1, 3), np.asarray(N, float).reshape(-1, 3), np.asarray(F, int).reshape(-1, 3)
        g = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); k = np.linalg.norm(g, axis=1) > 1e-7; F, g = F[k], g[k]
        f = (g * N[F].sum(1)).sum(1) < 0; F[f] = F[f][:, ::-1]; s.p.setdefault((node, mat), []).append((P, unit(N), F))
    def save(s, path):
        """Write the mesh and return its triangle count after welding vertices."""
        J = dict(asset={'version': '2.0', 'generator': 'wheels.py'}, scene=0, scenes=[{'nodes': []}], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[]); B = bytearray(); mi = {}
        def acc(a, t, target, mm=False):
            while len(B) % 4: B.append(0)
            J['bufferViews'].append(dict(buffer=0, byteOffset=len(B), byteLength=a.nbytes, target=target)); B.extend(a.tobytes()); q = dict(bufferView=len(J['bufferViews']) - 1, componentType={'f': 5126, 'H': 5123, 'I': 5125}[a.dtype.char], count=a.size if t == 'SCALAR' else len(a), type=t)
            if mm: q['min'], q['max'] = a.min(0).tolist(), a.max(0).tolist()
            J['accessors'].append(q); return len(J['accessors']) - 1
        nodes = {}
        triangles = 0
        for (n, m), l in s.p.items(): nodes.setdefault(n, []).append((m, l))
        for n, ml in nodes.items():
            prim = []
            for m, l in ml:
                o = np.cumsum([0] + [len(p) for p, _, _ in l]); P = np.concatenate([p for p, _, _ in l]); N = np.concatenate([q for _, q, _ in l]); F = np.concatenate([f + b for (_, _, f), b in zip(l, o)])
                key = np.round(np.c_[P * 200, N * 200]).astype(np.int64); _, ix, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); F = inv.reshape(-1)[F]; P, N = P[ix], N[ix]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
                triangles += len(F)
                P = np.c_[P[:, 2], P[:, 1], -P[:, 0]] / 1000; N = np.c_[N[:, 2], N[:, 1], -N[:, 0]]   # (u, v, x) -> app axes (x, y up, z forward = -u)
                if m not in mi: c, me, ro = MATS[m]; mi[m] = len(J['materials']); J['materials'].append(dict(name=m, doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=[*c, 1], metallicFactor=me, roughnessFactor=ro)))
                prim.append(dict(attributes=dict(POSITION=acc(P.astype('f'), 'VEC3', 34962, True), NORMAL=acc(N.astype('f'), 'VEC3', 34962)), indices=acc(F.astype('H' if len(P) < 65536 else 'I').ravel(), 'SCALAR', 34963), material=mi[m]))
            J['meshes'].append(dict(name=n, primitives=prim)); J['nodes'].append(dict(name=n, mesh=len(J['meshes']) - 1)); J['scenes'][0]['nodes'].append(len(J['nodes']) - 1)
        while len(B) % 4: B.append(0)
        J['buffers'] = [dict(byteLength=len(B))]; j = json.dumps(J, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
        open(path, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(B)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(B), 0x004E4942) + bytes(B))
        return triangles

# ---------- turned parts ----------
def fillet(pts, dflt=1.5, step=.42):
    """polyline [(r, x[, radius])] -> dense points and normals with round corners. The material is on the right of the direction of travel; normals point left."""
    P = [np.array(p[:2], float) for p in pts]; R = [p[2] if len(p) > 2 else dflt for p in pts]; out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b = P[i - 1] - P[i], P[i + 1] - P[i]; la, lb = np.linalg.norm(a), np.linalg.norm(b); a, b = a / la, b / lb; c = np.clip(a @ b, -1, 1); th = math.acos(c)
        if th > math.pi - .02 or R[i] <= 0: out.append(P[i]); continue
        t = min(R[i] / math.tan(th / 2), la * .49, lb * .49); r = t * math.tan(th / 2); k = max(1, int((math.pi - th) / (step if R[i] >= 4 else max(step, .62)) + .8)); o = P[i] + (a + b) / np.linalg.norm(a + b) * r / math.sin(th / 2); s, e = P[i] + a * t - o, P[i] + b * t - o; w = math.pi - th
        out += [o + (s * math.sin((1 - q) * w) + e * math.sin(q * w)) / math.sin(w) for q in np.linspace(0, 1, k + 1)]
    out.append(P[-1]); return np.array(out)
def pnorm(Q, crease=math.radians(38)):
    d = np.diff(Q, axis=0); L = np.linalg.norm(d, axis=1); k = np.r_[True, L > 1e-6]; Q = Q[k]; d = unit(np.diff(Q, axis=0)); n = np.c_[-d[:, 1], d[:, 0]]; seg = []
    s = 0
    for i in range(1, len(Q)):
        if i == len(Q) - 1 or n[i - 1] @ n[i] < math.cos(crease):
            m = n[s:i]; v = np.vstack([m[:1], unit(m[:-1] + m[1:]) if len(m) > 1 else np.empty((0, 2)), m[-1:]]); seg.append((Q[s:i + 1], v)); s = i
    return seg
def lathe(M, node, mat, Q, n=96, c=(0, 0), phase=0, N=None):
    """Q: (r, x) points; the visible side is on the left of the direction of travel"""
    a = phase + np.arange(n) * TAU / n; C, S = np.cos(a), np.sin(a)
    for q, m in ([(np.asarray(Q), np.asarray(N))] if N is not None else pnorm(np.asarray(Q, float))):
        k = len(q); P = np.stack([c[0] + q[:, :1] * C, c[1] + q[:, :1] * S, np.repeat(q[:, 1:], n, 1)], -1).reshape(-1, 3); V = np.stack([m[:, :1] * C, m[:, :1] * S, np.repeat(m[:, 1:], n, 1)], -1).reshape(-1, 3)
        i = np.arange(k * n).reshape(k, n); j = np.roll(i, -1, 1); a_, b, c_, d = i[:-1].ravel(), i[1:].ravel(), j[1:].ravel(), j[:-1].ravel(); M.add(node, mat, P, V, np.r_[np.c_[a_, b, c_], np.c_[a_, c_, d]])

def cap_lathe(M, mat, profile, n, c=(0, 0)):
    """Cap sections run from the outer collar to the centre. Reverse them so the front faces out."""
    lathe(M, 'wheel__cap', mat, profile[::-1], n, c)

# ---------- the front profile ----------
class Prof:
    """smooth curve x(r) through a few points; exact slope"""
    def __init__(s, pts, sig=2.5):
        p = np.array(pts, float); s.r = np.arange(0, p[-1, 0] + 30, .25); z = PchipInterpolator(p[:, 0], p[:, 1])(np.clip(s.r, p[0, 0], p[-1, 0])); s.z = gaussian_filter1d(z, sig / .25, mode='nearest'); s.d = np.gradient(s.z, .25)
    def __call__(s, r): return np.interp(r, s.r, s.z)
    def grad(s, p): r = np.hypot(*p.T); return p / np.maximum(r, 1e-9)[:, None] * np.interp(r, s.r, s.d)[:, None]
    def at(s, p): return s(np.hypot(*p.T))
class Relief:
    """profile plus a relief f(p) -> height, slope measured"""
    def __init__(s, base, f): s.b, s.f = base, f
    def at(s, p): return s.b.at(p) + s.f(p)
    def grad(s, p): e = .05; return s.b.grad(p) + np.c_[s.f(p + [e, 0]) - s.f(p - [e, 0]), s.f(p + [0, e]) - s.f(p - [0, e])] / (2 * e)
    def __call__(s, r): return s.b(r)

# ---------- drawing ----------
def rot(P, a): c, s = math.cos(a), math.sin(a); return np.asarray(P, float) @ np.array([[c, s], [-s, c]])
def spoke(st, a=0):
    """st: [(r, sideways offset of the middle, width)], drawn along the +u axis, smooth sides; turned by a"""
    st = np.array(st, float); r = np.linspace(st[0, 0], st[-1, 0], 40); f = PchipInterpolator if len(st) > 2 else (lambda x, y: (lambda q: np.interp(q, x, y)))
    o, w = f(st[:, 0], st[:, 1])(r), f(st[:, 0], st[:, 2])(r); d = np.gradient(o, r); n = unit(np.c_[-d, np.ones_like(d)]); c = np.c_[r, o]; return Polygon(rot(np.r_[c + n * w[:, None] / 2, (c - n * w[:, None] / 2)[::-1]], a)).buffer(0)
def disc(r, c=(0, 0)): return Point(*c).buffer(r, quad_segs=48)
def polys(g): return [q for q in (g.geoms if hasattr(g, 'geoms') else [g]) if q.geom_type == 'Polygon' and q.area > 12]
def rounded(g, rc, out=0):
    g = g.buffer(-rc, quad_segs=12).buffer(rc, quad_segs=12)
    return g if not out else g.buffer(out, quad_segs=12).buffer(-out, quad_segs=12)
def windows(r0, r1, spokes, rc=6, out=0): return polys(rounded(disc(r1).difference(disc(r0)).difference(unary_union(spokes)), rc, out))
def fan(n, f, a0=math.pi / 2): return [f(a0 + k * TAU / n) for k in range(n)]
def resample(poly, tol, mx):
    """closed loop with points where it bends; returns points and normals pointing away from the polygon"""
    q = np.array(poly.exterior.coords)[:-1]
    if not poly.exterior.is_ccw: q = q[::-1]
    L = poly.exterior.length; m = max(200, int(L / .25)); q = np.r_[q, q[:1]]; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; t = np.linspace(0, s[-1], m, endpoint=False); p = np.c_[np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])]; p = gaussian_filter1d(p, .9 / (L / m), axis=0, mode='wrap')
    d = np.roll(p, -1, 0) - np.roll(p, 1, 0); a = np.unwrap(np.arctan2(d[:, 1], d[:, 0])); da = gaussian_filter1d(np.abs(np.diff(np.r_[a, a[0] + TAU])), 1.2 / (L / m), mode='wrap'); h = L / m; k = da / h   # curvature
    dens = np.maximum(1 / mx, np.sqrt(k / (8 * tol))); dens = gaussian_filter1d(dens, 1. / h, mode='wrap'); c = np.r_[0, np.cumsum(dens * h)]; n = max(10, int(round(c[-1]))); i = np.interp(np.arange(n) * c[-1] / n, c, np.arange(m + 1)); f = i % 1; i = i.astype(int)
    P = p[i % m] * (1 - f)[:, None] + p[(i + 1) % m] * f[:, None]; D = unit(d); D = unit(D[i % m] * (1 - f)[:, None] + D[(i + 1) % m] * f[:, None]); return P, np.c_[D[:, 1], -D[:, 0]]
def strip(a, b): j, k = np.roll(a, -1), np.roll(b, -1); return np.r_[np.c_[a, b, k], np.c_[a, k, j]]
def cdt(P, loops, keep):
    E = [(int(l[i]), int(l[(i + 1) % len(l)])) for l in loops for i in range(len(l))]; V, _, F, orig, *_ = delaunay_2d_cdt([tuple(map(float, p)) for p in P], E, [], 0, 1e-6)
    V = np.array([tuple(v) for v in V]); F = np.array([f for f in F if len(f) == 3], int); bad = len(V) - len(P); c = V[F].mean(1); return V, F[keep(c)], bad
def face(M, node, mat, wins, front, back, r_in, r_out, edge=4., crown=2.5, cw=18., pockets=(), n_out=96, n_in=48, tol=.2, mx=24., draft=3., grid=11., walls=None, ridge=False, back_side=True, wall_mat=None, arcs=(0, 28, 56, 90), full=False):
    """wins: holes through the disc; pockets: [(polygon, floor(p)->x or number, corner radius)]"""
    allw = [(w, None, None) for w in wins] + [(p[0], p[1], p[2] if len(p) > 2 else 2.) for p in pockets]; rings = [LineString(w.exterior.coords) for w, _, _ in allw]
    tree = unary_union(rings + [disc(r_in).exterior, disc(r_out).exterior]); shapely.prepare(tree); P, Z, N, F, last, info = [], [], [], [], [], []; base = 0
    ph = math.pi / 2; ts = arcs
    for w, fl, rad in allw:
        p, n = resample(w, tol, mx); m = len(p); t = np.arange(.5, cw * 1.05, .25); d = shapely.distance(tree, shapely.points(p[:, None] + n[:, None] * t[None, :, None])); ok = d >= t - .12; h = t[np.where(ok.all(1), len(t) - 1, np.maximum(ok.argmin(1) - 1, 0))]
        h2 = np.minimum(h, gaussian_filter1d(np.minimum(np.minimum(h, np.roll(h, 1)), np.roll(h, -1)), .8, mode='wrap')) * .93; e = np.minimum(edge, (.99 if full else .8) * h2); ids = []
        dist = [(e * (1 - math.cos(math.radians(a))), e * (1 - math.sin(math.radians(a))), 1 / max(math.tan(math.radians(a)), 1e-3)) for a in ts] + [(e + (h2 - e) * q, 0 * e, 0) for q in (() if full else (1.,) if crown < .8 else (.45, 1.))]
        for d_, dr, sl in dist:
            s = np.clip(d_ / h2, 0, 1); hh = h2 / cw * 1.; c = crown * np.minimum(hh * 1.4, 1) * (0 if fl is not None else ss(84, 112, np.hypot(*p.T)) if ridge else 1)   # narrow spokes get less crown, the hub stays flat
            if ridge: drop, slope = c * (1 - s), c / h2
            else: drop, slope = c * (1 - s) ** 2, 2 * c * (1 - s) / h2
            q = p + n * d_[:, None]; P.append(q); z = front.at(q) - dr - drop; Z.append(z); g = front.grad(q) + n * (slope + sl)[:, None]; N.append(unit(np.c_[-g, np.ones(m)])); ids.append(np.arange(base, base + m)); base += m
        for a, b in zip(ids[:-1], ids[1:]): F.append(strip(a, b))
        last.append(ids[-1]); info.append((p, n, ids[0], Z[-len(dist)], fl, rad))
    co = np.arange(n_out) * TAU / n_out; po = r_out * np.c_[np.cos(co), np.sin(co)]; ci = np.arange(n_in) * TAU / n_in; pi_ = r_in * np.c_[np.cos(ci), np.sin(ci)]
    for q in (po, pi_): P.append(q); Z.append(front.at(q)); N.append(unit(np.c_[-front.grad(q), np.ones(len(q))])); last.append(np.arange(base, base + len(q))); base += len(q)
    P2 = np.concatenate(P); solid = unary_union([Polygon(P2[l]).buffer(0) for l in last[:-2]] or [Polygon()]); region = Polygon(po).difference(Polygon(pi_)).difference(solid); shapely.prepare(region); bnd = region.boundary; shapely.prepare(bnd)
    g = []
    for i, r in enumerate(np.arange(r_in + grid * .8, r_out - grid * .4, grid)): k = max(8, int(TAU * r / grid / 1.25 / 5) * 5); a = (np.arange(k) + .5 * (i % 2)) * TAU / k + ph; g.append(r * np.c_[np.cos(a), np.sin(a)])
    g = np.concatenate(g) if g else np.empty((0, 2)); q = shapely.points(g); g = g[shapely.contains(region, q) & (shapely.distance(bnd, q) > grid * .42)]
    P.append(g); Z.append(front.at(g)); N.append(unit(np.c_[-front.grad(g), np.ones(len(g))])); P2 = np.concatenate(P); u = np.concatenate(last + [np.arange(base, base + len(g))]); mp = -np.ones(len(P2), int); mp[u] = np.arange(len(u))
    V, T, bad = cdt(P2[u], [mp[l] for l in last], lambda c: shapely.contains(region, shapely.points(c)))
    if bad: print('   cdt: layout crosses itself,', bad, 'extra points')
    Pf, Zf, Nf = np.concatenate(P), np.concatenate(Z), np.concatenate(N)
    if len(V) == len(u): F.append(u[T])
    else: z = front.at(V); k = len(Pf); Pf = np.r_[Pf, V]; Zf = np.r_[Zf, z]; Nf = np.r_[Nf, unit(np.c_[-front.grad(V), np.ones(len(V))])]; F.append(T + k)
    M.add(node, mat, np.c_[Pf, Zf], Nf, np.concatenate(F))
    # the sides of windows and pockets
    bl = []; wm = wall_mat or mat
    for p, n, _, zt, fl, rad in info:
        m = len(p); i = np.arange(m)
        if fl is None:
            zb = back(np.hypot(*p.T)); q = p - n * draft; e2 = 2.; dz = np.maximum(zt - zb, 1); nn = unit(np.c_[-n, np.full(m, draft / dz.mean())]); lo = unit(np.c_[-n * .75, np.full(m, -.66)]); q2 = q + n * e2 * .8
            pp = np.r_[np.c_[p, zt], np.c_[q, zb + e2], np.c_[q2, zb]]; vn = np.r_[np.c_[-n, np.zeros(m)], nn, lo]; M.add(node, wm, pp, vn, np.r_[strip(i, i + m), strip(i + m, i + 2 * m)]); bl.append(q2)
        else:
            f = (lambda q: np.full(len(q), float(fl))) if not callable(fl) else fl; q0 = p - n * .6; q1 = p - n * (.6 + rad); f0, f1 = f(q0) + rad, f(q1); mid = p - n * (.6 + rad * .3); fm = f(mid) + rad * .3; up = np.c_[np.zeros((m, 2)), np.ones(m)]
            gr = (lambda q: np.c_[f(q + [.05, 0]) - f(q - [.05, 0]), f(q + [0, .05]) - f(q - [0, .05])] / .1); fn = unit(np.c_[-gr(q1), np.ones(m)]); pp = np.r_[np.c_[p, zt], np.c_[q0, np.minimum(f0, zt)], np.c_[mid, np.minimum(fm, zt)], np.c_[q1, f1]]; side = np.c_[-n, np.zeros(m)]
            M.add(node, wm, pp, np.r_[side, side, unit(side + fn), fn], np.r_[strip(i, i + m), strip(i + m, i + 2 * m), strip(i + 2 * m, i + 3 * m)]); pg = Polygon(q1).buffer(0); shapely.prepare(pg); b = pg.bounds; gx = grid * .9
            s = np.array([(x, y) for x in np.arange(b[0], b[2], gx) for y in np.arange(b[1], b[3], gx)] or np.empty((0, 2))).reshape(-1, 2)
            if len(s): k = shapely.points(s); s = s[shapely.contains(pg, k) & (shapely.distance(pg.boundary, k) > gx * .45)]
            if not callable(fl): s = s[:0]
            V, T, _ = cdt(np.r_[q1, s], [i], lambda c: shapely.contains(pg, shapely.points(c))); M.add(node, wm, np.c_[V, f(V)], unit(np.c_[-gr(V), np.ones(len(V))]), T)
    if back_side:
        rb = BORE; k = 60; c = np.arange(k) * TAU / k; L = bl + [r_out * np.c_[np.cos(c), np.sin(c)], rb * np.c_[np.cos(c), np.sin(c)]]; mids = [r * np.c_[np.cos(c[::2]), np.sin(c[::2])] for r in np.arange(rb + 14, r_out - 6, 16)]
        Q = np.concatenate(L); o = np.cumsum([0] + [len(l) for l in L]); lp = [np.arange(o[i], o[i + 1]) for i in range(len(L))]; reg = Polygon(L[-2]).difference(Polygon(L[-1])).difference(unary_union([Polygon(l).buffer(0) for l in bl] or [Polygon()])); shapely.prepare(reg); mm = np.concatenate(mids); q = shapely.points(mm); mm = mm[shapely.contains(reg, q) & (shapely.distance(reg.boundary, q) > 3)]
        V, T, _ = cdt(np.r_[Q, mm], lp, lambda c: shapely.contains(reg, shapely.points(c))); r = np.hypot(*V.T); z = back(r); g = (back(r + .5) - back(r - .5)); M.add(node, mat, np.c_[V, z], np.c_[V / r[:, None] * g[:, None], -np.ones(len(V))], T)

# ---------- shared parts ----------
class Size:
    def __init__(s, inch, width, et): s.inch, s.width, s.et = inch, width, et; s.S = inch * 12.7 - .4; s.F = s.S + 17.3; s.W = width * 12.7; s.X = s.W + 11; s.rw = s.S - 5; s.k = (s.rw - 78) / 135.  # S bead seat, F flange, X outer edge, rw window end, k spoke length against a 17
def barrel(M, z, ring, xb, r_from=None, lip='rim', inner='rim', step=None, n=96, dish=None):
    """ring: (r, x) where the front face ends. xb: back of the disc there. dish: extra points between ring and edge for deep lips"""
    S, F, W, X = z.S, z.F, z.W, z.X
    pts = [ring] + (dish or [(S + 1.5, ring[1] + .35 * (X - ring[1]), 9)])
    # Leave room for the sloping face behind long spokes at the bead seat.
    seat = min(W - 5, np.interp(S, *np.array([p[:2] for p in pts]).T) - 5)
    pts += [(F - 4.2, X - 1.0, 3.5), (F, X - 1.2, 2.6), (F + .1, W + 1, 0), (S + 4.5, seat + 4, 0), (S + .3, seat)]
    lathe(M, 'wheel__rim', lip, fillet(pts), n if lip == 'rim' else 64)
    # Keep the tyre bed behind the visible dish and outside the inner barrel, even on deep rims.
    well_x = min(seat - 18, W - 32, xb - 12, ring[1] - 16)
    out = np.array([(S + .3, seat), (S, well_x + 10), (S - 17, well_x), (S - 17, well_x - 34), (S - 1, well_x - 50), (S, -W + 5), (S + 4.5, -W + .5), (F, -W - 1), (F, -X + 1.2), (F - 4, -X + 1)]); lathe(M, 'wheel__rim', inner, out, 36)   # under the tyre
    r0 = (r_from or z.rw) - 1.5; xr = xb + 4; well = S - 21.5; x1 = well_x; far = x1 - 38
    ins = [(F - 4, -X + 1), (S + 3, -X + 4, 5), (S - 6, -X + 14, 8), (S - 8.5, far - 14, 10), (well, far, 10), (well, x1, 10), (r0, xr, 4), (r0 + 6, xr + 3)]; lathe(M, 'wheel__rim', inner, fillet(ins, 2, .75), 56)
def bolts(M, xs, a0=math.pi / 2, node='wheel__bolts', mat='steelbolt', lug=False):
    """five wheel bolts, 17 mm hexagon with a domed end and a cone seat"""
    for k in range(5):
        c = PCD * ang(a0 + k * TAU / 5); lathe(M, node, mat, [(8.2, xs + 5.2), (11.2, xs + 4.6), (11.9, xs + 3.6), (12, xs)], 14, c)
        r, h, t = 9.6, xs + 17.5, 5.; a = np.arange(6) * TAU / 6 + .3 * k; H = c + r * np.c_[np.cos(a), np.sin(a)]; m = (a + TAU / 12)
        for i in range(6):   # flanks, then a turned chamfer
            j = (i + 1) % 6; nn = np.r_[ang(m[i]), 0]; M.add(node, mat, [[*H[i], xs + 4], [*H[j], xs + 4], [*H[j], h - 2.2], [*(c + (H[i] + H[j] - 2 * c) / 2), h - 1.2], [*H[i], h - 2.2]], [nn] * 5, [(0, 1, 2), (0, 2, 3), (0, 3, 4)])
        ch = []
        for i in range(12): b = a[0] + i * TAU / 12; rr = r if i % 2 == 0 else r * math.cos(TAU / 12); ch.append([*(c + rr * ang(b)), h - (2.2 if i % 2 == 0 else 1.2)])
        dir_ = np.array([[*ang(a[0] + i * TAU / 12), 0] for i in range(12)]); i = np.arange(12); q1 = np.c_[c + 7. * dir_[:, :2], np.full(12, h)]; q2 = np.c_[c + 5.4 * dir_[:, :2], np.full(12, h)]; q3 = np.c_[c + 5. * dir_[:, :2], np.full(12, h - 1.4)]; n1 = unit(dir_ * .5 + [0, 0, .9]); up = np.tile([0, 0, 1.], (12, 1))
        M.add(node, mat, np.r_[ch, q1], np.r_[n1, n1], strip(i, i + 12)); M.add(node, mat, np.r_[q1, q2, q2, q3, [[*c, h - 1.4]]], np.r_[up, up, -dir_, up, up[:1]], np.r_[strip(i, i + 12), strip(i + 24, i + 36), np.c_[i + 36, np.roll(i, -1) + 36, np.full(12, 48)]])
def seats(xs, r=13.6, a0=math.pi / 2): return [(disc(r, PCD * ang(a0 + k * TAU / 5)), xs, 1.6) for k in range(5)]
def cap(M, x, r=34.2, kind='dome', ring='rim', centre='rim-dark', bore_to=None):
    """centre cap without a logo. dome: clipped-in cap, bright ring, arched middle; cup: deep motorsport cap with a turned hollow; hex: central nut look"""
    L = lambda m, q: cap_lathe(M, m, fillet(q, 1, .9), 28)
    def arch(m, r1, x0, h, k=5): q = np.linspace(r1, .01, k); cap_lathe(M, m, np.c_[q, x0 + h * (1 - (q / r1) ** 2)], 28)
    if kind == 'dome':
        L(ring, [(r + .6, x - 9), (r + .4, x - .4, 1.6), (r - 3.4, x + 1.6, 1.4), (r - 4.6, x - .8)]); L('chrome', [(r - 4.6, x - .8), (r - 4.8, x + 2.2, .8), (r - 7.4, x + 2.6, .8), (r - 8, x + .9)]); arch(centre, r - 8, x + .9, 4.6)
    if kind == 'cup':
        L(ring, [(r + .4, x - 9), (r + .2, x + 8, 2.4), (r - 5, x + 11, 2.5), (r - 9, x + 9.5, 1.5), (r - 11, x + 5.5, 1)]); L('chrome', [(r - 11, x + 5.5), (r - 11.2, x + 7.2, .6), (r - 13, x + 7.2, .6), (r - 13.4, x + 6)]); arch(centre, r - 13.4, x + 6, 3.4, 4)
    if kind == 'hex':
        cap_lathe(M, ring, fillet([(r + 1, x - 9), (r + .6, x + 3, 2), (r - 3, x + 5, 1.5), (r - 5, x + 4)], 1, .9), 32); a = np.arange(6) * TAU / 6 + TAU / 12; i = np.arange(6); R1 = r - 5
        for k in range(6): d = ang(a[k] + TAU / 12); A, B = R1 * ang(a[k]), R1 * ang(a[k] + TAU / 6); M.add('wheel__cap', ring, [[*A, x + 3], [*B, x + 3], [*B, x + 12], [*A, x + 12]], [[*d, 0]] * 4, [(0, 1, 2), (0, 2, 3)]); M.add('wheel__cap', ring, [[*A, x + 12], [*B, x + 12], [*(B * .93), x + 14], [*(A * .93), x + 14]], [unit(np.array([*d, 1.]))] * 4, [(0, 1, 2), (0, 2, 3)])
        H = np.c_[.93 * R1 * np.c_[np.cos(a), np.sin(a)], np.full(6, x + 14)]; q = R1 * .62; m = 36; b = np.arange(m) * TAU / m; I = np.c_[q * np.c_[np.cos(b), np.sin(b)], np.full(m, x + 14)]; V, T, _ = cdt(np.r_[H[:, :2], I[:, :2]], [np.arange(6), np.arange(6, 6 + m)], lambda c: np.hypot(*c.T) > q * .99); M.add('wheel__cap', ring, np.c_[V, np.full(len(V), x + 14)], [[0, 0, 1]] * len(V), T); cap_lathe(M, 'chrome', fillet([(q, x + 14), (q - .6, x + 12, .3), (q - 1.8, x + 13, .6), (q - 2.4, x + 12)], 1, .9), 36); arch(centre, q - 2.4, x + 12, 3, 4)
def valve(M, r, x, a, tilt=.35):
    """rubber valve with cap, leaning outwards"""
    k = Mesh(); lathe(k, 'v', 'trim', fillet([(5.6, -6), (5.4, 2, 1), (3.9, 5, 1), (3.6, 22, .6), (2.9, 23)], 1, .9)[::-1], 8); lathe(k, 'v', 'chrome', fillet([(3.3, 22), (3.9, 23, .4), (3.9, 31, 1.2), (.01, 31.4)], 1, .9)[::-1], 8); c, s = math.cos(tilt), math.sin(tilt); d = ang(a); t = np.array([-d[1], d[0]]); R3 = np.array([[*(d * c), s], [*t, 0], [*(-d * s), c]])
    for (_, m), l in k.p.items():
        for P, N, F in l: M.add('wheel__rim', m, P @ R3 + [*(d * r), x], N @ R3, F)
def rimbolts(M, r, x, n, size=4.3, mat='chrome'):
    """small assembly bolts of a wheel made of pieces"""
    for k in range(n):
        a = (k + .5) * TAU / n; c = r * ang(a); b = a + np.arange(6) * TAU / 6; d = np.c_[np.cos(b), np.sin(b), np.zeros(6)]; H = np.r_[[*c, x] + d * size, [*c, x + 3.] + d * size, [*c, x + 3.] + d * size, [[*c, x + 3.7]]]; i = np.arange(6); M.add('wheel__rim', mat, H, np.r_[d, d, unit(d * .35 + [0, 0, 1]), [[0, 0, 1]]], np.r_[strip(i, i + 6), np.c_[i + 12, np.roll(i, -1) + 12, np.full(6, 18)]])
