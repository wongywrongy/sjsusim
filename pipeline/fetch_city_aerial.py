"""Download the City of San José's 2026 aerial photos (about 6 cm per pixel) for an area.

    python pipeline/fetch_city_aerial.py                                  campus and the blocks around it
    python pipeline/fetch_city_aerial.py --area tower_lawn --bbox W S E N another area, lon/lat

Python 3.9+, nothing to install. Re-running only fetches what is missing.
Writes data/cache/city_aerial/<area>/r<row>_c<col>.jpg (row 0 is north, column 0 is west) and index.json.
Pixels are Web Mercator (EPSG:3857); index.json gives each tile's extent in 3857 meters and in lon/lat.
The files stay out of git: data/cache/ is ignored.

Source: https://gisdata-csj.opendata.arcgis.com/pages/imagery-and-elevation
License: not stated by the city. Fine to build with; settle it before launch.
"""
import argparse
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVICE = "https://geo.sanjoseca.gov/server/rest/services/Imagery/DPW_ImageryCached{year}/MapServer/export"
USER_AGENT = "campus-geodata-pipeline/0.1"
CAMPUS = (-121.8892, 37.3304, -121.8728, 37.3413)  # same box as fetch_street_trees.py
R = 6378137.0
RES = 0.07464553541190416   # Web Mercator meters per pixel at zoom 21, the sharpest the city serves
PX = 2048
STEP = RES * PX


def to_merc(lon, lat):
    return math.radians(lon) * R, math.asinh(math.tan(math.radians(lat))) * R


def to_lonlat(x, y):
    return math.degrees(x / R), math.degrees(math.atan(math.sinh(y / R)))


def fetch(url, tries=4):
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=90) as r:
                body = r.read()
            if body[:2] == b"\xff\xd8" and body[-2:] == b"\xff\xd9":
                return body
            raise OSError("server did not send a complete JPEG: " + body[:120].decode("utf-8", "replace"))
        except OSError as e:
            if n == tries - 1:
                raise
            print(f"  retry {n + 1}: {e}")
            time.sleep(3 * 2 ** n)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--area", default="campus")
    p.add_argument("--bbox", nargs=4, type=float, default=CAMPUS, metavar=("W", "S", "E", "N"))
    p.add_argument("--year", type=int, default=2026)
    a = p.parse_args()
    west, south, east, north = a.bbox
    x0, y0 = to_merc(west, south)
    x1, y1 = to_merc(east, north)
    if not (x0 < x1 and y0 < y1):
        p.error("bbox order is west south east north")
    # Tiles sit on one fixed grid, so neighboring areas line up exactly.
    c0, c1 = math.floor(x0 / STEP), math.ceil(x1 / STEP)
    r0, r1 = math.floor(y0 / STEP), math.ceil(y1 / STEP)
    out = ROOT / "data" / "cache" / "city_aerial" / a.area
    out.mkdir(parents=True, exist_ok=True)
    total = (c1 - c0) * (r1 - r0)
    print(f"{a.area}: {c1 - c0} x {r1 - r0} = {total} tiles of {PX} px")

    tiles, failed = [], []
    for row, gy in enumerate(range(r1 - 1, r0 - 1, -1)):
        for col, gx in enumerate(range(c0, c1)):
            box = (gx * STEP, gy * STEP, (gx + 1) * STEP, (gy + 1) * STEP)
            # Named by grid position too, so a changed bbox never reuses the wrong picture.
            path = out / f"r{row:02}_c{col:02}_{a.year}_{gx}_{gy}.jpg"
            if not path.exists():
                q = urllib.parse.urlencode({"bbox": ",".join(f"{v:.6f}" for v in box), "bboxSR": 3857, "imageSR": 3857,
                                            "size": f"{PX},{PX}", "format": "jpg", "transparent": "false", "f": "image"})
                try:
                    body = fetch(SERVICE.format(year=a.year) + "?" + q)
                except OSError as e:
                    print(f"  FAILED r{row} c{col}: {e}")
                    failed.append([row, col])
                    continue
                tmp = path.with_suffix(".part")
                tmp.write_bytes(body)
                tmp.replace(path)
                print(f"  {len(tiles) + len(failed) + 1}/{total} {path.name} {len(body) // 1024} KB")
                time.sleep(1)
            tiles.append({"file": path.name, "row": row, "col": col, "extent3857": [round(v, 4) for v in box],
                          "lonlat": [round(v, 8) for v in (*to_lonlat(*box[:2]), *to_lonlat(*box[2:]))]})
    meters = RES * math.cos(math.radians((south + north) / 2))
    index = {"source": SERVICE.format(year=a.year), "year": a.year, "bbox": list(a.bbox), "crs": "EPSG:3857", "tilePx": PX,
             "rows": r1 - r0, "cols": c1 - c0, "groundMetersPerPixel": round(meters, 5), "failed": failed, "tiles": tiles}
    (out / "index.json").write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8")
    print(f"{len(tiles)} of {total} tiles in {out}")
    if failed:
        raise SystemExit("Some tiles failed. Run it again to fetch only those.")


if __name__ == "__main__":
    main()
