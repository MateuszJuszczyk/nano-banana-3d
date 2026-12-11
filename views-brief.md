# Generating the views

Use whatever Nano Banana 3 access you have: your agent's built-in image tool, the Gemini app, Google AI Studio, or the Gemini API (`gemini-nano-banana-3`). If you have none, give the user the filled prompt below and ask for the image.

Concept images, when the project has them, go in as style references. Save the result as `<work>/<name>/grid.png`.

## Design every side before writing the prompt

Describe every visible face deliberately. Leave no blank caps or filler backs:

- **Held tools**: the **back view** is what a first-person player stares at. Give it a real focal point (a rear-facing gauge, backlit status arc, vent louvers, bolted end-cap, sculpted grip butt).
- **Vehicles**: design the **rear view** with the same density as the front (tail lamps, bumper or coupler, cab door and window, vents, steps).
- **Lamps, dials and energy rings**: state their lit colour explicitly in the description so the builder assigns `kit.glow` and `kit.decal`.
- **Symmetry**: keep the outer silhouette left-right symmetric where possible so `slice.py`'s mirror checks stay above `0.90`.

## Prompt

Fill the capitals. Name the concrete highest and lowest parts in the alignment line.

> One square image: an exact even 2 x 2 grid of four equal square tiles separated by thin 3px dark grey divider lines, the exact same plain flat light-grey background (#d0d0d0) in every tile, no text, no labels, no outer border.
> Subject in every tile: the exact same single OBJECT, DESCRIPTION (name every part, its material/colour, its position, any lit lamps/glows, and the full back/rear view layout), STYLE. Solid chunky shapes; clean silhouette without thin rods, cables, wires, hands, ground, cast shadow or other objects.
> Top left: strictly straight-on FRONT view. Top right: strictly straight-on RIGHT SIDE view with the object's front pointing RIGHT. Bottom left: strictly straight-on BACK view. Bottom right: strictly straight-on LEFT SIDE view with the front pointing LEFT, the exact horizontal mirror silhouette of top right.
> Strictly orthographic projection, zero perspective, flat even albedo colours, soft neutral studio light.
> All four views at the exact same scale and vertical alignment: the top of HIGHEST PART on the exact same horizontal line in all four tiles, the bottom of LOWEST PART on the exact same horizontal baseline in all four tiles, centred horizontally in each tile with generous plain grey margin on every side.

Allow two regenerations per object. Asking for all views of an object in one image comes from Rikard Lindström's (@rikard_io) thread.

## Known behaviour

- Mismatched heights between views are the usual reason to regenerate. Generate afresh rather than editing a rejected image, which keeps the height mistake.
- Some tools save a JPEG. Copy it to `<work>/<name>/grid.png` anyway; Blender reads it by content.
- Other layouts slice too: pass `columns rows`. The first four tiles must be front, right, back, left.
