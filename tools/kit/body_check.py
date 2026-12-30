"""clearances of the body parts: tyres and ground with the body 60 mm lower, seam to the body, triangle budget"""
import sys, glob, json; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); from body_lib import *; import body_ray as Q
TY = {'f': -1.3625, 'r': 1.3625}
for f in sorted(glob.glob(KIT + '*.json')):
    j = json.load(open(f)); 
    if not isinstance(j, dict) or 'slot' not in j or j['slot'] == 'wheels': continue
    o, _ = Q.loadkit(j['id']); V = np.concatenate([P for _, _, P, _, _ in o]); out = []
    for k, y in TY.items():
        m = (np.abs(V[:, 0]) > .625) & (np.abs(V[:, 0]) < .845); out.append(np.hypot(V[m, 1] - y, V[m, 2] - .317 - .06).min() - .317 if m.any() else 9)
    print(f"{j['id']:15s} {j['slot']:9s} tris {j['triangles']:6d}  lowest {V[:, 2].min() * 1e3:5.0f} mm, lowered {V[:, 2].min() * 1e3 - 60:5.0f}  tyre gap lowered f {out[0] * 1e3:6.0f} r {out[1] * 1e3:6.0f}  x max {np.abs(V[:, 0]).max():.3f}", '' if j['triangles'] <= 25000 else 'TOO MANY')
for id, node, z in (('front-m-tech', 'fender', .538), ('front-m3', 'fender', .538), ('front-facelift', 'fender', .538), ('rear-m-tech', 'quarter', .672), ('rear-m3', 'quarter', .672), ('rear-facelift', 'quarter', .672)):
    o, _ = Q.loadkit(id); P = np.concatenate([P for n, m, P, _, _ in o if n.endswith('__cover')]); s = -1 if 'front' in id else 1; P = P[(np.abs(P[:, 2] - z) < 3e-4)]; E = np.concatenate([boundary(node + a) for a in (('-fl__panel', '-fr__panel') if s < 0 else ('-l__panel', '-r__panel'))]); E = E[(np.abs(E[:, :, 2] - z) < 2e-3).all(1) & (E[:, :, 1] * s > 1.4).all(1)]; a, b = E[:, 0], E[:, 1]; d = []
    for p in P: t = np.clip(((p - a) * (b - a)).sum(1) / ((b - a) ** 2).sum(1), 0, 1); d.append(np.linalg.norm(a + (b - a) * t[:, None] - p, axis=1).min())
    d = np.array(d); print(id, 'seam points', len(d), 'off the body edge: median %.2f mm, 95%% %.2f, worst %.2f' % tuple(np.percentile(d, [50, 95, 100]) * 1e3))
