"""Everything in static/kit: baked shading into each glb (_AO), preview pictures, list for the app (kit.json), approval data (mods.json)."""
import json, glob, os, sys, re, threading, http.server, numpy as np, cv2
R = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')) + '/'; K = R + 'static/kit/'
os.environ['MODEL_ROOT'] = R[:-1]      # bake_ao.py runs in here and would look for the root next to this file
src = open(R + 'tools/bake_ao.py').read(); A, B = src.split("files = {f: load"); exec(A.replace('import json, re', 'import json, re'))
ao_def = 'def ao(v, n):' + src.split('def ao(v, n):')[1].split('\ntot = 0')[0]; consts = [l for l in src.split('\n') if l.startswith('k = np.arange(N)')][0]; exec(consts); exec(ao_def)
def prims(f):
    g, d = load(f); out = []
    def walk(i, m, name=''):
        n = g['nodes'][i]; m = m @ mat(n); name = n.get('name', name)
        if 'mesh' in n:
            for p in g['meshes'][n['mesh']]['primitives']:
                v = read(g, d, p['attributes']['POSITION']).astype(float) @ m[:3, :3].T + m[:3, 3]; q = read(g, d, p['attributes']['NORMAL']).astype(float) @ np.linalg.inv(m[:3, :3]); q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-12
                out.append((name, p, v, q, read(g, d, p['indices']).reshape(-1, 3).astype(np.int64)))
        for c in n.get('children', []): walk(c, m, name)
    for r in g['scenes'][g.get('scene', 0)]['nodes']: walk(r, np.eye(4))
    return g, d, out
def occluders(g, parts):
    # Clear lenses must let light reach the reflectors, bulbs and light guides.
    return [(v, t) for _, p, v, _, t in parts if g['materials'][p['material']].get('alphaMode') != 'BLEND']

def bake(gid, info, car):
    global scene
    g, d, P = prims(K + gid + '.glb'); wheel = info['slot'] == 'wheels'
    for name, _, v, n, _ in P:
        if not (np.isfinite(v).all() and np.isfinite(n).all() and (np.linalg.norm(n, axis=1) > .99).all()):
            raise ValueError(f'{gid} / {name} has invalid positions or normals')
    if P and '_AO' in P[0][1]['attributes']: return False
    rep = set(info.get('replaces', []))
    occ = occluders(g, P)
    # Bake on the same bumper as the preview. The original cover and tips may be gone.
    host = info.get('needs')
    if isinstance(host, list): host = next(iter(host), None)
    if host:
        bumper, _, mounted = prims(K + host + '.glb')
        occ += occluders(bumper, mounted)
        rep.update(json.load(open(K + host + '.json'))['replaces'])
    if not wheel:
        occ += [(v, t) for n, _, v, _, t in car if n not in rep and n.split('__')[0] not in rep and not OPEN.match(n)]
    scene = rs.EmbreeScene(); TriangleMesh(scene, np.concatenate([v[t] for v, t in occ]).astype(np.float32))
    for _, p, v, n, t in P:
        key = np.round(np.concatenate([v * 2000, n * 20], 1)).astype(np.int64); u, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel(); s = np.zeros(len(u)); w = s + 1e-9; size = np.sqrt(np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)) + 1e-6
        for c in range(3):
            k3 = np.array([.2] * 3); k3[c] = .6; q = (n[t] * k3[None, :, None]).sum(1); q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-12; x = ao((v[t] * k3[None, :, None]).sum(1), q); np.add.at(s, inv[t[:, c]], x * size); np.add.at(w, inv[t[:, c]], size)
        x = np.clip((s / w)[inv], 0, 1)
        while len(d) % 4: d.append(0)
        g['bufferViews'].append({'buffer': 0, 'byteOffset': len(d), 'byteLength': len(x), 'target': 34962}); d += np.round(x * 255).astype(np.uint8).tobytes(); g['accessors'].append({'bufferView': len(g['bufferViews']) - 1, 'componentType': 5121, 'normalized': True, 'count': len(x), 'type': 'SCALAR'}); p['attributes']['_AO'] = len(g['accessors']) - 1
    while len(d) % 4: d.append(0)
    g['buffers'][0]['byteLength'] = len(d); j = json.dumps(g, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    # Other workers may be reading this bumper to bake its accessories.
    path = K + gid + '.glb'
    with open(path + '.tmp', 'wb') as out:
        out.write(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(d)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(d), 0x004E4942) + bytes(d))
    os.replace(path + '.tmp', path)
    return True
def work(gid, info): return bake(gid, info, car)
if __name__ == '__main__':
    infos = [json.load(open(f)) for f in sorted(glob.glob(K + '*.json')) if os.path.basename(f) not in ('kit.json', 'mods.json')]; infos = [i for i in infos if os.path.exists(K + i['id'] + '.glb')]
    car = [x for f in ('body', 'mech') for x in prims(R + f'static/models/{f}.glb')[2]]; todo = []
    ids, nodes, laws = {i['id'] for i in infos}, {n for n, *_ in car}, json.load(open(R + 'data/mods.json'))['slots']; nodes |= {n.split('__')[0] for n in nodes}
    for i in infos:      # a typo here would only show as a part that never fits, or fits inside the original one
        bad = [x for x in np.atleast_1d(i.get('needs') or []).tolist() if x and x not in ids] + [x for x in i.get('replaces', []) if x not in nodes]; assert not bad, (i['id'], bad)
        if i['slot'] != 'wheels' and not {i.get('facts'), i['id'], i['slot']} & set(laws): print('no approval facts:', i['id'])
    from multiprocessing import get_context
    with get_context('fork').Pool(6) as pool: baked = pool.starmap(work, [(i['id'], i) for i in infos] + [(i['rear']['file'], i) for i in infos if i.get('rear', {}).get('file')], 1)
    for i, new in zip(infos, baked):
        if new or not os.path.exists(K + i['id'] + '.webp') or '--thumbs' in sys.argv: todo.append(i)
    for i in infos: i.pop('triangles', None)
    json.dump(infos, open(K + 'kit.json', 'w'), ensure_ascii=False, separators=(',', ':')); json.dump(json.load(open(R + 'data/mods.json')), open(K + 'mods.json', 'w'), ensure_ascii=False, separators=(',', ':')); print(len(infos), 'parts,', len(todo), 'new pictures')
    if todo:
        from playwright.sync_api import sync_playwright
        class H(http.server.SimpleHTTPRequestHandler):
            def translate_path(self, p): p = p.split('?')[0]; return R + 'tools/kit/thumb.html' if p == '/t' else R + 'static' + p
            def log_message(self, *a): pass
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            b = p.chromium.launch(args=['--use-angle=gl-egl', '--ignore-gpu-blocklist']); g = b.new_page(viewport={'width': 640, 'height': 400}); g.set_default_timeout(120000); g.on('pageerror', lambda e: print('ERR', e)); g.goto(f'http://127.0.0.1:{srv.server_port}/t'); g.wait_for_function('window.ready')
            for i in todo: g.evaluate('i => shot(i)', i); cv2.imwrite(K + i['id'] + '.webp', cv2.resize(cv2.imdecode(np.frombuffer(g.screenshot(), np.uint8), 1), (320, 200), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_WEBP_QUALITY, 84])
            b.close()
