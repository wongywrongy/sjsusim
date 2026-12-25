"""Download the City of San José open data layers for an area.

    python pipeline/city_layers/fetch.py                                   campus
    python pipeline/city_layers/fetch.py --area tower_lawn --bbox W S E N  another area, lon/lat
    ... --only meters bike_racks      some layers    --force   download again    --dry-run   count records, download nothing

Standard library only. What the server sent (kept fields only, see layers.py) is cached in data/cache/city_layers/<area>/,
so running it again downloads only what is missing. Writes city_<layer>.json, small and in a fixed order: to data/raw/ for
campus, to data/cache/areas/<area>/raw/ for every other area.

Coordinates are asked for as NAD83 longitude and latitude (EPSG:4269), like fetch_street_trees.py. They are not in the
game's frame yet: register.py measures the offset.
Source: City of San José Open Data, https://data.sanjoseca.gov
"""
import argparse
import datetime
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layers import LAYERS, SERVICE  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
USER_AGENT = "campus-geodata-pipeline/0.1"          # generic on purpose: nothing personal leaves this machine
CAMPUS = (-121.8892, 37.3304, -121.8728, 37.3413)   # the box in docs/DATA_ACCESS.md
PAGE = 1000
EMPTY = {"", "<Null>", "null", "None"}


def ask(layer_id, box, **extra):
    q = {"where": "1=1", "geometry": ",".join("%.7f" % v for v in box), "geometryType": "esriGeometryEnvelope", "inSR": 4269,
         "outSR": 4269, "spatialRel": "esriSpatialRelIntersects", **extra}
    url = "%s/%d/query?%s" % (SERVICE, layer_id, urllib.parse.urlencode(q))
    for n in range(4):
        time.sleep(1)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=120) as r:
                data = json.loads(r.read().decode("utf-8"))
            if "error" in data:
                raise OSError(str(data["error"])[:300])
            return data
        except (OSError, ValueError) as e:
            if n == 3:
                raise
            print("    retry %d: %s" % (n + 1, e))
            time.sleep(3 * 2 ** n)


def download(layer_id, fields, geometry, box):
    feats, offset = {}, 0
    while True:
        d = ask(layer_id, box, outFields=",".join(["OBJECTID"] + fields), returnGeometry=str(geometry).lower(), f="geojson",
                orderByFields="OBJECTID", resultOffset=offset, resultRecordCount=PAGE)
        got = d["features"]
        for f in got:
            feats[f["properties"]["OBJECTID"]] = f
        more = d.get("exceededTransferLimit") or (d.get("properties") or {}).get("exceededTransferLimit")
        if not got or (len(got) < PAGE and not more):
            return [feats[k] for k in sorted(feats)]
        offset += len(got)


def clean(key, v):
    """Empty values go; dates become YYYY-MM-DD."""
    if isinstance(v, str):
        v = v.strip()
        return None if v in EMPTY else v
    if v is not None and (key.endswith("DATE") or key == "LASTUPDATE"):
        return (datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=v)).strftime("%Y-%m-%d")
    return v


def rounded(c):
    return round(c, 7) if isinstance(c, float) else [rounded(x) for x in c]     # 1 cm


def trim(f):
    p = {k: clean(k, v) for k, v in f["properties"].items()}
    out = {"id": p.pop("OBJECTID"), **{k: v for k, v in p.items() if v is not None}}
    g = f.get("geometry")
    if g:
        c = g["coordinates"]
        out["at" if g["type"] == "Point" else g["type"]] = rounded(c[:2] if g["type"] == "Point" else c)
    return out


def raw_dir(area):
    return ROOT / "data" / "raw" if area == "campus" else ROOT / "data" / "cache" / "areas" / area / "raw"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    tmp.replace(path)


def count(box, only=None):
    """{layer: number of records} without downloading them."""
    return {n: ask(LAYERS[n][0], box, returnCountOnly="true", f="json")["count"] for n in (only or LAYERS)}


def fetch(area="campus", box=CAMPUS, only=None, force=False):
    cache = ROOT / "data" / "cache" / "city_layers" / area
    done = {}
    for name in only or LAYERS:
        layer_id, fields, geometry = LAYERS[name]
        # The box is in the name, so a changed boundary never reuses the wrong download.
        page = cache / ("%s_%s.json" % (name, "_".join("%.5f" % v for v in box)))
        if force or not page.exists():
            write(page, json.dumps(download(layer_id, fields, geometry, box), sort_keys=True))
        feats = [trim(f) for f in json.loads(page.read_text(encoding="utf-8"))]
        head = {"box": list(box), "crs": "EPSG:4269", "source": "%s/%d" % (SERVICE, layer_id)}
        body = ",\n".join(json.dumps(f, ensure_ascii=False, sort_keys=True, separators=(",", ":")) for f in feats)
        out = raw_dir(area) / ("city_%s.json" % name)
        write(out, json.dumps(head, sort_keys=True)[:-1] + ', "records": [\n' + body + "\n]}\n")
        done[name] = len(feats)
        print("  %-15s %5d records  %4d KB" % (name, len(feats), out.stat().st_size // 1024))
    return done


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--area", default="campus")
    p.add_argument("--bbox", nargs=4, type=float, metavar=("W", "S", "E", "N"))
    p.add_argument("--only", nargs="+", choices=sorted(LAYERS))
    p.add_argument("--force", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    if a.area != "campus" and not a.bbox:
        p.error("--bbox is needed for an area other than campus")
    box = tuple(a.bbox or CAMPUS)
    print("%s: city layers in %s" % (a.area, box))
    if a.dry_run:
        for n, c in count(box, a.only).items():
            print("  %-15s %5d records" % (n, c))
    else:
        fetch(a.area, box, a.only, a.force)


if __name__ == "__main__":
    main()
