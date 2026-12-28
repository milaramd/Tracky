"""Textures for the river places, cut out of the owner's photos: rectified walls, endless concrete / bank / bush strips (image quilting), night graffiti."""
import cv2, numpy as np, os
P = '/home/claude/e46/work/places/'; O = P + 'river-blue/tex/'; os.makedirs(O, exist_ok=True); PPM = 60
b1, b2 = cv2.imread(P + 'photos/river_blue1.png'), cv2.imread(P + 'photos/river_blue2.png'); n1, n2 = cv2.imread(P + 'photos/river_night1.png'), cv2.imread(P + 'photos/river_night2.png')
rng = np.random.default_rng(4)
def rect(img, q, w, h, ppm=PPM):
    W, H = int(w * ppm), int(h * ppm); M = cv2.getPerspectiveTransform(np.float32(q), np.float32([[0, 0], [W, 0], [W, H], [0, H]])); return cv2.warpPerspective(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
def seam(e):
    """vertical minimum-cost path through error image e; returns column per row"""
    c = e.copy()
    for y in range(1, len(c)): p = np.pad(c[y - 1], 1, constant_values=1e18); c[y] += np.minimum(np.minimum(p[:-2], p[1:-1]), p[2:])
    s = np.zeros(len(c), int); s[-1] = c[-1].argmin()
    for y in range(len(c) - 2, -1, -1): a = max(0, s[y + 1] - 1); s[y] = a + c[y, a:s[y + 1] + 2].argmin()
    return s
def quilt(srcs, W, blk=(90, 170), ov=36, flip=True):
    """endless strip: random pieces of the sources, joined along the least visible seam"""
    srcs = [s.astype(np.float32) for s in srcs]; n = len(srcs); srcs += [s[:, ::-1] for s in srcs] if flip else []; out = None; last = []
    while out is None or out.shape[1] < W:
        best = None
        for _ in range(40):
            k = rng.integers(len(srcs)); s = srcs[k]; w = int(min(rng.integers(*blk), s.shape[1] - 1)); x = int(rng.integers(0, s.shape[1] - w)); pc = s[:, x:x + w]
            c = x + w / 2; c = s.shape[1] - c if k >= n else c      # where the piece comes from, mirrored or not
            if out is None: best = (0, pc, k % n, c); break
            d = ((out[:, -ov:, :3] - pc[:, :ov, :3]) ** 2).sum(2); sc = (d.mean() + 60) * np.prod([1 + (4 if q == 0 else 2) * (l[0] == k % n) * max(0, 1 - abs(l[1] - c) / (w * .9)) for q, l in enumerate(last[::-1][:3])])
            if best is None or sc < best[0]: best = (sc, pc, k % n, c, d)
        if out is None: out = best[1]
        else:
            c = seam(best[4]); m = np.clip((np.arange(ov)[None] - c[:, None]) / 3 + .5, 0, 1)[..., None]; pc = best[1]
            out = np.hstack([out[:, :-ov], out[:, -ov:] * (1 - m) + pc[:, :ov] * m, pc[:, ov:]])
        last.append(best[2:4])
    return np.clip(out[:, :W], 0, 255).astype(np.uint8)
def crisp(i, s=2, a=.7, g=3.):
    """larger, sharper, with fine grain so that enlarged parts do not look soft"""
    j = cv2.resize(i, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC).astype(np.float32); b = cv2.GaussianBlur(j[..., :3], (0, 0), 1.6 * s / 2); j[..., :3] += a * (j[..., :3] - b)
    n = rng.normal(0, 1, j.shape[:2]).astype(np.float32); n = n + 1.5 * cv2.GaussianBlur(n, (0, 0), 1.2); j[..., :3] += (n * g * (j[..., :3].mean(2) / 110 + .15))[..., None]; return np.clip(j, 0, 255).astype(np.uint8)
def save(n, i): cv2.imwrite(O + n + '.png', i)

rome2 = rect(b2, [(157, 306), (482, 313), (482, 356), (157, 367)], 15, 2.2); clean = [rome2[:, 92:375], rome2[:, 700:745]]
conc = quilt([rome2[:, 60:385]], 6000, (70, 200)); save('conc', crisp(conc))                                     # 100 m of plain river wall, 2.2 m high
main = rect(b1, [(442, 1096), (940, 1091), (940, 1307), (438, 1292)], 12.5, 5.2)
H, W = main.shape[:2]; yy, xx = np.mgrid[:H, :W]; line = 275 + (xx - 442) * (30 - 275) / (750 - 442) - 9; m = (yy > line) & (xx > 436)      # take the stairs and the bank off the wall
cc = cv2.resize(conc[:, 1000:1000 + W], (W, H)).astype(np.float32); ref = main[60:150, 535:600].reshape(-1, 3).mean(0); cc = ref * (cc.mean(2, keepdims=True) / cc.mean()) ** .6; f = main.astype(np.float32)
pink = np.median(main[110:200, 497:508].reshape(-1, 3), 0); fill = np.where((xx < 511)[..., None], pink * (cc.mean(2, keepdims=True) / cc.mean()) ** .5, cc); fill = np.where(((xx >= 509) & (xx < 514))[..., None], np.float32([28, 20, 18]), fill)
for q in range(436, 511):      # letters go on downwards as they are just above the stairs
    y0 = int(line[0, q]) - 5; y0 = max(y0, 176); v = f[y0 - 3:y0 + 1, q].mean(0); fill[y0:, q] = v * (cc[y0:, q].mean(1, keepdims=True) / cc.mean()) ** .3
k = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.2)[..., None]; main = np.clip(f * (1 - k) + fill * k, 0, 255).astype(np.uint8); main[-10:] = (main[-10:] * np.linspace(1, .45, 10)[:, None, None]).astype(np.uint8)
save('main', crisp(main)); save('block', crisp(rect(b1, [(355, 1094), (442, 1097), (439, 1291), (355, 1289)], 2.4, 5.2))); save('side', crisp(rect(b1, [(322, 1092), (355, 1094), (355, 1289), (322, 1287)], 1.5, 5.2)))
rome1 = rect(b1, [(0, 1197), (326, 1206), (326, 1287), (0, 1290)], 8.6, 2.2); x0 = rome2.shape[1] - rome1.shape[1]; g = rome1.reshape(-1, 3).mean(0) / rome2[:, x0:].reshape(-1, 3).mean(0)
r = np.clip(rome2 * g, 0, 255); a = np.clip((np.arange(900) - x0 - 4) / 24, 0, 1)[None, :, None]; full = np.zeros_like(r); full[:, x0:] = rome1; save('rome', crisp((r * (1 - a) + full * a).astype(np.uint8)))
nu = rect(b2, [(46, 305), (157, 306), (157, 342), (46, 354)], 5.6, 2.2); e = quilt([rome2[:, 60:385]], 200); a = np.clip((np.arange(nu.shape[1]) - 2) / 16, 0, 1)[None, :, None]; save('nuest', crisp(nu))
save('upper', crisp(rect(b2, [(157, 267), (480, 254), (480, 308), (157, 306)], 22, 3.2)))
bk = rect(b2, [(815, 322), (1165, 330), (1150, 380), (815, 371)], 14, 3.6); bk2 = rect(b1, [(830, 1240), (1189, 1250), (1189, 1335), (830, 1322)], 8, 3.6); bk2 = np.clip(bk2 * (bk.mean() / bk2.mean()), 0, 255).astype(np.uint8)
save('bank', crisp(quilt([bk2, bk[:, 100:]], 6000, (110, 260), 60), 2, .5))                                                # 100 m of sloped lining with dead grass
def keyed(i):
    f = i.astype(np.float32); s = f[..., 0] * .6 + f[..., 1] * .3 + f[..., 2] * .1; a = 1 - np.clip((s - 92) / 40, 0, 1); a[int(len(a) * .45):] = 1
    f = np.where((a < 1)[..., None], np.minimum(f, np.float32([60, 52, 46])), f); return np.dstack([f, a * 255]).astype(np.uint8)
bb = b2.copy(); bb[150:186, 988:1024] = (225, 170, 135)     # pole and lamp out of the sky
s1 = cv2.resize(bb[172:322, 918:1094], None, fx=1.9, fy=1.9, interpolation=cv2.INTER_CUBIC); s2 = b1[985:1225, 1060:1189]; s2 = cv2.resize(s2, None, fx=len(s1) / len(s2), fy=len(s1) / len(s2), interpolation=cv2.INTER_CUBIC)
save('bush', crisp(quilt([keyed(s1), keyed(s2)], 5000, (70, 200), 40), 2, .6, 5))
# night pieces, as they are (dark) ; day versions are made by gain in the scene
save('n_tk', crisp(rect(n1, [(372, 672), (532, 672), (532, 852), (372, 850)], 3.6, 3.8), 2, .5, 1)); save('n_ma', crisp(rect(n1, [(640, 668), (818, 662), (818, 852), (640, 850)], 3.8, 3.8), 2, .5, 1)); save('n_al', crisp(rect(n1, [(940, 658), (1146, 652), (1146, 862), (940, 858)], 4.2, 3.8), 2, .5, 1))
save('n_pier', crisp(rect(n1, [(820, 662), (938, 660), (938, 862), (820, 864)], 2.4, 3.8), 2, .5, 1)); save('n_pier2', crisp(rect(n1, [(294, 680), (372, 676), (372, 852), (294, 856)], 1.9, 3.8), 2, .5, 1)); save('n_pier3', crisp(rect(n1, [(532, 674), (640, 670), (640, 852), (532, 856)], 2.2, 3.8), 2, .5, 1))
save('n_slope', crisp(quilt([rect(n2, [(395, 898), (720, 891), (720, 950), (395, 957)], 10, 2.6), rect(n2, [(715, 892), (1030, 886), (1030, 940), (715, 950)], 10, 2.6), rect(n2, [(20, 906), (330, 899), (330, 957), (20, 962)], 10, 2.6)], 4000, (200, 420), 60), 2, .4, 1))
save('n_low', crisp(rect(n1, [(0, 732), (290, 732), (290, 842), (0, 845)], 9, 3.4), 2, .4, 1))
# the lit cloud of the night photo, freed from the sky; its top, cut off by the picture edge, is closed with a soft edge
c = n2[0:445, 170:890].astype(np.float32); R = cv2.GaussianBlur(c[..., 2], (0, 0), 1.0); rb = cv2.GaussianBlur(c[..., 2] - c[..., 0], (0, 0), 1.5); a = np.maximum(np.clip((rb - 14) / 16, 0, 1) * np.clip((R - 100) / 30, 0, 1), np.clip((R - 158) / 30, 0, 1)); H, W = a.shape; yy, xx = np.mgrid[:H, :W]
band = np.interp(np.arange(W), [0, 150, 300, 330, 455, 480, 720], [300, 330, 425, 440, 440, 330, 330]); a *= np.clip((band[None] - yy) / 10 + .5, 0, 1); a *= np.clip((yy - 1) / 16 + .15 * np.sin(xx / 7.) + .2 * np.sin(xx / 3.1 + 1), 0, 1)
n, lab, st, _ = cv2.connectedComponentsWithStats((a > .25).astype(np.uint8)); keep = cv2.dilate((lab == 1 + st[1:, 4].argmax()).astype(np.uint8), np.ones((25, 25))); a2 = np.clip((R - 108) / 50, 0, 1) * np.clip((yy - 1) / 16 + .15 * np.sin(xx / 7.) + .2 * np.sin(xx / 3.1 + 1), 0, 1); g = cv2.dilate(((a * keep) > .5).astype(np.uint8), np.ones((9, 9))); g[:60, 270:410] |= (R[:60, 270:410] > 108).astype(np.uint8); g[428:] = 0; a = a2 * cv2.GaussianBlur(g.astype(np.float32), (0, 0), 4); a = a * a * (3 - 2 * a)
f = c.copy(); hole = (a < .6).astype(np.uint8); f = cv2.inpaint(np.clip(f, 0, 255).astype(np.uint8), cv2.dilate(hole, np.ones((3, 3))), 5, cv2.INPAINT_TELEA) if False else f; f = np.where((a < .75)[..., None], np.maximum(f, np.float32([112, 128, 150])), f); save('cloud', np.dstack([f, a * 255]).astype(np.uint8))
