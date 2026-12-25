"""Download the map data the nav graphs are built from, once, into data/raw/nav_osm.json.

    python tools/nav/fetch.py            # no-op if the file exists
    python tools/nav/fetch.py --force    # download again

One Overpass query: the project box (shared/frame.json) plus 60 m, every way with its node ids, every tagged node on
them, and the turn restrictions. build.py never goes online; it only reads the saved file.

OpenStreetMap data, ODbL. See credits/nav.md.
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared"))
import coords  # noqa: E402

OUT = ROOT / "data" / "raw" / "nav_osm.json"
MARGIN = 60.0

MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
# Generic client name on purpose: no personal or project details leave the machine.
USER_AGENT = "campus-geodata-pipeline/0.1"


def bbox():
    """(south, west, north, east) of the project box plus MARGIN meters."""
    b = json.loads((ROOT / "shared" / "frame.json").read_text(encoding="utf-8"))["bbox"]
    x0, z0 = coords.to_local(b["maxLat"], b["minLon"])
    x1, z1 = coords.to_local(b["minLat"], b["maxLon"])
    n, w = coords.to_latlon(x0 - MARGIN, z0 - MARGIN)
    s, e = coords.to_latlon(x1 + MARGIN, z1 + MARGIN)
    return s, w, n, e


def query():
    return (
        "[out:json][timeout:180][bbox:%.6f,%.6f,%.6f,%.6f];(" % bbox()
        + 'way["highway"];'
        + 'way["building"];relation["building"]["type"="multipolygon"];'
        + 'way["amenity"~"^(parking|parking_space)$"];relation["amenity"="parking"];'
        + 'way["barrier"];way["area:highway"];way["railway"];way["public_transport"];'
        + 'node["highway"];node["crossing"];node["kerb"];node["entrance"];node["door"];node["barrier"];'
        + 'node["amenity"="parking_entrance"];node["public_transport"];node["traffic_calming"];node["railway"];'
        + 'relation["type"="restriction"];'
        + ");(._;>;);out body;"
    )


def fetch(q):
    body = urllib.parse.urlencode({"data": q}).encode("utf-8")
    errors = []
    for attempt in range(2):
        for url in MIRRORS:
            try:
                req = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=240) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if data.get("remark"):
                    raise ValueError("Overpass did not finish: %s" % data["remark"])
                if len(data["elements"]) < 3000:
                    raise ValueError("suspiciously few elements: %d" % len(data["elements"]))
                return url, data
            except (urllib.error.URLError, ValueError, TimeoutError, OSError) as exc:
                errors.append("%s: %s" % (url, exc))
                print("  failed: %s: %s" % (url, exc), file=sys.stderr)
        time.sleep(20)
    raise SystemExit("Overpass failed on every mirror:\n  " + "\n  ".join(errors))


def main():
    if OUT.exists() and "--force" not in sys.argv:
        return print("exists, nothing to do: %s" % OUT)
    q = query()
    print("Overpass query:\n  %s" % q)
    url, data = fetch(q)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    OUT.write_text(text, encoding="utf-8", newline="\n")
    kinds = {}
    for e in data["elements"]:
        kinds[e["type"]] = kinds.get(e["type"], 0) + 1
    print("saved %s: %s, %.2f MB, data as of %s, from %s" % (
        OUT.name, kinds, len(text.encode("utf-8")) / 1e6, data["osm3s"]["timestamp_osm_base"], url))


if __name__ == "__main__":
    main()
