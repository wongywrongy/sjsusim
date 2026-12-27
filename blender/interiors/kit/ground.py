"""Where the outdoor ground has to go while an interior is loaded: under the building's footprint and under its ground floor rooms.
An interior's outline is drawn on a straight grid and can reach a few meters past the wall; there the lawn has to stay, or you
look through a hole at the sky. Needs shapely, like the pipeline."""
import json
import os
import sys

from shapely.geometry import Polygon, box
from shapely.ops import unary_union

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def _json(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return json.load(f)


def _world(data, entry):
    """Grid to world, read off the outline, which stands in both files corner by corner."""
    (a, b), (A, B) = data["outline"][:2], entry["outline"][:2]
    for flip in (1, -1):
        g = lambda p: complex(p[0] - a[0], flip * (p[1] - a[1]))
        r = complex(B[0] - A[0], B[1] - A[1]) / g(b)
        w = lambda p: (A[0] + (r * g(p)).real, A[1] + (r * g(p)).imag)
        if all(abs(complex(*w(p)) - complex(*q)) < 0.15 for p, q in zip(data["outline"], entry["outline"])):
            return w
    raise ValueError("%s: outline and index entry disagree" % entry["id"])


def _solid(p):
    """The same area as polygons without holes: cut in two through the first hole until none is left."""
    if p.geom_type != "Polygon":
        return []
    if not p.interiors:
        return [p]
    x0, y0, x1, y1 = p.bounds
    x = Polygon(p.interiors[0]).centroid.x
    halves = [p.intersection(box(x0 - 1, y0 - 1, x, y1 + 1)), p.intersection(box(x, y0 - 1, x1 + 1, y1 + 1))]
    return [q for h in halves for g in getattr(h, "geoms", [h]) for q in _solid(g)]


def rings(entry, manifest=None):
    """World rings to cut, or None when that is the whole outline."""
    data = _json("public", *entry["data"].split("/"))
    buildings = (manifest or _json("public", "data", "manifest.json"))["buildings"]
    house = next(b for b in buildings if b["id"] == entry["id"])
    w = _world(data, entry)
    keep = [Polygon(f["outer"], f.get("holes") or []).buffer(0.05) for f in house["footprint"]]  # courtyards keep their ground
    keep += [Polygon([w(p) for p in r["ring"]]).buffer(0.05) for r in data["rooms"] if r["lo"] < 1.5]
    whole = Polygon(entry["outline"]).buffer(0)
    cut = whole.intersection(unary_union(keep))
    if whole.area - cut.area < 0.5:
        return None
    parts = [q for p in getattr(cut, "geoms", [cut]) for q in _solid(p) if q.area > 0.5]
    out = [[[round(x, 2), round(z, 2)] for x, z in p.simplify(0.02).exterior.coords[:-1]] for p in parts]
    return sorted(out)


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(ROOT, "blender"))
    from interiors.kit.interior import dump

    with open(sys.argv[1], encoding="utf-8") as f:
        index = json.load(f)
    manifest = _json("public", "data", "manifest.json")
    for e in index["buildings"]:
        cut = rings(e, manifest)
        if cut:
            e["ground"] = cut
    dump(index, sys.argv[1])
