"""Parts for the river places. World frame of these scenes: X = u (right along the river wall), Y = v (away, towards the graffiti wall), Z up, car at the origin.
The car points to (u,v) = (-.6,-.8): A = turn of the car against the Blender car frame of kit.py."""
import os, sys; os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"; sys.path.insert(0, '/home/claude/e46/tools/places')
import bpy, bmesh, math, numpy as np, cv2, os
from mathutils import Vector, Matrix
import kit
TEX = kit.ROOT + 'work/places/river-blue/tex/'; A = math.radians(-36.8699)
rng = np.random.default_rng(7)
def lin(c): c = np.asarray(c, float) / 255; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def srgb(c): c = np.clip(c, 0, None); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055) * 255
def to_app(v): v = Matrix.Rotation(-A, 3, 'Z') @ Vector(v); return kit.app_dir(v)

# ---------- meshes
def mesh(name, v, f, mat=None, uv=None, smooth=False):
    m = bpy.data.meshes.new(name); m.from_pydata([tuple(map(float, p)) for p in v], [], [tuple(map(int, q)) for q in f])
    if uv is not None:
        l = m.uv_layers.new(name='uv'); l.data.foreach_set('uv', np.asarray(uv, np.float32).ravel())
    if mat: m.materials.append(mat)
    if smooth: m.polygons.foreach_set('use_smooth', [True] * len(m.polygons))
    o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); return o
def wall(name, a, b, z0, z1, mat, u0=0, u1=1, v0=0, v1=1, lean=0):
    """upright quad from a to b (left to right as seen by the viewer), texture part u0..u1"""
    a, b = np.array(a, float), np.array(b, float); d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]]) * lean
    return mesh(name, [(*a, z0), (*b, z0), (*(b + n), z1), (*(a + n), z1)], [(0, 1, 2, 3)], mat, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
def band(name, line, prof, mat, ulen, u0=0, smooth=True, v=None):
    """surface along a line: prof = [(offset to the left of the walking direction, z)], texture runs along it, ulen metres per full width"""
    L = np.array(line, float); d = np.gradient(L, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); n = np.stack([-d[:, 1], d[:, 0]], 1); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]
    P = np.array(prof, float); k = len(P); w = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; w = w / w[-1] if v is None else np.array(v)
    V = [(*(L[i] + n[i] * P[j, 0]), P[j, 1]) for i in range(len(L)) for j in range(k)]; F, U = [], []
    for i in range(len(L) - 1):
        for j in range(k - 1): F.append((i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1)); a, b = u0 + s[i] / ulen, u0 + s[i + 1] / ulen; U += [(a, w[j]), (b, w[j]), (b, w[j + 1]), (a, w[j + 1])]
    return mesh(name, V, F, mat, U, smooth)
def curve(pts, step=1.):
    """smooth line through points"""
    from scipy.interpolate import PchipInterpolator as I
    p = np.array(pts, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; t = np.linspace(0, s[-1], max(2, int(s[-1] / step)) + 1); return np.stack([I(s, p[:, 0])(t), I(s, p[:, 1])(t)], 1)
def struts(name, seg, mat):
    """many thin bars as one mesh; seg = (p, q, radius)"""
    p = np.array([s[0] for s in seg], float); q = np.array([s[1] for s in seg], float); r = np.array([np.broadcast_to(s[2], 2) for s in seg], float); d = q - p; d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    h = np.where(np.abs(d[:, 2:]) > .9, [[1., 0, 0]], [[0, 0, 1.]]); a = np.cross(d, h); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(d, a); c = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    V = np.stack([p + (a * x + b * y) * r[:, :1] for x, y in c] + [q + (a * x + b * y) * r[:, 1:] for x, y in c], 1).reshape(-1, 3); k = np.arange(len(seg))[:, None] * 8
    F = np.concatenate([k + np.array(f) for f in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]); return mesh(name, V, F, mat)
def box(name, c, s, mat, rot=0):
    x, y, z = np.array(s) / 2; o = mesh(name, [(i * x, j * y, k * z) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat); o.location = c; o.rotation_euler.z = rot; return o

# ---------- materials
def nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); o = t.nodes.new('ShaderNodeOutputMaterial'); return m, t, o
def N(t, kind, **k):
    n = t.nodes.new('ShaderNode' + kind)
    for a, b in k.items():
        if a[0] == '_': setattr(n, a[1:], b)
        else: n.inputs[int(a[1:]) if a[0] == 'i' and a[1:].isdigit() else a.replace('_', ' ')].default_value = b
    return n
def ln(t, a, b): t.links.new(a, b)
def mth(t, op, a, b=None, c=None):
    n = t.nodes.new('ShaderNodeMath'); n.operation = op
    for i, x in enumerate((a, b, c)):
        if x is None: continue
        if hasattr(x, 'links'): t.links.new(x, n.inputs[i])
        else: n.inputs[i].default_value = x
    return n.outputs[0]
def ramp(t, x, a, b, lo=0., hi=1.):
    n = t.nodes.new('ShaderNodeMapRange'); n.interpolation_type = 'SMOOTHSTEP'; t.links.new(x, n.inputs[0])
    for i, k in ((1, a), (2, b), (3, lo), (4, hi)): n.inputs[i].default_value = k
    return n.outputs[0]
def mix(t, f, a, b):
    n = t.nodes.new('ShaderNodeMix'); n.data_type = 'RGBA'
    for s, x in ((n.inputs[0], f), (n.inputs[6], a), (n.inputs[7], b)):
        if hasattr(x, 'links'): t.links.new(x, s)
        else: s.default_value = x if not isinstance(x, tuple) else (*x, 1)[:4]
    return n.outputs[2]
def noise(t, co, scale, det=4, rough=.5, dist=0): n = N(t, 'TexNoise', Scale=scale, Detail=det, Roughness=rough, Distortion=dist); t.links.new(co, n.inputs[0]); return n.outputs[0]
def photo(name, tex, emit=1., diff=0., tint=(1, 1, 1), alpha=False, sat=1.):
    """material from a photo cut-out: the photo's own light (emit) plus reaction to the lamps of the scene (diff)"""
    m, t, o = nodes(name); im = N(t, 'TexImage'); im.image = bpy.data.images.load(TEX + tex + '.png', check_existing=True); im.interpolation = 'Cubic'; hs = N(t, 'HueSaturation', Saturation=sat); ln(t, im.outputs[0], hs.inputs['Color'])
    mu = N(t, 'Mix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs[0].default_value = 1; ln(t, hs.outputs[0], mu.inputs[6]); mu.inputs[7].default_value = (*tint, 1); mu.clamp_result = False
    e = N(t, 'Emission', Strength=emit); ln(t, mu.outputs[2], e.inputs[0]); s = e.outputs[0]
    if diff:
        sc = N(t, 'VectorMath', _operation='SCALE'); ln(t, hs.outputs[0], sc.inputs[0]); sc.inputs['Scale'].default_value = diff; d = N(t, 'BsdfDiffuse'); ln(t, sc.outputs[0], d.inputs[0]); a = N(t, 'AddShader'); ln(t, s, a.inputs[0]); ln(t, d.outputs[0], a.inputs[1]); s = a.outputs[0]
    if alpha: x = N(t, 'MixShader'); tr = N(t, 'BsdfTransparent'); ln(t, im.outputs[1], x.inputs[0]); ln(t, tr.outputs[0], x.inputs[1]); ln(t, s, x.inputs[2]); s = x.outputs[0]
    ln(t, s, o.inputs[0]); return m
def plain(name, col, rough=.8, emit=0, ecol=None, var=.0, scale=1., ribs=0, metal=0.):
    m, t, o = nodes(name); p = N(t, 'BsdfPrincipled', Roughness=rough, Metallic=metal); p.inputs['Base Color'].default_value = (*col, 1); ln(t, p.outputs[0], o.inputs[0]); g = N(t, 'TexCoord')
    if var or ribs:
        c = (*col, 1)
        if var: n = noise(t, g.outputs['Object'], scale, 6, .65); c = mix(t, ramp(t, n, .3, .7), tuple(np.array(col) * (1 - var)), tuple(np.minimum(np.array(col) * (1 + var), 1)))
        if ribs:
            sx = N(t, 'SeparateXYZ'); ln(t, g.outputs['Object'], sx.inputs[0]); w = mth(t, 'SINE', mth(t, 'MULTIPLY', mth(t, 'ADD', sx.outputs[0], sx.outputs[1]), 6.2832 / ribs)); c = mix(t, ramp(t, w, -.6, .6), mix(t, .4, c, (0, 0, 0)), c)
        ln(t, c, p.inputs['Base Color'])
    if emit: p.inputs['Emission Color'].default_value = (*(ecol or col), 1); p.inputs['Emission Strength'].default_value = emit
    return m
def glow(name, col, k): m, t, o = nodes(name); e = N(t, 'Emission', Strength=k); e.inputs[0].default_value = (*col, 1); ln(t, e.outputs[0], o.inputs[0]); return m

def slab(size=(8., 7.2), rad=2.5, wob=.55, seed=5, n=1024, ext=12.):
    """shape of the flat concrete slab the car stands on: distance to its edge (metres, > 0 on the slab) as an image, and the outline as polygon"""
    x = (np.arange(n) + .5) / n * 2 * ext - ext; X, Y = np.meshgrid(x, x); qx, qy = np.abs(X) - size[0] + rad, np.abs(Y) - size[1] + rad; d = -(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rad)
    d = d + wob * 4 * (fbm(X * .22, Y * .22, seed, 7, .52) - .5); m = (d > 0).astype(np.uint8); c = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len); c = cv2.approxPolyDP(c, 2.2, True)[:, 0]; im = bpy.data.images.new('sdf', n, n, alpha=False, float_buffer=True); im.colorspace_settings.name = 'Non-Color'
    k = np.clip(d / 6 + .5, 0, 1).astype(np.float32); im.pixels.foreach_set(np.dstack([k, k, k, np.ones_like(k)]).ravel()); im.update(); im.pack(); return im, ext, [((p[0] + .5) / n * 2 * ext - ext, (p[1] + .5) / n * 2 * ext - ext) for p in c]
def ground(sdf, ext, water_tint=(.012, .018, .028), conc=(.21, .21, .2), power=3., puddle=.14, ripple=.0015, rough_w=.0, wet=1., top=.97, mirror=(.97, .985, 1)):
    """one plane: wet concrete slab in still water"""
    m, t, o = nodes('ground'); g = N(t, 'NewGeometry'); P = g.outputs['Position']; sx = N(t, 'SeparateXYZ'); ln(t, P, sx.inputs[0]); u, v = sx.outputs[0], sx.outputs[1]
    mp = N(t, 'Mapping'); mp.inputs['Scale'].default_value = (.5 / ext,) * 3; mp.inputs['Location'].default_value = (.5, .5, 0); ln(t, P, mp.inputs[0]); im = N(t, 'TexImage', _interpolation='Cubic', _extension='EXTEND'); im.image = sdf; ln(t, mp.outputs[0], im.inputs[0]); d = mth(t, 'MULTIPLY', mth(t, 'SUBTRACT', im.outputs[0], .5), 6)
    big = noise(t, P, .45, 5, .55, .3); mid = noise(t, P, 1.3, 6, .6); fine = noise(t, P, 14, 8, .7); grit = noise(t, P, 90, 6, .75); vf = noise(t, P, 330, 3, .7)
    h = mth(t, 'ADD', mth(t, 'ADD', mth(t, 'MULTIPLY', mth(t, 'SUBTRACT', big, .5), 1.15), mth(t, 'MULTIPLY', mth(t, 'SUBTRACT', mid, .5), .34)), mth(t, 'MULTIPLY', mth(t, 'SUBTRACT', fine, .5), .10)); h = mth(t, 'ADD', h, .32 - puddle)
    def joint(x, step, w):
        a = mth(t, 'ABSOLUTE', mth(t, 'SUBTRACT', mth(t, 'FRACT', mth(t, 'DIVIDE', x, step)), .5)); return ramp(t, mth(t, 'MULTIPLY', a, step), w * .4, w)
    wob = mth(t, 'MULTIPLY', mth(t, 'SUBTRACT', fine, .5), .02); j = mth(t, 'MINIMUM', joint(mth(t, 'ADD', u, wob), 5.2, .014), joint(mth(t, 'ADD', v, wob), 4.1, .014))
    warp = N(t, 'VectorMath', _operation='ADD'); ln(t, P, warp.inputs[0]); wn = N(t, 'TexNoise', Scale=1.1, Detail=5); ln(t, P, wn.inputs[0]); ln(t, wn.outputs[1], warp.inputs[1]); vo = N(t, 'TexVoronoi', _feature='DISTANCE_TO_EDGE', Scale=.36); ln(t, warp.outputs[0], vo.inputs[0])
    crack = mth(t, 'MAXIMUM', ramp(t, vo.outputs[0], .0015, .006), ramp(t, mid, .46, .54)); line = mth(t, 'MINIMUM', j, crack)
    pud = mth(t, 'MULTIPLY', ramp(t, h, .02, -.03), wet); edge = ramp(t, d, 1.5, .1)        # standing water; the slab gets wetter towards its edge
    damp = mth(t, 'MULTIPLY', mth(t, 'MAXIMUM', ramp(t, h, .24, .0), edge), wet)
    alb = mix(t, ramp(t, mid, .3, .7), tuple(np.array(conc) * .82), tuple(np.array(conc) * 1.12)); st2 = noise(t, P, 5.5, 9, .72, .4); alb = mix(t, mth(t, 'MULTIPLY', ramp(t, st2, .48, .62), .65), alb, tuple(np.array(conc) * .45)); alb = mix(t, mth(t, 'MULTIPLY', ramp(t, st2, .42, .3), .4), alb, tuple(np.array(conc) * 1.45)); alb = mix(t, mth(t, 'MULTIPLY', ramp(t, grit, .5, .66), .6), alb, tuple(np.array(conc) * 1.9)); alb = mix(t, mth(t, 'MULTIPLY', ramp(t, vf, .55, .7), .6), alb, tuple(np.array(conc) * .35))
    alb = mix(t, mth(t, 'MULTIPLY', ramp(t, fine, .6, .75), .5), alb, tuple(np.array(conc) * np.array([.62, .55, .45]))); alb = mix(t, mth(t, 'MULTIPLY', damp, .5), alb, tuple(np.array(conc) * .2)); alb = mix(t, line, tuple(np.array(conc) * .12), alb)
    bh = mth(t, 'ADD', mth(t, 'MULTIPLY', grit, .5), mth(t, 'ADD', mth(t, 'MULTIPLY', vf, .3), mth(t, 'MULTIPLY', line, .8))); bp = N(t, 'Bump', Strength=.5, Distance=.006); ln(t, bh, bp.inputs['Height'])
    b = N(t, 'BsdfPrincipled'); b.inputs['IOR'].default_value = 1.4; ln(t, alb, b.inputs['Base Color']); ln(t, ramp(t, damp, .0, 1., .7, .34), b.inputs['Roughness']); ln(t, bp.outputs[0], b.inputs['Normal'])
    # water: dark body + mirror, mirror share rises towards grazing angles (a little stronger than physical, as in the long-exposure photos)
    lw = N(t, 'LayerWeight', Blend=.5); f = mth(t, 'ADD', .02, mth(t, 'MULTIPLY', mth(t, 'POWER', lw.outputs[1], power), top - .02)); rp = N(t, 'TexNoise', Scale=.9, Detail=3); st = N(t, 'Mapping'); st.inputs['Scale'].default_value = (1, 1.6, 1); ln(t, P, st.inputs[0]); ln(t, st.outputs[0], rp.inputs[0])
    bw = N(t, 'Bump', Strength=1., Distance=ripple); ln(t, rp.outputs[0], bw.inputs['Height']); gl = N(t, 'BsdfGlossy', Roughness=rough_w); ln(t, bw.outputs[0], gl.inputs['Normal']); gl.inputs[0].default_value = (*mirror, 1)
    df = N(t, 'BsdfDiffuse'); ln(t, mix(t, ramp(t, d, -2.6, .1), water_tint, mix(t, .35, alb, tuple(np.array(conc) * .2))), df.inputs[0]); w = N(t, 'MixShader'); ln(t, f, w.inputs[0]); ln(t, df.outputs[0], w.inputs[1]); ln(t, gl.outputs[0], w.inputs[2])
    x = N(t, 'MixShader'); ln(t, mth(t, 'MAXIMUM', pud, ramp(t, d, .03, -.03)), x.inputs[0]); ln(t, b.outputs[0], x.inputs[1]); ln(t, w.outputs[0], x.inputs[2]); ln(t, x.outputs[0], o.inputs[0]); return m

# ---------- things
def pylon(pos, h=36, w=7, rot=0, mat=None, arms=((.63, .23), (.77, .21), (.91, .15)), arch=True, r=.075, horns=True, slim=False):
    """lattice tower; returns the arm tips (world) for the wires"""
    S = []; W = lambda z: np.interp(z, [0, .6 * h, h * .95], [w, w * (.24 if not slim else .45), w * (.15 if not slim else .3)]); cor = [(1, 1), (-1, 1), (-1, -1), (1, -1)]; pt = lambda i, z: np.array([cor[i % 4][0] * W(z) / 2, cor[i % 4][1] * W(z) / 2, z])
    z = 0; lev = [0]
    while z < h * .95 - .3: z = min(h * .95, z + max(W(z) * (.95 if not slim else 1.1), 1.1)); lev.append(z)
    for i in range(4):
        S += [(pt(i, 0), pt(i, .6 * h), r * 1.7), (pt(i, .6 * h), pt(i, .95 * h), r * 1.3), (pt(i, .95 * h), (0, 0, h), r)]
        for k, (a, b) in enumerate(zip(lev, lev[1:])):
            if k == 0 and arch:      # portal at the foot
                m = (pt(i, b) + pt(i + 1, b)) / 2; S += [(pt(i, b), pt(i + 1, b), r)]
                for s, e in ((i, i + 1), (i + 1, i)): p1 = pt(s, b * .55) * .8 + pt(e, b * .55) * .2; S += [(pt(s, 0), p1, r), (p1, pt(s, b) * .62 + pt(e, b) * .38, r), (pt(s, b * .5), p1, r * .7), (pt(s, b * .78), pt(s, b * .8) * .77 + pt(e, b * .8) * .23, r * .7), (p1, pt(s, b), r * .7)]
                continue
            S += [(pt(i, a), pt(i + 1, b), r * .75), (pt(i + 1, a), pt(i, b), r * .75)]
            if k % 2 == 0 or b - a > 2: S.append((pt(i, b), pt(i + 1, b), r * .75))
            if b - a > 3: q = (pt(i, a) + pt(i + 1, b)) / 2; c = [(pt(i, a) + q) / 2, (pt(i + 1, a) + q) / 2, (pt(i, b) + q) / 2, (pt(i + 1, b) + q) / 2]; S += [(c[0], pt(i, (a + b) / 2), r * .5), (c[2], pt(i, (a + b) / 2), r * .5), (c[1], pt(i + 1, (a + b) / 2), r * .5), (c[3], pt(i + 1, (a + b) / 2), r * .5)]
    tips = []
    for lv, ln_ in arms:
        z0 = lv * h; z1 = z0 + h * .035; L = ln_ * h
        for s in (-1, 1):
            tip = np.array([s * L, 0, z0 + h * .005]); b = [np.array([s * W(z0) / 2, y * W(z0) / 2, z0]) for y in (-1, 1)] + [np.array([s * W(z1) / 2, y * W(z1) / 2, z1]) for y in (-1, 1)]; S += [(q, tip, r) for q in b]; n = 6; pr = b
            for k in range(1, n):
                q = [x + (tip - x) * k / n for x in b]; S += [(q[0], q[1], r * .6), (q[0], q[2], r * .6), (q[1], q[3], r * .6), (pr[0], q[1], r * .55), (pr[2], q[0], r * .55), (pr[3], q[1], r * .55)]; pr = q
            for f in ((1., .62) if L > 5 else (1.,)):
                a = np.array([s * L * f, 0, z0]); e = a - [0, 0, h * .035]; S.append((a, e, r * 1.1)); tips.append(e)
    if horns:
        z0 = arms[-1][0] * h
        for s in (-1, 1): e = np.array([s * arms[-1][1] * h * .8, 0, h * 1.0]); S += [(np.array([s * W(z0) / 2, 0, z0 + h * .03]), e, r * .8), (np.array([s * arms[-1][1] * h * .62, 0, z0 + h * .01]), e, r * .8), (np.array([s * arms[-1][1] * h * .95, 0, z0]), e, r * .7)]; tips.append(e)
    c, s = math.cos(rot), math.sin(rot); R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]); pos = np.array(pos, float); struts('pylon', [(R @ np.array(a) + pos, R @ np.array(b) + pos, k) for a, b, k in S], mat); return [R @ x + pos for x in tips]
def wires(pairs, mat, r=.035, sag=.035, n=28):
    S = []
    for a, b in pairs:
        a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b - a); s = np.linspace(0, 1, n + 1); p = a + (b - a) * s[:, None]; p[:, 2] -= 4 * sag * L * s * (1 - s); S += [(p[i], p[i + 1], r) for i in range(n)]
    return struts('wires', S, mat)
def railing(line, z, mat, h=1.1, bar=.16, r=.012, z1=None):
    L = np.array(line, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]; z1 = z if z1 is None else z1; at = lambda t: np.array([np.interp(t, s, L[:, 0]), np.interp(t, s, L[:, 1]), z + (z1 - z) * t / s[-1]]); S = []; T = np.arange(0, s[-1], bar)
    for k, t in enumerate(T): p = at(t); S.append((p + [0, 0, .1 if k % 12 else 0], p + [0, 0, h], r if k % 12 else r * 2.2))
    for a, b in zip(T[::6], list(T[6::6]) + [s[-1]]): S += [(at(a) + [0, 0, q], at(b) + [0, 0, q], r * 1.8) for q in (.1, h)]
    return struts('rail', S, mat)
def tree(pos, h, mat, seed=0, leaf=None, spread=.55, depth=7, leaves=0, up=.25):
    """bare tree, thin twigs; leaves = share of twig ends with a small leaf"""
    g = np.random.default_rng(seed); S = []; E = []
    def grow(p, d, l, r, k):
        n = 3; q = p
        for i in range(n): d = d + g.normal(0, .09, 3) + [0, 0, up * .12]; d /= np.linalg.norm(d); e = q + d * l / n; S.append((q, e, (r * (1 - i * .1), r * (1 - (i + 1) * .1)))); q = e
        if k == 0: E.append(q); return
        for _ in range(g.integers(2, 4 if k > 1 else 5)):
            a = g.normal(0, 1, 3); a -= d * (a @ d); a /= np.linalg.norm(a); nd = d + a * spread * g.uniform(.6, 1.25); grow(q, nd / np.linalg.norm(nd), l * g.uniform(.66, .86), r * .64, k - 1)
    pos = np.array(pos, float); grow(pos, np.array([g.normal(0, .06), g.normal(0, .06), 1.]), h * .2, h * .011, depth - 1); struts('tree', S, mat)
    if leaf and leaves: cards('leaves', np.array([e for e in E if g.random() < leaves]), (.05, .13), leaf, g)
def cards(name, P, size, mat, g=rng, flat=0.):
    """small leaf quads at points P"""
    n = len(P); a = g.normal(0, 1, (n, 3)); a[:, 2] *= 1 - flat; a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(a, g.normal(0, 1, (n, 3))); b /= np.linalg.norm(b, axis=1, keepdims=True); s = g.uniform(*size, (n, 1)); c = s * .45
    V = np.stack([P - b * s, P + a * c, P + b * s, P - a * c], 1).reshape(-1, 3); return mesh(name, V, np.arange(4 * n).reshape(-1, 4), mat)
def shrub(pos, r, mat, seed=0, n=2600, size=(.06, .16), h=1.):
    """leafy bush: leaf quads on lumps"""
    g = np.random.default_rng(seed); k = 9; C = g.normal(0, .42, (k, 3)) * r; C[:, 2] = np.abs(C[:, 2]) * h + r * .35; R = g.uniform(.35, .7, k) * r; i = g.integers(0, k, n); d = g.normal(0, 1, (n, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True); P = C[i] + d * (R[i] * g.uniform(.55, 1.12, n))[:, None]; P[:, 2] = np.maximum(P[:, 2], 0)
    return cards('shrub', P + np.array(pos), size, mat, g)
def reeds(pts, mat, h=(1.2, 2.2), n=30, seed=1, r=.012, spread=.4):
    g = np.random.default_rng(seed); S = []
    for p in pts:
        for _ in range(n): a = np.array(p, float) + [*g.normal(0, spread, 2), 0]; l = g.uniform(*h); b = a + [g.normal(0, .12) * l, g.normal(0, .12) * l, l * .65]; c = b + [g.normal(0, .3) * l, g.normal(0, .3) * l, l * .3]; S += [(a, b, r), (b, c, (r, r * .25))]
    return struts('reeds', S, mat)
def palm(pos, h, mat, leaf, seed=0, n=46, L=2.6):
    g = np.random.default_rng(seed); p = np.array(pos, float); top = p + [g.normal(0, .3), g.normal(0, .3), h]; struts('trunk', [(p, top, (.24, .2))], mat); V, F = [], []
    for i in range(n):
        az = g.uniform(0, 6.283); el = g.uniform(-.7, 1.35); d = np.array([math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)]); side = np.array([-math.sin(az), math.cos(az), 0]); q = top.copy(); l = L * g.uniform(.8, 1.1); m = 12
        for k in range(m):
            t = (k + 1) / m; e = q + d * l / m; d = d + [0, 0, -.13]; d /= np.linalg.norm(d); w = .55 * math.sin(math.pi * min(1, t * .85 + .12)) * l / 2.6
            for s in (-1, 1): a = e + side * s * w + d * w * .55 - [0, 0, w * .35]; b = len(V); V += [q, e, a]; F.append((b, b + 1, b + 2))
            q = e
    return mesh('palm', V, F, leaf)
def lamp(pos, h, mat, head, arm=(1.2, 0), col=(1, .62, .28), power=300, r=.1):
    p = np.array(pos, float); t = p + [0, 0, h]; e = t + [*arm, .25]; struts('post', [(p, t, (.08, .05)), (t, e, .035)], mat); bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=e - [0, 0, .06], segments=16, ring_count=8); o = bpy.context.object; o.data.materials.append(head); o.scale.z = .5
    if power: light(e - [0, 0, .25], col, power, .12)
    return e
def light(pos, col, power, r=.15, spot=None, to=None):
    l = bpy.data.lights.new('l', 'SPOT' if spot else 'POINT'); l.color = col; l.energy = power; l.shadow_soft_size = r; o = bpy.data.objects.new('l', l); o.location = pos; bpy.context.scene.collection.objects.link(o)
    if spot: l.spot_size = spot; l.spot_blend = .6; o.rotation_euler = (Vector(to) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    return o

# ---------- sky
def dirs(w=4096):
    h = w // 2; a = ((np.arange(w) + .5) / w - .5) * 2 * np.pi; e = (.5 - (np.arange(h) + .5) / h) * np.pi; ca, sa = np.cos(a)[None].astype(np.float32), np.sin(a)[None].astype(np.float32); ce, se = np.cos(e)[:, None].astype(np.float32), np.sin(e)[:, None].astype(np.float32)
    return np.dstack([ca * ce, -sa * ce, np.repeat(se, w, 1)]), (np.degrees(e)[:, None] * np.ones((1, w))).astype(np.float32), None
def fbm(x, y, seed=0, octv=7, gain=.5, lac=2.03):
    g = np.random.default_rng(seed); s = 0; k = 1; tot = 0
    for i in range(octv):
        t = g.random((256, 256)).astype(np.float32); f = lac ** i; X = (x * f + g.uniform(0, 256)) % 256; Y = (y * f + g.uniform(0, 256)) % 256; t = np.pad(t, ((0, 2), (0, 2)), mode='wrap'); s = s + k * cv2.remap(t, X.astype(np.float32), Y.astype(np.float32), cv2.INTER_CUBIC); tot += k; k *= gain
    return s / tot
def world(img, path):
    """img: linear RGB float, laid out by dirs()"""
    h, w = img.shape[:2]; im = bpy.data.images.new('sky', w, h, alpha=False, float_buffer=True); im.colorspace_settings.name = 'Linear Rec.709'; im.pixels.foreach_set(np.dstack([np.clip(img, 0, None), np.ones((h, w))])[::-1].astype(np.float32).ravel()); im.update(); im.pack()
    t = bpy.context.scene.world.node_tree; t.nodes.clear(); e = t.nodes.new('ShaderNodeTexEnvironment'); e.image = im; e.interpolation = 'Cubic'; b = t.nodes.new('ShaderNodeBackground'); o = t.nodes.new('ShaderNodeOutputWorld'); t.links.new(e.outputs[0], b.inputs[0]); t.links.new(b.outputs[0], o.inputs[0])

# ---------- output
_merged = {}
def read_exr(path):
    if path in _merged: return _merged[path]
    im = bpy.data.images.load(path); im.colorspace_settings.name = 'Non-Color'; w, h = im.size; a = np.empty(w * h * im.channels, np.float32); im.pixels.foreach_get(a); return a.reshape(h, w, -1)[::-1, :, :3].copy()      # linear RGB, top row first
def camera(): o = kit.pano_cam(); o.rotation_euler.z += A; return o
def proxy(objs, path, extra=()):
    """walls and banks as given + their mirror images below the water (that is where reflections really are), turned into the car's frame"""
    R = Matrix.Rotation(-A, 4, 'Z'); keep = []
    for o, mir, *up in objs:
        for s in (1, -1) if mir else (1,):
            m = o.data.copy(); m.transform(o.matrix_world); m.materials.clear()
            if up: zt = max(v.co.z for v in m.vertices)      # taller stand-in: what shows just above a wall stays attached to it instead of being doubled on the sky behind
            for v in m.vertices if up else ():
                if v.co.z > zt - .3: v.co.z += up[0]
            if s < 0: m.transform(Matrix.Diagonal((1, 1, -1, 1)))
            m.transform(R); b = bmesh.new(); b.from_mesh(m); eye = Vector((0, 0, 1.5)); bmesh.ops.recalc_face_normals
            for f in b.faces:
                f.normal_update()
                if f.normal.dot(eye - f.calc_center_median()) < 0: f.normal_flip()
            b.to_mesh(m); b.free(); q = bpy.data.objects.new('proxy', m); bpy.context.scene.collection.objects.link(q); keep.append(q)
    kit.export_proxy(keep, path); print('proxy triangles', sum(len(p.vertices) - 2 for q in keep for p in q.data.polygons))
    for q in keep: bpy.data.objects.remove(q)
def ring(pts, z0=1.5, z1=26.):
    """tall stand-in just behind the walls: everything above them (pylons, trees, sky) moves with their upper edge, so nothing appears twice when the camera moves"""
    p = np.array(pts, float); n = len(p); o = mesh('ring', [(*q, z) for q in p for z in (z0, z1)], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n - 1)]); o.hide_render = True; return o
def skirt(gp, rmax=60.):
    """water around the slab: starts flat at its edge, then falls a little less steeply than the rays from the eye, so a camera outside or high above sees water there and not the slab a second time"""
    p = np.array(gp, float); r = np.linalg.norm(p, axis=1); T = np.r_[1., 1.05, np.geomspace(1.12, 9, 14)]; V = []; n = len(p)
    for t in T: q = p * np.minimum(t, rmax / r)[:, None]; tt = np.linalg.norm(q, axis=1) / r; z = np.where(tt <= 1.051, 0, 1.5 - 1.5 * (tt / 1.05) ** .66); V += [(*a, b) for a, b in zip(q, z)]
    o = mesh('skirt', V, [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(T) - 1) for i in range(n)]); o.hide_render = True; return o
def pano_xy(d, w):
    """picture position (pixel) of a direction in the scene frame"""
    v = to_app(d); n = math.sqrt(sum(c * c for c in v)); return (math.atan2(-v[0], v[2]) / 2 / math.pi + .5) * w, (.5 - math.asin(v[1] / n) / math.pi) * w / 2
def flare(img, d, col, size, k, star=0.):
    """glare around a lamp, img linear RGB"""
    h, w = img.shape[:2]; x, y = pano_xy(d, w); R = int(size * w / 360 * 7); xs = np.arange(int(x) - R, int(x) + R + 1); ys = np.arange(max(0, int(y) - R), min(h, int(y) + R + 1)); X, Y = np.meshgrid(xs - x, ys - y); r = np.hypot(X, Y) / (size * w / 360); g = k * (np.exp(-r * r * 2.) * 1.5 + .16 / (1 + r * r * 1.6) * np.clip(1 - r / 7, 0, 1) ** 2)
    if star:
        a = np.arctan2(Y, X)
        for q in range(4): g += k * star * np.exp(-(np.abs(np.sin(a - q * np.pi / 4 - .2)) * r * 9) ** 2) * np.exp(-r * .8) * (r > .2)
    img[np.ix_(ys, xs % w)] += g[..., None] * np.array(col)
if os.environ.get('DRY'):      # build only, to find mistakes without waiting for the render lock
    def _dry(*a, **k): print('built', len(bpy.data.objects), 'objects', sum(len(m.polygons) for m in bpy.data.meshes), 'faces'); sys.exit()
    kit.render = _dry
if os.environ.get('REGION'):      # REGION=x0,x1,y0,y1 (pixels, top left origin): render only this part and put it into the last full render
    _full = kit.render
    def _part(path, w=1024, spp=24, exr=True, **k):
        x0, x1, y0, y1 = (int(v) for v in os.environ['REGION'].split(',')); r = bpy.context.scene.render; h = w // 2; r.use_border = True; r.use_crop_to_border = False; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0 / w, x1 / w, 1 - y1 / h, 1 - y0 / h
        old = np.load(path + '_final.npy').astype(np.float32) if os.path.exists(path + '_final.npy') else read_exr(path + '_final.exr'); assert old.shape[1] == w      # r_final.exr = copy of the full render
        if not os.environ.get('MERGE'): _full(path + '_part', w, spp, exr=True)      # MERGE=1: part is rendered already
        new = read_exr(path + '_part.exr'); m = np.zeros((h, w), np.float32); m[y0 + 3:y1 - 3, x0 + 3:x1 - 3] = 1; m = cv2.GaussianBlur(m, (0, 0), 1.2)[..., None]; out = (old * (1 - m) + new * m).astype(np.float32)
        _merged[path + '.exr'] = out; np.save(path + '_final.npy', out.astype(np.float16))
    kit.render = _part
if os.environ.get('KEEP'):      # no rendering: only new geometry, finishing and place.json from the last render
    kit.render = lambda *a, **k: None
