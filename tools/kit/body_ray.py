"""body_ray.py out.png "id,id" view[:opts] ... : quick ray-traced look (embree, a few seconds). opts: g grey paint, s stripes, z zebra only, + only the part; views as in body_shot.py"""
import sys, json, re, numpy as np, cv2; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); import body_lib as L, os, struct
from embreex import rtcore_scene as rs; from embreex.mesh_construction import TriangleMesh
src = open(L.R + 'tools/kit/body_shot.py').read(); exec(src[src.index('V = {'):src.index('class H(')])
COL = {'paint': (.012, .012, .014, 1), 'trim': (.02, .02, .021, .25), 'gap': (.004, .004, .004, 0), 'chrome': (.75, .76, .78, 2), 'lens': (.6, .65, .7, .8), 'amber': (.8, .22, .01, .5), 'plate': (.7, .7, .68, .1), 'tail': (.35, .012, .01, .6), 'tailamber': (.6, .2, .03, .6), 'tailclear': (.6, .62, .62, .8), 'tailred': (.2, .006, .006, .3), 'glass': (.02, .025, .03, 1), 'mirror': (.6, .65, .7, 2), 'tyre': (.02, .02, .02, .05), 'rim': (.45, .46, .48, .6), 'carbon': (.02, .02, .022, .9), 'lip': (.012, .012, .013, .5), 'steelbolt': (.2, .2, .2, .5), 'soot': (.012, .011, .01, .05), 'interior': (.05, .05, .05, .05), 'lighttex': (.25, .25, .26, .5), 'badge': (.3, .35, .5, .5), 'mesh': (.02, .02, .02, .3)}
def loadkit(id):
    b = open(L.KIT + id + '.glb', 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); d = b[28 + n:]; o = []; C = {5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    def A(i): a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; k = {'SCALAR': 1, 'VEC3': 3}[a['type']]; t = np.dtype(C[a['componentType']]); return np.frombuffer(d[v.get('byteOffset', 0):][:t.itemsize * k * a['count']], t).reshape(-1, k)
    for nd in j['nodes']:
        for p in j['meshes'][nd['mesh']]['primitives']: o.append((nd['name'], j['materials'][p['material']]['name'], A(p['attributes']['POSITION']).astype(float)[:, [0, 2, 1]] * [1, -1, 1], A(p['indices']).reshape(-1, 3).astype(int), A(p['attributes']['NORMAL']).astype(float)[:, [0, 2, 1]] * [1, -1, 1]))
    return o, json.load(open(L.KIT + id + '.json'))
def scene(ids, only=False, extra=None):
    T, N, M, rep = [], [], [], set(); names = list(COL)
    K = []
    for i in ids: o, j = loadkit(i); K += o; rep |= set(j['replaces'])
    if not only: K += [(n, m, P, F, Q) for (n, m), (P, F, Q) in L.car().items() if n not in rep and n.split('__')[0] not in rep]
    for n, m, P, F, Q in K: T.append(P[F]); N.append(Q[F]); M.append(np.full(len(F), names.index(m) if m in names else 0))
    T, N, M = map(np.concatenate, (T, N, M)); s = rs.EmbreeScene(); TriangleMesh(s, T.astype(np.float32)); return s, T, N, M
def env(d, mode):
    az = np.arctan2(d[:, 0], -d[:, 1]); el = np.arcsin(np.clip(d[:, 2], -1, 1))
    if mode == 's': c = np.where(el > -.05, .04 + .9 * ((np.sin(el * 38) > .35) | (np.sin(az * 16) > .92)), .10 + .12 * (np.sin(el * 38) > .5)); return np.repeat(c[:, None], 3, 1)
    sm = lambda a, b, x: L.ss(a, b, x); c = .20 + .35 * sm(-.05, .5, el); c = c + 1.6 * sm(.55, .62, el) * (1 - sm(.95, 1.02, el)) * (np.abs(((az * 3 / np.pi) % 1) - .5) < .38) + .9 * sm(.10, .13, el) * (1 - sm(.22, .25, el)); g = .30 * np.exp(np.minimum(el, 0) * 1.2); c = np.where(el < 0, g, c); return c[:, None] * np.array([1, 1.01, 1.03])
def render(sc, pos, at, fov, mode='', grey=False, W=800, H=500):
    s, T, N, M = sc; f = lambda p: np.array([p[0], -p[2], p[1]], float); o, t = f(pos), f(at); w = L.unit(t - o); u = L.unit(np.cross(w, [0, 0, 1])); v = np.cross(u, w); k = np.tan(np.radians(fov) / 2); ss_ = 2 if W * H < 5e5 else 1; W2, H2 = W * ss_, H * ss_; x, y = np.meshgrid((np.arange(W2) + .5) / W2 * 2 - 1, 1 - (np.arange(H2) + .5) / H2 * 2); d = L.unit(w + (x.reshape(-1, 1) * u * W / H + y.reshape(-1, 1) * v) * k); O = np.tile(o, (len(d), 1))
    def trace(O, d): r = s.run(O.astype(np.float32), d.astype(np.float32), output=True, query='INTERSECT'); return r['primID'], r['u'].astype(float), r['v'].astype(float), r['tfar'].astype(float)
    def shade(O, d, depth):
        p, a, b, tf = trace(O, d); m = p >= 0; C = env(d, mode); gm = ~m & (d[:, 2] < 0) & (O[:, 2] > 0)
        if gm.any():
            tg = -O[gm, 2] / d[gm, 2]; q = O[gm] + d[gm] * tg[:, None]; oc = np.zeros(gm.sum())
            if depth == 0:
                for h in ((0, 0, 1), (.6, 0, .8), (-.6, 0, .8), (0, .6, .8), (0, -.6, .8)): oc += s.run((q + [0, 0, .003]).astype(np.float32), np.tile(np.float32(h), (len(q), 1)), query='DISTANCE') > 1.5
                C[gm] = (.05 + .30 * oc[:, None] / 5) * np.exp(-tg[:, None] / 40)
            else: C[gm] = .16
        if not m.any(): return C
        i = p[m]; a, b = a[m][:, None], b[m][:, None]; n = L.unit(N[i, 0] * (1 - a - b) + N[i, 1] * a + N[i, 2] * b); dd = d[m]; P = O[m] + dd * tf[m][:, None]; ng = L.unit(np.cross(T[i, 1] - T[i, 0], T[i, 2] - T[i, 0])); back = (ng * dd).sum(1) > 0; ng[back] *= -1; n[(n * dd).sum(1) > 0] -= 2 * ((n * dd).sum(1)[(n * dd).sum(1) > 0])[:, None] * dd[(n * dd).sum(1) > 0]; n = L.unit(n)
        c = np.array([COL[k] for k in COL])[M[i]]; base = c[:, :3].copy(); 
        if grey: base[M[i] == 0] = (.16, .165, .175)
        occ = np.zeros(len(P)); hs = [(0, 0, 1), (.8, 0, .6), (-.8, 0, .6), (0, .8, .6), (0, -.8, .6), (.55, .55, .63), (-.55, -.55, .63), (.55, -.55, .63), (-.55, .55, .63)] if depth == 0 else [(0, 0, 1)]
        z = np.where(n[:, 2:] >= 0, 1., -1.); q1 = -1 / (z + n[:, 2:]); q2 = n[:, :1] * n[:, 1:2] * q1; t1 = np.concatenate([1 + z * n[:, :1] ** 2 * q1, z * q2, -z * n[:, :1]], 1); t2 = np.concatenate([q2, z + n[:, 1:2] ** 2 * q1, -n[:, 1:2]], 1); lit = np.zeros(len(P))
        for h in hs: r = t1 * h[0] + t2 * h[1] + n * h[2]; fr = s.run((P + ng * .001).astype(np.float32), r.astype(np.float32), query='DISTANCE') > .8; lit += fr * h[2] * (.35 + .65 * np.clip(r[:, 2] + .3, 0, 1.3)) / sum(k[2] for k in hs)
        col = base * lit[:, None] * 1.25
        rf = dd - 2 * (dd * n).sum(1)[:, None] * n; ca = np.clip(-(dd * n).sum(1), 0, 1); F = .05 + .95 * (1 - ca) ** 5; F = np.where(c[:, 3] >= 2, .8, F * np.minimum(c[:, 3], 1)); g = F > .002
        if depth < 2 and g.any(): col[g] += F[g][:, None] * shade((P + ng * .0008)[g], L.unit(rf[g]), depth + 1) * np.where(M[i][g] == 3, 1, 1.5)[:, None]
        C[m] = col; return C
    I = np.concatenate([shade(O[k:k + 200000], d[k:k + 200000], 0) for k in range(0, len(d), 200000)]).reshape(H2, W2, 3); I = I.reshape(H, ss_, W, ss_, 3).mean((1, 3)); I = I * 1.5; I = np.clip((I * (2.51 * I + .03)) / (I * (2.43 * I + .59) + .14), 0, 1) ** (1 / 2.2); return (I[..., ::-1] * 255).astype(np.uint8)
if __name__ == '__main__':
    out, ids, *views = sys.argv[1:]; only = ids.startswith('+'); sc = scene([] if ids == '-' else ids.lstrip('+').split(','), only); ims = []
    for v in views: v, *o = v.split(':'); pos, at, fov = V[v] if v in V else eval(v); ims.append(render(sc, pos, at, fov, 's' if 's' in o else '', 'g' in o))
    n = 2 if len(ims) > 1 else 1; ims += [np.zeros_like(ims[0])] * (-len(ims) % n); cv2.imwrite(out, np.vstack([np.hstack(ims[k:k + n]) for k in range(0, len(ims), n)]))
