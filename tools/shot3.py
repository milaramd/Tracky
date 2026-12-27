import bpy,sys
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=sys.argv[1]); out=sys.argv[2]
sc=bpy.context.scene; sc.render.engine="CYCLES"; sc.cycles.samples=16; sc.cycles.max_bounces=5; sc.render.resolution_x=900;sc.render.resolution_y=500
sc.view_settings.view_transform='Standard'
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; b=w.node_tree.nodes['Background']; b.inputs[0].default_value=(.8,.85,.9,1); b.inputs[1].default_value=.9
l=bpy.data.lights.new('s','SUN'); l.energy=2.5; l.angle=.2; lo=bpy.data.objects.new('s',l); lo.rotation_euler=(.7,.5,.3); sc.collection.objects.link(lo)
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
fs=[]
for a in sys.argv[3:]:
    n,dv,t,s=a.split(':'); d=Vector(map(float,dv.split(','))).normalized(); t=Vector(map(float,t.split(',')))
    cam.ortho_scale=float(s); co.location=t+d*8; co.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); f=f'{out}_{n}.png'; fs.append(f); sc.render.filepath=f; bpy.ops.render.render(write_still=True)
open(out+'.list','w').write('\n'.join(fs))
