"""Worked example of a sculpted character. Coordinates belong to this one sheet.

uv run scripts/cut.py examples/wizard
uv run examples/wizard/photos.py
blender -b --factory-startup --python examples/wizard/wizard.py -- examples/wizard
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import bpy
import numpy as np
import kit
import sculpt
from sculpt import Clay

out = kit.folder()
kit.reset()
sheet = kit.Sheet(length=1.8, length_px=941, middle_u=500, base_v=985)
S = sheet.scale
V = lambda v: 985 - v
sin, cos = np.sin, np.cos

# ---------- colour: the four photos projected along their own axes ----------
VIEWS = {  # centre column, direction of the horizontal axis, top row, bottom row
    "front": (512, 1, 44, 985), "back": (513, -1, 35, 980),
    "right": (500, 1, 46, 987), "left": (508, -1, 40, 980)}


def hem_trim(t, base, pos):
    """Embroidered band wrapped around the hem."""
    M = lambda op, a, b=None: kit._math(t, op, a, b)
    X, Y, Z = pos["X"], pos["Y"], pos["Z"]
    hem = M("ADD", V(939) * S, M("MULTIPLY", M("MULTIPLY", X, X), 24 / 157**2 / S))
    q = M("DIVIDE", M("SUBTRACT", M("SUBTRACT", Z, hem), 13 * S), 31 * S)
    c = t.nodes.new("ShaderNodeCombineXYZ")
    t.links.new(M("MULTIPLY", M("ARCTAN2", X, M("MULTIPLY", Y, -1.0)), 34 / (2 * math.pi)), c.inputs[0]); t.links.new(q, c.inputs[1])
    im = t.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(str(out / "cut" / "strip.png"))
    t.links.new(c.outputs[0], im.inputs[0])
    inside = M("MULTIPLY", M("GREATER_THAN", q, 0.0), M("LESS_THAN", q, 1.0))
    return kit._mix_rgb(t, "MIX", inside, base, im.outputs["Color"])


def photo(name, views, rough, suffix="fill", **more):
    return sculpt.photo(name, out / "cut", sheet, VIEWS, views, rough, suffix, **more)


ALL = {"front": -1, "back": 1, "right": -1, "left": 1}
cloth = photo("cloth", ALL, .88, "robe", overlay=hem_trim)
cape_m = photo("cape", ALL, .88)
sleeve_r = photo("sleeve_r", {"front": -1, "back": 1, "right": 0}, .88, "sleeve")
sleeve_l = photo("sleeve_l", {"front": -1, "back": 1, "left": 0}, .88, "sleeve")
skin = photo("skin", ALL, .5, tint=1.12, sharp=4, side=.25, side_from=(24, 40))
hair_m = photo("hair", ALL, .62, "hair", tint=1.1)
beard_m = photo("beard", ALL, .62, "hair", tint=1.12, sharp=3)
hat_m = photo("hat", ALL, .85)
boot_m = photo("boot", ALL, .4)
felt = kit._surface("felt", (40, 45, 69), roughness=.9, metallic=0, wear=.12, grime=.3, micro_contrast=.16)
brass = kit.metal("brass", (150, 118, 62), roughness=.32, wear=.5, grime=.4)

parts = []
def done(clay, name, mat, tris): parts.append(clay.mesh(name, sheet, mat, tris))


# ---------- robe ----------
c = Clay((-175, -145, V(950)), (175, 135, V(280)), 2.5)
def folds(th, z):
    g = np.clip((V(525) - z) / 400, 0, 1)
    return g * (5 * sin(th * 9 + .6) + 2.5 * sin(th * 17 + 1.7 * sin(z / 90)))
def rows(*r): return [(V(v), hw, f, b, cx) for v, hw, f, b, cx in r]
c.loft(rows((285, 60, 30, -45, 1), (350, 95, 66, -75, 1), (420, 101, 84, -85, 1), (480, 93, 88, -73, 1), (520, 93, 88, -73, 1),
            (560, 102, 91, -88, 1), (650, 126, 98, -102, 1), (750, 138, 105, -113, 1), (850, 151, 113, -125, 1), (945, 157, 119, -131, 1)), folds=folds)
x, f, z = c.grid()
c.d = np.maximum(c.d, (V(939) + 24 * (x / 157) ** 2 - z).astype(np.float32))
belt = np.clip(1 - np.maximum(np.abs(z - V(501)) - 18, 0) / 3, 0, 1); c.d -= (4 * belt).astype(np.float32)
c.d += (7 * np.exp(-(x / 2.6) ** 2) * (f > 20) * np.clip((V(528) - z) / 30, 0, 1)).astype(np.float32)
done(c, "robe", cloth, 16000)

# ---------- sleeves and hands ----------
for s, mat in ((-1, sleeve_r), (1, sleeve_l)):
    lo, hi = sorted((s * 215 + 1, s * 60 + 1))
    c = Clay((lo, -90, V(640)), (hi, 75, V(315)), 2.2)
    prof = ((320, 26, 8, -62, 96), (360, 31, 14, -72, 110), (420, 33, 22, -75, 127), (500, 40, 36, -69, 137), (550, 42, 47, -65, 146), (640, 50, 62, -60, 153))
    c.loft([(V(v), hw, fr, bk, s * cx + 1) for v, hw, fr, bk, cx in prof], folds=lambda th, z: 2.2 * sin(th * 5 + z / 30) * np.clip((V(400) - z) / 100, 0, 1))
    x, f, z = c.grid()
    c.d = np.maximum(c.d, (V(613) + .28 * f - z).astype(np.float32))
    c.loft([(V(v), hw - 5, fr - 5, bk + 5, s * cx + 1) for v, hw, fr, bk, cx in ((570, 44, 50, -64, 148), (660, 51, 64, -59, 154))], k=3, op="sub")
    done(c, "sleeve", mat, 6000)

    h = Clay((s * 125 - 45, -15, V(668)), (s * 125 + 45, 75, V(560)), 1.2)
    X = lambda q: s * q + 1
    h.tube([(X(133), 20, V(570)), (X(131), 30, V(606))], [15, 16], 6)
    h.ball((X(130), 33, V(618)), (15, 21, 20), 8)
    for i, (ff, vv) in enumerate(((52, 622), (42, 627), (31, 629), (20, 628))):
        h.tube([(X(139), ff - 2, V(vv - 6)), (X(137), ff + 1, V(vv + 13)), (X(124), ff + 1, V(vv + 24)), (X(113), ff - 1, V(vv + 15))], [7.2, 6.8, 6.4, 5.5], 2.2)
    h.tube([(X(121), 47, V(606)), (X(112), 56, V(622)), (X(110), 56, V(640))], [8, 7, 5.5], 4)
    done(h, "hand", skin, 4500)

# ---------- cape ----------
c = Clay((-200, -135, V(440)), (200, 105, V(262)), 2.2)
def cape_folds(th, z):
    g = np.clip((V(300) - z) / 120, 0, 1.1)
    return g * (5.5 * sin(th * 8 + 1.1) + 2 * sin(th * 15))
c.loft(rows((266, 46, 20, -46, 1), (280, 88, 34, -60, 1), (292, 112, 42, -72, 1), (310, 128, 50, -86, 1), (350, 152, 64, -100, 1), (400, 178, 80, -112, 1), (438, 190, 88, -119, 1)), folds=cape_folds, power=2.05)
x, f, z = c.grid()
c.d = np.maximum(c.d, (V(430) + 30 * (np.abs(x) / 180) ** 2.2 - z).astype(np.float32))
gap = np.maximum(np.abs(x - 2) - (52 + np.clip((V(350) - z) * .08, 0, 8)), np.maximum(20 - f, z - V(330)))
c.d = np.maximum(c.d, -gap.astype(np.float32))
c.loft([(V(v), hw, fr, bk, 1) for v, hw, fr, bk in ((396, 166, 70, -101), (450, 184, 83, -112))], k=3, folds=cape_folds, power=2.05, op="sub")
done(c, "cape", cape_m, 11000)

# ---------- head ----------
c = Clay((-62, -62, V(275)), (62, 92, V(120)), 1.1)
c.ball((0, 6, V(198)), (47, 60, 72), 0)
c.ball((0, 28, V(225)), (40, 40, 40), 14)
for s in (-1, 1):
    c.ball((s * 30, 44, V(212)), (15, 15, 11), 12)
    c.tube([(s * 9, 65, V(183)), (s * 22, 64, V(179)), (s * 36, 51, V(184))], [5, 6, 4], 7)
    c.ball((s * 21, 71, V(193)), (13, 12, 8), 7, op="sub")
    c.ball((s * 21, 50.5, V(193)), 11, 1)
    c.tube([(s * 9, 59, V(193)), (s * 21, 62.5, V(187.5)), (s * 33, 53, V(193))], [2, 2.4, 2], 2.5)
    c.tube([(s * 9, 59, V(194)), (s * 21, 61, V(199)), (s * 33, 53, V(194))], [2, 2.4, 2], 3)
    c.ball((s * 8.5, 70, V(216)), (6, 8, 5), 4)
    c.tube([(s * 14, 62, V(214)), (s * 25, 54, V(228))], [4, 4], 8)
c.tube([(0, 64, V(184)), (0, 70, V(198)), (0, 76, V(211))], [5.5, 6, 7.5], 6)
c.ball((0, 66, V(242)), (13, 7, 3.6), 3)
done(c, "head", skin, 12000)


# ---------- beard and hair ----------
def strands(p, z, a=1.0):
    return a * (1.7 * sin(p * .42 + 1.6 * sin(z * .055) + .5) + 1.1 * sin(p * .95 + 1.9 * sin(z * .08 + 1)) + .6 * sin(p * 1.9 + 1.4 * sin(z * .12)))

rng = np.random.default_rng(4)
c = Clay((-70, -5, V(415)), (72, 118, V(215)), 1.3)
c.loft(rows((222, 46, 40, 5, 1), (238, 50, 60, 5, 1), (255, 52, 72, 10, 1), (280, 53, 80, 15, 1), (310, 53, 88, 25, 1), (345, 48, 95, 35, 2), (375, 34, 97, 55, 3), (392, 14, 98, 75, 3)), k=6)
for s in (-1, 1):
    c.tube([(s * 2, 74, V(228)), (s * 14, 73, V(232)), (s * 25, 66, V(243)), (s * 31, 62, V(262))], [5, 7, 7, 4], 5)
    c.tube([(s * 45, 14, V(200)), (s * 47, 26, V(225)), (s * 46, 42, V(255))], [7, 9, 12], 8)
for i in range(22):
    q = rng.uniform(-1, 1); x0 = q * 44 + 2; ln = 402 - 34 * abs(q) ** 1.5 + rng.uniform(-12, 8); fr = 92 - 26 * q * q + rng.uniform(-4, 3)
    ph = rng.uniform(0, 6)
    pts = [(x0 * (1 - .25 * t) + 4 * math.sin(ph + 5 * t), fr - 12 + 14 * t + 2 * math.cos(ph + 4 * t), V(300 + (ln - 300) * t)) for t in np.linspace(0, 1, 7)]
    c.tube(pts, [7, 8, 8, 7, 5.5, 3.6, 1.2], 4)
c.ball((1, 78, V(241.5)), (12, 14, 3), 3, op="sub")
c.ripple(lambda x, f, z: strands(np.arctan2(x, np.maximum(f - 12, 1)) * 62, z) * np.clip((V(226) - z) / 20, 0, 1))
done(c, "beard", beard_m, 16000)

c = Clay((-125, -135, V(365)), (125, 65, V(165)), 1.6)
c.loft(rows((168, 52, 6, -58, 1), (200, 62, 14, -66, 1), (235, 71, 18, -76, 1), (262, 80, 16, -86, 1), (285, 84, 4, -90, 1), (300, 70, -30, -92, 1)), k=8)
for i in range(46):
    a = rng.uniform(-1, 1) * 2.35            # 0 = straight back
    x0, f0 = 74 * math.sin(a), -22 - 60 * math.cos(a)
    end = 338 + rng.uniform(-22, 12) - (12 if abs(a) > 1.6 else 0); ph = rng.uniform(0, 6); w = rng.uniform(3, 7)
    pts, rad = [], []
    for t in np.linspace(0, 1, 9):
        v = 196 + (end - 196) * t; g = t ** .8
        pts.append((x0 * (1 + .36 * g) + w * math.sin(ph + 7 * t) * g, f0 * (1 + (.30 if f0 < 0 else .9) * g) + (20 * g if abs(a) > 1.5 else 0) + 3 * math.cos(ph + 6 * t), V(v)))
        rad.append(8.5 * (1 - t ** 2.2) + 1.1)
    c.tube(pts, rad, 3.5)
c.ball((0, 58, V(205)), (43, 46, 62), 6, op="sub")
c.ripple(lambda x, f, z: strands(np.arctan2(x, -(f + 20)) * 75, z, .8))
x, f, z = c.grid()
c.d = np.maximum(c.d, (z - (V(193) + (f - 5) * .30)).astype(np.float32))
done(c, "hair", hair_m, 22000)

# ---------- hat ----------
axis = kit.Vector((0, .287, .958)).normalized()
mid = (0, -5 * S, V(190) * S)
prof = [(-3, 44), (-3, 60), (-5, 90), (-6, 110), (-5, 116), (-2, 118.5), (1.5, 117), (2, 108), (2, 90), (4, 74), (9, 62), (16, 54), (16, 44), (-3, 44)]
brim = kit.lathe("brim", [(h * S, r * S) for h, r in prof], felt, mid, axis, 128)
for v in brim.data.vertices:  # sides droop, edge waves a little
    px, pf = v.co.x / S, -v.co.y / S; r2 = (px / 115) ** 2
    v.co.z += S * (-7 * r2 + 2 * r2 * math.sin(pf / 22 + (1 if px > 0 else 2.4)))
parts.append(brim)
c = Clay((-65, -128, V(192)), (75, 82, V(36)), 1.6)
c.loft(rows((196, 50, 60, -50, 0), (165, 53, 66, -53, 0), (150, 52, 60, -53, 2), (125, 44, 46, -52, 2), (100, 37, 25, -57, 3), (80, 28, 6, -66, 4), (62, 18, -14, -78, 14), (52, 11, -34, -84, 20)), k=0, power=2)
c.tube([(12, -44, V(74)), (20, -62, V(58)), (32, -84, V(56)), (45, -101, V(62)), (57, -116, V(68))], [20, 12.5, 9, 6, 2.2], 10)
x, f, z = c.grid()
h = z - (V(156) + (f - 5) * .30)
c.d -= (2.6 * np.clip(1 - np.maximum(np.abs(h) - 10.5, 0) / 2, 0, 1)).astype(np.float32)
c.d -= (np.clip((z - V(125)) / 40, 0, 1) * 2.2 * sin(z / 7 + f / 16 + x / 25)).astype(np.float32)
c.d = np.maximum(c.d, ((V(188) + (f - 5) * .30) - z).astype(np.float32))
done(c, "crown", hat_m, 9000)

# ---------- buckles, boots ----------
def ring(name, c0, r, w, tiltdeg):
    bpy.ops.mesh.primitive_torus_add(major_radius=r * S, minor_radius=w * S, major_segments=40, minor_segments=10,
        location=(c0[0] * S, -c0[1] * S, c0[2] * S), rotation=(math.radians(90 + tiltdeg), 0, 0))
    o = bpy.context.object; o.name = name; o.data.materials.append(brass); parts.append(o)
ring("buckle", (1, 93, V(502)), 20, 2.6, 0)
ring("hat_buckle", (-1, 57, V(137)), 15, 2.2, -36)
for s, back in ((-1, 0), (1, -4)):
    c = Clay((s * 82 - 45, -80, 0), (s * 82 + 45, 95, 75), 1.8)
    q = s * 82
    c.ball((q, 44 + back, 19), (28, 36, 21), 0); c.ball((q - s * 3, -28 + back, 22), (23, 32, 24), 16); c.ball((q, 8 + back, 24), (22, 45, 22), 14)
    c.tube([(q - s * 5, -22 + back, 25), (q - s * 6, -22 + back, 75)], [24, 25], 10)
    x, f, z = c.grid()
    c.d -= (2.2 * (z < 9)).astype(np.float32); c.d = np.maximum(c.d, (1.0 - z).astype(np.float32))
    done(c, "boot", boot_m, 3000)

model = kit.join("wizard", sculpted=True)
bpy.ops.object.select_all(action="DESELECT")
model.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
kit.finish(model, out, size=4096, samples=16)
