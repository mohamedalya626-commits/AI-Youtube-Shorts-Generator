"""Build a Tang-inspired palace environment and a short camera-move proof shot.

The imported Ara3D GLB is explicitly a rigged base-character proxy. This scene
proves the environment/camera/render path; it does not claim final historical
costume accuracy or a completed episode.
"""
import sys, subprocess
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from modules.three_d.wu_zetian_dress import dress_wu_zetian

args=sys.argv[sys.argv.index("--")+1:]
if len(args)!=3:
    raise RuntimeError("Usage: blender --background --python palace_scene.py -- character.glb output.mp4 palace.png")
character_path, video_path, still_path=map(Path,args)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(character_path))
scene=bpy.context.scene
meshes=[o for o in scene.objects if o.type=="MESH"]
if not meshes: raise RuntimeError("Imported character contains no mesh")
corners=[o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo=Vector((min(v.x for v in corners),min(v.y for v in corners),min(v.z for v in corners)))
hi=Vector((max(v.x for v in corners),max(v.y for v in corners),max(v.z for v in corners)))
center=(lo+hi)*.5
height=max(hi.z-lo.z,1.0)
# Dress the rigged base proxy with the episode-one Tang-inspired wardrobe.
# Bind the imported locomotion rig to a real walk action for this shot.
armatures=[o for o in scene.objects if o.type=="ARMATURE"]
if not armatures:
    raise RuntimeError("The imported GLB has no armature; cannot animate Wu Zhao.")
armature=armatures[0]
walk_action=next((a for a in bpy.data.actions if a.name.lower()=="walk"),None)
if walk_action is None:
    walk_action=next((a for a in bpy.data.actions if "walk" in a.name.lower()),None)
if walk_action is None:
    raise RuntimeError("The rigged GLB contains no walk action.")
armature.animation_data_create()
armature.animation_data.action=walk_action
for curve in getattr(walk_action,"fcurves",[]):
    if not any(mod.type=="CYCLES" for mod in curve.modifiers):
        curve.modifiers.new(type="CYCLES")
print("CHARACTER_ANIMATION_ACTION",walk_action.name,"ARMATURE",armature.name,flush=True)

# Add the Tang-inspired costume, then bind every garment mesh to the rig.
dress_wu_zetian(center, lo, hi, height)
outfit_objects=[o for o in scene.objects if o.type=="MESH" and o not in meshes]
deform_bones=[b for b in armature.data.bones if b.use_deform]
if not deform_bones:
    raise RuntimeError("Imported armature has no deform bones for costume binding.")
bone_segments=[]
for bone in deform_bones:
    head=armature.matrix_world @ bone.head_local
    tail=armature.matrix_world @ bone.tail_local
    bone_segments.append((bone.name,head,tail,tail-head))
bound_count=0
for obj in outfit_objects:
    groups={b.name:obj.vertex_groups.new(name=b.name) for b in deform_bones}
    for vertex in obj.data.vertices:
        point=obj.matrix_world @ vertex.co
        nearest=[]
        for bone_name,head,tail,segment in bone_segments:
            denom=max(segment.length_squared,1e-10)
            factor=max(0.0,min(1.0,(point-head).dot(segment)/denom))
            distance=(point-(head+segment*factor)).length
            nearest.append((distance,bone_name))
        nearest.sort(key=lambda item:item[0])
        selected=nearest[:3]
        raw=[1.0/((distance+0.025)**2) for distance,_ in selected]
        total=sum(raw) or 1.0
        for (_,bone_name),weight in zip(selected,raw):
            groups[bone_name].add([vertex.index],weight/total,"REPLACE")
    modifier=obj.modifiers.new(name="Wu Zhao costume armature deformation",type="ARMATURE")
    modifier.object=armature
    modifier.use_deform_preserve_volume=True
    bound_count+=1
print("COSTUME_SKIN_BINDING_OK",bound_count,"garment meshes bound to",len(deform_bones),"deform bones",flush=True)
scene["wu_zetian_animation_action"]=walk_action.name
scene["wu_zetian_costume_meshes_bound"]=bound_count

def mat(name,color,metal=0.0,rough=.7):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value=(*color,1)
        bs.inputs["Metallic"].default_value=metal
        bs.inputs["Roughness"].default_value=rough
    return m
red=mat("Tang cinnabar lacquer",(0.30,.035,.025),.12,.38)
dark=mat("Dark glazed roof",(0.045,.075,.075),.18,.32)
gold=mat("Aged bronze gold",(.52,.31,.09),.65,.3)
stone=mat("Warm palace stone",(.42,.32,.22))
paving=mat("Courtyard paving",(.19,.17,.15))
jade=mat("Jade accents",(.035,.20,.15),.25,.3)
# Courtyard and raised platform
z=lo.z
bpy.ops.mesh.primitive_plane_add(size=34,location=(center.x,center.y,z-.06))
bpy.context.object.name="Great palace courtyard"; bpy.context.object.data.materials.append(paving)
bpy.ops.mesh.primitive_cube_add(size=1,location=(center.x,center.y+3,z+.18))
platform=bpy.context.object; platform.name="Palace ceremonial platform"; platform.dimensions=(13,7,.36)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); platform.data.materials.append(stone)
# Main hall rear wall and central doorway
bpy.ops.mesh.primitive_cube_add(size=1,location=(center.x,center.y+9,z+height*1.45))
wall=bpy.context.object; wall.name="Cinnabar palace hall"; wall.dimensions=(15,.65,height*2.9)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); wall.data.materials.append(red)
# central dark doorway
bpy.ops.mesh.primitive_cube_add(size=1,location=(center.x,center.y+8.64,z+height*.72))
door=bpy.context.object; door.name="Shadowed palace entrance"; door.dimensions=(2.4,.12,height*1.42)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); door.data.materials.append(dark)
# Pillars, capitals, and bases in two rows
for y in (center.y+5.0,center.y+8.1):
    for x in (-5.8,-3.0,3.0,5.8):
        bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.24*height,depth=height*1.85,location=(center.x+x,y,z+height*.93))
        p=bpy.context.object; p.name="Cinnabar structural column"; p.data.materials.append(red)
        b=p.modifiers.new("Rounded lacquer edges","BEVEL"); b.width=.045*height; b.segments=3
        bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.34*height,depth=.18*height,location=(center.x+x,y,z+height*1.9))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.mesh.primitive_cube_add(size=1,location=(center.x+x,y,z+.12))
        base=bpy.context.object; base.dimensions=(.85*height,.85*height,.24); bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); base.data.materials.append(stone)
# Layered roof silhouette: broad eaves and raised ridge
for level,scale_y,zz in ((0,1.0,2.95),(1,.82,3.32)):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(center.x,center.y+7.0,z+height*zz))
    roof=bpy.context.object; roof.name="Dark glazed tiled roof mass"; roof.dimensions=(16*scale_y,5.0*scale_y,.28*height)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); roof.data.materials.append(dark)
# Gold ridge ornaments
for x in (-7.4,0,7.4):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=.18*height,location=(center.x+x,center.y+7,z+height*3.5))
    bpy.context.object.name="Roof ridge ornament"; bpy.context.object.data.materials.append(gold)
# Decorative banners, restrained and without text
for x in (-4.4,4.4):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=.035*height,depth=height*2.1,location=(center.x+x,center.y+4,z+height*1.35))
    bpy.context.object.data.materials.append(gold)
    bpy.ops.mesh.primitive_cube_add(size=1,location=(center.x+x,center.y+4,z+height*2.15))
    flag=bpy.context.object; flag.name="Cinnabar court banner"; flag.dimensions=(.75,.08,.9); bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); flag.data.materials.append(red)
# Camera with a slow forward dolly and slight lateral arc
cam_data=bpy.data.cameras.new("Palace cinematic camera"); cam=bpy.data.objects.new("Palace cinematic camera",cam_data); scene.collection.objects.link(cam); scene.camera=cam
target=Vector((center.x,center.y+5,z+height*1.15))
cam.data.lens=42
for frame,offset in ((1,Vector((center.x+4,center.y-13,z+height*2.0))),(72,Vector((center.x+2,center.y-10,z+height*1.7))),(144,Vector((center.x-1,center.y-7,z+height*1.45)))):
    cam.location=offset
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.keyframe_insert(data_path="location",frame=frame); cam.keyframe_insert(data_path="rotation_euler",frame=frame)
# Soft cinematic lighting
def area(name,loc,power,size,color):
    d=bpy.data.lights.new(name,"AREA"); d.energy=power; d.shape="DISK"; d.size=size; d.color=color
    o=bpy.data.objects.new(name,d); scene.collection.objects.link(o); o.location=loc
    o.rotation_euler=(target-o.location).to_track_quat("-Z","Y").to_euler()
area("Warm morning key",(center.x-7,center.y-5,z+height*9),3200,8,(1.0,.78,.55))
area("Cool courtyard fill",(center.x+7,center.y+1,z+height*5),1900,7,(.62,.76,1.0))
area("Hall rim light",(center.x,center.y+12,z+height*7),2600,6,(1.0,.62,.32))
# Factory empty scenes have no World datablock in Blender 5.x.
if scene.world is None:
    scene.world=bpy.data.worlds.new("Palace cinematic world")
scene.world.color=(.045,.035,.03)
scene.view_settings.view_transform="AgX"
engines={i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items}
render_engine = __import__("os").environ.get("WU_RENDER_ENGINE", "EEVEE").upper()
if render_engine == "CYCLES":
    if "CYCLES" not in engines:
        raise RuntimeError("This Blender build does not include Cycles")
    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(__import__("os").environ.get("WU_CYCLES_SAMPLES", "24"))
    scene.cycles.use_denoising = True
    render_device = __import__("os").environ.get("WU_RENDER_DEVICE", "GPU").upper()
    if render_device == "CPU":
        scene.cycles.device = "CPU"
        print("CYCLES_CPU_FALLBACK_ENABLED", flush=True)
    else:
        scene.cycles.device = "GPU"
        prefs = bpy.context.preferences.addons["cycles"].preferences
        gpu_found = False
        for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
                devices = list(prefs.devices)
                for device in devices:
                    device.use = (device.type != "CPU")
                    gpu_found = gpu_found or device.use
                if gpu_found:
                    print("CYCLES_GPU_BACKEND", backend, [(d.name, d.type, d.use) for d in devices])
                    break
            except Exception as exc:
                print("GPU_BACKEND_UNAVAILABLE", backend, str(exc))
        if not gpu_found:
            # A visible NVIDIA device does not guarantee that this Blender build
            # exposes a compatible Cycles backend. Fall back instead of aborting.
            scene.cycles.device = "CPU"
            scene.cycles.samples = min(scene.cycles.samples, 4)
            scene.render.resolution_x = min(scene.render.resolution_x, 320)
            scene.render.resolution_y = min(scene.render.resolution_y, 180)
            print("CYCLES_CPU_FALLBACK_ENABLED: no compatible GPU backend; using 4 samples at max 320x180", flush=True)
else:
    scene.render.engine="BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
scene.render.resolution_x=int(__import__("os").environ.get("WU_WIDTH", "960"))
scene.render.resolution_y=int(__import__("os").environ.get("WU_HEIGHT", "540"))
scene.render.resolution_percentage=100
scene.render.fps=24; scene.frame_start=1; scene.frame_end=int(__import__("os").environ.get("WU_FRAME_END", "144"))
scene.camera.data.dof.use_dof=False
scene.render.image_settings.file_format="PNG"; scene.render.image_settings.color_mode="RGB"
still_path.parent.mkdir(parents=True,exist_ok=True)
scene.frame_set(72)
scene.render.filepath=str(still_path.resolve())
still_result = bpy.ops.render.render(write_still=True)
print("STILL_RENDER_RESULT", sorted(still_result), "EXPECTED_PATH", str(still_path.resolve()), flush=True)
if "FINISHED" not in still_result:
    raise RuntimeError("Blender cancelled the still render: " + str(still_result))
if not still_path.is_file() or still_path.stat().st_size == 0:
    raise RuntimeError("Blender reported still render finished but PNG was not written: " + str(still_path.resolve()))
print("STILL_RENDER_OK", still_path.stat().st_size, "bytes", flush=True)
frames=video_path.parent/"palace_frames"; frames.mkdir(parents=True,exist_ok=True)
for old in frames.glob("frame_*.png"): old.unlink()
scene.render.filepath=str(frames/"frame_")
animation_result = bpy.ops.render.render(animation=True)
print("ANIMATION_RENDER_RESULT", sorted(animation_result), flush=True)
if "FINISHED" not in animation_result:
    raise RuntimeError("Blender cancelled animation render: " + str(animation_result))
frame_files = sorted(frames.glob("frame_*.png"))
if len(frame_files) != scene.frame_end - scene.frame_start + 1:
    raise RuntimeError(f"Expected {scene.frame_end - scene.frame_start + 1} rendered frames, found {len(frame_files)} in {frames}")
print("ANIMATION_FRAMES_OK", len(frame_files), flush=True)
video_path.parent.mkdir(parents=True,exist_ok=True)
cmd=["ffmpeg","-y","-framerate","24","-i",str(frames/"frame_%04d.png"),"-vf","scale=trunc(iw/2)*2:trunc(ih/2)*2","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",str(video_path)]
subprocess.run(cmd,check=True)
for p in (still_path,video_path):
    if not p.is_file() or p.stat().st_size==0: raise RuntimeError("Missing render output: "+str(p))
probe=subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=codec_name,width,height,pix_fmt","-show_entries","format=duration","-of","json",str(video_path)],check=True,capture_output=True,text=True)
import json
meta=json.loads(probe.stdout)
stream=meta["streams"][0]
duration=float(meta["format"]["duration"])
if stream["codec_name"] != "h264" or stream["pix_fmt"] != "yuv420p":
    raise RuntimeError("Unexpected video encoding: "+str(stream))
if stream["width"] % 2 or stream["height"] % 2:
    raise RuntimeError("Video dimensions must be even: "+str(stream))
if not 5.8 <= duration <= 6.2:
    raise RuntimeError("Expected a 6-second camera preview; got "+str(duration))
print("PALACE_PREVIEW_OK",json.dumps({"video":str(video_path),"bytes":video_path.stat().st_size,"duration":duration,"stream":stream}))
