"""Check renders. python3 -I mech_shot.py OUT RESX RESY shot...   shot = name:dir:target:scale[:hide,hide][:only=a|b][:+body]
hide/only match node-name prefixes; +body appends the finished shell."""
import bpy, sys
from mathutils import Vector
A = sys.argv; out = A[1]; bpy.ops.wm.open_mainfile(filepath='/home/claude/e46/tools/mech.blend')
mech = [o for o in bpy.data.objects if o.type == 'MESH']; body = []
if any('+body' in a for a in A):
    with bpy.data.libraries.load('/home/claude/e46/tools/body.blend') as (s, d): d.objects = s.objects
    for o in d.objects:
        if o and o.type == 'MESH': bpy.context.scene.collection.objects.link(o); body.append(o)
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 20; sc.cycles.max_bounces = 5; sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = int(A[2]), int(A[3]); sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; b = w.node_tree.nodes['Background']; b.inputs[0].default_value = (.85, .9, 1, 1); b.inputs[1].default_value = 1.1
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co; cam.clip_end = 50
l = bpy.data.lights.new('s', 'SUN'); l.energy = 3.2; l.angle = .15; lo = bpy.data.objects.new('s', l); sc.collection.objects.link(lo)
fs = []
for a in A[4:]:
    p = a.split(':'); n = p[0]; d = Vector(map(float, p[1].split(','))).normalized(); t = Vector(map(float, p[2].split(',')))
    hide, only, wb = [], [], False
    for q in p[4:]:
        if q == '+body': wb = True
        elif q.startswith('only='): only = q[5:].split('|')
        else: hide += [h for h in q.split(',') if h]
    for o in mech: o.hide_render = any(o.name.startswith(h) for h in hide) or bool(only) and not any(o.name.startswith(h) for h in only)
    for o in body: o.hide_render = not wb or any(o.name.startswith(h) for h in hide)
    cam.ortho_scale = float(p[3]); co.location = t + d * 8; co.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    lo.rotation_euler = (d + Vector((.5, -.35, .3 if d.z > 0 else -.3))).to_track_quat('Z', 'Y').to_euler()
    sc.render.filepath = f = f'{out}_{n}.png'; fs.append(f); bpy.ops.render.render(write_still=True)
