"""City layers and Overture buildings into the lists that pipeline/build.py writes. Standard library only, never online.

Two calls, both for build.py:

    from city_layers import merge as city
    buildings.extend(city.buildings(box, buildings, messages))        # right after box = world_box(buildings)
    area_feats, point_feats, trees, city_rep = city.merge(entries, area_feats, point_feats, trees, terrain, paths, messages)

Reads RAW/city_placed.json (made by place.py), RAW/city_overture.json (made by overture.py), RAW/city_heritage_trees.json and
seen.json. A missing file means: nothing to add, one line in `messages`. Never raises on data, never changes `entries`.

Who wins when OSM and the city have the same thing: OSM keeps its id and tags, the city or the photo gives the position.
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (ROOT / "shared", ROOT / "pipeline"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import coords  # noqa: E402

import geom  # noqa: E402
import rules  # noqa: E402

#: folder of the city_*.json files; another area or the selftest points it elsewhere
RAW = ROOT / "data" / "raw"
#: what the photo shows, checked by eye (campus only: it names OSM ids)
SEEN = HERE / "seen.json"

DATUM = (-1.16, -0.55)     # as in place.py
SAME_LAMP = 3.0            # m: a city lamp post this close to an OSM lamp is that lamp
SAME_LIGHT = 1.5           # m: the same for the tall lamps over the road
SAME_RACK = 8.0            # m: city racks are street addresses, so they are loose
SAME_DOCK = 30.0
SAME_TREE = 3.0
WALK_CLEAR = 1.2           # m kept free on both sides of a walkway's middle line
WALKS = ("footway", "path", "pedestrian", "cycleway")
#: OSM furniture that may be nudged out of the walking line (lamps only move when the city or the photo says so)
NUDGE = ("bench", "waste_basket", "post_box", "bike_rack", "information", "recycling")


def read(path, messages, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        messages.append("city layers: no %s, %s left out" % (Path(path).name, what))
    except (OSError, ValueError) as exc:
        messages.append("city layers: %s not read (%s), %s left out" % (Path(path).name, str(exc)[:80], what))
    return None


def buildings(box, have, messages):
    """Overture buildings that lie in `box` and touch none of `have`, as osm.load_buildings() gives them."""
    data = read(RAW / "city_overture.json", messages, "Overture buildings")
    if not data:
        return []
    taken = [(geom.polygons_bbox(b["polygons"]), b["polygons"]) for b in have]
    out = []
    for r in data["buildings"]:
        polys = [{k: ([[tuple(q) for q in h] for h in v] if k == "holes" else [tuple(q) for q in v]) for k, v in p.items()}
                 for p in r["polygons"]]
        bb = geom.polygons_bbox(polys)
        if not (box[0] < bb[0] and box[1] < bb[1] and bb[2] < box[2] and bb[3] < box[3]):
            continue
        hit = next((True for tb, tp in taken if geom.bbox_overlap(bb, tb) and touches(polys, tp)), False)
        if hit:
            messages.append("city layers: %s left out, it overlaps a building of the map" % r["id"])
            continue
        taken.append((bb, polys))
        out.append({"id": r["id"], "osm_type": "overture", "osm_id": 0, "tags": dict(r["tags"]), "polygons": polys})
    return out


def touches(a, b):
    """Do two footprints overlap? Corners inside each other or walls that cross."""
    for p in a:
        for q in b:
            if any(geom.point_in_polygon(x, z, q) for x, z in p["outer"]) or any(geom.point_in_polygon(x, z, p) for x, z in q["outer"]):
                return True
            ea = list(zip(p["outer"], p["outer"][1:] + p["outer"][:1]))
            eb = list(zip(q["outer"], q["outer"][1:] + q["outer"][:1]))
            if any(geom._seg_intersect(s, t, u, v) for s, t in ea for u, v in eb):
                return True
    return False


def pairs(a, b, reach):
    """One-to-one, nearest first: index in a -> index in b."""
    near = sorted((math.hypot(p["x"] - q["x"], p["z"] - q["z"]), i, j) for i, p in enumerate(a) for j, q in enumerate(b)
                  if abs(p["x"] - q["x"]) < reach and abs(p["z"] - q["z"]) < reach)
    out, used = {}, set()
    for d, i, j in near:
        if d < reach and i not in out and j not in used:
            out[i] = j
            used.add(j)
    return out


class Walks:
    """Middle lines of the walkways, for `clear`: how far off the nearest one, and which way is out."""

    def __init__(self, paths):
        self.segs = [(a, b) for w in paths if w["kind"] in WALKS for a, b in zip(w["points"], w["points"][1:])]

    def near(self, x, z):
        best = (1e9, 0.0, 0.0)
        for a, b in self.segs:
            if min(a[0], b[0]) - 3 > x or max(a[0], b[0]) + 3 < x or min(a[1], b[1]) - 3 > z or max(a[1], b[1]) + 3 < z:
                continue
            dx, dz = b[0] - a[0], b[1] - a[1]
            n = dx * dx + dz * dz
            t = max(0.0, min(1.0, ((x - a[0]) * dx + (z - a[1]) * dz) / n)) if n else 0.0
            ox, oz = x - a[0] - t * dx, z - a[1] - t * dz
            d = math.hypot(ox, oz)
            if d < best[0]:
                best = (d, ox / d, oz / d) if d > 1e-6 else (0.0, -dz / math.sqrt(n), dx / math.sqrt(n)) if n else best
        return best


def merge(entries, area_feats, point_feats, trees, terrain, paths, messages):
    """-> (areas, points, trees, report). Lists that come in are not changed, except trees, whose entries change in place."""
    rep = {}
    data = read(RAW / "city_placed.json", messages, "lamps, meters, racks, docks, signals, curbs and sidewalks")
    if data:
        point_feats = merge_points(data["points"], entries, area_feats, point_feats, terrain, paths, rep)
        ids = {f["id"] for f in area_feats}
        new = [a for a in data["areas"] if a["id"] not in ids]
        area_feats = area_feats + sorted(new, key=lambda a: a["id"])
        for a in new:
            rep["areas:" + a["kind"]] = rep.get("areas:" + a["kind"], 0) + 1
    heritage_trees(trees, terrain, rep, messages)
    return area_feats, point_feats, trees, rep


def merge_points(city, entries, areas, points, terrain, paths, rep):
    seen = json.loads(SEEN.read_text(encoding="utf-8")) if SEEN.exists() else {}
    points = [dict(p, tags=dict(p["tags"])) for p in points if p["id"] not in seen.get("remove", {})]
    y = lambda p: p.update(y=coords.r(terrain.at(p["x"], p["z"]), 2))  # noqa: E731
    boxes = [(geom.polygons_bbox(e["footprint"]), e["footprint"]) for e in entries if e["collision"]["type"] != "none"]
    inside = lambda x, z: any(b[0] <= x <= b[2] and b[1] <= z <= b[3] and geom.point_in_polygons(x, z, f) for b, f in boxes)  # noqa: E731
    group = lambda rows, kind: [p for p in rows if p["kind"] == kind]  # noqa: E731
    drop = set()
    moved = []

    # Lamps: OSM keeps the id, the photo or else the city gives the place.
    lamps, posts, tall = group(points, "street_lamp"), group(city, "street_lamp"), group(city, "street_light")
    as_tall = pairs(lamps, tall, SAME_LIGHT)
    as_post = pairs(lamps, posts, SAME_LAMP)
    for i, p in enumerate(lamps):
        near = lambda q: math.hypot(p["x"] - q["x"], p["z"] - q["z"])  # noqa: B023,E731
        q = posts[as_post[i]] if i in as_post else None
        t = tall[as_tall[i]] if i in as_tall else None
        if t and (q is None or near(t) < near(q)):      # a tall road lamp that OSM only calls a lamp
            p["kind"] = "street_light"
            p["tags"] = {k: v for k, v in p["tags"].items() if k != "highway"}
            q = t
        if q:
            p["tags"] = {**q["tags"], **p["tags"]}
            p["x"], p["z"] = q["x"], q["z"]
            drop.add(q["id"])
            moved.append(p)
        if p["id"] in seen.get("move", {}):
            p["x"], p["z"] = seen["move"][p["id"]]
            moved.append(p)
    rep["lamps:alreadyInOsm"] = len({i for i in as_post} | {i for i in as_tall})

    # Racks and docks: OSM's places are surveyed on the spot, the city's are addresses. The city only adds.
    for kind, reach in (("bike_rack", SAME_RACK), ("bicycle_rental", SAME_DOCK)):
        have = group(points, kind)
        if kind == "bicycle_rental":        # some stations are mapped as an outline
            have = have + [dict(zip(("x", "z"), geom.ring_centroid_area(a["polygon"]["outer"])[:2])) for a in areas if a["kind"] == kind]
        n = 0
        for q in group(city, kind):
            if any(math.hypot(p["x"] - q["x"], p["z"] - q["z"]) < reach for p in have):
                drop.add(q["id"])
                n += 1
        rep[kind + ":alreadyInOsm"] = n

    walks = Walks(paths)
    for p in points:
        if p["kind"] in NUDGE and p["tags"].get("indoor") != "yes" and p["tags"].get("level", "0") == "0":
            d, ox, oz = walks.near(p["x"], p["z"])
            if d < WALK_CLEAR - 0.005:
                x, z = coords.r(p["x"] + ox * (WALK_CLEAR - d), 2), coords.r(p["z"] + oz * (WALK_CLEAR - d), 2)
                if not inside(x, z):
                    p["x"], p["z"] = x, z
                    moved.append(p)
                    rep["movedOutOfTheWalkingLine"] = rep.get("movedOutOfTheWalkingLine", 0) + 1
    for p in moved:
        y(p)
    rep["osmLampsMoved"] = len({p["id"] for p in moved if p["kind"] in ("street_lamp", "street_light")})
    rep["osmRemoved"] = sorted(seen.get("remove", {}))

    ids = {p["id"] for p in points}
    for q in sorted(city, key=lambda q: q["id"]):
        if q["id"] in drop or q["id"] in ids:
            continue
        if q["kind"] != "traffic_signals" and inside(q["x"], q["z"]):
            rep["inABuildingNow"] = rep.get("inABuildingNow", 0) + 1
            continue
        q = dict(q)
        y(q)
        points.append(q)
        rep["added:" + q["kind"]] = rep.get("added:" + q["kind"], 0) + 1
    return points


def heritage_trees(trees, terrain, rep, messages):
    data = read(RAW / "city_heritage_trees.json", messages, "heritage trees")
    if not data:
        return
    x0, z0, x1, z1 = terrain.box()
    here = fixed = 0
    for r in data["records"]:
        x, z = coords.to_local(r["at"][1], r["at"][0])
        x, z = x + DATUM[0], z + DATUM[1]
        if not (x0 < x < x1 and z0 < z < z1):
            continue
        here += 1
        key = rules.tree_species_key(r.get("SCIENTIFICNAME"))
        d, i = min(((math.hypot(t["x"] - x, t["z"] - z), i) for i, t in enumerate(trees)), default=(1e9, -1))
        if key and d < SAME_TREE:
            trees[i]["species"] = key
            fixed += 1
        else:
            messages.append("city layers: heritage tree %s (%s) at (%.0f, %.0f): %s" % (
                r["id"], r.get("COMMONNAME"), x, z, "no species key" if d < SAME_TREE else "nearest tree is %.0f m away, not changed" % d))
    rep["heritageTrees"] = here
    rep["heritageTreesCorrected"] = fixed
