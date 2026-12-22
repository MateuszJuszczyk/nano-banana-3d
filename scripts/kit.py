"""Blender helpers: build parts from view pixels, bake PBR maps, export and render.

Model faces Blender -Y with Z up. Import from a model script run as:
blender -b --factory-startup --python model.py -- <output folder>
"""

import itertools
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

grain_default = 14.0
model_length = 3.0


def folder():
    return Path(sys.argv[sys.argv.index("--") + 1]).resolve()


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def linear(channel):
    c = channel / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _new_material(name):
    material = bpy.data.materials.new(name)
    if material.node_tree is None:
        material.use_nodes = True
    return material


def _mix_rgb(tree, blend_type, factor, a, b):
    node = tree.nodes.new("ShaderNodeMix")
    node.data_type = "RGBA"
    node.blend_type = blend_type
    node.clamp_factor = True
    node.clamp_result = True
    if isinstance(factor, (int, float)):
        node.inputs["Factor"].default_value = factor
    else:
        tree.links.new(factor, node.inputs["Factor"])
    if isinstance(a, tuple):
        node.inputs["A"].default_value = a
    else:
        tree.links.new(a, node.inputs["A"])
    if isinstance(b, tuple):
        node.inputs["B"].default_value = b
    else:
        tree.links.new(b, node.inputs["B"])
    return node.outputs["Result"]


def _mix_float(tree, factor, a, b):
    node = tree.nodes.new("ShaderNodeMix")
    node.data_type = "FLOAT"
    node.clamp_factor = True
    node.clamp_result = True
    if isinstance(factor, (int, float)):
        node.inputs["Factor"].default_value = factor
    else:
        tree.links.new(factor, node.inputs["Factor"])
    if isinstance(a, (int, float)):
        node.inputs["A"].default_value = a
    else:
        tree.links.new(a, node.inputs["A"])
    if isinstance(b, (int, float)):
        node.inputs["B"].default_value = b
    else:
        tree.links.new(b, node.inputs["B"])
    return node.outputs["Result"]


def _math(tree, op, a, b=None, clamp=False):
    node = tree.nodes.new("ShaderNodeMath")
    node.operation = op
    node.use_clamp = clamp
    if isinstance(a, (int, float)):
        node.inputs[0].default_value = a
    else:
        tree.links.new(a, node.inputs[0])
    if b is not None:
        if isinstance(b, (int, float)):
            node.inputs[1].default_value = b
        else:
            tree.links.new(b, node.inputs[1])
    return node.outputs["Value"]


def _map_range(tree, value, in_min, in_max, out_min, out_max):
    node = tree.nodes.new("ShaderNodeMapRange")
    node.clamp = True
    node.interpolation_type = "SMOOTHSTEP"
    tree.links.new(value, node.inputs["Value"])
    node.inputs["From Min"].default_value = in_min
    node.inputs["From Max"].default_value = in_max
    node.inputs["To Min"].default_value = out_min
    node.inputs["To Max"].default_value = out_max
    return node.outputs["Result"]


def _surface(
    name,
    rgb,
    *,
    roughness=0.45,
    metallic=0.05,
    wear=0.42,
    grime=0.52,
    wear_color=None,
    wear_roughness=0.26,
    wear_metallic=None,
    grime_roughness=0.86,
    grain=None,
    micro_contrast=0.07,
    rough_variation=0.06,
    gradient_strength=0.14,
):
    """Stylized industrial PBR material: convex edge wear, crevice grime, vertical gradient."""
    material = _new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]

    base = tuple(linear(v) for v in rgb)
    if wear_color is None:
        lum = 0.2126 * base[0] + 0.7152 * base[1] + 0.0722 * base[2]
        wear_rgb = tuple(min(1.0, c * 0.65 + (lum * 0.7 + 0.26) * 0.55) for c in base)
    else:
        wear_rgb = tuple(linear(v) for v in wear_color)
    grime_rgb = (0.022, 0.018, 0.016, 1.0)

    geom = tree.nodes.new("ShaderNodeNewGeometry")
    texcoord = tree.nodes.new("ShaderNodeTexCoord")

    scale = grain or grain_default
    fine = tree.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = scale * 2.2
    fine.inputs["Detail"].default_value = 6.0
    fine.inputs["Roughness"].default_value = 0.65
    tree.links.new(geom.outputs["Position"], fine.inputs["Vector"])

    broad = tree.nodes.new("ShaderNodeTexNoise")
    broad.inputs["Scale"].default_value = scale * 1.35
    broad.inputs["Detail"].default_value = 4.0
    broad.inputs["Roughness"].default_value = 0.62
    tree.links.new(geom.outputs["Position"], broad.inputs["Vector"])

    sep_gen = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(texcoord.outputs["Generated"], sep_gen.inputs["Vector"])
    sep_nrm = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(geom.outputs["Normal"], sep_nrm.inputs["Vector"])
    grad_z = _map_range(
        tree,
        sep_gen.outputs["Z"],
        0.0,
        1.0,
        1.0 - gradient_strength,
        1.0 + gradient_strength * 0.65,
    )
    up_lift = _math(tree, "MULTIPLY", sep_nrm.outputs["Z"], gradient_strength * 0.35)
    grad_total = _math(tree, "ADD", grad_z, up_lift, clamp=False)

    micro = _map_range(
        tree,
        fine.outputs["Fac"],
        0.25,
        0.75,
        1.0 - micro_contrast,
        1.0 + micro_contrast,
    )
    value_mul = _math(tree, "MULTIPLY", grad_total, micro)
    comb = tree.nodes.new("ShaderNodeCombineColor")
    tree.links.new(value_mul, comb.inputs["Red"])
    tree.links.new(value_mul, comb.inputs["Green"])
    tree.links.new(value_mul, comb.inputs["Blue"])
    base_col = _mix_rgb(tree, "MULTIPLY", 1.0, (*base, 1.0), comb.outputs["Color"])

    ao = tree.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = max(0.08, model_length * 0.14)

    bevel = tree.nodes.new("ShaderNodeBevel")
    bevel.samples = 8
    bevel.inputs["Radius"].default_value = max(0.016, model_length * 0.022)

    dot = tree.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    tree.links.new(bevel.outputs["Normal"], dot.inputs[0])
    tree.links.new(geom.outputs["Normal"], dot.inputs[1])
    edge_raw = _math(tree, "SUBTRACT", 1.0, dot.outputs["Value"], clamp=True)
    edge_sharp = _map_range(tree, edge_raw, 0.008, 0.085, 0.0, 1.0)
    convex_gate = _map_range(tree, ao.outputs["AO"], 0.50, 0.84, 0.0, 1.0)
    chip_breakup = _map_range(tree, fine.outputs["Fac"], 0.22, 0.72, 0.55, 1.35)
    edge_mask = _math(
        tree,
        "MULTIPLY",
        _math(tree, "MULTIPLY", edge_sharp, convex_gate, clamp=True),
        _math(tree, "MULTIPLY", chip_breakup, wear, clamp=True),
        clamp=True,
    )

    inv_ao = _math(tree, "SUBTRACT", 1.0, ao.outputs["AO"], clamp=True)
    crevice_raw = _map_range(tree, inv_ao, 0.08, 0.68, 0.0, 1.0)
    grime_breakup = _map_range(tree, broad.outputs["Fac"], 0.25, 0.75, 0.78, 1.22)
    grime_mask = _math(
        tree,
        "MULTIPLY",
        crevice_raw,
        _math(tree, "MULTIPLY", grime_breakup, grime, clamp=True),
        clamp=True,
    )

    col_worn = _mix_rgb(tree, "MIX", edge_mask, base_col, (*wear_rgb, 1.0))
    col_final = _mix_rgb(tree, "MIX", grime_mask, col_worn, grime_rgb)
    tree.links.new(col_final, shader.inputs["Base Color"])

    rough_base = _map_range(
        tree,
        broad.outputs["Fac"],
        0.25,
        0.75,
        max(0.06, roughness - rough_variation),
        min(0.96, roughness + rough_variation),
    )
    rough_worn = _mix_float(tree, edge_mask, rough_base, wear_roughness)
    rough_final = _mix_float(tree, grime_mask, rough_worn, grime_roughness)
    tree.links.new(rough_final, shader.inputs["Roughness"])

    target_wear_metal = metallic if wear_metallic is None else wear_metallic
    metal_worn = _mix_float(tree, edge_mask, metallic, target_wear_metal)
    metal_final = _mix_float(tree, grime_mask, metal_worn, 0.0)
    tree.links.new(metal_final, shader.inputs["Metallic"])

    return material


def paint(
    name,
    rgb,
    wear=0.72,
    grime=0.62,
    roughness=0.44,
    metallic=0.06,
    chip=None,
    grain=None,
):
    """Painted industrial metal: satin coat, chipped metallic convex edges, dark crevice grime."""
    chip_color = (
        chip if chip is not None else tuple(min(255, int(c * 0.35 + 158)) for c in rgb)
    )
    return _surface(
        name,
        rgb,
        roughness=roughness,
        metallic=metallic,
        wear=wear,
        grime=grime,
        wear_color=chip_color,
        wear_roughness=0.22,
        wear_metallic=0.68,
        grime_roughness=0.88,
        grain=grain,
        micro_contrast=0.06,
        rough_variation=0.06,
    )


def metal(name, rgb, roughness=0.28, metallic=0.90, wear=0.68, grime=0.62, grain=None):
    """Bare machined or cast metal (steel, gunmetal, brass): bright burnished edges, dark oil crevices."""
    burnished = tuple(min(255, int(c * 1.38 + 36)) for c in rgb)
    return _surface(
        name,
        rgb,
        roughness=roughness,
        metallic=metallic,
        wear=wear,
        grime=grime,
        wear_color=burnished,
        wear_roughness=max(0.10, roughness - 0.16),
        wear_metallic=min(1.0, metallic + 0.06),
        grime_roughness=0.80,
        grain=grain,
        micro_contrast=0.05,
        rough_variation=0.05,
    )


def rubber(name, rgb, roughness=0.86, wear=0.35, grime=0.50, grain=None):
    """Matte rubber, grips, tires, dark bores: non-metallic, high roughness, subtle rubbed corners."""
    rubbed = tuple(min(255, int(c * 1.45 + 26)) for c in rgb)
    return _surface(
        name,
        rgb,
        roughness=roughness,
        metallic=0.0,
        wear=wear,
        grime=grime,
        wear_color=rubbed,
        wear_roughness=0.66,
        wear_metallic=0.0,
        grime_roughness=0.95,
        grain=grain,
        micro_contrast=0.04,
        rough_variation=0.04,
        gradient_strength=0.10,
    )


def glow(name, rgb, strength=3.0, roughness=0.14):
    """Lit lamp, lens, indicator or energy ring; baked into emissive.png."""
    material = _new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    base = tuple(linear(v) for v in rgb)
    shader.inputs["Base Color"].default_value = (*base, 1.0)
    shader.inputs["Metallic"].default_value = 0.0
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Emission Color"].default_value = (*base, 1.0)
    shader.inputs["Emission Strength"].default_value = float(strength)
    return material


def decal(name, path, roughness=0.24, metallic=0.0, glow_strength=0.0):
    """Material showing a view image; map a part onto it with Sheet.stick."""
    material = _new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    uv = tree.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "decal"
    sampler = tree.nodes.new("ShaderNodeTexImage")
    sampler.image = bpy.data.images.load(str(path))
    sampler.extension = "EXTEND"
    tree.links.new(uv.outputs["UV"], sampler.inputs["Vector"])
    tree.links.new(sampler.outputs["Color"], shader.inputs["Base Color"])
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    if glow_strength > 0:
        tree.links.new(sampler.outputs["Color"], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = float(glow_strength)
    return material


def add(name, vertices, faces, material, bevel=0.0, segments=2):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    work = bmesh.new()
    work.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(work, faces=work.faces)
    work.to_mesh(mesh)
    work.free()
    mesh.materials.append(material)
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    if bevel:
        modifier = item.modifiers.new("bevel", "BEVEL")
        modifier.width = bevel
        modifier.segments = segments
        modifier.limit_method = "ANGLE"
        modifier.angle_limit = math.radians(40)
    return item


def lathe(name, profile, material, centre, axis, sides=32, bevel=0.0):
    """Surface of revolution from (height along axis, radius) pairs."""
    turn = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized()).to_matrix()
    vertices, rings = [], []
    for height, radius in profile:
        if radius <= 1e-6:
            rings.append([len(vertices)])
            vertices.append(Vector(centre) + turn @ Vector((0, 0, height)))
            continue
        ring = []
        for i in range(sides):
            angle = 2 * math.pi * (i + 0.5) / sides
            ring.append(len(vertices))
            vertices.append(
                Vector(centre)
                + turn
                @ Vector((radius * math.cos(angle), radius * math.sin(angle), height))
            )
        rings.append(ring)
    faces = []
    for a, b in itertools.pairwise(rings):
        for i in range(sides):
            j = (i + 1) % sides
            face = list(
                dict.fromkeys(
                    [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
                )
            )
            if len(face) > 2:
                faces.append(face)
    return add(name, vertices, faces, material, bevel)


def extrude(name, near, far, material, bevel=0.0, segments=2):
    count = len(near)
    faces = [list(range(count)), list(range(count, 2 * count))]
    for i in range(count):
        j = (i + 1) % count
        faces.append([i, j, j + count, i + count])
    return add(name, near + far, faces, material, bevel, segments)


class Sheet:
    """Converts view pixels to model units.

    length, length_px: real length of the object and the same distance in right.png.
    middle_u: column of right.png that becomes y = 0. base_v: row that becomes z = 0
    (the ground for a bottom pivot, the main axis for a held tool).
    u and v are right.png pixels. x is pixels right of the centre line in front.png.
    """

    def __init__(self, length, length_px, middle_u, base_v):
        global grain_default, model_length
        self.scale = length / length_px
        self.length_px = length_px
        self.middle = middle_u
        self.base = base_v
        model_length = float(length)
        grain_default = 40 / length

    def at(self, u, v, x=0.0):
        s = self.scale
        return Vector((x * s, -(u - self.middle) * s, (self.base - v) * s))

    def side(self, name, outline, width, material, bevel=6, x=0.0, segments=2):
        """(u, v) outline from the side view, `width` pixels thick."""
        near = [self.at(u, v, x - width / 2) for u, v in outline]
        far = [self.at(u, v, x + width / 2) for u, v in outline]
        return extrude(name, near, far, material, bevel * self.scale, segments)

    def front(self, name, outline, rear_u, front_u, material, bevel=6, segments=2):
        """(x, v) outline from the front view, between two side-view columns."""
        near = [self.at(rear_u, v, x) for x, v in outline]
        far = [self.at(front_u, v, x) for x, v in outline]
        return extrude(name, near, far, material, bevel * self.scale, segments)

    def block(self, name, u0, u1, v0, v1, x0, x1, material, bevel=4):
        return self.front(
            name, [(x0, v0), (x1, v0), (x1, v1), (x0, v1)], u0, u1, material, bevel
        )

    def along(self, name, profile, material, v, x=0.0, sides=28):
        """Round part on a front-back axis; profile is (u, radius)."""
        shape = [((u - self.middle) * self.scale, r * self.scale) for u, r in profile]
        return lathe(
            name, shape, material, self.at(self.middle, v, x), (0, -1, 0), sides
        )

    def across(self, name, profile, material, u, v, x, direction, sides=28):
        """Round part on a left-right axis (wheel, dial); profile is (outward offset, radius), direction is 1 or -1."""
        shape = [(h * self.scale, r * self.scale) for h, r in profile]
        return lathe(name, shape, material, self.at(u, v, x), (direction, 0, 0), sides)

    def up(self, name, profile, material, u, v, x=0.0, sides=24):
        """Round part on a vertical axis; profile is (rise above v, radius)."""
        shape = [(h * self.scale, r * self.scale) for h, r in profile]
        return lathe(name, shape, material, self.at(u, v, x), (0, 0, 1), sides)

    def stick(self, part, image_size, mirror_about=None, axis="side", center_x=None):
        """Map a part onto a view image decal.

        axis="side": maps side-view (u, v) from right.png/left.png.
        axis="front" or "back": maps (x, v) from front.png/back.png around center_x (defaults to width / 2).
        """
        layer = part.data.uv_layers.new(name="decal")
        width, height = image_size
        cx = width / 2 if center_x is None else center_x
        for loop in part.data.loops:
            point = part.data.vertices[loop.vertex_index].co
            v = self.base - point.z / self.scale
            if axis == "side":
                u = self.middle - point.y / self.scale
                if mirror_about is not None:
                    u = 2 * mirror_about - u
            elif axis == "front":
                u = cx + point.x / self.scale
            elif axis == "back":
                u = cx - point.x / self.scale
            else:
                raise ValueError(f"unknown stick axis: {axis}")
            layer.data[loop.index].uv = (u / width, 1 - v / height)


_RAY_DIRS = (
    Vector((0.713, 0.521, 0.469)).normalized(),
    Vector((-0.411, 0.789, -0.456)).normalized(),
    Vector((-0.562, -0.331, 0.758)).normalized(),
)


def _point_inside_bvh(point, bvh, lo, hi):
    if not (lo.x < point.x < hi.x and lo.y < point.y < hi.y and lo.z < point.z < hi.z):
        return False
    for direction in _RAY_DIRS:
        loc, normal, _, _ = bvh.ray_cast(point, direction)
        if loc is None or direction.dot(normal) <= 0.0:
            return False
    return True


def _strip_buried_faces(parts):
    """Remove faces completely buried inside another closed solid part so they waste no triangles or UV space."""
    solids = []
    for part in parts:
        bm = bmesh.new()
        bm.from_mesh(part.data)
        bm.transform(part.matrix_world)
        bm.normal_update()
        is_closed = len(bm.edges) > 0 and all(len(e.link_faces) == 2 for e in bm.edges)
        if is_closed and len(bm.verts) >= 4:
            coords = [v.co for v in bm.verts]
            lo = Vector(
                (
                    min(c.x for c in coords),
                    min(c.y for c in coords),
                    min(c.z for c in coords),
                )
            )
            hi = Vector(
                (
                    max(c.x for c in coords),
                    max(c.y for c in coords),
                    max(c.z for c in coords),
                )
            )
            solids.append((part, BVHTree.FromBMesh(bm), lo, hi))
        bm.free()

    removed = 0
    eps = max(1e-4, model_length * 1e-4)
    for part in parts:
        bm = bmesh.new()
        bm.from_mesh(part.data)
        bm.normal_update()
        mw = part.matrix_world
        inv_t = mw.inverted_safe().transposed().to_3x3()
        to_delete = []
        for face in bm.faces:
            center = mw @ face.calc_center_median()
            normal = (inv_t @ face.normal).normalized()
            pts = [center + normal * eps]
            for vert in face.verts:
                pts.append(center.lerp(mw @ vert.co, 0.92) + normal * eps)
            for other, bvh, lo, hi in solids:
                if other is part:
                    continue
                if all(_point_inside_bvh(pt, bvh, lo, hi) for pt in pts):
                    to_delete.append(face)
                    break
        if to_delete:
            bmesh.ops.delete(bm, geom=to_delete, context="FACES")
            bm.to_mesh(part.data)
            removed += len(to_delete)
        bm.free()
    if removed:
        print(f"STRIPPED {removed} buried faces")


def join(name, sculpted=False):
    """Merge every part. sculpted=True is for Clay parts: all smooth, no buried-face search (slow on dense meshes)."""
    bpy.ops.object.select_all(action="DESELECT")
    parts = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for part in parts:
        bpy.context.view_layer.objects.active = part
        part.select_set(True)
        for modifier in list(part.modifiers):
            bpy.ops.object.modifier_apply(modifier=modifier.name)
        if "decal" not in part.data.uv_layers:
            part.data.uv_layers.new(name="decal")
        part.select_set(False)
    if not sculpted:
        _strip_buried_faces(parts)
    parts = [p for p in parts if len(p.data.polygons) > 0]
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    model = bpy.context.active_object
    model.name = name
    model.data.name = name
    model.data.validate()
    if not sculpted:
        model.data.set_sharp_from_angle(angle=math.radians(38))
    for polygon in model.data.polygons:
        polygon.use_smooth = True
    return model


def _max_emissive_strength(model):
    peak = 0.0
    for mat in model.data.materials:
        if not mat or not mat.node_tree:
            continue
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if not bsdf:
            continue
        sock = bsdf.inputs["Emission Strength"]
        if sock.is_linked:
            peak = max(peak, 1.0)
        else:
            peak = max(peak, float(sock.default_value))
    return peak


def _bake_channel(model, name, size, channel, is_data, margin, max_emissive=1.0):
    image = bpy.data.images.new(name, size, size, alpha=False, is_data=is_data)
    image.colorspace_settings.name = "Non-Color" if is_data else "sRGB"

    saved = []
    for mat in model.data.materials:
        tree = mat.node_tree
        bsdf = tree.nodes["Principled BSDF"]
        output = tree.nodes["Material Output"]
        orig_links = [link.from_socket for link in output.inputs["Surface"].links]

        emit = tree.nodes.new("ShaderNodeEmission")
        emit.inputs["Strength"].default_value = 1.0
        temp_nodes = [emit]

        if channel == "Base Color":
            src = bsdf.inputs["Base Color"]
            if src.is_linked:
                tree.links.new(src.links[0].from_socket, emit.inputs["Color"])
            else:
                emit.inputs["Color"].default_value = tuple(src.default_value)
        elif channel in ("Roughness", "Metallic"):
            src = bsdf.inputs[channel]
            if src.is_linked:
                comb = tree.nodes.new("ShaderNodeCombineColor")
                temp_nodes.append(comb)
                sock = src.links[0].from_socket
                tree.links.new(sock, comb.inputs["Red"])
                tree.links.new(sock, comb.inputs["Green"])
                tree.links.new(sock, comb.inputs["Blue"])
                tree.links.new(comb.outputs["Color"], emit.inputs["Color"])
            else:
                v = float(src.default_value)
                emit.inputs["Color"].default_value = (v, v, v, 1.0)
        elif channel == "Emissive":
            src = bsdf.inputs["Emission Strength"]
            if src.is_linked:
                val = _math(
                    tree, "DIVIDE", src.links[0].from_socket, max_emissive, clamp=True
                )
                temp_nodes.append(val.node)
                comb = tree.nodes.new("ShaderNodeCombineColor")
                temp_nodes.append(comb)
                tree.links.new(val, comb.inputs["Red"])
                tree.links.new(val, comb.inputs["Green"])
                tree.links.new(val, comb.inputs["Blue"])
                tree.links.new(comb.outputs["Color"], emit.inputs["Color"])
            else:
                v = (
                    min(1.0, max(0.0, float(src.default_value) / max_emissive))
                    if max_emissive > 0
                    else 0.0
                )
                emit.inputs["Color"].default_value = (v, v, v, 1.0)

        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tree.nodes.active = tex
        temp_nodes.append(tex)
        tree.links.new(emit.outputs["Emission"], output.inputs["Surface"])
        saved.append((tree, output, orig_links, temp_nodes))

    bpy.ops.object.bake(type="EMIT", margin=margin, margin_type="ADJACENT_FACES")

    for tree, output, orig_links, temp_nodes in saved:
        for link in list(output.inputs["Surface"].links):
            tree.links.remove(link)
        for src in orig_links:
            tree.links.new(src, output.inputs["Surface"])
        for node in temp_nodes:
            tree.nodes.remove(node)

    return image


def _emissive_colour(albedo, mask, name):
    """Albedo times the glow mask, so FBX and GLB carry the glow as an ordinary texture."""
    width, height = albedo.size
    colour = np.array(albedo.pixels[:], dtype=np.float32).reshape(-1, 4)
    strength = np.array(mask.pixels[:], dtype=np.float32).reshape(-1, 4)[:, :1]
    rgb = colour[:, :3]
    flat = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    flat *= strength
    colour[:, :3] = np.where(
        flat <= 0.0031308, flat * 12.92, 1.055 * flat ** (1 / 2.4) - 0.055
    )
    image = bpy.data.images.new(name, width, height, alpha=False)
    image.pixels = colour.ravel()
    return image


def finish(model, out, size=1024, render_views=True, samples=48):
    """Unwrap cleanly, bake PBR maps (albedo, roughness, metalness, optional emissive), export and render."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    name = model.name
    mesh = model.data

    bake_margin = max(4, size // 256)
    uv_margin = (bake_margin * 2 + 3) / size

    mesh.uv_layers.active = mesh.uv_layers.new(name="atlas")
    bpy.ops.object.select_all(action="DESELECT")
    model.select_set(True)
    bpy.context.view_layer.objects.active = model
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(66),
        island_margin=uv_margin,
        correct_aspect=True,
        scale_to_bounds=True,
    )
    bpy.ops.uv.pack_islands(
        margin=uv_margin,
        margin_method="FRACTION",
        shape_method="CONCAVE",
        rotate=True,
    )
    bpy.ops.object.mode_set(mode="OBJECT")
    # With thousands of islands the margins alone overflow the atlas and the bake comes out black.
    if max(max(loop.uv) for loop in mesh.uv_layers.active.data) > 1.0:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(66), island_margin=0.0012, scale_to_bounds=False
        )
        bpy.ops.object.mode_set(mode="OBJECT")

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.world = bpy.data.worlds.new("bake")

    max_emissive = _max_emissive_strength(model)
    albedo = _bake_channel(
        model, f"{name}_albedo", size, "Base Color", False, bake_margin
    )
    roughness = _bake_channel(
        model, f"{name}_roughness", size, "Roughness", True, bake_margin
    )
    metalness = _bake_channel(
        model, f"{name}_metalness", size, "Metallic", True, bake_margin
    )

    maps = ["albedo.png", "roughness.png", "metalness.png"]
    for img, filename in (
        (albedo, "albedo.png"),
        (roughness, "roughness.png"),
        (metalness, "metalness.png"),
    ):
        img.filepath_raw = str(out / filename)
        img.file_format = "PNG"
        img.save()

    emissive = None
    emissive_path = out / "emissive.png"
    if max_emissive > 0.0:
        emissive = _bake_channel(
            model, f"{name}_emissive", size, "Emissive", True, bake_margin, max_emissive
        )
        arr = np.array(emissive.pixels[:], dtype=np.float32)
        if float(arr[::4].max()) > 0.01:
            emissive.filepath_raw = str(emissive_path)
            emissive.file_format = "PNG"
            emissive.save()
            maps.append("emissive.png")
        else:
            bpy.data.images.remove(emissive)
            emissive = None
            max_emissive = 0.0
    if emissive is None:
        emissive_path.unlink(missing_ok=True)
        (out / "emissive_color.png").unlink(missing_ok=True)

    material = _new_material(name)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]

    def _add_map(img, target, colorspace):
        img.colorspace_settings.name = colorspace
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = img
        tree.links.new(node.outputs["Color"], target)
        return node

    _add_map(albedo, shader.inputs["Base Color"], "sRGB")
    _add_map(roughness, shader.inputs["Roughness"], "Non-Color")
    _add_map(metalness, shader.inputs["Metallic"], "Non-Color")
    if emissive is not None:
        glow_map = _emissive_colour(albedo, emissive, f"{name}_emissive_color")
        glow_map.filepath_raw = str(out / "emissive_color.png")
        glow_map.file_format = "PNG"
        glow_map.save()
        _add_map(glow_map, shader.inputs["Emission Color"], "sRGB")
        shader.inputs["Emission Strength"].default_value = max_emissive

    mesh.materials.clear()
    mesh.materials.append(material)
    for polygon in mesh.polygons:
        polygon.material_index = 0
    # Keep only the atlas: leftover layers (decals, Blender primitives) would be read instead of it.
    for layer_name in [layer.name for layer in mesh.uv_layers if layer.name != "atlas"]:
        mesh.uv_layers.remove(mesh.uv_layers[layer_name])
    mesh.uv_layers["atlas"].active_render = True

    bpy.ops.object.select_all(action="DESELECT")
    model.select_set(True)
    bpy.context.view_layer.objects.active = model
    bpy.ops.export_scene.fbx(
        filepath=str(out / f"{name}.fbx"),
        use_selection=True,
        apply_unit_scale=True,
        bake_space_transform=True,
        path_mode="COPY",
        embed_textures=True,
    )
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), use_selection=True)

    mesh.calc_loop_triangles()
    report = {
        "triangles": len(mesh.loop_triangles),
        "size_xyz": [round(v, 2) for v in model.dimensions],
        "texture": size,
        "maps": maps,
        "emissive_strength": round(max_emissive, 2),
    }
    (out / "gameready.json").write_text(json.dumps(report, indent=2))
    print("REPORT", json.dumps(report))
    if render_views:
        render(model, out, has_emissive=emissive is not None)


def _setup_studio_world(scene):
    """Neutral dark studio backdrop for the camera, bright studio softbox dome for PBR reflections."""
    world = bpy.data.worlds.new("studio")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()

    texcoord = tree.nodes.new("ShaderNodeTexCoord")
    sep = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(texcoord.outputs["Generated"], sep.inputs["Vector"])

    ramp = tree.nodes.new("ShaderNodeValToRGB")
    elems = ramp.color_ramp.elements
    elems[0].position = 0.0
    elems[0].color = (0.08, 0.08, 0.10, 1.0)
    elems[1].position = 0.45
    elems[1].color = (0.34, 0.37, 0.44, 1.0)
    elems.new(0.62).color = (0.95, 0.90, 0.84, 1.0)
    elems.new(0.84).color = (1.65, 1.62, 1.58, 1.0)
    elems.new(0.96).color = (0.75, 0.82, 0.95, 1.0)
    tree.links.new(sep.outputs["Z"], ramp.inputs["Fac"])

    env_bg = tree.nodes.new("ShaderNodeBackground")
    env_bg.inputs["Strength"].default_value = 1.25
    tree.links.new(ramp.outputs["Color"], env_bg.inputs["Color"])

    cam_bg = tree.nodes.new("ShaderNodeBackground")
    cam_bg.inputs["Color"].default_value = (0.14, 0.15, 0.19, 1.0)
    cam_bg.inputs["Strength"].default_value = 1.0

    lp = tree.nodes.new("ShaderNodeLightPath")
    mix = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    tree.links.new(env_bg.outputs["Background"], mix.inputs[1])
    tree.links.new(cam_bg.outputs["Background"], mix.inputs[2])

    out = tree.nodes.new("ShaderNodeOutputWorld")
    tree.links.new(mix.outputs["Shader"], out.inputs["Surface"])


def _setup_bloom(scene):
    tree = bpy.data.node_groups.new("bloom", "CompositorNodeTree")
    tree.interface.new_socket(
        name="Image", in_out="OUTPUT", socket_type="NodeSocketColor"
    )
    rl = tree.nodes.new("CompositorNodeRLayers")
    glare = tree.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Threshold"].default_value = 1.15
    glare.inputs["Strength"].default_value = 0.35
    glare.inputs["Size"].default_value = 0.65
    out = tree.nodes.new("NodeGroupOutput")
    tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], out.inputs["Image"])
    scene.compositing_node_group = tree


def render(model, out, has_emissive=False):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 850
    scene.view_settings.view_transform = "AgX"
    _setup_studio_world(scene)
    if has_emissive:
        _setup_bloom(scene)

    corners = [Vector(c) for c in model.bound_box]
    low = Vector([min(c[i] for c in corners) for i in range(3)])
    high = Vector([max(c[i] for c in corners) for i in range(3)])
    middle = (low + high) / 2
    span = (high - low).length

    bpy.ops.mesh.primitive_plane_add(size=span * 14, location=(0, 0, low.z - 0.002))
    ground = _new_material("ground")
    shader = ground.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0.10, 0.10, 0.12, 1)
    shader.inputs["Roughness"].default_value = 0.85
    bpy.context.object.data.materials.append(ground)

    for energy, rotation, colour in (
        (3.4, (45, 0, 38), (1.0, 0.93, 0.84)),
        (1.4, (60, 0, -120), (0.72, 0.82, 1.0)),
        (1.6, (58, 0, 155), (1.0, 0.94, 0.90)),
    ):
        light = bpy.data.lights.new("sun", "SUN")
        light.energy = energy
        light.color = colour
        sun = bpy.data.objects.new("sun", light)
        sun.rotation_euler = [math.radians(a) for a in rotation]
        scene.collection.objects.link(sun)

    camera = bpy.data.cameras.new("camera")
    camera.lens = 75
    wide = camera.sensor_width / 2 / camera.lens
    tall = wide * scene.render.resolution_y / scene.render.resolution_x
    eye = bpy.data.objects.new("camera", camera)
    scene.collection.objects.link(eye)
    scene.camera = eye
    for label, direction in (
        ("hero", (0.85, -1.0, 0.42)),
        ("rear", (-0.65, 1.0, 0.35)),
        ("side", (-1.0, 0.0, 0.05)),
    ):
        heading = Vector(direction).normalized()
        aim = (-heading).to_track_quat("-Z", "Y")
        right, up = aim @ Vector((1, 0, 0)), aim @ Vector((0, 1, 0))
        distance = max(
            (c - middle).dot(heading)
            + max(abs((c - middle).dot(right)) / wide, abs((c - middle).dot(up)) / tall)
            for c in corners
        )
        eye.location = middle + heading * distance
        eye.rotation_euler = aim.to_euler()
        scene.render.filepath = str(out / f"render_{label}.png")
        bpy.ops.render.render(write_still=True)
