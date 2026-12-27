# Lowest interior geometry on a grid (floor/tunnel limits), and pipe circles / light + bumper backs
import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/claude/e46/tools/norm.blend')
D=bpy.data.objects
I=[o for o in D if 'Interior' in o.name][0]
def ray(o,p,d):
    r=o.ray_cast(Vector(p),Vector(d)); return round(r[1].z,2) if r[0] else None
for x in (0,.05,.1,.15,.2,.3,.45,.6,.7): print('int x',x,[(round(y/10,1),ray(I,(x,y/10+.013,-1),(0,0,1))) for y in range(-10,19,1)])
o=[o for o in D if 'Opaque_Alumi' in o.name][0]
v=[p.co for p in o.data.vertices if .38<p.co.x<.64 and p.co.y>2.25 and p.co.z<.42]
print('tip verts',sorted({(round(p.x,3),round(p.z,3)) for p in v})[:60])
# front bumper inner face / lights back limits, by forward ray from y=-1.5
import itertools
for n in ('Carpaint','Opaque_Alumi','LightGlass','TrafficLight_','polySurface1259','Grille'):
    for ob in [o for o in D if n in o.name and o.type=='MESH']:
        L=[]
        for x,z in itertools.product((0,.3,.6),(.25,.4,.55,.7)):
            for dy,s in ((-1,'F'),(1,'R')):
                r=ob.ray_cast(Vector((x,dy*1.72,z)),Vector((0,dy,0)))
                if r[0]: L.append((s,x,z,round(r[1].y,2)))
        print(n,L)
