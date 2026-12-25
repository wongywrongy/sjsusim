"""Height maps of the whole game world, from the geodata agent's published rasters (data/derived/, 0.5 m per pixel).

    making-of/.venv/Scripts/python.exe tools/making-of/lidar/maps.py

Three surfaces, each as a shaded relief to look at and as a plain grayscale depth map to use:
    ground    the bare earth, with everything on it taken away; heights stretched 12 times in the relief, or it looks flat
    surface   the first thing the laser hit: ground, roofs, trees, cars
    height    the difference of the two: how tall things are

Output in making-of/heightmaps/: <name>_relief.png, <name>_depth.png (16-bit) and maps.json with the range of each.
One pixel is one 0.5 m cell and north is up. All on the processor, at idle priority.
"""
import ctypes
import json
import sys
import time
from pathlib import Path

import numba as nb
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from looks import HEIGHT, PICS, ROOT, TOP_HEIGHT, caption, on_campus  # noqa: E402
from splat import hexlin, ramp, to_srgb8  # noqa: E402

if sys.platform == "win32":  # let every building agent go first
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)

OUT = PICS / "heightmaps"
GROUND = [(0.00, "#0d2138"), (0.22, "#14506a"), (0.45, "#2f8a86"), (0.65, "#8fb888"), (0.82, "#e4c98a"), (1.00, "#fff3df")]
SUN = (215.0, 38.0)  # compass bearing and height in degrees: an early afternoon in spring, light from the lower left


@nb.njit(parallel=True, fastmath=True, cache=False)
def sky(h, cell, directions, reach):
    """Share of the sky each cell can see, 0 to 1: dark in courtyards and between trees."""
    H, W = h.shape
    out = np.empty((H, W), np.float32)
    steps = [1]
    while steps[-1] * cell < reach:
        steps.append(int(steps[-1] * 1.45) + 1)
    step = np.array(steps)
    ang = 2 * np.pi * (np.arange(directions) + 0.5) / directions
    dx, dz = np.sin(ang), -np.cos(ang)
    for i in nb.prange(H):
        for j in range(W):
            z, total = h[i, j], 0.0
            for d in range(directions):
                best = 0.0
                for s in step:
                    a, b = i + int(round(dz[d] * s)), j + int(round(dx[d] * s))
                    if a < 0 or b < 0 or a >= H or b >= W:
                        break
                    t = (h[a, b] - z) / (s * cell)
                    if t > best:
                        best = t
                total += 1.0 - best / np.sqrt(1.0 + best * best)
            out[i, j] = total / directions
    return out


@nb.njit(parallel=True, fastmath=True, cache=False)
def sunlight(h, cell, bearing, height, top):
    """1 in the sun, 0 in shadow; several nearby suns averaged for soft edges."""
    H, W = h.shape
    out = np.empty((H, W), np.float32)
    n = 9
    rise, dx, dz = np.empty(n), np.empty(n), np.empty(n)
    for k in range(n):
        b = np.radians(bearing + 3.0 * np.cos(2.4 * k) * np.sqrt(k / n))
        rise[k] = np.tan(np.radians(height + 3.0 * np.sin(2.4 * k) * np.sqrt(k / n))) * cell
        dx[k], dz[k] = np.sin(b), -np.cos(b)
    for i in nb.prange(H):
        for j in range(W):
            lit = 0
            for k in range(n):
                z, y, x, free = h[i, j] + 0.25, i + 0.5, j + 0.5, True
                while True:
                    x += dx[k]
                    y += dz[k]
                    z += rise[k]
                    if z > top or x < 0 or y < 0 or x >= W or y >= H:
                        break
                    if h[int(y), int(x)] > z:
                        free = False
                        break
                lit += free
            out[i, j] = lit / n
    return out


def slopes(h, cell, stretch=1.0):
    """Unit normals: east, up, south."""
    gz, gx = np.gradient(h * stretch, cell)
    n = 1 / np.sqrt(1 + gx * gx + gz * gz)
    return -gx * n, n, -gz * n


def facing(normal, bearing, height):
    b, a = np.radians(bearing), np.radians(height)
    e, u, s = normal
    return np.clip(e * np.sin(b) * np.cos(a) + u * np.sin(a) - s * np.cos(b) * np.cos(a), 0, None)


def film(x):
    """Bright parts roll off instead of clipping."""
    return x * (1 + x / 2.2) / (1 + x)


def outline(size, box, cell):
    """The campus outline as a soft line, 0 to 1."""
    areas = json.loads((ROOT / "public" / "data" / "areas.json").read_text(encoding="utf-8"))
    ring = next(a["polygon"]["outer"] for a in areas if a["kind"] == "campus" and "Main Campus" in (a.get("name") or ""))
    im = Image.new("L", (size[0] * 2, size[1] * 2))
    pts = [((p[0] - box[0]) / cell * 2, (p[1] - box[1]) / cell * 2) for p in ring]
    ImageDraw.Draw(im).line(pts + pts[:2], fill=255, width=5, joint="curve")
    return np.asarray(im.resize(size, Image.LANCZOS)).astype(np.float32) / 255


def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    meta = json.loads((ROOT / "data/derived/ground.json").read_text(encoding="utf-8"))
    cell, box = meta["cell"], (meta["minX"], meta["minZ"])
    # read() and not a memory map: a map would keep the geodata agent from replacing the file
    ground, height, kind = (np.load(ROOT / "data/derived" / f"{n}.npy") for n in ("ground", "dsm_height", "dsm_class"))
    H, W = ground.shape
    height = np.clip(height, 0, 95)  # a few stray returns hang higher than any building here
    surface = ground + height
    x, z = np.meshgrid(box[0] + np.arange(W) * cell, box[1] + np.arange(H) * cell)
    campus = gaussian_filter(on_campus(x, z).astype(np.float32), 1.5)[..., None]
    line = outline((W, H), box, cell)[..., None]
    warm, cool = np.array([1.0, 0.93, 0.82], np.float32), np.array([0.62, 0.78, 1.0], np.float32)

    def finish(rgb, name, title, note, mode=None, dim=0.42):
        grey = (rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None] * np.array([0.78, 0.94, 1.18], np.float32)
        rgb = rgb * campus + (0.5 * rgb + 0.5 * grey) * dim * (1 - campus)
        rgb = rgb * (1 - 0.75 * line) + hexlin("#bfe9f2") * 0.75 * line
        im = caption(to_srgb8(film(rgb).astype(np.float32)), title, mode=mode, note=note)
        im.save(OUT / f"{name}_relief.png")
        print(f"making-of/heightmaps/{name}_relief.png  {W}x{H}  ({time.time() - t0:.0f} s)", flush=True)

    ranges = {}

    def plain(a, lo, hi, name, what):
        Image.fromarray((np.clip((a - lo) / (hi - lo), 0, 1) * 65535 + 0.5).astype(np.uint16)).save(OUT / f"{name}_depth.png")
        ranges[name] = {"black": lo, "white": hi, "unit": "m", "what": what, "metersPerPixel": cell, "north": "up"}
        print(f"making-of/heightmaps/{name}_depth.png   black {lo} m, white {hi} m", flush=True)

    # ---------- bare ground ----------
    lo, hi = 24.0, 29.0
    n = slopes(gaussian_filter(ground, 0.8), cell, 12)
    light = 0.62 * facing(n, 315, 42) + 0.24 * facing(n, 225, 50) + 0.24 * facing(n, 45, 50) + 0.12 * facing(n, 135, 60)
    lut = ramp(GROUND)
    rgb = lut[(np.clip((ground - lo) / (hi - lo), 0, 1) * 1023).astype(np.int32)] * (light[..., None] ** 1.35) * 1.9
    smooth = gaussian_filter(ground, 3)
    gz, gx = np.gradient(smooth)
    away = np.abs((smooth / 0.5 + 0.5) % 1 - 0.5) * 0.5 / np.maximum(np.hypot(gx, gz), 2e-3)  # pixels to the nearest 0.5 m contour
    rgb += (np.clip(1.15 - away, 0, 1) * 0.16)[..., None] * hexlin("#dff6ff")
    finish(rgb, "ground", "Bare ground", "everything taken away; heights stretched 12 times; a line every half meter", dim=0.5)
    plain(ground, lo, hi, "ground", "elevation of the bare ground above sea level (NAVD88)")

    # ---------- everything ----------
    see = sky(surface, cell, 24, 60.0)
    sun = sunlight(surface, cell, *SUN, float(surface.max()))
    n = slopes(surface, cell)
    lit = (facing(n, *SUN) * sun)[..., None]
    shade = (see ** 1.4)[..., None]
    tint = np.ones((H, W, 3), np.float32) * hexlin("#8d9099")
    tint[kind == 5] = hexlin("#7f9a7c")
    tint[kind == 6] = hexlin("#d9d2c6")
    tint = gaussian_filter(tint, (0.6, 0.6, 0))
    finish(tint * (1.75 * lit * warm + 0.62 * shade * cool), "surface", "Full surface", "the first thing the laser hit: ground, roofs, trees, cars")
    plain(surface, 24.0, 66.0, "surface", "elevation of the highest laser return above sea level (NAVD88); 66 m and more is white")

    # ---------- how tall ----------
    lut = ramp(HEIGHT)
    rgb = lut[(np.clip(height / TOP_HEIGHT, 0, 1) ** 0.62 * 1023).astype(np.int32)]
    finish(rgb * (1.05 * lit * warm + 0.95 * shade), "height", "Height above the ground", "the full surface minus the bare ground", mode="height")
    plain(height, 0.0, 40.0, "height", "height of the highest laser return above the ground; 40 m and more is white")

    (OUT / "maps.json").write_text(json.dumps(ranges, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
