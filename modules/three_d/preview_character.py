"""Render a fast studio portrait preview of the generated GLB character."""
import bpy, sys
from pathlib import Path
from mathutils import Vector

args=sys.argv[sys.argv.index("--")+1:]
if len(args)!=2:
    raise RuntimeError("Usage: blender --background --python preview_character.py -- input.glb output.png")
source, target=args
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
if not meshes:
    raise RuntimeError("Imported GLB contains no mesh objects")
corners=[o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo=Vector((min(v.x for v in corners),min(v.y for v in corners),min(v.z for v in corners)))
hi=Vector((max(v.x for v in corners),max(v.y for v in corners),max(v.z for v in corners)))
center=(lo+hi)*0.5
height=max(hi.z-lo.z,1.0)
scene=bpy.context.scene
# Neutral studio floor and backdrop.
def mat(name, color, metallic=0.0, roughness=0.65):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1)
    m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value=(*color,1)
        bs.inputs["Metallic"].default_value=metallic
        bs.inputs["Roughness"].default_value=roughness
    return m
bpy.ops.mesh.primitive_plane_add(size=max(height*8,10), location=(center.x,center.y,lo.z-0.03))
bpy.context.object.name="Studio floor"
bpy.context.object.data.materials.append(mat("Warm studio floor",(0.12,0.105,0.09)))
cam_data=bpy.data.cameras.new("Character Preview Camera")
cam=bpy.data.objects.new("Character Preview Camera",cam_data); scene.collection.objects.link(cam)
scene.camera=cam
cam.location=(center.x+height*0.18, center.y-height*3.2, center.z+height*0.12)
cam.data.type="ORTHO"; cam.data.ortho_scale=height*1.42
cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
def area(name, loc, power, size):
    d=bpy.data.lights.new(name,"AREA"); d.energy=power; d.shape="DISK"; d.size=size
    o=bpy.data.objects.new(name,d); scene.collection.objects.link(o); o.location=loc
    o.rotation_euler=(center-o.location).to_track_quat("-Z","Y").to_euler()
area("Large soft key",(center.x-height*2,center.y-height*2,center.z+height*2),1800,height*1.8)
area("Front fill",(center.x+height*2,center.y-height,center.z+height*.5),900,height*1.5)
area("Hair rim",(center.x,center.y+height*1.5,center.z+height*1.5),1400,height*1.2)
engines = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
if "BLENDER_EEVEE_NEXT" in engines:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
elif "BLENDER_EEVEE" in engines:
    scene.render.engine = "BLENDER_EEVEE"
else:
    scene.render.engine = "CYCLES"
scene.render.resolution_x=900; scene.render.resolution_y=1100; scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"; scene.render.image_settings.color_mode="RGBA"
scene.render.filepath=str(Path(target).resolve())
scene.world.color=(0.08,0.06,0.045)
scene.view_settings.view_transform="AgX"
scene.camera.data.lens=50
scene.render.film_transparent=False
scene.render.image_settings.color_mode="RGB"
bpy.ops.render.render(write_still=True)
if not Path(target).is_file() or Path(target).stat().st_size==0:
    raise RuntimeError("Preview PNG was not created")
