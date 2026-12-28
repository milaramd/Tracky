"""likephoto.py <id> out.png pos target fov w h : the place without the car from a given point (comma lists), to hold against the photo"""
import sys, functools, http.server, threading
from playwright.sync_api import sync_playwright
R = '/home/claude/e46/'; pid, out, pos, tgt, fov, w, h = sys.argv[1:8]; car = sys.argv[8] if len(sys.argv) > 8 else '0'
class H(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, p): p = p.split('?')[0]; return R + 'tools/places/view.html' if p == '/view' else R + 'static' + p
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']); g = b.new_page(viewport={'width': int(w), 'height': int(h)}); g.set_default_timeout(120000); g.goto(f'http://127.0.0.1:{srv.server_port}/view?id={pid}&car={car}'); g.wait_for_function('window.ready'); g.evaluate(f'shot([{pos}],[{tgt}],{fov})'); g.screenshot(path=out); b.close()
