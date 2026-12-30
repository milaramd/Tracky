"""Lists the finished places -> static/places/index.json, and takes the little preview pictures in the real renderer."""
import json, os, sys, functools, http.server, threading, cv2
from playwright.sync_api import sync_playwright
R = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')) + '/'; ORDER = ['garage', 'yellow-bay', 'river-blue', 'river-night', 'carpark', 'flyover', 'garraf', 'cement', 'oldtown', 'field', 'dock', 'street', 'forest']
class H(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, p): p = p.split('?')[0]; return R + 'tools/places/view.html' if p == '/view' else R + 'static' + p
    def log_message(self, *a): pass
D = R + 'static/places/'; have = [i for i in ORDER if os.path.exists(D + i + '/pano.webp') and os.path.exists(D + i + '/place.glb')]; srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']); g = b.new_page(viewport={'width': 640, 'height': 400}); g.set_default_timeout(120000)
    for i in have:
        v = json.load(open(D + i + '/place.json')).get('view', {'pos': [4.3, 1.6, 5.3], 'target': [0, .62, 0]}); g.goto(f'http://127.0.0.1:{srv.server_port}/view?id={i}'); g.wait_for_function('window.ready')
        g.evaluate(f"shot({v['pos']},{v['target']},30)"); g.screenshot(path='/tmp/th.png'); cv2.imwrite(D + i + '/thumb.webp', cv2.resize(cv2.imread('/tmp/th.png'), (320, 200), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_WEBP_QUALITY, 82])
    b.close()
json.dump([{k: json.load(open(D + i + '/place.json'))[k] for k in ('id', 'name')} for i in have], open(D + 'index.json', 'w'), ensure_ascii=False); print(have)
