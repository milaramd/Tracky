# lower envelope of the finished shell per node, seen from below and (engine bay) from above without the hood
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath='/home/claude/e46/tools/body.blend')
V=[];F=[];N=[]
for o in bpy.data.objects:
    if o.type!='MESH' or o.name.startswith(('tyre','wheel_')): continue
    k=len(V); V+=[p.co[:] for p in o.data.vertices]
    for p in o.data.polygons: F.append([k+i for i in p.vertices]); N.append(o.name)
b=BVHTree.FromPolygons(V,F)
def r(p,d):
    h=b.ray_cast(Vector(p),Vector(d)); return (h[0],N[h[2]]) if h[0] else (None,'-')
for x in (0,.08,.3,.5,.62,.72,-.5,-.72):
    print('UP x',x,' '.join(f"{y/100:.2f}:{(lambda h:('%.2f'%h[0].z if h[0] else '-')+h[1][:11])(r((x,y/100,-1),(0,0,1)))}" for y in range(-210,232,14)))
for z in (.3,.45,.6,.75,.85):
    print('SIDE z',z,' '.join(f"{y/100:.2f}:{(lambda h:('%.2f'%h[0].x if h[0] else '-')+h[1][:9])(r((0.02,y/100,z),(1,0,0)))}" for y in range(-200,232,12)))
