# Probe the reference body: wheel centres, arch apex, pipes, silhouettes
import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/claude/e46/tools/norm.blend')
D=bpy.data.objects
for i in (1,2,3,4):
    for s in ('',):
        v=[p.co for p in D['BMW:w%d'%i].data.vertices]
        print('w',i,[round((min(p[k] for p in v)+max(p[k] for p in v))/2,4) for k in range(3)],[round(max(p[k] for p in v)-min(p[k] for p in v),3) for k in range(3)])
b=[o for o in D if 'Carpaint' in o.name][0]
def low(o,xr,y0,y1,n,zmax=9):
    r=[]
    for i in range(n):
        a=y0+(y1-y0)*i/n;c=a+(y1-y0)/n
        z=[(p.co.z) for p in o.data.vertices if xr[0]<=abs(p.co.x)<=xr[1] and a<=p.co.y<c and p.co.z<zmax]
        r.append((round((a+c)/2,2),round(min(z),2) if z else None))
    return r
print('arch lower edge of body side front',low(b,(.8,.96),-2.1,-.7,28,.9)); print('rear',low(b,(.8,.96),.7,2.1,28,.9))
# rays through the closed body: top (hood/roof/trunk) and floor at grid
dg=bpy.context.evaluated_depsgraph_get()
def ray(o,p,d): 
    r=o.ray_cast(Vector(p),Vector(d)); return round(r[1].z,3) if r[0] else None
for x in (0,.3,.5,.65,.75):
    print('hood x',x,[(y/10,ray(b,(x,y/10,3),(0,0,-1))) for y in range(-21,24,1) if not -8<y<17])
f=D['BMW:polySurface1259']
for x in (0,.3,.6): print('floor x',x,[(y/10,ray(f,(x,y/10,-1),(0,0,1))) for y in range(-20,24,2)])
for x in (0,.4,.7): print('body from below',x,[(y/10,ray(b,(x,y/10,-1),(0,0,1))) for y in range(-21,24,1)])
o=[o for o in D if 'Opaque_Alumi' in o.name][0]
v=[p.co for p in o.data.vertices if .38<p.co.x<.64 and p.co.y>2.0 and p.co.z<.4]
print('pipe',[(round(min(p[k] for p in v),3),round(max(p[k] for p in v),3)) for k in range(3)])
