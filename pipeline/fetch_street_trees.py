"""Fetch the City of San José street-tree inventory for the world box, once.

    python pipeline/fetch_street_trees.py            # no-op if the raw file exists
    python pipeline/fetch_street_trees.py --force    # download again

Writes data/raw/sanjose_street_trees.geojson (a new raw file). The pipeline itself never goes
online: the lidar stage only reads the saved file, and skips the inventory if it is missing.

Source: City of San José Open Data, "Street Tree" (Enterprise GIS), license CC BY
(https://data.sanjoseca.gov/dataset/street-tree). See credits/geodata.md.

The layer is stored in NAD83 / California zone 3 (ftUS). Coordinates are requested as NAD83
latitude and longitude (EPSG:4269), a pure projection inverse with no datum shift, which is
the same convention the lidar uses. The server pages are merged into one FeatureCollection,
sorted by OBJECTID, one feature per line; nothing else is changed.
"""
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "sanjose_street_trees.geojson"
LAYER = "https://geo.sanjoseca.gov/server/rest/services/OPN/OPN_OpenDataService/MapServer/510"
# Generic client name on purpose: no personal or project details leave the machine.
USER_AGENT = "campus-geodata-pipeline/0.1"
#: lon/lat envelope: the world box of the pipeline plus a small margin
ENVELOPE = (-121.8892, 37.3304, -121.8728, 37.3413)
PAGE = 1000


def fetch_page(offset):
    params = {
        "where": "1=1",
        "geometry": ",".join("%.6f" % v for v in ENVELOPE),
        "geometryType": "esriGeometryEnvelope",
        "inSR": "4269",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "*",
        "outSR": "4269",
        "orderByFields": "OBJECTID",
        "resultOffset": str(offset),
        "resultRecordCount": str(PAGE),
        "f": "geojson",
    }
    url = LAYER + "/query?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "features" not in data:
        raise ValueError("unexpected response: %s" % str(data)[:300])
    return data


def main(argv):
    if OUT.exists() and "--force" not in argv:
        print("%s exists; use --force to download again" % OUT.relative_to(ROOT))
        return 0
    features = []
    offset = 0
    try:
        while True:
            data = fetch_page(offset)
            got = data["features"]
            features.extend(got)
            print("  offset %d: %d features" % (offset, len(got)))
            more = data.get("exceededTransferLimit") or (data.get("properties") or {}).get("exceededTransferLimit")
            if not got or (len(got) < PAGE and not more):
                break
            offset += len(got)
    except (urllib.error.URLError, ValueError, TimeoutError, OSError) as exc:
        print("download failed: %s" % exc, file=sys.stderr)
        return 1
    seen = {}
    for f in features:
        seen[f["properties"]["OBJECTID"]] = f
    feats = [seen[k] for k in sorted(seen)]
    head = {
        "type": "FeatureCollection",
        "name": "City of San Jose Street Trees (layer 510), clipped to lon/lat envelope %s, NAD83 (EPSG:4269)" % (ENVELOPE,),
        "source": LAYER,
        "license": "CC BY (City of San Jose Open Data, https://data.sanjoseca.gov/dataset/street-tree)",
    }
    body = ",\n".join(json.dumps(f, ensure_ascii=False, sort_keys=True, separators=(",", ":")) for f in feats)
    text = json.dumps(head, ensure_ascii=False, sort_keys=True)[:-1] + ',"features":[\n' + body + "\n]}\n"
    json.loads(text)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("wrote %s: %d trees, %d bytes" % (OUT.relative_to(ROOT), len(feats), OUT.stat().st_size))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
