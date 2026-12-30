"""Surfaces for body parts: sections with rounded corners swept along a plan curve, trimmed in parameter space, normals from the smooth surface.
Frame: metres, Z up, front = -Y, car left = +X. write() turns that into glTF (x left, y up, z forward)."""
import json, struct, os, numpy as np
from scipy.interpolate import RectBivariateSpline, make_lsq_spline, CubicSpline, BSpline, PchipInterpolator
from scipy.spatial import Delaunay, cKDTree
import shapely
from shapely.geometry import Polygon, LineString, Point
R = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')) + '/'; KIT = R + 'static/kit/'
def ss(a, b, x): t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)

# ---------- the car ----------
_car = None
def car():
    """{(node, material): (V, F, N)} of body.glb in this frame"""
    global _car
    if _car is None:
        b = open(R + 'static/models/body.glb', 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); d = b[28 + n:]; C = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}; K = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}
        def A(i): a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; t = np.dtype(C[a['componentType']]); k = K[a['type']]; o = v.get('byteOffset', 0) + a.get('byteOffset', 0); return np.frombuffer(d[o:o + t.itemsize * k * a['count']], t).reshape(-1, k)
        _car = {}
        for nd in j['nodes']:
            if 'mesh' in nd:
                for p in j['meshes'][nd['mesh']]['primitives']: _car[(nd['name'], j['materials'][p['material']]['name'])] = (A(p['attributes']['POSITION']).astype(float)[:, [0, 2, 1]] * [1, -1, 1], A(p['indices']).reshape(-1, 3).astype(int), A(p['attributes']['NORMAL']).astype(float)[:, [0, 2, 1]] * [1, -1, 1])
    return _car
class Rays:
    """rays against chosen car nodes"""
    def __init__(s, names, mats=('paint', 'trim')):
        from embreex import rtcore_scene as rs; from embreex.mesh_construction import TriangleMesh
        s.T = np.concatenate([P[F] for (n, m), (P, F, _) in car().items() if m in mats and any(n.startswith(k) for k in names)]); s.Nn = np.concatenate([N[F] for (n, m), (P, F, N) in car().items() if m in mats and any(n.startswith(k) for k in names)])
        s.scene = rs.EmbreeScene(); TriangleMesh(s.scene, s.T.astype(np.float32))
    def hit(s, o, d):
        o, d = np.broadcast_arrays(np.atleast_2d(np.asarray(o, float)), np.atleast_2d(np.asarray(d, float))); h = s.scene.run(o.astype(np.float32).copy(), d.astype(np.float32).copy(), query='DISTANCE').astype(float); p = o + d * h[:, None]; p[h > 50] = np.nan; return p
def boundary(node, mat='paint'):
    P, F, _ = car()[(node, mat)]; u, inv = np.unique(np.round(P, 4), axis=0, return_inverse=True); f = inv.ravel()[F]; e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1); q, c = np.unique(e, axis=0, return_counts=True); return u[q[c == 1]]

# ---------- curves ----------
class Plan:
    """symmetric plan curve through points (x>=0, y), arc length u from the centre, outward normal"""
    def __init__(s, pts, knots=9, ext=.06, w=None):
        p = np.array(pts, float); q = np.concatenate([p[::-1] * [-1, 1], p[1:] if p[0, 0] == 0 else p]); t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; t -= t[-1] / 2; L = t[-1]
        k = np.linspace(-L, L, knots)[1:-1] if np.isscalar(knots) else np.r_[-np.array(knots)[::-1], np.array(knots)]; k = np.sign(k) * L * (np.abs(k) / L) ** .72 if np.isscalar(knots) else k; T = np.r_[[-L] * 4, k, [L] * 4]; sp = make_lsq_spline(t, q, T, 3)
        v = np.linspace(-L, L, 1601); c = sp(v); c = (c + c[::-1] * [-1, 1]) / 2; d0 = unit(c[-1] - c[-8]); m = np.linspace(0, ext, 40)[1:, None]; c = np.concatenate([(c[-1] + d0 * m)[::-1] * [-1, 1], c, c[-1] + d0 * m])
        a = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; a -= a[-1] / 2; s.L = a[-1]; s.f = CubicSpline(a, c); s.sign = -1 if c[len(c) // 2, 1] < 0 else 1; s.err = np.abs(np.linalg.norm(sp(t) - q, axis=1)).max()
    def __call__(s, u): return s.f(u)
    def n(s, u): d = unit(s.f(u, 1)); return np.stack([d[..., 1], -d[..., 0]], -1) * (1 if s.sign < 0 else -1)
def rounded(pts, r, step=.006, arc=7, closed=True):
    """polygon with a radius per corner -> evenly sampled loop"""
    p = np.array(pts, float); n = len(p); r = np.broadcast_to(r, n); out = []
    for i in range(n):
        if not closed and i in (0, n - 1): out.append(p[i:i + 1]); continue
        a, b = p[i - 1] - p[i], p[(i + 1) % n] - p[i]; la, lb = np.linalg.norm(a), np.linalg.norm(b); a /= la; b /= lb; h = np.arccos(np.clip(a @ b, -1, 1)) / 2
        if np.pi / 2 - h < .02 or r[i] < 1e-5: out.append(p[i:i + 1]); continue
        l = min(r[i] / np.tan(h), .49 * la, .49 * lb); w = np.sin(h); t = np.linspace(0, 1, max(arc, int(l * 2 / step)))[:, None]; q = ((1 - t) ** 2 * (p[i] + a * l) + 2 * w * t * (1 - t) * p[i] + t * t * (p[i] + b * l)) / ((1 - t) ** 2 + 2 * w * t * (1 - t) + t * t); out.append(q)
    q = np.concatenate(out); q = np.concatenate([q, q[:1]]) if closed else q; res = [q[0]]
    for a, b in zip(q[:-1], q[1:]):
        k = max(1, int(np.ceil(np.linalg.norm(b - a) / step))); res += [a + (b - a) * v for v in np.arange(1, k + 1) / k]
    res = np.array(res); return res[:-1] if closed else res
def mirror(p): q = np.array(p, float)[::-1].copy(); q[:, 0] *= -1; return q

# ---------- surfaces ----------
D = 4   # fine samples per mesh cell
class Surface:
    """S(i, j): i = cell column along the length, j = cell row down the section; P given on the fine grid (nu*D+1, nv*D+1, 3)"""
    def __init__(s, P, flip=False):
        s.P = P; s.nu, s.nv = (P.shape[0] - 1) // D, (P.shape[1] - 1) // D; s.i, s.j = np.arange(P.shape[0]) / D, np.arange(P.shape[1]) / D; s.f = [RectBivariateSpline(s.i, s.j, P[..., k], kx=3, ky=3) for k in range(3)]; s.sg = -1 if flip else 1
    def at(s, q): q = np.asarray(q, float); return np.stack([f.ev(q[..., 0], q[..., 1]) for f in s.f], -1)
    def nrm(s, q): q = np.asarray(q, float); a = np.stack([f.ev(q[..., 0], q[..., 1], dx=1) for f in s.f], -1); b = np.stack([f.ev(q[..., 0], q[..., 1], dy=1) for f in s.f], -1); return unit(np.cross(a, b)) * s.sg
    def find(s, xy, ax=(0, 2), rows=None, front=None):
        """(i, j) of points given by two coordinates (ax); rows limits the search, front = mask function on P"""
        xy = np.asarray(xy, float); P = s.P; m = np.ones(P.shape[:2], bool)
        if rows: m &= (s.j >= rows[0]) & (s.j <= rows[1])
        if front is not None: m &= front(P)
        ii, jj = np.nonzero(m); _, k = cKDTree(P[ii, jj][:, ax]).query(xy); q = np.stack([s.i[ii[k]], s.j[jj[k]]], -1)
        for _ in range(14):
            r = np.stack([s.f[a].ev(q[:, 0], q[:, 1]) for a in ax], -1) - xy; A = np.stack([np.stack([s.f[a].ev(q[:, 0], q[:, 1], dx=1), s.f[a].ev(q[:, 0], q[:, 1], dy=1)], -1) for a in ax], -2); d = np.linalg.solve(A + np.eye(2) * 1e-12, r[..., None])[..., 0]; q = q - np.clip(d, -1.5, 1.5); q[:, 0] = np.clip(q[:, 0], 0, s.nu); q[:, 1] = np.clip(q[:, 1], 0, s.nv)
        e = np.abs(np.stack([s.f[a].ev(q[:, 0], q[:, 1]) for a in ax], -1) - xy).max()
        if e > 5e-4: print('   find: worst miss %.1f mm' % (e * 1e3))
        return q
def fillets(Q, rad, cells):
    """Q (nu, k, 2) corners, rad per corner (scalar or per u), cells = [seg0, arc1, seg1, arc2, ...] -> (nu, sum*D+1, 2)"""
    nu, k, _ = Q.shape; out = []; a = Q[:, 0]
    for c in range(1, k):
        if c < k - 1:
            u, v = Q[:, c - 1] - Q[:, c], Q[:, c + 1] - Q[:, c]; lu, lv = np.linalg.norm(u, axis=1), np.linalg.norm(v, axis=1); u = u / lu[:, None]; v = v / lv[:, None]; h = np.arccos(np.clip((u * v).sum(1), -1, 1)) / 2; r = np.broadcast_to(rad[c - 1], nu)
            l = np.minimum(np.minimum(r / np.tan(np.maximum(h, 1e-3)), .49 * lu), .49 * lv); l = np.where(np.pi / 2 - h < 1e-3, .2 * np.minimum(lu, lv), l); p0, p1, p2 = Q[:, c] + u * l[:, None], Q[:, c], Q[:, c] + v * l[:, None]; w = np.sin(h)[:, None, None]
        else: p0 = Q[:, c]
        n = cells[2 * (c - 1)] * D; t = (np.arange(n) / n)[None, :, None]; out.append(a[:, None] * (1 - t) + p0[:, None] * t)
        if c < k - 1:
            n = cells[2 * c - 1] * D; t = (np.arange(n) / n)[None, :, None]; out.append(((1 - t) ** 2 * p0[:, None] + 2 * w * t * (1 - t) * p1[:, None] + t * t * p2[:, None]) / ((1 - t) ** 2 + 2 * w * t * (1 - t) + t * t)); a = p2
    out.append(Q[:, -1:]); return np.concatenate(out, 1)
def sweep(plan, u, Q, rad, cells, bump=None):
    """u (nu*D+1) plan positions, Q(nu.., k, 2) = (offset outward, z)"""
    dz = fillets(Q, rad, cells); c, n = plan(u), plan.n(u); d, z = dz[..., 0], dz[..., 1]
    if bump is not None: x = c[:, None, 0] + n[:, None, 0] * d; y = c[:, None, 1] + n[:, None, 1] * d; d = d + bump(x, y, z, u[:, None] * np.ones_like(d))
    S = Surface(np.stack([c[:, None, 0] + n[:, None, 0] * d, c[:, None, 1] + n[:, None, 1] * d, z], -1)); k = len(u) // 2 // D; g = np.array([[k, .5 * S.nv], [k, .4 * S.nv], [k, .6 * S.nv]]); S.sg = 1 if (S.nrm(g)[:, :2] @ plan.n(u[k * D])).mean() > 0 else -1; return S
def spaced(L0, L1, n, dens):
    """n cells between L0 and L1, cell size inversely proportional to dens(u) -> fine positions"""
    t = np.linspace(L0, L1, 4001); w = dens(t) * np.ones_like(t); a = np.r_[0, np.cumsum((w[1:] + w[:-1]) / 2)]; return np.interp(np.linspace(0, a[-1], n * D + 1), a, t)

def uz(S, U, q, rows=None):
    """(u, z) -> index space on a swept surface whose z falls with every row"""
    q = np.asarray(q, float); i = np.interp(q[:, 0], U, S.i); a = np.full(len(q), float(rows[0]) if rows else 0.); b = np.full(len(q), float(rows[1]) if rows else float(S.nv))
    for _ in range(40): m = (a + b) / 2; hi = S.f[2].ev(i, m) > q[:, 1]; a = np.where(hi, m, a); b = np.where(hi, b, m)
    return np.stack([i, (a + b) / 2], 1)
def u_of_x(plan, x): v = np.linspace(0, plan.L, 3000); X = plan(v)[:, 0]; k = np.argmax(X); return np.sign(x) * np.interp(np.abs(x), X[:k + 1], v[:k + 1])
def u_of_y(plan, y): v = np.linspace(plan.L * .3, plan.L, 3000); Y = plan(v)[:, 1] * plan.sign; return np.interp(-np.asarray(y, float) * plan.sign, -Y, v)
# ---------- meshes ----------
class Part:
    """collects (V, N, F, UV) per (node, material)"""
    def __init__(s): s.m = {}
    def add(s, node, mat, V, N, F, UV=None):
        V, N, F = np.asarray(V, float).reshape(-1, 3), np.asarray(N, float).reshape(-1, 3), np.asarray(F, int).reshape(-1, 3)
        if len(F): s.m.setdefault((node, mat), []).append((V, N, F, UV))
    def both(s, node, mat, V, N, F):
        """adds it and its mirror; '-l' / 'fl' / ... in the node name change side"""
        s.add(node, mat, V, N, F); V = np.array(V, float).reshape(-1, 3) * [-1, 1, 1]; N = np.array(N, float).reshape(-1, 3) * [-1, 1, 1]
        z, d = node.split('__'); g = lambda t: t[:-1] + 'r' if t[-2:] in ('-l', 'fl', 'rl') else t; s.add(g(z) + '__' + g(d), mat, V, N, np.asarray(F, int).reshape(-1, 3)[:, ::-1])
    def tris(s): return sum(len(f) for L in s.m.values() for _, _, f, _ in L)
    def write(s, id, slot, name, replaces, note='', **more):
        J = {'asset': {'version': '2.0', 'generator': 'body_lib'}, 'scene': 0, 'scenes': [{'nodes': []}], 'nodes': [], 'meshes': [], 'materials': [], 'accessors': [], 'bufferViews': [], 'buffers': [{}]}; B = bytearray(); M = {}; nodes = {}
        base = {'paint': (.012, .012, .014, .25, .22), 'trim': (.012, .012, .013, 0, .55), 'gap': (.006, .006, .007, 0, .9), 'chrome': (.75, .76, .78, 1, .15), 'lens': (.85, .9, .95, 0, .05, .22), 'amber': (.85, .2, .008, 0, .15, .93), 'tail': (.55, .015, .012, 0, .12, .55), 'plate': (.75, .75, .73, 0, .5), 'mirror': (.6, .65, .7, 1, .05), 'steelbolt': (.22, .21, .2, .8, .45), 'glass': (.03, .04, .045, 0, .05, .42), 'carbon': (.018, .018, .02, .3, .3), 'lip': (.01, .01, .011, 0, .32), 'mesh': (.015, .015, .016, .2, .5), 'soot': (.012, .011, .01, .2, .85), 'halo': (.86, .87, .88, 0, .35), 'led-white': (.88, .89, .90, 0, .3), 'led-red': (.42, .02, .015, 0, .3), 'led-amber': (.80, .28, .02, 0, .3), 'reflector': (.80, .81, .83, 1, .08), 'housing': (.012, .012, .013, .1, .35), 'projector': (.55, .62, .72, .2, .03, .55), 'tailclear': (.75, .76, .76, 0, .1, .4), 'tailamber': (.75, .15, .005, 0, .12, .6), 'lens-red': (.45, .012, .012, 0, .08, .42), 'lens-dark': (.02, .02, .022, 0, .06, .55), 'yellow': (.95, .72, .05, 0, .05, .45), 'burnt': (.22, .24, .42, 1, .22), 'red': (.55, .02, .025, .1, .4), 'gloss': (.010, .010, .011, 0, .06), 'm-blue': (.05, .33, .72, 0, .3), 'm-navy': (.012, .022, .16, 0, .3)}   # halo, led-*: light up in the app; burnt: blued titanium
        def acc(a, t, typ, tgt, mm=False):
            while len(B) % 4: B.append(0)
            a = np.ascontiguousarray(a, t); J['bufferViews'].append({'buffer': 0, 'byteOffset': len(B), 'byteLength': a.nbytes, 'target': tgt}); B.extend(a.tobytes()); d = {'bufferView': len(J['bufferViews']) - 1, 'componentType': {np.float32: 5126, np.uint16: 5123, np.uint32: 5125}[t], 'count': len(a) if typ != 'SCALAR' else a.size, 'type': typ}
            if mm: d['min'], d['max'] = [float(x) for x in a.min(0)], [float(x) for x in a.max(0)]
            J['accessors'].append(d); return len(J['accessors']) - 1
        total = 0
        for (node, mat), L in sorted(s.m.items()):
            V, N, F, U, k = [], [], [], [], 0
            for v, n, f, uv in L: V.append(v); N.append(n); F.append(f + k); U.append(np.zeros((len(v), 2)) if uv is None else uv); k += len(v)
            V, N, F, U = map(np.concatenate, (V, N, F, U)); a = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1); F = F[a > 1e-10]
            key = np.round(np.concatenate([V * 2e5, N * 500, U * 1e4], 1)).astype(np.int64); _, ix, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); V, N, U, F = V[ix], unit(N[ix]), U[ix], inv.ravel()[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
            assert np.isfinite(V).all() and np.isfinite(N).all(), (node, mat)
            g = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); bad = (g * N[F].sum(1)).sum(1) < 0; F[bad] = F[bad][:, ::-1]; total += len(F)   # winding follows the normals
            if mat not in M: c = base[mat]; M[mat] = len(M); q = {'name': mat, 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorFactor': [*c[:3], c[5] if len(c) > 5 else 1], 'metallicFactor': c[3], 'roughnessFactor': c[4]}}; q.update({'alphaMode': 'BLEND'} if len(c) > 5 else {}); J['materials'].append(q)
            at = {'POSITION': acc(V[:, [0, 2, 1]] * [1, 1, -1], np.float32, 'VEC3', 34962, True), 'NORMAL': acc(N[:, [0, 2, 1]] * [1, 1, -1], np.float32, 'VEC3', 34962)}
            if mat == 'plate': at['TEXCOORD_0'] = acc(U, np.float32, 'VEC2', 34962)
            if node not in nodes: nodes[node] = len(J['meshes']); J['meshes'].append({'name': node, 'primitives': []}); J['nodes'].append({'name': node, 'mesh': nodes[node]}); J['scenes'][0]['nodes'].append(nodes[node])
            J['meshes'][nodes[node]]['primitives'].append({'attributes': at, 'indices': acc(F.reshape(-1), np.uint16 if len(V) < 65535 else np.uint32, 'SCALAR', 34963), 'material': M[mat]})
        while len(B) % 4: B.append(0)
        J['buffers'][0]['byteLength'] = len(B); j = json.dumps(J, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4); os.makedirs(KIT, exist_ok=True)
        open(KIT + id + '.glb.tmp', 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(B)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(B), 0x004E4942) + bytes(B)); os.replace(KIT + id + '.glb.tmp', KIT + id + '.glb')
        json.dump({'id': id, 'slot': slot, 'name': name, 'replaces': replaces, 'note': note, **more, 'triangles': total}, open(KIT + id + '.json', 'w'), indent=1); print(f'{id}: {total} triangles, {len(J["nodes"])} nodes')
def trimmed(S, domain, loops, margin=.32):
    """Delaunay mesh of the domain (index space polygon, or None for all) minus the loops. Returns V, N, F, refined boundary curves"""
    if domain is None: domain = np.concatenate([np.stack([np.arange(S.nu + 1), np.zeros(S.nu + 1)], 1), np.stack([np.full(S.nv, S.nu), np.arange(1, S.nv + 1)], 1), np.stack([np.arange(S.nu - 1, -1, -1), np.full(S.nu, S.nv)], 1), np.stack([np.zeros(S.nv - 1), np.arange(S.nv - 1, 0, -1)], 1)]).astype(float)
    B = [np.asarray(domain, float)] + [np.asarray(l, float) for l in loops]; poly = Polygon(B[0], B[1:]); assert poly.is_valid, shapely.is_valid_reason(poly); shapely.prepare(poly)
    g = np.stack(np.meshgrid(np.arange(S.nu + 1.), np.arange(S.nv + 1.), indexing='ij'), -1).reshape(-1, 2); p = shapely.points(g); g = g[shapely.contains(poly, p) & (shapely.distance(poly.boundary, p) > margin)]
    for it in range(12):
        n = [len(b) for b in B]; off = np.r_[0, np.cumsum(n)]; q = np.concatenate(B + [g]); jit = q + np.random.default_rng(1).normal(0, 1e-7, q.shape); T = Delaunay(jit).simplices
        E = set(map(tuple, np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1).tolist())); miss = 0
        for k, b in enumerate(B):
            new = []
            for i in range(len(b)):
                a_, b_ = off[k] + i, off[k] + (i + 1) % len(b); new.append(b[i])
                if (min(a_, b_), max(a_, b_)) not in E: new.append((b[i] + b[(i + 1) % len(b)]) / 2); miss += 1
            B[k] = np.array(new)
        if not miss: break
    assert not miss, 'boundary not recovered'
    c = q[T].mean(1); T = T[shapely.contains(poly, shapely.points(c))]; e1, e2 = q[T[:, 1]] - q[T[:, 0]], q[T[:, 2]] - q[T[:, 0]]; ar = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]); T = T[ar > 1e-6]
    ar = ar[ar > 1e-6]; assert abs(ar.sum() / 2 - poly.area) < 1e-3 * poly.area + 1e-3, ('area', ar.sum() / 2, poly.area); return S.at(q), S.nrm(q), T, B
def slice_z(V, N, F, z):
    """same surface with a row of vertices at height z"""
    s = V[:, 2] - z; k = s[F] > 0; x = k.any(1) & ~k.all(1); T = F[x]; k = k[x]; i = np.where(k.sum(1) == 1, k.argmax(1), k.argmin(1)); r = np.arange(len(T)); a, b, c = (T[r, (i + j) % 3] for j in range(3))      # a is alone on its side
    mid = lambda A, q: A[a] + (A[q] - A[a]) * (s[a] / (s[a] - s[q]))[:, None]; p = len(V) + r; q = p + len(r)
    return np.concatenate([V, mid(V, b), mid(V, c)]), unit(np.concatenate([N, mid(N, b), mid(N, c)])), np.concatenate([F[~x], np.stack([a, p, q], 1), np.stack([p, b, c], 1), np.stack([p, c, q], 1)])
def gridmesh(P, closed=False, n0=None, flip=False, close_other=False):
    """structured grid (a, b, 3) -> V, N, F with smooth normals; closed: along a"""
    P = np.asarray(P, float); A = np.concatenate([P[-2:-1] if False else P[-1:], P, P[:1]]) if closed else P; da = (A[2:] - A[:-2]) if closed else np.gradient(P, axis=0); Q = np.concatenate([P[:, -1:], P, P[:, :1]], 1) if close_other else P; db = (Q[:, 2:] - Q[:, :-2]) if close_other else np.gradient(P, axis=1)
    N = unit(np.cross(da, db)); N = -N if flip else N
    if n0 is not None: N[:, 0] = n0
    a, b = P.shape[:2]; I = np.arange(a * b).reshape(a, b); i = np.arange(a if closed else a - 1); j = np.arange(b if close_other else b - 1); x, y = np.meshgrid(i, j, indexing='ij'); x2, y2 = (x + 1) % a, (y + 1) % b
    return P.reshape(-1, 3), N.reshape(-1, 3), np.concatenate([np.stack([I[x, y], I[x2, y], I[x2, y2]], -1).reshape(-1, 3), np.stack([I[x, y], I[x2, y2], I[x, y2]], -1).reshape(-1, 3)])
def edge(S, q, r, depth, into, closed=True, back=None, steps=5, walls=(1.,), taper=0.):
    """rounded edge and return wall along curve q (index space). into: +1/-1 side of the hole. back: direction of the wall (3 or n,3), default against the normal.
    Returns grid (n, k, 3) and first normals"""
    P, N = S.at(q), S.nrm(q); t = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else unit(np.gradient(P, axis=0)); s = unit(np.cross(N, t)) * into; b = -N if back is None else unit(np.broadcast_to(np.asarray(back, float), P.shape)); a = np.linspace(0, np.pi / 2, steps + 1)
    G = [P + s * r * np.sin(v) + b * r * (1 - np.cos(v)) for v in a]; e = G[-1]; depth = np.asarray(depth, float)[:, None] if np.ndim(depth) else depth
    for w in walls: G.append(e + b * (depth - r) * w + s * taper * w)
    return np.stack(G, 1), N, s
def put_edge(part, node, mat, G, N, closed=True, crease_wall=True):
    """edge grid -> mesh; normals are oriented so that they agree with N at the outer edge"""
    V, n, F = gridmesh(G, closed); k = G.shape[1]; n = n.reshape(-1, k, 3); sg = np.sign((n[:, 0] * N).sum(1).mean()); n = n * sg; n[:, 0] = N; part.add(node, mat, V, n.reshape(-1, 3), F)
def fill(part, node, mat, loop, normal):
    """flat-ish cap over a closed 3D loop"""
    L = np.asarray(loop); a = unit(np.asarray(normal, float)); u = unit(np.cross(a, [0, 0, 1.]) if abs(a[2]) < .9 else np.array([1., 0, 0])); v = np.cross(a, u); q = np.stack([L @ u, L @ v], 1); p = Polygon(q).buffer(0); T = Delaunay(q + np.random.default_rng(0).normal(0, 1e-8, q.shape)).simplices; T = T[shapely.contains(p, shapely.points(q[T].mean(1)))]; part.add(node, mat, L, np.tile(a, (len(L), 1)), T)
def lathe(prof, c, axis, up=(0, 0, 1), n=40, scale=(1, 1)):
    """profile [(radius, along axis)...] turned around axis at c; profile listed so that the outside is on the right-hand side; duplicate a point for a crease. Returns V, N, F"""
    ax = unit(np.asarray(axis, float)); u = unit(np.cross(np.asarray(up, float), ax)); v = np.cross(ax, u); a = np.linspace(0, 2 * np.pi, n, endpoint=False); C = np.stack([np.cos(a) * scale[0], np.sin(a) * scale[1]], 1); pr = np.array(prof, float); out = [[], [], []]; k = 0; cuts = [0] + [i for i in range(1, len(pr)) if np.allclose(pr[i], pr[i - 1])] + [len(pr)]
    for s, e in zip(cuts[:-1], cuts[1:]):
        q = pr[s:e]
        if len(q) < 2: continue
        d = unit(np.gradient(q, axis=0)); nr = np.stack([d[:, 1], -d[:, 0]], 1); W = np.asarray(c, float) + (C[:, None, :1] * u + C[:, None, 1:] * v) * q[None, :, :1] + ax * q[None, :, 1:]; N = unit((C[:, None, :1] / scale[0] ** 2 * u + C[:, None, 1:] / scale[1] ** 2 * v) * nr[None, :, :1] + ax * nr[None, :, 1:]); m = len(q)
        I = np.arange(n * m).reshape(n, m); J = np.roll(I, -1, 0); F = np.concatenate([np.stack([I[:, :-1], J[:, :-1], J[:, 1:]], -1).reshape(-1, 3), np.stack([I[:, :-1], J[:, 1:], I[:, 1:]], -1).reshape(-1, 3)]); out[0].append(W.reshape(-1, 3)); out[1].append(N.reshape(-1, 3)); out[2].append(F + k); k += n * m
    return tuple(np.concatenate(o) for o in out)
def bars(part, node, mat, place, poly, pitch=.0135, w=.0011, h=.0032, ang=38., step=.05):
    """diamond mesh of thin prisms inside a 2D polygon; place(points2D) -> 3D points, outward normals"""
    x0, z0, x1, z1 = poly.bounds; c = np.array([(x0 + x1) / 2, (z0 + z1) / 2]); L = np.hypot(x1 - x0, z1 - z0)
    for sg in (1, -1):
        a = np.radians(ang) * sg; d = np.array([np.cos(a), np.sin(a)]); m = np.array([-d[1], d[0]])
        for k in np.arange(-int(L / pitch / 2) - 1, int(L / pitch / 2) + 2):
            g = LineString([c + m * k * pitch - d * L, c + m * k * pitch + d * L]).intersection(poly)
            for s in getattr(g, 'geoms', [g]):
                if s.is_empty or s.length < .004: continue
                n = max(1, int(np.ceil(s.length / step))); q = np.array([s.interpolate(v, normalized=True).coords[0] for v in np.linspace(0, 1, n + 1)]); P, N = place(q); t = unit(np.gradient(P, axis=0)); b = np.cross(N, t); ring = np.stack([P + b * w - N * h, P + N * 0, P - b * w - N * h], 1)   # open at the back
                for i, j in ((0, 1), (1, 2)): e = ring[:, [i, j]]; nn = unit(N * w + b * (h if i == 0 else -h)); I = np.arange(2 * (n + 1)).reshape(-1, 2); part.add(node, mat, e.reshape(-1, 3), np.repeat(nn, 2, 0), np.concatenate([np.stack([I[:-1, 0], I[1:, 0], I[1:, 1]], 1), np.stack([I[:-1, 0], I[1:, 1], I[:-1, 1]], 1)]))
def plate(part, front, y, z=None, tilt=0.):
    """copy of the car's own number plate, moved to depth y (and centre height z); tilt in degrees, top away from the viewer"""
    P, F, N = car()[('bumper-front__plate' if front else 'trunk__plate', 'plate')]; P = P.copy(); zc = (P[:, 2].min() + P[:, 2].max()) / 2; dz = P[:, 2] - zc; s = -1 if front else 1; a = np.radians(tilt); P[:, 2] = (zc if z is None else z) + dz * np.cos(a); P[:, 1] = y - s * dz * np.sin(a); n = np.array([0, s * np.cos(a), np.sin(a)])
    u = (P[:, 0] - P[:, 0].min()) / (np.ptp(P[:, 0])); v = (dz - dz.min()) / np.ptp(dz); part.add(('bumper-front' if front else 'bumper-rear') + '__plate', 'plate', P, np.tile(n, (len(P), 1)), F, np.stack([u if front else 1 - u, 1 - v], 1)); return P
