import bpy,json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath='/home/claude/e46/tools/body.blend')
def hit(node,o,d):
    t=BVHTree.FromObject(bpy.data.objects[node],bpy.context.evaluated_depsgraph_get()); h=t.ray_cast(Vector(o),Vector(d)); assert h[0],node
    n=h[1] if h[1].dot(Vector(d))<0 else -h[1]; g=lambda v:[round(v.x,4),round(v.z,4),round(-v.y,4)]; return g(h[0]),g(n)
R=.317
sw=max((v.co for v in bpy.data.objects['steering-wheel__wheel'].data.vertices),key=lambda v:v.z-abs(v.x-.335)*.5)
Q=[('bumper-front',hit('bumper-front__cover',(.66,-3,.245),(0,1,0)),'crack',2,90,'Torn lower lip, left corner','A piece of the bumper lip hangs down in front of the left wheel. Seen in the garage photos: check the clips and the arch liner behind it.',['a992a400','aff3e907']),
('quarter-l',hit('quarter-l__panel',(2,1.80,.695),(-1,0,0)),'rust',1,15,'Bare or rusty spot above the rear bumper','Small orange mark at the bumper edge behind the left rear wheel. Could be rust or a paint chip: look at it up close.',['64d92e6a']),
('tyre',hit('tyre__rl',(2,1.3625-.12,R-.215),(-1,0,0)),'crack',3,120,'Cracked sidewall, left rear','Fine cracks all over the sidewall. 195/65 R15 91V, date code 2021 = week 20 of 2021. Have a tyre shop look at it soon and check the other three.',['37484a4a','4ec5a5cc']),
('tyre',hit('tyre__rl',(2,1.3625-.24,R+.11),(-1,0,0)),'wear',2,150,'Scuffed shoulder, left rear','The outer shoulder is scrubbed along a long stretch.',['e44bfb67']),
('wheel',hit('wheel__rl',(2,1.3625+.03,R-.2015),(-1,0,0)),'scratch',1,140,'Kerb rash, left rear','The rim edge is scraped along the lower half, plus loose scratches on the face.',['37484a4a','64d92e6a']),
('fender-fr',hit('fender-fr__panel',(-2,-1.3625+.29,.635),(1,0,0)),'chip',1,40,'Chips on the arch edge, front right','Light spots along the lip of the arch. Check for bare metal.',['5d49d95b']),
('steering-wheel',hit('steering-wheel__wheel',(sw.x,sw.y+.004,1.5),(0,0,-1)),'wear',2,130,'Leather worn through at the top','Bare rim over the top third and a split seam at the right spoke. You are looking for a sew-on cover.',['86526596','88525f40'])]
json.dump([{'pin':{'zone':z,'pos':p,'normal':n,'kind':k,'severity':s,'size_mm':m,'title':t,'note':x,'status':'open','found_on':'2026-12-24'},'photos':f} for z,(p,n),k,s,m,t,x,f in Q],open('/home/claude/e46/tools/photo_pins.json','w'),ensure_ascii=False,indent=1); print([ (q[0],q[1][0]) for q in Q])
