"""Build the yellow-pillared garage. Run from the repo with Python + bpy, numpy and cv2.

python tools/places/yellow_bay.py --place
python tools/places/yellow_bay.py --scene --render front angle side aisle [--car PATH.glb]
The optional car is imported only after publishing the empty environment.
The first command builds the projection GLB, panorama and lighting settings.
Use tools/places/index.py for the places list and thumbnails. In the viewer
near_* objects have baked vertex colours and cut away during inspection.
Other surfaces use the room projection, with directions measured from bk.EYE.
"""
import argparse
from contextlib import contextmanager
import math
from pathlib import Path
import random

import bpy
from mathutils import Vector
import numpy as np

import bk
from bk import B, mat, mesh, tube, area, lathe
import kit

ROOT = Path(__file__).resolve().parents[2]
kit.ROOT = str(ROOT) + '/'
PID = 'yellow-bay'
H = 2.64
BACK = -2.52
SIDE = -4.25
LINE = 2.22
PIER = 2.055
LEFT = -1.274
RIGHT = 3.736
rng = random.Random(705)
scene = bk.reset()
near = {}
lights = []


@contextmanager
def section(label, foreground=False):
    """Keep parts editable in Blender, and separate near objects for the orbit viewer."""
    base = scene.collection
    first = len(base.objects)
    yield
    collection = bpy.data.collections.new(label)
    base.children.link(collection)
    for obj in list(base.objects)[first:]:
        collection.objects.link(obj)
        base.objects.unlink(obj)
    if foreground:
        near[label] = collection


def block(name, centre, size, material, edge=0, proxy=False):
    c = np.array(centre)
    h = np.array(size) / 2
    v = [c + h * [x, y, z] for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3),
         (0, 4, 6, 2), (1, 3, 7, 5)]
    if proxy:
        bk.proxy(v, f)
    obj = mesh(name, v, f, material)
    if edge:
        bevel = obj.modifiers.new('Edge radius', 'BEVEL')
        bevel.width = edge
        bevel.segments = 3
        bevel.harden_normals = True
    return obj


def mineral(name, color, rough, contrast, scale, depth, stretch=(1, 1, 1), wear=False):
    """World-scale mottling and a finer grain, continuous over formwork joints."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = mat(name, color, rough=rough)
    nodes = m.node_tree.nodes
    link = m.node_tree.links.new
    p = nodes['Principled BSDF']
    pos = nodes.new('ShaderNodeNewGeometry')
    pos.location = (-1200, 0)
    vec = nodes.new('ShaderNodeVectorMath')
    vec.operation = 'MULTIPLY'
    vec.inputs[1].default_value = stretch
    link(pos.outputs['Position'], vec.inputs[0])
    vec.location = (-1000, 0)
    last = None
    for i, freq in enumerate((scale, scale * 8)):
        n = nodes.new('ShaderNodeTexNoise')
        n.location = (-790, 180 - i * 400)
        link(vec.outputs[0], n.inputs['Vector'])
        n.inputs['Scale'].default_value = freq
        n.inputs['Detail'].default_value = 5
        n.inputs['Roughness'].default_value = .66
        n.inputs['Distortion'].default_value = .27
        ramp = nodes.new('ShaderNodeValToRGB')
        ramp.location = (-545, 180 - 400 * i)
        link(n.outputs[0], ramp.inputs[0])
        lo, hi = ramp.color_ramp.elements
        lo.position, hi.position = .32, .67
        lo.color = (*(np.array(color) * (1 - contrast) if not i else [.76] * 3), 1)
        hi.color = (*(np.minimum(np.array(color) * (1 + contrast), 1) if not i else [1] * 3), 1)
        if wear and i:
            chip = ramp.color_ramp.elements.new(.38)
            chip.color = (.90, .88, .84, 1)
            lo.position, lo.color = .37, (.14, .12, .10, 1)
        mix = ramp.outputs[0]
        if i:
            mul = nodes.new('ShaderNodeMixRGB')
            mul.location = (-230, 160)
            mul.blend_type = 'MULTIPLY'
            mul.inputs[0].default_value = 1
            link(last, mul.inputs[1])
            link(mix, mul.inputs[2])
            link(mul.outputs[0], p.inputs['Base Color'])
        last = mix
        b = nodes.new('ShaderNodeBump')
        b.location = (-230 + i * 220, -210 - i * 120)
        b.inputs['Distance'].default_value = depth / (8 ** i)
        link(n.outputs[0], b.inputs['Height'])
        if i:
            link(prev, b.inputs['Normal'])
        prev = b.outputs['Normal']
    link(prev, p.inputs['Normal'])
    return m


floor = mineral('Power floated concrete', (.263, .242, .221), .41, .53, 1.52, .0019)
white = mineral('Chipped paint', (.88, .84, .75), .55, .25, 4, .001, wear=True)
yellow = mineral('Safety yellow', (.84, .505, .032), .71, .06, 1.9, .00012)
slab = mineral('Board marks', (.424, .381, .332), .87, .23, .95, .003, (8, .97, 1))
seal = mat('Dark joints', (.064, .052, .044))
steel = mat('Galvanised', (.48, .53, .59), metal=.76, rough=.247, bump=.00037, bump_scale=24)
bright = mat('Brushed alloy', (.62, .68, .69), metal=.85, rough=.23)
red = mat('Fire red', (.72, .021, .01), rough=.28, coat=.5)
rubber = mat('Rubber', (.018, .017, .015), rough=.73)
black = mat('Enamel', (.014, .016, .018), rough=.29)
ivory = mat('Porcelain', (.83, .81, .75), rough=.45)
glass = mat('Smoked glass', (.015, .032, .036), metal=.34, rough=.16, coat=1)


def shell():
    block('Deck', (6, -.09, 10), (21, .18, 26), floor)
    block('Soffit', (6, H + .09, 10), (21, .18, 26), slab)
    # A single surface for each wall avoids showing the top edge of the dado
    # when orbiting behind it. Project the distant rows together at the aisle.
    far_x, far_z = 5.85, 7.03
    corners = [(SIDE, BACK), (far_x, BACK), (far_x, far_z), (SIDE, far_z)]
    for i, a in enumerate(corners):
        b = corners[(i + 1) % 4]
        bk.proxy([(x, y, z) for (x, z), y in [(a, 0), (b, 0), (b, H), (a, H)]],
                 [(0, 1, 2, 3)], force=None)
        # Extend the floor behind the walls with a narrow strip of floor colour.
        # These faces are visible only from outside, facing up and away from the car.
        bk.proxy([(a[0], 0, a[1]), (b[0], 0, b[1]), (4 * b[0], -5.2, 4 * b[1]),
                  (4 * a[0], -5.2, 4 * a[1])], [(0, 1, 2, 3)], force=True)
    for y in (0, H):
        bk.proxy([(x, y, z) for x, z in corners], [(0, 1, 2, 3)], force=None)
    for face, color in [('Dado', (.172, .173, .183)), ('Limewash', (.697, .69, .655))]:
        a, b = (0, 1.12) if face == 'Dado' else (1.12, H)
        for axis, pos, start, end, deep in [
                ('x', SIDE, BACK, 22, True), ('z', BACK, SIDE, 16, False),
                ('x', 16, BACK, 22, False), ('z', 22, SIDE, 16, False),
                ('z', 11.46, -.88, 2.05, False), ('x', -.88, 11.46, 22, False)]:
            plaster = mineral(face + (' • sprayed' if deep else ' • rendered'), color,
                              .92, .23, 8, .075 if deep else .022, (2, 2, .55))
            centre, extent = (start + end) / 2, end - start
            p = (centre, (a + b) / 2, pos - .06 if pos < 0 else pos + .06)
            size = (extent, b - a, .12)
            if axis == 'x':
                p, size = p[::-1], size[::-1]
            block(face, p, size, plaster)
    for x in np.arange(-3.92, 16, .235):
        block('Plank edge', (x, H - .001, 9.5), (.0025, .003, 24), seal)
    for z in np.arange(-2.44, 22, 2.26):
        block('Cold joint', (6, H - .002, z), (20, .006, .016), slab)
    # White paint runs under columns, with breaks where the strip has worn away.
    for z in (LINE, 6.95):
        block('Stop line', (6, .0005, z), (20, .001, .079), white)
        for x in (LEFT, 1.21, RIGHT, 5.94, 8.29, 10.64, 12.99, 15.34):
            d = -1 if z == LINE else 1
            block('Bay boundary', (x, .0005, z + d * 2.375), (.078, .001, 4.68), white)
    marks = mineral('Old oil', (.065, .054, .041), .64, .83, 9, .0003)
    v, f = [], []
    for _ in range(330):
        x, z = rng.uniform(-3.7, 11), rng.uniform(-2.38, 10)
        radius = .008 + rng.random() ** 5 * .032
        f.append(tuple(range(len(v), len(v) + 10))[::-1])
        for angle in np.linspace(0, 2 * math.pi, 10, endpoint=False):
            r = radius * rng.uniform(.5, 1.3)
            v.append((x + math.sin(angle) * r, .0004, z + math.cos(angle) * r * .8))
    mesh('Floor spots', v, f, marks)
    for x, z in [(LEFT, 7), (1.29, 7), (6.36, 7), (11.26, 7), (8.29, LINE),
                 (12.99, LINE), (6.36, 11.46), (11.26, 11.46), (1.29, 11.46)]:
        block('Column', (x, H / 2, z), (.39, H, .55), yellow, .012)



def services():
    for k in range(15):
        x = SIDE + .67 + 1.34 * k
        size = .54 if k < 3 else .79
        z = BACK + .07 + size
        block('Extraction trunk', (x, H - .165, z - size / 2), (1.336, .30, size), steel, .008, True)
        block('Standing seam', (x - .661, H - .168, z - size / 2), (.018, .316, size + .018), bright, .003)
        if k % 2 == 0 or k == 3:
            block('Grille surround', (x, H - .16, z), (.563, .173, .022), bright, .006)
            block('Opening', (x, H - .16, z + .014), (.532, .143, .008), rubber)
            for u in range(-2, 3):
                block('Louvre', (x + .088 * u, H - .16, z + .021), (.009, .147, .018), steel)
        if k % 3 == 0:
            block('Hanger', (x + .4, H - .325, z - size / 2), (.04, .023, size + .06), steel)
    tube([(-3.94, H - .024, 1.23), (15.8, H - .024, 1.23)], .013, ivory)
    for x in (-1.36, .12, 3.61, 8.45, 13.18):
        lathe((x, H, 1.23), [(.001, -.085), (.04, -.083), (.06, -.06), (.06, 0)], ivory)
        tube([(x, H - .025, 1.23), (x, H - .025, 4.5)], .012, ivory)
    for z in (4.5, 10.25):
        tube([(-3.89, H - .024, z), (15.86, H - .024, z)], .016, steel)
    tube([(-2.45, H - .025, 4.5), (-2.45, H - .025, 22)], .014, steel)
    cool, warm, blue = (.76, .846, 1), (1, .61, .286), (.47, .77, 1)
    for x, z, col, power in [(-2.45, 4.5, cool, 162), (3.15, 4.5, warm, 0), (7.5, 4.5, warm, 174),
                             (13.35, 4.5, blue, 160), (-2.45, 9.45, blue, 85), (-2.45, 14.5, blue, 100),
                             (-2.45, 19.5, blue, 92), (5.5, 10.25, warm, 97), (11, 10.25, cool, 120),
                             (8.5, 15, cool, 105)]:
        y = H - .094
        block('Batten', (x, H - .037, z), (1.31, .073, .157), ivory, .012)
        for t in (-.68, .68):
            block('End cap', (x + t, H - .054, z), (.055, .106, .163), steel, .009)
        bulb = mat('Lamp ' + str(col), emit=(*col, 7)) if power else ivory
        for d in (-.04, .04):
            tube([(x - .655, y, z + d), (x + .655, y, z + d)], .022, bulb)
        if power:
            area((x, y - .035, z), (x, 0, z), (1.25, .138), col, power, glossy=True)
            lights.append(dict(dir=[x, round(y - 1.5, 3), z], color=col, size=4.5, power=power / 8))
    # Broad indirect spill from the aisle and from the warm row.
    area((-1.48, 2.29, 3.66), (-.4, .75, .1), (2.1, 1.4), (.874, .90, 1), 32)
    area((3.47, 2.32, 1.27), (1.48, .6, -.68), (2.3, 1.7), (1, .73, .47), 19)
    area((.5, 2.52, -.65), (.2, .75, .5), (3.15, 2.2), (.89, .93, 1), 27)
    area((4.1, 1.78, -.33), (0, .45, -.28), (1.38, 2.55), (1, .794, .537), 33)
    area((-.8, 1.72, .07), (-3.82, 1.5, -1.81), (1.5, 1.5), (.79, .889, 1), 24)


def column(x, extinguisher):
    z = PIER
    block('Concrete pier', (x, H / 2, z), (.398, H, .57), yellow, .009)
    # Uneven chips around the bases on the two aisle edges.
    for sign in (-1, 1):
        for i in range(28):
            h = rng.random() ** 2 * .31 + .01 if i < 21 else rng.uniform(.25, H - .02)
            t = rng.uniform(.002, .012)
            block('Chip', (x + sign * (.18 - rng.random() * .047), h, z + .2851),
                  (t * 1.24, t * 1.82, .0006), seal)
    if not extinguisher:
        return
    z += .286
    block('Safety panel', (x, 2.135, z + .006), (.255, .33, .01), ivory, .004)
    block('Red field', (x, 2.135, z + .012), (.237, .31, .004), red)
    block('Sign rule', (x, 2.049, z + .015), (.24, .009, .002), ivory)
    block('Symbol', (x - .04, 2.14, z + .016), (.06, .115, .002), ivory, .001)
    tube([(x - .039, 2.16, z + .017), (x - .039, 2.24, z + .017),
          (x - .106, 2.208, z + .017)], .007, ivory, bend=.015)
    for i in range(3):
        tube([(x + .02 + i * .026, 2.092, z + .017),
              (x + .047 + i * .026, 2.131, z + .017),
              (x + .015 + i * .026, 2.161, z + .017),
              (x + .031 + i * .026, 2.203, z + .017)], .008, ivory, bend=.026)
    font = bpy.data.curves.new('Extinguisher lettering', 'FONT')
    font.body = 'EXTINTOR'
    font.size = .039
    font.align_x = 'CENTER'
    text = bpy.data.objects.new('Panel caption', font)
    font.materials.append(ivory)
    text.location = B((x, 1.998, z + .016))
    text.rotation_euler.x = math.pi / 2
    scene.collection.objects.link(text)
    z += .106
    c = (x, 1.28, z)
    block('Cradle', (x, 1.546, z - .098), (.096, .34, .028), steel, .005)
    lathe(c, [(.001, 0), (.098, 0), (.1, .014), (.1, .071)], black)
    lathe(c, [(.097, .05), (.098, .385), (.096, .413), (.084, .439),
              (.056, .458), (.024, .464), (.024, .487)], red)
    lathe(c, [(.025, .48), (.025, .509), (.001, .509)], bright)
    for h, width, material in [(.073, .144, ivory), (.225, .013, ivory), (.257, .088, ivory),
                               (.37, .007, ivory), (.393, .004, ivory)]:
        block('Instructions', (x, 1.28 + h + width / 2, z + .098), (.104, width, .002), material)
    for h in (.101, .132, .14, .16, .19, .28, .29, .317):
        block('Label print', (x, 1.28 + h, z + .1), (.085, .003, .001), red if h == .16 else seal)
    tube([(x - .016, 1.782, z), (x - .185, 1.765, z), (x - .218, 1.603, z),
          (x - .094, 1.377, z + .047)], .011, rubber, bend=.116)
    tube([(x - .132, 1.448, z + .033), (x - .074, 1.346, z + .052)], .017, black)
    for end in (1.787, 1.835):
        tube([(x - .037, 1.788, z), (x + .026, 1.812, z), (x + .132, end, z)], .01, black, bend=.02)
    tube([(x, 1.767, z), (x, 1.767, z + .054)], .025, bright)
    tube([(x, 1.767, z + .054), (x, 1.767, z + .056)], .021, ivory)


def hoop():
    x, z = 2.439, 1.66
    for u, v in [(-.382, 0), (.382, 0), (0, .397)]:
        block('Anchor', (x + u, .008, z + v), (.074, .015, .104), steel, .003)
        for side in (-1, 1):
            block('Hinge', (x + u + side * .023, .026, z + v), (.007, .034, .041), bright, .003)
            lathe((x + u, .015, z + v + side * .038), [(.008, 0), (.008, .005), (0, .005)], bright, 6)
        tube([(x + u - .034, .03, z + v), (x + u + .034, .03, z + v)], .006, black)
    tube([(x - .382, .026, z), (x - .382, .445, z), (x + .382, .445, z),
          (x + .382, .026, z)], .018, bright, bend=.148)
    tube([(x, .024, z + .397), (x, .445, z)], .016, bright)
    tube([(x, .027, z + .397), (x, .256, z + .178)], .019, steel)
    tube([(x - .029, .445, z), (x + .029, .445, z)], .023, steel)
    for side in (-1, 1):
        tube([(x + .078 * side, .445, z), (x + .215 * side, .445, z)], .0187, red)


def wheel(name, x, y, z, radius, width, parked=True):
    """Rubber casing with a recessed inner wall and four circumferential grooves."""
    w, r = width / 2, radius
    path = [(-.78, .65), (-.94, .72), (-1, .79), (-.98, .89), (-.84, .975), (-.75, .997)]
    tread = [(a + d, s) for a in (-.48, -.16, .16, .48)
             for d, s in [(-.037, 1), (-.03, .979), (.03, .979), (.037, 1)]]
    profile = path + tread + [(-u, t) for u, t in path[::-1]]
    profile += [(.78, .61), (.7, .61), (.69, .74), (.67, .92), (-.67, .92),
                (-.69, .74), (-.7, .61), (-.78, .61), path[0]]
    def revolve(pts, material):
        obj = lathe((0, 0, 0), [(a * r, b * w) for b, a in pts], material, 40 if parked else 72)
        obj.name = name
        obj.rotation_euler.y = math.pi / 2
        obj.location = B((x, y, z))
    casing = rubber if parked else mineral('Dusty sidewall', (.077, .064, .052), .9, .55, 10, .002)
    revolve(profile, casing)
    if parked:
        for side in (-1, 1):
            revolve([(side * a, b) for a, b in [(.78, .65), (.84, .64), (.84, .59),
                                                (.66, .55), (.76, .23), (.79, .19), (.79, 0)]], steel)
            for i in range(6):
                a = math.tau * i / 6
                dz, dy = math.cos(a) * r, math.sin(a) * r
                tube([(x + side * .79 * w, y + dy * .2, z + dz * .2),
                      (x + side * .81 * w, y + dy * .55, z + dz * .55)], .012, bright)


def parked_car(x, z, paint, direction=-1, tall=1):
    """Anonymous compact cars. Glazing, wheel openings and lamp clusters read across the aisle."""
    def shape(name, rows, material):
        v, f = [], []
        for i, (h, w, nose, tail) in enumerate(rows):
            for a in np.linspace(0, math.tau, 40, endpoint=False):
                u, t = np.sin(a), np.cos(a)
                v.append((x + w * np.sign(u) * abs(u) ** .34, h * tall,
                          z + direction * ((nose + tail) / 2 * np.sign(t) * abs(t) ** .37 + (nose - tail) / 2)))
            if i:
                for j in range(40):
                    k = i * 40 + j
                    l = i * 40 + (j + 1) % 40
                    face = (k - 40, l - 40, l, k)
                    f.append(face if direction == 1 else face[::-1])
        mesh(name, v, f, material, smooth=True)
    shape('Body', [(.16, .782, 1.95, 1.94), (.25, .825, 2.02, 2),
                   (.52, .845, 2.04, 2.01), (.67, .855, 1.96, 2.02),
                   (.84, .83, 1.62, 1.96), (.94, .8, 1.09, 1.88)], paint)
    shape('Glasshouse', [(.939, .797, 1.09, 1.88), (1.24, .736, .635, 1.81),
                         (1.41, .68, .333, 1.703)], glass)
    shape('Roof', [(1.394, .69, .345, 1.718), (1.44, .674, .296, 1.656),
                   (1.482, .52, .1, 1.41), (1.49, .001, -.65, .66)], paint)
    for side in (-1, 1):
        for t in (1.29, -1.28):
            wheel('Alloy', x + .784 * side, .308, z + t, .31, .183)
        for t, u in [(.99, .27), (-.24, -.25), (-1.68, -1.46)]:
            tube([(x + .779 * side, .91 * tall, z + t * direction),
                  (x + .664 * side, 1.41 * tall, z + u * direction)], .034, paint if t != -.24 else black)
        block('Mirror', (x + side * .9, .99 * tall, z + direction * .763), (.205, .116, .14), paint, .05)
        head = block('Lamp', (x + side * .546, .637 * tall, z + direction * 1.997), (.416, .151, .158), bright, .046)
        head.rotation_euler.z = direction * side * .41
        head.data.materials[0] = mat('Reflector', (.49, .505, .53), rough=.24, metal=.36)
        for u in (.452, .579):
            p = (x + side * u, .646 * tall, z + direction * (2.072 - (u - .55) * .419))
            tube([p, (p[0], p[1], p[2] + direction * .031)], .053, bright)
        block('Running light', (x + side * .592, .262 * tall, z + direction * 2.042), (.174, .024, .023), steel)
        block('Fog light housing', (x + side * .6, .31 * tall, z + direction * 2.019), (.264, .107, .049), black, .025)
        block('Tail', (x + side * .674, .74 * tall, z - direction * 1.944), (.281, .213, .118), red, .044)
    for h, w, t in [(.61, .636, 2.004), (.319, .846, 2.036)]:
        block('Intake', (x, h * tall, z + direction * t), (w, .168, .053), black, .025)
    block('Emblem', (x, .64 * tall, z + direction * 2.041), (.079, .062, .017), bright, .007)
    block('Blank plate', (x, .451 * tall, z + direction * 2.057), (.493, .11, .016), ivory, .008)


def scooter(x, z, finish):
    for t in (-.663, .663):
        wheel('Scooter wheel', x, .229, z + t, .228, .11)
    for t, h, sizes, material in [(-.38, .508, (.46, .33, .972), finish),
                                   (-.33, .70, (.442, .139, .891), black),
                                   (.186, .267, (.41, .098, .72), black),
                                   (.50, .79, (.389, .492, .171), finish),
                                   (.565, .97, (.251, .139, .13), bright),
                                   (.668, .455, (.165, .099, .427), finish),
                                   (-.811, 1.006, (.438, .302, .373), black)]:
        block('Scooter', (x, h, z + t), sizes, material, .06)
    block('Apron', (x, .617, z + .54), (.404, .281, .123), finish, .055).rotation_euler.x = -.35
    block('Saddle', (x, .767, z - .153), (.434, .144, .72), black, .065).rotation_euler.x = .157
    block('Vent', (x, .707, z + .607), (.218, .044, .017), black, .007)
    tube([(x, .279, z + .451), (x, 1.072, z + .472)], .065, finish)
    tube([(x - .34, 1.038, z + .421), (x + .34, 1.038, z + .421)], .028, black)
    for side in (-1, 1):
        tube([(x + side * .071, .205, z + .672), (x + side * .071, .849, z + .464)], .018, bright)
        tube([(x + side * .204, 1.02, z + .432), (x + side * .34, 1.287, z + .371)], .008, bright)
        block('Scooter mirror', (x + side * .34, 1.284, z + .37), (.144, .106, .056), bright, .025)


def traffic():
    grey = mat('Pewter', (.18, .187, .19), metal=.47, rough=.35, coat=1)
    pearl = mat('Off white', (.72, .694, .621), rough=.33, coat=1)
    for x, z, m in [(2.73, 9.18, pearl), (4.997, 9.27, grey), (7.72, 9.36, black),
                    (11.94, 9.54, pearl), (14.33, 1.54, pearl), (14.37, 13.82, grey)]:
        parked_car(x, z, m)
    parked_car(7.107, -.037, black, 1, 1.116)
    parked_car(9.58, -.128, pearl, 1)
    scooter(4.76, .86, black)
    scooter(5.36, 1.37, pearl)


# Perspective cameras and the equirectangular reflection camera share the same world.
VIEWS = {
    'front': ((.623, 1.49, 6.39), (1.109, 1.19, 1.413), 17.3),
    'angle': ((3.26, 1.505, 3.99), (-.133, .976, .317), 14.7),
    'side': ((4.64, 1.31, .035), (-.353, .587, -.053), 25.91),
    'aisle': ((1.87, 1.315, -1.49), (-.88, 1.012, 5.85), 16.91),
}


def compose():
    scene.render.engine = 'CYCLES'
    scene.cycles.max_bounces = 5
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 18
    scene.world.node_tree.nodes['Background'].inputs[1].default_value = .07
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = .38
    with section('01 • Structure and markings'):
        shell()
    with section('02 • Mechanical and electrical'):
        services()
    with section('03 • Adjacent row'):
        traffic()
    with section('04 • Fire point', True):
        column(LEFT, True)
    with section('05 • Near column', True):
        column(RIGHT, False)
    with section('06 • Folding lock', True):
        hoop()
    with section('07 • Loose tyre', True):
        wheel('Loose tyre', .962, .277, -2.238, .277, .172, False)
    with section('08 • Cameras'):
        kit.pano_cam()
        for name, (pos, at, lens) in VIEWS.items():
            cam = bpy.data.cameras.new(name)
            cam.lens = lens
            cam.clip_start = .025
            o = bpy.data.objects.new(name, cam)
            scene.collection.objects.link(o)
            o.location = B(pos)
            o.rotation_euler = (Vector(B(at)) - Vector(B(pos))).to_track_quat('-Z', 'Y').to_euler()


def import_car(path):
    before = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path.resolve()))
    cars = bpy.data.collections.new('09 • Car')
    scene.collection.children.link(cars)
    for o in set(scene.objects) - before:
        for parent in list(o.users_collection):
            parent.objects.unlink(o)
        cars.objects.link(o)
    paint = bpy.data.materials.get('paint')
    if paint:
        shader = paint.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Coat Weight'].default_value = .92
        shader.inputs['Coat Roughness'].default_value = .065
    # Warm courtesy lamps inside the cabin.
    with section('10 • Courtesy lights'):
        lamp = mat('Courtesy lens', emit=(1, .62, .32, 54))
        block('Lamp housing', (-.588, 1.225, -1.183), (.049, .029, .095), ivory, .009)
        block('Reading lamp', (-.58, 1.21, -1.183), (.042, .015, .068), lamp, .007)
        bk.point((-.486, 1.139, -1.107), (1, .65, .401), 21, .049, glossy=True)
        area((.077, 1.194, -.91), (.12, .754, -1.37), (.375, .139), (1, .677, .417), 20)
        bk.point((.19, 1.110, .05), (1, .77, .54), 10, .08)
    for image in bpy.data.images:
        if image.source == 'FILE' and not image.packed_file:
            image.pack()


def bake_near():
    """Bake the close props on all sides. The main panorama only contains their shadows."""
    import bmesh
    bpy.ops.object.select_all(action='DESELECT')
    parts = []
    for label, coll in near.items():
        copies = []
        for obj in coll.objects:
            obj.hide_render = True
            new = obj.copy()
            new.data = obj.data.copy()
            new.hide_render = False
            scene.collection.objects.link(new)
            if obj.name.startswith('Concrete pier'):
                bm = bmesh.new()
                bm.from_mesh(new.data)
                bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=15, use_grid_fill=True)
                bm.to_mesh(new.data)
                bm.free()
            copies.append(new)
            new.select_set(True)
        bpy.context.view_layer.objects.active = copies[0]
        bpy.ops.object.convert(target='MESH')
        if len(copies) > 1:
            bpy.ops.object.join()
        prop = bpy.context.active_object
        prop.name = 'near_' + label[:2]
        prop.data.color_attributes.new(name='Light', type='FLOAT_COLOR', domain='CORNER')
        parts.append(prop)
        bpy.ops.object.select_all(action='DESELECT')
    scene.cycles.samples = 24
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.bake(type='COMBINED', target='VERTEX_COLORS', use_clear=True)
    for o in parts:
        colors = o.data.color_attributes.active_color.data
        a = np.empty((len(colors), 4), dtype='f')
        colors.foreach_get('color', a.ravel())
        assert np.isfinite(a).all() and a[:, :3].max() > .001, o.name
        # A gentle shoulder keeps metal, lettering and white labels within the display range.
        rgb = np.maximum(0, a[:, :3]) * 1.24
        # Adjacent loops of the same vertex receive independent Monte Carlo samples.
        # Average those samples before export so flat walls have no coloured grid.
        index = np.empty(len(a), dtype='i')
        o.data.loops.foreach_get('vertex_index', index)
        count = np.bincount(index)
        for channel in rgb.T:
            channel[:] = np.bincount(index, channel)[index] / count[index]
        a[:, :3] = rgb / (1 + rgb * .77)
        a[:, 3] = 1
        colors.foreach_set('color', a.ravel())
        print(o.name, 'lit samples', len(a), a[:, :3].mean(axis=0))
    return parts


def export_geometry():
    dest = ROOT / 'static/places' / PID
    dest.mkdir(parents=True, exist_ok=True)
    parts = bake_near()
    vertices, faces = [], []
    for v, f in bk.PROXY:
        faces.extend(tuple(i + len(vertices) for i in q) for q in f)
        vertices.extend(v)
    proxy = mesh('projection', vertices, faces, None)
    proxy.hide_render = True
    proxy.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(dest / 'place.glb'), use_selection=True, export_materials='NONE',
        export_normals=False, export_texcoords=False, export_vertex_color='ACTIVE',
        export_active_vertex_color_when_no_material=True)
    for obj in [proxy, *parts]:
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in near.values():
        for o in coll.objects:
            o.hide_render = False


def publish(out):
    export_geometry()
    for coll in near.values():
        for o in coll.objects:
            o.visible_camera = False
    info = dict(id=PID, name='Yellow pillar garage', eye=[0, 1.5, 0], far=45, gain=1.18, shadow=.92,
                sun=dict(dir=[-1.6, 2.45, 4], color=[.96, .965, 1], intensity=.83),
                lights=lights, view=dict(pos=[2.92, 1.39, 6.42], target=[0, .80, -.14]), start='dark')
    kit.render(str(out / 'pano'), w=4096, spp=16, view='AgX', exposure=.38)
    kit.finish(PID, str(out / 'pano.png'), info)
    for coll in near.values():
        for o in coll.objects:
            o.visible_camera = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', default=ROOT / 'work/parking-review', type=Path)
    parser.add_argument('--scene', action='store_true')
    parser.add_argument('--place', action='store_true')
    parser.add_argument('--car', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--render', nargs='+', choices=VIEWS, default=[])
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    compose()
    if args.place:
        publish(args.out)
    if args.car:
        import_car(args.car)
    scene.camera = scene.objects['angle']
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = (896, 504) if args.quick else (1920, 1080)
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.cycles.samples = 5 if args.quick else 23
    scene.render.filepath = '//angle.png'
    if args.scene:
        # The room is enclosed. Start in the aisle camera even in solid viewport mode.
        for material in bpy.data.materials:
            if material.node_tree and (shader := material.node_tree.nodes.get('Principled BSDF')):
                material.diffuse_color = shader.inputs['Base Color'].default_value
        for screen in bpy.data.screens:
            for region in screen.areas:
                if region.type == 'VIEW_3D':
                    view = region.spaces.active
                    view.region_3d.view_perspective = 'CAMERA'
                    view.shading.color_type = 'MATERIAL'
                    view.overlay.show_overlays = False
        if args.car:
            bpy.data.collections['10 • Courtesy lights'].hide_render = True
        dest = args.out / ('parked.blend' if args.car else 'garage.blend')
        bpy.ops.object.select_all(action='DESELECT')
        bpy.ops.wm.save_as_mainfile(filepath=str(dest.resolve()), compress=True)
    for view in args.render:
        if args.car:
            bpy.data.collections['10 • Courtesy lights'].hide_render = view != 'side'
        scene.camera = scene.objects[view]
        scene.render.filepath = str((args.out / (view + '.png')).resolve())
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
