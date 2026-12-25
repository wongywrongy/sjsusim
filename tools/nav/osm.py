"""Reads the saved map data and the project's own building outlines for the nav builders. Pure standard library."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared"))
import coords  # noqa: E402

from geo import in_poly, bounds  # noqa: E402

MARGIN = 60.0
STREETS = {
    "motorway": 9, "trunk": 8, "primary": 7, "primary_link": 6, "secondary": 6, "secondary_link": 5, "tertiary": 5,
    "tertiary_link": 4, "unclassified": 3, "residential": 3, "living_street": 2,
}
NO = ("no", "private_no", "none")
#: barriers no car passes, whatever they are tagged with
SOLID = ("bollard", "block", "chain", "jersey_barrier", "log", "cycle_barrier", "planter", "kissing_gate", "turnstile")


def load_json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class Map:
    """nodes: id -> (x, z). ntags: id -> tags. ways: id -> (node ids, tags). relations: raw list."""

    def __init__(self):
        raw = load_json("data/raw/nav_osm.json")
        self.nodes, self.ntags, self.ways, self.relations = {}, {}, {}, []
        for e in raw["elements"]:
            if e["type"] == "node":
                self.nodes[e["id"]] = coords.to_local(e["lat"], e["lon"])
                if e.get("tags"):
                    self.ntags[e["id"]] = e["tags"]
            elif e["type"] == "way":
                self.ways[e["id"]] = (e["nodes"], e.get("tags", {}))
            else:
                self.relations.append(e)
        b = load_json("shared/frame.json")["bbox"]
        x0, z0 = coords.to_local(b["maxLat"], b["minLon"])
        x1, z1 = coords.to_local(b["minLat"], b["maxLon"])
        self.box = (x0, z0, x1, z1)
        #: the graphs reach this far; whatever crosses it goes on outside the data
        self.edge = (x0 - MARGIN, z0 - MARGIN, x1 + MARGIN, z1 + MARGIN)
        self.paths = {p["id"]: p for p in load_json("public/data/paths.json")}
        self.areas = load_json("public/data/areas.json")
        self.overrides = load_json("tools/nav/overrides.json")
        self.buildings = []
        for e in load_json("public/data/manifest.json")["buildings"]:
            polys = [[[tuple(p) for p in f["outer"]]] + [[tuple(p) for p in h] for h in f.get("holes", [])] for f in e["footprint"]]
            self.buildings.append({
                "id": e["id"], "name": e["name"], "campus": e["campus"], "kind": e["kind"], "polys": polys,
                "style": e["material"].get("style"), "facade": e.get("facade") or {}, "anchor": e["anchor"],
                "open": e["material"].get("style") == "canopy", "model": bool((e.get("model") or {}).get("path")),
            })
        self.solid = [b for b in self.buildings if not b["open"]]

    def inside(self, p, margin=0.0):
        e = self.edge
        return e[0] - margin <= p[0] <= e[2] + margin and e[1] - margin <= p[1] <= e[3] + margin

    def line(self, way_id):
        return [self.nodes[n] for n in self.ways[way_id][0]]

    def building(self, bid):
        return next(b for b in self.buildings if b["id"] == bid)

    def blocks_cars(self, node):
        """Is there something on this node that keeps cars out?"""
        t = self.ntags.get(node, {})
        b = t.get("barrier")
        if b is None or b in ("kerb", "lift_gate", "swing_gate", "entrance", "toll_booth", "height_restrictor"):
            return False
        if b in SOLID:
            return True
        if b == "gate":
            return t.get("locked") == "yes" or not any(t.get(k) in ("yes", "permissive", "destination", "customers") for k in ("access", "motor_vehicle", "vehicle"))
        return False

    def cars(self, way_id):
        """Why cars may not use this way, or None when they may."""
        t = self.ways[way_id][1]
        k = t.get("highway")
        if k not in STREETS and k != "service":
            return "not a road"
        if t.get("area") == "yes":
            return "an area"
        if t.get("motor_vehicle") in NO or t.get("vehicle") in NO or t.get("motorcar") in NO:
            return "closed to cars"
        if t.get("access") in NO and t.get("motor_vehicle") is None:
            return "closed to cars"
        if t.get("service") == "emergency_access":
            return "emergency access only"
        if str(way_id) in self.overrides["closed"]:
            return self.overrides["closed"][str(way_id)]
        return None

    def below(self, way_id):
        """Tagged as a tunnel or a level under the ground."""
        t = self.ways[way_id][1]
        try:
            layer = float(t.get("layer", "0"))
        except ValueError:
            layer = 0.0
        return layer < 0 or t.get("tunnel") == "yes" or t.get("location") == "underground"

    def driven_through(self, way_id):
        """A driveway that dips under a building and comes out in the open again at both ends."""
        nodes, t = self.ways[way_id]
        if t.get("highway") != "service" or not self.below(way_id):
            return False
        return all(any(w != way_id and x.get("highway") and end in ids and not self.below(w) for w, (ids, x) in self.ways.items()) for end in (nodes[0], nodes[-1]))

    def underground(self, way_id):
        return self.below(way_id) and not self.driven_through(way_id)

    def passage(self, way_id):
        """A way the map says goes through or under a building in the open."""
        t = self.ways[way_id][1]
        return t.get("tunnel") == "building_passage" or t.get("covered") in ("yes", "arcade", "colonnade") or self.driven_through(way_id)


def clip(pts, box):
    """Parts of a line inside a box: [(points, starts at the line's own start, ends at its own end)]."""
    parts, cur, start = [], [], True

    def inside(p):
        return box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]

    def cut(a, b):
        t0, t1 = 0.0, 1.0
        d = (b[0] - a[0], b[1] - a[1])
        for i in (0, 1):
            if abs(d[i]) < 1e-12:
                if not box[i] <= a[i] <= box[i + 2]:
                    return None
                continue
            u, v = sorted(((box[i] - a[i]) / d[i], (box[i + 2] - a[i]) / d[i]))
            t0, t1 = max(t0, u), min(t1, v)
        return (t0, t1) if t1 - t0 > 1e-9 else None

    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        t = cut(a, b)
        if t is None:
            if cur:
                parts.append((cur, start, False))
                cur = []
            continue
        # keep the line's own points bit for bit: their owners look them up again
        p = a if t[0] <= 1e-9 else (a[0] + (b[0] - a[0]) * t[0], a[1] + (b[1] - a[1]) * t[0])
        q = b if t[1] >= 1 - 1e-9 else (a[0] + (b[0] - a[0]) * t[1], a[1] + (b[1] - a[1]) * t[1])
        if not cur:
            cur, start = [p], i == 0 and t[0] <= 1e-9
        cur.append(q)
        if t[1] < 1 - 1e-9:
            parts.append((cur, start, False))
            cur = []
    if cur:
        parts.append((cur, start, True))
    return parts
