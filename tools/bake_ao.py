"""How much light reaches each vertex, for both models together -> attribute _AO in static/models/*.glb. Runs after build_models.py."""
import json, re, struct, sys, os, numpy as np
from embreex import rtcore_scene as rs
from embreex.mesh_construction import TriangleMesh
R = os.environ.get('MODEL_ROOT',os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/'; N = 64; REACH = .55
CT = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
OPEN = re.compile(r'^(hood|roof|windscreen|rear-window|underbody-shield|badges__front|glass|windscreen__glass|rear-window__glass)')   # moves away or lets light through
def load(p):
    b = open(p, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; return json.loads(b[20:20 + n]), bytearray(b[28 + n:])
def read(g, d, i):
    a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]; t = np.dtype(CT[a['componentType']]); k = NC[a['type']]; o = v.get('byteOffset', 0) + a.get('byteOffset', 0); s = v.get('byteStride') or t.itemsize * k
    assert s == t.itemsize * k; return np.frombuffer(bytes(d[o:o + s * a['count']]), t).reshape(-1, k)
def mat(n):
    if 'matrix' in n: return np.array(n['matrix']).reshape(4, 4).T
    m = np.eye(4); x, y, z, w = n.get('rotation', (0, 0, 0, 1))
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) @ np.diag(n.get('scale', (1, 1, 1)))
    m[:3, 3] = n.get('translation', (0, 0, 0)); return m
files = {f: load(R + f'static/models/{f}.glb') for f in ('body', 'mech')}; V, F, jobs, base = [], [], [], 0
for f, (g, d) in files.items():
    def walk(i, m, name=''):
        global base
        n = g['nodes'][i]; m = m @ mat(n); name = n.get('name', name)
        if 'mesh' in n:
            for p in g['meshes'][n['mesh']]['primitives']:
                v = read(g, d, p['attributes']['POSITION']).astype(float) @ m[:3, :3].T + m[:3, 3]; q = read(g, d, p['attributes']['NORMAL']).astype(float) @ np.linalg.inv(m[:3, :3]); q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-12
                t = read(g, d, p['indices']).reshape(-1, 3).astype(np.int64); jobs.append((f, p, v, q, t, name.startswith('wheel')))
                if not OPEN.match(name): V.append(v); F.append(t + base); base += len(v)
        for c in n.get('children', []): walk(c, m, name)
    for r in g['scenes'][g.get('scene', 0)]['nodes']: walk(r, np.eye(4))
V = np.concatenate(V).astype(np.float32); F = np.concatenate(F).astype(np.int32); scene = rs.EmbreeScene(); TriangleMesh(scene, V[F])
k = np.arange(N) + .5; r = np.sqrt(k / N); a = k * 2.399963; H = np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - k / N)], 1)   # cosine-weighted, the same for all: smooth, no noise
def ao(v, n):
    s = np.where(n[:, 2:] >= 0, 1., -1.); a = -1 / (s + n[:, 2:]); b = n[:, :1] * n[:, 1:2] * a
    t = np.concatenate([1 + s * n[:, :1] ** 2 * a, s * b, -s * n[:, :1]], 1); u = np.concatenate([b, s + n[:, 1:2] ** 2 * a, -n[:, 1:2]], 1); out = np.zeros(len(v)); o = (v + n * .0025).astype(np.float32)
    for h in H:
        dst = scene.run(o, (t * h[0] + u * h[1] + n * h[2]).astype(np.float32), query='DISTANCE'); out += np.clip(dst / REACH, 0, 1) ** .7
    return out / N
tot = 0
for f, p, v, n, t, both in jobs:   # sampled on the faces near each corner: a corner is often buried in the next part
    key = np.round(np.concatenate([v * 2000, n * 20], 1)).astype(np.int64); u, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel(); s = np.zeros(len(u)); w = s + 1e-9
    size = np.sqrt(np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)) + 1e-6
    for c in range(3):
        k = np.array([.2, .2, .2]); k[c] = .6; q = (n[t] * k[None, :, None]).sum(1); q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-12
        m = (v[t] * k[None, :, None]).sum(1); x = np.maximum(ao(m, q), ao(m, -q)) if both else ao(m, q); np.add.at(s, inv[t[:, c]], x * size); np.add.at(w, inv[t[:, c]], size)
    x = np.clip((s / w)[inv], 0, 1); tot += 3 * len(t); g, d = files[f]
    while len(d) % 4: d.append(0)
    g['bufferViews'].append({'buffer': 0, 'byteOffset': len(d), 'byteLength': len(x), 'target': 34962}); d += np.round(x * 255).astype(np.uint8).tobytes()
    g['accessors'].append({'bufferView': len(g['bufferViews']) - 1, 'componentType': 5121, 'normalized': True, 'count': len(x), 'type': 'SCALAR'}); p['attributes']['_AO'] = len(g['accessors']) - 1
for f, (g, d) in files.items():
    while len(d) % 4: d.append(0)
    g['buffers'][0]['byteLength'] = len(d); j = json.dumps(g, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    open(R + f'static/models/{f}.glb', 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(d)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(d), 0x004E4942) + bytes(d))
m = json.load(open(R + 'static/models/models.json'))
for x in m['files']: n = R + 'static' + x['url'].split('?')[0]; x['bytes'] = os.path.getsize(n); x['url'] = x['url'].split('?')[0] + f'?v={int(os.path.getmtime(n))}'
json.dump(m, open(R + 'static/models/models.json', 'w'), indent=0); print(tot, 'points,', len(F), 'triangles')
