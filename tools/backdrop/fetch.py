"""Download the raw files the backdrop is built from, about 83 MB. They are not in git (data/raw/.gitignore).

    .venv\\Scripts\\python.exe -I -X utf8 tools/backdrop/fetch.py                # downloads what is missing
    .venv\\Scripts\\python.exe -I -X utf8 tools/backdrop/fetch.py dem imagery    # these sources only
    .venv\\Scripts\\python.exe -I -X utf8 tools/backdrop/fetch.py osm --force    # again, over the old file
    .venv\\Scripts\\python.exe -I -X utf8 tools/backdrop/fetch.py --check        # no download, only compare
    ... --to some/folder                                                     # somewhere else than data/raw
    ... --latest                                                             # OpenStreetMap as it is today

Only needed to rebuild: the game reads public/data/backdrop/, which is in git. The build (build.py) never goes online.

After a download every file is compared with raw_files.json, the fingerprints of what the shipped files were built from.
If all are the same, build.py gives the shipped bytes. OpenStreetMap is asked for its state at that time (OSM_DATE);
the other three only offer their current state, so they can change. A build from changed files works, but its result
has to be looked at again. After that, `--check --record` stores the new fingerprints.

| Name    | File                              | Source and license                                              |
|---------|-----------------------------------|-----------------------------------------------------------------|
| osm     | backdrop_osm.json                 | OpenStreetMap through the Overpass API, ODbL                    |
| dem     | backdrop_dem_near.tif, _far.tif   | USGS 3DEP elevation, public domain                              |
| imagery | backdrop_imagery_near.png, _far   | USGS "Imagery Only" tiles (NAIP, Landsat), public domain        |
| trees   | backdrop_street_trees.csv         | City of San Jose Open Data, Street Tree layer, CC BY            |
"""
import hashlib
import io
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"      # --to changes it
RECORD = Path(__file__).resolve().parent / "raw_files.json"
sys.path.insert(0, str(ROOT / "shared"))
import coords  # noqa: E402

# Generic client name on purpose: no personal or project details leave the machine.
USER_AGENT = "campus-geodata-pipeline/0.1"

#: city box, local meters: about 2 km beyond the detailed area on every side
CITY = (-2380.0, -2570.0, 2820.0, 2460.0)
#: horizon box, degrees (west, south, east, north): both mountain ranges that can be seen from campus
FAR = (-122.42, 36.98, -121.36, 37.72)


def city_bbox_deg():
    """(south, west, north, east) of CITY."""
    lat_s, lon_w = coords.to_latlon(CITY[0], CITY[3])
    lat_n, lon_e = coords.to_latlon(CITY[2], CITY[1])
    return lat_s, lon_w, lat_n, lon_e


def get(url, data=None, timeout=300, tries=4, pause=8):
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last = exc
            print("  try %d failed: %s" % (attempt + 1, exc), file=sys.stderr)
            time.sleep(pause * (attempt + 1))
    raise SystemExit("download failed: %s: %s" % (url[:160], last))


# ---------------------------------------------------------------- OpenStreetMap

OVERPASS = "https://overpass-api.de/api/interpreter"
#: The state of the map the shipped files were built from (`osm3s.timestamp_osm_base` of that download).
OSM_DATE = "2026-12-25T04:40:29Z"


def overpass_query(latest=False):
    s, w, n, e = city_bbox_deg()
    roads = ("motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|service|pedestrian|road|busway"
             "|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link")
    return (
        "[out:json][timeout:240][maxsize:1073741824]%s[bbox:%.5f,%.5f,%.5f,%.5f];(" % ("" if latest else '[date:"%s"]' % OSM_DATE, s, w, n, e)
        + 'way["building"];relation["building"]["type"="multipolygon"];'
        + 'way["building:part"];relation["building:part"]["type"="multipolygon"];'
        + 'way["highway"~"^(%s)$"];' % roads
        + 'way["railway"~"^(rail|light_rail|tram)$"];'
        + 'way["natural"];relation["natural"]["type"="multipolygon"];'
        + 'way["waterway"];'
        + 'way["landuse"];relation["landuse"]["type"="multipolygon"];'
        + 'way["leisure"];relation["leisure"]["type"="multipolygon"];'
        + 'way["amenity"~"^(parking|school|university|college|hospital|grave_yard)$"];'
        + 'way["man_made"];node["natural"="tree"];'
        + ");out geom;"
    )


def fetch_osm(force):
    out = RAW / "backdrop_osm.json"
    if out.exists() and not force:
        return print("exists: %s" % out.name)
    query = overpass_query("--latest" in sys.argv)
    print("Overpass query:\n  %s" % query)
    body = get(OVERPASS, urllib.parse.urlencode({"data": query}).encode("utf-8"), timeout=400, tries=2, pause=30)
    data = json.loads(body)
    if data.get("remark"):
        raise SystemExit("Overpass did not finish: %s\nIf it is the date it cannot do, --latest asks for today's map." % data["remark"])
    if len(data["elements"]) < 5000:
        raise SystemExit("suspiciously few elements: %d" % len(data["elements"]))
    out.write_bytes(body)
    print("wrote %s: %d elements, %.1f MB, data as of %s" % (
        out.name, len(data["elements"]), len(body) / 1e6, data["osm3s"]["timestamp_osm_base"]))


# ---------------------------------------------------------------- USGS elevation

DEM = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"


def export_dem(name, west, south, east, north, width, height, force):
    """Square pixels in degrees of latitude times cos(lat) would need a projection, so the export stays in plain
    lon/lat with the same step both ways; build.py resamples through shared/coords.py."""
    out = RAW / name
    if out.exists() and not force:
        return print("exists: %s" % name)
    params = {
        "bbox": "%.6f,%.6f,%.6f,%.6f" % (west, south, east, north), "bboxSR": "4326", "imageSR": "4326",
        "size": "%d,%d" % (width, height), "format": "tiff", "pixelType": "F32", "noDataInterpretation": "esriNoDataMatchAny",
        "interpolation": "RSP_BilinearInterpolation", "f": "image",
    }
    body = get(DEM + "?" + urllib.parse.urlencode(params), timeout=300)
    if body[:4] not in (b"II*\0", b"MM\0*"):
        raise SystemExit("%s: the server did not return a TIFF: %r" % (name, body[:200]))
    out.write_bytes(body)
    print("wrote %s: %.1f MB" % (name, len(body) / 1e6))


def fetch_dem(force):
    s, w, n, e = city_bbox_deg()
    pad = 0.004
    w, s, e, n = w - pad, s - pad, e + pad, n + pad
    step = 0.00006   # about 6.7 m north-south, 5.3 m east-west
    nx, ny = math.ceil((e - w) / step), math.ceil((n - s) / step)
    export_dem("backdrop_dem_near.tif", w, s, w + nx * step, s + ny * step, nx, ny, force)
    w, s, e, n = FAR
    step = 0.0005    # about 55 m north-south, 44 m east-west
    nx, ny = round((e - w) / step), round((n - s) / step)
    export_dem("backdrop_dem_far.tif", w, s, w + nx * step, s + ny * step, nx, ny, force)


# ---------------------------------------------------------------- USGS imagery

TILE = "https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/%d/%d/%d"


def tile_xy(lat, lon, z):
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n
    return x, y


def fetch_tiles(name, west, south, east, north, z, force):
    """Stitch cached map tiles into one PNG plus a small JSON with its Web Mercator placement."""
    out = RAW / (name + ".png")
    if out.exists() and not force:
        return print("exists: %s" % out.name)
    from PIL import Image
    x0, y0 = (math.floor(v) for v in tile_xy(north, west, z))
    x1, y1 = (math.floor(v) for v in tile_xy(south, east, z))
    nx, ny = x1 - x0 + 1, y1 - y0 + 1
    print("%s: %d x %d tiles at zoom %d" % (name, nx, ny, z))
    sheet = Image.new("RGB", (nx * 256, ny * 256))
    for ty in range(ny):
        for tx in range(nx):
            body = get(TILE % (z, y0 + ty, x0 + tx), timeout=60)
            sheet.paste(Image.open(io.BytesIO(body)).convert("RGB"), (tx * 256, ty * 256))
            time.sleep(0.05)
    sheet.save(out, optimize=True)
    meta = {"zoom": z, "tileX0": x0, "tileY0": y0, "tilesX": nx, "tilesY": ny, "tileSize": 256,
            "projection": "Web Mercator tile grid", "source": TILE % (z, 0, 0)}
    (RAW / (name + ".json")).write_text(json.dumps(meta, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print("wrote %s: %dx%d, %.1f MB" % (out.name, sheet.width, sheet.height, out.stat().st_size / 1e6))


def fetch_imagery(force):
    s, w, n, e = city_bbox_deg()
    fetch_tiles("backdrop_imagery_near", w, s, e, n, 16, force)
    fetch_tiles("backdrop_imagery_far", FAR[0], FAR[1], FAR[2], FAR[3], 11, force)


# ---------------------------------------------------------------- City of San Jose street trees

TREES = "https://geo.sanjoseca.gov/server/rest/services/OPN/OPN_OpenDataService/MapServer/510/query"
TREE_FIELDS = ("OBJECTID", "NAMESCIENTIFIC", "TRUNKDIAM", "HEIGHT", "CONDITION", "VACANTSITE")


def fetch_trees(force):
    out = RAW / "backdrop_street_trees.csv"
    if out.exists() and not force:
        return print("exists: %s" % out.name)
    s, w, n, e = city_bbox_deg()
    rows = {}
    offset = 0
    while True:
        params = {
            "where": "1=1", "geometry": "%.6f,%.6f,%.6f,%.6f" % (w, s, e, n), "geometryType": "esriGeometryEnvelope",
            "inSR": "4269", "outSR": "4269", "spatialRel": "esriSpatialRelIntersects", "outFields": ",".join(TREE_FIELDS),
            "orderByFields": "OBJECTID", "resultOffset": offset, "resultRecordCount": 1000, "f": "geojson",
        }
        page = json.loads(get(TREES + "?" + urllib.parse.urlencode(params), timeout=120))
        feats = page.get("features")
        if feats is None:
            raise SystemExit("unexpected answer: %s" % str(page)[:300])
        for f in feats:
            if not f.get("geometry"):
                continue
            p = f["properties"]
            lon, lat = f["geometry"]["coordinates"][:2]
            clean = lambda v: "" if v is None else str(v).replace(",", " ").replace("\n", " ").strip()
            rows[p["OBJECTID"]] = "%.7f,%.7f,%s" % (lat, lon, ",".join(clean(p.get(k)) for k in TREE_FIELDS[1:]))
        print("  offset %d: %d" % (offset, len(feats)))
        if not feats:
            break
        offset += len(feats)
        time.sleep(0.2)
    head = ("# City of San Jose Open Data, Street Tree (layer 510), CC BY, https://data.sanjoseca.gov/dataset/street-tree\n"
            "# lat,lon are NAD83. Columns other than lat, lon and objectid are as published.\n"
            "objectid,lat,lon,species,trunk_diameter_in,height_ft,condition,vacant\n")
    out.write_text(head + "".join("%s,%s\n" % (k, rows[k]) for k in sorted(rows)), encoding="utf-8", newline="\n")
    print("wrote %s: %d trees, %.1f MB" % (out.name, len(rows), out.stat().st_size / 1e6))


# ---------------------------------------------------------------- are these the same files?

FILES = {
    "osm": ["backdrop_osm.json"], "dem": ["backdrop_dem_near.tif", "backdrop_dem_far.tif"],
    "imagery": ["backdrop_imagery_near.png", "backdrop_imagery_near.json", "backdrop_imagery_far.png", "backdrop_imagery_far.json"],
    "trees": ["backdrop_street_trees.csv"],
}


def fingerprint(path):
    """SHA-256 of what a file says, not of how it was packed: pixels of a PNG, map elements without the answer's header."""
    if path.suffix == ".png":
        from PIL import Image
        with Image.open(path) as im:
            body = ("%s %d %d " % (im.mode, *im.size)).encode() + im.tobytes()
    elif path.name == "backdrop_osm.json":
        elements = json.loads(path.read_bytes())["elements"]
        elements.sort(key=lambda e: (e["type"], e["id"]))
        body = json.dumps(elements, sort_keys=True, separators=(",", ":")).encode("utf-8")
    else:
        body = path.read_bytes()
    return hashlib.sha256(body).hexdigest()


def check(names, record):
    """Compare with raw_files.json. True if everything is there and the same."""
    known = json.loads(RECORD.read_text(encoding="utf-8")) if RECORD.exists() else {}
    same = True
    for f in (f for n in names for f in FILES[n]):
        if not (RAW / f).exists():
            print("  missing    %s" % f)
            same = False
            continue
        now = fingerprint(RAW / f)
        if record:
            known[f] = now
        same &= known.get(f) == now
        print("  %s %s" % ("same      " if known.get(f) == now else "DIFFERENT ", f))
    if record:
        RECORD.write_text(json.dumps(known, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print("wrote %s" % RECORD.name)
    elif not same:
        print("Not what the shipped files were built from: build.py will give a different result. Look at it before shipping.")
    return same


SOURCES = {"osm": fetch_osm, "dem": fetch_dem, "imagery": fetch_imagery, "trees": fetch_trees}


def main(argv):
    global RAW
    argv = list(argv)
    if "--to" in argv:
        i = argv.index("--to")
        RAW = Path(argv[i + 1]).resolve()
        RAW.mkdir(parents=True, exist_ok=True)
        del argv[i:i + 2]
    names = [a for a in argv if not a.startswith("-")] or list(SOURCES)
    unknown = [a for a in argv if a.startswith("-") and a not in ("--force", "--check", "--record", "--latest")]
    unknown += [n for n in names if n not in SOURCES]
    if unknown:
        raise SystemExit("unknown: %s. Sources are %s" % (", ".join(unknown), ", ".join(SOURCES)))
    if "--check" not in argv:
        for name in names:
            SOURCES[name]("--force" in argv)
    if not check(names, "--record" in argv) and "--check" in argv:
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
