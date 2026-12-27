import bpy,sys,math
from mathutils import Vector,Matrix
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=sys.argv[1])
ms=[o for o in bpy.data.objects if o.type=='MESH']
def ctr(o):
    c=[o.matrix_world@Vector(v) for v in o.bound_box]; return sum(c,Vector())/8
w={i:ctr(bpy.data.objects['BMW:w%d'%i]) for i in (1,2,3,4)}
wb=(w[3]-w[1]).length; s=2.725/wb
print('scale',s,{k:tuple(round(x*s,3) for x in v) for k,v in w.items()})
mid=(w[1]+w[2]+w[3]+w[4])/4
for o in ms:
    o.data=o.data.copy()
    m=Matrix.Scale(s,4)@o.matrix_world
    o.parent=None; o.matrix_world=Matrix(); o.data.transform(m)
mnz=min(v.co.z for o in ms for v in o.data.vertices)
for o in ms: o.data.transform(Matrix.Translation((-mid.x*s,-mid.y*s,-mnz)))
bpy.ops.wm.save_as_mainfile(filepath='/home/claude/e46/tools/norm.blend')
for o in ms:
    if o.name.startswith('BMW:w'):continue
    bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.remove_doubles(threshold=0.0002);bpy.ops.mesh.separate(type='LOOSE');bpy.ops.object.mode_set(mode='OBJECT')
    parts=[p for p in bpy.context.selected_objects]
    print('##',o.name,len(parts))
    L=[]
    for p in parts:
        vs=[v.co for v in p.data.vertices]
        L.append((len(p.data.polygons),[round(min(v[i] for v in vs),2) for i in range(3)],[round(max(v[i] for v in vs),2) for i in range(3)],p.data.materials[p.data.polygons[0].material_index].name if p.data.polygons else ''))
    for l in sorted(L,key=lambda l:-l[0])[:45]:print(l)
