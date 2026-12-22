"""Bake a sculpted scene with real surface relief and export it.

blender -b parts.blend --python bake.py -- <out folder> <name> [size]
Objects named head*, eye* get their own atlas, so the face keeps its detail. Hair strands stay as geometry with vertex colours.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import kit

args = sys.argv[sys.argv.index("--") + 1:]
out, name = Path(args[0]).resolve(), args[1]
size = int(args[2]) if len(args) > 2 else 4096
out.mkdir(parents=True, exist_ok=True)


def merge(objects, label):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:  # joining drops modifiers, so apply smoothing and decimation first
        bpy.context.view_layer.objects.active = o
        for modifier in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=modifier.name)
    for o in objects:
        o.select_set(True)
        while o.data.uv_layers:
            o.data.uv_layers.remove(o.data.uv_layers[0])
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects) > 1:
        bpy.ops.object.join()
    m = bpy.context.active_object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    m.name = m.data.name = f"{name}_{label}"
    m.data.validate()
    return m


def bake(m, label):
    m.data.uv_layers.active = m.data.uv_layers.new(name="atlas")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0015, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    maps = {}
    for channel, data in (("Base Color", False), ("Roughness", True), ("Metallic", True)):
        maps[channel] = kit._bake_channel(m, f"{label}_{channel}", size, channel, data, size // 256)
    normal = bpy.data.images.new(f"{label}_Normal", size, size, alpha=False, is_data=True)
    for mat in m.data.materials:
        node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = normal
        mat.node_tree.nodes.active = node
    bpy.ops.object.bake(type="NORMAL", margin=size // 256, margin_type="ADJACENT_FACES")
    maps["Normal"] = normal
    skin = bpy.data.materials.new(f"{name}_{label}")
    skin.use_nodes = True
    tree = skin.node_tree
    shader = tree.nodes["Principled BSDF"]
    for channel, image in maps.items():
        image.filepath_raw = str(out / f"{label}_{channel.lower().replace(' ', '_')}.png")
        image.file_format = "PNG"
        image.save()
        image.colorspace_settings.name = "sRGB" if channel == "Base Color" else "Non-Color"
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        if channel == "Normal":
            bend = tree.nodes.new("ShaderNodeNormalMap")
            tree.links.new(node.outputs["Color"], bend.inputs["Color"])
            tree.links.new(bend.outputs[0], shader.inputs["Normal"])
        else:
            tree.links.new(node.outputs["Color"], shader.inputs[channel])
    m.data.materials.clear()
    m.data.materials.append(skin)
    for p in m.data.polygons:
        p.material_index = 0


scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 8
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
strands = [o for o in meshes if "Color" in o.data.color_attributes]
close = [o for o in meshes if o not in strands and o.name.split(".")[0] in ("head", "eye")]
rest = [o for o in meshes if o not in strands and o not in close]
for group, label in ((close, "head"), (rest, "body")):
    if group:
        bake(merge(group, label), label)
if strands:
    merge(strands, "hair")
report = {}
for o in bpy.data.objects:
    if o.type == "MESH":
        o.data.calc_loop_triangles()
        report[o.name] = len(o.data.loop_triangles)
(out / "accurate.json").write_text(json.dumps({"triangles": report, "total": sum(report.values()), "texture": size}, indent=2))
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), use_selection=True, export_vertex_color="ACTIVE", export_all_vertex_colors=False)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{name}.blend"))
print("REPORT", json.dumps(report))
