"""Underground garage. python3 garage.py [width] [samples]; needs the textures of garage_tex.py"""
import sys, os; sys.path.insert(0, '/home/claude/e46/tools/places')
import numpy as np, math, bpy, kit, bk
from bk import *
from texkit import noise
W0 = '/home/claude/e46/work/places/garage/'; T = W0 + 'tex/'; R = np.random.default_rng(3)
def build():
    s = bk.reset(); s.world.node_tree.nodes['Background'].inputs[0].default_value = (.35, .5, 1, 1); s.world.node_tree.nodes['Background'].inputs[1].default_value = .004
    floor = mat('floor', tex=T + 'floor.png', tint=(.70, .98, 1.45), rough_tex=T + 'floor_rough.png', spec=.7, bump=.0012, bump_scale=9)
    co = mat('concrete', tex=T + 'concrete.png', rough=.85, ext='MIRROR', noise=.25, bump_tex=.004); cod = mat('concrete dark', tex=T + 'concrete.png', rough=.9, ext='MIRROR', noise=.35, gain=.34, tint=(.86, .98, 1.12)); cob = mat('concrete blue', tex=T + 'concrete.png', rough=.85, ext='MIRROR', noise=.3, gain=.8, tint=(.86, .95, 1.08)); low = mat('plinth', tex=T + 'concrete.png', rough=.55, ext='MIRROR', noise=.3, gain=.35, tint=(.85, .95, 1.05))
    rub = mat('rubble', tex=T + 'rubble.png', rough=.62, ext='MIRROR', noise=.2, bump_tex=.02); yel = mat('yellow band', (.72, .42, .012), rough=.5)
    pa = [mat(f'pa{k}', tex=T + f'pillarA{k}.png', rough=.42) for k in range(3)]; pb = [mat(f'pb{k}', tex=T + f'pillarB{k}.png', rough=.42) for k in range(3)]; sd = [mat(f'sd{k}', tex=T + f'side{k}.png', rough=.42) for k in range(3)]; ph = mat('pillar photo', tex=T + 'pillar_photo.png', rough=.42)
    red = mat('red pipe', (.50, .018, .012), rough=.32); steel = mat('conduit', (.42, .43, .43), rough=.38, metal=.7); dark = mat('dark', (.012, .012, .014), rough=.6); grey = mat('box grey', (.42, .45, .44), rough=.5); black = mat('black', (.015, .015, .015), rough=.3); white = mat('fixture', (.7, .7, .68), rough=.4); cab = mat('red box', (.36, .018, .02), rough=.35)
    H = 3.3; BL = 2.45; PZ = -4.0; WZ = -7.3
    # floor and ceiling. texture: x -12..14, z -8..13
    quad((-12, 0, -8), (26, 0, 0), (0, 0, 21), floor); quad((14, 0, -8), (8, 0, 0), (0, 0, 21), mat('floor2', (.10, .10, .11), rough=.3, bump=.002, bump_scale=6)); quad((-12, H, 7.6), (26, 0, 0), (0, 0, -12), cod, 4, 1.4)
    for x in np.arange(-10.5, 14, 3): box((x, H - .025, -4.2), (x + .05, H, 7.6), cod, faces='xXy')
    for z in (-1.4, 1.2, 3.8, 6.2): box((-12, H - .02, z), (14, H, z + .04), cod, faces='zZy')
    # back row: beam, low bay ceiling, walls
    def row(sg, z0, zb, zw, cuts, wall):          # sg -1 back row, +1 front row
        f = 'Z' if sg < 0 else 'z'
        for a, b in cuts:
            box((a, BL, zb), (b, H, zb + sg * .55), {f: co, 'y': cod}, True, faces=f + 'y', tw=10, th=.85, off=(R.uniform(0, 9), 0)); z1, z2 = zb + sg * .55, zw
            quad((a, 2.85, max(z1, z2)), (b - a, 0, 0), (0, 0, -abs(z2 - z1)), cod, 4, 1.2)
            if wall == 'rubble':
                n, k = int((b - a) / .035), 66; u, v = np.meshgrid(np.linspace(0, b - a, n), np.linspace(2.22, 0, k)); d = (noise(k, n, 22, int(a * 10) % 97, 4, .55) - .5) * .34 + (noise(k, n, 6, int(a * 10) % 91 + 7, 2) - .5) * .06; X = a + u if sg < 0 else b - u; o = R.uniform(0, 6)
                grid(X, v, zw - sg * (.05 + d * np.clip(v * 3, .3, 1)), rub, (u + o) / 12, v / 2.4, px=12)
                quad((a if sg < 0 else b, 2.85, zw + sg * .12), (-sg * (b - a), 0, 0), (0, -.66, 0), cod, 6, .8, px=True); box((a, 2.16, zw + sg * .2), (b, 2.21, zw - sg * .10), cod, faces='yY' + f)
            else:
                quad((a if sg < 0 else b, 2.85, zw), (-sg * (b - a), 0, 0), (0, -1.70, 0), co, 6, .85, (R.uniform(0, 6), 0)); quad((a if sg < 0 else b, 1.15, zw), (-sg * (b - a), 0, 0), (0, -1.15, 0), low, 6, .85, (R.uniform(0, 6), 0)); box((a, 1.1, zw), (b, 1.2, zw - sg * .004), yel, faces=f)
    row(-1, PZ, -4.25, WZ, [(-2.3, 2.26), (2.26, 6.9), (6.9, 14)], 'rubble'); row(1, 7.4, 7.65, 12.4, [(-12, -2.3), (-2.3, 2.28), (2.28, 14)], 'paint')
    def pillar(x0, x1, z0, z1, k, sg, front=None, force='', H=H, off=0):
        box((x0, 0, z0), (x1, H, z1), {('Z' if sg < 0 else 'z'): front or (pa if k % 2 == 0 else pb)[k % 3], ('z' if sg < 0 else 'Z'): sd[k % 3], 'x': sd[k % 3], 'X': sd[(k + 1) % 3]}, True, faces='xXzZ', force=force, th=3.3, off=(0, off)); box((x0 - .02, 0, z0 - .02), (x1 + .02, .03, z1 + .02), co); curtains(x0, x1, z0, z1, 0, H, 1.6 if abs(x0) < 3 and sg < 0 else 1.5, 1.045 if abs(x0) < 3 and sg < 0 else 1)
    pillar(2.1, 2.42, -5, PZ, 0, -1, ph); pillar(-2.5, -2.1, -4.65, PZ, 0, -1, off=3.3 - BL, H=BL)
    for k, x in enumerate((6.72, 11.25)): pillar(x, x + .34, -5, PZ, k + 1, -1, **(dict(off=3.3 - BL, H=BL) if k == 0 else {}))
    pillar(-7.2, -6.86, -5, PZ, 3, -1, off=3.3 - BL, H=BL)
    for k, x in enumerate((-11.5, -7.1, -2.46, 2.12, 6.72, 11.2)): pillar(x, x + .34, 7.4, 8.3, k + 1, 1, **(dict(off=3.3 - BL, H=BL) if k in (1, 2, 4) else {}))
    # beams across the lane; the left one is in the photo
    for x0, x1, m in ((-2.74, -2.1, cob), (6.72, 7.3, co), (-7.4, -6.86, co)): box((x0, BL, -4.25), (x1, H, 7.65), {'x': m, 'X': m, 'y': cod}, True, faces='xXy', tw=10, th=.85, off=(R.uniform(0, 5), 0))
    # side walls of the bay, washed in red
    sw = mat('side wall', tex=T + 'concrete.png', rough=.5, ext='MIRROR', noise=.2, gain=.62)
    quad((-2.1, 2.85, WZ), (0, 0, -WZ - 4.65), (0, -2.85, 0), sw, 6, .85, (2, .1)); quad((2.1, 2.85, -5), (0, 0, WZ + 5), (0, -2.85, 0), sw, 6, .85, (4, .1)); quad((2.42, 2.85, WZ), (0, 0, -WZ - 5), (0, -2.85, 0), sw, 6, .85, px=False)
    # technical wall left of the bay, with the open door of the photo
    tz = -5.3; wall = lambda x0, x1, y0, y1: quad((x0, y1, tz), (x1 - x0, 0, 0), (0, y0 - y1, 0), cob, 6, .85, (x0 + 12, 3.3 - y1))
    wall(-3.45, -2.4, 0, 2.6); wall(-4.7, -3.45, 2.02, 2.6); wall(-7.0, -4.7, 0, 2.6); box((-7, BL, -4.25), (-2.74, H, -4.8), {'Z': cob, 'y': cod}, True, faces='Zy', tw=10, th=.85); quad((-7, 2.6, -4.8), (4.6, 0, 0), (0, 0, -.5), cod, 3, 1)
    box((-4.7, 0, tz - 2.6), (-3.45, 2.02, tz), {'x': low, 'X': low, 'z': low, 'Y': low, '': low}, False, faces='xXzY'); 
    for q in ('x', 'X'): pass
    bpy.context.view_layer.update()
    in_ = mat('inside', (.05, .055, .065), rough=.9); quad((-3.45, 2.02, tz), (0, 0, -2.6), (0, -2.02, 0), in_, px=False); quad((-4.7, 2.02, tz - 2.6), (0, 0, 2.6), (0, -2.02, 0), in_, px=False); quad((-4.7, 2.02, tz - 2.6), (1.25, 0, 0), (0, -2.02, 0), in_, px=False); proxy([(-4.7, 0, tz), (-3.45, 0, tz), (-3.45, 2.02, tz), (-4.7, 2.02, tz)], [(0, 1, 2, 3)]); quad((-4.7, 2.02, tz), (1.25, 0, 0), (0, 0, -2.6), in_, px=False)
    for a, b in (((-4.76, 0), (-4.7, 2.08)), ((-3.45, 0), (-3.39, 2.08)), ((-4.76, 2.02), (-3.39, 2.08))): box((a[0], a[1], tz - .1), (b[0], b[1], tz + .025), grey)
    for k in range(3): q = np.linspace(0, 2 * np.pi, 25); tube([(-4.15 + .1 * k + .30 * math.cos(t), .31 + .012 * k + .30 * math.sin(t), tz - .75 + .1 * k + .05 * math.sin(t)) for t in q], .085, black, bend=.01)
    box((-3.35, 2.12, tz), (-2.85, 2.5, tz + .22), grey); box((-3.31, 2.28, tz + .22), (-3.27, 2.32, tz + .235), black); box((-3.02, .98, tz), (-2.52, 1.68, tz + .17), cab); box((-2.98, 1.1, tz + .17), (-2.9, 1.18, tz + .18), black)
    for r_, y0, y1, c in ((.19, 0, .03, (.03, .03, .03)),): lathe((-3.5, 0, tz + .62), [(.0, y1), (r_, y1), (r_, y0)][::-1], black)
    for y0, y1, c in ((.03, .2, (.62, .10, .03)), (.2, .32, (.7, .7, .68)), (.32, .46, (.62, .10, .03)), (.46, .56, (.7, .7, .68)), (.56, .7, (.62, .10, .03))): rr = lambda y: .135 - .15 * y; lathe((-3.5, 0, tz + .62), [(rr(y0), y0), (rr(y1), y1)], mat(f'cone{y0}', c, rough=.45))
    tube([(-3.02, 1.06, tz + .1), (-3.2, 1.06, tz + .1), (-3.2, 0, tz + .1)], .038, red); tube([(-7, 2.36, tz + .35), (-3.0, 2.36, tz + .35)], .05, red)
    for y in (2.42, 2.47): tube([(-7, y, -4.95), (-2.6, y, -4.95)], .011, steel)
    tube([(-2.95, 2.5, tz + .03), (-2.95, 1.68, tz + .03)], .012, steel); tube([(-2.87, 2.5, tz + .03), (-2.87, 1.68, tz + .03)], .012, steel)
    # what hangs on the left pillar and its beam, as in the photo
    zf = PZ + .02
    tube([(-2.085, 3.24, 7), (-2.085, 3.24, -4.18), (-2.085, 2.52, -4.18), (-2.3, 2.42, -4.1), (-2.42, 2.40, zf), (-2.42, 1.98, zf)], .013, steel, bend=.09); tube([(-2.085, 3.20, 7), (-2.085, 3.20, -4.13), (-2.085, 2.50, -4.13), (-2.22, 2.38, zf), (-2.22, 1.88, zf), (-2.40, 1.72, zf), (-2.40, 1.02, zf), (-2.5, .98, zf)], .013, steel, bend=.07)
    box((-2.50, 1.86, PZ), (-2.2, 1.97, PZ + .07), white); box((-2.26, 1.89, PZ + .07), (-2.22, 1.94, PZ + .074), mat('green led', (.1, .6, .1), emit=(.3, 1, .25, 6))); box((-2.43, 1.26, PZ), (-2.36, 1.36, PZ + .05), grey); box((-2.14, 3.12, -4.22), (-2.04, 3.28, -4.08), grey)
    # red sprinkler pipe: along the beam, down in front of the bay, along the back wall
    tube([(-1.75, 3.18, -1.9), (-1.75, 3.18, -4.1), (-1.22, 3.02, -4.14), (-1.22, 2.36, -4.2), (-1.0, 2.30, -4.6), (-.6, 2.30, -6.7)], .042, red, bend=.10); tube([(-2.1, 2.30, -6.72), (14, 2.30, -6.72)], .055, red)
    for z in (-1.9, -2.35): box((-1.81, 3.12, z - .05), (-1.69, 3.24, z + .05), red); tube([(-1.75, 3.3, z - .6), (-1.75, 3.2, z - .6)], .008, steel)
    tube([(-11, 3.05, 5.9), (14, 3.05, 5.9)], .055, red); tube([(-3.8, 3.05, 5.9), (-3.8, 3.05, -3.9)], .035, red); tube([(4.6, 3.05, 5.9), (4.6, 3.05, -2)], .035, red)
    for x in (-9, -5.5, 0.4, 4.6, 9): tube([(x, 3.3, 5.9), (x, 3.0, 5.9)], .008, steel)
    for y in (3.24, 3.2): tube([(-12, y, 7.6), (14, y, 7.6)], .013, steel)
    for x in (-.8, 3.6): tube([(x, 3.28, -4.1), (x, 3.28, 7.5)], .012, steel)
    # vents and ducts above the rubble
    box((-1.0, 2.36, WZ - .1), (.25, 2.72, WZ + .16), cod); box((-.62, 2.42, WZ + .16), (.12, 2.68, WZ + .175), grey); box((-.58, 2.45, WZ + .175), (.08, 2.65, WZ + .18), dark)
    for k in range(9): box((-.58, 2.455 + k * .022, WZ + .18), (.08, 2.461 + k * .022, WZ + .19), mat('slat', (.05, .05, .05), rough=.5))
    box((2.6, 2.4, WZ + .1), (13, 2.75, WZ + .55), mat('duct', (.33, .34, .35), rough=.35, metal=.8), faces='yZ'); 
    for x in np.arange(3.4, 13, 1.2): box((x, 2.38, WZ + .08), (x + .03, 2.77, WZ + .57), mat('duct', (0, 0, 0)))
    # partition right of the bay beyond the photo, end walls
    wl = [(x, y, z) for x in (0,) for y in (0,) for z in (0,)]
    quad((-12, H, 12.4), (0, 0, -20.4), (0, -2.15, 0), co, 6, .85); quad((-12, 1.15, 12.4), (0, 0, -20.4), (0, -1.15, 0), low, 6, .85); box((-12, 1.1, -8), (-11.996, 1.2, 12.4), yel, faces='X')
    # roller door in the end wall at -x
    sl = mat('slats', (.30, .32, .33), rough=.38, metal=.5)
    for k in range(27): y = k * .1; quad((-11.9, y + .1, 4.6), (0, 0, -4.6), (.03, -.05, 0), sl, px=False); quad((-11.87, y + .05, 4.6), (0, 0, -4.6), (-.03, -.05, 0), sl, px=False)
    quad((-11.9, 2.7, 4.6), (0, 0, -4.6), (0, -2.7, 0), None or dark)
    for a, b in (((-12, 0, 4.6), (-11.78, 2.95, 4.85)), ((-12, 0, -.25), (-11.78, 2.95, 0)), ((-12, 2.7, -.25), (-11.7, 3.1, 4.85))): box(a, b, yel if a[1] == 0 else grey, True)
    box((-11.95, 3.12, 1.9), (-11.88, 3.28, 2.5), mat('exit', (.02, .3, .08), emit=(.05, 1, .30, 1.2)))
    # ramp to the street at +x: cold light comes down
    for z0, z1 in ((-8, -.4), (4.4, 12.4)): quad((14, H, z0), (0, 0, z1 - z0), (0, -2.15, 0), co, 6, .85); quad((14, 1.15, z0), (0, 0, z1 - z0), (0, -1.15, 0), low, 6, .85); box((13.996, 1.1, z0), (14, 1.2, z1), yel, faces='x')
    quad((14, H, -.4), (0, 0, 4.8), (0, -.55, 0), co, 6, .85); rp = mat('ramp', tex=T + 'floor.png', rough=.35, tint=(.6, .62, .68)); mesh('ramp', [(14, 0, 4.4), (14, 0, -.4), (22, 1.35, -.4), (22, 1.35, 4.4)], [(3, 2, 1, 0)], mat('ramp c', tex=T + 'concrete.png', gain=.5, rough=.35, ext='MIRROR', bump=.01, bump_scale=7), [(0, 0), (.4, 0), (.4, 8), (0, 8)]); proxy([(14, 0, 4.4), (14, 0, -.4), (22, 1.35, -.4), (22, 1.35, 4.4)], [(3, 2, 1, 0)], None)
    quad((14, 4.2, 4.4), (8, 0, 0), (0, -4.2, 0), co, 6, .85); quad((22, 4.2, -.4), (-8, 0, 0), (0, -4.2, 0), co, 6, .85); quad((14, 2.75, 4.4), (8, 1.35, 0), (0, 0, -4.8), cod, 4, 1.4); quad((22, 4.2, -.4), (0, 0, 4.8), (0, -4.2, 0), mat('street light', (.2, .2, .2), emit=(.30, .52, 1, 1.5)))
    for z in (-.4, 4.2): box((13.8, 0, z), (14.0, 2.75, z + .2), yel, True, faces='xzZ')
    # partitions between some bays, cars under cloths
    for x, sg in ((-7.0, 1), (6.9, 1)): box((x - .06, 0, 8.3), (x + .06, 2.85, 12.4), co, True, faces='xX', tw=6, th=.85)
    cl = [mat('cloth a', (.30, .31, .33), rough=.55, bump=.003, bump_scale=25), mat('cloth b', (.36, .31, .23), rough=.75, bump=.003, bump_scale=25), mat('cloth c', (.05, .08, .16), rough=.6, bump=.003, bump_scale=25)]
    covered(4.55, -5.25, .03, cl[0], 1); covered(-4.8, 10.0, 3.1, cl[1], 5, 1.02, 1.12, 1.0); covered(9.1, 10.1, 3.2, cl[2], 9, .98, 1.0, .95)
    return s
def lights():
    tubeE = lambda c, e: mat(f'tube{c}{e}', (.8, .8, .8), emit=(*c, e)); hs = bk._mat['fixture']; out = []
    warm, cold, sod = (1, .80, .55), (.62, .80, 1), (1, .72, .46)
    def fx(x, z, c, w, along='x', L=1.25, e=14, y=3.17):
        a = (L / 2, .05) if along == 'x' else (.05, L / 2); box((x - a[0], y, z - a[1]), (x + a[0], y + .07, z + a[1]), hs); tube([(x - a[0] * .96, y - .03, z), (x + a[0] * .96, y - .03, z)] if along == 'x' else [(x, y - .03, z - a[1] * .96), (x, y - .03, z + a[1] * .96)], .02, tubeE(c, e))
        if w: area((x, y - .07, z), (x, 0, z), (L, .12) if along == 'x' else (.12, L), c, w)
        out.append(((x, y - .03 - 1.5, z), c, e))
    fx(3.3, 1.9, (1, .85, .66), 120, 'x'); fx(-.6, 4.7, (1, .68, .40), 80, 'x'); fx(-4.9, 1.0, cold, 26, 'z'); fx(9.6, 2.2, cold, 45, 'x'); fx(-9.4, 2.4, sod, 34, 'z'); fx(0, 10.4, cold, 22, 'x', y=2.7); fx(-9.3, 10.2, cold, 16, 'x', y=2.7); fx(4.7, 10.2, warm, 0, 'x', y=2.7, e=.15); fx(9.2, -5.4, cold, 10, 'x', y=2.7)
    # the light of the photo: hard, from the front, onto pillars and beam
    spot((1.2, 1.5, 5.2), (1.7, 1.7, -4), 62, (1, .89, .74), 900, .9, .10); spot((-.6, 1.7, 4.2), (-2.9, 2.2, -3.6), 58, (.70, .84, 1), 480, .9, .08)
    # tail lights: red on the rubble wall and the floor
    for x in (-.75, .75): area((x, .62, -5.95), (x * 1.25, .50, -7.3), (.34, .16), (1, .006, .012), 21, 160)
    point((0, .7, -5.8), (1, .008, .014), 6, .2)
    area((.4, 2.75, -5.5), (-.2, 1.5, -7.3), (2.6, .15), (.50, .58, 1), 14, 150)
    # cold light down the ramp
    area((20, 3.2, 2), (12, .3, 2), (3, 2), (.32, .55, 1), 150, 120)
    # curved light lines of the headlamps on the floor
    m = mat('swirl', (0, 0, 0), emit=(1, 1, 1, 3.0), emit_tex=T + 'swirl.png'); n = m.node_tree; p = n.nodes['Principled BSDF']; o = n.nodes['Material Output']; em = n.nodes.new('ShaderNodeEmission'); t = [k for k in n.nodes if k.type == 'TEX_IMAGE'][0]; g = n.nodes.new('ShaderNodeMix'); g.data_type = 'RGBA'; g.blend_type = 'MULTIPLY'; g.inputs[0].default_value = 1; n.links.new(t.outputs[0], g.inputs[6]); g.inputs[7].default_value = (1, 1, 1, 1); n.links.new(g.outputs[2], em.inputs[0]); em.inputs[1].default_value = .62; tr = n.nodes.new('ShaderNodeBsdfTransparent'); ad = n.nodes.new('ShaderNodeAddShader'); n.links.new(em.outputs[0], ad.inputs[0]); n.links.new(tr.outputs[0], ad.inputs[1]); n.links.new(ad.outputs[0], o.inputs[0])
    quad((-2.2, .002, 2.3), (5.6, 0, 0), (0, 0, 2.7), m, px=False)
    return out
def finish(exr, L):
    from grade import read, grade, grain, out
    import numpy as np
    x = read(exr); r, m = x[..., 2], np.maximum(x[..., 1], x[..., 0]); pink = np.clip((r / np.maximum(m, 1e-5) - 1.15) / 1.2, 0, 1) * np.clip((x[..., 0] / np.maximum(x[..., 1], 1e-5) - .80) / .25, 0, 1)      # only the red light, not the orange floor
    x[..., :2] *= (1 - .55 * pink)[..., None]; y = grain(grade(x, 1.8, (.985, 1, 1.05), .60, 1.10, 1.04, .02, .035), .012); out(W0 + 'final.png', y)
    P = [dict(dir=[round(float(v), 3) for v in p], size=6 if e > 1 else 1, color=list(c), power=18 if e > 1 else 0) for p, c, e in L if e > 1]
    P += [dict(dir=[14, .3, 2], size=8, color=[.35, .58, 1], power=10), dict(dir=[-.75, -.8, -7.2], size=7, color=[1, .03, .05], power=7), dict(dir=[.75, -.8, -7.2], size=7, color=[1, .03, .05], power=7)]
    kit.finish('garage', W0 + 'final.png', dict(id='garage', name='Garage', eye=[0, 1.5, 0], far=60, gain=1.1, shadow=.9, sun=dict(dir=[1.2, 2.2, 4.5], color=[1, .84, .64], intensity=.7), lights=P[:12], view=dict(pos=[2.5, 1.3, 6.3], target=[0, .62, 0]), start='dark'))
if __name__ == '__main__':
    w = int(sys.argv[1]) if len(sys.argv) > 1 else 1024; spp = int(sys.argv[2]) if len(sys.argv) > 2 else 24
    build(); L = lights()
    if '--grade' in sys.argv: finish(W0 + f'raw{w}.exr', L); sys.exit()
    kit.pano_cam(); bk.export('garage')
    if '--export' in sys.argv: sys.exit()
    kit.render(W0 + f'raw{w}', w, spp, exr=True)
    finish(W0 + f'raw{w}.exr', L)
