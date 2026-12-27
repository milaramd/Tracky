# triangle overlap between nodes of different zones, and between mech and the finished shell
import bpy
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath='/home/claude/e46/tools/mech.blend')
def tree(o):
    v=[o.matrix_world@p.co for p in o.data.vertices]; mn=[min(p[i] for p in v) for i in range(3)]; mx=[max(p[i] for p in v) for i in range(3)]
    return o.name,BVHTree.FromPolygons(v,[p.vertices[:] for p in o.data.polygons]),mn,mx,v
M=[tree(o) for o in bpy.data.objects if o.type=='MESH']
with bpy.data.libraries.load('/home/claude/e46/tools/body.blend') as (s,d): d.objects=s.objects
B=[tree(o) for o in d.objects if o and o.type=='MESH' and o.data.polygons]
def hit(a,b):
    if any(a[2][i]>b[3][i] or b[2][i]>a[3][i] for i in range(3)): return 0,None
    h=a[1].overlap(b[1])
    if not h: return 0,None
    o=bpy.data.objects.get(a[0]); c=sum((o.data.polygons[i].center for i,_ in h),__import__('mathutils').Vector())/len(h); return len(h),tuple(round(q,2) for q in c)
z=lambda n:n.split('__')[0]
R=[]
for i,a in enumerate(M):
    for b in M[i+1:]:
        if z(a[0])!=z(b[0]) and not a[0].endswith('-r') and not b[0].endswith('-r') :
            n,c=hit(a,b)
            if n: R.append((n,a[0],b[0],c))
print('MECH',len(R))
for q in sorted(R,key=lambda q:-q[0]): print(*q)
print('SHELL')
for a in M:
    for b in B:
        n,c=hit(a,b)
        if n: print(n,a[0],b[0],c)
