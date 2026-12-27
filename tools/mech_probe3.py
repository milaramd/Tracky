# bounding boxes of body.blend nodes relevant for fit
import bpy
bpy.ops.wm.open_mainfile(filepath='/home/claude/e46/tools/body.blend')
for o in sorted(bpy.data.objects,key=lambda o:o.name):
    if o.type!='MESH': continue
    v=[o.matrix_world@p.co for p in o.data.vertices]
    if not v: continue
    if any(k in o.name for k in ('wheel','tyre','floor','bumper','sill','exhaust','trunk','cowl','hood','lights','light','fender','grille','under','seat','quarter','console','handbrake','dash')):
        print(o.name,len(o.data.polygons),[(round(min(p[k] for p in v),2),round(max(p[k] for p in v),2)) for k in range(3)])
# tyre inner radius/rim barrel section of front left: radius range by x
for n in ('wheel__fl','tyre__fl','wheel__rl'):
    o=bpy.data.objects[n]; v=[o.matrix_world@p.co for p in o.data.vertices]
    cy=(min(p.y for p in v)+max(p.y for p in v))/2; cz=(min(p.z for p in v)+max(p.z for p in v))/2; print(n,cy,cz)
    b={}
    for p in v:
        r=((p.y-cy)**2+(p.z-cz)**2)**.5; b.setdefault(round(p.x*50)/50,[]).append(r)
    print([(k,round(min(q),3),round(max(q),3)) for k,q in sorted(b.items())])
