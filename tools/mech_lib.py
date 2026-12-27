# Small procedural-modelling kit used by mech.py. Every primitive adds one closed, welded
# piece to the current part(); transforms (tilt, mirror, offset) come from the xf() stack.
import bpy, bmesh, math
from contextlib import contextmanager
from mathutils import Vector as V, Matrix, geometry

MATS = {  # name: (base colour linear, metallic, roughness)
    'cast-aluminium':  ((.50, .51, .52), .85, .50),
    'steel':           ((.42, .43, .45), .95, .32),
    'black-steel':     ((.028, .030, .033), .45, .45),
    'rubber':          ((.012, .012, .013), 0, .82),
    'brake-iron':      ((.24, .235, .23), .90, .42),
    'plastic-black':   ((.022, .023, .025), 0, .48),
    'heatshield-alu':  ((.56, .57, .58), .92, .50),
    'copper-line':     ((.46, .20, .09), .90, .38),
    'body-underseal':  ((.085, .092, .10), 0, .80),
}
ALIAS = dict(al='cast-aluminium', st='steel', bk='black-steel', ru='rubber', ir='brake-iron',
             pl='plastic-black', hs='heatshield-alu', cu='copper-line', un='body-underseal')
SHARP = math.radians(36)
PARTS = {}          # name -> dict(v=[], f=[], m=[])
_cur = [None]
_T = [Matrix()]

@contextmanager
def part(name):
    old = _cur[0]; _cur[0] = PARTS.setdefault(name, dict(v=[], f=[], m=[]))
    try: yield
    finally: _cur[0] = old

@contextmanager
def xf(m):
    _T.append(_T[-1] @ m)
    try: yield
    finally: _T.pop()

def T(x=0, y=0, z=0): return Matrix.Translation((x, y, z))
def R(deg, ax): return Matrix.Rotation(math.radians(deg), 4, ax)
def sides():
    """Yield 'l','r' with the right side mirrored in x: model the LEFT (+X) side only."""
    for s, n in ((1, 'l'), (-1, 'r')):
        _T.append(_T[-1] @ Matrix.Diagonal((s, 1, 1, 1)))
        try: yield n
        finally: _T.pop()

def emit(bm, mat, bevel=0, seg=2, ang=30):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel:
        es = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > math.radians(ang)]
        bmesh.ops.bevel(bm, geom=es, offset=bevel, segments=seg, affect='EDGES', profile=.5, clamp_overlap=True)
    p = _cur[0]; M = _T[-1]; flip = M.determinant() < 0
    o = len(p['v']); bm.verts.index_update()
    p['v'] += [M @ v.co for v in bm.verts]
    for f in bm.faces:
        i = [o + v.index for v in f.verts]
        p['f'].append(i[::-1] if flip else i); p['m'].append(ALIAS[mat])
    bm.free()

def frame(d, up=None):
    d = V(d).normalized(); up = V(up) if up else (V((0, 0, 1)) if abs(d.z) < .9 else V((0, 1, 0)))
    x = up.cross(d)
    if x.length < 1e-4: x = V((1, 0, 0)).cross(d)
    x.normalize(); return x, d.cross(x), d

# ---------- solids
def box(c, s, mat, rot=None, bevel=.004, seg=1):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    m = T(*c) @ (rot or Matrix()) @ Matrix.Diagonal((*s, 1)); bm.transform(m)
    emit(bm, mat, min(bevel, min(s) * .45), seg)

def lathe(p, d, prof, mat, seg=24, closed=False, up=None, a0=0, a1=360):
    """prof = [(h along d, radius)]. closed=True joins last to first (rings). a0..a1 for partial sweeps."""
    p = V(p); x, y, d = frame(d, up); bm = bmesh.new(); full = abs(a1 - a0) >= 359.9
    if full and seg > 6: q = max(r for _, r in prof); seg = min(seg, max(8, int(8 + q * 180) if q < .1 else 46))   # triangle budget: segments follow size
    n = seg if full else seg + 1; rings = []
    for h, r in prof:
        if r < 1e-6: rings.append([bm.verts.new(p + d * h)] * n)
        else: rings.append([bm.verts.new(p + d * h + (x * math.cos(a) + y * math.sin(a)) * r)
                            for a in (math.radians(a0 + (a1 - a0) * i / seg) for i in range(n))])
    k = len(rings)
    for i in range(k if closed else k - 1):
        A, B = rings[i], rings[(i + 1) % k]
        for j in range(n if full else n - 1):
            q = []
            for v in (A[j], A[(j + 1) % n], B[(j + 1) % n], B[j]):
                if v not in q: q.append(v)
            if len(q) > 2: bm.faces.new(q)
    if full and not closed:
        for g in (rings[0], rings[-1]):
            if g[0] is not g[1]: bm.faces.new(g)
    if not full:
        bm.faces.new([g[0] for g in rings]); bm.faces.new([g[-1] for g in rings])
    emit(bm, mat)

def cyl(a, b, r, mat, r2=None, seg=20, ch=.0015):
    a, b = V(a), V(b); L = (b - a).length; r2 = r if r2 is None else r2; ch = min(ch, L * .3, r * .3, r2 * .3)
    lathe(a, b - a, [(0, r - ch), (ch, r), (L - ch, r2), (L, r2 - ch)], mat, seg)

def ring(a, b, ro, ri, mat, seg=24, ch=.0015):
    a, b = V(a), V(b); L = (b - a).length; ch = min(ch, L * .3, (ro - ri) * .3)
    lathe(a, b - a, [(0, ri), (0, ro - ch), (ch, ro), (L - ch, ro), (L, ro - ch), (L, ri)], mat, seg, closed=True)

def ball(c, r, mat, seg=16, sq=1):
    n = seg // 2
    lathe(V(c), (0, 0, 1), [(-r * sq * math.cos(math.pi * i / n), r * math.sin(math.pi * i / n)) for i in range(n + 1)], mat, seg)

def bolt(p, d, r=.008, mat='st', h=None, washer=True):
    """Hex head standing on p, pointing along d."""
    p = V(p); d = V(d).normalized(); h = h or r * 1.1
    if washer: lathe(p, d, [(0, r * 1.45), (r * .28, r * 1.36)], mat, 8)
    lathe(p + d * (r * .2 if washer else 0), d, [(0, r), (h * .85, r), (h, r * .8)], mat, 6)

def bushing(c, d, L, ro, ri, mat_out='bk', sleeve='st', over=.004):
    """Rubber bushing: outer shell, rubber, inner sleeve that sticks out."""
    c = V(c); d = V(d).normalized(); a = c - d * L / 2; b = c + d * L / 2
    ring(a, b, ro, ro * .88, mat_out)
    lathe(a, d, [(.002, ri), (0, ri * 1.2), (.004, ro * .6), (0, ro * .885), (L, ro * .885), (L - .004, ro * .6), (L, ri * 1.2), (L - .002, ri)], 'ru', 24, closed=True)
    ring(a - d * over, b + d * over, ri * 1.02, ri * .55, sleeve, 16)

# ---------- paths
def fillet(pts, r=.03, n=5):
    """Polyline -> straight runs joined by arcs, like a bent tube."""
    P = [V(p) for p in pts]; out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]; u = (a - b); w = (c - b); lu, lw = u.length, w.length
        u.normalize(); w.normalize(); th = u.angle(w)
        if th > math.pi - .03: out.append(b); continue
        t = min(r / math.tan(th / 2), lu * .48, lw * .48); s, e = b + u * t, b + w * t
        for k in range(n + 1):
            q = k / n; out.append((1 - q) ** 2 * s + 2 * q * (1 - q) * b + q * q * e)
    out.append(P[-1]); return out

def spline(pts, res=6):
    P = [V(p) for p in pts]; P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]; out = []
    for i in range(1, len(P) - 2):
        for k in range(res):
            t = k / res; a, b, c, d = P[i - 1:i + 3]
            out.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [P[-2]]

def circ(r, n=12): return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]
def rrect(w, h, r, n=3):
    r = min(r, w * .499, h * .499); o = []
    for sx, sy, a in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n + 1):
            t = math.radians(a + 90 * i / n); o.append((sx * (w / 2 - r) + r * math.cos(t), sy * (h / 2 - r) + r * math.sin(t)))
    return o

def sweep(pts, sec, mat, up=None, scale=None, bevel=0):
    """Sweep a 2D section (or a list with one section per point) along pts, capped."""
    P = []
    for p in pts:
        p = V(p)
        if not P or (p - P[-1]).length > 1e-6: P.append(p)
    n = len(P); multi = isinstance(sec[0], list); bm = bmesh.new(); rings = []; x = None
    for i, p in enumerate(P):
        t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        if up is not None or x is None: x, y, _ = frame(t, up)
        else:
            x = (x - t * x.dot(t)).normalized(); y = t.cross(x)
        s = sec[min(i, len(sec) - 1)] if multi else sec; k = scale(i / (n - 1)) if scale else 1
        rings.append([bm.verts.new(p + x * a * k + y * b * k) for a, b in s])
    m = len(rings[0])
    for A, B in zip(rings, rings[1:]):
        for j in range(m): bm.faces.new((A[j], A[(j + 1) % m], B[(j + 1) % m], B[j]))
    bm.faces.new(rings[0]); bm.faces.new(rings[-1]); emit(bm, mat, bevel)

def tube(pts, r, mat, n=12, bend=.04, smooth=False, k=4):
    sweep(spline(pts, k) if smooth else fillet(pts, bend, k), circ(r, n), mat)

def bar(pts, w, h, mat, up=(0, 0, 1), r=.006, smooth=True, res=4, bend=.03):
    """Rounded rectangular member; w/h numbers or lists interpolated along the path."""
    P = spline(pts, res) if smooth else fillet(pts, bend, res); n = len(P)
    def at(q, i):
        if not isinstance(q, (list, tuple)): return q
        t = i / (n - 1) * (len(q) - 1); a = min(int(t), len(q) - 2); return q[a] + (q[a + 1] - q[a]) * (t - a)
    sweep(P, [rrect(at(w, i), at(h, i), r, 2 if max(at(w, 0), at(h, 0)) > .034 else 1) for i in range(n)], mat, up)

def loft(secs, mat, bevel=0):
    """secs: list of equal-length rings of 3D points."""
    bm = bmesh.new(); rs = [[bm.verts.new(V(p)) for p in s] for s in secs]; m = len(rs[0])
    for A, B in zip(rs, rs[1:]):
        for j in range(m): bm.faces.new((A[j], A[(j + 1) % m], B[(j + 1) % m], B[j]))
    bm.faces.new(rs[0]); bm.faces.new(rs[-1]); emit(bm, mat, bevel)

def yloft(secs, mat, n=4):
    """Casting along Y: secs = (y, cx, cz, w, h, corner r)."""
    loft([[(cx + a, y, cz + b) for a, b in rrect(w, h, r, n)] for y, cx, cz, w, h, r in secs], mat)
def zloft(secs, mat, n=4):
    loft([[(cx + a, cy + b, z) for a, b in rrect(w, h, r, n)] for z, cx, cy, w, h, r in secs], mat)
def xloft(secs, mat, n=4):
    loft([[(x, cy + a, cz + b) for a, b in rrect(w, h, r, n)] for x, cy, cz, w, h, r in secs], mat)

def plate(o, ux, uy, outline, t, mat, bevel=.0015):
    """Extruded flat outline, centred on the plane through o."""
    o, ux, uy = V(o), V(ux).normalized(), V(uy).normalized(); n = ux.cross(uy); bm = bmesh.new()
    A = [bm.verts.new(o + ux * a + uy * b - n * t / 2) for a, b in outline]
    B = [bm.verts.new(o + ux * a + uy * b + n * t / 2) for a, b in outline]
    bm.faces.new(A[::-1]); bm.faces.new(B); m = len(A)
    for j in range(m): bm.faces.new((A[j], A[(j + 1) % m], B[(j + 1) % m], B[j]))
    emit(bm, mat, bevel, 1)

def sheet(fn, us, vs, t, mat, keep=None):
    """Pressed sheet: fn(u,v)->point over a grid, given thickness t; keep(u,v) masks cells."""
    bm = bmesh.new(); g = [[bm.verts.new(V(fn(u, v))) for v in vs] for u in us]
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            if keep and not keep((us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2): continue
            bm.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=t); emit(bm, mat)

def spring(a, b, r, wire, turns, mat='bk', r_end=None, n=15, sec=7):
    """Coil spring with dead end coils."""
    a, b = V(a), V(b); x, y, d = frame(b - a); L = (b - a).length; N = int(turns * n); P = []
    for i in range(N + 1):
        t = i / N; e = .75 / turns; q = max(0, min(1, (t - e) / (1 - 2 * e))); h = wire + (L - 2 * wire) * q + (t - .5) * wire * .3
        rr = r + ((r_end - r) * abs(2 * t - 1) ** 3 if r_end else 0); w = 2 * math.pi * i / n
        P.append(a + d * h + (x * math.cos(w) + y * math.sin(w)) * rr)
    sweep(P, circ(wire, sec), mat)

def bellows(a, b, r1, r2, mat='ru', folds=6, depth=.006, seg=20):
    a, b = V(a), V(b); L = (b - a).length; pr = [(0, 0), (0, r1 + .001), (L * .07, r1 + .001)]
    for i in range(folds * 2 + 1):
        t = i / (folds * 2); pr.append((L * (.10 + .80 * t), r1 + (r2 - r1) * t + (depth if i % 2 else 0)))
    lathe(a, b - a, pr + [(L * .93, r2 + .001), (L, r2 + .001), (L, 0)], mat, seg)
    for h, r in ((L * .035, r1), (L * .965, r2)):
        c = a + (b - a).normalized() * h; e = (b - a).normalized() * .003; ring(c - e, c + e, r + .003, r, 'st', seg)

def belt(cs, y0, y1, t, mat='ru', seg=20):
    """Belt round pulleys cs=[(u,v,r)] in the xz plane."""
    pt = [V((u + r * math.cos(a), v + r * math.sin(a))) for u, v, r in cs for a in (2 * math.pi * i / seg for i in range(seg))]
    H = [pt[i] for i in geometry.convex_hull_2d(pt)]; n = len(H); c = sum(H, V((0, 0))) / n
    O = []
    for i in range(n):
        e = (H[(i + 1) % n] - H[i - 1]).normalized(); q = V((e.y, -e.x)); q = q if q.dot(H[i] - c) > 0 else -q; O.append(H[i] + q * t)
    bm = bmesh.new(); L = [[bm.verts.new((p.x, y, p.y)) for p in Q] for Q, y in ((H, y0), (O, y0), (O, y1), (H, y1))]
    for i in range(4):
        for j in range(n): bm.faces.new((L[i][j], L[i][(j + 1) % n], L[(i + 1) % 4][(j + 1) % n], L[(i + 1) % 4][j]))
    emit(bm, mat)

def pulley(u, y0, v, r, w, mat='bk', grooves=5):
    pr = [(0, 0), (0, r * .35), (.004, r * .4), (.004, r * .8), (0, r * .86), (0, r)]
    for i in range(grooves): a = w * (.1 + .8 * i / grooves); b = w * .8 / grooves; pr += [(a, r), (a + b / 2, r - .003), (a + b * .98, r)]
    lathe((u, y0, v), (0, 1, 0), pr + [(w, r), (w, r * .3), (w, 0)], mat, 28)

# ---------- scene output
def finish():
    mats = {}
    for n, (c, me, ro) in MATS.items():
        m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Metallic'].default_value = me; b.inputs['Roughness'].default_value = ro
        m.diffuse_color = (*c, 1); mats[n] = m
    objs = []
    for name, p in PARTS.items():
        me = bpy.data.meshes.new(name); me.from_pydata(p['v'], [], p['f']); used = sorted(set(p['m']))
        for u in used: me.materials.append(mats[u])
        me.polygons.foreach_set('material_index', [used.index(q) for q in p['m']])
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.update(); me.set_sharp_from_angle(angle=SHARP)
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); objs.append(o)
    return objs
