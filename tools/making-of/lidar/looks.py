"""How the lidar pictures look: palettes, legends, captions, and loading the decoded points."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cloud import OUT, ROOT  # noqa: E402
from splat import hexlin, ramp  # noqa: E402

PICS = ROOT / "making-of"
#: NAVD88 meters of the ground beside Tower Hall, from the project's frame file. World Y = elevation minus this, like the game.
Y0 = json.loads((ROOT / "shared" / "frame.json").read_text(encoding="utf-8"))["y0"]["navd88Meters"] or 26.33
BACKGROUND = "#06080c"
TOP_HEIGHT = 40.0  # meters above ground where the height palette ends

HEIGHT = [(0.00, "#27364a"), (0.07, "#23506b"), (0.20, "#1f7f8c"), (0.36, "#58b08a"), (0.52, "#e3c25f"), (0.72, "#f08a4b"), (1.00, "#fff0dd")]
STRENGTH = [(0.00, "#080b14"), (0.25, "#1f3354"), (0.50, "#7b6a72"), (0.72, "#dba070"), (1.00, "#fff6e6")]
CLASSES = {2: ("ground", "#56627a"), 3: ("low plants", "#2f6b52"), 4: ("medium plants", "#3f9a62"), 5: ("tall plants", "#8fd47c"),
           6: ("building", "#f2a65a"), 17: ("bridge", "#e8e3d2"), 1: ("unclassified", "#6d6690")}


def height_index(hag):
    """Square-root-like scale: most of the campus is under 15 m, so give the low heights more of the palette."""
    t = np.clip(np.asarray(hag) / TOP_HEIGHT, 0, 1) ** 0.62
    return (t * 1023).astype(np.uint32)


def pack(hag, inten, cls, campus):
    """One number per point that carries everything the three color modes need."""
    s = np.clip((inten.astype(np.float32) - 300) / 7200, 0, 1) ** 0.45
    return (campus.astype(np.uint32) << 23) | (cls.astype(np.uint32) << 18) | (height_index(hag) << 8) | (s * 255).astype(np.uint32)


_mask = None


def on_campus(x, z):
    """Inside the main campus outline from OpenStreetMap, as drawn (the King Library is inside it)."""
    global _mask
    x0, z0, n = -700, -840, 1700
    if _mask is None:
        areas = json.loads((ROOT / "public" / "data" / "areas.json").read_text(encoding="utf-8"))
        ring = next(a["polygon"]["outer"] for a in areas if a["kind"] == "campus" and "Main Campus" in (a.get("name") or ""))
        im = Image.new("L", (n * 2, n * 2))
        ImageDraw.Draw(im).polygon([((p[0] - x0) * 2, (p[1] - z0) * 2) for p in ring], fill=1)
        _mask = np.asarray(im)
    ix, iz = np.clip(((x - x0) * 2).astype(np.int32), 0, 2 * n - 1), np.clip(((z - z0) * 2).astype(np.int32), 0, 2 * n - 1)
    return _mask[iz, ix]


def tiles():
    return json.loads((OUT / "cloud.json").read_text(encoding="utf-8"))["tiles"]


def load(near=None, radius=None, max_height=130.0):
    """-> list of (xyz, value, cells). With near=(x, z) and radius: only the cells within that distance, copied to memory."""
    out = []
    for t in tiles():
        s = OUT / t["stem"]
        xyz, hag = np.load(f"{s}.xyz.npy", mmap_mode="r"), np.load(f"{s}.hag.npy", mmap_mode="r")
        inten, cls = np.load(f"{s}.int.npy", mmap_mode="r"), np.load(f"{s}.cls.npy", mmap_mode="r")
        cells = np.load(f"{s}.cells.npy")
        if near is not None:
            mid = (cells[:, [2, 4]] + cells[:, [5, 7]]) / 2
            cells = cells[np.hypot(mid[:, 0] - near[0], mid[:, 1] - near[1]) < radius]
            if not len(cells):
                continue
        parts, vals, rows, k = [], [], [], 0
        # neighbouring cells are stored next to each other: copy in runs
        for c in cells:
            a, n = int(c[0]), int(c[1])
            h = np.asarray(hag[a:a + n])
            ok = (h > -2.5) & (h < max_height)  # a few stray returns below ground and far above it (birds)
            p = np.asarray(xyz[a:a + n])[ok]
            if not len(p):
                continue
            parts.append(p)
            vals.append(pack(h[ok], np.asarray(inten[a:a + n])[ok], np.asarray(cls[a:a + n])[ok], on_campus(p[:, 0], p[:, 2])))
            rows.append([k, len(p), *p.min(0), *p.max(0)])
            k += len(p)
        out.append((np.concatenate(parts), np.concatenate(vals), np.array(rows)))
    return out


_ramps = {}


def colors(val, mode, surroundings=0.30):
    """Value image -> linear color image. Return strength adds a little texture to the height and class colors.
    `surroundings`: brightness of everything outside the campus outline, so the eye goes to the campus."""
    if not _ramps:
        _ramps["height"], _ramps["strength"] = ramp(HEIGHT), ramp(STRENGTH)
        lut = np.zeros((32, 3), np.float32)
        lut[:] = hexlin("#6d6690")
        for k, (_, c) in CLASSES.items():
            lut[k] = hexlin(c)
        _ramps["class"] = lut
    s = (val & 255).astype(np.float32) / 255
    if mode == "strength":
        rgb = _ramps["strength"][(s * 1023).astype(np.int32)]
    else:
        lut = _ramps["height"][(val >> 8) & 1023] if mode == "height" else _ramps["class"][(val >> 18) & 31]
        rgb = lut * (0.45 + 1.1 * s)[..., None]
    if surroundings >= 1:
        return rgb
    outside = ((val >> 23) & 1) == 0
    grey = rgb[outside] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    rgb[outside] = (0.45 * rgb[outside] + 0.55 * grey[:, None] * np.array([0.72, 0.92, 1.25], np.float32)) * surroundings
    return rgb


def font(size, bold=False):
    return ImageFont.truetype("seguisb.ttf" if bold else "segoeui.ttf", size)


def caption(img, title, *, mode=None, credit="Lidar: USGS", note=None):
    """Title bottom left, credit bottom right, a legend for the color mode above the title."""
    im = Image.fromarray(img) if isinstance(img, np.ndarray) else img
    W, H = im.size
    u = H / 1080
    # A soft dark foot, so the text reads on any picture.
    foot = int((250 if mode else 110) * u)
    t = np.linspace(0, 1, foot)
    a = ((t * t * (3 - 2 * t)) ** 0.75 * 232).astype(np.uint8)
    shadow = np.zeros((foot, W, 4), np.uint8)
    shadow[..., :3], shadow[..., 3] = (6, 8, 12), a[:, None]
    shadow = Image.fromarray(shadow)
    if im.mode == "RGBA":
        im.alpha_composite(shadow, (0, H - foot))
    else:
        im.paste(shadow, (0, H - foot), shadow)
    d = ImageDraw.Draw(im, "RGBA")
    pad = int(36 * u)
    base = H - pad
    d.text((W - pad, base), credit, font=font(int(17 * u)), fill=(214, 221, 231, 225), anchor="rs")
    if title:
        d.text((pad, base), title, font=font(int(24 * u), True), fill=(244, 246, 250, 255), anchor="ls")
    if note:
        d.text((pad + d.textlength(title, font=font(int(24 * u), True)) + int(16 * u), base), note, font=font(int(18 * u)), fill=(214, 221, 231, 235), anchor="ls")
    y = base - int(52 * u)
    small = font(int(16 * u))
    if mode in ("height", "strength"):
        w, h = int(300 * u), int(10 * u)
        lut = ramp(HEIGHT if mode == "height" else STRENGTH, w)
        from splat import to_srgb8
        im.paste(Image.fromarray(np.repeat(to_srgb8(lut)[None], h, 0)), (pad, y))
        if mode == "height":
            for m in (0, 5, 10, 20, 40):
                x = pad + (m / TOP_HEIGHT) ** 0.62 * w
                d.line([(x, y + h), (x, y + h + int(4 * u))], fill=(200, 208, 220, 200), width=max(1, int(u)))
                d.text((x, y - int(6 * u)), f"{m} m" if m < 40 else "40 m+", font=small, fill=(222, 228, 237, 250), anchor="ms" if m else "ls")
        else:
            d.text((pad, y - int(6 * u)), "weak return", font=small, fill=(222, 228, 237, 250), anchor="ls")
            d.text((pad + w, y - int(6 * u)), "strong return", font=small, fill=(222, 228, 237, 250), anchor="rs")
    elif mode == "class":
        x = pad
        for k in (2, 3, 4, 5, 6, 1):
            name, c = CLASSES[k]
            s = int(12 * u)
            d.rounded_rectangle([x, y - s, x + s, y], int(3 * u), fill=c)
            d.text((x + s + int(7 * u), y), name, font=small, fill=(222, 228, 237, 250), anchor="ls")
            x += s + int(7 * u) + d.textlength(name, font=small) + int(22 * u)
    return im
