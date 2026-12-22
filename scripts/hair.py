"""Grow separate hair strands over a Clay shape. Colour comes from the photos and is stored on the strands."""
import bpy
import numpy as np


def _sampler(volume, lo, step):
    top = np.array(volume.shape[:3]) - 1.001

    def at(p):
        g = np.clip((p - lo) / step, 0, top)
        i = g.astype(int)
        t = g - i
        out = 0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = np.abs(1 - dx - t[:, 0]) * np.abs(1 - dy - t[:, 1]) * np.abs(1 - dz - t[:, 2])
                    c = volume[i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz]
                    out = out + (w[:, None] * c if c.ndim == 2 else w * c)
        return out

    return at


class Photos:
    """Looks up the photo colour for points in clay pixels."""

    def __init__(self, folder, suffix, placement, tall):
        self.tall = tall
        self.im, self.place = {}, placement
        for v in placement:
            image = bpy.data.images.load(str(folder / f"{v}_{suffix}.png"), check_existing=True)
            w, h = image.size
            a = np.empty(w * h * 4, np.float32)
            image.pixels.foreach_get(a)
            self.im[v] = a.reshape(h, w, 4)[::-1, :, :3]

    def at(self, p, n):
        tall = self.tall
        total = np.zeros((len(p), 1))
        colour = np.zeros((len(p), 3))
        for v, sign in (("front", 1), ("back", -1), ("right", -1), ("left", 1)):
            cx, d, top, bottom = self.place[v]
            fb = v in ("front", "back")
            u = cx + d * p[:, 0 if fb else 1]
            row = bottom - p[:, 2] * (bottom - top) / tall
            im = self.im[v]
            i = np.clip(row.astype(int), 0, im.shape[0] - 1)
            j = np.clip(u.astype(int), 0, im.shape[1] - 1)
            w = np.maximum(sign * n[:, 1 if fb else 0], 0)[:, None] ** 3 + 1e-4
            colour += im[i, j] * w
            total += w
        return colour / total


def grow(clay, name, sheet, photos, count, length, roots, seed=1, steps=11, width=0.2, spread=0.5, lift=(0, 3), wave=1.6,
         clump=0.5, gravity=1.0, tint=1.0, roughness=0.42, comb=None, keep=None):
    """count strands of length (min, max) pixels.

    roots(x, f, z) -> bool mask of allowed root points. lift: height range above the clay.
    comb(p) -> extra direction vectors, e.g. to part the hair. clump: 0 loose, 1 tight locks.
    keep(p) -> bool per point; strands with a rejected point are dropped.
    """
    rng = np.random.default_rng(seed)
    field = _sampler(clay.d, clay.lo, clay.step)
    slope = _sampler(np.stack(np.gradient(clay.d, clay.step), -1).astype(np.float32), clay.lo, clay.step)

    def normal(p):
        n = slope(p)
        return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-6)

    shell = np.argwhere(np.abs(clay.d) < clay.step * 0.8) * clay.step + clay.lo
    shell = shell[roots(shell[:, 0], shell[:, 1], shell[:, 2])]
    root = shell[rng.integers(0, len(shell), count)] + rng.normal(0, spread, (count, 3))
    guides = root[rng.integers(0, count, max(8, count // 45))]
    lock = np.argmin(((root[:, None] - guides[None]) ** 2).sum(-1), 1) if count < 20000 else rng.integers(0, len(guides), count)
    phase, speed = rng.uniform(0, 6.28, len(guides)), rng.uniform(0.6, 1.3, len(guides))
    own = rng.uniform(0, 6.28, count)
    high = rng.uniform(*lift, count) ** 1.0
    total = rng.uniform(*length, count)
    ds = (total / steps)[:, None]
    p = root.copy()
    path, normals = [], []
    for k in range(steps + 1):
        n = normal(p)
        # Settle at this strand's own height; past the end of the clay it simply hangs.
        d = field(p)
        near = np.clip(1 - np.abs(d - high) / 25, 0, 1)
        p = p - n * ((d - high) * 0.7 * near)[:, None]
        path.append(p.copy())
        normals.append(n)
        aim = np.tile([0.0, 0.0, -gravity], (count, 1))
        if comb is not None:
            aim = aim + comb(p)
        aim -= n * np.minimum((aim * n).sum(1), 0.0)[:, None]
        side = np.cross(n, aim)
        side /= np.linalg.norm(side, axis=1, keepdims=True) + 1e-6
        t = k / steps
        # One smooth flow for the whole head, so neighbours run side by side instead of crossing.
        a, z = p[:, 0] + 0.6 * p[:, 1], p[:, 2]
        swing = wave * (0.13 * np.sin(a * 0.06 + z * 0.10) + 0.09 * np.sin(a * 0.15 - z * 0.06 + 1.3)
                        + 0.05 * np.sin(phase[lock] + speed[lock] * z * 0.12) + 0.03 * np.sin(own + t * 11))
        aim = aim / (np.linalg.norm(aim, axis=1, keepdims=True) + 1e-6) + side * swing[:, None]
        if clump and k > 1:
            centre = np.zeros((len(guides), 3))
            np.add.at(centre, lock, p)
            centre /= np.maximum(np.bincount(lock, minlength=len(guides)), 1)[:, None]
            pull = centre[lock] - p
            pull -= n * (pull * n).sum(1)[:, None]
            far = np.linalg.norm(pull, axis=1, keepdims=True)
            aim += np.where(far < 18, pull * clump * 0.05 * t, 0)
        p = p + aim * ds
    path, normals = np.stack(path, 1), np.stack(normals, 1)
    if keep is not None:
        ok = keep(path.reshape(-1, 3)).reshape(count, -1).all(1)
        path, normals, count = path[ok], normals[ok], int(ok.sum())
    along = np.gradient(path, axis=1)
    across = np.cross(normals, along)
    across /= np.linalg.norm(across, axis=2, keepdims=True) + 1e-6
    w = (width * rng.uniform(0.6, 1.3, count))[:, None, None] * (1 - np.linspace(0, 1, steps + 1) ** 2.5 * 0.85)[None, :, None]
    ring = np.stack([path - across * w, path + across * w], 2)
    flat = path.reshape(-1, 3)
    colour = photos.at(flat, normals.reshape(-1, 3)).reshape(count, steps + 1, 3)
    kernel = np.array([1, 2, 3, 2, 1]) / 9
    colour = np.apply_along_axis(lambda c: np.convolve(np.pad(c, 2, mode="edge"), kernel, "valid"), 1, colour)
    colour = colour * tint * np.clip(rng.normal(1, 0.17, (count, 1, 1)), .55, 1.5) * np.linspace(0.72, 1.06, steps + 1)[None, :, None]
    s = sheet.scale
    v = ring.reshape(-1, 3)
    v = np.stack([v[:, 0] * s, -v[:, 1] * s, v[:, 2] * s], 1)
    base = (np.arange(count)[:, None] * (steps + 1) + np.arange(steps)[None]).ravel() * 2
    faces = np.concatenate([np.stack([base + a, base + a + 1, base + a + 3, base + a + 2], 1) for a in (0,)])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(v.tolist(), [], faces.tolist())
    layer = mesh.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    rgb = np.repeat(np.clip(colour, 0, 1).reshape(-1, 3), 2, 0)
    rgb = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    layer.data.foreach_set("color", np.concatenate([rgb, np.ones((len(rgb), 1))], 1).astype(np.float32).ravel())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    node = tree.nodes.new("ShaderNodeVertexColor")
    node.layer_name = "Color"
    shader = tree.nodes["Principled BSDF"]
    tree.links.new(node.outputs["Color"], shader.inputs["Base Color"])
    shader.inputs["Roughness"].default_value = roughness
    mesh.materials.append(material)
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    print(f"HAIR {name}: {count} strands, {len(faces) * 2} triangles")
    return item
