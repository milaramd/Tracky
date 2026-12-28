"""Industrial street. python3 street.py [width] [samples] [--grade|--export]; needs the textures of street_tex.py"""
import sys, os; sys.path.insert(0, '/home/claude/e46/tools/places')
import numpy as np, math, bpy, kit, bk
from bk import *
W0 = '/home/claude/e46/work/places/street/'; T = W0 + 'tex/'; R = np.random.default_rng(6); SUN = (.55, .75, -.3)
def build():
    bk.reset(); bk.world_exr(T + 'sky.exr', 1.0); bk.sun(SUN, (1, .98, .94), .55, 35)
    gr = mat('ground', tex=T + 'ground.png', rough=.72, spec=.4, ext='MIRROR', bump=.002, bump_scale=140); as_ = mat('asphalt', tex=T + 'asphalt.png', rough=.75, ext='MIRROR', noise=.15); pv = mat('pavement', tex=T + 'pavement.png', rough=.75, ext='REPEAT', noise=.12, bump_tex=.004); kb = mat('kerb', tex=T + 'kerb.png', tint=(.93, 1.0, 1.02), rough=.75, ext='MIRROR', bump=.003, bump_scale=40); ky = mat('kerb yellow', tex=T + 'kerb_yellow.png', rough=.6, ext='MIRROR', bump=.003, bump_scale=40)
    wl = mat('wall', tex=T + 'wall.png', rough=.62, ext='MIRROR', noise=.15, bump_tex=.006); lg = mat('light grey', (.56, .57, .575), rough=.45, spec=.4); lv = mat('louvre', (.50, .51, .50), rough=.42, spec=.45); pl = mat('panel', (.60, .61, .62), rough=.5); dg = mat('door grey', (.105, .115, .115), rough=.45, bump=.0015, bump_scale=3); rg = mat('roller', (.17, .18, .185), rough=.45, bump=.001, bump_scale=2); dk = mat('dark', (.012, .012, .014), rough=.7); pipe = mat('pipe', (.045, .05, .062), rough=.45); galv = mat('galv', (.40, .41, .42), rough=.4, metal=.6)
    # road
    quad((-3, 0, -12), (16, 0, 0), (0, 0, 24), gr, 16, 24); quad((-3, 0, -84), (16, 0, 0), (0, 0, 72), gr, 16, 24); quad((-3, 0, 12), (16, 0, 0), (0, 0, 72), gr, 16, 24, (0, 24)); quad((-9, 0, -84), (6, 0, 0), (0, 0, 168), as_, 16, 24, (3, 4)); quad((13, 0, -84), (55, 0, 0), (0, 0, 168), as_, 16, 24, (5, 1))
    # pavement with kerb stones; it stops in front of the car, where the driveway begins
    kh = .11; X0, XK, WX = -5.2, -1.28, -5.2
    for z0, z1, yel in ((-84, 3.35, (0, 1)), (10.2, 84, (1, 0))):
        quad((WX - .4, kh, z0), (XK - .28 - WX + .4, 0, 0), (0, 0, z1 - z0), pv, 6, 6, (0, z0 % 6))
        for z in np.arange(z0 if z1 < 10 else z0, z1 - .1, .99 if abs(z0) < 60 else .99):
            if abs(z) > 34 and int(z) % 4: continue
            L = min(z1 - z, 3.96 if abs(z) > 34 else .985); y = (z1 < 10 and z > z1 - 1.1) or (z0 > 5 and z < z0 + 1.1); m = ky if y else kb
            quad((XK - .29, kh, z), (.27, 0, 0), (0, 0, L), m, 1, 6, (R.uniform(0, 3), R.uniform(0, 3)), px=False); quad((XK - .02, kh, z + L), (0, 0, -L), (.02, -kh, 0), m, 6, 1, (R.uniform(0, 5), 0), px=False)
        quad((XK - .29, kh, z0), (.29, 0, 0), (0, 0, z1 - z0), dk, name='kerbproxy').location.z = -.03; proxy([(XK, 0, z0), (XK, 0, z1), (XK, kh, z1), (XK, kh, z0)], [(0, 1, 2, 3)], None)
        zz = z1 if z1 < 10 else z0
        for k, x in enumerate(np.arange(WX, XK - .3, .80)): w = min(.79, XK - .3 - x); s = .0; quad((x, kh, zz - (.27 if z1 < 10 else 0)), (w, 0, 0), (0, 0, .27), ky, 6, 1, (k * .7, 0), px=False).location.z = .002; quad((x if z1 < 10 else x + w, kh + .002, zz), ((w if z1 < 10 else -w), 0, 0), (0, -kh, 0), ky, 6, 1, (k * .7, .2), px=False)
        proxy([(WX, 0, zz), (XK, 0, zz), (XK, kh, zz), (WX, kh, zz)], [(0, 1, 2, 3)], None)
    # the hall: blue wall below, louvres above, tall portals with roller doors
    def wall(z0, z1): quad((WX - .35, 4.15, z1), (0, 0, z0 - z1), (0, -4.15, 0), wl, 24, 4.27, (R.uniform(0, 12), 0))
    prof = []
    def louvres(z0, z1, y0, y1):
        n = int(round((y1 - y0) / .275)); h = (y1 - y0) / n; p = []
        for k in range(n): t = y1 - k * h; p += [(WX - .13, t), (WX - .02, t - h * .52), (WX - .02, t - h * .60), (WX - .13, t - h * .66)]
        p.append((WX - .13, y0)); v = [(x, y, z) for x, y in p for z in (z1, z0)]; mesh('louvre', v, [(2 * i + 2, 2 * i + 3, 2 * i + 1, 2 * i) for i in range(len(p) - 1)], lv); proxy([(WX - .03, y0, z1), (WX - .03, y0, z0), (WX - .03, y1, z0), (WX - .03, y1, z1)], [(0, 1, 2, 3)], None)
    portals = [(-59, -52.5), (-38.6, -32), (-18.6, -12), (3.6, 10.1), (24, 30.6), (45, 51.6)]; e = [-76] + [q for p in portals for q in p] + [72]; YP = 6.6
    for a, b in zip(e[::2], e[1::2]):
        wall(a, b); louvres(a, b, 4.45, YP); box((WX - .35, 4.15, a), (WX, 4.45, b), {'X': lg, 'y': mat('soffit', (.10, .105, .11), rough=.8)}, True, faces='Xy')
        for z in (a, b): box((WX - .3, 4.15, z - .13), (WX + .02, YP, z + .13), lg, True, faces='XzZ'); box((WX - .4, 0, z - .16), (WX - .18, 4.15, z + .16), lg, True, faces='XzZ')
        for z in ([-9.8, -3.8, 1.85] if a == -12 else np.arange(a + 5.3, b - 2, 7.2)): tube([(WX - .29, 4.15, z), (WX - .29, .0, z)], .05, pipe); [box((WX - .35, y, z - .08), (WX - .23, y + .03, z + .08), pipe) for y in (.7, 2.1, 3.5)]
    louvres(e[0], e[-1], YP + .22, 10.2); box((WX - .2, YP, e[0]), (WX, YP + .22, e[-1]), lg, True, faces='Xy'); 
    with outline(12, 5): quad((WX - .05, 11.75, e[-1]), (0, 0, e[0] - e[-1]), (0, -1.55, 0), pl)
    box((WX - .3, 11.6, e[0]), (WX + .05, 11.75, e[-1]), dg, faces='XyY')
    for a, b in portals:
        d = 1.5; xb = WX - d
        for z, s in ((a, 1), (b, -1)): quad((xb, YP, z) if s < 0 else (WX, YP, z), ((d if s < 0 else -d), 0, 0), (0, -YP, 0), lg)
        quad((xb, YP, a), (d, 0, 0), (0, 0, b - a), mat('soffit', (0, 0, 0))); n = 11
        for k in range(n): y = 5.6 * k / n; box((xb, y + .012, a + .45), (xb + .05, y + 5.6 / n - .012, b - .45), rg, faces='XyY')
        quad((xb + .01, 5.6, b), (0, 0, a - b), (0, -5.6, 0), dk); quad((xb + .03, YP, b), (0, 0, a - b), (0, 5.6 - YP, 0), pl)
        for z in (a + .22, b - .22): box((xb, 0, z - .2), (xb + .16, 5.6, z + .2), dk)
        box((xb + .05, .05, a + 1.0), (xb + .07, 2.1, a + 1.95), dg, faces='XyYzZ'); quad((xb, .005, a), (d + .5, 0, 0), (0, 0, b - a), as_, 16, 24, (R.uniform(0, 8), R.uniform(0, 8)))
    # steel double door, window, planters, wall lamp: as in the photo
    for z, w in ((-.45, .92), (.49, .92)): box((WX - .35, kh, z), (WX - .31, 3.0, z + w), dg, faces='XYzZ')
    box((WX - .35, kh, -.55), (WX - .325, 3.08, 1.5), dk, faces='XYzZ'); box((WX - .31, 1.25, .40), (WX - .27, 1.45, .45), galv)
    for z in (-26, -23.4, 17): box((WX - .37, 1.0, z), (WX - .32, 2.6, z + 2.1), lg); box((WX - .33, 1.08, z + .08), (WX - .31, 2.52, z + 2.02), mat('board', (.40, .34, .27), rough=.8))
    pot = mat('pot', (.022, .023, .025), rough=.5, bump=.004, bump_scale=9)
    for x, z in ((-4.45, 2.45), (-4.45, -8.6), (-4.45, 11.6)):
        lathe((x, kh, z), [(.40, 0), (.44, .03), (.46, .92), (.45, .96), (.38, .96), (.37, .90)], pot, 40); q = np.linspace(0, 2 * np.pi, 17)[:-1]; pvx = [(x + .46 * math.cos(t), y, z + .46 * math.sin(t)) for y in (kh, kh + .96) for t in q]
        with outline(1.25, 5): proxy(pvx, [((i + 1) % 16, i, 16 + i, 16 + (i + 1) % 16) for i in range(16)] + [tuple(range(31, 15, -1))], None)
        lathe((x, kh, z), [(.38, .86), (0, .88)], mat('soil', (.05, .035, .022), rough=1), 20)
    for z in (-46, -8.5, 20.5): tube([(WX, 7.9, z), (WX + 1.5, 8.35, z)], .03, galv); box((WX + 1.45, 8.3, z - .1), (WX + 2.05, 8.4, z + .1), galv)
    # green strip on the other side: kerb, grass, trimmed cypresses, round bushes
    XG = 9.4; box((XG - .16, 0, -84), (XG, .13, 84), kb, True, faces='xY', tw=6, th=1); gs = mat('grass', tex=T + 'grass.png', rough=.95, spec=.15, ext='MIRROR', noise=.3); quad((XG, .12, -84), (4.6, 0, 0), (0, 0, 168), gs, 5, 5); box((XG + 4.6, 0, -84), (XG + 4.76, .13, 84), kb, faces='XY', tw=6, th=1)
    n = 52000; x = R.uniform(XG + .02, XG + 4.5, n); z = R.triangular(-26, 0, 26, n); h = R.uniform(.03, .085, n) * (.7 + .8 * (np.sin(x * 2.3 + z) * .5 + .5)); a = R.uniform(0, 6.3, n); lx, lz = R.normal(0, .03, (2, n)); V = np.stack([np.stack([x - .006 * np.cos(a), .12 + 0 * x, z - .006 * np.sin(a)], 1), np.stack([x + .006 * np.cos(a), .12 + 0 * x, z + .006 * np.sin(a)], 1), np.stack([x + lx, .12 + h, z + lz], 1)], 1)
    for k, c in enumerate(((.07, .13, .025), (.10, .15, .035), (.16, .15, .07))): sel = np.arange(k, n, 3); mesh('blades', V[sel].reshape(-1, 3), np.arange(3 * len(sel)).reshape(-1, 3), mat(f'blade{k}', c, rough=.8, spec=.2))
    zc = -30.0; k = 0
    while zc < 31:
        near = abs(zc) < 16; o = outline(4, 14); o.__enter__(); h = R.uniform(4.1, 5.0); r = R.uniform(1.12, 1.35); bush((11.7 + R.uniform(-.15, .15), .1, zc), [(r * .80, .02), (r, .35), (r * .97, 1.0), (r * .82, h * .5), (r * .52, h * .78), (r * .22, h * .95), (.02, h)], 30000 if near else 11000, .040 if near else .065, 100 + k, .035); o.__exit__()
        for j in range(2): rr = R.uniform(.60, .85); bush((11.2 + R.uniform(-.5, .7), .1, zc + 2.6 + j * 1.9 + R.uniform(-.2, .2)), [(rr * .75, .02), (rr, .35), (rr * .93, rr * .95), (rr * .6, rr * 1.35), (.02, rr * 1.5)], 11000 if near else 5000, .040 if near else .06, 300 + 5 * k + j, .06)
        zc += R.uniform(6.6, 7.6); k += 1
    # beyond: second carriageway, low halls, flats, street lamps, a white trailer far down the road
    for z in np.arange(-80, 80, 4.6): quad((17.8, .004, z), (.12, 0, 0), (0, 0, 1.9), mat('white', (.62, .62, .60), rough=.7), px=False)
    box((22, 0, -84), (22.15, .12, 84), kb, True, faces='xY'); quad((22, .12, -84), (6, 0, 0), (0, 0, 168), pv, 6, 6)
    f1, f2 = mat('flats1', tex=T + 'flats1.png', rough=.8, ext='REPEAT', gain=1.0, tint=(.98, 1, 1.02)), mat('flats2', tex=T + 'flats2.png', rough=.8, ext='REPEAT'); rf = mat('roof', (.32, .20, .15), rough=.9); hw = mat('hall white', tex=T + '../../dock/tex/side.png', rough=.6, ext='MIRROR'); hb = mat('hall blue', tex=T + '../../dock/tex/side.png', rough=.6, ext='MIRROR', tint=(.45, .55, .66))
    def hall(z0, z1, h, m, x=30):
        box((x, 0, z0), (x + 20, h, z1), {'x': m, 'z': m, 'Z': m}, False, faces='xzZ', tw=14, th=h); box((x - .1, h - .35, z0), (x, h + .1, z1), lg, faces='xyY')
        for z in np.arange(z0 + 3, z1 - 5, 9): box((x - .05, 0, z), (x, 3.8, z + 3.6), rg, faces='xYzZ'); box((x - .04, 4.6, z + .2), (x, 5.5, z + 7), dk, faces='xYyzZ')
    hall(-62, -38, 7.2, hw); hall(-35, -9, 8.2, hb); hall(12, 40, 6.8, hw); box((31, 0, -7), (44, 15, 9.5), {'x': f1, 'z': f1, 'Z': f1}, False, faces='xzZ', tw=30, th=18); hall(44, 70, 8, hb)
    box((-3.5, 0, -100), (14, 9, -84), {'Z': f1}, False, faces='Z', tw=30, th=18); box((14, 0, -108), (34, 6, -84), {'Z': f2, 'x': f2}, False, faces='Zx', tw=30, th=18); box((-20, 0, -104), (-3.5, 9, -78), {'Z': hw, 'X': hw}, False, faces='ZX', tw=14, th=9); box((34, 0, -100), (60, 15, -80), {'Z': f1, 'x': f1}, False, faces='Zx', tw=30, th=18)
    box((-6, 0, 84), (10, 9, 100), {'z': f2}, False, faces='z', tw=30, th=18); box((10, 0, 80), (30, 15, 100), {'z': f1, 'x': f1}, False, faces='zx', tw=30, th=18); box((30, 0, 86), (60, 9, 100), {'z': f2}, False, faces='z', tw=30, th=18); box((-22, 0, 74), (-6, 10.5, 96), {'z': hw, 'X': hw}, False, faces='zX', tw=14, th=10.5)
    for a, b, h in (((-3.8, -100), (14.2, -83.6), 9), ((13.8, -108), (34, -83.6), 6)): box((a[0], h, a[1]), (b[0], h + .5, b[1]), rf, faces='Zy')
    for x, z in ((14.7, -50), (14.7, -24), (14.7, 3), (14.7, 30), (14.7, 56)): lamp(x, z, 8.2, galv, (2.2, 0)); 
    box((2.4, 1.15, -47), (4.95, 3.95, -36), hw, False, tw=14, th=2.9); box((2.5, .85, -46.8), (4.85, 1.15, -36.1), dk); [lathe((x, .5, z), [(.0, -.5), (.02, -.5)], dk) for x in (2.6,) for z in (0,)]
    for z in (-37.6, -39.0, -40.4):
        for x in (2.5, 4.55): c = 24; t = np.linspace(0, 2 * np.pi, c, endpoint=False); mesh('wheel', [(x + s, .5 + .5 * math.cos(q), z + .5 * math.sin(q)) for s in (0, .3) for q in t], [(i, (i + 1) % c, c + (i + 1) % c, c + i) for i in range(c)] + [tuple(range(c)), tuple(range(c, 2 * c))], dk)
    for x in np.arange(24, 30, 5.5): pass
    for z in (-58, -31, 9, 41): h = R.uniform(5, 7); bush((26, .1, z), [(.4, 1.8), (1.7, 2.4), (1.9, h * .6), (1.2, h * .9), (.02, h)], 6000, .11, int(z) + 700, .15, px=False); lathe((26, 0, z), [(.12, 0), (.1, 2.2)], mat('trunk', (.08, .06, .045), rough=.9), 10)
def finish(exr):
    from grade import read, grade, grain, out
    y = grain(grade(read(exr), 1.46, (1.025, 1, 1.0), .50, 1.10, 1.08, 0, .02), .010); out(W0 + 'final.png', y)
    kit.finish('street', W0 + 'final.png', dict(id='street', name='Industrial street', eye=[0, 1.5, 0], far=42, gain=.9, shadow=.82, sun=dict(dir=list(SUN), color=[1, .98, .95], intensity=.5), lights=[dict(dir=list(SUN), size=26, color=[1, .98, .95], power=3)], view=dict(pos=[2.7, 1.45, 6.0], target=[0, .62, 0]), start='light'))
if __name__ == '__main__':
    a = [k for k in sys.argv[1:] if not k.startswith('--')]; w = int(a[0]) if a else 1024; spp = int(a[1]) if len(a) > 1 else 24
    if '--grade' in sys.argv: finish(W0 + f'raw{w}.exr'); sys.exit()
    build(); kit.pano_cam(); bk.export('street')
    if '--export' in sys.argv: sys.exit()
    kit.render(W0 + f'raw{w}', w, spp, exr=True); finish(W0 + f'raw{w}.exr')
