# Accurate mode

For a portrait-quality person or creature seen up close: renders, films, hero shots. It is too heavy for a game prop. Use it when the user asks for accurate, realistic or close-up quality; otherwise stay with the normal workflow.

No four photos define a person exactly, and generated views disagree in small ways. Say so, and never promise a perfect likeness.

## 1. Three sheets, one person

Each sheet uses the previous one as its reference image, so the person stays the same.

1. `grid`: the full-body 2 x 2 turnaround.
2. `close.jpg`: the same 2 x 2 layout, head and shoulders only.
3. `face.jpg`: one straight-on macro of the face, brows to chin, flat light, visible pores.

```sh
uv run <skill>/scripts/cut.py <work>/<name>
uv run <skill>/scripts/cut.py <work>/<name> close.jpg cut-close
```

## 2. Register them

Put all sheets in the pixels of the body sheet. Compare fixed points (hat tip, brim width, pupils, nose base, mouth) to get one scale and offset per view, and check with a point you did not use. A miss over 2 px on the face shows as a doubled feature. `VIEWS`, `CLOSE` and `FACE` in [`examples/wizard-accurate/wizard.py`](examples/wizard-accurate/wizard.py) show the format.

## 3. Build

- **Face**: read the profile for depth and the front for widths. Eyeballs are separate spheres; wrap lids around them, then cut the opening. Step 0.8 px or finer.
- **Colour**: `sculpt.photo` takes a different sheet per part. Even out the light on the face macro first. Clean each part's photo, or hair gets printed on the cape.
- **Relief**: `relief=` turns the photo's wrinkles, pores and cloth grain into surface detail; `weave=` adds fabric. This is what removes the painted-on look.
- **Hair**: `hair.grow` grows strands over a `Clay` shape. Keep the shape under them, lowered 3 px and textured. Start near width 0.2 px for hair and 0.1 for brows and moustache. Thick or crossing strands look like straw.

Save the parts as `parts.blend`, then bake and export:

```sh
blender -b <work>/<name>/parts.blend --python <skill>/scripts/bake.py -- <work>/<name>/export <name>
```

The head gets its own 4K atlas with a normal map. Strands stay as geometry with vertex colours.

## 4. Check

Render the re-imported GLB, not the working file: face macro, head from the front, side and back, full body. Compare with the photos and fix the worst defect first. Expect four or more rounds.
