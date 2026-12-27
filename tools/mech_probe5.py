# wheel barrel section: per x slice, min/max radius round the axle
import bpy
bpy.ops.wm.open_mainfile(filepath='/home/claude/e46/tools/body.blend')
for n in ('wheel__fl','wheel__rl'):
    o=bpy.data.objects[n]; b={}
    for p in o.data.vertices:
        r=((abs(p.co.y)-1.3625)**2+(p.co.z-.317)**2)**.5; b.setdefault(round(p.co.x*100)/100,[]).append(r)
    print(n,[(k,round(min(q),3),round(max(q),3)) for k,q in sorted(b.items())])
