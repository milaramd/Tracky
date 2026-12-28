"""Loading dock. python3 dock.py [width] [samples] [--grade]; needs the textures of dock_tex.py"""
import sys, os; sys.path.insert(0, '/home/claude/e46/tools/places')
import numpy as np, math, bpy, kit, bk
from bk import *
W0 = '/home/claude/e46/work/places/dock/'; T = W0 + 'tex/'; R = np.random.default_rng(5); SUN = (-.76, .62, .15)
def build():
    bk.reset(); bk.world_exr(T + 'sky.exr', 1.0); bk.sun(SUN, (1, .82, .60), 2.1, 3.5)
    gr = mat('ground', tex=T + 'ground.png', rough=.78, spec=.35, bump=.002, bump_scale=130); g2 = mat('ground far', tex=T + 'asphalt.png', rough=.8, ext='MIRROR', noise=.18, gain=.96)
    quad((-12, 0, -12), (24, 0, 0), (0, 0, 24), gr); 
    for o, u, v in (((-60, -.001, -14.2), (48, 0, 0), (0, 0, 94)), ((12, -.001, -14.2), (48, 0, 0), (0, 0, 94)), ((-12, -.001, -14.2), (24, 0, 0), (0, 0, 2.2)), ((-12, -.001, 12), (24, 0, 0), (0, 0, 68))): quad(o, u, v, g2, 24, 24, (o[0] + 72, o[2] + 48))
    fz = -14.2; fac = mat('facade', tex=T + 'facade.png', rough=.55, spec=.4, ext='REPEAT')
    with outline(5, 5): quad((-32, 11.15, fz), (60, 0, 0), (0, -11.15, 0), fac, 60, 11.15); co = mat('concrete', tex=W0 + '../garage/tex/concrete.png', rough=.85, ext='MIRROR', noise=.3, gain=.8, tint=(.95, .98, 1.0)); dk = mat('rubber', (.018, .018, .02), rough=.55); door = mat('door', (.42, .44, .46), rough=.4); st = mat('steel', (.10, .11, .12), rough=.5, metal=.4); galv = mat('galv', (.42, .43, .44), rough=.4, metal=.6)
    box((-32, 10.8, fz - .3), (28, 11.15, fz + .12), mat('trim', (.55, .56, .56), rough=.4), faces='Zy'); box((-32, 7.6, fz), (28, 7.66, fz + .10), mat('sill', (.6, .59, .56), rough=.5), faces='ZYy')
    # docks: number, x of its middle, container (1, 2 = the two fronts of the photo, None = closed door, 0 = open and dark)
    fr = [mat(f'front{k}', tex=T + f'front{k}.png', rough=.4) for k in (1, 2)]; sd = mat('side', tex=T + 'side.png', rough=.4, ext='MIRROR'); sdb = mat('side blue', tex=T + 'side.png', rough=.45, ext='MIRROR', tint=(.16, .30, .46)); sdr = mat('side red', tex=T + 'side.png', rough=.5, ext='MIRROR', tint=(.42, .13, .08)); top = mat('container top', (.5, .5, .5), rough=.6)
    def container(x, z0, z1, y, front=None, s=sd, legs=True, px=True, back=None):
        box((x - 1.22, y, z0), (x + 1.22, y + 2.9, z1), {'x': s, 'X': s, 'Z': front or s, 'z': back or s, 'Y': top, 'y': dk}, px, tw=None, th=None)
        if legs:
            for lx in (x - 1.05, x + 1.05):
                for lz in (z1 - .35, z0 + .6): box((lx - .06, 0, lz - .06), (lx + .06, y, lz + .06), st); tube([(lx, .05, lz + .75), (lx, y - .05, lz)], .045, st); box((lx - .2, 0, lz - .2), (lx + .2, .03, lz + .95), st)
            box((x - 1.1, .55, z1 - .38), (x + 1.1, .63, z1 - .30), st)
    for n, x, k in ((3, -11.6, 2), (4, -7.4, None), (5, -3.2, 1), (6, 1.0, 0), (7, 5.2, 2), (8, 9.4, None), (9, 13.6, 1), (None, 17.8, None), (None, -15.8, None), (None, -20, 0), (None, 22, 0)):
        box((x - 1.75, 1.05, fz), (x + 1.75, 4.25, fz + .06), dk, faces='ZxXYy')
        if k is None:
            for j in range(6): box((x - 1.35, 1.12 + j * .5, fz + .06), (x + 1.35, 1.60 + j * .5, fz + .09), door, faces='ZYy')
            box((x - .35, 2.72, fz + .09), (x + .35, 2.95, fz + .10), mat('pane', (.02, .025, .03), rough=.1))
        for bx in (-1.0, 1.0): box((x + bx - .12, .6, fz), (x + bx + .12, 1.05, fz + .16), dk)
        if n: quad((x + 1.45, 4.98 - .28, fz + .075), (.62, 0, 0), (0, -.56, 0), mat(f'sign{n}', tex=T + f'sign{n}.png', rough=.5), px=False); box((x + 1.43, 4.12, fz), (x + 2.09, 4.72, fz + .07), dk, faces='xXYy')
        if k:
            with outline(1.75, -4, lambda n, p, q: abs(p[0] - q[0]) < .01 and abs(p[2] - q[2]) < .01), outline(1.75, -5, lambda n, p, q: n[1] > .5): container(x, fz + .1, -8.1 - (.15 if k == 2 else 0), 1.1, fr[k - 1])
    with outline(1.75, -4, lambda n, p, q: abs(p[0] - q[0]) < .01 and abs(p[2] - q[2]) < .01), outline(1.75, -5, lambda n, p, q: n[1] > .5): container(1.0, fz + .1, -8.0, 1.1, fr[0])
    # wall lamps with their yellow light
    for x in (-9.8, 8.3): box((x - .45, 9.55, fz), (x - .15, 9.75, fz + .5), st); box((x + .15, 9.55, fz), (x + .45, 9.75, fz + .5), st); area((x, 9.5, fz + .55), (x, 6.5, fz - .1), (.8, .25), (1, .80, .16), 62, 150)
    # kerb stones and red blocks by the containers
    for x, z, a, c in ((-1.1, -9.2, 1.9, co), (3.1, -8.9, 1.6, co), (7.3, -9.3, 1.9, co), (-5.4, -9.0, 1.8, co)): box((x - a / 2, 0, z - .16), (x + a / 2, .22, z + .16), c, tw=3, th=.85)
    rd = mat('red block', (.45, .03, .02), rough=.5)
    for x in (4.35, 4.75): box((x - .14, 0, -10.2), (x + .14, .34, -9.9), rd)
    # stacked containers on both sides of the yard
    for G in ([(-21, 2.8, 0, sdb), (-21, 2.8, 2.9, sd), (-21, 9.2, 0, sd), (-21, 9.2, 2.9, sdr), (-21, 15.6, 0, sdr)], [(22, 5, 0, sd), (22, 5, 2.9, sdb), (22, 11.4, 0, sdr), (22, 11.4, 2.9, sd), (22, 17.8, 0, sdb)]):
        with outline(4, 4):
            for x, z, y, s in G: container(x, z - 3.03, z + 3.03, y, s, s, False, back=s)
    # far side: low wall, wire fence, trees, another hall
    box((-34, 0, 22), (34, .75, 22.25), co, True, faces='zY', tw=10, th=.85)
    for x in np.arange(-34, 34.1, 2.6): lathe((x, .75, 22.12), [(.025, 0), (.025, 1.7)], galv, 8)
    w = mat('wire', (.30, .32, .33), rough=.5, metal=.5)
    for y in np.arange(.85, 2.45, .16): tube([(-34, y, 22.12), (34, y, 22.12)], .004, w)
    for x in np.arange(-34, 34, .20): tube([(x, .78, 22.12), (x, 2.42, 22.12)], .003, w)
    for x in np.arange(-33, 34, 2.05):
        h = R.uniform(1.5, 2.1); bush((x, 0, 24.3 + R.uniform(-.3, .3)), [(1.0, .05), (1.25, .6), (1.2, h * .7), (.75, h * .95), (.02, h)], 2600, .085, int(x * 10) + 900, px=False)
    for x in (-25, -17.5, -11, 1.5, 8, 17, 24.5): h = R.uniform(4.8, 7.4); bush((x, 0, 27 + R.uniform(-1, 1)), [(.9, .3), (1.55, 1.0), (1.4, h * .4), (.95, h * .7), (.4, h * .92), (.02, h)], 8000, .10, int(x * 7) + 400, px=False)
    f2 = mat('facade2', tex=T + 'facade.png', rough=.6, ext='REPEAT', gain=.8, tint=(.86, .95, 1.05)); quad((26, 9.6, 40), (-44, 0, 0), (0, -9.6, 0), f2, 60, 11, px=False); quad((-24, 7.5, 46), (-36, 0, 0), (0, -7.5, 0), mat('hall3', tex=T + 'side.png', ext='MIRROR', gain=.75, rough=.6), 14, 7.5, px=False); box((-32, 0, fz - .1), (-31.9, 11, fz), co)
    quad((28, 11, fz - 20), (0, 0, 20), (0, -11, 0), fac, px=False)
    quad((60, 9, -34), (0, 0, 46), (0, -9, 0), f2, 60, 11, px=False) ; quad((-60, 8, 14), (0, 0, -50), (0, -8, 0), f2, 60, 11, (20, 1), px=False)
    for x, z, a in ((-10.6, 17.5, 1.7), (12.5, 18.5, -1.7), (-16.5, -7, 1.5)): lamp(x, z, 7.5, galv, (a, 0))
    return []
def finish(exr, L):
    from grade import read, grade, grain, out
    y = grain(grade(read(exr), 1.5, (.975, 1, 1.045), .62, 1.22, 1.0, .008, .02), .010); out(W0 + 'final.png', y)
    kit.finish('dock', W0 + 'final.png', dict(id='dock', name='Loading dock', eye=[0, 1.5, 0], far=46, gain=1.0, shadow=.82, sun=dict(dir=list(SUN), color=[1, .85, .66], intensity=1.6), lights=[dict(dir=list(SUN), size=9, color=[1, .86, .68], power=14), dict(dir=[-9.8, 8, fz_], size=3, color=[1, .8, .2], power=6), dict(dir=[8.3, 8, fz_], size=3, color=[1, .8, .2], power=6)], view=dict(pos=[-4.0, 1.25, 5.5], target=[0, .62, 0]), start='light'))
fz_ = -14.2
if __name__ == '__main__':
    a = [k for k in sys.argv[1:] if not k.startswith('--')]; w = int(a[0]) if a else 1024; spp = int(a[1]) if len(a) > 1 else 24
    if '--grade' in sys.argv: finish(W0 + f'raw{w}.exr', []); sys.exit()
    L = build(); kit.pano_cam(); bk.export('dock')
    if '--export' in sys.argv: sys.exit()
    kit.render(W0 + f'raw{w}', w, spp, exr=True); finish(W0 + f'raw{w}.exr', L)
