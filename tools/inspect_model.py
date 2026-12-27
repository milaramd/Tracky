import bpy,sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=sys.argv[1])
from mathutils import Vector
for o in bpy.data.objects:
    if o.type!='MESH': print(o.type,o.name,o.parent and o.parent.name); continue
    c=[o.matrix_world@Vector(v) for v in o.bound_box]
    mn=[round(min(p[i] for p in c),2) for i in range(3)];mx=[round(max(p[i] for p in c),2) for i in range(3)]
    print(o.name,len(o.data.polygons),mn,mx,[m.name if m else None for m in o.data.materials])
