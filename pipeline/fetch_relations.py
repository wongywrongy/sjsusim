"""Fetch the geometry of the building relations that data/raw/buildings.json
lists without members (26 multipolygons) from the Overpass API, once.

    python pipeline/fetch_relations.py            # no-op if the raw file exists
    python pipeline/fetch_relations.py --force    # download again

Writes data/raw/building_relations.json (a new raw file; the existing raw
files are never touched). The pipeline itself never goes online: run.py only
reads the saved file.

OpenStreetMap data, ODbL. See credits/geodata.md.
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = RAW / "building_relations.json"

MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
# Generic client name on purpose: no personal or project details leave the machine.
USER_AGENT = "campus-geodata-pipeline/0.1"


def relation_ids():
    data = json.loads((RAW / "buildings.json").read_text(encoding="utf-8"))
    return sorted(e["id"] for e in data["elements"] if e["type"] == "relation" and "members" not in e)


def fetch(ids):
    query = "[out:json][timeout:90];relation(id:%s);out geom;" % ",".join(str(i) for i in ids)
    body = urllib.parse.urlencode({"data": query}).encode("utf-8")
    errors = []
    for attempt in range(2):
        for url in MIRRORS:
            try:
                req = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=120) as resp:
                    text = resp.read().decode("utf-8")
                data = json.loads(text)
                got = {e["id"] for e in data.get("elements", []) if e.get("type") == "relation"}
                missing = sorted(set(ids) - got)
                if missing:
                    raise ValueError("response is missing relations %s" % missing)
                if not all("members" in e for e in data["elements"]):
                    raise ValueError("response has relations without members")
                return url, text
            except (urllib.error.URLError, ValueError, TimeoutError, OSError) as exc:
                errors.append("%s: %s" % (url, exc))
                print("  failed: %s: %s" % (url, exc), file=sys.stderr)
        time.sleep(5)
    raise SystemExit("Overpass failed on every mirror:\n  " + "\n  ".join(errors))


def main():
    if OUT.exists() and "--force" not in sys.argv:
        print("exists, nothing to do: %s" % OUT)
        return
    ids = relation_ids()
    print("fetching %d relations from Overpass..." % len(ids))
    url, text = fetch(ids)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print("saved %s (%d bytes) from %s" % (OUT, len(text.encode("utf-8")), url))


if __name__ == "__main__":
    main()
