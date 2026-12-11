"""Cut a four-view grid into enlarged views, ruled measurement overlays, and colour swatches.

blender -b --factory-startup --python slice.py -- <folder with grid.png> [columns rows]
Views are the first four tiles in reading order: front, right, back, left.
"""

import json
import sys
from pathlib import Path

import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1 :]
folder = Path(args[0]).resolve()
columns, rows = (int(args[1]), int(args[2])) if len(args) > 2 else (2, 2)
INSET = 0.018
ENLARGED = 1116
TOLERANCE = 28 / 255

GLYPHS = {
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "11110", "10001", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    ",": ("00000", "00000", "00000", "00000", "00100", "00100", "01000"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "#": ("01010", "11111", "01010", "01010", "11111", "01010", "00000"),
}


def save_rgba(path, array):
    h, w = array.shape[:2]
    img = bpy.data.images.new(path.stem, w, h, alpha=True)
    img.pixels = np.clip(array[::-1], 0.0, 1.0).astype(np.float32).ravel()
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def draw_text(
    canvas,
    x,
    y,
    text,
    scale=2,
    fg=(1.0, 1.0, 1.0),
    bg=(0.08, 0.10, 0.14),
    bg_alpha=0.82,
):
    h, w = canvas.shape[:2]
    pad = 2 * scale
    glyph_w = 6 * scale
    total_w = len(text) * glyph_w - scale + 2 * pad
    total_h = 7 * scale + 2 * pad
    x0 = max(0, min(w - total_w, int(x)))
    y0 = max(0, min(h - total_h, int(y)))
    x1, y1 = min(w, x0 + total_w), min(h, y0 + total_h)
    bg_arr = np.array(bg, dtype=np.float32)
    canvas[y0:y1, x0:x1, :3] = (
        canvas[y0:y1, x0:x1, :3] * (1.0 - bg_alpha) + bg_arr * bg_alpha
    )
    fg_arr = np.array(fg, dtype=np.float32)
    cx = x0 + pad
    cy = y0 + pad
    for ch in text:
        pattern = GLYPHS.get(ch.upper(), GLYPHS[" "])
        for row_i, row_bits in enumerate(pattern):
            for col_i, bit in enumerate(row_bits):
                if bit == "1":
                    py0, py1 = cy + row_i * scale, min(h, cy + (row_i + 1) * scale)
                    px0, px1 = cx + col_i * scale, min(w, cx + (col_i + 1) * scale)
                    if py0 < py1 and px0 < px1:
                        canvas[py0:py1, px0:px1, :3] = fg_arr
        cx += glyph_w


def blend_line(canvas, ys, xs, colour, alpha):
    c = np.array(colour, dtype=np.float32)
    canvas[ys, xs, :3] = canvas[ys, xs, :3] * (1.0 - alpha) + c * alpha


def draw_grid_overlay(image, name, box):
    canvas = image.copy()
    h, w = canvas.shape[:2]
    x0, x1 = box["x"]
    y0, y1 = box["y"]
    cx = box["centerX"]
    centered = name in ("front", "back")

    for v in range(0, h, 50):
        major = v % 100 == 0
        colour = (0.10, 0.28, 0.42) if major else (0.15, 0.30, 0.40)
        alpha = 0.45 if major else 0.18
        blend_line(
            canvas,
            slice(v, min(h, v + (2 if major else 1))),
            slice(None),
            colour,
            alpha,
        )

    if centered:
        start = -((cx // 50) * 50)
        for dx in range(start, w - cx, 50):
            u = cx + dx
            if not (0 <= u < w):
                continue
            if dx == 0:
                blend_line(
                    canvas,
                    slice(None),
                    slice(max(0, u - 1), min(w, u + 2)),
                    (0.90, 0.25, 0.20),
                    0.72,
                )
            else:
                major = dx % 100 == 0
                colour = (0.10, 0.28, 0.42) if major else (0.15, 0.30, 0.40)
                alpha = 0.45 if major else 0.18
                blend_line(
                    canvas,
                    slice(None),
                    slice(u, min(w, u + (2 if major else 1))),
                    colour,
                    alpha,
                )
    else:
        for u in range(0, w, 50):
            major = u % 100 == 0
            colour = (0.10, 0.28, 0.42) if major else (0.15, 0.30, 0.40)
            alpha = 0.45 if major else 0.18
            blend_line(
                canvas,
                slice(None),
                slice(u, min(w, u + (2 if major else 1))),
                colour,
                alpha,
            )

    bx0, bx1 = max(0, x0), min(w - 1, x1)
    by0, by1 = max(0, y0), min(h - 1, y1)
    accent = (0.88, 0.42, 0.12)
    blend_line(canvas, slice(by0, min(h, by0 + 2)), slice(bx0, bx1 + 1), accent, 0.75)
    blend_line(
        canvas, slice(max(0, by1 - 1), by1 + 1), slice(bx0, bx1 + 1), accent, 0.75
    )
    blend_line(canvas, slice(by0, by1 + 1), slice(bx0, min(w, bx0 + 2)), accent, 0.75)
    blend_line(
        canvas, slice(by0, by1 + 1), slice(max(0, bx1 - 1), bx1 + 1), accent, 0.75
    )

    for v in range(100, h - 20, 100):
        draw_text(canvas, 4, v - 9, str(v), scale=2)
        draw_text(canvas, w - 58, v - 9, str(v), scale=2)

    if centered:
        start = -((cx // 100) * 100)
        for dx in range(start, w - cx, 100):
            u = cx + dx
            if 36 <= u <= w - 48:
                label = "0" if dx == 0 else f"{dx:+d}"
                fg = (1.0, 0.85, 0.40) if dx == 0 else (1.0, 1.0, 1.0)
                draw_text(canvas, u - len(label) * 6, 4, label, scale=2, fg=fg)
                draw_text(canvas, u - len(label) * 6, h - 24, label, scale=2, fg=fg)
        draw_text(canvas, 4, 4, "X", scale=2, fg=(1.0, 0.85, 0.40))
    else:
        for u in range(100, w - 36, 100):
            draw_text(canvas, u - len(str(u)) * 6, 4, str(u), scale=2)
            draw_text(canvas, u - len(str(u)) * 6, h - 24, str(u), scale=2)
        draw_text(canvas, 4, 4, "U", scale=2, fg=(1.0, 0.85, 0.40))
    return canvas


def silhouette(tile):
    h, w = tile.shape[:2]
    corners = np.array([tile[2, 2], tile[2, w - 3], tile[h - 3, 2], tile[h - 3, w - 3]])
    bg = np.median(corners, axis=0)[:3]
    near = np.linalg.norm(tile[..., :3] - bg, axis=2) < TOLERANCE
    outside = np.zeros((h, w), dtype=bool)
    stack = [(y, x) for y in range(h) for x in (0, w - 1)] + [
        (y, x) for x in range(w) for y in (0, h - 1)
    ]
    while stack:
        y, x = stack.pop()
        if 0 <= y < h and 0 <= x < w and near[y, x] and not outside[y, x]:
            outside[y, x] = True
            stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    return ~outside


def erode(mask, radius=2):
    out = mask.copy()
    for _ in range(radius):
        padded = np.pad(out, 1, constant_values=False)
        out = (
            padded[1:-1, 1:-1]
            & padded[:-2, 1:-1]
            & padded[2:, 1:-1]
            & padded[1:-1, :-2]
            & padded[1:-1, 2:]
        )
    return out


def sample_palette(tiles, masks, max_swatches=10):
    chunks = []
    for tile, mask in zip(tiles, masks):
        inner = erode(mask, 2)
        pick = inner if inner.any() else mask
        chunks.append(tile[pick, :3])
    pixels = np.concatenate(chunks, axis=0)
    if len(pixels) == 0:
        return []
    step = max(1, len(pixels) // 16000)
    samples = pixels[::step] * 255.0

    k = min(18, len(samples))
    centers = [np.median(samples, axis=0)]
    for _ in range(1, k):
        dists = np.min(
            np.linalg.norm(samples[:, None, :] - np.array(centers)[None, :, :], axis=2),
            axis=1,
        )
        centers.append(samples[int(np.argmax(dists))])
    centers = np.array(centers, dtype=np.float32)

    for _ in range(12):
        dists = np.linalg.norm(samples[:, None, :] - centers[None, :, :], axis=2)
        labels = np.argmin(dists, axis=1)
        for i in range(k):
            group = samples[labels == i]
            if len(group):
                centers[i] = group.mean(axis=0)

    dists = np.linalg.norm(samples[:, None, :] - centers[None, :, :], axis=2)
    labels = np.argmin(dists, axis=1)
    clusters = []
    for i in range(k):
        count = int((labels == i).sum())
        if count > 0:
            clusters.append([centers[i], count])
    clusters.sort(key=lambda item: -item[1])

    merged = []
    for color, count in clusters:
        c_chroma = float(color.max() - color.min())
        for existing in merged:
            e_chroma = float(existing[0].max() - existing[0].min())
            thresh = 24.0 if max(c_chroma, e_chroma) >= 25.0 else 36.0
            if np.linalg.norm(existing[0] - color) < thresh:
                total = existing[1] + count
                existing[0] = (existing[0] * existing[1] + color * count) / total
                existing[1] = total
                break
        else:
            merged.append([color.copy(), count])

    merged.sort(key=lambda item: -item[1])
    total_px = sum(item[1] for item in merged)
    dominant = [item for item in merged if item[1] / total_px >= 0.015]
    accents = [
        item
        for item in merged
        if item[1] / total_px < 0.015
        and item[1] / total_px >= 0.002
        and float(item[0].max() - item[0].min()) >= 45.0
    ]
    chosen = dominant[: max_swatches - min(3, len(accents))] + accents[:3]
    palette = []
    for color, count in chosen:
        rgb = [round(float(v)) for v in np.clip(color, 0, 255)]
        palette.append(
            {
                "rgb": rgb,
                "hex": f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}",
                "share": round(count / total_px, 3),
            }
        )
    return palette


def save_swatches(path, palette):
    if not palette:
        return
    card_w, card_h = 160, 120
    canvas = np.full(
        (card_h, card_w * len(palette), 4), (0.12, 0.13, 0.16, 1.0), dtype=np.float32
    )
    for i, item in enumerate(palette):
        x0 = i * card_w
        r, g, b = item["rgb"]
        canvas[8:82, x0 + 8 : x0 + card_w - 8, :3] = (r / 255.0, g / 255.0, b / 255.0)
        draw_text(canvas, x0 + 10, 90, f"{r},{g},{b}", scale=2, bg_alpha=0.0)
    save_rgba(path, canvas)


def cropped(mask, samples=200):
    ys, xs = np.nonzero(mask)
    pick = lambda low, high: np.linspace(low, high, samples).round().astype(int)
    return mask[np.ix_(pick(ys.min(), ys.max()), pick(xs.min(), xs.max()))]


grid = bpy.data.images.load(str(folder / "grid.png"))
width, height = grid.size
pixels = np.array(grid.pixels[:], dtype=np.float32).reshape(height, width, 4)[::-1]
views_dir = folder / "views"
views_dir.mkdir(exist_ok=True)

masks, boxes, raw_tiles = {}, {}, []
for index, name in enumerate(("front", "right", "back", "left")):
    row, column = divmod(index, columns)
    w, h = width / columns, height / rows
    x0, y0 = round(column * w + w * INSET), round(row * h + h * INSET)
    tile = pixels[
        y0 : y0 + round(h * (1 - 2 * INSET)), x0 : x0 + round(w * (1 - 2 * INSET))
    ].copy()
    mask = silhouette(tile)
    masks[name] = mask
    raw_tiles.append(tile)
    factor = ENLARGED / max(tile.shape[:2])
    ys, xs = np.nonzero(mask)
    bx = [round(float(xs.min()) * factor), round(float(xs.max() + 1) * factor)]
    by = [round(float(ys.min()) * factor), round(float(ys.max() + 1) * factor)]
    out_w, out_h = round(tile.shape[1] * factor), round(tile.shape[0] * factor)
    boxes[name] = {
        "x": bx,
        "y": by,
        "centerX": round((bx[0] + bx[1]) / 2),
        "centerY": round((by[0] + by[1]) / 2),
        "width": bx[1] - bx[0],
        "height": by[1] - by[0],
        "size": [out_w, out_h],
    }

    view = bpy.data.images.new(name, tile.shape[1], tile.shape[0], alpha=True)
    view.pixels = tile[::-1].ravel()
    view.scale(out_w, out_h)
    view.filepath_raw = str(views_dir / f"{name}.png")
    view.file_format = "PNG"
    view.save()

    enlarged = np.array(view.pixels[:], dtype=np.float32).reshape(out_h, out_w, 4)[::-1]
    save_rgba(
        views_dir / f"{name}_grid.png", draw_grid_overlay(enlarged, name, boxes[name])
    )
    bpy.data.images.remove(view)

palette = sample_palette(
    raw_tiles, [masks[n] for n in ("front", "right", "back", "left")]
)
save_swatches(views_dir / "swatches.png", palette)

heights = [box["height"] for box in boxes.values()]


def mirror_score(a, b):
    first, second = cropped(masks[a]), cropped(masks[b])[:, ::-1]
    return round(float((first & second).sum() / (first | second).sum()), 3)


report = {
    "views": boxes,
    "palette": palette,
    "heightSpread": round((max(heights) - min(heights)) / max(heights), 3),
    "mirrorFrontBack": mirror_score("front", "back"),
    "mirrorRightLeft": mirror_score("right", "left"),
}
report["pass"] = (
    report["heightSpread"] <= 0.05
    and min(report["mirrorFrontBack"], report["mirrorRightLeft"]) >= 0.9
)
(folder / "views.json").write_text(json.dumps(report, indent=2))
print("VIEWS", json.dumps(report))
sys.exit(0 if report["pass"] else 1)
