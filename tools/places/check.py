"""check.py <id> <out.png>: the place in the real renderer with the car, seen from all around, as the app will show it."""
import sys, functools, http.server, threading, os
from playwright.sync_api import sync_playwright
import cv2, numpy as np
R = '/home/claude/e46/'; pid, out = sys.argv[1:3]
class H(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, p): p = p.split('?')[0]; return R + 'tools/places/view.html' if p == '/view' else R + 'static' + p
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
V = [('front left', (4.3, 1.9, 5.3)), ('front', (0, .9, 7)), ('front right', (-4.3, 1.9, 5.3)), ('right', (-7, 1.2, 0)), ('rear right', (-4.3, 1.6, -5.3)), ('rear', (0, .9, -7)), ('rear left', (4.3, 1.6, -5.3)), ('left', (7, 1.2, 0)), ('high', (6, 6.5, 6)), ('close low', (2.6, .45, 3.4)), ('far', (7, 2.6, 8.2)), ('top', (0, 9, .1))]
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']); g = b.new_page(viewport={'width': 640, 'height': 400}); g.set_default_timeout(120000)
    g.on('pageerror', lambda e: print('ERR', e)); g.on('console', lambda m: m.type == 'error' and print(m.text)); g.goto(f'http://127.0.0.1:{srv.server_port}/view?id={pid}'); g.wait_for_function('window.ready'); ims = []
    for n, pos in V:
        g.evaluate(f'shot({list(pos)},[0,.7,0])'); g.screenshot(path=f'/tmp/chk_{pid}.png'); i = cv2.imread(f'/tmp/chk_{pid}.png'); cv2.putText(i, n, (10, 24), 0, .7, (255, 255, 255), 2); ims.append(i)
    b.close()
cv2.imwrite(out, np.vstack([np.hstack(ims[k:k + 3]) for k in range(0, 12, 3)]))
