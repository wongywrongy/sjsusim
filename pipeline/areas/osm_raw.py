"""OpenStreetMap for an area: the same five raw files campus has, asked from the Overpass API once.

download() saves what the server sent for the whole work box in <area cache>/osm/ (the ground is bridged under every building). own() writes <area raw>/ from it without the buildings and points that
belong to a higher area. Roads and ground polygons stay whole here; border.py cuts them after the build.
Campus is never asked again: its files in data/raw/ are the ones the project started with.
"""
import json
import sys
import time
import urllib.parse
import urllib.request

import areas as cfg

import osm

MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
           "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
USER_AGENT = "campus-geodata-pipeline/0.1"          # generic on purpose: nothing personal leaves this machine
#: file -> Overpass selectors. Read off the campus files: for the campus box they give the same elements (checked 2026-12-25)
QUERIES = {
    "buildings": ['way["building"]', 'relation["building"]'],
    "ways": ['way["highway"]'],
    "areas": ['way["building:part"]', 'way["landuse"]', 'way["leisure"]', 'way["amenity"]', 'way["barrier"]', 'way["natural"]'],
    "points": ['node["amenity"]', 'node["highway"="street_lamp"]', 'node["natural"]', 'node["tourism"]', 'node["historic"]'],
}


def query(name, box, out="geom", date=None):
    west, south, east, north = box
    b = "(%.6f,%.6f,%.6f,%.6f)" % (south, west, north, east)
    head = "[out:json][timeout:120]%s;" % ('[date:"%s"]' % date if date else "")
    return "%s(%s);out %s;" % (head, "".join(q + b + ";" for q in QUERIES[name]), "body" if out == "geom" and name == "points" else out)


def ask(text):
    body = urllib.parse.urlencode({"data": text}).encode("utf-8")
    errors = []
    for n in range(2):
        for url in MIRRORS:
            time.sleep(1 + 5 * n)
            try:
                with urllib.request.urlopen(urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT}), timeout=180) as r:
                    data = json.loads(r.read().decode("utf-8"))
                if "remark" in data:                    # Overpass reports a timeout this way, with status 200
                    raise ValueError(data["remark"][:200])
                return data
            except (OSError, ValueError) as e:
                errors.append("%s: %s" % (url, str(e)[:160]))
                print("    failed: " + errors[-1], file=sys.stderr)
    raise SystemExit("Overpass failed on every server:\n  " + "\n  ".join(errors))


def count(box):
    """{file: number of elements} without downloading them."""
    return {n: int(ask(query(n, box, "count"))["elements"][0]["tags"]["total"]) for n in QUERIES}


def files(area):
    return {n: area.cache / "osm" / (n + ".json") for n in QUERIES}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)


def download(area, log=print):
    for name, path in files(area).items():
        if not path.exists():
            data = ask(query(name, area.ask_box()))
            data["elements"].sort(key=lambda e: (e["type"], e["id"]))
            write(path, data)
        log("  %-10s %5d elements" % (name, len(json.loads(path.read_text(encoding="utf-8"))["elements"])))


def shape(e):
    """The element's rings or points in world meters."""
    if e["type"] == "node":
        return [[osm.local(e)]]
    if e["type"] == "relation":
        return [osm.local_line(m["geometry"]) for m in e["members"] if m["type"] == "way" and m.get("role") != "inner" and "geometry" in m]
    return [osm.local_line(e["geometry"])]


def own(area, all_areas, log=print):
    """Leave out what a higher area owns, and what does not touch this one (a polygon boundary is smaller than its box)."""
    rep = {}
    for name, path in files(area).items():
        data = json.loads(path.read_text(encoding="utf-8"))
        keep = []
        for e in data["elements"]:
            who = cfg.owner(all_areas, shape(e))
            whole = name == "ways" or (name == "areas" and "building:part" not in e["tags"])
            if who is area or (whole and area.touches(shape(e))):
                keep.append(e)
        rep[name] = {"kept": len(keep), "ofAHigherArea": len(data["elements"]) - len(keep)}
        data["elements"] = keep
        write(area.raw / (name + ".json"), data)
        log("  %-10s %5d kept, %4d belong to another area" % (name, len(keep), rep[name]["ofAHigherArea"]))
    return rep
