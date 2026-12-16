"""Procedural Tang-inspired wardrobe and hair details for the young Wu Zhao proxy.

This creates a visual dressing pass around the imported Ara3D rig. The scene
builder applies approximate nearest-deform-bone weights to these meshes so
the sleeves, bodice, skirt and ornaments follow the imported locomotion action.
This is a first deformation pass; inspect the rendered motion for clipping and
refine weights or replace key garments with production cloth before final shots.
"""
import bpy
import math
from mathutils import Vector

def _mat(name, color, metallic=0.0, roughness=0.55):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1.0)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value = (*color, 1.0)
        bs.inputs["Metallic"].default_value = metallic
        bs.inputs["Roughness"].default_value = roughness
    return m

def _mesh_object(name, verts, faces, material, collection=None):
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(material)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(obj)
    for poly in mesh.polygons:
        poly.use_smooth = True
    return obj

def _ring_shell(name, cx, cy, z0, rings, material, segments=48):
    verts, faces = [], []
    for z, rx, ry in rings:
        for i in range(segments):
            a = 2.0 * math.pi * i / segments
            verts.append((cx + math.cos(a) * rx, cy + math.sin(a) * ry, z))
    for r in range(len(rings)-1):
        for i in range(segments):
            a = r*segments+i
            b = r*segments+(i+1)%segments
            c = (r+1)*segments+(i+1)%segments
            d = (r+1)*segments+i
            faces.append((a,b,c,d))
    obj = _mesh_object(name, verts, faces, material)
    solid = obj.modifiers.new("Silk fabric thickness", "SOLIDIFY")
    solid.thickness = 0.008
    bevel = obj.modifiers.new("Soft fabric edges", "BEVEL")
    bevel.width = 0.006
    bevel.segments = 2
    return obj

def _sphere(name, loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; o.data.materials.append(material)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for p in o.data.polygons: p.use_smooth=True
    return o

def _rod(name, a, b, radius, material):
    mid=(Vector(a)+Vector(b))*0.5
    direction=Vector(b)-Vector(a)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=radius, depth=direction.length, location=mid)
    o=bpy.context.object; o.name=name
    o.rotation_euler=direction.to_track_quat("Z","Y").to_euler()
    o.data.materials.append(material)
    bevel=o.modifiers.new("Polished ornament edges","BEVEL"); bevel.width=radius*.22; bevel.segments=2
    return o

def dress_wu_zetian(center, low, high, height):
    """Add a restrained early-Tang layered ruqun-inspired outfit and court hair."""
    cx, cy = center.x, center.y
    z = low.z
    crimson = _mat("Wu Zhao - deep cinnabar silk", (0.30, 0.025, 0.035), 0.04, 0.38)
    outer = _mat("Wu Zhao - warm vermilion silk", (0.48, 0.075, 0.055), 0.03, 0.42)
    ivory = _mat("Wu Zhao - warm ivory silk", (0.72, 0.61, 0.43), 0.0, 0.5)
    gold = _mat("Wu Zhao - antique gold embroidery", (0.62, 0.39, 0.12), 0.58, 0.3)
    black = _mat("Wu Zhao - lacquer black hair", (0.018, 0.012, 0.012), 0.05, 0.28)
    # High-waisted, full-length layered skirt. Front faces camera (-Y).
    skirt = _ring_shell("Wu Zhao | layered high-waist silk skirt", cx, cy,
        z, [(z+height*.12,height*.25,height*.18),
            (z+height*.30,height*.205,height*.15),
            (z+height*.52,height*.125,height*.105),
            (z+height*.57,height*.12,height*.10)], crimson)
    skirt["design_note"]="Early Tang inspired high-waisted layered ruqun silhouette"
    # Outer front apron panel and narrow gold hem piping.
    _ring_shell("Wu Zhao | outer skirt layer", cx, cy-.006, z,
        [(z+height*.13,height*.255,height*.185),
         (z+height*.31,height*.215,height*.155),
         (z+height*.535,height*.132,height*.11)], outer)
    # Fitted overlapping-collar bodice.
    bodice=_ring_shell("Wu Zhao | crossed-collar bodice",cx,cy,z,
        [(z+height*.52,height*.105,height*.09),
         (z+height*.60,height*.105,height*.085),
         (z+height*.76,height*.082,height*.075),
         (z+height*.83,height*.095,height*.078)], outer)
    # Ivory inner collar visible as two diagonal front bands.
    _rod("Inner collar left", (cx-.075*height,cy-height*.079,z+height*.82),
         (cx+.005*height,cy-height*.094,z+height*.70), .012*height, ivory)
    _rod("Inner collar right", (cx+.075*height,cy-height*.079,z+height*.82),
         (cx-.005*height,cy-height*.094,z+height*.70), .012*height, ivory)
    # Broad sash around empire waist.
    bpy.ops.mesh.primitive_torus_add(major_radius=height*.108,minor_radius=height*.012,
        major_segments=48,minor_segments=10,location=(cx,cy,z+height*.565))
    sash=bpy.context.object; sash.name="Wu Zhao | antique-gold waist sash"; sash.scale.y=.82
    sash.data.materials.append(gold)
    # Long hanging sash tails at the front.
    for dx in (-.035,.035):
        _rod("Sash hanging gold edge",(cx+dx*height,cy-height*.105,z+height*.56),
             (cx+dx*height*.7,cy-height*.12,z+height*.34),.006*height,gold)
    # Flowing sleeve shells, slightly flared, at shoulder positions.
    for side,label in ((-1,"left"),(1,"right")):
        shoulder=(cx+side*height*.105,cy,z+height*.77)
        elbow=(cx+side*height*.19,cy-height*.005,z+height*.68)
        wrist=(cx+side*height*.245,cy-height*.018,z+height*.57)
        _rod("Silk sleeve "+label+" upper",shoulder,elbow,.052*height,outer)
        _rod("Silk sleeve "+label+" lower",elbow,wrist,.045*height,outer)
        _sphere("Silk sleeve "+label+" cuff",wrist,(.05*height,.05*height,.025*height),ivory)
    # Hair silhouette: smooth high court bun and side coils; dark, not modern brown.
    head_top=high.z-height*.055
    _sphere("Tang court high chignon",(cx,cy+.008*height,head_top),
            (.105*height,.105*height,.075*height),black)
    for side in (-1,1):
        _sphere("Tang court side coil",(cx+side*.075*height,cy,head_top-height*.018),
                (.052*height,.07*height,.055*height),black)
    # Modest gold hairpins and a small floral ornament, suitable for a young entrant.
    _rod("Gold hairpin",(cx-.13*height,cy,head_top+.012*height),
         (cx+.13*height,cy,head_top+.012*height),.006*height,gold)
    _sphere("Small court hair ornament",(cx+.045*height,cy-.075*height,head_top+.025*height),
            (.025*height,.012*height,.025*height),gold)
    # Restrained embroidered border accents around skirt; no crown or imperial regalia.
    for side in (-1,1):
        _rod("Skirt gold border "+str(side),
             (cx+side*.19*height,cy-height*.105,z+height*.18),
             (cx+side*.115*height,cy-height*.08,z+height*.52),.004*height,gold)
    return [o.name for o in bpy.context.scene.objects if o.name.startswith("Wu Zhao |") or o.name.startswith("Tang court")]
