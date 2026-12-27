"""Shared helpers for the places. Blender frame: metres, Z up, car at the origin on z=0, FRONT = -Y, car LEFT = +X."""
import bpy, json, math, os, fcntl
from mathutils import Vector
ROOT = '/home/claude/e46/'
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene
    s.world = bpy.data.worlds.new('w'); s.world.use_nodes = True; return s
def app_dir(v): return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]      # Blender vector -> app vector (x left, y up, z forward)
def pano_cam(eye=(0, 0, 1.5)):
    c = bpy.data.cameras.new('pano'); c.type = 'PANO'
    c.panorama_type = 'EQUIRECTANGULAR'; c.clip_start = .05; c.clip_end = 5000
    o = bpy.data.objects.new('pano', c); o.location = eye; o.rotation_euler = (math.pi / 2, 0, math.pi)   # picture centre = where the car points (-Y)
    bpy.context.scene.collection.objects.link(o); bpy.context.scene.camera = o; return o
def render(path, w=1024, spp=24, exr=False, view='Standard', exposure=0):
    """One render at a time on this 2-core machine: waits for the lock. path without extension."""
    s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = spp; s.cycles.use_denoising = True; s.cycles.use_adaptive_sampling = True
    s.cycles.max_bounces = 5; s.cycles.transparent_max_bounces = 24; s.render.resolution_x = w; s.render.resolution_y = w // 2; s.render.resolution_percentage = 100
    s.view_settings.view_transform = view; s.view_settings.exposure = exposure; s.render.image_settings.file_format = 'OPEN_EXR' if exr else 'PNG'
    s.render.filepath = path + ('.exr' if exr else '.png')
    with open('/tmp/render.lock', 'w') as l: fcntl.flock(l, fcntl.LOCK_EX); bpy.ops.render.render(write_still=True)
def export_proxy(objs, path):
    """The simple geometry the panorama is projected on. Faces must look towards the car."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format='GLB', export_materials='NONE', export_yup=True, export_apply=True, export_normals=False, export_texcoords=False)
def finish(pid, png, info):
    """png: final 4096x2048 picture -> static/places/<pid>/pano.webp, and place.json"""
    import cv2
    d = ROOT + f'static/places/{pid}/'; os.makedirs(d, exist_ok=True); i = cv2.imread(png); assert i.shape[1] == 2 * i.shape[0]
    if i.shape[1] != 4096: i = cv2.resize(i, (4096, 2048), interpolation=cv2.INTER_AREA)
    cv2.imwrite(d + 'pano.webp', i, [cv2.IMWRITE_WEBP_QUALITY, 86]); json.dump(info, open(d + 'place.json', 'w'), indent=1, ensure_ascii=False)
