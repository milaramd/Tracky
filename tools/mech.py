"""BMW E46 320i (M52TU, 5-speed manual, LHD): underside, axles, brakes, driveline and engine as
one named node per replaceable part. Run: python3 -I mech.py  -> assets/mech.glb, assets/mech_manifest.json, tools/mech.blend
Frame: metres, Z up, FRONT = -Y, car LEFT = +X. mech_lib holds the modelling primitives."""
import sys, json, math; sys.dont_write_bytecode = True
sys.path.append('/home/claude/e46/tools')   # append: tools/inspect.py would shadow the stdlib module
import bpy
from mech_lib import *
ROOT = '/home/claude/e46/'
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------- hard points, equal to the wheel nodes of tools/body.blend (195/65R15 on 15" alloys).
# Brakes must stay inside the wheel barrel: radius .180 round the axle.
F, B = -1.3625, 1.3625      # front / rear axle y
WZ = .317                  # wheel centre height
OFF = .063                  # friction ring centre inboard of that face: calipers must clear the spokes, whose backs start at x .73
FACE = .757                 # wheel mounting face (outer face of the disc hat)
HD = WZ - .3405             # the hub-side points below were laid out for z .3405
CX, CZ, TILT = .01, .375, -30   # crankshaft axis; negative tilt leans the engine to the right (-X)
ENG = T(CX, 0, CZ) @ R(TILT, 'Y')
CYL = [-1.430 + .091 * i for i in range(6)]
def e2w(x, y, z): return ENG @ V((x, y, z))

DO = .331                   # diff output height
def interp(y, tab):
    if y <= tab[0][0]: return tab[0][1]
    for (a, p), (b, q) in zip(tab, tab[1:]):
        if y <= b: return p + (q - p) * (y - a) / (b - a)
    return tab[-1][1]
def arc(c, x0, x1, r0, r1, a0, a1, mat, seg=12, ch=.003):
    """Block swept round an X axis through c=(y,z). Angle 0 = rearward, 90 = up, 180 = forward."""
    lathe((0, c[0], c[1]), (1, 0, 0), [(x0, r0), (x0, r1 - ch), (x0 + ch, r1), (x1 - ch, r1), (x1, r1 - ch), (x1, r0)], mat, seg, closed=True, up=(0, 0, 1), a0=a0, a1=a1)
def polar(c, r, a): return (c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)))
def lerp(a, b, t): return V(a).lerp(V(b), t)

# ---------- the parts; OUT=dir sends the result elsewhere for trial builds
for f in ('mech_under', 'mech_bay'): exec(compile(open(ROOT + f'tools/{f}.py').read(), f, 'exec'))
import os; OUT = os.environ.get('OUT')

# =====================================================================  EXPORT
objs = finish()
sc = bpy.context.scene; tot = 0; zones = {}; per = {}
for o in objs:
    me = o.data; me.calc_loop_triangles(); t = len(me.loop_triangles); tot += t; z = o.name.split('__')[0]; per[z] = per.get(z, 0) + t; zones.setdefault(z, []).append(o)
man = {'zones': {}}
for z, os_ in sorted(zones.items()):
    v = [p.co for o in os_ for p in o.data.vertices]; c = [(min(p[i] for p in v) + max(p[i] for p in v)) / 2 for i in range(3)]
    man['zones'][z] = {'nodes': sorted(o.name for o in os_), 'center': [round(c[0], 4), round(c[2], 4), round(-c[1], 4)]}
bad = [o.name for o in objs if any(not math.isfinite(c) for v in o.data.vertices for c in v.co)]
print('nodes', len(objs), 'zones', len(zones), 'tris', tot, 'bad', bad); print(sorted(per.items(), key=lambda q: -q[1]))
bpy.ops.wm.save_as_mainfile(filepath=(OUT + '/' if OUT else ROOT + 'tools/') + 'mech.blend')
bpy.ops.export_scene.gltf(filepath=(OUT + '/' if OUT else ROOT + 'assets/') + 'mech.glb', export_format='GLB', export_apply=True, export_yup=True, export_draco_mesh_compression_enable=False, export_texcoords=False)
json.dump(man, open((OUT + '/' if OUT else ROOT + 'assets/') + 'mech_manifest.json', 'w'), indent=1)
