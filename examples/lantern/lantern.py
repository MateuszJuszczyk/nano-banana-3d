"""Worked example: an expedition lantern traced from the 1116 px views of grid.png.

blender -b --factory-startup --python lantern.py -- <folder with views/>
Coordinates belong to this particular grid; copy the structure, not the numbers.
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import kit

out = kit.folder()
kit.reset()

MID_U, BASE_V = 558, 1041
sheet = kit.Sheet(length=2.4, length_px=955, middle_u=MID_U, base_v=BASE_V)
px = sheet.scale

teal = kit.paint("teal", (80, 124, 121), wear=0.70, grime=0.55, roughness=0.40)
orange = kit.paint("orange", (212, 98, 52), wear=0.50, grime=0.50, roughness=0.38)
brass = kit.metal("brass", (178, 138, 80), roughness=0.30, wear=0.60, grime=0.55)
gunmetal = kit.metal("gunmetal", (92, 90, 90), roughness=0.40, metallic=0.80)
amber = kit.glow("amber", (255, 158, 52), strength=1.25, roughness=0.12)
dial = kit.decal(
    "dial", out / "views" / "front.png", roughness=0.18, glow_strength=0.12
)


def stack(name, profile, material, sides=40):
    """Round part on the lantern's axis; profile is (row in the view, radius), bottom up."""
    shape = [(BASE_V - v, radius) for v, radius in profile]
    return sheet.up(name, shape, material, MID_U, BASE_V, sides=sides)


stack(
    "foot",
    [(1041, 0), (1041, 234), (1033, 242), (1010, 242), (1003, 232), (1003, 0)],
    brass,
)
stack("base", [(1004, 230), (950, 230), (933, 212), (933, 0)], gunmetal)
stack(
    "tank",
    [(934, 208), (840, 208), (806, 197), (780, 172), (762, 140), (758, 0)],
    teal,
)
stack(
    "neck",
    [
        (762, 138),
        (746, 138),
        (743, 126),
        (719, 126),
        (704, 144),
        (702, 120),
    ],
    brass,
)
stack(
    "lower_ring",
    [(702, 0), (702, 178), (694, 188), (674, 188), (667, 180), (667, 0)],
    brass,
)
stack("lower_seat", [(668, 138), (642, 138), (642, 0)], brass)
stack("glass", [(642, 129), (355, 129)], amber, sides=48)
stack("upper_seat", [(356, 0), (356, 140), (333, 140)], brass)
stack(
    "upper_ring",
    [(333, 0), (333, 188), (325, 196), (303, 196), (295, 188), (295, 0)],
    brass,
)
stack("roof_lip", [(296, 182), (280, 182), (277, 176), (277, 0)], teal)
stack(
    "roof",
    [(278, 166), (252, 156), (226, 135), (205, 103), (192, 64), (189, 0)],
    teal,
)
stack("finial_seat", [(192, 48), (180, 46), (175, 34), (175, 0)], brass, sides=28)
stack("finial_stem", [(177, 24), (160, 22)], brass, sides=20)

KNOB_V, KNOB_R = 128, 41
stack(
    "knob",
    [
        (KNOB_V - KNOB_R * math.cos(math.pi * i / 10), KNOB_R * math.sin(math.pi * i / 10))
        for i in range(10, -1, -1)
    ],
    brass,
    sides=28,
)

# Six bars: the only cage that matches both the front and the side views.
for index in range(6):
    angle = math.radians(60 * index)
    sheet.up(
        "bar",
        [(0, 12), (BASE_V - 333 - (BASE_V - 668), 12)],
        brass,
        MID_U + 170 * math.sin(angle),
        668,
        170 * math.cos(angle),
        sides=14,
    )

GAUGE_V = 845
sheet.along(
    "gauge_boss",
    [(740, 55), (766, 55), (766, 60), (786, 60), (786, 52)],
    brass,
    GAUGE_V,
    sides=32,
)
sheet.along(
    "gauge_case",
    [(786, 52), (786, 70), (792, 75), (824, 75), (832, 68), (832, 61), (824, 59)],
    brass,
    GAUGE_V,
    sides=40,
)
face = sheet.along("gauge_face", [(825, 60), (826, 0)], dial, GAUGE_V, sides=40)
sheet.stick(face, (1116, 1116), axis="front", center_x=558)

# The filler cap leans up and back, as drawn in the side view.
tilt = (0, 0.84, 0.54)
seat = sheet.at(398, 806)
kit.lathe(
    "filler_neck",
    [(0, 36 * px), (46 * px, 36 * px)],
    gunmetal,
    seat,
    tilt,
    24,
)
kit.lathe(
    "filler_cap",
    [
        (40 * px, 0),
        (40 * px, 46 * px),
        (46 * px, 51 * px),
        (80 * px, 51 * px),
        (88 * px, 44 * px),
        (89 * px, 0),
    ],
    orange,
    seat,
    tilt,
    18,
)

kit.finish(kit.join("lantern"), out)
