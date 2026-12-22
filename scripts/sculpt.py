"""Sculpt organic parts from signed-distance shapes, in view pixels, and paint them with the photos.

Axes: x = pixels right of centre in front.png, f = pixels toward the front, z = pixels above the base row.
"""
import math
import bpy, numpy as np, openvdb
import kit


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


class Clay:
    """A dense distance field; each shape only touches the box it needs."""

    def __init__(self, lo, hi, step=3.0):
        self.lo, self.step = np.array(lo, float), step
        self.n = np.ceil((np.array(hi, float) - self.lo) / step).astype(int) + 1
        self.d = np.full(self.n, 60.0, np.float32)

    def _box(self, lo, hi, pad):
        a = np.clip(np.floor((np.array(lo) - pad - self.lo) / self.step).astype(int), 0, self.n)
        b = np.clip(np.ceil((np.array(hi) + pad - self.lo) / self.step).astype(int) + 1, 0, self.n)
        s = tuple(slice(i, j) for i, j in zip(a, b))
        axes = [(np.arange(i, j) * self.step + o).astype(np.float32) for i, j, o in zip(a, b, self.lo)]
        return s, np.meshgrid(*axes, indexing="ij")

    def _put(self, lo, hi, k, fn, op="add"):
        s, (x, f, z) = self._box(lo, hi, k + 4 * self.step)
        if x.size == 0:
            return self
        new = fn(x, f, z)
        self.d[s] = smin(self.d[s], new, k) if op == "add" else smax(self.d[s], -new, k)
        return self

    def ball(self, c, r, k=8, rot=None, op="add"):
        """Ellipsoid; rot = (about x, about f, about z) degrees."""
        c, r = np.array(c, float), np.array(r if np.ndim(r) else (r,) * 3, float)
        R = _rot(rot)
        reach = np.abs(R) @ r

        def fn(x, f, z):
            p = [x - c[0], f - c[1], z - c[2]]
            q = [sum(R[j, i] * p[j] for j in range(3)) for i in range(3)]
            a = np.sqrt(sum((q[i] / r[i]) ** 2 for i in range(3)))
            b = np.sqrt(sum((q[i] / r[i] ** 2) ** 2 for i in range(3))) + 1e-9
            return a * (a - 1) / b

        return self._put(c - reach, c + reach, k, fn, op)

    def tube(self, points, radii, k=8, op="add"):
        """Tapered rounded limb or lock through points."""
        pts = [np.array(p, float) for p in points]
        for a, b, ra, rb in zip(pts, pts[1:], radii, radii[1:]):
            m = max(ra, rb)
            ab, L = b - a, float(((b - a) ** 2).sum()) + 1e-9

            def fn(x, f, z, a=a, ab=ab, L=L, ra=ra, rb=rb):
                t = np.clip(((x - a[0]) * ab[0] + (f - a[1]) * ab[1] + (z - a[2]) * ab[2]) / L, 0, 1)
                return np.sqrt((x - a[0] - t * ab[0]) ** 2 + (f - a[1] - t * ab[1]) ** 2 + (z - a[2] - t * ab[2]) ** 2) - (ra + (rb - ra) * t)

            self._put(np.minimum(a, b) - m, np.maximum(a, b) + m, k, fn, op)
        return self

    def loft(self, rows, k=8, power=2.2, folds=None, op="add"):
        """Upright body from rows (z, half width, front f, back f, centre x); folds(theta, z) offsets the skin."""
        rows = np.array(sorted(rows), float)
        zs = rows[:, 0]
        w = rows[:, 1].max()
        lo = (rows[:, 4].min() - w, rows[:, 3].min(), zs[0])
        hi = (rows[:, 4].max() + w, rows[:, 2].max(), zs[-1])

        def fn(x, f, z):
            g = lambda i: np.interp(z, zs, rows[:, i]).astype(np.float32)
            hw, fr, bk, cx = np.maximum(g(1), 1), g(2), g(3), g(4)
            hd, cf = np.maximum((fr - bk) / 2, 1), (fr + bk) / 2
            px, pf = x - cx, f - cf
            q = ((np.abs(px) / hw) ** power + (np.abs(pf) / hd) ** power) ** (1 / power)
            rad = np.sqrt(px**2 + pf**2)
            d = np.where(q > 0.05, rad * (1 - 1 / np.maximum(q, 0.05)), -np.minimum(hw, hd))
            if folds:
                d = d - folds(np.arctan2(px, pf), z)
            return np.maximum(d * 0.85, np.maximum(zs[0] - z, z - zs[-1]))

        return self._put(lo, hi, k, fn, op)

    def grid(self):
        """Coordinates of every cell, for custom cuts: clay.d = np.maximum(clay.d, plane)."""
        return np.meshgrid(*[np.arange(n) * self.step + o for n, o in zip(self.n, self.lo)], indexing="ij")

    def ripple(self, fn):
        """Displace the skin by fn(x, f, z) pixels."""
        s, g = self._box(self.lo, self.lo + self.n * self.step, 0)
        self.d -= fn(*g).astype(np.float32)
        return self

    def mesh(self, name, sheet, material, triangles=None, smooth=2):
        band = 4 * self.step
        grid = openvdb.FloatGrid(background=band)
        grid.copyFromArray(np.clip(self.d, -band, band))
        p, _, q = grid.convertToPolygons(isovalue=0.0, adaptivity=0.0)
        p = p * self.step + self.lo
        s = sheet.scale
        v = np.stack([p[:, 0] * s, -p[:, 1] * s, p[:, 2] * s], 1)
        me = bpy.data.meshes.new(name)
        me.from_pydata(v.tolist(), [], q.tolist())
        me.materials.append(material)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        # Outward normals: signed volume must be positive.
        a, b, c = v[q[:, 0]], v[q[:, 1]], v[q[:, 2]]
        if float((a * np.cross(b, c)).sum()) < 0:
            me.flip_normals()
        if smooth:
            m = ob.modifiers.new("smooth", "SMOOTH"); m.factor, m.iterations = 0.5, smooth
        total = len(q) * 2
        if triangles and total > triangles:
            m = ob.modifiers.new("dec", "DECIMATE"); m.ratio = triangles / total
        print(f"CLAY {name}: {total} -> {min(total, triangles or total)} triangles")
        return ob


def _rot(rot):
    if rot is None:
        return np.eye(3)
    a, b, c = (math.radians(v) for v in rot)
    X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Z @ Y @ X


def photo(name, folder, sheet, placement, views, roughness, suffix="fill", tint=1.0, sharp=5, side=1.0, side_from=None, overlay=None, relief=0.0, weave=0.0):
    """Material that projects the cut photos along their own axes and blends them by surface direction.

    placement: view -> (centre column, 1 or -1 for the image direction, top row, bottom row of the figure).
    views: view -> sign of the surface normal it paints; 0 paints both sides (sleeves).
    side: weight of the profile photos. side_from: (x0, x1) pixels from the centre where they fade in.
    overlay(tree, colour, position) may return a new colour, e.g. for a trim band."""
    m = kit._new_material(name); t = m.node_tree; bsdf = t.nodes["Principled BSDF"]
    S = sheet.scale; tall = sheet.length_px
    geo = t.nodes.new("ShaderNodeNewGeometry")
    p = t.nodes.new("ShaderNodeSeparateXYZ"); t.links.new(geo.outputs["Position"], p.inputs[0])
    n = t.nodes.new("ShaderNodeSeparateXYZ"); t.links.new(geo.outputs["Normal"], n.inputs[0])
    M = lambda op, a, b=None, clamp=False: kit._math(t, op, a, b, clamp)
    total, colour = None, None
    for v, axis_sign in views.items():
        size = bpy.data.images.load(str(folder / f"{v}_{suffix}.png"), check_existing=True).size[0]
        cx, d, top, bot = placement[v]
        front = v in ("front", "back")
        axis = p.outputs["X"] if front else M("MULTIPLY", p.outputs["Y"], -1.0)
        u = M("DIVIDE", M("ADD", M("MULTIPLY", axis, d / S), cx + .5), float(size))
        w = M("SUBTRACT", 1.0, M("DIVIDE", M("SUBTRACT", bot + .5, M("MULTIPLY", p.outputs["Z"], (bot - top) / tall / S)), float(size)))
        c = t.nodes.new("ShaderNodeCombineXYZ"); t.links.new(u, c.inputs[0]); t.links.new(w, c.inputs[1])
        im = t.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(str(folder / f"{v}_{suffix}.png"), check_existing=True)
        im.extension = "EXTEND"; im.interpolation = "Cubic"; t.links.new(c.outputs[0], im.inputs[0])
        nn = n.outputs["Y"] if front else n.outputs["X"]
        f = M("ABSOLUTE", nn) if axis_sign == 0 else M("MAXIMUM", M("MULTIPLY", nn, float(axis_sign)), 0.0)
        f = M("ADD", M("MULTIPLY", M("POWER", f, float(sharp)), 1.0 if front else side), 1e-4)
        if side_from and not front:
            f = M("MULTIPLY", f, kit._map_range(t, M("ABSOLUTE", p.outputs["X"]), side_from[0] * S, side_from[1] * S, 0.0, 1.0))
        vm = t.nodes.new("ShaderNodeVectorMath"); vm.operation = "SCALE"
        t.links.new(im.outputs["Color"], vm.inputs[0]); t.links.new(f, vm.inputs["Scale"])
        if colour is None: colour, total = vm.outputs[0], f
        else:
            a = t.nodes.new("ShaderNodeVectorMath"); t.links.new(colour, a.inputs[0]); t.links.new(vm.outputs[0], a.inputs[1])
            colour, total = a.outputs[0], M("ADD", total, f)
    dv = t.nodes.new("ShaderNodeVectorMath"); dv.operation = "SCALE"
    t.links.new(colour, dv.inputs[0]); t.links.new(M("DIVIDE", tint, total), dv.inputs["Scale"])
    base = dv.outputs[0]
    if overlay:
        base = overlay(t, base, p.outputs)
    t.links.new(base, bsdf.inputs["Base Color"])
    if relief or weave:  # wrinkles, pores and cloth grain become real relief: brighter is higher, in pixels
        grey = t.nodes.new("ShaderNodeRGBToBW"); t.links.new(base, grey.inputs[0])
        height = M("MULTIPLY", M("POWER", grey.outputs[0], 0.45), relief)
        if weave:
            noise = t.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 0.45 / S; noise.inputs["Detail"].default_value = 3
            t.links.new(geo.outputs["Position"], noise.inputs["Vector"])
            height = M("ADD", height, M("MULTIPLY", noise.outputs[0], weave))
        bump = t.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 1; bump.inputs["Distance"].default_value = S
        t.links.new(height, bump.inputs["Height"]); t.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = roughness; bsdf.inputs["Metallic"].default_value = 0
    return m
