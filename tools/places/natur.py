"""Building blocks for the places flyover, oldtown and forest: meshes from numpy, materials in metres, trees, grass, picture finishing.
Everything is built in a "street frame" (u, v, z) and hangs on a root empty that is rotated once."""
import bpy, math, os
import numpy as np, cv2
from mathutils import Vector
R = math.radians

# ---------------------------------------------------------------- meshes
def link(o, root=None):
    bpy.context.scene.collection.objects.link(o)
    if root: o.parent = root
    return o
def mesh(name, V, F, mat=None, uv=None, attr=None, root=None, smooth=False, obj=True):
    """V (n,3), F (m,k) with a constant k, or a list of such arrays; uv per corner (m*k,2); attr {name: per-vertex float}"""
    V = np.asarray(V, np.float32); Fs = F if isinstance(F, list) and isinstance(F[0], np.ndarray) else [F]; Fs = [np.asarray(f, np.int32) for f in Fs if len(f)]
    me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel())
    idx = np.concatenate([f.ravel() for f in Fs]); tot = np.concatenate([np.full(len(f), f.shape[1], np.int32) for f in Fs]); st = np.concatenate([[0], np.cumsum(tot)[:-1]]).astype(np.int32)
    me.loops.add(len(idx)); me.loops.foreach_set('vertex_index', idx); me.polygons.add(len(tot)); me.polygons.foreach_set('loop_start', st)
    if uv is not None: l = me.uv_layers.new(name='uv'); l.data.foreach_set('uv', np.asarray(uv, np.float32).ravel())
    for k, a in (attr or {}).items(): t = me.attributes.new(k, 'FLOAT', 'POINT'); t.data.foreach_set('value', np.asarray(a, np.float32))
    me.update(calc_edges=True); me.validate()
    if smooth: me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    if mat: me.materials.append(mat)
    return link(bpy.data.objects.new(name, me), root) if obj else me
def box(name, x0, x1, y0, y1, z0, z1, mat, root=None, bevel=0):
    V = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    o = mesh(name, V, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)], mat, root=root)
    if bevel: m = o.modifiers.new('b', 'BEVEL'); m.width = bevel; m.segments = 2
    return o
def plane(name, x0, x1, y0, y1, z, mat, root=None, n=1, fz=None):
    xs = np.linspace(x0, x1, n + 1); ys = np.linspace(y0, y1, n + 1); X, Y = np.meshgrid(xs, ys); Z = np.full_like(X, z) if fz is None else fz(X, Y)
    i = np.arange(n * (n + 1)).reshape(n, n + 1)[:, :-1].ravel(); return mesh(name, np.stack([X, Y, Z], -1).reshape(-1, 3), np.stack([i, i + 1, i + n + 2, i + n + 1], 1), mat, root=root, smooth=n > 1)
def boxes(name, B, mat, root=None):
    """many boxes in one mesh, B (n,6): x0,x1,y0,y1,z0,z1"""
    B = np.asarray(B, float); V = np.stack([np.stack([B[:, i], B[:, 2 + j], B[:, 4 + k]], 1) for k in (0, 1) for j in (0, 1) for i in (0, 1)], 1).reshape(-1, 3)
    f = np.array([(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)]); return mesh(name, V, (f[None] + 8 * np.arange(len(B))[:, None, None]).reshape(-1, 4), mat, root=root)
def tubes(lines, sides=6):
    """lines: [(points (n,3), radii (n,))] -> V, F"""
    Vs, Fs, b = [], [], 0; a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    for P, r in lines:
        P = np.asarray(P, float); r = np.asarray(r, float); n = len(P); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
        h = np.array([0, 0, 1.]) if abs(T[0, 2]) < .8 else np.array([1., 0, 0]); A = np.cross(T, h); A /= np.linalg.norm(A, axis=1, keepdims=True) + 1e-9; B = np.cross(T, A)
        Vs.append((P[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * A[:, None] + np.sin(a)[None, :, None] * B[:, None])).reshape(-1, 3))
        i = (np.arange(n - 1)[:, None] * sides + np.arange(sides)[None]).ravel(); j = (np.arange(n - 1)[:, None] * sides + (np.arange(sides)[None] + 1) % sides).ravel()
        Fs.append(np.stack([i, i + sides, j + sides, j], 1) + b); b += n * sides
    return np.concatenate(Vs), np.concatenate(Fs)
def inst(me, loc, rz=0, s=1, root=None, name='i', tilt=(0, 0)):
    o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = (tilt[0], tilt[1], rz); o.scale = (s, s, s) if np.isscalar(s) else s; return link(o, root)

# ---------------------------------------------------------------- materials
def lin(c): c = np.asarray(c, float) / 255; return tuple(np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)) + (1,)
def image(path_or_arr, name=None, data=False):
    if isinstance(path_or_arr, np.ndarray):
        p = f'/tmp/tex_{os.getpid()}_{name}.png'; cv2.imwrite(p, path_or_arr); path_or_arr = p
    i = bpy.data.images.load(path_or_arr); i.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; return i
class M:
    """small node helper; coordinates are object coordinates (= metres in the street frame)"""
    def __init__(s, name, rough=.8, spec=.3, color=(.5, .5, .5, 1)):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.n = s.t.nodes; s.l = s.t.links
        s.b = s.n['Principled BSDF']; s.b.inputs['Roughness'].default_value = rough; s.b.inputs['Specular IOR Level'].default_value = spec; s.b.inputs['Base Color'].default_value = color; s.tc = s.n.new('ShaderNodeTexCoord')
    def node(s, t, **k):
        n = s.n.new(t); [setattr(n, a, b) for a, b in k.items()]; return n
    def go(s, a, b): s.l.new(a, b); return s
    def coord(s, scale=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0), src='Object'):
        m = s.node('ShaderNodeMapping'); m.inputs['Scale'].default_value = scale; m.inputs['Location'].default_value = loc; m.inputs['Rotation'].default_value = rot; s.l.new(s.tc.outputs[src], m.inputs[0]); return m.outputs[0]
    def tex(s, img, size=1., loc=(0, 0, 0), proj='BOX', rot=(0, 0, 0), src='Object', ext='REPEAT', blend=.15):
        """img repeats every `size` metres (number or (sx,sy,sz))"""
        z = (size,) * 3 if np.isscalar(size) else size; t = s.node('ShaderNodeTexImage', image=img, projection=proj, extension=ext, interpolation='Cubic' if proj == 'FLAT' else 'Linear')
        if proj == 'BOX': t.projection_blend = blend
        s.l.new(s.coord(tuple(1 / k for k in z), loc, rot, src), t.inputs[0]); return t.outputs[0]
    def noise(s, scale, detail=4, lo=.4, hi=.6, rough=.55, stretch=(1, 1, 1), a=0., b=1.):
        n = s.node('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough; s.l.new(s.coord(stretch), n.inputs['Vector'])
        r = s.node('ShaderNodeMapRange'); [r.inputs[i].__setattr__('default_value', v) for i, v in enumerate((0, lo, hi, a, b)) if i]; s.l.new(n.outputs[0], r.inputs[0]); return r.outputs[0]
    def mix(s, a, b, f, mode='MIX'):
        x = s.node('ShaderNodeMix', data_type='RGBA', blend_type=mode); I = [i for i in x.inputs if i.enabled]
        for sock, v in zip((I[0], I[1], I[2]), (f, a, b)):
            if isinstance(v, bpy.types.NodeSocket): s.l.new(v, sock)
            else: sock.default_value = v
        return [o for o in x.outputs if o.enabled][0]
    def attr(s, name): return s.node('ShaderNodeAttribute', attribute_name=name).outputs['Fac']
    def math(s, op, a, b=0.):
        x = s.node('ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, bpy.types.NodeSocket): s.l.new(v, x.inputs[i])
            else: x.inputs[i].default_value = v
        return x.outputs[0]
    def color(s, x): s.l.new(x, s.b.inputs['Base Color']); return s
    def rough(s, x): s.l.new(x, s.b.inputs['Roughness']); return s
    def bump(s, h, dist=.01, strength=1.):
        b = s.node('ShaderNodeBump'); b.inputs['Distance'].default_value = dist; b.inputs['Strength'].default_value = strength; s.l.new(h, b.inputs['Height']); s.l.new(b.outputs[0], s.b.inputs['Normal']); return s
    def glow(s, col, k): s.b.inputs['Emission Color'].default_value = tuple(col[:3]) + (1,); s.b.inputs['Emission Strength'].default_value = k; return s
def leafmat(name, c0, c1, trans=.5, gloss=.25, ty=(1., .95, .35)):
    """two-sided leaf; colour runs from c0 to c1 with the attribute rnd"""
    k = M(name, .55, gloss); c = k.mix(lin(c0), lin(c1), k.attr('rnd')); k.color(c); t = k.node('ShaderNodeBsdfTranslucent'); y = k.mix(c, (*ty, 1), .8, 'MULTIPLY'); g = k.mix(y, (1.7, 1.7, 1.7, 1), 1., 'MULTIPLY'); k.go(g, t.inputs[0])
    x = k.node('ShaderNodeMixShader'); x.inputs[0].default_value = trans; k.go(k.b.outputs[0], x.inputs[1]).go(t.outputs[0], x.inputs[2]).go(x.outputs[0], k.n['Material Output'].inputs[0]); return k.m
def emit(name, col, k):
    m = M(name); e = m.node('ShaderNodeEmission'); e.inputs[0].default_value = tuple(col[:3]) + (1,); e.inputs[1].default_value = k; m.go(e.outputs[0], m.n['Material Output'].inputs[0]); return m.m

# ---------------------------------------------------------------- textures (numpy, tileable)
def fbm(n, beta=1.8, seed=0, lo=0, hi=1e9, ax=1., ay=1.):
    """tileable noise with a 1/f^beta spectrum between lo and hi cycles per picture, 0 mean, unit deviation"""
    g = np.random.default_rng(seed); fx = np.fft.rfftfreq(n) * n * ax; fy = np.fft.fftfreq(n)[:, None] * n * ay; f = np.hypot(fx, fy); f[0, 0] = 1
    a = np.where((f >= max(lo, .5)) & (f <= hi), f ** (-beta / 2 - .5), 0); a[0, 0] = 0; x = np.fft.irfft2(a * np.exp(2j * np.pi * g.random(f.shape)), (n, n)); return (x / x.std()).astype(np.float32)
def norm(h): h = h - h.min(); return (h / h.max() * 255).astype(np.uint8)
def rgb(c, var): return np.clip(np.asarray(c, np.float32)[None, None, ::-1] * var[..., None], 0, 255).astype(np.uint8)      # c is r,g,b; result BGR

# ---------------------------------------------------------------- plants
def unit(v): return v / (np.linalg.norm(v) + 1e-9)
def bend(g, p, d, L, n, wob, up): # a crooked line from p in direction d
    P = [p]; s = L / n
    for _ in range(n): d = unit(d + g.normal(0, wob, 3) + np.array([0, 0, up])); P.append(P[-1] + d * s)
    return np.array(P), d
def broadleaf(seed, H=7., trunk=2.2, spread=.75, r0=.13, leaves=26000, size=.075, dens=1., levels=4, fork=None):
    """-> branches (V,F), leaves (V,F,rnd)"""
    g = np.random.default_rng(seed); lines, tips = [], []
    def go(p, d, L, r, lv):
        n = max(3, int(L / .25)); P, e = bend(g, p, d, L, n, .10 + .05 * lv, .03); rr = np.linspace(r, r * .62, n + 1); lines.append((P, rr))
        if lv >= levels - 1: tips.extend(P[1:])
        if lv >= levels: return
        k = g.integers(3, 5) if lv else (fork or g.integers(3, 5))
        for q in range(k):
            a = 2 * np.pi * (q + g.random() * .6) / k; t = spread * (.55 + .6 * g.random()); s = np.array([math.cos(a), math.sin(a), 0]); f = unit(e * math.cos(t) + s * math.sin(t) + np.array([0, 0, .15]))
            go(P[-1] if q < 2 or not lv else P[g.integers(n // 2, n)], f, L * (.62 + .25 * g.random()) if lv else (H - trunk) * (.36 + .1 * g.random()), r * .6, lv + 1)
    go(np.zeros(3), unit(np.array([g.normal(0, .06), g.normal(0, .06), 1])), trunk, r0, 0); T = np.array(tips)
    c = T[g.integers(0, len(T), int(leaves * dens))] + g.normal(0, .16, (int(leaves * dens), 3)); return tubes(lines, 6), leafcards(g, c, size)
def leafcards(g, c, size, flat=.5, long=1.7):
    n = len(c); d = g.normal(0, 1, (n, 3)); d[:, 2] = d[:, 2] * flat - .35; d /= np.linalg.norm(d, axis=1, keepdims=True); s = np.cross(d, g.normal(0, 1, (n, 3)) * [.5, .5, 1.5]); s /= np.linalg.norm(s, axis=1, keepdims=True) + 1e-9
    k = size * (.6 + .8 * g.random(n))[:, None]; u = np.cross(d, s) * k * .18; V = np.stack([c, c + d * k * .5 * long + s * k * .5 + u, c + d * k * long, c + d * k * .5 * long - s * k * .5 + u], 1).reshape(-1, 3)
    i = 4 * np.arange(n)[:, None]; F = np.concatenate([i + [0, 1, 2], i + [0, 2, 3]]); return V, F, np.repeat(g.random(n), 4)
def pine(seed, H=14., r0=.17, bare=.45, crown=2.6, tufts=9000, needles=14, nl=.11, nw=.004, dead=26, lean=.03):
    """Aleppo pine: long bare trunk with dead side branches, loose crown. -> bark (V,F), needles (V,F,rnd)"""
    g = np.random.default_rng(seed); n = 26; P, _ = bend(g, np.zeros(3), unit(np.array([g.normal(0, lean), g.normal(0, lean), 1])), H, n, .035, .02); t = np.linspace(0, 1, n + 1); rr = r0 * (1 - .82 * t ** 1.1) + r0 * .55 * np.exp(-t * 28)
    pine.trunk = (P, rr); lines, tips = [(P, rr)], []; at = lambda f: np.array([np.interp(f, t, P[:, i]) for i in range(3)])
    def side(f, L, r, up, leafy, lv=0, p=None, d=None):
        if p is None: a = g.random() * 2 * np.pi; p = at(f); d = unit(np.array([math.cos(a), math.sin(a), up]))
        m = max(4, int(L / .22)); Q, e = bend(g, p, d, L, m, .11, .015 if leafy else -.012); lines.append((Q, np.linspace(r, r * .25, m + 1)))
        if leafy and lv: tips.append(Q[1:])
        if lv < (2 if leafy else 1) and L > .5:
            for q in range(int(L * (3.4 if leafy else 1.6))):
                j = g.integers(1, m); b = unit(unit(Q[j] - Q[j - 1]) + g.normal(0, .65, 3) * [1, 1, .6]); side(0, L * (1 - j / m * .6) * (.32 + .25 * g.random()), r * .42, 0, leafy, lv + 1, Q[j], b)
    for _ in range(dead): f = .12 + g.random() * bare * 1.1; side(f, .6 + 2.0 * g.random() * crown / 2.6, .012 + .016 * g.random(), .35 * g.normal(), False)
    k = int(H * (1 - bare) * 3.6)
    for q in range(k): f = bare + (1 - bare) * (q + g.random()) / k * .99; side(f, crown * (1.1 - .75 * ((f - bare) / (1 - bare)) ** 1.5) * (.6 + .5 * g.random()), .035 * (1.2 - f), .45 + .3 * g.random(), True)
    T = np.concatenate(tips); c = T[g.integers(0, len(T), tufts)] + g.normal(0, .05, (tufts, 3)); return tubes(lines, 6), needlemesh(g, c, needles, nl, nw)
def needlemesh(g, c, k, nl, nw):
    n = len(c); a = g.normal(0, 1, (n, 3)) + [0, 0, .7]; d = np.repeat(a / np.linalg.norm(a, axis=1, keepdims=True), k, 0) + g.normal(0, .55, (n * k, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
    s = np.cross(d, g.normal(0, 1, (n * k, 3))); s /= np.linalg.norm(s, axis=1, keepdims=True) + 1e-9; C = np.repeat(c, k, 0); L = nl * (.6 + .6 * g.random((n * k, 1)))
    V = np.stack([C - s * nw, C + s * nw, C + d * L], 1).reshape(-1, 3); return V, np.arange(len(V)).reshape(-1, 3), np.repeat(np.repeat(g.random(n), k), 3)
def grass(seed, n=900, size=1., h=.35, w=.004, lean=.45, seg=2):
    g = np.random.default_rng(seed); b = np.c_[(g.random((n, 2)) - .5) * size, np.zeros(n)]; a = g.random(n) * 2 * np.pi; q = np.c_[np.cos(a), np.sin(a), np.zeros(n)]; s = np.c_[-np.sin(a), np.cos(a), np.zeros(n)] * w
    L = h * (.35 + .8 * g.random(n) ** 1.5)[:, None]; k = lean * g.random((n, 1)); m = b + q * L * k * .35 + [0, 0, 1] * L * .6; t = b + q * L * k * 1.3 + [0, 0, 1] * L * (1 - .35 * k)
    V = np.stack([b - s, b + s, m + s * .8, m - s * .8, t], 1).reshape(-1, 3); i = 5 * np.arange(n)[:, None]; return V, [i + [0, 1, 2, 3], i + [3, 2, 4]], np.repeat(g.random(n), 5)
def plant(name, parts, bark, leaf):
    """parts from broadleaf()/pine() -> (branch mesh, leaf mesh) to use with inst()"""
    (V, F), (LV, LF, r) = parts; return mesh(name + 'b', V, F, bark, smooth=True, obj=False), mesh(name + 'l', LV, LF, leaf, attr={'rnd': r}, obj=False)
def put(pl, loc, rz=0, s=1, root=None): return [inst(m, loc, rz, s, root) for m in pl]

# ---------------------------------------------------------------- light and picture
def sun(dir_to, strength, color, angle=.6):
    l = bpy.data.lights.new('sun', 'SUN'); l.energy = strength; l.color = color; l.angle = R(angle); o = link(bpy.data.objects.new('sun', l)); o.rotation_euler = Vector(dir_to).to_track_quat('Z', 'Y').to_euler(); return o
def world_image(path, strength=1.):
    w = bpy.context.scene.world; t = w.node_tree; b = t.nodes['Background']; e = t.nodes.new('ShaderNodeTexEnvironment'); e.image = bpy.data.images.load(path); e.image.colorspace_settings.name = 'Linear Rec.709'; t.links.new(e.outputs[0], b.inputs[0]); b.inputs[1].default_value = strength
def dirs(w):
    """Blender direction of every pixel of a w x w/2 panorama as pano_cam sees it (centre = -Y, right = -X)"""
    h = w // 2; a = ((np.arange(w) + .5) / w - .5) * 2 * np.pi; e = (.5 - (np.arange(h) + .5) / h) * np.pi; A, E = np.meshgrid(a, e); return np.stack([-np.sin(A) * np.cos(E), -np.cos(A) * np.cos(E), np.sin(E)], -1).astype(np.float32)
def world_dirs(w):
    """direction of every pixel of a Blender environment texture"""
    h = w // 2; u = (np.arange(w) + .5) / w; v = (np.arange(h) + .5) / h; p = -(u - .5) * 2 * np.pi; t = (1 - v) * np.pi - np.pi / 2; P, T = np.meshgrid(p, t); return np.stack([np.cos(P) * np.cos(T), np.sin(P) * np.cos(T), np.sin(T)], -1).astype(np.float32)
def write_hdr(path, rgbf): assert cv2.imwrite(path, rgbf[..., ::-1].astype(np.float32))
def read_exr(path):
    i = bpy.data.images.load(path); i.colorspace_settings.name = 'Non-Color'; w, h = i.size; a = np.empty(w * h * i.channels, np.float32); i.pixels.foreach_get(a); a = a.reshape(h, w, -1)[::-1, :, :3].copy(); bpy.data.images.remove(i); return a
def bloom(x, amount=.06, sizes=(4, 16, 60), clip=12.):
    b = np.minimum(x, clip); w = x.shape[1]; o = np.zeros_like(x)
    for s in sizes: k = s * w / 4096; p = int(min(w // 4, 4 * k + 8)); y = np.concatenate([b[:, -p:], b, b[:, :p]], 1); o += cv2.GaussianBlur(y, (0, 0), k)[:, p:-p]
    return x + amount * o / len(sizes)
def curve(x, exposure=1., toe=.0, shoulder=.8, white=6.):
    """linear -> display 0..1: sRGB up to `shoulder`, then rolling off so that `white` just clips"""
    x = np.maximum(x * exposure - toe, 0); s = np.where(x <= .0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-6) ** (1 / 2.4) - .055); w = 1.055 * white ** (1 / 2.4) - .055
    t = np.clip((s - shoulder) / (w - shoulder), 0, 1); k = (w - shoulder) / (1 - shoulder); return np.where(s < shoulder, s, shoulder + (1 - shoulder) * (1 - (1 - t) ** k)).astype(np.float32)
def grade(d, sat=1., contrast=1., pivot=.4, tint=(1, 1, 1), lift=0.):
    d = d * np.asarray(tint, np.float32); y = d @ np.array([.3, .59, .11], np.float32); d = y[..., None] + (d - y[..., None]) * sat; d = pivot + (d - pivot) * contrast + lift; return np.clip(d, 0, 1)
def seam(d, w=.045):
    """the denoiser does not know that left and right edge touch: even out the step between them"""
    n = int(d.shape[1] * w); q = cv2.GaussianBlur(np.clip(d[:, :6].mean(1) - d[:, -6:].mean(1), -.05, .05)[:, None], (0, 0), max(2, n / 40)); q = q.reshape(-1, 1, 3); f = (.5 * (1 - np.arange(n) / n) ** 2)[None, :, None].astype(np.float32); d = d.copy(); d[:, :n] -= q * f; d[:, -n:] += q * f[:, ::-1]; return d
def save(path, d, grain=.008, seed=1):
    d = seam(d); g = np.random.default_rng(seed).normal(0, grain, d.shape[:2]).astype(np.float32); cv2.imwrite(path, (np.clip(d + g[..., None], 0, 1)[..., ::-1] * 255 + .5).astype(np.uint8))
# ---------------------------------------------------------------- proxy
def tri_out(name, V, F, root): return mesh(name, V, F, None, root=root)
def pbox(name, x0, x1, y0, y1, z0, z1, root, faces='xXyYzZ'):
    """box for the proxy, only the wanted sides (small letter = low side), looking outwards"""
    V = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]; S = dict(z=(0, 2, 3, 1), Z=(4, 5, 7, 6), y=(0, 1, 5, 4), X=(1, 3, 7, 5), Y=(3, 2, 6, 7), x=(2, 0, 4, 6)); return mesh(name, V, [S[f] for f in faces], root=root)
def pcyl(name, x, y, r0, r1, z0, z1, root, n=16):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); V = np.r_[np.c_[x + r0 * np.cos(a), y + r0 * np.sin(a), np.full(n, z0)], np.c_[x + r1 * np.cos(a), y + r1 * np.sin(a), np.full(n, z1)]]; i = np.arange(n); j = (i + 1) % n; return mesh(name, V, np.stack([i, j, j + n, i + n], 1), root=root)
def grid(name, x0, x1, y0, y1, z, root, n=8, fz=None): return plane(name, x0, x1, y0, y1, z, None, root, n, fz)

import time
_t = [0]
@bpy.app.handlers.persistent
def _a(*a): _t[0] = time.time()
@bpy.app.handlers.persistent
def _b(*a): print('RENDER SECONDS', round(time.time() - _t[0]), flush=True)
bpy.app.handlers.render_pre.append(_a); bpy.app.handlers.render_complete.append(_b)
def lift(x, k=.5, p=.18):
    """open the shadows of a linear picture: brightness below p is raised, colour kept"""
    y = (x @ np.array([.3, .59, .11], np.float32))[..., None]; return x * (1 + k * np.exp(-y / p))
