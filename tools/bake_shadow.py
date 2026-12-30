"""Shadow of the car on the ground, light from the whole sky -> static/models/shadow.webp (white = dark). x ±1.7 m, z ±3.4 m."""
import re, numpy as np, cv2, runpy, sys
import os
src = open(os.path.join(os.path.dirname(__file__), 'bake_ao.py')).read().split('tot = 0')[0].replace("REACH = .55", "REACH = 1.6").replace("r'^(hood|roof|windscreen|rear-window|underbody-shield|", "r'^(underbody-shield|"); exec(src)
W, HH = 192, 384; x = ((np.arange(W) + .5) / W - .5) * 3.4; z = (.5 - (1 - (np.arange(HH) + .5) / HH)) * 6.8; X, Z = np.meshgrid(x, z)
v = np.stack([X.ravel(), np.zeros(X.size), Z.ravel()], 1); s = 1 - ao(v, np.tile([[0, 1., 0]], (len(v), 1))).reshape(HH, W); s = cv2.GaussianBlur(np.clip((s - .02) / .9, 0, 1), (0, 0), 1.6)
e = np.minimum(np.minimum(np.arange(W), np.arange(W)[::-1])[None] / 14, np.minimum(np.arange(HH), np.arange(HH)[::-1])[:, None] / 20).clip(0, 1); s = (s * e) ** 1.0
cv2.imwrite(R+'static/models/shadow.webp', (s * 255).round().astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, 90]); print(s.max(), s.mean())
