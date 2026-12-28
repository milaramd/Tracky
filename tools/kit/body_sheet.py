"""contact sheet of the body parts on the car -> work/kit/body/sheet.png. 'gl' as argument: in the app's renderer (Chromium) -> sheet_app.png"""
import sys, json, cv2, numpy as np; sys.path.insert(0, '/home/claude/e46/tools/kit'); import body_ray as Q; R = '/home/claude/e46/'
S = [('front-m-tech', 'fql'), ('front-m3', 'fql'), ('front-facelift', 'fql'), ('rear-m-tech', 'rql'), ('rear-m3', 'rql'), ('rear-facelift', 'rql'), ('skirts-m', 'sl'), ('spoiler-lip', 'rt'), ('spoiler-csl', 'rt'), ('spoiler-gt', 'rq'), ('roof-spoiler', ((1.4, 1.75, -2.9), (.1, 1.33, -1.35), 20)), ('front-lip', 'fl'), ('front-m3,front-lip-m3', 'fl'), ('hood-vented', 'hd'), ('grille-black', 'f'), ('mirrors-m3', 'mir'), ('arches-wide', ((3.8, .9, 3.2), (.6, .5, .9), 24)), ('exhaust-twin', ((1.5, .5, -3.6), (.45, .38, -2.1), 16)), ('front-m-tech,rear-m-tech,skirts-m,spoiler-lip', 'far'), ('front-m-tech,rear-m-tech,skirts-m,spoiler-lip', 'rfar'), ('front-m3,front-lip-m3,rear-m3,skirts-m,spoiler-csl,arches-wide,hood-vented,grille-black,mirrors-m3', 'fq')]
S.append((S[-1][0], 'rq')); W, H = 560, 350
if 'gl' in sys.argv:
    from playwright.sync_api import sync_playwright; src = open(R + 'tools/kit/body_shot.py').read(); exec('import functools, http.server, threading\n' + src[src.index('class H('):src.index('only = ')].replace('class H(', 'class Hd(').replace('), H)', '), Hd)')); pw = sync_playwright().start(); b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']); g = b.new_page(viewport={'width': W, 'height': H}); g.set_default_timeout(400000); g.on('pageerror', lambda e: print('ERR', e)); g.goto(f'http://127.0.0.1:{srv.server_port}/view'); g.wait_for_function('window.ready')
out = []
for ids, v in S:
    pos, at, fov = Q.V[v] if isinstance(v, str) else v
    if 'gl' in sys.argv:
        g.evaluate(f'fit({json.dumps(ids.split(","))})')
        for c in ([0x8a8e94] if '--grey' in sys.argv else [0x050507]): g.evaluate(f'shot({list(pos)},{list(at)},{fov},{{"color":{c}}})')
        i = cv2.imdecode(np.frombuffer(g.screenshot(), np.uint8), 1)
    else: i = Q.render(Q.scene(ids.split(',')), pos, at, fov, '', True, W, H)
    cv2.putText(i, ids if len(ids) < 60 else ids[:58] + '..', (8, 18), 0, .46, (0, 0, 0), 3, cv2.LINE_AA); cv2.putText(i, ids if len(ids) < 60 else ids[:58] + '..', (8, 18), 0, .46, (255, 255, 255), 1, cv2.LINE_AA); out.append(i)
while len(out) % 3: out.append(np.zeros_like(out[0]))
cv2.imwrite(R + 'work/kit/body/' + ('sheet_app.png' if 'gl' in sys.argv else 'sheet.png'), np.vstack([np.hstack(out[k:k + 3]) for k in range(0, len(out), 3)]))
