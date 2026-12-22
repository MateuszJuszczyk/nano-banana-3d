---
name: 3d-model
description: Build game-ready 3D models from Nano Banana 3 reference views, finished in Blender. Use when the user wants a 3D model, prop, vehicle, character or game asset, or mentions Nano Banana for 3D.
---

# 3d-model

**Nano Banana 3 draws the views, you build the mesh in Blender.** The images are a measured blueprint and colour reference.

Work one object at a time: finish it and show it before starting the next. Outputs go in `<work>/<name>/` (default `models/<name>/` in the project). Leave the project's code untouched unless the user asks to put the model in.

`<skill>` below is the folder holding this file. Needs Blender 5.x on the command line.

## 1. Brief

Read the project's art direction, concept images and how it loads assets. Fix per object: size in real or engine units, triangle budget and texture size for the target (ask when the target has hard limits you don't know), pivot, which surfaces are metal, paint, rubber or glowing, and what to leave off (thin rods, cables, wires: add those as their own simple parts later).

## 2. Views

Generate one 2 x 2 orthographic grid by following [`views-brief.md`](views-brief.md). Save it as `<work>/<name>/grid.png`.

Then slice it:

```sh
blender -b --factory-startup --python <skill>/scripts/slice.py -- <work>/<name> [columns rows]
```

It writes clean enlarged views (`views/{front,right,back,left}.png`), ruled coordinate overlays (`views/*_grid.png`, with `u`/`v` on side views and centred `x`/`v` on front/back views), a sampled colour strip (`views/swatches.png`), and `views.json` with bounding boxes, palette RGBs, and mirror scores. It exits non-zero when views disagree.

Done when the script passes and you have looked at all four views and `swatches.png`.

## 3. Build

Write `<work>/<name>.py` with [`scripts/kit.py`](scripts/kit.py) (put `<skill>/scripts` on `sys.path`), reading coordinates straight off `views/*_grid.png` and RGBs off `views/swatches.png` / `views.json`. [`examples/lantern/lantern.py`](examples/lantern/lantern.py) is a full worked model.

- `right_grid.png` (front pointing right) sets `u` lengths and `v` heights; `front_grid.png` and `back_grid.png` set centred `x` widths and rear details.
- Give each named part its own shape: `along` / `across` / `up` for anything round, `side` / `front` for outlines, `block` for boxes, `kit.add` for custom shells or lofts. Leave lathe ends open where a cylinder plugs into a wider neighbour so buried caps waste no texture space (`kit.join` also strips faces wholly inside closed neighbours).
- Separate material classes for crisp PBR contrast: `kit.paint` for painted metal (satin finish, chipped convex edges, crevice grime), `kit.metal` for bare steel/brass, `kit.rubber` for matte grips/bores, `kit.glow` for lit lamps/rings/indicators, and `kit.decal` plus `Sheet.stick` (`axis="side"`, `"front"`, or `"back"`) for pictured faces such as dials.

```sh
blender -b --factory-startup --python <work>/<name>.py -- <work>/<name>
```

It bakes `albedo.png`, `roughness.png`, `metalness.png` (plus an `emissive.png` mask and its coloured `emissive_color.png` when any part glows) with clean UV island margins, exports FBX and GLB, writes `gameready.json`, and renders `render_hero.png`, `render_side.png` and `render_rear.png`.

### Characters and cloth

When the user asks for accurate, realistic or close-up quality, follow [`accurate.md`](accurate.md) instead of this section.

For people, cloth, hair and anything else without hard edges, sculpt with [`scripts/sculpt.py`](scripts/sculpt.py) and copy the structure of [`examples/wizard/wizard.py`](examples/wizard/wizard.py).

- Ask for a photo turnaround: arms slightly away from the body, no held props, the same height in every tile. Photo backdrops have gradients and shadows that `slice.py` rejects; use `uv run <skill>/scripts/cut.py <work>/<name>` instead and read coordinates off `cut/*_grid.png`.
- One `Clay` per material. `loft` for torso, robe and sleeves, `ball` for masses, `tube` for fingers, locks and brows, `op="sub"` for sockets and openings, `ripple` for strands. Use a fine step (about 1 px) for the face and hands, 2 px or more for cloth.
- `sculpt.photo` paints each part with the photos. Give a part its own cleaned photo when something else covers it (`examples/wizard/photos.py` removes hands from the robe and cloth from the hair), or that thing gets printed on it.
- Keep thin, sharp-edged parts such as a hat brim in `kit.lathe`; clay makes their edges ragged.
- Merge with `kit.join(name, sculpted=True)`. Render the front, both sides, the back and a head close-up after every change, once with textures and once in plain clay.

## 4. Check

Read `render_hero.png`, `render_side.png`, `render_rear.png`, `albedo.png`, `roughness.png`, and `metalness.png` side by side against the concept art and all four source views. Fix and rebuild until every bar passes:

- **Form**: every part visible in the views exists at matching proportions; nothing floats, gaps, sinks, or clips.
- **Materials**: bare metals catch specular highlights, painted surfaces show worn convex edges and crevice grime, rubber reads matte, and lamps/dials read as lit.
- **Back / rear view**: `render_rear.png` holds up on its own with deliberate focal detail (critical for held tools and vehicles).
- **Atlas**: `albedo.png` shows zero cross-island colour bleed and minimal wasted space; `roughness.png` and `metalness.png` separate material classes clearly.
- **Export**: re-import `<name>.fbx` once in Blender to confirm dimensions, triangle count inside budget, and embedded textures.

## 5. Show it where it will live

The user judges the model where it will be used, at its real viewing distance and lighting; renders are only your own check. Load the GLB or FBX through the project's normal asset path in a throwaway copy, take a screenshot of it running, and look at it. With no target app or engine, the renders are the deliverable.

## 6. Report

Show the screenshot or renders. Say what is only a preview, what is still placeholder, and what making it permanent needs. Uploading assets and changing project code need the user's approval.
