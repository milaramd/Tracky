import bpy,sys,math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=sys.argv[1]); out=sys.argv[2]
sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=8; sc.cycles.use_denoising=False; sc.cycles.max_bounces=2
sc.render.resolution_x=900;sc.render.resolution_y=480
import colorsys
for i,m in enumerate(bpy.data.materials):
    m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); e=nt.nodes.new('ShaderNodeBsdfDiffuse'); e.inputs[0].default_value=(*colorsys.hsv_to_rgb((i*.37)%1,.55,.8),1); o=nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0],o.inputs[0])
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1); w.node_tree.nodes['Background'].inputs[1].default_value=.7
sl=bpy.data.lights.new('s','SUN'); sl.energy=2; so=bpy.data.objects.new('s',sl); sc.collection.objects.link(so); so.rotation_euler=(.6,.5,.3)
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=4.8; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
V={'side':(1,0,0),'under':(0,.001,-1),'q':(1,-1.2,.6),'rq':(1,1.2,.5),'uq':(.8,-.8,-.9)}
for k in (sys.argv[3].split(',') if len(sys.argv)>3 else V):
    d=Vector(V[k]).normalized(); t=Vector((0,0,.65)); co.location=t+d*10; co.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=out+'_'+k+'.png'; bpy.ops.render.render(write_still=True)
