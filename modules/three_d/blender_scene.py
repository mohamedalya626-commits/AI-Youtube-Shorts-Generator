"""Blender-side scene builder; executed inside Blender."""
import json, sys, subprocess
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
    # Build a simple Tang-inspired palace courtyard around the animated character.
    def material(name, color, metallic=0.0, roughness=0.7):
        mat=bpy.data.materials.new(name); mat.diffuse_color=(*color,1.0)
        mat.use_nodes=True
        bsdf=mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value=(*color,1.0)
            bsdf.inputs["Metallic"].default_value=metallic
            bsdf.inputs["Roughness"].default_value=roughness
        return mat
    jade=material("Jade green",(0.035,0.20,0.14),0.25)
    gold=material("Aged gold",(0.55,0.30,0.07),0.65,0.3)
    stone=material("Warm sandstone",(0.34,0.22,0.13))
    floor_mat=material("Courtyard stone",(0.16,0.13,0.11))
    bpy.ops.mesh.primitive_plane_add(size=30, location=(center[0],center[1],low[2]-0.04))
    floor=bpy.context.object; floor.name="Palace courtyard floor"; floor.data.materials.append(floor_mat)
    for x in (-2.7,2.7):
        for y in (1.8,5.0):
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.22, depth=height*1.55,
                location=(center[0]+x,center[1]+y,low[2]+height*0.775))
            pillar=bpy.context.object; pillar.name="Palace jade pillar"; pillar.data.materials.append(jade)
            bevel=pillar.modifiers.new("Soft carved edges","BEVEL"); bevel.width=0.06; bevel.segments=3
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.32, depth=0.16,
                location=(center[0]+x,center[1]+y,low[2]+height*1.55))
            capital=bpy.context.object; capital.name="Gold pillar capital"; capital.data.materials.append(gold)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(center[0],center[1]+7.0,low[2]+height*0.75))
    wall=bpy.context.object; wall.name="Palace rear wall"; wall.dimensions=(9,0.35,height*1.8)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); wall.data.materials.append(stone)
    cam_data=bpy.data.cameras.new("CinematicCamera")
    camera=bpy.data.objects.new("CinematicCamera",cam_data); scene.collection.objects.link(camera); scene.camera=camera
    camera.location=(center[0]+float(cfg.get("camera_x",3.2)),center[1]-float(cfg.get("camera_distance",7)),center[2]+float(cfg.get("camera_z",height*.55)))
    camera.data.lens=float(cfg.get("lens_mm",50)); aim_at(camera,(center[0],center[1],center[2]+height*.42))
    for name,offset,power,size in (("Key",(4,-4,5),1500,4),("Fill",(-4,-2,2),700,5),("Rim",(0,4,4),1800,3)):
        data=bpy.data.lights.new(name,type="AREA"); data.energy=power; data.shape="DISK"; data.size=size
        lamp=bpy.data.objects.new(name,data); scene.collection.objects.link(lamp)
        lamp.location=(center[0]+offset[0],center[1]+offset[1],center[2]+offset[2]); aim_at(lamp,center)
    engines = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
    if "BLENDER_EEVEE_NEXT" in engines:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in engines:
        scene.render.engine = "BLENDER_EEVEE"
    else:
        scene.render.engine = "CYCLES"
    scene.render.resolution_x=int(cfg.get("width",1080)); scene.render.resolution_y=int(cfg.get("height",1920)); scene.render.resolution_percentage=100
    scene.render.fps=int(cfg.get("fps",30)); scene.frame_start=int(cfg.get("start_frame",1)); scene.frame_end=scene.frame_start+int(cfg.get("frames",150))-1
    # Render PNG frames because some distro Blender builds omit FFmpeg support.
    output=Path(cfg["output"]).resolve()
    output.parent.mkdir(parents=True,exist_ok=True)
    frames_dir=output.parent/"frames"
    frames_dir.mkdir(parents=True,exist_ok=True)
    for old_frame in frames_dir.glob("frame_*.png"): old_frame.unlink()
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.filepath=str(frames_dir/"frame_")
    scene.world.color=(0.055,0.035,0.02); scene.view_settings.view_transform="AgX"
    scene.render.resolution_percentage=int(cfg.get("resolution_percentage",70))
    scene.frame_set(scene.frame_start); bpy.ops.render.render(animation=True)
    ffmpeg=cfg.get("ffmpeg","ffmpeg")
    command=[ffmpeg,"-y","-framerate",str(scene.render.fps),"-start_number",str(scene.frame_start),
             "-i",str(frames_dir/"frame_%04d.png"),"-vf","scale=trunc(iw/2)*2:trunc(ih/2)*2","-c:v","libx264","-preset","veryfast",
             "-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",str(output)]
    subprocess.run(command,check=True)
    if not output.is_file() or output.stat().st_size==0:
        raise RuntimeError("FFmpeg did not produce a valid MP4 file.")

if __name__=="__main__": main()
