"""Small builder on top of kit.py. All coordinates are APP axes (x car left, y up, z forward), metres."""
import bpy, math, numpy as np, json, struct, sys, os
from mathutils import Vector
import kit
B = lambda p: (p[0], -p[2], p[1])
_img = {}; _mat = {}; PROXY = []; EYE = np.array([0, 1.5, 0.])
def reset(): _img.clear(); _mat.clear(); PROXY.clear(); return kit.reset()
def img(p, data=False):
    if (p, data) not in _img:
        i = bpy.data.images.load(p); _img[p, data] = i
        if data: i.colorspace_settings.name = 'Non-Color'
    return _img[p, data]
def mat(name, color=(.5, .5, .5), tex=None, rough=.8, rough_tex=None, metal=0, spec=.5, emit=None, bump=0, bump_scale=60, noise=0, gain=1, tint=None, bump_tex=0, ext='EXTEND', emit_tex=None, coat=0):
    """gain: multiplies the texture; bump: noise bump height (m); noise: brightness variation"""
    if name in _mat: return _mat[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree.nodes; l = m.node_tree.links; p = n['Principled BSDF']; _mat[name] = m
    p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal; p.inputs['Specular IOR Level'].default_value = spec; p.inputs['Base Color'].default_value = (*color, 1); p.inputs['Coat Weight'].default_value = coat; p.inputs['Coat Roughness'].default_value = .06
    geo = n.new('ShaderNodeNewGeometry')
    if tex:
        t = n.new('ShaderNodeTexImage'); t.image = img(tex); t.extension = ext; t.interpolation = 'Cubic' if ext == 'EXTEND' else 'Linear'; c = t.outputs[0]
        g = n.new('ShaderNodeMix'); g.data_type = 'RGBA'; g.blend_type = 'MULTIPLY'; g.inputs[0].default_value = 1; l.new(c, g.inputs[6]); k = tint or (1, 1, 1); g.inputs[7].default_value = (k[0] * gain, k[1] * gain, k[2] * gain, 1); g.clamp_result = False; c = g.outputs[2]
        if noise:
            z = n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value = .7; z.inputs['Detail'].default_value = 5; l.new(geo.outputs['Position'], z.inputs['Vector']); r = n.new('ShaderNodeMapRange'); r.inputs[1].default_value = .3; r.inputs[2].default_value = .7; r.inputs[3].default_value = 1 - noise; r.inputs[4].default_value = 1 + noise * .4; l.new(z.outputs[0], r.inputs[0])
            g = n.new('ShaderNodeVectorMath'); g.operation = 'SCALE'; l.new(c, g.inputs[0]); l.new(r.outputs[0], g.inputs['Scale']); c = g.outputs[0]
        l.new(c, p.inputs['Base Color'])
        if bump_tex: b = n.new('ShaderNodeBump'); b.inputs['Distance'].default_value = bump_tex; b.inputs['Strength'].default_value = 1; l.new(t.outputs[0], b.inputs['Height']); l.new(b.outputs[0], p.inputs['Normal'])
    if rough_tex: t = n.new('ShaderNodeTexImage'); t.image = img(rough_tex, True); l.new(t.outputs[0], p.inputs['Roughness'])
    if bump:
        z = n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value = bump_scale; z.inputs['Detail'].default_value = 3; l.new(geo.outputs['Position'], z.inputs['Vector']); b = n.new('ShaderNodeBump'); b.inputs['Distance'].default_value = bump; b.inputs['Strength'].default_value = 1; l.new(z.outputs[0], b.inputs['Height'])
        if p.inputs['Normal'].links: l.new(p.inputs['Normal'].links[0].from_socket, b.inputs['Normal'])
        l.new(b.outputs[0], p.inputs['Normal'])
    if emit: p.inputs['Emission Color'].default_value = (*emit[:3], 1); p.inputs['Emission Strength'].default_value = emit[3]
    if emit_tex: t = n.new('ShaderNodeTexImage'); t.image = img(emit_tex); l.new(t.outputs[0], p.inputs['Emission Color']); p.inputs['Emission Strength'].default_value = emit[3] if emit else 1
    return m
def mesh(name, v, f, m, uv=None, smooth=False, app=True):
    d = bpy.data.meshes.new(name); d.from_pydata([B(p) for p in v] if app else [tuple(p) for p in v], [], [tuple(int(i) for i in q) for q in f]); o = bpy.data.objects.new(name, d); bpy.context.scene.collection.objects.link(o)
    if uv is not None: a = d.uv_layers.new(name='UVMap').data; idx = np.empty(len(d.loops), int); d.loops.foreach_get('vertex_index', idx); a.foreach_set('uv', np.asarray(uv, 'f')[idx].ravel())
    if m: d.materials.append(m)
    if smooth: d.polygons.foreach_set('use_smooth', [True] * len(d.polygons))
    return o
def proxy(v, f, force=False):
    """simple geometry for the app; only faces that see the eye are kept, turned to it"""
    v = np.asarray(v, float); keep = []
    for q in f:
        p = v[list(q)]; n = np.cross(p[1] - p[0], p[2] - p[0]); s = n @ (EYE - p.mean(0))
        if force or s > 1e-6: keep.append(tuple(q))
        elif force is None and s < 0: keep.append(tuple(q)[::-1])
    if keep: PROXY.append((v, keep))
def quad(o, u, v, m, tw=None, th=None, off=(0, 0), px='auto', name='q'):
    """o: top-left corner seen from the front, u: vector to the right, v: vector down. tw, th: size of the texture in metres (None: stretched once over the face); off in metres."""
    o, u, v = [np.array(a, float) for a in (o, u, v)]; lu, lv = np.linalg.norm(u), np.linalg.norm(v); tw = tw or lu; th = th or lv; a, b = off[0] / tw, off[1] / th
    V = [o + v, o + u + v, o + u, o]; uv = [(a, 1 - b - lv / th), (a + lu / tw, 1 - b - lv / th), (a + lu / tw, 1 - b), (a, 1 - b)]
    if px: proxy(V, [(0, 1, 2, 3)], force=None if px == 'auto' else px == 'force')
    return mesh(name, V, [(0, 1, 2, 3)], m, uv)
def box(a, b, m, px=False, faces='xXyYzZ', tw=None, th=None, off=(0, 0), bevel=0, name='box', force=''):
    """a, b: opposite corners. m: material or dict face->material. px: also in the proxy; force: faces kept in the proxy although they look away from the car"""
    a, b = np.minimum(a, b).astype(float), np.maximum(a, b).astype(float); x0, y0, z0 = a; x1, y1, z1 = b; dx, dy, dz = b - a
    F = dict(z=((x1, y1, z0), (-dx, 0, 0), (0, -dy, 0)), Z=((x0, y1, z1), (dx, 0, 0), (0, -dy, 0)), x=((x0, y1, z0), (0, 0, dz), (0, -dy, 0)), X=((x1, y1, z1), (0, 0, -dz), (0, -dy, 0)), Y=((x0, y1, z0), (dx, 0, 0), (0, 0, dz)), y=((x0, y0, z1), (dx, 0, 0), (0, 0, -dz)))
    r = []
    for k in faces:
        mm = m.get(k, m.get('')) if isinstance(m, dict) else m
        if mm: r.append(quad(*F[k], mm, tw, th, off, px=('force' if k in force else px), name=name))
    return r
def tube(pts, r, m, seg=10, bend=.12, px=False):
    """pipe through points with round corners"""
    c = bpy.data.curves.new('tube', 'CURVE'); c.dimensions = '3D'; c.bevel_depth = r; c.bevel_resolution = 3; c.resolution_u = 6; P = [np.array(p, float) for p in pts]; Q = [P[0]]
    for i in range(1, len(P) - 1):
        a, b = P[i - 1] - P[i], P[i + 1] - P[i]; la, lb = np.linalg.norm(a), np.linalg.norm(b); k = min(bend, la * .45, lb * .45)
        for t in np.linspace(0, 1, 6): Q.append((1 - t) ** 2 * (P[i] + a / la * k) + 2 * t * (1 - t) * P[i] + t * t * (P[i] + b / lb * k))
    Q.append(P[-1]); s = c.splines.new('POLY'); s.points.add(len(Q) - 1)
    for i, q in enumerate(Q): s.points[i].co = (*B(q), 1)
    c.use_fill_caps = True; o = bpy.data.objects.new('tube', c); o.data.materials.append(m); bpy.context.scene.collection.objects.link(o); return o
def lathe(c, prof, m, seg=32, px=False, smooth=True):
    """turned body around the y axis through c; prof: [(radius, y)] from bottom to top"""
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False); v = [(c[0] + r * math.cos(t), c[1] + y, c[2] + r * math.sin(t)) for r, y in prof for t in a]; f = [(i * seg + (j + 1) % seg, i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg) for i in range(len(prof) - 1) for j in range(seg)]
    uv = [(j / seg, i / (len(prof) - 1)) for i in range(len(prof)) for j in range(seg)]
    if px: proxy(v, f)
    return mesh('lathe', v, f, m, uv, smooth)
def grid(X, Y, Z, m, U=None, V=None, px=0, smooth=True, flip=False, name='grid'):
    """surface from 2D arrays in app axes; px: every n-th row and column goes to the proxy"""
    h, w = X.shape; i = np.arange(h * w).reshape(h, w); f = np.stack([i[1:, :-1], i[1:, 1:], i[:-1, 1:], i[:-1, :-1]], -1).reshape(-1, 4); f = f[:, ::-1] if flip else f
    if px:
        r = np.unique(np.r_[np.arange(0, h, px), h - 1]); c = np.unique(np.r_[np.arange(0, w, px), w - 1]); x, y, z = X[np.ix_(r, c)], Y[np.ix_(r, c)], Z[np.ix_(r, c)]; j = np.arange(x.size).reshape(x.shape); g = np.stack([j[1:, :-1], j[1:, 1:], j[:-1, 1:], j[:-1, :-1]], -1).reshape(-1, 4); proxy(np.stack([x, y, z], -1).reshape(-1, 3), (g[:, ::-1] if flip else g).tolist())
    uv = None if U is None else np.stack([U, V], -1).reshape(-1, 2); return mesh(name, np.stack([X, Y, Z], -1).reshape(-1, 3), f, m, uv, smooth)
def area(p, target, size, col, watt, spread=180, glossy=False, shape='RECTANGLE'):
    l = bpy.data.lights.new('a', 'AREA'); l.shape = shape; l.size, l.size_y = size; l.color = col; l.energy = watt; l.spread = math.radians(spread); o = bpy.data.objects.new('a', l); o.location = B(p); d = Vector(B(target)) - Vector(B(p)); o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; o.visible_glossy = glossy; bpy.context.scene.collection.objects.link(o); return o
def spot(p, target, deg, col, watt, blend=.5, r=.05, glossy=False):
    l = bpy.data.lights.new('s', 'SPOT'); l.spot_size = math.radians(deg); l.spot_blend = blend; l.color = col; l.energy = watt; l.shadow_soft_size = r; o = bpy.data.objects.new('s', l); o.location = B(p); o.rotation_euler = (Vector(B(target)) - Vector(B(p))).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; o.visible_glossy = glossy; bpy.context.scene.collection.objects.link(o); return o
def point(p, col, watt, r=.05, glossy=False):
    l = bpy.data.lights.new('p', 'POINT'); l.color = col; l.energy = watt; l.shadow_soft_size = r; o = bpy.data.objects.new('p', l); o.location = B(p); o.visible_camera = False; o.visible_glossy = glossy; bpy.context.scene.collection.objects.link(o); return o
def export(pid):
    """the collected proxy -> static/places/<pid>/place.glb"""
    d = kit.ROOT + f'static/places/{pid}/'; os.makedirs(d, exist_ok=True); V, F, n = [], [], 0
    for v, f in PROXY: V += list(map(tuple, v)); F += [tuple(i + n for i in q) for q in f]; n += len(v)
    o = mesh('proxy', V, F, None); o.hide_render = True; kit.export_proxy([o], d + 'place.glb'); t = sum(len(q) - 2 for q in F); print('proxy triangles', t); bpy.data.objects.remove(o); return t
_car = None
def carshape(n=(46, 100)):
    """height field of the car body (from the app's own model): used only for the shape of cars under a cloth. returns x, z, h"""
    global _car
    if _car is None:
        b = open(kit.ROOT + 'static/models/body.glb', 'rb').read(); L = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + L]); bin_ = b[28 + L:]; P = []
        def mtx(nd):
            if 'matrix' in nd: return np.array(nd['matrix']).reshape(4, 4).T
            m = np.eye(4); x, y, z, w = nd.get('rotation', (0, 0, 0, 1)); R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]); m[:3, :3] = R * np.array(nd.get('scale', (1, 1, 1))); m[:3, 3] = nd.get('translation', (0, 0, 0)); return m
        def walk(i, M):
            nd = j['nodes'][i]; M = M @ mtx(nd)
            if 'mesh' in nd:
                for p in j['meshes'][nd['mesh']]['primitives']:
                    a = j['accessors'][p['attributes']['POSITION']]; bv = j['bufferViews'][a['bufferView']]; dt = {5126: np.float32, 5123: np.uint16, 5122: np.int16}[a['componentType']]; st = bv.get('byteStride', 3 * np.dtype(dt).itemsize); o = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
                    q = np.lib.stride_tricks.as_strided(np.frombuffer(bin_, dt, offset=o, count=1), (a['count'], 3), (st, np.dtype(dt).itemsize)).astype(float)
                    if a.get('normalized'): q = q / np.iinfo(dt).max
                    P.append(q @ M[:3, :3].T + M[:3, 3])
            for c in nd.get('children', []): walk(c, M)
        for i in j['scenes'][j.get('scene', 0)]['nodes']: walk(i, np.eye(4))
        _car = np.vstack(P); print('car', _car.min(0), _car.max(0))
    import cv2
    nx, nz = n; x = np.linspace(-1.15, 1.15, nx); z = np.linspace(-2.55, 2.55, nz); h = np.zeros((nz, nx)); ix = np.clip(((_car[:, 0] + 1.15) / 2.3 * (nx - 1)).round().astype(int), 0, nx - 1); iz = np.clip(((_car[:, 2] + 2.55) / 5.1 * (nz - 1)).round().astype(int), 0, nz - 1); np.maximum.at(h, (iz, ix), _car[:, 1])
    h = cv2.morphologyEx(h.astype(np.float32), cv2.MORPH_CLOSE, np.ones((9, 7))); return x, z, h
def covered(cx, cz, yaw, m, seed=0, sx=1, sy=1, sz=1, px=5):
    """a car under a cloth"""
    import cv2; from texkit import noise
    x, z, h = carshape((116, 256)); h = cv2.GaussianBlur(cv2.morphologyEx(h, cv2.MORPH_CLOSE, np.ones((31, 21))), (0, 0), 5); e = cv2.GaussianBlur((h > .3).astype(np.float32), (0, 0), 2.5); X, Z = np.meshgrid(x, z); n = noise(256, 116, 26, seed, 4) - .5; n2 = noise(256, 116, 9, seed + 1, 3) - .5; s = np.exp(-((h - .45) / .45) ** 2)
    H = np.where(e > .02, h * np.clip(e * 1.1, 0, 1), 0) + n * .035 * e + n2 * .012 * s * e; H = np.clip(H, 0, None); X = X * (1 + .02 * n) + n2 * .05 * s; Z = Z + n2 * .06 * s; X, Z, H = X * sx, Z * sz, H * sy; c, q = math.cos(yaw), math.sin(yaw); XX, ZZ = cx + X * c + Z * q, cz - X * q + Z * c
    H = np.where(H < .02, -.02, H); return grid(XX, H, ZZ, m, X, Z, px=px, flip=True, name='cover')
def world_exr(p, strength=1):
    """sky picture (sky.py, app azimuth) as the world"""
    w = bpy.context.scene.world.node_tree; n = w.nodes; bg = n['Background']; t = n.new('ShaderNodeTexEnvironment'); t.image = bpy.data.images.load(p); m = n.new('ShaderNodeMapping'); c = n.new('ShaderNodeTexCoord'); m.inputs['Rotation'].default_value = (0, 0, math.pi / 2); w.links.new(c.outputs['Generated'], m.inputs[0]); w.links.new(m.outputs[0], t.inputs[0]); w.links.new(t.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = strength; return t
def sun(d, col, e, angle=1.):
    l = bpy.data.lights.new('sun', 'SUN'); l.energy = e; l.color = col; l.angle = math.radians(angle); o = bpy.data.objects.new('sun', l); o.rotation_euler = Vector(B(d)).to_track_quat('Z', 'Y').to_euler(); bpy.context.scene.collection.objects.link(o); return o
def leaves(name, k):
    r = np.random.default_rng(k)
    return [mat(f'{name}{i}', tuple(np.array(c) * r.uniform(.8, 1.2)), rough=.6, spec=.25) for i, c in enumerate(((.040, .072, .014), (.060, .100, .018), (.100, .140, .032), (.024, .044, .011)))]
def bush(c, prof, n, leaf, seed=0, lump=.10, px=True, name='leaf', flat=(1, 1), core=True):
    """trimmed bush or tree crown around the axis c: prof [(radius, height)]; n leaf cards"""
    r = np.random.default_rng(seed); prof = np.array(prof, float); y = prof[:, 1]; seg = np.linalg.norm(np.diff(prof, axis=0), axis=1); w = seg * (prof[1:, 0] + prof[:-1, 0]); i = r.choice(len(w), n, p=w / w.sum()); t = r.uniform(size=n); rr = prof[i, 0] * (1 - t) + prof[i + 1, 0] * t; hh = y[i] * (1 - t) + y[i + 1] * t; a = r.uniform(0, 2 * np.pi, n)
    ph = r.uniform(0, 6.3, 6); lp = 1 + lump * (np.sin(3 * a + ph[0] + hh * 2.1) * .4 + np.sin(5 * a + ph[1] - hh * 3.3) * .3 + np.sin(9 * a + ph[2] + hh * 6) * .3); rr = rr * lp * (1 - .16 * r.uniform(size=n) ** 2); P = np.stack([c[0] + rr * np.cos(a) * flat[0], c[1] + hh, c[2] + rr * np.sin(a) * flat[1]], 1)
    N = np.stack([np.cos(a), .35 * np.ones(n), np.sin(a)], 1) + r.normal(0, .55, (n, 3)); N /= np.linalg.norm(N, axis=1, keepdims=True); U = np.cross(N, r.normal(size=(n, 3))); U /= np.linalg.norm(U, axis=1, keepdims=True); W = np.cross(N, U); s = leaf * r.uniform(.6, 1.5, (n, 1)); V = np.stack([P - U * s * .35 - W * s, P + U * s * .35 - W * s, P + U * s * .5 + W * s * .3, P + W * s * 1.2, P - U * s * .5 + W * s * .3], 1).reshape(-1, 3); ms = leaves(name, 1); g = np.clip(r.normal(1.4 + 1.2 * (lp - 1) / max(lump, .01), .8, n).round().astype(int), 0, 3); F = np.arange(5 * n).reshape(-1, 5)
    for k in range(4): sel = np.where(g == k)[0]; len(sel) and mesh('leaves', V[F[sel]].reshape(-1, 3), np.arange(5 * len(sel)).reshape(-1, 5), ms[k])
    if core: lathe(c, [(p[0] * .86, p[1]) for p in prof], mat('leaf dark', (.008, .014, .004), rough=1), 20)
    if px:
        q = np.linspace(0, 2 * np.pi, 13)[:-1]; v = [(c[0] + p[0] * math.cos(b) * flat[0], c[1] + p[1], c[2] + p[0] * math.sin(b) * flat[1]) for p in prof for b in q]; proxy(v, [(i * 12 + (j + 1) % 12, i * 12 + j, (i + 1) * 12 + j, (i + 1) * 12 + (j + 1) % 12) for i in range(len(prof) - 1) for j in range(12)])
def lamp(x, z, h, m, arm=(1.6, 0), head=None):
    lathe((x, 0, z), [(.11, 0), (.10, .5), (.075, .55), (.05, h)], m, 14); tube([(x, h - .05, z), (x + arm[0] * .3, h + .15, z + arm[1] * .3), (x + arm[0], h + .22, z + arm[1])], .03, m, bend=.3); box((x + arm[0] - .3, h + .17, z + arm[1] - .12), (x + arm[0] + .3, h + .27, z + arm[1] + .12), head or m)
def curtain(xz, y0, y1, reach=2.2, side=1, inset=.012, start=1):
    """Proxy only: a face from an upright edge straight away from the eye. It hides the area that the eye cannot see behind a pillar
    (which would show the pillar a second time) and shows the pillar's edge colour stretched: the pillar looks deeper. side: +1/-1 = which way is outside"""
    p = np.array([xz[0], xz[1]], float); r = np.linalg.norm(p); t = np.array([-p[1], p[0]]) / r * side; p = p - t * inset; q = p * reach; h = lambda y: EYE[1] + (y - EYE[1]) * reach; y1_ = EYE[1] + (y1 - EYE[1]) * start; p = p * start
    v = [(p[0], y0, p[1]), (p[0], y1_, p[1]), (q[0], max(h(y1), y1) if y1 > EYE[1] else y1, q[1]), (q[0], y0, q[1])]; a = np.array(v, float); n = np.cross(a[1] - a[0], a[2] - a[0]); f = (0, 1, 2, 3) if n @ np.array([t[0], 0, t[1]]) > 0 else (3, 2, 1, 0); PROXY.append((a, [f]))
def curtains(x0, x1, z0, z1, y0, y1, reach=2.2, start=1):
    """both visible outer edges of a box pillar"""
    c = [(x, z) for x in (x0, x1) for z in (z0, z1)]; m = np.array([(x0 + x1) / 2, (z0 + z1) / 2]); a = [math.atan2(m[0] * z - m[1] * x, m[0] * x + m[1] * z) for x, z in c]; curtain(c[int(np.argmax(a))], y0, y1, reach, 1, start=start); curtain(c[int(np.argmin(a))], y0, y1, reach, -1, start=start)
class outline:
    """with outline(...): every proxy made inside gets faces along its outline as seen from the eye, running straight away from the eye. They cover what the eye cannot see
    behind the object (the app would show the object there a second time). mrad > 0: with the colour just outside the outline (sky, wall behind), < 0: with the object's own edge colour"""
    def __init__(s, reach=2, mrad=4, keep=None): s.reach, s.mrad, s.keep = reach, mrad, keep
    def __enter__(s): s.i = len(PROXY); return s
    def __exit__(s, *a):
        V, F, idx = [], [], {}
        def vi(p):
            k = tuple(np.round(p, 3)); 
            if k not in idx: idx[k] = len(V); V.append(np.array(p, float))
            return idx[k]
        for v, f in PROXY[s.i:]: F += [[vi(v[i]) for i in q] for q in f]
        E = {}
        for q in F:
            for a, b in zip(q, q[1:] + q[:1]):
                if a != b: E.setdefault((min(a, b), max(a, b)), []).append(q)
        for (a, b), fs in E.items():
            if len(fs) != 1: continue
            p, q = V[a], V[b]
            if max(p[1], q[1]) < .16: continue
            ra, rb = p - EYE, q - EYE; n = np.cross(ra, rb); ln = np.linalg.norm(n)
            if ln < 1e-6: continue
            n /= ln; c = np.mean([V[i] for i in fs[0]], 0) - EYE; n = -n if n @ c > 0 else n                # n: away from the object
            if s.keep and not s.keep(n, p, q): continue
            d = s.mrad * 1e-3; e = (rb - ra) / np.linalg.norm(rb - ra); A, B_ = ra + (n * d - e * abs(d)) * np.linalg.norm(ra), rb + (n * d + e * abs(d)) * np.linalg.norm(rb); Q = np.array([A, B_, B_ * s.reach, A * s.reach]) + EYE
            m = np.cross(Q[1] - Q[0], Q[2] - Q[0]); PROXY.append((Q, [(0, 1, 2, 3) if m @ n > 0 else (3, 2, 1, 0)]))
