"""Helpers for the open-air places (garraf, field, carpark): photo <-> panorama projection, skies, ground textures, plants, terrain.
Blender frame as in kit.py: car at the origin, front = -Y, car left = +X, Z up. Azimuth a (degrees): 0 = where the car points, growing clockwise seen from above (90 = car right, 180 = rear, 270 = car left)."""
import sys, math, os
sys.path.insert(0, '/home/claude/e46/tools/places')
import numpy as np, cv2
P = '/home/claude/e46/work/places/'; EYE = 1.5
rad, deg = np.radians, np.degrees

# ---------- panorama mapping
def grid(W, H=None):
    """azimuth (0..360) and elevation (deg) of every panorama pixel"""
    H = H or W // 2; a = ((np.arange(W) + .5) / W * 360 - 180) % 360; e = 90 - (np.arange(H) + .5) / H * 180
    return np.meshgrid(a.astype(np.float32), e.astype(np.float32))
def bdir(a, e=0): a, e = rad(a), rad(e); return np.array([-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])
def adir(a, e=0): b = bdir(a, e); return [round(float(b[0]), 4), round(float(b[2]), 4), round(float(-b[1]), 4)]
def diff(a, c): return (a - c + 180) % 360 - 180
def smooth(lo, hi, x): t = np.clip((x - lo) / (hi - lo), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, w): w = w[..., None] if np.ndim(w) == 2 and max(np.ndim(a), np.ndim(b)) != 2 else w; w = np.asarray(w, np.float32); return np.asarray(a, np.float32) * (1 - w) + np.asarray(b, np.float32) * w
def lin(c): c = np.asarray(c, np.float32); return np.where(c <= .04045, c / 12.92, ((np.maximum(c, .04045) + .055) / 1.055) ** 2.4)
def srgb(c): c = np.clip(np.asarray(c, np.float32), 0, None); return np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, .0031308) ** (1 / 2.4) - .055)
def load(p): return cv2.imread(p, cv2.IMREAD_UNCHANGED)[..., :3][..., ::-1].astype(np.float32) / 255      # RGB 0..1
def save(p, i): cv2.imwrite(p, np.clip(i[..., ::-1] * 255 + .5, 0, 255).astype(np.uint8))
def photo_uv(A, E, yaw, f, cx, hy):
    """photo pixel seen in direction (A, E); camera level, horizon in row hy"""
    d = rad(diff(A, yaw)); ok = np.abs(d) < 1.45; c = np.where(ok, np.cos(d), 1); return np.where(ok, cx + f * np.tan(d), -1e5), hy - f * np.tan(rad(np.clip(E, -89, 89))) / c, ok
def project(img, A, E, yaw, f, cx, hy, border=cv2.BORDER_REPLICATE):
    """photo laid into the panorama (prefiltered)"""
    x, y, ok = photo_uv(A, E, yaw, f, cx, hy); k = max(1., f / (A.shape[1] / 2 / math.pi) / 1.15); s = cv2.resize(img, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA); sx, sy = s.shape[1] / img.shape[1], s.shape[0] / img.shape[0]
    return cv2.remap(s.astype(np.float32), ((x + .5) * sx - .5).astype(np.float32), ((y + .5) * sy - .5).astype(np.float32), cv2.INTER_CUBIC, borderMode=border), x, y
def noise1(n, scale, seed):
    r = np.random.default_rng(seed); k = max(4, int(round(n / scale))); v = r.standard_normal(k); return np.interp(np.arange(n) / n * k, np.arange(k + 1), np.r_[v, v[0]])
def fbm(h, w, scale, seed, octaves=5, gain=.5, wrap=False, aspect=1.):
    """smooth noise, about -1..1, base wavelength in pixels"""
    r = np.random.default_rng(seed); o = np.zeros((h, w), np.float32); amp = 1.; tot = 0
    for k in range(octaves):
        s = scale / 2 ** k
        if s < 1.2: break
        gh, gw = int(h / s) + 4, max(3, int(round(w / (s * aspect)))) + (0 if wrap else 4); g = r.standard_normal((gh, gw)).astype(np.float32)
        if wrap: g = np.concatenate([g[:, -2:], g, g[:, :3]], 1); mx = (np.arange(w) + .5) / w * (gw) + 1.5
        else: mx = np.arange(w) / (s * aspect) + 1.5
        my = np.arange(h) / s + 1.5; X, Y = np.meshgrid(mx.astype(np.float32), my.astype(np.float32)); o += amp * cv2.remap(g, X, Y, cv2.INTER_CUBIC); tot += amp * amp; amp *= gain
    return o / math.sqrt(tot) / 1.0
def quilt_rows(src, width, patch=90, ov=30, seed=0):
    """texture whose look depends on the row (sea, far field): columns are quilted, rows stay. src HxWx3"""
    r = np.random.default_rng(seed); src = np.concatenate([src, src[:, ::-1]], 1); H, W = src.shape[:2]; out = np.zeros((H, width + patch, 3), np.float32); out[:, :patch] = src[:, :patch]; x = patch - ov; last = 0
    while x < width:
        best = None
        for _ in range(14):
            s = int(r.integers(0, W - patch));
            if abs(s - last) < patch // 2: continue
            e = ((out[:, x:x + ov] - src[:, s:s + ov]) ** 2).sum(-1); m = e.mean()
            if best is None or m < best[0]: best = (m, s, e)
        m, s, e = best; last = s; c = cv2.GaussianBlur(e, (0, 0), 1.5); d = c.copy()
        for y in range(1, H): p = np.pad(d[y - 1], 1, constant_values=1e9); d[y] += np.minimum(np.minimum(p[:-2], p[1:-1]), p[2:])
        j = int(d[-1].argmin()); cut = np.zeros(H, int)
        for y in range(H - 1, -1, -1):
            if y < H - 1: lo = max(0, j - 1); j = lo + int(d[y, lo:j + 2].argmin())
            cut[y] = j
        m = smooth(-2.5, 2.5, np.arange(ov)[None] - cut[:, None])[..., None]; n = min(patch, out.shape[1] - x); out[:, x:x + ov] = out[:, x:x + ov] * (1 - m) + src[:, s:s + ov] * m; out[:, x + ov:x + n] = src[:, s + ov:s + n]; x += patch - ov
    out = out[:, :width]; b = 60; w = np.linspace(0, 1, b)[None, :, None]; out[:, -b:] = out[:, -b:] * (1 - w) + out[:, :b][:, ::-1] * w; return out

# ---------- ground pictures (albedo, linear 0..1), x to the right = +X, first row = +Y
def asphalt(size, n, seed=1, base=.1, tint=(1, .98, .95), cracks=1., macro=None, grit=.35):
    """size m, n pixels. macro: coarser picture of a bigger area (array, its size) that this one refines"""
    r = np.random.default_rng(seed); px = size / n; g = np.ones((n, n), np.float32)
    if macro is None:
        g *= 1 + .10 * fbm(n, n, 7 / px, seed, 4) + .06 * fbm(n, n, 1.2 / px, seed + 1, 4); g *= 1 - .18 * smooth(.9, 2., fbm(n, n, 2.5 / px, seed + 2, 5)); g = g[..., None] * (base * np.array(tint, np.float32))
    else:
        m, ms = macro; k = m.shape[0]; w = int(round(size / ms * k)); o = (k - w) // 2; g = cv2.resize(m[o:o + w, o:o + w], (n, n), interpolation=cv2.INTER_CUBIC)
    if px < .012:      # stones: light and dark grains of several sizes
        s = r.standard_normal((n, n), np.float32); s1 = cv2.GaussianBlur(s, (0, 0), .8); s2 = cv2.GaussianBlur(r.standard_normal((n, n), np.float32), (0, 0), 1.7); s1 /= s1.std(); s2 /= s2.std(); v = .75 * s1 + .5 * s2
        light = smooth(1.3, 2.6, s1) * r.random((n, n)); f = np.exp(grit * v * .8) * (1 + 1.6 * light); g = g * f[..., None] / f.mean()
        c = cv2.GaussianBlur(r.standard_normal((n, n, 3), np.float32), (0, 0), 1.2); c *= .05 / c.std(); c += 1; g *= c
    else: g *= 1 + .09 * r.standard_normal((n, n, 1), np.float32)
    return np.clip(g, .002, 1, out=g)
def cracks(n, px, seed, count=10, length=6., wob=.35):
    """thin wandering lines, 0..1"""
    r = np.random.default_rng(seed); m = np.zeros((n, n), np.float32)
    for _ in range(count):
        p = r.random(2) * n; a = r.random() * 6.28; L = length * (.4 + r.random()); pts = [p.copy()]
        for _ in range(int(L / .06)): a += r.normal() * wob * .5; p = p + np.array([math.cos(a), math.sin(a)]) * .06 / px; pts.append(p.copy())
        cv2.polylines(m, [np.round(np.array(pts) * 8).astype(np.int32)], False, float(.5 + .5 * r.random()), max(1, int(.006 / px + .5)), cv2.LINE_AA, 3)
    return m
class Canvas:
    """paint on a ground picture in metres"""
    def __init__(s, img, size, seed=0): s.i = img; s.size = size; s.n = img.shape[0]; s.k = s.n / size; s.r = np.random.default_rng(seed); s.wear = None
    def px(s, p): p = np.asarray(p, np.float32).reshape(-1, 2); return np.stack([(p[:, 0] + s.size / 2) * s.k, (s.size / 2 - p[:, 1]) * s.k], 1)
    def mask(s, polys):
        m = np.zeros((s.n, s.n), np.float32)
        for p in polys: cv2.fillPoly(m, [np.round(s.px(p) * 16).astype(np.int32)], 1., cv2.LINE_AA, 4)
        return m
    def paint(s, polys, col=.55, tint=(1, .98, .93), wear=.35, seed=5):
        m = s.mask(polys); px = 1 / s.k; w = fbm(s.n, s.n, .5 / px, seed, 6, .75) if px < .02 else fbm(s.n, s.n, 1. / px, seed, 4); m *= 1 - np.clip(wear * (1 + 1.2 * smooth(.2, 1.4, w)) - .1, 0, .95) * (.55 + .45 * smooth(-.3, .6, w))
        md = max(1e-4, float(np.median(s.i[::7, ::7])))
        for y in range(0, s.n, 256): q = s.i[y:y + 256]; k = m[y:y + 256, :, None]; q[:] = q * (1 - k) + (col * np.array(tint, np.float32) * (.72 + .28 * np.clip(q.mean(-1, keepdims=True) / md, 0, 1.7))) * k
    def blend(s, m, col):
        col = np.asarray(col, np.float32)
        for y in range(0, s.n, 256): q = s.i[y:y + 256]; k = m[y:y + 256, :, None]; q[:] = q * (1 - k) + (col[y:y + 256] if col.ndim == 3 else col) * k
def strip(pts, w):
    """polygon of a line with width w along points"""
    p = np.asarray(pts, float); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); n = np.stack([-t[:, 1], t[:, 0]], 1) * w / 2; return np.r_[p + n, (p - n)[::-1]]

def multi(img, m):
    for y in range(0, img.shape[0], 512): img[y:y + 512] *= m[y:y + 512, :, None]
def full(f, size, n, k=4, *a):
    """slow function of X, Y evaluated on a coarser grid, then enlarged"""
    g = ((np.arange(n // k) + .5) / (n // k) - .5) * size; X, Y = np.meshgrid(g, -g); return cv2.resize(f(X, Y).astype(np.float32), (n, n), interpolation=cv2.INTER_LINEAR)
def store(path, img):
    o = np.empty(img.shape, np.uint8)
    for y in range(0, img.shape[0], 512): o[y:y + 512] = np.clip(srgb(img[y:y + 512, :, ::-1]) * 255 + np.random.default_rng(y).random((min(512, img.shape[0] - y), img.shape[1], 1), np.float32), 0, 255)
    cv2.imwrite(path, o, [cv2.IMWRITE_PNG_COMPRESSION, 1])
# ---------- Blender
def picture(path):
    bpy, _ = B(); return bpy.data.images.load(path)
def B():
    import bpy, kit; return bpy, kit
def image(arr, name, colorspace='Non-Color'):
    bpy, _ = B(); h, w = arr.shape[:2]; i = bpy.data.images.new(name, w, h, float_buffer=True, alpha=False); i.colorspace_settings.name = colorspace; b = np.ones((h, w, 4), np.float32); b[..., :3] = arr if arr.ndim == 3 else arr[..., None]; i.pixels.foreach_set(b[::-1].ravel()); i.update(); i.pack(); return i
class Mat:
    """small node-material builder"""
    def __init__(s, name, rough=.8, spec=.3, color=None, two=False):
        bpy, _ = B(); s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.b = s.t.nodes.get('Principled BSDF'); s.b.inputs['Roughness'].default_value = rough; s.b.inputs['Specular IOR Level'].default_value = spec
        if color is not None: s.b.inputs['Base Color'].default_value = (*color, 1)
    def n(s, kind, **k):
        x = s.t.nodes.new('ShaderNode' + kind)
        for a, v in k.items():
            if a.startswith('_'): x.inputs[int(a[1:])].default_value = v
            else: setattr(x, a, v)
        return x
    def l(s, a, b): s.t.links.new(a, b)
    def base(s, sock): s.l(sock, s.b.inputs['Base Color'])
    def tex_xy(s, img, size, cx=0, cy=0, ext='EXTEND', interp='Cubic'):
        """picture laid flat on the world XY plane, size m wide, centred at cx, cy"""
        g = s.n('NewGeometry'); mp = s.n('Mapping'); mp.inputs['Scale'].default_value = (1 / size,) * 3; mp.inputs['Location'].default_value = (.5 - cx / size, .5 - cy / size, 0); i = s.n('TexImage', image=img, extension=ext, interpolation=interp); s.l(g.outputs['Position'], mp.inputs['Vector']); s.l(mp.outputs[0], i.inputs[0]); return i.outputs['Color']
def leafmat(name, cols, trans=.35, rough=.6, vary=.35):
    """plant material: colour from the per-face value 'c' (0..1) through cols, random brightness per plant, light shines through"""
    m = Mat(name, rough, .2); at = m.n('Attribute', attribute_name='c'); cr = m.n('ValToRGB'); e = cr.color_ramp.elements
    for k, c in enumerate(cols):
        x = e[k] if k < 2 else e.new(1); x.position = k / (len(cols) - 1); x.color = (*c, 1)
    m.l(at.outputs['Fac'], cr.inputs[0]); oi = m.n('ObjectInfo'); mr = m.n('MapRange'); mr.inputs[3].default_value = 1 - vary; mr.inputs[4].default_value = 1 + vary; m.l(oi.outputs['Random'], mr.inputs[0]); v = m.n('VectorMath', operation='SCALE'); m.l(cr.outputs[0], v.inputs[0]); m.l(mr.outputs[0], v.inputs['Scale']); m.base(v.outputs[0])
    if trans: t = m.n('BsdfTranslucent'); m.l(v.outputs[0], t.inputs[0]); a = m.n('MixShader', _0=trans); m.l(m.b.outputs[0], a.inputs[1]); m.l(t.outputs[0], a.inputs[2]); m.l(a.outputs[0], m.t.nodes['Material Output'].inputs[0])
    return m.m
def mesh(name, v, f, mat=None, c=None, coll=True, smooth_=False, uv=None):
    """v Nx3, f list or array of faces, c value per face"""
    bpy, _ = B(); me = bpy.data.meshes.new(name); v = np.asarray(v, np.float32); f = np.asarray(f)
    me.vertices.add(len(v)); me.vertices.foreach_set('co', v.ravel()); k = f.shape[1]; me.loops.add(f.size); me.loops.foreach_set('vertex_index', f.ravel().astype(np.int32)); me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', np.arange(0, f.size, k, dtype=np.int32)); me.update(calc_edges=True)
    if c is not None: a = me.attributes.new('c', 'FLOAT', 'FACE'); a.data.foreach_set('value', np.asarray(c, np.float32))
    if uv is not None: u = me.uv_layers.new(name='UVMap'); u.data.foreach_set('uv', np.asarray(uv, np.float32).ravel())
    if smooth_: me.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
    if mat: me.materials.append(mat)
    o = bpy.data.objects.new(name, me); coll and bpy.context.scene.collection.objects.link(o); return o
def terrain(name, xs, ys, fz, mat=None, smooth_=True, keep=None):
    X, Y = np.meshgrid(xs, ys); Z = fz(X, Y); v = np.stack([X, Y, Z], -1).reshape(-1, 3); n, m = len(ys), len(xs); i = np.arange(n * m).reshape(n, m); f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    if keep is not None: f = f[keep(v[f].mean(1))]
    return mesh(name, v, f, mat, smooth_=smooth_)
def box(name, lo, hi, mat=None, rot=0, at=(0, 0)):
    x0, y0, z0 = lo; x1, y1, z1 = hi; v = np.array([[x, y, z] for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], float); c, s = math.cos(rot), math.sin(rot); v[:, :2] = v[:, :2] @ np.array([[c, s], [-s, c]]) + np.array(at)
    return mesh(name, v, [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], mat)
def tube(pts, rads, sides=6):
    """vertices and quads of a bent tube"""
    p = np.asarray(pts, float); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; ref = np.array([0, 0, 1.]) if abs(t[0, 2]) < .9 else np.array([1., 0, 0]); u = np.cross(t, ref); u /= np.linalg.norm(u, axis=1, keepdims=True); w = np.cross(t, u); a = np.arange(sides) / sides * 2 * math.pi
    v = p[:, None] + (u[:, None] * np.cos(a)[None, :, None] + w[:, None] * np.sin(a)[None, :, None]) * np.asarray(rads)[:, None, None]; n = len(p); i = np.arange(n * sides).reshape(n, sides); j = np.roll(i, -1, 1); return v.reshape(-1, 3), np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4)
def join(parts):
    V, F, k = [], [], 0
    for v, f in parts: V.append(v); F.append(np.asarray(f) + k); k += len(v)
    return np.concatenate(V), np.concatenate(F)
def clump(name, mat, n=50, h=.5, spread=.12, width=.006, lean=.5, seed=0, heads=0., seg=3):
    """tuft of grass blades; heads = share of blades with a seed head"""
    r = np.random.default_rng(seed); V, F, C = [], [], []; k = 0
    for _ in range(n):
        a = r.random() * 6.283; q = r.random() ** .5 * spread; b = np.array([math.cos(a) * q, math.sin(a) * q, 0]); a2 = a + r.normal() * .9; L = h * (.45 + .65 * r.random()); le = lean * (.2 + r.random()); d = np.array([math.cos(a2), math.sin(a2), 0]); sd = np.array([-d[1], d[0], 0]); w = width * (.6 + .8 * r.random()); c = r.random(); head = r.random() < heads
        ts = np.linspace(0, 1, seg + 1); pts = b + d * (le * L * ts[:, None] ** 2) + np.array([0, 0, 1]) * (L * (ts - .35 * le * ts ** 2))[:, None]; ws = w * (1 - ts ** 1.5 * (.55 if head else .95))
        V += [pts - sd * ws[:, None], pts + sd * ws[:, None]]; i = np.arange(seg + 1) + k; j = i + seg + 1; F.append(np.stack([i[:-1], j[:-1], j[1:], i[1:]], 1)); C += [c * .8 + .2 * t for t in ts[:-1]]; k += 2 * (seg + 1)
        if head:
            e = pts[-1]; t = pts[-1] - pts[-2]; t /= np.linalg.norm(t); l = .035 + .05 * r.random(); hw = l * .16
            for o in (sd, np.cross(sd, t)): V.append(np.array([e - o * hw * .3, e + o * hw * .3, e + t * l * .5 + o * hw, e + t * l * .5 - o * hw, e + t * l + o * .001, e + t * l - o * .001])); F.append(np.array([[0, 1, 2, 3], [3, 2, 4, 5]]) + k); C += [1., 1.]; k += 6
    return mesh(name, np.concatenate(V), np.concatenate(F), mat, C, coll=True)
def cards(p, size, r, flat=0.):
    """leaf quads at points p"""
    n = len(p); a = r.standard_normal((n, 3)); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(a, r.standard_normal((n, 3))); b /= np.linalg.norm(b, axis=1, keepdims=True); s = size * (.6 + .8 * r.random((n, 1))); a, b = a * s, b * s * .45
    return np.stack([p - a, p + b, p + a, p - b], 1).reshape(-1, 3), np.arange(4 * n).reshape(-1, 4)
def bush(name, mat, R=.6, n=2500, leaf=.04, seed=0, blobs=7, tall=1.):
    r = np.random.default_rng(seed); cs = r.normal(size=(blobs, 3)) * [.45, .45, .25] * R + [0, 0, .5 * R * tall]; cs[:, 2] = np.abs(cs[:, 2]) * tall; k = r.integers(0, blobs, n); d = r.standard_normal((n, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True); q = r.random(n) ** .35; p = cs[k] + d * (q * R * .55)[:, None]; p[:, 2] = np.abs(p[:, 2]); v, f = cards(p, leaf, r); return mesh(name, v, f, mat, np.clip(.25 + .6 * (q - .5) + .25 * r.random(n) + .15 * d[:, 2], 0, 1))
def tree(name, bark, mat, H=7., seed=0, leaves=9000, leaf=.07, spread=.55, levels=4, trunk=.16, crown=.35, droop=0., puff=.5):
    """branching tree, one object with bark and leaves"""
    r = np.random.default_rng(seed); wood, tips = [], []
    def grow(p, d, L, R, lv):
        pts = [p]; n = 5
        for _ in range(n): d = d + r.normal(size=3) * .13 + np.array([0, 0, .05 - droop * (lv > 1)]); d /= np.linalg.norm(d); p = p + d * L / n; pts.append(p)
        wood.append(tube(pts, np.linspace(R, R * .62, n + 1), 7 if lv < 2 else 4))
        if lv >= levels - 1: tips.extend(pts[2:])
        if lv >= levels: return
        for k in range(3 if lv else 5):
            t = 1. if k == 0 else (crown + (1 - crown) * r.random()); q = pts[min(n, int(t * n))]; a = r.random() * 6.283; s = np.cross(d, [math.cos(a), math.sin(a), .3]); s /= np.linalg.norm(s); e = d * (1 - spread * .6) + s * spread * (.5 if k == 0 else 1.1); e /= np.linalg.norm(e); grow(q, e, L * (.62 + .2 * r.random()), R * .58, lv + 1)
    grow(np.zeros(3), np.array([r.normal() * .06, r.normal() * .06, 1.]), H * .36, trunk, 0); v, f = join(wood); T = np.array(tips); p = T[r.integers(0, len(T), leaves)] + r.normal(size=(leaves, 3)) * puff * H / 14; v2, f2 = cards(p, leaf, r); nw = len(f)
    o = mesh(name, np.r_[v, v2], np.r_[f, f2 + len(v)], bark, np.r_[np.zeros(nw), r.random(leaves)]); o.data.materials.append(mat); o.data.polygons.foreach_set('material_index', np.r_[np.zeros(nw, np.int32), np.ones(leaves, np.int32)]); return o
def scatter(name, child, pts, scale, seed=0, yaw=None, tilt=.0):
    """instances of child (object or list of objects) standing on pts (Nx3)"""
    r = np.random.default_rng(seed); n = len(pts); a = r.random(n) * 6.283 if yaw is None else np.broadcast_to(yaw, n); s = np.broadcast_to(scale, n) / 2; u = np.stack([np.cos(a), np.sin(a), r.normal(size=n) * tilt], 1) * s[:, None]; w = np.stack([-np.sin(a), np.cos(a), r.normal(size=n) * tilt], 1) * s[:, None]; p = np.asarray(pts)
    v = np.stack([p - u - w, p + u - w, p + u + w, p - u + w], 1).reshape(-1, 3); o = mesh(name, v, np.arange(4 * n).reshape(-1, 4)); o.instance_type = 'FACES'; o.use_instance_faces_scale = True; o.show_instancer_for_render = False; o.show_instancer_for_viewport = False
    child.parent = o; return o
def world_pano(img, strength=1.):
    """light from a display panorama (own layout) or a linear one"""
    bpy, _ = B(); w = bpy.context.scene.world; t = w.node_tree; i = image(np.roll(img, img.shape[1] // 4, 1), 'sky'); e = t.nodes.new('ShaderNodeTexEnvironment'); e.image = i; b = t.nodes['Background']; b.inputs[1].default_value = strength; t.links.new(e.outputs[0], b.inputs[0]); return b
def lamp(kind, loc, power, color=(1, 1, 1), size=.2, to=None, spot=None, angle=None):
    bpy, _ = B(); from mathutils import Vector; d = bpy.data.lights.new('l', kind); d.energy = power; d.color = color
    if kind == 'SUN': d.angle = angle or .01
    else: d.shadow_soft_size = size
    if spot: d.spot_size = math.radians(spot); d.spot_blend = .8
    o = bpy.data.objects.new('l', d); o.location = loc
    if to is not None: o.rotation_euler = (Vector(to) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(o); return o
_held = None
def take():
    """the machine-wide lock, held until the render is done (heavy textures and render in one turn of the queue)"""
    global _held; import fcntl
    if _held is None: _held = open('/tmp/render.lock', 'w'); fcntl.flock(_held, fcntl.LOCK_EX)
def give():
    global _held
    if _held is not None: _held.close(); _held = None
def shoot(path, w, spp, fg=None):
    """one render, linear RGBA float array with transparent background (colour premultiplied). fg: objects whose own coverage is returned too (second layer of the same render)"""
    bpy, kit = B(); s = bpy.context.scene; s.render.film_transparent = True; s.cycles.sample_clamp_indirect = 3; s.cycles.adaptive_threshold = .02; kit.pano_cam(); vl = s.view_layers[0]; vl.name = 'all'
    if fg:
        c = bpy.data.collections.new('fg'); s.collection.children.link(c)
        for o in fg:
            for x in [o] + list(o.children): s.collection.objects.unlink(x); c.objects.link(x)
        rest = bpy.data.collections.new('rest'); s.collection.children.link(rest)
        for x in list(s.collection.objects):
            if x.type != 'CAMERA': s.collection.objects.unlink(x); rest.objects.link(x)
        v2 = s.view_layers.new('fg'); v2.layer_collection.children['rest'].exclude = True; v2.samples = 6
    r = s.render; img = r.image_settings
    def fmt(): img.media_type = 'MULTI_LAYER_IMAGE'; img.file_format = 'OPEN_EXR_MULTILAYER'; img.color_depth = '16'
    s.render.engine = 'CYCLES'; c = s.cycles; c.device = 'CPU'; c.samples = spp; c.use_denoising = True; c.use_adaptive_sampling = True; c.max_bounces = 5; c.transparent_max_bounces = 24; r.resolution_x = w; r.resolution_y = w // 2; r.resolution_percentage = 100; s.view_settings.view_transform = 'Standard'; fmt(); r.filepath = path + '.exr'
    take(); bpy.ops.render.render(write_still=True)      # as kit.render, but with two layers; the caller gives the lock back with give()
    return read_exr(path + '.exr')
def read_exr(p):
    import OpenEXR
    ch = {k: v for q in OpenEXR.File(p, separate_channels=True).parts for k, v in q.channels.items()}; g = lambda l, c: next((v.pixels for k, v in ch.items() if k.startswith(l + '.') and k.endswith('Combined.' + c)), None); a = np.dstack([g('all', c) for c in 'RGBA']).astype(np.float32); f = g('fg', 'A'); return a, (None if f is None else f.astype(np.float32))
def contact(img, path, cols=4, w=560, h=350, fov=75, el=-3):
    """quick look: panorama seen in ordinary perspective, all around"""
    H, W = img.shape[:2]; f = w / 2 / math.tan(math.radians(fov / 2)); x, y = np.meshgrid(np.arange(w) - w / 2 + .5, np.arange(h) - h / 2 + .5); out = []
    for k in range(8):
        a0 = k * 45; e0 = math.radians(el); vx, vy, vz = x, -y * math.cos(e0) + f * math.sin(e0), f * math.cos(e0) + y * math.sin(e0); a = np.degrees(np.arctan2(vx, vz)) + a0; e = np.degrees(np.arctan2(vy, np.hypot(vx, vz))); u = ((a + 180) % 360) / 360 * W - .5; v = (90 - e) / 180 * H - .5; i = cv2.remap(img, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); i = np.ascontiguousarray(np.clip(i * 255, 0, 255).astype(np.uint8)); cv2.putText(i, str(a0), (8, 22), 0, .7, (255, 255, 0), 2); out.append(i)
    save(path, np.vstack([np.hstack(out[j:j + cols]) for j in range(0, 8, cols)]) / 255.)
def polish(img, sharp=.25, grain=.006, seed=3):
    b = cv2.GaussianBlur(img, (0, 0), 1.); o = img + sharp * (img - b); g = np.random.default_rng(seed).standard_normal(img.shape[:2]).astype(np.float32)[..., None]; return np.clip(o + g * grain * (.4 + 1.2 * np.sqrt(np.clip(o.mean(-1, keepdims=True), 0, 1))), 0, 1)
def high_quality(pid, img):
    """smooth skies need more than the usual 86; only for the final size"""
    if img.shape[1] != 4096: return
    p = f'/home/claude/e46/static/places/{pid}/pano.webp'; b = np.clip(img[..., ::-1] * 255 + .5, 0, 255).astype(np.uint8)
    for q in (96, 94, 92, 90, 88, 86):
        cv2.imwrite(p, b, [cv2.IMWRITE_WEBP_QUALITY, q])
        if os.path.getsize(p) < 2.4e6: break
    print('pano.webp', q, os.path.getsize(p))
