"""body_shot.py out.png "id,id" view[:s][:g] ... : the car with parts fitted, in the app's renderer. :s stripes, :g grey paint, :l lamps on. A view can also be ((x,y,z),(x,y,z),fov) in app axes: x left, y up, z forward. '-' = no part. +id only the part."""
import os, sys, functools, http.server, threading, json
from playwright.sync_api import sync_playwright
import cv2, numpy as np
R = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')) + '/'; out, ids, *views = sys.argv[1:]
V = {'fq': ((3.3, 1.35, 4.6), (.0, .55, .6), 26), 'fql': ((2.2, .75, 4.4), (.15, .45, 1.7), 24), 'f': ((0, .75, 6.2), (0, .5, 0), 22), 'ff': ((0, .55, 5.0), (0, .45, 2), 26), 'fc': ((1.5, .55, 3.6), (.55, .38, 1.9), 22), 'fs': ((3.6, .5, 1.75), (.6, .45, 1.75), 18), 'fl': ((1.2, .12, 4.0), (.2, .35, 1.9), 26), 'ft': ((.9, 1.9, 3.6), (.2, .45, 1.9), 24),
     's': ((7, .8, 0), (0, .62, 0), 38), 'sc': ((3.6, .55, .8), (.7, .35, -.1), 28), 'sl': ((3.2, .16, 1.6), (.7, .3, 0), 28), 'rq': ((3.1, 1.35, -4.6), (0, .6, -.6), 26), 'rql': ((2.2, .75, -4.4), (.1, .5, -1.8), 24), 'r': ((0, .8, -6.2), (0, .62, 0), 22), 'rr': ((0, .55, -5.0), (0, .5, -2), 26), 'rc': ((1.6, .5, -3.6), (.55, .42, -2), 22), 'rs': ((3.6, .5, -1.9), (.6, .45, -1.9), 18), 'rl': ((1.1, .12, -4.0), (.2, .4, -1.9), 26), 'rt': ((1.4, 1.9, -3.6), (.1, .85, -1.9), 24), 'rqr': ((-3.1, 1.35, -4.6), (0, .6, -.6), 26), 'fqr': ((-3.3, 1.35, 4.6), (0, .55, .6), 26), 'far': ((5.2, 1.9, 5.6), (0, .6, 0), 32), 'rfar': ((4.6, 1.8, -6), (0, .6, 0), 32), 'top': ((0, 7, .01), (0, .5, 0), 40), 'hd': ((1.2, 2.1, 3.6), (0, .8, 1.4), 26), 'mir': ((1.9, 1.25, 1.7), (.85, .97, .45), 14), 'mirb': ((1.6, 1.2, -.9), (.85, .97, .45), 14)}
class H(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, p): p = p.split('?')[0]; return R + 'tools/kit/body_view.html' if p == '/view' else R + 'static' + p
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
only = ids.startswith('+'); L = [] if ids == '-' else ids.lstrip('+').split(','); ims = []; n = 2 if len(views) > 1 else 1
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-angle=gl-egl', '--ignore-gpu-blocklist']); g = b.new_page(viewport={'width': 800, 'height': 500}); g.set_default_timeout(180000)
    g.on('pageerror', lambda e: print('ERR', e)); g.on('console', lambda m: m.type == 'error' and print(m.text)); g.goto(f'http://127.0.0.1:{srv.server_port}/view'); g.wait_for_function('window.ready'); g.evaluate(f'fit({json.dumps(L)},{json.dumps(only)})')
    for v in views:
        v, *o = v.split(':'); pos, at, fov = V[v] if v in V else eval(v); opt = {'stripes': 's' in o, 'back': 'b' in o, 'lit': 'l' in o}; 
        if 'g' in o: opt['color'] = 0x9a9ea4
        g.evaluate(f'shot({list(pos)},{list(at)},{fov},{json.dumps(opt)})'); ims.append(cv2.imdecode(np.frombuffer(g.screenshot(), np.uint8), 1))
    b.close()
while len(ims) % n: ims.append(np.zeros_like(ims[0]))
cv2.imwrite(out, np.vstack([np.hstack(ims[k:k + n]) for k in range(0, len(ims), n)]))
