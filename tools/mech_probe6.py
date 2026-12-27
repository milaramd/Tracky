# wheel-arch lip: min radius round the axle by angle, for body faces at x > .80 (sampled along edges)
import bpy, math
bpy.ops.wm.open_mainfile(filepath='/home/claude/e46/tools/body.blend')
for lab,ay,sg in (('front',-1.3625,1),('rear',1.3625,1)):
    for x0,x1 in ((.795,.815),(.815,.835),(.835,.87)):
        b={}
        for o in bpy.data.objects:
            if o.type!='MESH' or o.name.startswith(('wheel_','tyre','door','sill','glass')): continue
            v=o.data.vertices
            for e in o.data.edges:
                p,q=v[e.vertices[0]].co,v[e.vertices[1]].co
                for t in (0,.25,.5,.75,1):
                    c=p.lerp(q,t)
                    if x0<=c.x<x1 and abs(c.y-ay)<.5 and c.z<.8:
                        r=math.hypot(c.y-ay,c.z-.317); a=round(math.degrees(math.atan2(c.z-.317,c.y-ay))/12)*12
                        if r>.3 and r<b.get(a,(9,))[0]: b[a]=(round(r,3),o.name[:12])
        print(lab,x0,sorted((a,*k) for a,k in b.items() if -40<=a<=200))
