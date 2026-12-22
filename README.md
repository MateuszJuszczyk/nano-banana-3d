# Nano Banana 3D

An agent skill that turns one Nano Banana 3 image into a textured, game-ready 3D model in Blender.

![Three renders of a teal and brass lantern with a glowing glass chamber](docs/renders.jpg)

## The idea

Nano Banana 3 can draw an object from several sides at once. Your coding agent can write code. This skill puts the two together.

1. **Nano Banana 3 draws** the object on a single sheet: front, right, back and left, with no perspective.
2. **A script measures** the sheet. It cuts out the four views, adds pixel rulers, samples the colours and rejects the sheet if the views disagree.
3. **The agent builds** the model by writing a short Blender script, reading every coordinate off those rulers.
4. **Blender bakes** the textures, exports FBX and GLB, and renders the result so the agent can compare it with the drawing and fix what is off.

No image-to-3D model is involved. For props, the mesh comes out of readable Python, so every part has a name, the triangle count stays low, and "make the knob bigger" is a one-line change.

## From sheet to model

This is the sheet Nano Banana drew for the example, on the first attempt:

<img src="docs/grid.jpg" width="460" alt="Four orthographic views of the lantern in a two by two grid">

The renders at the top are what came out the other end: 4,636 triangles and one set of 1024 px textures.

![Albedo, roughness, metalness and glow texture maps of the lantern](docs/maps.jpg)

You can [download the GLB](docs/lantern.glb) or read the [script that built it](examples/lantern/lantern.py).

The drawing was not perfect. Its front and side views showed the bars around the glass in different places. A cage of six bars was the one layout that fit all four views, so that is what the script builds. Check your own sheet for the same thing before you build.

## Install

The repository is the skill. Clone it into your agent's skills folder:

```sh
git clone https://github.com/MateuszJuszczyk/nano-banana-3d ~/.claude/skills/3d-model
```

That path is for Claude Code. Other agents that read `SKILL.md` files work the same way with their own folder.

You also need:

- **Blender 5.x**, available as `blender` on the command line. Tested with 5.2.3 LTS. There is nothing to `pip install` for props.
- **Nano Banana 3**, through your agent's image tool, the Gemini app, Google AI Studio or the Gemini API.

Then ask for what you want:

> Make me a 3D model of a chunky sci-fi welding torch for my game.

## Try the example without an agent

The lantern sheet is in the repository, so you can run both steps yourself:

```sh
git clone https://github.com/MateuszJuszczyk/nano-banana-3d
cd nano-banana-3d

blender -b --factory-startup --python scripts/slice.py -- examples/lantern
blender -b --factory-startup --python examples/lantern/lantern.py -- examples/lantern
```

The build takes under a minute on an Apple silicon Mac.

## What you get

| File | What it is |
| --- | --- |
| `<name>.glb`, `<name>.fbx` | The model with its textures embedded |
| `albedo.png`, `roughness.png`, `metalness.png` | PBR maps, 1024 px by default |
| `emissive.png`, `emissive_color.png` | Glow mask and coloured glow, only if something is lit |
| `render_hero.png`, `render_side.png`, `render_rear.png` | Studio renders for checking the result |
| `gameready.json` | Triangle count, size and the list of maps |

## What's inside

| Path | What it does |
| --- | --- |
| [`SKILL.md`](SKILL.md) | The workflow the agent follows, with the quality bar for each step |
| [`views-brief.md`](views-brief.md) | The image prompt, and how to design the sides you would otherwise forget |
| [`scripts/slice.py`](scripts/slice.py) | Cuts the sheet into measured views and checks that they agree |
| [`scripts/kit.py`](scripts/kit.py) | Modelling helpers, painted metal, bare metal, rubber and glow materials, baking, export and renders |
| [`scripts/sculpt.py`](scripts/sculpt.py) | Sculpts organic shapes and projects the photos onto them |
| [`scripts/cut.py`](scripts/cut.py) | Cuts a person out of a photo sheet whose backdrop is not flat |
| [`accurate.md`](accurate.md) | The close-up workflow for realistic characters |
| [`scripts/hair.py`](scripts/hair.py) | Grows hair and beard strands over a sculpted shape |
| [`scripts/bake.py`](scripts/bake.py) | Bakes accurate-mode parts into textures and exports them |
| [`examples/lantern/`](examples/lantern) | A complete prop to copy the structure from |
| [`examples/wizard/`](examples/wizard) | A complete sculpted character |
| [`examples/wizard-accurate/`](examples/wizard-accurate) | The same wizard in accurate mode |

## Where it works best

It suits hard-surface things: props, hand tools, machines, vehicles, furniture. These are built from turned shapes, extruded outlines and boxes, which is what the helpers do well.

Simple, stylised characters work too. This crew of seven was built the same way, from turned bodies and hard hats, tube arms and legs, and a few small details:

![Seven round cartoon workers in different coloured hard hats, each carrying a tray](docs/characters.jpg)

Realistic characters work through sculpting. Claude Opus 5.6 built this wizard from one Nano Banana 3 sheet. The body, cloth and beard are Python shapes blended together, and the four photos are projected back onto the mesh as its texture:

![A bearded wizard in a blue robe and pointed hat, shown from the front, close up and from behind](docs/wizard.jpg)

To build him yourself (this also needs [uv](https://docs.astral.sh/uv/), which fetches the image libraries):

```sh
uv run scripts/cut.py examples/wizard
uv run examples/wizard/photos.py
blender -b --factory-startup --python examples/wizard/wizard.py -- examples/wizard
```

Know the limits before you start. A character takes several rounds of fixes, not one. In the normal workflow the face is soft up close, because it is only about 100 pixels wide on the sheet, and long hair comes out as thick locks. At 117,902 triangles the wizard is far heavier than a game prop, so lower the triangle counts in the script for real-time use. The skill does not rig or animate anything.

### Accurate mode

For a character seen up close, there is a slower, heavier workflow in [`accurate.md`](accurate.md). Nano Banana 3 draws three sheets of the same person: full body, head and shoulders, and one face macro. The hair and beard become separate strands, and the wrinkles, pores and cloth grain become relief that reacts to light.

![The wizard from the normal workflow on the left, and from accurate mode in the middle and in close-up on the right](docs/accurate.jpg)

Left: the normal workflow. Middle and right: accurate mode. Ask your agent for an accurate or close-up quality model to use it, or build this one yourself:

```sh
uv run scripts/cut.py examples/wizard-accurate
uv run scripts/cut.py examples/wizard-accurate close.jpg cut-close
uv run examples/wizard-accurate/photos.py
blender -b --factory-startup --python examples/wizard-accurate/wizard.py -- examples/wizard-accurate
blender -b examples/wizard-accurate/parts.blend --python scripts/bake.py -- examples/wizard-accurate/export wizard
```

It is meant for renders and films, not games: this wizard has about 1.86 million triangles, and the GLB is 157 MB. It is not a perfect likeness either. The generated views disagree in small ways, the strands look a little thick in extreme close-up, and every new character needs its own registration and several rounds of fixes. So far it has been tested on this one wizard.

## Credits

Drawing all views of an object in one image comes from a thread by Rikard Lindström (`@rikard_io`).

## License

[MIT](LICENSE)
