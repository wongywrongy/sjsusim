"""Download the aerial photo the checks compare the lanes with, once, into data/raw/nav_ortho.jpg (+ .json).

    python tools/nav/fetch_ortho.py [--force]          needs Pillow

USDA NAIP, 0.6 m, May 2022, public domain, from the USGS National Map. The export is asked for in plain longitude and
latitude, and shared/coords.py is linear in both, so one pixel is the same number of local meters everywhere:
x = minX + (px + 0.5) * mPerPx, z = minZ + (py + 0.5) * mPerPx. build.py doesn't read it; only compare.py does.
The server only makes pixels that are square in degrees (it silently covers more ground otherwise), so tiles are asked
for with fewer rows and stretched to square meters here.
The service is slow and often answers 504, so finished tiles are kept in .tmp/nav/ortho/ and a second run resumes.
"""
import io
import json
import sys
import time
import urllib.parse
import urllib.request

from PIL import Image

from fetch import MARGIN, ROOT, USER_AGENT, bbox, coords

OUT = ROOT / "data" / "raw" / "nav_ortho.jpg"
CACHE = ROOT / ".tmp" / "nav" / "ortho"
URL = "https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer/exportImage"
M_PER_PX = 0.3
COLS, ROWS = 4, 4


def get(url, tries=12):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=240) as resp:
                return resp.read()
        except OSError as exc:
            print("  try %d failed: %s" % (attempt + 1, exc), file=sys.stderr, flush=True)
            time.sleep(20)
    raise SystemExit("download failed: %s" % url[:160])


def main():
    if OUT.exists() and "--force" not in sys.argv:
        return print("exists, nothing to do: %s" % OUT)
    s, w, n, e = bbox()
    x0, z0 = coords.to_local(n, w)
    x1, z1 = coords.to_local(s, e)
    pw, ph = int((x1 - x0) / M_PER_PX / COLS), int((z1 - z0) / M_PER_PX / ROWS)
    rows = round(ph * coords.M_PER_DEG_LON / coords.M_PER_DEG_LAT)
    img = Image.new("RGB", (pw * COLS, ph * ROWS))
    CACHE.mkdir(parents=True, exist_ok=True)
    for j in range(ROWS):
        for i in range(COLS):
            tile_path = CACHE / ("ortho_%d_%d.jpg" % (i, j))
            if not tile_path.exists():
                ax, az = x0 + i * pw * M_PER_PX, z0 + j * ph * M_PER_PX
                north, west = coords.to_latlon(ax, az)
                south, east = coords.to_latlon(ax + pw * M_PER_PX, az + ph * M_PER_PX)
                body = get(URL + "?" + urllib.parse.urlencode({
                    "bbox": "%.8f,%.8f,%.8f,%.8f" % (west, south, east, north), "bboxSR": 4326, "imageSR": 4326,
                    "size": "%d,%d" % (pw, rows), "format": "jpg", "compressionQuality": 92, "f": "image"}))
                if Image.open(io.BytesIO(body)).size != (pw, rows):
                    raise SystemExit("asked for %s, got something else" % ((pw, rows),))
                tile_path.write_bytes(body)
                print("tile %d,%d: %d bytes" % (i, j, len(body)), flush=True)
            img.paste(Image.open(tile_path).convert("RGB").resize((pw, ph), Image.BICUBIC), (i * pw, j * ph))
    img.save(OUT, quality=88, optimize=True)
    meta = {"minX": round(x0, 3), "minZ": round(z0, 3), "mPerPx": M_PER_PX, "width": img.size[0], "height": img.size[1],
            "source": URL, "scene": "m_3712141_ne_10_060_20220519 (USDA NAIP, 2022-05-19, 0.6 m)", "marginM": MARGIN}
    OUT.with_suffix(".json").write_text(json.dumps(meta, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print("saved %s %s, %.1f MB" % (OUT.name, img.size, OUT.stat().st_size / 1e6))


if __name__ == "__main__":
    main()
