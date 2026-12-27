# args: blend out  view specs "name:dx,dy,dz:tx,ty,tz:scale" ; colours by dihedral wire
import bpy,sys
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=sys.argv[1]); out=sys.argv[2]
sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=6; sc.cycles.max_bounces=1; sc.cycles.use_denoising=False
sc.render.resolution_x=900;sc.render.resolution_y=560
for o in bpy.data.objects:
    if 'polySurface1259' in o.name: o.hide_render=True
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[1].default_value=1
m=bpy.data.materials.new('wire'); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
wf=nt.nodes.new('ShaderNodeWireframe'); wf.use_pixel_size=True; wf.inputs[0].default_value=.6
mx=nt.nodes.new('ShaderNodeMixRGB'); mx.inputs[1].default_value=(.75,.8,.85,1); mx.inputs[2].default_value=(.7,.05,.02,1); d=nt.nodes.new('ShaderNodeBsdfDiffuse'); ou=nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(wf.outputs[0],mx.inputs[0]); nt.links.new(mx.outputs[0],d.inputs[0]); nt.links.new(d.outputs[0],ou.inputs[0])
for o in bpy.data.objects:
    if o.type=='MESH' and 'Carpaint' in o.name: o.data.materials[0]=m
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
for a in sys.argv[3:]:
    n,dv,t,s=a.split(':'); d=Vector(map(float,dv.split(','))).normalized(); t=Vector(map(float,t.split(',')))
    cam.ortho_scale=float(s); co.location=t+d*8; co.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); sc.render.filepath=f'{out}_{n}.png'; bpy.ops.render.render(write_still=True)
