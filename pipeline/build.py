"""Raw OSM (+ compact lidar products in data/derived/, when present) -> public/data/.

Pure standard library, so `npm run data` works with any Python 3.9+ and no
packages. The heavy lidar work lives in pipeline/lidar/ and only runs with
`python pipeline/run.py --lidar`; its results are small files in data/derived/
that this module merges in.

Same input, same bytes: sorted keys, fixed rounding (coords.r), no timestamps,
no unseeded randomness, '\n' newlines, little-endian float32.
"""
import json
import math
import sys
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shared"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import coords  # noqa: E402

import geom  # noqa: E402
import osm  # noqa: E402
import rules  # noqa: E402

PUBLIC = ROOT / "public" / "data"
DERIVED = ROOT / "data" / "derived"
OVERRIDES = ROOT / "data" / "overrides" / "buildings.json"

ND_XZ = osm.ND_XZ   # 1 cm
ND_Y = 2            # 1 cm
LIDAR_SOURCE = "lidar:CA_SantaClaraCounty_2020_A20"

#: terrain cell size in meters
TERRAIN_CELL = 1.0
#: margin in meters added around (frame bbox U building footprints) to get the world box
WORLD_MARGIN = 10.0

#: published position of the Olympic Black Power Statue ("Victory Salute"); see pipeline/README.md
VICTORY_SALUTE_LATLON = (37.33556, -121.88250)

#: OSM trees carry no size, so they get these until lidar replaces them
OSM_TREE_HEIGHT = 9.0
OSM_TREE_CROWN_RADIUS = 3.0


def rxz(v):
    return coords.r(v, ND_XZ)


def ry(v):
    return coords.r(v, ND_Y)


# ----------------------------------------------------------------------------
# Deterministic JSON
# ----------------------------------------------------------------------------

def dumps(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_array(path, items):
    """A top-level JSON array, one element per line (small diffs, still valid JSON)."""
    write_text(path, "[\n" + ",\n".join(dumps(i) for i in items) + "\n]\n")


def ring_out(ring):
    return [[rxz(x), rxz(z)] for (x, z) in ring]


def polygon_out(poly):
    out = {"outer": ring_out(poly["outer"])}
    if poly.get("holes"):
        out["holes"] = [ring_out(h) for h in poly["holes"]]
    return out


# ----------------------------------------------------------------------------
# World box and terrain
# ----------------------------------------------------------------------------

def world_box(buildings):
    """(minX, minZ, maxX, maxZ) in whole meters: frame bbox U all footprints, plus a margin."""
    fb = coords._FRAME["bbox"]
    x0, z1 = coords.to_local(fb["minLat"], fb["minLon"])
    x1, z0 = coords.to_local(fb["maxLat"], fb["maxLon"])
    for b in buildings:
        bx0, bz0, bx1, bz1 = geom.polygons_bbox(b["polygons"])
        x0, z0, x1, z1 = min(x0, bx0), min(z0, bz0), max(x1, bx1), max(z1, bz1)
    return (math.floor(x0 - WORLD_MARGIN), math.floor(z0 - WORLD_MARGIN),
            math.ceil(x1 + WORLD_MARGIN), math.ceil(z1 + WORLD_MARGIN))


class Terrain:
    """Node-registered height grid: sample (ix, iz) sits at (minX + ix*cell, minZ + iz*cell).

    Row 0 is the north edge (smallest z). Heights are local Y (NAVD88 meters minus y0).
    """

    def __init__(self, min_x, min_z, cell, width, depth, heights, source):
        self.min_x, self.min_z, self.cell = float(min_x), float(min_z), float(cell)
        self.width, self.depth = int(width), int(depth)
        self.h = heights          # array('f') in local Y, or None when flat
        self.source = source

    @classmethod
    def flat(cls, box):
        x0, z0, x1, z1 = box
        w = int(round((x1 - x0) / TERRAIN_CELL)) + 1
        d = int(round((z1 - z0) / TERRAIN_CELL)) + 1
        return cls(x0, z0, TERRAIN_CELL, w, d, None, "flat")

    @classmethod
    def from_derived(cls, derived_dir, y0):
        """data/derived/terrain.bin (float32 LE, NAVD88 meters) + terrain.json sidecar, or None."""
        meta_p = derived_dir / "terrain.json"
        bin_p = derived_dir / "terrain.bin"
        if not (meta_p.exists() and bin_p.exists()):
            return None
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        a = array("f")
        a.frombytes(bin_p.read_bytes())
        if sys.byteorder != "little":
            a.byteswap()
        if len(a) != meta["width"] * meta["depth"]:
            raise ValueError("data/derived/terrain.bin does not match its sidecar")
        y0f = float(y0)
        h = array("f", (v - y0f for v in a))
        return cls(meta["minX"], meta["minZ"], meta["cell"], meta["width"], meta["depth"], h, "lidar")

    def at(self, x, z):
        if self.h is None:
            return 0.0
        fx = (x - self.min_x) / self.cell
        fz = (z - self.min_z) / self.cell
        fx = min(max(fx, 0.0), self.width - 1.0)
        fz = min(max(fz, 0.0), self.depth - 1.0)
        ix = min(int(fx), self.width - 2)
        iz = min(int(fz), self.depth - 2)
        tx = fx - ix
        tz = fz - iz
        w = self.width
        h = self.h
        i = iz * w + ix
        top = h[i] * (1.0 - tx) + h[i + 1] * tx
        bot = h[i + w] * (1.0 - tx) + h[i + w + 1] * tx
        return top * (1.0 - tz) + bot * tz

    def write(self, out_dir):
        n = self.width * self.depth
        a = self.h if self.h is not None else array("f", bytes(4 * n))
        lo = min(a) if n else 0.0
        hi = max(a) if n else 0.0
        b = array("f", a)
        if sys.byteorder != "little":
            b.byteswap()
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "terrain.bin").write_bytes(b.tobytes())
        meta = {
            "minX": coords.r(self.min_x, 3), "minZ": coords.r(self.min_z, 3), "cell": coords.r(self.cell, 3),
            "width": self.width, "depth": self.depth,
            "minY": coords.r(lo, 3), "maxY": coords.r(hi, 3), "source": self.source,
        }
        write_text(out_dir / "terrain.json", json.dumps(meta, sort_keys=True, allow_nan=False, indent=2) + "\n")
        return meta


# ----------------------------------------------------------------------------
# Buildings
# ----------------------------------------------------------------------------

def find_campus(areas):
    for a in areas:
        t = a["tags"]
        if t.get("amenity") == "university" and t.get("name") == rules.CAMPUS_OUTLINE_NAME and a["closed"]:
            ring = geom.clean_ring(a["points"])
            return osm.make_polygon(ring)
    raise SystemExit("campus outline (amenity=university, name=%r) not found in areas.json" % rules.CAMPUS_OUTLINE_NAME)


def attach_parts(buildings, areas):
    """building:part ways -> their parent building, by largest share of the part's area inside it."""
    index = [(geom.polygons_bbox(b["polygons"]), b) for b in buildings]
    attached = {}
    unattached = []
    for a in areas:
        if "building:part" not in a["tags"] or not a["closed"]:
            continue
        ring = geom.clean_ring(a["points"])
        if len(ring) < 3:
            continue
        poly = osm.make_polygon(ring)
        pb = geom.bbox(poly["outer"])
        best = None
        for bb, b in index:
            if not geom.bbox_overlap(pb, bb):
                continue
            frac = geom.overlap_fraction([poly], b["polygons"], target=100)
            if frac <= 0.0:
                continue
            key = (-frac, geom.polygons_area(b["polygons"]), b["id"])
            if best is None or key < best[0]:
                best = (key, b, frac)
        if best is None or best[2] < 0.5:
            unattached.append((a["id"], 0.0 if best is None else best[2]))
            continue
        attached.setdefault(best[1]["id"], []).append({"id": a["id"], "tags": a["tags"], "polygon": poly})
    for lst in attached.values():
        lst.sort(key=lambda p: int(p["id"][1:]))
    return attached, unattached


def part_record(part, parent_kind, parent_height):
    """OSM building:part -> manifest part. Heights are above the parent's baseY (OSM convention)."""
    t = part["tags"]
    h = rules.parse_number(t.get("height"))
    kind = t.get("building:part")
    kind = parent_kind if kind in (None, "yes") else kind
    if h is None:
        lv = rules.parse_levels(t)
        h = lv * rules.storey_height(kind) if lv else parent_height
    mh = rules.parse_number(t.get("min_height"))
    if mh is None:
        ml = rules.parse_number(t.get("building:min_level"))
        mh = ml * rules.storey_height(kind) if ml else 0.0
    if h is None or h <= mh:
        return None
    rec = {"footprint": polygon_out(part["polygon"]), "minHeight": ry(mh), "height": ry(h)}
    shape = rules.ROOF_SHAPE_FROM_TAG.get((t.get("roof:shape") or "").lower())
    if shape:
        rec["roof"] = shape
    return rec


def base_y(polys, terrain):
    """Lowest ground along the outline, so generated walls never float above the terrain."""
    if terrain.h is None:
        return 0.0
    lo = None
    for p in polys:
        for ring in [p["outer"]] + list(p.get("holes") or []):
            for (x, z) in geom.densify_ring(ring, 2.0):
                y = terrain.at(x, z)
                if lo is None or y < lo:
                    lo = y
    return lo if lo is not None else 0.0


def make_entry(b, campus_poly, parts, terrain, lidar):
    tags = b["tags"]
    bid = b["id"]
    polys = b["polygons"]
    kind = tags.get("building") or "yes"
    area = geom.polygons_area(polys)
    cx, cz = geom.polygons_centroid(polys)
    in_campus = geom.overlap_fraction(polys, [campus_poly], target=64) >= 0.5
    tier = "landmark" if bid in rules.LANDMARK_IDS else ("campus" if in_campus else "backdrop")
    levels = rules.parse_levels(tags)
    sources = ["osm:%s" % bid]
    qa = {}

    # ---- height: OSM height, else levels, else building:part, else default ----
    osm_h = rules.parse_number(tags.get("height"))
    if osm_h is not None and osm_h <= 0:
        osm_h = None
    part_tops = [rules.parse_number(p["tags"].get("height")) for p in parts]
    part_tops = [h for h in part_tops if h]
    if osm_h is not None:
        height, hsrc = osm_h, "osm:height"
        qa["osmHeight"] = ry(osm_h)
    elif levels:
        height, hsrc = levels * rules.storey_height(kind), "osm:levels"
    elif part_tops:
        height, hsrc = max(part_tops), "building:part"
    else:
        height, hsrc = rules.default_height(kind, area), "default"

    # ---- roof from tags (lidar replaces it below) ----
    shape = rules.ROOF_SHAPE_FROM_TAG.get((tags.get("roof:shape") or "").lower())
    roof = {"shape": shape or "flat"}
    guess_style = rules.pick_style(bid, tags, kind, area, height, in_campus, tier)
    if shape is None and guess_style == "house":
        roof = {"shape": "gabled"}
    y_base = base_y(polys, terrain)

    # ---- lidar: wall top, roof shape, roof levels ----
    lidar_parts = []
    L = lidar.get(bid) if lidar else None
    if L:
        qa["lidarPoints"] = int(L.get("points", 0))
        if L.get("height") is not None:
            qa["lidarHeight"] = ry(L["height"])
        if L.get("builtAfterLidar"):
            qa["builtAfterLidar"] = True
        if L.get("use"):
            height, hsrc = L["height"], "lidar"
            sources.append(LIDAR_SOURCE)
            r = L.get("roof") or {}
            if r.get("shape"):
                roof = {"shape": r["shape"]}
                if r.get("ridgeHeight") is not None:
                    roof["ridgeHeight"] = ry(r["ridgeHeight"])
                if r.get("ridgeAzimuthDeg") is not None:
                    roof["ridgeAzimuthDeg"] = coords.r(r["ridgeAzimuthDeg"], 1)
            lidar_parts = L.get("parts") or []

    # ---- pitched roof without a measured ridge: assume a pitch along the long axis ----
    if roof["shape"] in ("gabled", "hipped") and "ridgeHeight" not in roof:
        pts = [q for p in polys for q in p["outer"]]
        long_side, short_side, az = geom.min_area_rect(pts)
        rise = min(math.tan(math.radians(rules.DEFAULT_PITCH_DEG)) * short_side / 2.0, 3.0)
        roof["ridgeHeight"] = ry(height + rise)
        roof["ridgeAzimuthDeg"] = coords.r(az, 1)

    style = rules.pick_style(bid, tags, kind, area, height, in_campus, tier)
    material = rules.pick_material(bid, tags, style, roof["shape"])

    entry = {
        "id": bid,
        "name": tags.get("name") or None,
        "kind": kind,
        "tier": tier,
        "campus": in_campus,
        "anchor": [rxz(cx), ry(y_base), rxz(cz)],
        "footprint": [polygon_out(p) for p in polys],
        "baseY": ry(y_base),
        "height": ry(height),
        "heightSource": hsrc,
        "levels": levels,
        "roof": roof,
        "material": material,
        "collision": {"type": "none"} if kind == "roof" else {"type": "footprint"},
        "sources": sources,
    }
    out_parts = []
    for p in parts:
        rec = part_record(p, kind, height)
        if rec:
            out_parts.append(rec)
    if out_parts:
        sources.append("osm:building:part")
    for p in lidar_parts:
        out_parts.append(p)
    if out_parts:
        entry["parts"] = out_parts
    if qa:
        entry["qa"] = qa
    return entry


def deep_merge(base, patch):
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            deep_merge(base[k], v)
        else:
            base[k] = v
    return base


def apply_overrides(entries, messages):
    """data/overrides/buildings.json: {id: {field: value}}. Dicts merge deeply, lists replace."""
    if not OVERRIDES.exists():
        return 0
    data = json.loads(OVERRIDES.read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in entries}
    n = 0
    for bid in sorted(data):
        patch = data[bid]
        if bid.startswith("_") or not isinstance(patch, dict):
            continue
        e = by_id.get(bid)
        if e is None:
            messages.append("override for unknown building id %s ignored" % bid)
            continue
        deep_merge(e, json.loads(json.dumps(patch)))
        if "height" in patch and "heightSource" not in patch:
            e["heightSource"] = "override"
        if "override" not in e["sources"]:
            e["sources"].append("override")
        if "baseY" in patch and "anchor" not in patch:
            e["anchor"][1] = e["baseY"]
        n += 1
    return n


# ----------------------------------------------------------------------------
# Paths, areas, points, trees
# ----------------------------------------------------------------------------

def is_plaza(w):
    t = w["tags"]
    return w["closed"] and t.get("highway") == "pedestrian" and t.get("area") == "yes"


def build_paths(ways):
    out = []
    for w in ways:
        if is_plaza(w) or len(w["points"]) < 2:
            continue
        t = w["tags"]
        f = {
            "id": w["id"], "kind": t["highway"], "width": coords.r(rules.path_width(t), 2),
            "points": ring_out(w["points"]), "tags": t,
        }
        if t.get("name"):
            f["name"] = t["name"]
        if t.get("surface"):
            f["surface"] = t["surface"]
        out.append(f)
    return out


def is_indoor(tags):
    return "indoor" in tags or "room" in tags


def build_areas(areas, ways, building_ids, messages):
    out = []
    skipped = {"building": 0, "building:part": 0, "indoor": 0, "unknown": 0, "degenerate": 0}
    items = [(a, False) for a in areas] + [(w, True) for w in ways if is_plaza(w)]
    for a, from_ways in items:
        t = a["tags"]
        if not from_ways:
            if "building:part" in t:
                skipped["building:part"] += 1
                continue
            if "building" in t or a["id"] in building_ids:
                skipped["building"] += 1
                continue
            if is_indoor(t):
                skipped["indoor"] += 1
                continue
        kind = rules.area_kind(t)
        if kind is None:
            skipped["unknown"] += 1
            messages.append("area %s has no usable kind: %s" % (a["id"], sorted(t)))
            continue
        f = {"id": a["id"], "kind": kind, "tags": t}
        if t.get("name"):
            f["name"] = t["name"]
        if "barrier" in t or not a["closed"]:
            if len(a["points"]) < 2:
                skipped["degenerate"] += 1
                continue
            f["line"] = True
            f["polygon"] = {"outer": ring_out(a["points"])}
        else:
            ring = geom.clean_ring(a["points"])
            if len(ring) < 3 or abs(geom.area_ccw_up(ring)) < 0.01:
                skipped["degenerate"] += 1
                continue
            f["polygon"] = polygon_out(osm.make_polygon(ring))
        out.append(f)
    out.sort(key=lambda f: int(f["id"][1:]))
    return out, skipped


def build_points(points, terrain, statue):
    out = []
    for p in points:
        t = p["tags"]
        if t.get("natural") == "tree":
            continue
        f = {"id": p["id"], "kind": rules.point_kind(t), "x": p["x"], "y": ry(terrain.at(p["x"], p["z"])),
             "z": p["z"], "tags": t}
        if t.get("name"):
            f["name"] = t["name"]
        out.append(f)
    out.append(statue)
    return out


def victory_salute(terrain, derived_dir):
    """The Olympic Black Power Statue is not in the OSM extract, so it is added here.

    Position: the published coordinates, replaced by the lidar-confirmed spot when
    data/derived/statue.json exists (written by the lidar stage).
    """
    lat, lon = VICTORY_SALUTE_LATLON
    x, z = coords.to_local(lat, lon)
    tags = {
        "artwork_type": "statue",
        "artist_name": "Rigo 23",
        "name": "Victory Salute",
        "alt_name": "Olympic Black Power Statue",
        "subject": "Tommie Smith and John Carlos, 1968 Olympics",
        "tourism": "artwork",
        "source:position": "published coordinates 37.33556,-121.88250 (approximate)",
    }
    p = derived_dir / "statue.json"
    if p.exists():
        s = json.loads(p.read_text(encoding="utf-8"))
        if s.get("found"):
            x, z = s["x"], s["z"]
            tags["source:position"] = "lidar (USGS CA_SantaClaraCounty_2020_A20), near published 37.33556,-121.88250"
            tags["height"] = "%.1f" % s["height"]
            tags["position:confidence"] = s.get("confidence", "medium")
    x, z = rxz(x), rxz(z)
    return {"id": "victory_salute", "kind": "statue", "name": "Victory Salute",
            "x": x, "y": ry(terrain.at(x, z)), "z": z, "tags": tags}


def build_trees(points, terrain, derived_dir, messages):
    """Lidar trees when data/derived/trees.json exists; OSM trees that no lidar tree explains are kept."""
    osm_trees = [p for p in points if p["tags"].get("natural") == "tree"]
    out = []
    p = derived_dir / "trees.json"
    lidar_trees = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    for t in lidar_trees:
        rec = {"x": rxz(t["x"]), "y": ry(terrain.at(t["x"], t["z"])), "z": rxz(t["z"]),
               "height": ry(t["height"]), "crownRadius": ry(t["crownRadius"]), "source": t.get("source", "lidar")}
        if t.get("species"):
            rec["species"] = t["species"]
        out.append(rec)
    kept = 0
    for o in osm_trees:
        near = False
        for t in lidar_trees:
            if (t["x"] - o["x"]) ** 2 + (t["z"] - o["z"]) ** 2 <= max(2.5, t["crownRadius"]) ** 2:
                near = True
                break
        if near:
            continue
        rec = {"x": o["x"], "y": ry(terrain.at(o["x"], o["z"])), "z": o["z"],
               "height": OSM_TREE_HEIGHT, "crownRadius": OSM_TREE_CROWN_RADIUS, "source": "osm"}
        if o["tags"].get("leaf_type") == "broadleaved":
            rec["species"] = "broadleaf_medium"
        out.append(rec)
        kept += 1
    out.sort(key=lambda t: (t["x"], t["z"], t["height"]))
    return out, len(osm_trees), kept


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

def load_lidar_buildings(derived_dir):
    p = derived_dir / "buildings.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def build(out_dir=PUBLIC, derived_dir=DERIVED, quiet=False):
    messages = []
    buildings, problems = osm.load_buildings()
    messages.extend(problems)
    areas = osm.load_areas()
    ways = osm.load_ways()
    points = osm.load_points()
    y0 = coords.Y0

    box = world_box(buildings)
    terrain = Terrain.from_derived(derived_dir, y0) or Terrain.flat(box)
    lidar = load_lidar_buildings(derived_dir)
    campus_poly = find_campus(areas)
    parts, unattached = attach_parts(buildings, areas)

    entries = [make_entry(b, campus_poly, parts.get(b["id"], []), terrain, lidar) for b in buildings]
    n_over = apply_overrides(entries, messages)

    out_dir.mkdir(parents=True, exist_ok=True)
    write_text(out_dir / "manifest.json",
               '{"buildings":[\n' + ",\n".join(dumps(e) for e in entries)
               + '\n],"version":1,"y0":' + dumps(coords.r(y0, 3)) + "}\n")
    tmeta = terrain.write(out_dir)
    paths = build_paths(ways)
    write_array(out_dir / "paths.json", paths)
    area_feats, skipped = build_areas(areas, ways, {b["id"] for b in buildings}, messages)
    write_array(out_dir / "areas.json", area_feats)
    statue = victory_salute(terrain, derived_dir)
    point_feats = build_points(points, terrain, statue)
    write_array(out_dir / "points.json", point_feats)
    trees, n_osm_trees, n_osm_kept = build_trees(points, terrain, derived_dir, messages)
    write_array(out_dir / "trees.json", trees)

    stats = {
        "buildings": len(entries),
        "byTier": count(e["tier"] for e in entries),
        "byHeightSource": count(e["heightSource"] for e in entries),
        "byRoof": count(e["roof"]["shape"] for e in entries),
        "byStyle": count(e["material"]["style"] for e in entries),
        "campusFlag": sum(1 for e in entries if e["campus"]),
        "withParts": sum(1 for e in entries if e.get("parts")),
        "osmPartsAttached": sum(len(v) for v in parts.values()),
        "osmPartsUnattached": [u[0] for u in unattached],
        "overridesApplied": n_over,
        "paths": len(paths), "areas": len(area_feats), "areasSkipped": skipped,
        "areasByKind": count(f["kind"] for f in area_feats),
        "points": len(point_feats), "pointsByKind": count(f["kind"] for f in point_feats),
        "trees": len(trees), "treesBySource": count(t["source"] for t in trees),
        "treesBySpecies": count(t.get("species", "(none)") for t in trees),
        "osmTrees": n_osm_trees, "osmTreesKept": n_osm_kept,
        "terrain": tmeta, "y0": y0, "worldBox": list(box),
        "statue": {"x": statue["x"], "y": statue["y"], "z": statue["z"], "source": statue["tags"]["source:position"]},
        "messages": messages,
    }
    if not quiet:
        print_stats(stats)
    return stats


def count(it):
    c = {}
    for v in it:
        c[v] = c.get(v, 0) + 1
    return dict(sorted(c.items(), key=lambda kv: (-kv[1], str(kv[0]))))


def print_stats(s):
    print("buildings: %d   (campus flag: %d, with parts: %d)" % (s["buildings"], s["campusFlag"], s["withParts"]))
    print("  by tier:         %s" % s["byTier"])
    print("  by heightSource: %s" % s["byHeightSource"])
    print("  by roof shape:   %s" % s["byRoof"])
    print("  by style:        %s" % s["byStyle"])
    print("  OSM building:part attached: %d, unattached: %d %s"
          % (s["osmPartsAttached"], len(s["osmPartsUnattached"]), s["osmPartsUnattached"]))
    print("  overrides applied: %d" % s["overridesApplied"])
    print("paths: %d   areas: %d (skipped %s)   points: %d" % (s["paths"], s["areas"], s["areasSkipped"], s["points"]))
    print("trees: %d %s (OSM trees: %d, kept: %d)" % (s["trees"], s["treesBySource"], s["osmTrees"], s["osmTreesKept"]))
    t = s["terrain"]
    print("terrain: %s, %d x %d cells of %g m, origin (%g, %g), Y %g..%g, y0 = %g m NAVD88"
          % (t["source"], t["width"], t["depth"], t["cell"], t["minX"], t["minZ"], t["minY"], t["maxY"], s["y0"]))
    print("statue: %s" % s["statue"])
    for m in s["messages"]:
        print("  note: %s" % m)


if __name__ == "__main__":
    build()
