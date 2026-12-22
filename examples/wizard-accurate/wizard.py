"""Worked example of accurate mode: three photo sheets, real strands, baked relief. Numbers belong to these sheets.

uv run scripts/cut.py examples/wizard-accurate
uv run scripts/cut.py examples/wizard-accurate close.jpg cut-close
uv run examples/wizard-accurate/photos.py
blender -b --factory-startup --python examples/wizard-accurate/wizard.py -- examples/wizard-accurate
blender -b examples/wizard-accurate/parts.blend --python scripts/bake.py -- examples/wizard-accurate/export wizard
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import bpy
import numpy as np
import kit
import sculpt
import hair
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
    im = t.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(str(out / "p" / "strip.png"))
    t.links.new(c.outputs[0], im.inputs[0])
    inside = M("MULTIPLY", M("GREATER_THAN", q, 0.0), M("LESS_THAN", q, 1.0))
    return kit._mix_rgb(t, "MIX", inside, base, im.outputs["Color"])


K = 2.42  # the close-up sheet is this much larger than the body sheet
CLOSE = {"front": (514, K, 49, 49 + 941 * K), "back": (514, -K, 39, 39 + 941 * K),
         "right": (494, K, 51, 51 + 941 * K), "left": (528, -K, 52, 52 + 941 * K)}
FACE = {**CLOSE, "front": (1008, 17.94, -2142, 14740), "left": (528, -K, 41, 41 + 941 * K)}
P = out / "p"


def photo(name, views, rough, suffix, where=VIEWS, **more):
    return sculpt.photo(name, P, sheet, where, views, rough, suffix, **more)


ALL = {"front": -1, "back": 1, "right": -1, "left": 1}
cloth = photo("cloth", ALL, .9, "robe", overlay=hem_trim, relief=2.5, weave=.7)
cape_m = photo("cape", ALL, .9, "cape", CLOSE, relief=2.5, weave=.5)
sleeve_r = photo("sleeve_r", {"front": -1, "back": 1, "right": 0}, .9, "sleeve", relief=2.5, weave=.7)
sleeve_l = photo("sleeve_l", {"front": -1, "back": 1, "left": 0}, .9, "sleeve", relief=2.5, weave=.7)
skin = photo("skin", ALL, .5, "fill", tint=1.1, sharp=4, relief=3)
face = photo("face", ALL, .47, "face", FACE, sharp=4, side=.8, side_from=(4, 9), relief=4.5)
eye = photo("eye", {"front": 0}, .1, "face", FACE, tint=.85)
hair_m = photo("hair", ALL, .7, "hair", CLOSE, tint=.8, relief=4)
beard_m = photo("beard", ALL, .7, "hair", CLOSE, tint=.85, sharp=3, relief=4)
hat_m = photo("hat", ALL, .88, "hat", CLOSE, relief=2.5, weave=.4)
boot_m = photo("boot", ALL, .38, "fill", relief=1.5)
felt = kit._surface("felt", (40, 45, 69), roughness=.92, metallic=0, wear=.12, grime=.3, micro_contrast=.16)
brass = kit.metal("brass", (150, 118, 62), roughness=.32, wear=.5, grime=.4)
eye.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = .25
for m in (skin, face):
    q = m.node_tree.nodes["Principled BSDF"].inputs
    q["Subsurface Weight"].default_value = .18; q["Subsurface Radius"].default_value = (1, .35, .2); q["Subsurface Scale"].default_value = .004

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

# ---------- head: measured on the close-up sheet ----------
c = Clay((-60, -60, V(272)), (62, 90, V(122)), .8)
c.ball((0, 4, V(196)), (42, 57, 70), 0)
c.ball((0, 26, V(228)), (38, 38, 36), 14)
c.ball((0, 44, V(172)), (34, 22, 16), 12)                                   # forehead
E = 19.4
for s in (-1, 1):
    X = lambda q: s * q + .8
    c.tube([(X(8), 62, V(182)), (X(20), 61, V(178.5)), (X(33), 50, V(181))], [6, 6.5, 5], 8)       # brow ridge
    c.ball((X(24), 45, V(210)), (13.5, 13, 12), 12)                                                   # cheekbone
    c.ball((X(E), 66, V(192)), (12, 9, 8), 7, op="sub")                                             # socket
    c.ball((X(E), 45.5, V(192.8)), 13.2, 2.5)                                                       # both lids, wrapped round the eye
    c.tube([(X(9.5), 57, V(188)), (X(19), 59.5, V(185.4)), (X(30), 52.5, V(190))], [1.6, 2.4, 2.4], 3)  # hooded fold
    c.tube([(X(12), 57.5, V(199)), (X(20), 58, V(201.8)), (X(29), 51.5, V(198.5))], [1.6, 2.6, 2], 4)   # bag under the eye
    c.ball((X(18.4), 60, V(193.1)), (8.3, 14, 2.75), .8, op="sub")                                  # opening between the lids
    c.ball((X(9.2), 65.5, V(215)), (4.6, 7, 5), 3)                                                  # nostril wing
    c.tube([(X(14), 64, V(212)), (X(20), 60.5, V(223)), (X(26), 55, V(236))], [1.2, 1.5, 1.2], 4, op="sub")  # nose-to-mouth fold
c.tube([(.6, 62.5, V(185)), (.6, 66.5, V(198)), (.6, 71.5, V(211))], [5.5, 6, 8], 6)
c.ball((.6, 71, V(214)), (8, 9, 7), 4)
for s in (-1, 1): c.ball((s * 5.3 + .6, 70, V(221)), (2.6, 4.5, 2.6), 1.5, op="sub")
c.ball((.8, 55, V(229)), (24, 13, 11), 7)
c.tube([(-14, 59, V(238.4)), (.8, 65, V(239)), (15, 59, V(238.4))], [2, 3, 2], 3)
c.tube([(-17, 61, V(236.3)), (.8, 70, V(236)), (18, 61, V(236.3))], [.8, 1.1, .8], 1, op="sub")
c.ball((.8, 46, V(254)), (24, 19, 15), 9)
done(c, "head", face, 60000)
face_clay = c
for s in (-1, 1):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=11.6 * S, location=((s * E + .8) * S, -45.5 * S, V(192.8) * S))
    o = bpy.context.object; o.name = "eye"; o.data.materials.append(eye); parts.append(o)


# ---------- beard and hair ----------
def strands(p, z, a=1.0):
    return a * (1.7 * sin(p * .42 + 1.6 * sin(z * .055) + .5) + 1.1 * sin(p * .95 + 1.9 * sin(z * .08 + 1)) + .6 * sin(p * 1.9 + 1.4 * sin(z * .12)))

rng = np.random.default_rng(4)
PH = hair.Photos(P, "hair", CLOSE, 941)
under_brim = lambda p: p[:, 2] < V(194) + (p[:, 1] - 5) * .30
out_of = lambda p: np.stack([np.sign(p[:, 0] - .8) * np.clip(np.abs(p[:, 0] - .8) / 8, .25, 1.3), 0 * p[:, 0], 0 * p[:, 0]], 1)
c = Clay((-70, -5, V(415)), (72, 118, V(215)), 1.3)
c.loft(rows((222, 45, 34, 5, 1), (238, 47, 52, 5, 1), (255, 49, 66, 10, 1), (280, 52, 77, 15, 1), (310, 52, 85, 25, 1), (345, 46, 92, 35, 2), (375, 32, 95, 55, 3), (392, 13, 96, 75, 3)), k=6)
for i in range(22):
    q = rng.uniform(-1, 1); x0 = q * 43 + 2; ln = 400 - 34 * abs(q) ** 1.5 + rng.uniform(-12, 8); fr = 89 - 26 * q * q + rng.uniform(-4, 3)
    ph = rng.uniform(0, 6)
    pts = [(x0 * (1 - .25 * t) + 4 * math.sin(ph + 5 * t), fr - 12 + 14 * t + 2 * math.cos(ph + 4 * t), V(300 + (ln - 300) * t)) for t in np.linspace(0, 1, 7)]
    c.tube(pts, [7, 8, 8, 7, 5.5, 3.6, 1.2], 4)
c.ball((.8, 82, V(224)), (31, 34, 22), 8, op="sub")
loose = [
    hair.grow(c, "beard_strands", sheet, PH, 46000, (35, 120), lambda x, f, z: (z < V(230)) & (f > 22), wave=2.6, clump=.8, lift=(0, 6), width=.19, spread=2.5, tint=1.1, keep=lambda p: p[:, 2] > V(409 - np.abs(p[:, 0] - 2) ** 1.6 * .075)),
    hair.grow(face_clay, "chin", sheet, PH, 3500, (22, 60), lambda x, f, z: (z < V(246)) & (z > V(262)) & (abs(x) < 30) & (f > 44), seed=7, wave=2, lift=(0, 5), width=.15, spread=2, tint=1.1),
    hair.grow(face_clay, "cheeks", sheet, PH, 3800, (8, 44), lambda x, f, z: (abs(x) > 34 - (V(224) - z) * .35) & (z < V(212)) & (z > V(250)) & (f > 6), seed=8, wave=2, lift=(0, 4), width=.12, spread=3, tint=1.1),
    hair.grow(face_clay, "moustache", sheet, PH, 5000, (5, 13), lambda x, f, z: (z < V(223.5) - np.abs(x) * .12) & (z > V(232)) & (abs(x - .8) < 25) & (f > 52), seed=5, lift=(.2, 3), comb=lambda p: out_of(p) * .6, wave=1, clump=.3, width=.09, spread=1, tint=1.0),
    hair.grow(face_clay, "brows", sheet, PH, 300, (5, 12), lambda x, f, z: (abs(abs(x - .8) - 21) < 13) & (abs(z - V(181) + (abs(x - .8) - 21) * .06) < 2.6) & (f > 45), seed=6, lift=(.2, 2.4), gravity=.1, comb=lambda p: np.stack([np.sign(p[:, 0]), 0 * p[:, 0] + .3, 0 * p[:, 0] + .1], 1), wave=.8, clump=0, width=.09, spread=.8, tint=.85)]
c.d += 3
done(c, "beard", beard_m, 12000)

c = Clay((-125, -135, V(365)), (125, 65, V(165)), 1.6)
c.loft(rows((168, 47, 14, -56, 1), (200, 52, 24, -62, 1), (235, 61, 25, -72, 1), (262, 73, 16, -82, 1), (285, 80, 2, -88, 1), (300, 68, -30, -90, 1)), k=8)
for i in range(40):
    a = rng.uniform(-1, 1) * 2.3
    x0, f0 = 68 * math.sin(a), -22 - 56 * math.cos(a)
    end = 336 + rng.uniform(-24, 12) - (10 if abs(a) > 1.6 else 0); ph = rng.uniform(0, 6); w_ = rng.uniform(4, 9)
    pts, rad = [], []
    for t in np.linspace(0, 1, 11):
        g = t ** .8
        pts.append((x0 * (1 + .42 * g) + w_ * math.sin(ph + 9 * t) * g, f0 * (1 + (.32 if f0 < 0 else .9) * g) + (20 * g if abs(a) > 1.5 else 0) + 4 * math.cos(ph + 8 * t) * g, V(196 + (end - 196) * t)))
        rad.append(8 * (1 - t ** 2.2) + 1.1)
    c.tube(pts, rad, 3.5)
c.ball((0, 60, V(205)), (41, 44, 62), 4, op="sub")
x, f, z = c.grid()
c.d = np.maximum(c.d, (z - (V(191) + (f - 5) * .30)).astype(np.float32))
loose.append(hair.grow(c, "hair_strands", sheet, PH, 40000, (70, 165), lambda x, f, z: z > V(285), seed=2, wave=5, clump=.9, lift=(0, 7), width=.21, spread=2, tint=1.05, keep=under_brim))
c.d += 3.5
done(c, "hair", hair_m, 14000)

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

for o in parts:
    for q in o.data.polygons: q.use_smooth = True
bpy.ops.wm.save_as_mainfile(filepath=str(out / "parts.blend"))
