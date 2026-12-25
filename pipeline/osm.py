"""Read data/raw/*.json (Overpass JSON, lat/lon) into local-meter features.

Pure standard library. The only lat/lon conversion is shared/coords.py.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shared"))
import coords  # noqa: E402

import geom  # noqa: E402

RAW = ROOT / "data" / "raw"

#: decimals kept for horizontal coordinates in generated files (1 cm)
ND_XZ = 2


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def local(pt):
    x, z = coords.to_local(pt["lat"], pt["lon"])
    return (coords.r(x, ND_XZ), coords.r(z, ND_XZ))


def local_ring(geometry):
    return geom.clean_ring([local(p) for p in geometry])


def local_line(geometry):
    return geom.clean_line([local(p) for p in geometry])


def make_polygon(outer, holes=()):
    """Orient to the shared contract: outer CCW seen from above, holes CW, rings open."""
    poly = {"outer": geom.orient(outer, ccw_up=True)}
    hs = [geom.orient(h, ccw_up=False) for h in holes if len(h) >= 3]
    if hs:
        poly["holes"] = hs
    return poly


def assemble_relation(rel):
    """Multipolygon relation (out geom) -> list of polygons, one per outer ring."""
    outers = []
    inners = []
    for m in rel["members"]:
        if m["type"] != "way" or "geometry" not in m:
            continue
        g = m["geometry"]
        if g[0] != g[-1]:
            raise ValueError("relation %s: member way %s is not a closed ring; ring stitching is not implemented"
                             % (rel["id"], m.get("ref")))
        ring = local_ring(g)
        if len(ring) < 3:
            continue
        role = m.get("role") or "outer"
        if role == "inner":
            inners.append((m["ref"], ring))
        else:
            outers.append((m["ref"], ring))
    outers.sort(key=lambda t: t[0])
    inners.sort(key=lambda t: t[0])
    holes_for = {ref: [] for ref, _ in outers}
    dropped = []
    for iref, iring in inners:
        cx, cz, _ = geom.ring_centroid_area(iring)
        home = None
        for oref, oring in outers:
            if geom.point_in_ring(cx, cz, oring) or geom.point_in_ring(iring[0][0], iring[0][1], oring):
                home = oref
                break
        if home is None:
            dropped.append(iref)
        else:
            holes_for[home].append(iring)
    polys = [make_polygon(oring, holes_for[oref]) for oref, oring in outers]
    return polys, dropped


def load_buildings():
    """-> list of {id, osm_type, osm_id, tags, polygons}; sorted by (type, id)."""
    data = read_json(RAW / "buildings.json")["elements"]
    rel_path = RAW / "building_relations.json"
    rel_geom = {}
    if rel_path.exists():
        for e in read_json(rel_path)["elements"]:
            if e["type"] == "relation":
                rel_geom[e["id"]] = e
    out = []
    problems = []
    for e in data:
        if e["type"] == "way":
            ring = local_ring(e["geometry"])
            if len(ring) < 3:
                problems.append("w%d: fewer than 3 vertices, skipped" % e["id"])
                continue
            polys = [make_polygon(ring)]
            bid = "w%d" % e["id"]
        elif e["type"] == "relation":
            bid = "r%d" % e["id"]
            src = e if "members" in e else rel_geom.get(e["id"])
            if src is None:
                problems.append("%s: no geometry (run python pipeline/fetch_relations.py)" % bid)
                continue
            polys, dropped = assemble_relation(src)
            if dropped:
                problems.append("%s: inner rings outside every outer ring, dropped: %s" % (bid, dropped))
            if not polys:
                problems.append("%s: no outer ring" % bid)
                continue
        else:
            continue
        out.append({"id": bid, "osm_type": e["type"], "osm_id": e["id"], "tags": dict(e["tags"]), "polygons": polys})
    out.sort(key=lambda b: (b["osm_type"] != "way", b["osm_id"]))
    return out, problems


def load_ways():
    data = read_json(RAW / "ways.json")["elements"]
    out = []
    for e in data:
        g = e["geometry"]
        out.append({
            "id": "w%d" % e["id"], "osm_id": e["id"], "tags": dict(e["tags"]),
            "points": local_line(g), "closed": g[0] == g[-1] and len(g) > 3,
        })
    out.sort(key=lambda w: w["osm_id"])
    return out


def load_areas():
    data = read_json(RAW / "areas.json")["elements"]
    out = []
    for e in data:
        g = e["geometry"]
        out.append({
            "id": "w%d" % e["id"], "osm_id": e["id"], "tags": dict(e["tags"]),
            "points": local_line(g), "closed": g[0] == g[-1] and len(g) > 3,
        })
    out.sort(key=lambda w: w["osm_id"])
    return out


def load_points():
    data = read_json(RAW / "points.json")["elements"]
    out = []
    for e in data:
        x, z = local(e)
        out.append({"id": "n%d" % e["id"], "osm_id": e["id"], "tags": dict(e["tags"]), "x": x, "z": z})
    out.sort(key=lambda p: p["osm_id"])
    return out
