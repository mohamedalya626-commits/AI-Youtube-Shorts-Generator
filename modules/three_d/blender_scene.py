"""Blender-side scene builder; executed inside Blender."""
import json, sys
from pathlib import Path
import bpy

def load_config():
    args=sys.argv[sys.argv.index("--")+1:]
    if len(args)!=1: raise RuntimeError("Expected one render-config JSON path after --.")
    return json.loads(Path(args[0]).read_text(encoding="utf-8"))

def import_character(path):
    ext=Path(path).suffix.lower()
    if ext==".blend":
        bpy.ops.wm.open_mainfile(filepath=path)
    elif ext in {".glb",".gltf"}:
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext==".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    else: raise RuntimeError("Unsupported character format: "+ext)

def aim_at(obj, point):
    from mathutils import Vector
    obj.rotation_euler=(Vector(point)-obj.location).to_track_quat("-Z","Y").to_euler()

def main():
    cfg=load_config()
    if Path(cfg["character"]).suffix.lower()!=".blend": import_character(cfg["character"])
    scene=bpy.context.scene
    meshes=[o for o in scene.objects if o.type=="MESH"]
    if not meshes: raise RuntimeError("Character asset contains no mesh objects.")
    from mathutils import Vector
    points=[o.matrix_world @ Vector(corner) for o in meshes for corner in o.bound_box]
    low=[min(p[i] for p in points) for i in range(3)]
    high=[max(p[i] for p in points) for i in range(3)]
    center=[(low[i]+high[i])/2 for i in range(3)]
    height=max(high[2]-low[2],1.0)
    action_name=cfg.get("action")
    if action_name:
        action=bpy.data.actions.get(action_name)
        rigs=[o for o in scene.objects if o.type=="ARMATURE"]
        if action is None or not rigs: raise RuntimeError("Requested Action or character armature is missing.")
        for rig in rigs:
            if rig.animation_data is None: rig.animation_data_create()
            rig.animation_data.action=action
    cam_data=bpy.data.cameras.new("CinematicCamera")
    camera=bpy.data.objects.new("CinematicCamera",cam_data); scene.collection.objects.link(camera); scene.camera=camera
    camera.location=(center[0]+float(cfg.get("camera_x",3.2)),center[1]-float(cfg.get("camera_distance",7)),center[2]+float(cfg.get("camera_z",height*.55)))
    camera.data.lens=float(cfg.get("lens_mm",50)); aim_at(camera,(center[0],center[1],center[2]+height*.42))
    for name,offset,power,size in (("Key",(4,-4,5),1500,4),("Fill",(-4,-2,2),700,5),("Rim",(0,4,4),1800,3)):
        data=bpy.data.lights.new(name,type="AREA"); data.energy=power; data.shape="DISK"; data.size=size
        lamp=bpy.data.objects.new(name,data); scene.collection.objects.link(lamp)
        lamp.location=(center[0]+offset[0],center[1]+offset[1],center[2]+offset[2]); aim_at(lamp,center)
    scene.render.engine="BLENDER_EEVEE_NEXT"
    scene.render.resolution_x=int(cfg.get("width",1080)); scene.render.resolution_y=int(cfg.get("height",1920)); scene.render.resolution_percentage=100
    scene.render.fps=int(cfg.get("fps",30)); scene.frame_start=int(cfg.get("start_frame",1)); scene.frame_end=scene.frame_start+int(cfg.get("frames",150))-1
    scene.render.image_settings.file_format="FFMPEG"; scene.render.ffmpeg.format="MPEG4"; scene.render.ffmpeg.codec="H264"
    scene.render.ffmpeg.constant_rate_factor="MEDIUM"; scene.render.filepath=str(Path(cfg["output"]).resolve())
    scene.world.color=(0.025,0.025,0.035); scene.view_settings.view_transform="AgX"
    scene.frame_set(scene.frame_start); bpy.ops.render.render(animation=True)

if __name__=="__main__": main()
