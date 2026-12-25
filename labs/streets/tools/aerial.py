"""My curb line and markings over the city's 2026 aerial photo, to check them against the real street.

    npx tsx labs/streets/tools/shapes.ts && python labs/streets/tools/aerial.py name:x,z,half [...]

Writes .tmp/streets/aerial_<name>.jpg: the photo on the left, the same with curbs (cyan) and paint outlines on the right.
"""
import json
import math
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "shared"))
import coords  # noqa: E402

R, RES, PX = 6378137.0, 0.07464553541190416, 2048
TILES = ROOT / "data" / "cache" / "city_aerial" / "campus"
INK = {3: (255, 120, 40), 4: (60, 255, 120), 5: (255, 60, 220), 6: (255, 230, 0)}


ALIGN = TILES / "align_2026.json"  # measured by the photo track: how far the raw photos sit off the map
SHIFT = json.loads(ALIGN.read_text(encoding="utf-8"))["shift"] if ALIGN.exists() else [0, 0]
if isinstance(SHIFT, dict):
    SHIFT = [SHIFT["dx"], SHIFT["dz"]]


def pixel(x, z):
    """World meters to Web Mercator pixels at zoom 21, y down."""
    x, z = x - SHIFT[0], z - SHIFT[1]
    lon = coords.LON0 + x / coords.M_PER_DEG_LON
    lat = coords.LAT0 - z / coords.M_PER_DEG_LAT
    return math.radians(lon) * R / RES, -math.asinh(math.tan(math.radians(lat))) * R / RES


def main():
    data = json.loads((ROOT / ".tmp/streets/shapes.json").read_text(encoding="utf-8"))
    files = {}
    for f in TILES.glob("*.jpg"):
        gx, gy = map(int, re.search(r"_(-?\d+)_(-?\d+)\.jpg$", f.name).groups())
        files[gx, gy] = f
    for arg in sys.argv[1:]:
        name, at = arg.split(":")
        x, z, half = map(float, at.split(","))
        (x0, y0), (x1, y1) = pixel(x - half, z - half), pixel(x + half, z + half)
        w, h = round(x1 - x0), round(y1 - y0)
        pic = Image.new("RGB", (w, h), (60, 0, 60))
        missing = 0
        for gx in range(math.floor(x0 / PX), math.floor(x1 / PX) + 1):
            for row in range(math.floor(y0 / PX), math.floor(y1 / PX) + 1):
                f = files.get((gx, -row - 1))
                if not f:
                    missing += 1
                    continue
                pic.paste(Image.open(f), (round(gx * PX - x0), round(row * PX - y0)))
        k = 1000 / w
        pic = pic.resize((1000, round(h * k)), Image.LANCZOS)
        over = pic.copy()
        d = ImageDraw.Draw(over)

        def ring(r, color, width=1):
            pts = [((px - x0) * k, (py - y0) * k) for px, py in (pixel(a, b) for a, b in r)]
            d.line(pts + pts[:1], fill=color, width=width)
        for ink, r in data["shapes"]:
            if ink in INK and any(abs(p[0] - x) < half + 5 and abs(p[1] - z) < half + 5 for p in r):
                ring(r, INK[ink])
        for rings in data["roads"]:
            for r in rings:
                ring(r, (0, 230, 255), 2)
        items = ROOT / ".tmp/streets/items.json"
        for i in json.loads(items.read_text(encoding="utf-8")) if items.exists() else []:
            color = {"pole": (255, 0, 0), "pedpole": (255, 160, 0), "stop": (255, 0, 0), "signpost": (0, 255, 0), "hydrant": (255, 255, 0), "bus": (0, 120, 255), "arm": (255, 0, 0)}.get(i["kind"])
            if not color or abs(i["x"] - x) > half + 12 or abs(i["z"] - z) > half + 12:
                continue
            px, py = pixel(i["x"], i["z"])
            cx, cy = (px - x0) * k, (py - y0) * k
            if i["kind"] == "arm":
                ex, ey = pixel(i["x"] + math.cos(i["yaw"]) * i["long"], i["z"] - math.sin(i["yaw"]) * i["long"])
                d.line([(cx, cy), ((ex - x0) * k, (ey - y0) * k)], fill=color, width=3)
            else:
                d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], outline=color, width=3)
        sheet = Image.new("RGB", (2010, pic.height))
        sheet.paste(pic, (0, 0))
        sheet.paste(over, (1010, 0))
        out = ROOT / ".tmp/streets" / f"aerial_{name}.jpg"
        sheet.save(out, quality=88)
        print(out.name, "tiles missing" if missing else "complete", missing or "")


main()
