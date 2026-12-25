"""Raw OSM (+ compact lidar products in data/derived/, when present) -> public/data/.

Pure standard library, so `npm run data` works with any Python 3.9+ and no
packages. The heavy lidar work lives in pipeline/lidar/ and only runs with
`python pipeline/run.py --lidar`; its results are files in data/derived/
that this module merges in:

    ground_1m.f32 + .json      -> terrain.bin / terrain.json (minus y0). It holds every second node of
                                  ground.npy, which is too large for git and is read only when this
                                  small file is missing
    buildings.json             -> height, roof, parts and qa of every manifest entry
    trees.json                 -> trees.json
    statue.json                -> the victory_salute point

Also merged here: data/building-specs/<id>.json (facade facts, as `facade`),
data/overrides/buildings.json (hand edits, last) and data/overrides/props.json
(copied to public/data/props.json).

Same input, same bytes: sorted keys, fixed rounding (coords.r), no timestamps,
no unseeded randomness, '\n' newlines, little-endian float32.
"""
import ast
import json
import math
import re
import struct
import sys
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shared"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import coords  # noqa: E402

import geom  # noqa: E402
import osm  # noqa: E402
import roadway  # noqa: E402
import rules  # noqa: E402
import specs  # noqa: E402
import structures  # noqa: E402
import terrain16  # noqa: E402
import tree_kinds  # noqa: E402

# Two other tracks keep their steps in their own folders here. The build runs without them, and says so.
try:
    from city_layers import merge as city  # noqa: E402
except Exception as exc:  # noqa: BLE001
    city, CITY_IMPORT = None, "%s: %s" % (type(exc).__name__, str(exc)[:160])
try:
    from city_photo import corrections as photo_fixes  # noqa: E402
except Exception as exc:  # noqa: BLE001
    photo_fixes, PHOTO_IMPORT = None, "%s: %s" % (type(exc).__name__, str(exc)[:160])

PUBLIC = ROOT / "public" / "data"
DERIVED = ROOT / "data" / "derived"
OVERRIDES = ROOT / "data" / "overrides" / "buildings.json"
PROPS_SRC = ROOT / "data" / "overrides" / "props.json"
SPECS_DIR = ROOT / "data" / "building-specs"
LANDMARKS_DIR = ROOT / "blender" / "landmarks"
#: Corrections to areas.json: ours first (checked against the aerial photo), the lead's last. Between the
#: two come the city layers and the corrections from the city photos, see build().
AREA_FIXES = (ROOT / "data" / "fixes" / "areas.json", ROOT / "data" / "overrides" / "areas.json")
CITY_LAYERS = True        # False: without pipeline/city_layers (lamps, signals, racks, curbs, sidewalks, Overture buildings)
PHOTO_FIXES = True        # False: without pipeline/city_photo/corrections.py (data/overrides/ground.json)

ND_XZ = osm.ND_XZ   # 1 cm
ND_Y = 2            # 1 cm
LIDAR_SOURCE = "lidar:CA_SantaClaraCounty_2020_A20"
LIDAR_NAME = "USGS 3DEP CA_SantaClaraCounty_2020_A20"

#: a lidar wall top lower than this above baseY is not taken as a building height (m)
MIN_LIDAR_HEIGHT = 1.5
#: parts thinner than this are left out (m)
MIN_PART = 0.3
#: a building with this share of its footprint inside a larger one is marked "inside:<id>" ...
NESTED_SHARE = 0.9
#: ... and a building whose footprint is covered to this share by such buildings is their duplicate
DUPLICATE_SHARE = 0.9
#: overall height of the Victory Salute statue in meters (22 ft, as published); the lidar only sees the heads
STATUE_HEIGHT_M = 6.7
#: an override of `height` moves the roof levels that stood within this distance (m) of the old height
HEIGHT_FOLLOW_BAND = 0.3
#: a prop this close to the statue point (m) is the statue's model
STATUE_PROP_REACH = 3.0

#: terrain cell size in meters
TERRAIN_CELL = 1.0
TERRAIN_STEPS = 100       # height steps per meter: the terrain that ships is in whole centimeters (terrain16.py)
TREE_RULE = True          # False: trees of unknown species keep their "broadleaf" key (tree_kinds.py)
TREE_FIXES = ROOT / "data" / "fixes" / "trees.json"
TREE_FIX_GAP = 1.0        # m: an added tree this close to one that is already there is left out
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
    write_text(path, ("[\n" + ",\n".join(dumps(i) for i in items) + "\n]\n") if items else "[]\n")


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


def read_npy(path):
    """Minimal .npy reader for the rasters of the lidar stage: 2D, little-endian float32, C order.

    -> (rows, columns, array('f')). No numpy needed.
    """
    data = Path(path).read_bytes()
    if data[:6] != b"\x93NUMPY":
        raise ValueError("%s is not a .npy file" % path)
    if data[6] == 1:
        hlen, off = struct.unpack("<H", data[8:10])[0], 10
    else:
        hlen, off = struct.unpack("<I", data[8:12])[0], 12
    head = ast.literal_eval(data[off:off + hlen].decode("latin-1"))
    shape = tuple(head.get("shape", ()))
    if head.get("descr") != "<f4" or head.get("fortran_order") or len(shape) != 2:
        raise ValueError("%s: expected a 2D little-endian float32 array in C order, got %r" % (path, head))
    a = array("f")
    a.frombytes(data[off + hlen:])
    if sys.byteorder != "little":
        a.byteswap()
    if len(a) != shape[0] * shape[1]:
        raise ValueError("%s: %d values, expected %d x %d" % (path, len(a), shape[0], shape[1]))
    return shape[0], shape[1], a


def read_f32(path, width, depth):
    """Raw little-endian float32 values, depth * width of them. -> (rows, columns, array('f'))."""
    a = array("f")
    a.frombytes(Path(path).read_bytes())
    if sys.byteorder != "little":
        a.byteswap()
    if len(a) != width * depth:
        raise ValueError("%s: %d values, expected %d x %d" % (path, len(a), depth, width))
    return depth, width, a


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
    def from_ground(cls, derived_dir, y0):
        """The lidar ground raster -> the game terrain, or None when data/derived/ has no raster.

        data/derived/ground_1m.f32 holds NAVD88 meters on a 1 m node grid: every second node of
        ground.npy (0.5 m). ground.npy is not in git, so the small file is the one that is read;
        ground.npy is the fallback and gives the same values. The terrain is the raster minus y0,
        rounded to the millimeter (so the file compresses).
        """
        if (derived_dir / "ground_1m.json").exists() and (derived_dir / "ground_1m.f32").exists():
            meta = json.loads((derived_dir / "ground_1m.json").read_text(encoding="utf-8"))
            depth, width, a = read_f32(derived_dir / "ground_1m.f32", meta["width"], meta["depth"])
        elif (derived_dir / "ground.json").exists() and (derived_dir / "ground.npy").exists():
            meta = json.loads((derived_dir / "ground.json").read_text(encoding="utf-8"))
            depth, width, a = read_npy(derived_dir / "ground.npy")
            if (width, depth) != (meta["width"], meta["depth"]):
                raise ValueError("data/derived/ground.npy does not match its sidecar ground.json")
        else:
            return None
        step = int(round(TERRAIN_CELL / meta["cell"]))
        if step < 1 or abs(step * meta["cell"] - TERRAIN_CELL) > 1e-9:
            raise ValueError("ground raster cell %r does not divide the terrain cell %r" % (meta["cell"], TERRAIN_CELL))
        y0f = float(y0)
        h = array("f")
        for iz in range(0, depth, step):
            h.extend([round(v - y0f, 3) for v in a[iz * width:(iz + 1) * width:step]])
        w = len(range(0, width, step))
        d = len(range(0, depth, step))
        return cls(meta["minX"], meta["minZ"], TERRAIN_CELL, w, d, h, "lidar")

    def box(self):
        return (self.min_x, self.min_z, self.min_x + (self.width - 1) * self.cell, self.min_z + (self.depth - 1) * self.cell)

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

    def quantize(self, per_meter=TERRAIN_STEPS):
        """Round every height to a whole step (a centimeter). -> the heights in steps.

        Done once the ground has its final shape and before anything takes a height from it, so
        points and trees stand on exactly the ground that ships. Doing it twice changes nothing.
        """
        if self.h is None:
            return [0] * (self.width * self.depth)
        q = [int(round(v * per_meter)) for v in self.h]
        self.h = array("f", [v / per_meter for v in q])
        return q

    def write(self, out_dir):
        """terrain.json, terrain.bin (Float32) and terrain16.bin (the same heights, a twelfth of the size)."""
        n = self.width * self.depth
        q = self.quantize()
        a = self.h if self.h is not None else array("f", bytes(4 * n))
        lo = min(a) if n else 0.0
        hi = max(a) if n else 0.0
        b = array("f", a)
        if sys.byteorder != "little":
            b.byteswap()
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "terrain.bin").write_bytes(b.tobytes())
        packed = terrain16.pack(q, self.width, self.depth, TERRAIN_STEPS)
        (out_dir / "terrain16.bin").write_bytes(packed)
        self.packed_bytes = len(packed)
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


def part_min_height(tags, kind):
    mh = rules.parse_number(tags.get("min_height"))
    if mh is None:
        ml = rules.parse_number(tags.get("building:min_level"))
        mh = ml * rules.storey_height(kind) if ml else 0.0
    return max(mh, 0.0)


def part_records(parts, parent_kind, parent_height, L, rel):
    """OSM building:part volumes and lidar roof levels -> manifest parts.

    Heights are above the parent's baseY. `L` is the building's lidar record when its numbers
    are used (else None); `rel` turns one of its absolute elevations into meters above baseY.

    - An OSM part keeps its outline and its min_height; its top is the lidar roof level over it
      when there is one, else its height / building:levels tags. An OSM part that holds several
      lidar roof levels ("split") is replaced by those levels.
    - What the OSM parts leave uncovered comes from the lidar as "remainder" pieces, cut into
      their roof levels too; on a pitched building the remainder carries the building's roof shape.
    - A flat-roofed building without OSM parts is cut into its lidar roof levels (minHeight 0;
      together they cover the footprint), plus rooftop boxes (minHeight = the roof they stand on).
    -> (records, any from OSM, any from lidar)
    """
    out = []
    items = (L.get("parts") or []) if L else []
    by_osm = {it["osmId"]: it for it in items if it.get("osmId")}
    from_osm = from_lidar = False
    for part in parts:
        t = part["tags"]
        kind = t.get("building:part")
        kind = parent_kind if kind in (None, "yes") else kind
        mh = part_min_height(t, kind)
        shape = rules.ROOF_SHAPE_FROM_TAG.get((t.get("roof:shape") or "").lower())
        it = by_osm.get(part["id"])
        if it is not None and it.get("split"):
            # the lidar found several roof levels inside this outline: they follow below, in its place
            from_osm = True
            continue
        top = None
        if it is not None and it.get("topElev") is not None and rel(it["topElev"]) - mh >= MIN_PART:
            top = rel(it["topElev"])
            shape = it.get("roof") or shape
            from_lidar = True
        else:
            h = rules.parse_number(t.get("height"))
            if h is None:
                lv = rules.parse_levels(t)
                h = lv * rules.storey_height(kind) if lv else parent_height
            if h is not None and h - mh >= MIN_PART:
                top = h
        if top is None:
            continue
        rec = {"footprint": polygon_out(part["polygon"]), "minHeight": ry(mh), "height": ry(top)}
        if shape:
            rec["roof"] = shape
        out.append(rec)
        from_osm = True
    # one lidar level over the whole footprint is the building itself, not a part
    single_level = bool(L) and L.get("partsFrom") == "lidar" and L.get("levels") == 1
    for it in items:
        if it.get("osmId") or it.get("topElev") is None:
            continue
        top = rel(it["topElev"])
        if it.get("equipment"):
            mh = rel(it["baseElev"])
            if mh < MIN_PART:
                continue
        else:
            if single_level:
                continue
            mh = 0.0
        if top - mh < MIN_PART:
            continue
        rec = {"footprint": polygon_out(it["polygon"]), "minHeight": ry(mh), "height": ry(top)}
        if it.get("roof") and not it.get("equipment"):
            rec["roof"] = it["roof"]      # what is left of a pitched building keeps the building's roof
        out.append(rec)
        from_lidar = True
    return out, from_osm, from_lidar


def outline_ground(polys, terrain):
    """Terrain heights along the outline (every 2 m, holes included), sorted."""
    ys = []
    for p in polys:
        for ring in [p["outer"]] + list(p.get("holes") or []):
            for (x, z) in geom.densify_ring(ring, 2.0):
                ys.append(terrain.at(x, z))
    ys.sort()
    return ys


def base_y(polys, terrain):
    """Ground level of a building: the median terrain height along its outline.

    The median, not the lowest point: a light well, a loading ramp or a sunken court beside a wall
    (the Student Union has one 3.8 m deep) must not sink the whole building, its doors and its
    hand-made model. Where the ground dips below baseY the walls have to continue downwards.
    The app's placeholder boxes do that themselves (they look up the lowest ground along each
    ring); the facade kit and hand-made models cannot see the terrain, so reports/heights.md
    lists every building whose ground drops more than 1.5 m below baseY.
    """
    if terrain.h is None:
        return 0.0
    ys = outline_ground(polys, terrain)
    return median(ys) if ys else 0.0


def azimuth_out(deg):
    a = coords.r(deg % 180.0, 1)
    return 0.0 if a >= 180.0 else a


def make_entry(b, campus_poly, parts, terrain, lidar, y0, info):
    """One manifest entry. `info[id]` receives the unrounded numbers behind it, for reports/heights.md."""
    tags = b["tags"]
    bid = b["id"]
    polys = b["polygons"]
    kind = tags.get("building") or "yes"
    area = geom.polygons_area(polys)
    cx, cz = geom.polygons_centroid(polys)
    in_campus = geom.overlap_fraction(polys, [campus_poly], target=64) >= 0.5
    tier = "landmark" if bid in rules.LANDMARK_IDS else ("campus" if in_campus else "backdrop")
    levels = rules.parse_levels(tags)
    # A building the map lacks comes from Overture through pipeline/city_layers; that track measured its
    # height in the lidar and hands it over as the height tag.
    overture = b.get("osm_type") == "overture"
    sources = ["overture:%s" % bid] if overture else ["osm:%s" % bid]
    qa = {}
    y_base = base_y(polys, terrain)
    ground = outline_ground(polys, terrain) if terrain.h is not None else [0.0]

    def rel(elev):
        return elev - y0 - y_base

    # ---- height without lidar: OSM height, else levels, else building:part, else default ----
    osm_h = rules.parse_number(tags.get("height"))
    if osm_h is not None and osm_h <= 0:
        osm_h = None
    part_tops = [rules.parse_number(p["tags"].get("height")) for p in parts]
    part_tops = [h for h in part_tops if h]
    levels_h = levels * rules.storey_height(kind) if levels else None
    if osm_h is not None and overture:
        height, hsrc = osm_h, "lidar"
        qa["lidarHeight"] = ry(osm_h)
    elif osm_h is not None:
        height, hsrc = osm_h, "osm:height"
        qa["osmHeight"] = ry(osm_h)
    elif levels:
        height, hsrc = levels_h, "osm:levels"
    elif part_tops:
        height, hsrc = max(part_tops), "building:part"
    else:
        height, hsrc = rules.default_height(kind, area), "default"
    fallback = hsrc

    # ---- roof from tags (lidar replaces it below) ----
    shape = rules.ROOF_SHAPE_FROM_TAG.get((tags.get("roof:shape") or "").lower())
    roof = {"shape": shape or "flat"}
    guess_style = rules.pick_style(bid, tags, kind, area, height, in_campus, tier)
    if shape is None and guess_style == "house":
        roof = {"shape": "gabled"}

    # ---- lidar: wall top, roof shape, ridge ----
    rec = {"area": area, "osmTag": osm_h, "levels": levels, "levelsHeight": levels_h, "fallback": fallback,
           "eleTag": rules.parse_number(tags.get("ele")), "roofTopElev": None, "groundElev": None,
           "dip": y_base - ground[0], "rise": ground[-1] - y_base, "gone": False, "stepped": False,
           "lidarUsed": False, "wall": None, "roofTop": None, "top": None, "ridge": None, "why": "no lidar data",
           "roofMedian": None, "wallShare": None, "deck": False, "yard": None, "baseY0": y_base}
    info[bid] = rec
    L = lidar.get(bid) if lidar else None
    used = False
    if L:
        qa["lidarPoints"] = int(L.get("points", 0))
        if L.get("builtAfterLidar"):
            qa["builtAfterLidar"] = True
        rec["gone"] = bool(L.get("goneInLidar"))
        rec["stepped"] = bool(L.get("stepped"))
        rec["deck"] = bool(L.get("deck"))
        rec["yard"] = L.get("yardArea")
        wall = L.get("wallTopElev")
        # the number that corresponds to OSM's height tag: the top of the roof without masts and antennas
        roof_top = L.get("p90Elev", wall if wall is not None else L.get("unclassifiedTopElev"))
        if roof_top is not None and rel(roof_top) > 0:
            qa["lidarHeight"] = ry(rel(roof_top))
            rec["roofTop"] = rel(roof_top)
            rec["roofTopElev"] = roof_top
        rec["groundElev"] = L.get("groundElev")
        if wall is not None:
            rec["wall"] = rel(wall)
        if L.get("topElev") is not None:
            rec["top"] = rel(L["topElev"])
        if L.get("p50Elev") is not None:
            rec["roofMedian"] = rel(L["p50Elev"])
        rec["wallShare"] = L.get("wallShare")
        r = L.get("roof") or {}
        if r.get("ridgeElev") is not None:
            rec["ridge"] = rel(r["ridgeElev"])
        if not L.get("use"):
            rec["why"] = "lidar not used: %s" % (L.get("reason") or "no roof found")
        elif wall is None or rel(wall) < MIN_LIDAR_HEIGHT:
            rec["why"] = "lidar not used: its wall top is under %.1f m" % MIN_LIDAR_HEIGHT
        else:
            used = True
            height, hsrc = rel(wall), "lidar"
            sources.append(LIDAR_SOURCE)
            roof = {"shape": r.get("shape") or "flat"}
            if rec["ridge"] is not None and rec["ridge"] > height + 0.05:
                roof["ridgeHeight"] = ry(rec["ridge"])
            if r.get("ridgeAzimuthDeg") is not None:
                roof["ridgeAzimuthDeg"] = azimuth_out(r["ridgeAzimuthDeg"])
            if L.get("basis") == "unclassified":
                rec["why"] = "lidar, unclassified returns (canopy-like structure)"
            elif "ridgeHeight" in roof:
                rec["why"] = "lidar: eave of the %s roof" % roof["shape"]
            else:
                rec["why"] = "lidar: most common level of the %s roof" % roof["shape"]
    rec["lidarUsed"] = used

    # ---- pitched roof without a measured ridge: assume a pitch across the short side ----
    if not used and roof["shape"] in ("gabled", "hipped"):
        pts = [q for p in polys for q in p["outer"]]
        long_side, short_side, az = geom.min_area_rect(pts)
        rise = min(math.tan(math.radians(rules.DEFAULT_PITCH_DEG)) * short_side / 2.0, 3.0)
        if hsrc == "osm:height":
            # OSM's height tag is the top of the roof (reports/heights.md), so the walls end one rise lower
            rise = min(rise, 0.4 * height)
            roof["ridgeHeight"] = ry(height)
            height -= rise
        else:
            roof["ridgeHeight"] = ry(height + rise)
        roof["ridgeAzimuthDeg"] = azimuth_out(az)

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
    out_parts, from_osm, _ = part_records(parts, kind, height, L if used else None, rel)
    if from_osm:
        sources.append("osm:building:part")
    if out_parts:
        entry["parts"] = out_parts
    if qa:
        entry["qa"] = qa
    return entry


def numeric_id(bid):
    """Sort key: ways, then relations, by number; any other id (Overture, added by a correction) after them."""
    if bid[:1] in ("w", "r") and bid[1:].isdigit():
        return (bid[0] != "w", int(bid[1:]), "")
    return (2, 0, bid)


def other_track(what, messages, fallback, step):
    """Run a step that another track owns. If it breaks, the build goes on without it and says so."""
    try:
        return step()
    except Exception as exc:  # noqa: BLE001
        messages.append("%s failed and was left out: %s: %s" % (what, type(exc).__name__, str(exc)[:200]))
        return fallback


def find_nested(buildings):
    """Buildings that OSM draws on top of each other.

    -> (duplicates {id: [ids of the buildings that together repeat it]},
        inside {id: id of the larger building it lies in})
    """
    items = [(b["id"], geom.polygons_bbox(b["polygons"]), geom.polygons_area(b["polygons"]), b["polygons"]) for b in buildings]
    area = {i[0]: i[2] for i in items}
    inside = {}
    for ia, bba, aa, pa in items:
        best = None
        for ib, bbb, ab, pb in items:
            if ia == ib or not geom.bbox_overlap(bba, bbb):
                continue
            if ab < aa or (ab == aa and numeric_id(ib) > numeric_id(ia)):
                continue
            if geom.overlap_fraction(pa, pb, target=64) >= NESTED_SHARE:
                key = (ab, numeric_id(ib))
                if best is None or key < best[0]:
                    best = (key, ib)
        if best is not None:
            inside[ia] = best[1]
    children = {}
    for kid, parent in inside.items():
        children.setdefault(parent, []).append(kid)
    duplicates = {}
    for parent in sorted(children, key=numeric_id):
        kids = sorted(children[parent], key=numeric_id)
        if sum(area[k] for k in kids) >= DUPLICATE_SHARE * area[parent]:
            duplicates[parent] = kids
            for k in kids:
                del inside[k]
    return duplicates, inside


def mark_nested(entries, duplicates, inside):
    """Tell the game about doubled footprints without a contract change: a marker in `sources`."""
    by_id = {e["id"]: e for e in entries}
    for bid, kids in duplicates.items():
        e = by_id[bid]
        e["sources"].append("duplicate-of:" + "+".join(kids))
        e["collision"] = {"type": "none"}        # the buildings it repeats already collide
    for bid, parent in inside.items():
        by_id[bid]["sources"].append("inside:" + parent)


def merge_specs(entries, specs_dir):
    """data/building-specs/<id>.json (FacadeSpec in shared/types.ts) -> entry["facade"].

    A file that does not match the type is skipped and reported. Keys the type does not have
    are dropped and reported; the rest of that file is used.
    -> {"folder": bool, "merged": [id], "skipped": [(file, reason)], "dropped": [(file, [keys])]}
    """
    rep = {"folder": specs_dir.is_dir(), "merged": [], "skipped": [], "dropped": []}
    if not rep["folder"]:
        return rep
    by_id = {e["id"]: e for e in entries}
    for path in sorted(specs_dir.glob("*.json"), key=lambda q: q.name):
        bid = path.stem
        try:
            spec = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            rep["skipped"].append((path.name, "not readable as JSON: %s" % exc))
            continue
        if bid not in by_id:
            rep["skipped"].append((path.name, "no building has the id %r" % bid))
            continue
        errs, extra = specs.facade_problems(spec)
        if errs:
            rep["skipped"].append((path.name, "; ".join(errs)))
            continue
        if extra:
            rep["dropped"].append((path.name, extra))
        by_id[bid]["facade"] = specs.strip_unknown(spec)
        by_id[bid]["sources"].append("building-spec")
        rep["merged"].append(bid)
    return rep


def load_props(path, messages):
    """data/overrides/props.json (HeroProp[], lead-owned, may be missing) -> list sorted by id.

    A copy: nothing is filled in. Entries without a usable id, name, path, x or z are left out
    and reported; so is the second of two entries with the same id.
    """
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        messages.append("data/overrides/props.json is not readable as JSON (%s): props.json written empty" % exc)
        return []
    if not isinstance(data, list):
        messages.append("data/overrides/props.json must be a list of props: props.json written empty")
        return []
    out = []
    seen = set()
    for i, prop in enumerate(data):
        label = "props.json[%d]%s" % (i, " (%s)" % prop["id"] if isinstance(prop, dict) and isinstance(prop.get("id"), str) else "")
        errs, extra = specs.prop_problems(prop)
        if errs:
            messages.append("%s left out: %s" % (label, "; ".join(errs)))
            continue
        if prop["id"] in seen:
            messages.append("%s left out: an earlier prop has the same id" % label)
            continue
        if extra:
            messages.append("%s has keys that HeroProp in shared/types.ts does not: %s (copied as they are)" % (label, extra))
        seen.add(prop["id"])
        out.append(prop)
    out.sort(key=lambda q: q["id"])
    return out


def deep_merge(base, patch):
    """Dicts merge deeply, lists and plain values replace, null removes the field."""
    for k, v in patch.items():
        if v is None:
            base.pop(k, None)
        elif isinstance(v, dict) and isinstance(base.get(k), dict):
            deep_merge(base[k], v)
        else:
            base[k] = v
    return base


def follow_height(e, patch, old_height, old_ridge):
    """An override changed `height`: make the roof and the parts agree with it, so the change shows.

    Where ground parts cover the footprint the game draws the parts and never the box at `height`,
    so an override of `height` alone would change nothing on screen. What follows:
    - a pitched roof keeps its rise: the ridge moves by the same amount;
    - the roof levels that stood at the old `height` (within HEIGHT_FOLLOW_BAND) go to the new one,
      and the roof boxes standing on them move along. Every other part stays as the lidar measured it;
    - a building that only has roof boxes: they all move with the roof;
    - no roof level at the old `height`: the parts are dropped, or the new height would not show.
    -> text for the report, or None when nothing had to follow.
    """
    h = e.get("height")
    if isinstance(h, bool) or not isinstance(h, (int, float)) or h <= 0:
        return None                     # the validator reports it
    delta = h - old_height
    if abs(delta) < 0.005:
        return None
    notes = []
    roof = e.get("roof") if isinstance(e.get("roof"), dict) else {}
    roof_patch = patch.get("roof") if isinstance(patch.get("roof"), dict) else {}
    if old_ridge is not None and "ridgeHeight" in roof and "ridgeHeight" not in roof_patch:
        roof["ridgeHeight"] = ry(old_ridge + delta)          # a pitched roof keeps its rise
        notes.append("ridge moved with it to %s m" % num(roof["ridgeHeight"], 2))
    parts = e.get("parts")
    if parts and "parts" not in patch:
        levels = [q for q in parts if q["minHeight"] < 0.5]
        main = [q for q in levels if abs(q["height"] - old_height) <= HEIGHT_FOLLOW_BAND]
        if not levels and all(q["minHeight"] + delta >= 0.5 for q in parts):
            for q in parts:
                q["minHeight"] = ry(q["minHeight"] + delta)
                q["height"] = ry(q["height"] + delta)
            notes.append("its %d roof boxes moved %+.2f m with the roof" % (len(parts), delta))
        elif main:
            shifts = {}
            for q in main:
                shifts[q["height"]] = h - q["height"]
                q["height"] = ry(h)
            boxes = 0
            for q in parts:
                d = next((s for top, s in shifts.items() if abs(q["minHeight"] - top) <= 0.01), None)
                if q["minHeight"] >= 0.5 and d is not None:
                    q["minHeight"] = ry(q["minHeight"] + d)
                    q["height"] = ry(q["height"] + d)
                    boxes += 1
            rest = len(parts) - len(main) - boxes
            notes.append("%s moved with it%s; %s"
                         % ("the roof level at that height" if len(main) == 1 else "the %d roof levels at that height" % len(main),
                            ", and the %d roof boxes standing on it" % boxes if boxes else "",
                            "the other %d parts stay as the lidar measured them" % rest if rest else "there are no other parts"))
        else:
            del e["parts"]
            notes.append("its %d parts were dropped: none of its roof levels stood at %s m, so they would hide the new "
                         "height (put `parts` in the override to keep or replace them)" % (len(parts), num(old_height, 2)))
    return "; ".join(notes) or None


def follow_base(e, patch, old_base, old_height, old_ridge):
    """An override moved `baseY`: keep what the lidar measured at its real elevation.

    Every height in an entry counts from `baseY`. The lidar measured the roof in absolute terms, so when
    the base moves up by d, `height`, the ridge, the parts and qa.lidarHeight move down by d (fields the
    override gives itself are left alone). Only for heights that came from the lidar.
    -> (shift applied to the heights, text for the report), or (0.0, None).
    """
    b = e.get("baseY")
    if isinstance(b, bool) or not isinstance(b, (int, float)):
        return 0.0, None                # the validator reports it
    d = b - old_base
    if abs(d) < 0.005 or not any(str(x).startswith("lidar:") for x in e.get("sources", [])):
        return 0.0, None
    moved = []
    if "height" not in patch:
        e["height"] = ry(old_height - d)
        moved.append("`height`")
    roof = e.get("roof") if isinstance(e.get("roof"), dict) else {}
    roof_patch = patch.get("roof") if isinstance(patch.get("roof"), dict) else {}
    if old_ridge is not None and "ridgeHeight" in roof and "ridgeHeight" not in roof_patch:
        roof["ridgeHeight"] = ry(old_ridge - d)
        moved.append("the ridge")
    parts = e.get("parts")
    if parts and "parts" not in patch:
        kept = []
        for q in parts:
            if q["minHeight"] >= 0.5:
                q["minHeight"] = ry(q["minHeight"] - d)
            q["height"] = ry(q["height"] - d)
            if q["height"] - max(q["minHeight"], 0.0) >= MIN_PART:
                kept.append(q)
        e["parts"] = kept
        moved.append("the %d parts" % len(kept) + (" (%d fell below the new base and were dropped)" % (len(parts) - len(kept))
                                                   if len(kept) < len(parts) else ""))
    qa = e.get("qa") if isinstance(e.get("qa"), dict) else {}
    qa_patch = patch.get("qa") if isinstance(patch.get("qa"), dict) else {}
    if isinstance(qa.get("lidarHeight"), (int, float)) and "lidarHeight" not in qa_patch:
        qa["lidarHeight"] = ry(qa["lidarHeight"] - d)
    if not moved:
        return -d, None
    return -d, "%s moved %+.2f m, so the roof stays at the elevation the lidar measured" % (", ".join(moved), -d)


def rebase_info(entries, info):
    """The report numbers count from the measured baseY; an override may have moved it. Count from the new one."""
    for e in entries:
        r = info.get(e["id"])
        b = e.get("baseY")
        if not r or isinstance(b, bool) or not isinstance(b, (int, float)):
            continue
        up = b - r["baseY0"]
        if abs(up) < 0.005:
            continue
        for k in ("wall", "roofTop", "top", "ridge", "roofMedian"):
            if r.get(k) is not None:
                r[k] = r[k] - up
        r["dip"] = r["dip"] + up
        r["rise"] = r["rise"] - up
        r["baseY0"] = b


def apply_overrides(entries, messages):
    """data/overrides/buildings.json: {id: {field: value}}. Dicts merge deeply, lists replace, null removes.

    Three keys are instructions rather than plain fields:
    - "skip": true takes the entry out of the manifest (a model elsewhere already contains it).
    - "baseY": the anchor follows, and lidar heights keep their absolute elevation, see follow_base().
    - "height" without "parts": the roof and the parts follow, see follow_height().

    -> {"changed": [ids], "skipped": [ids], "notes": [text for the report]}
    """
    out = {"changed": [], "skipped": [], "notes": []}
    if not OVERRIDES.exists():
        return out
    data = json.loads(OVERRIDES.read_text(encoding="utf-8-sig"))
    by_id = {e["id"]: e for e in entries}
    for bid in sorted(data):
        patch = data[bid]
        if bid.startswith("_") or not isinstance(patch, dict):
            continue
        e = by_id.get(bid)
        if e is None:
            messages.append("override for unknown building id %s ignored" % bid)
            continue
        if patch.get("skip") is True:
            out["skipped"].append(bid)
            continue
        # `note` and keys that start with _ are remarks for people; they do not go into the manifest
        patch = {k: v for k, v in patch.items() if k not in ("skip", "note") and not k.startswith("_")}
        if not patch:
            continue
        old_height = e["height"]
        old_ridge = e["roof"].get("ridgeHeight")
        old_base = e["baseY"]
        deep_merge(e, json.loads(json.dumps(patch)))
        if "baseY" in patch:
            shift, note = follow_base(e, patch, old_base, old_height, old_ridge)
            if note:
                out["notes"].append("%s: `baseY` %s to %s m, %s" % (bid, num(old_base, 2), num(e["baseY"], 2), note))
            old_height = old_height + shift
            old_ridge = old_ridge + shift if old_ridge is not None else None
        if "height" in patch and "heightSource" not in patch:
            e["heightSource"] = "override"
        if "height" in patch:
            note = follow_height(e, patch, old_height, old_ridge)
            if note:
                out["notes"].append("%s: `height` %s to %s m, %s" % (bid, num(old_height, 2), num(e["height"], 2), note))
        if "override" not in e["sources"]:
            e["sources"].append("override")
        if "baseY" in patch and "anchor" not in patch:
            e["anchor"][1] = e["baseY"]
        out["changed"].append(bid)
    return out


def drop_skipped(entries, info, duplicates, inside, skipped, messages):
    """Take the entries an override marks "skip" out of everything that is written.

    -> (entries, duplicates, inside) without them. Markers on the entries that stay never point at
    an entry that is gone.
    """
    gone = set(skipped)
    if not gone:
        return entries, duplicates, inside
    entries = [e for e in entries if e["id"] not in gone]
    for bid in gone:
        info.pop(bid, None)
    for e in entries:
        e["sources"] = [s for s in e["sources"] if not (s.startswith("inside:") and s[len("inside:"):] in gone)]
    for bid, kids in duplicates.items():
        if bid not in gone and any(k in gone for k in kids):
            messages.append("%s is marked duplicate-of %s, but %s is skipped by an override: check that it is still drawn somewhere"
                            % (bid, "+".join(kids), ", ".join(k for k in kids if k in gone)))
    duplicates = {k: v for k, v in duplicates.items() if k not in gone}
    inside = {k: v for k, v in inside.items() if k not in gone and v not in gone}
    return entries, duplicates, inside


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


def mark_modeled_steps(paths, grounds):
    """Mapped steps that lie on stairs or terraces a landmark models itself are not drawn a second time.

    Such a path gets `drawn: false` and stays in the file: the route is still there for nav, sound and
    the map. The measure is structures.on_landmark(); other kinds of paths are never marked.
    -> [{"id", "landmark", "share"}] of the marked ones.
    """
    marked = []
    for f in paths:
        if f["kind"] != "steps":
            continue
        share, name = structures.on_landmark(f["points"], grounds)
        if share > structures.STEPS_SHARE:
            f["drawn"] = False
            marked.append({"id": f["id"], "landmark": name, "share": round(share, 2)})
    return marked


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


def area_polygon(v):
    """{"outer": ring, "holes"?: [ring]} of a correction -> the polygon as it goes into areas.json. Raises ValueError."""
    def ring(r):
        if not isinstance(r, list) or any(not (isinstance(q, list) and len(q) == 2 and all(specs.is_num(n) for n in q)) for q in r):
            raise ValueError("a ring must be a list of [x, z]")
        out = geom.clean_ring(r)
        if len(out) < 3 or abs(geom.area_ccw_up(out)) < 0.01:
            raise ValueError("a ring has no area")
        return out
    if not isinstance(v, dict) or "outer" not in v or set(v) - {"outer", "holes"} or not isinstance(v.get("holes", []), list):
        raise ValueError("polygon must be {outer, holes?}")
    return polygon_out(osm.make_polygon(ring(v["outer"]), [ring(h) for h in v.get("holes", [])]))


def fix_areas(feats, files, messages):
    """Apply the correction files to the area features, in order. -> (features, ids added, changed, removed).

    {"<id>": {...}}: an id that exists is merged field by field (kind, name, tags, polygon; null removes
    a field; "skip": true removes the area). Any other id is a new area and needs kind and polygon;
    it must not look like a map id, so that a typo in one cannot add an area. Keys that start with _
    and the field `note` are ignored. A bad entry is left out and reported.
    """
    by_id = {f["id"]: f for f in feats}
    order = [f["id"] for f in feats]
    added, changed, removed = [], [], []
    for path in files:
        if not path.exists():
            continue
        where = path.relative_to(ROOT).as_posix() if ROOT in path.parents else path.name
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(data, dict):
                raise ValueError("must be an object keyed by area id")
        except (OSError, ValueError) as exc:
            messages.append("%s not applied: %s" % (where, str(exc)[:120]))
            continue
        for aid in sorted(k for k in data if not k.startswith("_")):
            patch = data[aid]
            try:
                if not isinstance(patch, dict):
                    raise ValueError("must be an object")
                patch = {k: v for k, v in patch.items() if k != "note"}
                skip = patch.pop("skip", False)
                if set(patch) - {"kind", "name", "tags", "polygon"}:
                    raise ValueError("unknown fields %s" % sorted(set(patch) - {"kind", "name", "tags", "polygon"}))
                old = by_id.get(aid)
                if old is None and re.fullmatch(r"[nwr]\d+", aid):
                    raise ValueError("no such area in the map data")
                if skip is True:
                    if old is not None:
                        del by_id[aid]
                        order.remove(aid)
                        removed.append(aid)
                    continue
                f = deep_merge(json.loads(json.dumps(old)), patch) if old is not None else dict(patch, id=aid)
                f.setdefault("tags", {})
                if "polygon" in patch and "polygon" in f and not f.get("line"):
                    f["polygon"] = area_polygon(f["polygon"])
                if not (isinstance(f.get("kind"), str) and f["kind"]) or "polygon" not in f:
                    raise ValueError("needs kind and polygon")
                if not isinstance(f["tags"], dict) or any(not isinstance(v, str) for v in f["tags"].values()):
                    raise ValueError("tags must map text to text")
                if "name" in f and not isinstance(f["name"], str):
                    raise ValueError("name must be text")
                if old is None:
                    order.append(aid)
                    added.append(aid)
                elif f != old:
                    changed.append(aid)
                by_id[aid] = f
            except ValueError as exc:
                messages.append("%s: %s left out: %s" % (where, aid, exc))
    new = sorted(set(added) & set(by_id))
    return [by_id[i] for i in order if i not in new] + [by_id[i] for i in new], new, sorted(set(changed) - set(new)), removed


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
    if statue is not None:
        out.append(statue)
    return out


def victory_salute(terrain, derived_dir):
    """The Olympic Black Power Statue is not in the OSM extract, so it is added here.

    Position: the published coordinates, replaced by the spot the lidar stage found
    (data/derived/statue.json) when it found one. The point is left out of points.json
    once data/overrides/props.json has a prop with the id "victory_salute". A prop with another
    id that stands on the spot (the lead's is "statue") leaves the point in place, because the
    map directory and the QA views find the statue through it; the point then names that prop in
    `tags.prop`, so nobody draws the statue twice (see statue_prop).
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
        "height": "%.1f" % STATUE_HEIGHT_M,
        "source:height": "published (22 ft, to the raised fists)",
        "source:position": "published coordinates 37.33556,-121.88250 (approximate)",
    }
    p = derived_dir / "statue.json"
    if p.exists():
        s = json.loads(p.read_text(encoding="utf-8"))
        if s.get("found"):
            x, z = s["x"], s["z"]
            tags["source:position"] = ("lidar (%s): two figures on a plinth, %.1f m from the published point "
                                       "37.33556,-121.88250" % (LIDAR_NAME, s.get("distanceFromPublished", 0.0)))
            tags["position:confidence"] = s.get("confidence", "medium")
            if s.get("lidarTop") is not None:
                tags["lidar:top"] = "%.2f" % s["lidarTop"]
    x, z = rxz(x), rxz(z)
    return {"id": "victory_salute", "kind": "statue", "name": "Victory Salute",
            "x": x, "y": ry(terrain.at(x, z)), "z": z, "tags": tags}


def statue_prop(statue, props):
    """The id of the prop that stands on the statue point (within STATUE_PROP_REACH), or None."""
    best = None
    for q in props:
        d = math.hypot(q["x"] - statue["x"], q["z"] - statue["z"])
        if d <= STATUE_PROP_REACH and (best is None or (d, q["id"]) < best):
            best = (d, q["id"])
    return best[1] if best else None


def load_tree_fixes(path, messages):
    """data/fixes/trees.json -> {"add": [tree, ...], "species": [{"at": [x, z], "species": key}, ...]}.

    An entry that is not usable is left out and named in the messages. `note` is for people.
    """
    out = {"add": [], "species": []}
    if not path.exists():
        return out
    name = path.relative_to(ROOT).as_posix() if ROOT in path.parents else path.name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("must be an object")
    except ValueError as exc:
        messages.append("%s not used: %s" % (name, exc))
        return out
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)      # noqa: E731
    for i, a in enumerate(data.get("add") or []):
        why = None
        if not (isinstance(a, dict) and all(num(a.get(k)) for k in ("x", "z", "height", "crownRadius"))):
            why = "needs x, z, height and crownRadius as numbers"
        elif not (a["height"] > 0 and a["crownRadius"] > 0):
            why = "height and crownRadius must be above 0"
        elif a.get("species") is not None and a["species"] not in rules.TREE_KEYS:
            why = "species %r is not a key of rules.TREE_KEYS" % (a["species"],)
        if why:
            messages.append("%s: add[%d] left out: %s" % (name, i, why))
        else:
            out["add"].append({k: a[k] for k in ("x", "z", "height", "crownRadius", "species") if a.get(k) is not None})
    for i, a in enumerate(data.get("species") or []):
        at = a.get("at") if isinstance(a, dict) else None
        if not (isinstance(at, list) and len(at) == 2 and all(num(v) for v in at)):
            messages.append("%s: species[%d] left out: needs at: [x, z]" % (name, i))
        elif a.get("species") not in rules.TREE_KEYS:
            messages.append("%s: species[%d] left out: species %r is not a key of rules.TREE_KEYS" % (name, i, a.get("species")))
        else:
            out["species"].append({"at": [float(at[0]), float(at[1])], "species": a["species"]})
    return out


def tree_id(x, z, prefix="t"):
    """Id of a tree without a number of its own: where it was first found, in centimeters."""
    return "%s%d_%d" % (prefix, round(x * 100), round(z * 100))


def finish_tree_ids(trees):
    """Every tree gets an id, and no two the same one. Trees that come without (another track added them) get theirs from their place."""
    seen = set()
    for t in trees:
        tid = t.get("id") or tree_id(t["x"], t["z"])
        k = 1
        while tid in seen:
            k += 1
            tid = "%s.%d" % (t.get("id") or tree_id(t["x"], t["z"]), k)
        t["id"] = tid
        seen.add(tid)


def roof_colors(entries, derived_dir, messages):
    """roofColor from data/derived/roof_colors.json (measured on the city photos): sure measurements only, and
    only buildings without a model of their own. A color an override has set stays. -> how many"""
    p = derived_dir / "roof_colors.json"
    if not p.exists():
        return 0
    try:
        seen = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        messages.append("data/derived/roof_colors.json cannot be read: %s" % str(exc)[:80])
        return 0
    n = 0
    for e in entries:
        c = seen.get(e["id"]) if isinstance(seen, dict) else None
        if not isinstance(c, dict) or c.get("confidence") != "high" or (e.get("model") or {}).get("path") or "roofColor" in e:
            continue
        if isinstance(c.get("srgb"), str) and re.match(r"^#[0-9a-fA-F]{6}$", c["srgb"]):
            e["roofColor"] = c["srgb"].lower()
            n += 1
    return n


def clear_roadway(trees, entries, terrain, messages):
    """Trunks that stand in a roadway go behind the nearest curb (roadway.py has the rule); those with no place there
    are left out: nothing grows in the asphalt. -> report"""
    rep = {"inRoad": 0, "moved": 0, "dropped": [], "crowded": 0}
    road = roadway.load(messages)
    if road is None:
        return None
    boxes = [(geom.polygons_bbox(e["footprint"]), e) for e in entries]
    in_building = lambda x, z: any(x0 <= x <= x1 and z0 <= z <= z1 and geom.point_in_polygons(x, z, e["footprint"]) for (x0, z0, x1, z1), e in boxes)  # noqa: E731
    moved = []
    for t in trees:
        out = road.way_out(t["x"], t["z"])
        if out is None:
            continue
        rep["inRoad"] += 1
        move, to = out
        if to is not None and move <= roadway.MAX_MOVE and t["id"] not in roadway.ON_A_WALK:
            x, z = rxz(to[0]), rxz(to[1])
            if not road.inside(x, z) and not in_building(x, z):
                t["x"], t["z"], t["y"] = x, z, ry(terrain.at(x, z))
                rep["moved"] += 1
                moved.append(t)
                continue
        rep["dropped"].append(t["id"])
    gone = set(rep["dropped"])
    trees[:] = [t for t in trees if t["id"] not in gone]
    cells = {}
    for t in trees:
        cells.setdefault((math.floor(t["x"] / 2), math.floor(t["z"] / 2)), []).append(t)
    for t in moved:
        ci, cj = math.floor(t["x"] / 2), math.floor(t["z"] / 2)
        if any(o is not t and math.hypot(o["x"] - t["x"], o["z"] - t["z"]) < 1.0 for i in (ci - 1, ci, ci + 1) for j in (cj - 1, cj, cj + 1) for o in cells.get((i, j), ())):
            rep["crowded"] += 1
    return rep


def build_trees(points, terrain, derived_dir, messages, entries=(), campus_ring=None):
    """Lidar trees when data/derived/trees.json exists; OSM trees that no lidar tree explains are kept.

    A trunk inside a building outline is dropped (a courtyard, that is a hole of the outline, is
    outside). The lidar stage already keeps tree tops off the footprints, so this catches the
    rest: inventory and OSM positions, and footprints that changed since the lidar stage ran.

    Then the trees of data/fixes/trees.json, after all the others, and last the species rule
    (tree_kinds.py), so that every tree names a species.
    -> (trees, OSM trees, OSM trees kept, report)
    """
    osm_trees = [p for p in points if p["tags"].get("natural") == "tree"]
    out = []
    p = derived_dir / "trees.json"
    lidar_trees = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    for t in lidar_trees:
        rec = {"id": tree_id(t["x"], t["z"]), "x": rxz(t["x"]), "y": ry(terrain.at(t["x"], t["z"])), "z": rxz(t["z"]),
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
        rec = {"id": o["id"] if isinstance(o.get("id"), str) and o["id"] else tree_id(o["x"], o["z"]),
               "x": o["x"], "y": ry(terrain.at(o["x"], o["z"])), "z": o["z"],
               "height": OSM_TREE_HEIGHT, "crownRadius": OSM_TREE_CROWN_RADIUS, "source": "osm"}
        if o["tags"].get("leaf_type") == "broadleaved":
            rec["species"] = "broadleaf_medium"
        out.append(rec)
        kept += 1
    boxes = [(geom.polygons_bbox(e["footprint"]), e) for e in entries]

    def building_at(x, z):
        return next((e["id"] for (x0, z0, x1, z1), e in boxes
                     if x0 <= x <= x1 and z0 <= z <= z1 and geom.point_in_polygons(x, z, e["footprint"])), None)

    outside, dropped = [], []
    for t in out:
        x, z = t["x"], t["z"]
        hit = building_at(x, z)
        if hit is None:
            outside.append(t)
        else:
            dropped.append("(%s, %s) in %s" % (x, z, hit))
    if dropped:
        messages.append("%d trees dropped, trunk inside a building outline: %s%s"
                        % (len(dropped), "; ".join(dropped[:8]), " ..." if len(dropped) > 8 else ""))
    out = outside
    out.sort(key=lambda t: (t["x"], t["z"], t["height"]))
    # A tree is known by its place in the list. Trees added by hand go after all the others, in the
    # order of the file, so the others keep their place.
    fixes = load_tree_fixes(TREE_FIXES, messages)
    added = 0
    for a in fixes["add"]:
        rec = {"id": tree_id(a["x"], a["z"]), "x": rxz(a["x"]), "y": ry(terrain.at(a["x"], a["z"])), "z": rxz(a["z"]),
               "height": ry(a["height"]), "crownRadius": ry(a["crownRadius"]), "source": "lidar"}
        if a.get("species"):
            rec["species"] = a["species"]
        hit = building_at(rec["x"], rec["z"])
        if hit is None and any(math.hypot(t["x"] - rec["x"], t["z"] - rec["z"]) < TREE_FIX_GAP for t in out):
            hit = "a tree that is already there"
        if hit:
            messages.append("data/fixes/trees.json: tree at (%s, %s) left out: it stands in %s" % (rec["x"], rec["z"], hit))
            continue
        out.append(rec)
        added += 1
    finish_tree_ids(out)       # ids are settled here, from where each tree was first found: no later fix changes them
    rep = {"added": added, "species": None}
    if TREE_RULE:
        keys, rep["species"] = tree_kinds.decide(out, campus_ring, fixes["species"])
        for t, k in zip(out, keys):
            if k:
                t["species"] = k
        if rep["species"]["byEyeNoTree"]:
            messages.append("data/fixes/trees.json: no tree of unknown species within %s m of: %s"
                            % (tree_kinds.KNOWN_REACH, "; ".join(rep["species"]["byEyeNoTree"])))
    return out, len(osm_trees), kept, rep


# ----------------------------------------------------------------------------
# Reports (data/derived/reports/)
# ----------------------------------------------------------------------------

def median(values):
    v = sorted(values)
    n = len(v)
    if n == 0:
        return None
    return v[n // 2] if n % 2 else 0.5 * (v[n // 2 - 1] + v[n // 2])


def num(v, nd=1):
    """A number for a report table. Rounded to the centimeter first, like the manifest, so that
    a wall top of 13.7499 does not print as 13.7 next to a kept height of 13.75 -> 13.8."""
    if v is None:
        return ""
    s = "%.*f" % (nd, ry(v) + 1e-9 if nd < ND_Y else v)
    return s[1:] if s.startswith("-") and float(s) == 0 else s


def cell(text):
    return str(text if text is not None else "").replace("|", "/").replace("\n", " ")


def table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    lines += ["| " + " | ".join(cell(c) for c in row) + " |" for row in rows]
    return lines


#: the buildings the brief asked about by name
NAMED_CHECK = [
    ("w25774628", "Tower Hall"), ("w25774723", "Event Center"), ("w25774763", "Duncan Hall"),
    ("w25774831", "Student Union"), ("w411545037", "Student Wellness Center"), ("r13509190", "North Parking Garage"),
    ("w1078071070", "Interdisciplinary Science Building"),
]


def heights_report(entries, info, lidar, y0, duplicates, inside, overridden):
    """reports/heights.md: OSM against lidar, the value kept for every campus building, and why."""
    by_id = {e["id"]: e for e in entries}
    L = ["# Building heights: OSM against lidar", "",
         "Generated by `pipeline/build.py` (`npm run data`). Do not edit; it is rewritten on every run.", ""]
    if not lidar:
        L += ["`data/derived/buildings.json` is missing, so no building has a lidar height. "
              "Run `python pipeline/run.py --lidar` (see `pipeline/README.md`).", ""]
    L += ["- Lidar: %s, flown 2020-04-15. y0 = %s m NAVD88." % (LIDAR_NAME, num(y0, 2)),
          "- All heights are meters above the building's `baseY`: the median ground height along its outline.",
          "- `height` in the manifest is the top of the walls: the eave of a pitched roof, the most common roof level "
          "of a flat one (parapets, usually 0.3 to 1 m more, are not included). `roof.ridgeHeight` is the ridge.",
          "- *roof top* below is the 90th percentile of the lidar roof surface (antennas and masts left out). "
          "It is what OSM's `height` tag corresponds to, and it is stored as `qa.lidarHeight`; `qa.osmHeight` is the tag.",
          ""]

    # ---- counts ----
    def count_by(key, sel):
        c = {}
        for e in sel:
            c[e[key]] = c.get(e[key], 0) + 1
        return c
    # a building added by a correction has no record of its own in the lidar table
    campus = [e for e in entries if (e["campus"] or e["tier"] != "backdrop") and e["id"] in info]
    L += ["## Where each height comes from", ""]
    all_c, cam_c = count_by("heightSource", entries), count_by("heightSource", campus)
    order = ["lidar", "osm:height", "osm:levels", "building:part", "default", "override"]
    L += table(["heightSource", "all %d buildings" % len(entries), "campus and landmark buildings (%d)" % len(campus)],
               [[k, all_c.get(k, 0), cam_c.get(k, 0)] for k in order if all_c.get(k) or cam_c.get(k)])
    tiers = count_by("tier", entries)
    L += ["", "Tiers: " + ", ".join("%s %d" % (k, tiers.get(k, 0)) for k in ("landmark", "campus", "backdrop")) + ".", ""]

    # ---- which lidar number is OSM's height? ----
    both = [(bid, r) for bid, r in info.items() if r["osmTag"] is not None and r["lidarUsed"] and r["roofTop"] is not None]
    if both:
        L += ["## What OSM's `height` tag measures", "",
              "%d buildings have both an OSM `height` tag and a lidar measurement. Difference = OSM tag minus lidar." % len(both), ""]
        rows = []
        stats = [("wall top (kept as `height`)", "wall"), ("roof top, 90th percentile (`qa.lidarHeight`)", "roofTop"),
                 ("ridge (pitched roofs only)", "ridge"), ("highest 1% of the roof", "top")]
        for label, key in stats:
            d = [r["osmTag"] - r[key] for _, r in both if r[key] is not None]
            if not d:
                continue
            ad = [abs(v) for v in d]
            rows.append([label, len(d), "%+.2f" % median(d), num(median(ad), 2),
                         "%d%%" % round(100.0 * sum(1 for v in ad if v <= 0.5) / len(ad)),
                         "%d%%" % round(100.0 * sum(1 for v in ad if v <= 1.0) / len(ad)),
                         "%d%%" % round(100.0 * sum(1 for v in ad if v <= 2.0) / len(ad))])
        L += table(["lidar number", "buildings", "median difference (m)", "median absolute difference (m)", "within 0.5 m", "within 1 m", "within 2 m"], rows)
        flat = [r["osmTag"] - r["wall"] for bid, r in both if by_id[bid]["roof"]["shape"] == "flat" and r["wall"] is not None]
        pit = [r["osmTag"] - r["wall"] for bid, r in both if "ridgeHeight" in by_id[bid]["roof"] and r["wall"] is not None]
        L += ["",
              "So the OSM tag (a bulk import: nearly all of them carry two decimals) is the top of the roof, not the top of the walls. "
              "On flat roofs the two agree (median OSM minus lidar wall top %s m over %d buildings); on pitched roofs the tag sits "
              "%s m above the lidar eave (median over %d buildings). That is why `height` (wall top) is lower than `qa.osmHeight` on houses, "
              "and why buildings without lidar that have a guessed pitched roof get `height` = tag minus the assumed rise."
              % ("%+.2f" % median(flat) if flat else "n/a", len(flat), num(median(pit), 2) if pit else "n/a", len(pit)), ""]

    # ---- independent check of the absolute elevations ----
    ele = [(r["eleTag"], r) for r in info.values() if r["eleTag"] is not None and r["lidarUsed"] and r["roofTopElev"] is not None]
    if len(ele) >= 20:
        d_roof = sorted(t - r["roofTopElev"] for t, r in ele)
        d_gnd = sorted((t - r["osmTag"]) - r["groundElev"] for t, r in ele if r["osmTag"] is not None and r["groundElev"] is not None)
        n = len(d_roof)
        L += ["## Independent check of the elevations (vertical datum, feet to meters, y0)", "",
              "%d imported buildings also carry an `ele` tag: the elevation of the roof top in meters above sea level. "
              "It was not used anywhere in the pipeline, so it checks the lidar's absolute elevations (NAVD88 from US survey feet):" % n, "",
              "- OSM `ele` minus lidar roof top (absolute): median %+.2f m, 10th to 90th percentile %+.2f to %+.2f m."
              % (median(d_roof), d_roof[n // 10], d_roof[(9 * n) // 10])]
        if d_gnd:
            m = len(d_gnd)
            L += ["- OSM `ele` minus `height` (the ground the import assumed) minus lidar ground at the outline: median %+.2f m, "
                  "10th to 90th percentile %+.2f to %+.2f m (%d buildings)." % (median(d_gnd), d_gnd[m // 10], d_gnd[(9 * m) // 10], m)]
        L += [""]

    # ---- the named buildings ----
    L += ["## The buildings named in the brief", ""]
    rows = []
    for bid, label in NAMED_CHECK:
        e = by_id.get(bid)
        r = info.get(bid)
        if e is None or r is None:
            rows.append([bid, label, "", "", "", "", "", "not in the data"])
            continue
        rows.append([bid, e["name"] or label, num(r["osmTag"]), num(r["wall"]), num(r["ridge"]), num(r["top"]),
                     "%s (%s)" % (num(e["height"]), e["heightSource"]), r["why"]])
    L += table(["id", "name", "OSM tag", "lidar wall top", "lidar ridge", "lidar highest 1%", "kept `height`", "why"], rows)
    L += [""]

    # ---- every campus building ----
    L += ["## Campus and landmark buildings (%d)" % len(campus), "",
          "Sorted by name. *levels x storey* is `building:levels` times the storey height for the kind (`pipeline/rules.py`). "
          "*diff* is OSM minus lidar on like terms: the tag against the roof top where there is a tag, else levels x storey against the wall top.", ""]
    rows = []
    for e in sorted(campus, key=lambda e: ((e["name"] or "~").lower(), numeric_id(e["id"]))):
        r = info[e["id"]]
        if r["osmTag"] is not None and r["roofTop"] is not None:
            diff = "%+.1f" % (r["osmTag"] - r["roofTop"])
        elif r["levelsHeight"] is not None and r["wall"] is not None:
            diff = "%+.1f" % (r["levelsHeight"] - r["wall"])
        else:
            diff = ""
        rows.append([e["id"], e["name"] or "(no name, %s)" % e["kind"], e["tier"], num(r["osmTag"]),
                     "" if r["levels"] is None else "%g" % r["levels"], num(r["levelsHeight"]), num(r["wall"]), num(r["roofTop"]),
                     num(r["ridge"]), diff, num(e["height"]), e["heightSource"], r["why"]])
    L += table(["id", "name", "tier", "OSM tag", "levels", "levels x storey", "lidar wall top", "lidar roof top", "lidar ridge",
                "diff", "kept `height`", "source", "why"], rows)
    L += [""]

    # ---- one number against several roof levels ----
    lv = []
    for e in campus:
        r = info[e["id"]]
        if e["heightSource"] != "lidar" or r["roofMedian"] is None or "ridgeHeight" in e["roof"]:
            continue
        tops = sorted(p["height"] for p in e.get("parts", []) if p["minHeight"] < 0.5)
        boxes = sum(1 for p in e.get("parts", []) if p["minHeight"] >= 0.5)
        lv.append((abs(r["roofMedian"] - e["height"]), e, r, tops, boxes))
    if lv:
        shown = sorted((t for t in lv if t[0] > 1.0), key=lambda t: (-t[0], numeric_id(t[1]["id"])))
        L += ["## `height` against the roof levels", "",
              "`height` is one number, and a roof often has several levels. For a flat or complex roof `height` is the "
              "**most common level**: the highest bar of a histogram of the roof surface in 0.25 m steps. It is not the median "
              "of the roof. On a building with two or three decks the median and the mean land between the decks, at a height "
              "where there may be no roof at all, so a wall drawn that high fits none of them. The most common level is a real "
              "deck and the wall under it is right.", "",
              "The other levels are in `parts`. Parts with `minHeight` 0 divide the footprint into its roof levels, each with "
              "its own `height`; a sloping roof inside such a building is cut into steps of 2.5 m. Parts with a higher "
              "`minHeight` are boxes standing on a roof. Wherever ground parts exist they cover the footprint, so draw the "
              "parts, not one box at `height`.", "",
              "Campus and landmark buildings with a flat or complex roof whose median roof height is more than 1 m away from "
              "`height`: %d of %d (in the others one level holds most of the roof). *at that level* is the share of the roof "
              "within 0.75 m of `height`; *roof top* is the 90th percentile (`qa.lidarHeight`)." % (len(shown), len(lv)), ""]
        rows = []
        for _, e, r, tops, boxes in shown:
            rows.append([e["id"], e["name"] or "(no name, %s)" % e["kind"], num(e["height"]),
                         "" if r["wallShare"] is None else "%d%%" % round(100.0 * r["wallShare"]), num(r["roofMedian"]), num(r["roofTop"]),
                         len(tops) if tops else "none: one level", "%s to %s" % (num(tops[0]), num(tops[-1])) if tops else "", boxes or ""])
        L += table(["id", "name", "`height`", "roof at that level", "roof median", "roof top", "ground parts", "their tops", "roof boxes"], rows)
        L += ["", "A consumer that can draw only one box for a building in this table gets the smaller error from the median."
              + (" Rows with no ground parts are too small to be cut into levels (under 300 m2 on campus) or have a lower wing "
                 "that is too small to count as a level." if any(not t[3] for t in shown) else "")
              + " Buildings whose `height` is set by an override are not in this table; `volume-fit.md` lists them.", ""]

    # ---- ground along the outline ----
    dips = sorted(r["dip"] for r in info.values())
    deep = [(bid, r) for bid, r in info.items() if r["dip"] > 1.5]
    if dips and dips[-1] > 0:
        n = len(dips)
        L += ["## Ground along the outline", "",
              "`baseY` is the median ground height along the outline. How far the ground drops below it somewhere along the walls: "
              "median %.2f m, 90%% of the buildings under %.2f m, largest %.2f m. The buildings below have ground more than 1.5 m "
              "under `baseY` (sunken courts, ramps, light wells), so their walls must continue well below `baseY`. The app's "
              "placeholder boxes already follow the terrain down; the facade kit and hand-made models have to be told."
              % (median(dips), dips[(9 * n) // 10], dips[-1]), ""]
        if deep:
            L += table(["id", "name", "tier", "`baseY`", "lowest ground under `baseY` (m)", "highest ground over `baseY` (m)"],
                       [[bid, by_id[bid]["name"] or "(%s)" % by_id[bid]["kind"], by_id[bid]["tier"], num(by_id[bid]["baseY"], 2), num(r["dip"], 2), num(r["rise"], 2)]
                        for bid, r in sorted(deep, key=lambda t: (-t[1]["dip"], numeric_id(t[0])))])
            L += [""]

    # ---- storey heights ----
    per_kind = {}
    for bid, r in info.items():
        if r["levels"] and r["lidarUsed"] and r["wall"] is not None:
            per_kind.setdefault(by_id[bid]["kind"], []).append(r["wall"] / r["levels"])
    if per_kind:
        L += ["## Storey heights: lidar wall top divided by `building:levels`", ""]
        L += table(["kind", "buildings", "median m per level (lidar)", "assumed in `rules.py`"],
                   [[k, len(v), num(median(v), 2), num(rules.storey_height(k), 1)] for k, v in sorted(per_kind.items(), key=lambda kv: (-len(kv[1]), kv[0]))])
        L += [""]

    # ---- worst disagreements ----
    worst = sorted(both, key=lambda t: (-abs(t[1]["osmTag"] - t[1]["roofTop"]), numeric_id(t[0])))[:25]
    if worst:
        L += ["## Worst disagreements between the OSM tag and the lidar roof top", "",
              "All %d buildings with both numbers, largest first. The lidar value is kept in every row: it is a direct "
              "measurement of the roof on 2020-04-15, checked against the footprints (see `reports/lidar.md`), while the tag "
              "comes from an older import. A large positive difference usually means the building was replaced by a lower one or the "
              "tag belongs to a neighbour; a large negative one that floors were added or the tag was a guess." % len(both), ""]
        rows = []
        for bid, r in worst:
            e = by_id[bid]
            rows.append([bid, e["name"] or "(%s)" % e["kind"], e["tier"], num(r["osmTag"]), num(r["roofTop"]), "%+.1f" % (r["osmTag"] - r["roofTop"]),
                         num(r["wall"]), "%s (%s)" % (num(e["height"]), e["heightSource"]), e["roof"]["shape"],
                         "%d" % e.get("qa", {}).get("lidarPoints", 0)])
        L += table(["id", "name", "tier", "OSM tag", "lidar roof top", "difference", "lidar wall top", "kept `height`", "roof", "lidar points"], rows)
        L += [""]

    # ---- lidar not used ----
    unused = [(bid, r) for bid, r in info.items() if not r["lidarUsed"]]
    L += ["## Buildings without a lidar height (%d)" % len(unused), ""]
    if unused:
        rows = []
        for bid, r in sorted(unused, key=lambda t: numeric_id(t[0])):
            e = by_id[bid]
            rows.append([bid, e["name"] or "(%s)" % e["kind"], e["tier"], "yes" if e.get("qa", {}).get("builtAfterLidar") else "",
                         num(r["roofTop"]), "%s (%s)" % (num(e["height"]), e["heightSource"]), r["why"]])
        L += table(["id", "name", "tier", "`qa.builtAfterLidar`", "lidar roof top, if any", "kept `height`", "why"], rows)
        L += ["", "Fallback order: OSM `height` tag, `building:levels` x storey height, tallest `building:part`, default for the kind.", ""]
    gone = [(bid, r) for bid, r in info.items() if r["gone"]]
    if gone:
        L += ["### Probably not there any more (%d)" % len(gone), "",
              "Open ground on the day of the flight under a footprint that OSM has had since before it. They are kept "
              "(every OSM building has an entry) with a fallback height, and are not flagged `qa.builtAfterLidar`. "
              "Worth a look by the lead: " + ", ".join("%s (%.0f m2)" % (bid, r["area"]) for bid, r in sorted(gone, key=lambda t: numeric_id(t[0]))) + ".", ""]
    stepped = [(bid, r) for bid, r in info.items() if r["stepped"]]
    if stepped:
        L += ["### Two roof levels read as one roof (%d)" % len(stepped), "",
              "These first looked pitched, but the high part is a second level (a tower over wings, or a taller neighbour "
              "hanging over the outline), so they are stored as `complex` without a ridge and `height` is the most common level. "
              "`qa.lidarHeight` (the 90th percentile) can be the upper level: "
              + ", ".join("%s%s" % (bid, " " + by_id[bid]["name"] if by_id[bid]["name"] else "") for bid, r in sorted(stepped, key=lambda t: numeric_id(t[0]))) + ".", ""]

    decks = [(bid, r) for bid, r in info.items() if r["deck"] and r["lidarUsed"]]
    if decks:
        L += ["### A flat deck with a sloping roof on part of it (%d)" % len(decks), "",
              "The roof-shape test called these pitched, but far more of the roof lies at the eave level than one slope "
              "would leave there. On campus they are stored as `complex` with roof levels in `parts`: the deck at its "
              "height, the sloping part as steps of 2.5 m. A true slope there needs a hand model or a part that can say "
              "which way it falls: "
              + ", ".join("%s%s" % (bid, " " + by_id[bid]["name"] if by_id[bid]["name"] else "") for bid, r in sorted(decks, key=lambda t: numeric_id(t[0]))) + ".", ""]
    yards = [(bid, r) for bid, r in info.items() if r["yard"] and r["lidarUsed"] and by_id[bid].get("parts")]
    if yards:
        L += ["### Open yards inside a footprint (%d)" % len(yards), "",
              "At least 100 m2 of the outline has no roof over it and shows open ground between whatever stands there "
              "(a service yard, a court). It is stored as a ground part as high as what stands in it, at least 2.4 m, so the "
              "yard reads as a low walled block beside the building and not as part of the main volume: "
              + ", ".join("%s%s (%.0f m2)" % (bid, " " + by_id[bid]["name"] if by_id[bid]["name"] else "", r["yard"])
                          for bid, r in sorted(yards, key=lambda t: numeric_id(t[0]))) + ".", ""]

    # ---- overlapping footprints ----
    if duplicates or inside:
        L += ["## Footprints drawn twice in OSM", "",
              "The contract has no field for this, so the entries carry a marker in `sources`.", ""]
        rows = []
        for bid in sorted(duplicates, key=numeric_id):
            rows.append([bid, by_id[bid]["name"] or "", "duplicate-of:" + "+".join(duplicates[bid]),
                         "repeats those buildings; `collision` set to none; do not draw it as well as them"])
        for bid in sorted(inside, key=numeric_id):
            rows.append([bid, by_id[bid]["name"] or "", "inside:" + inside[bid], "lies inside that larger building"])
        L += table(["id", "name", "marker in `sources`", "meaning"], rows)
        L += [""]
    if overridden["changed"] or overridden["skipped"]:
        L += ["## Overrides", ""]
        if overridden["changed"]:
            L += ["`data/overrides/buildings.json` changed: " + ", ".join(sorted(overridden["changed"], key=numeric_id)) + ".", ""]
        if overridden["skipped"]:
            L += ["Taken out of the manifest by `\"skip\": true` (a model elsewhere contains them): "
                  + ", ".join(sorted(overridden["skipped"], key=numeric_id)) + ". They are in none of the tables above.", ""]
        if overridden["notes"]:
            L += ["An override of `baseY` moves the reference of every height in the entry, so the lidar heights move the other "
                  "way and the roof stays at its measured elevation. An override of `height` is followed by the rest of the "
                  "entry, so the change shows: a pitched roof keeps its rise, the roof levels that stood at the old `height` "
                  "go to the new one with the roof boxes standing on them, and every other part stays as measured (if no "
                  "level stood at the old `height`, the parts are dropped). An override that gives `parts` itself is taken "
                  "as it is. The tables above count from the new `baseY`.", ""]
            L += ["- " + n for n in overridden["notes"]]
            L += [""]
    return "\n".join(L).rstrip("\n") + "\n"


def specs_report(rep):
    L = ["# Building specs merged into the manifest", "",
         "Generated by `pipeline/build.py` (`npm run data`). Source: `data/building-specs/<id>.json`, type `FacadeSpec` in `shared/types.ts`.", ""]
    if not rep["folder"]:
        L += ["`data/building-specs/` does not exist yet: nothing to merge.", ""]
        return "\n".join(L)
    L += ["- merged as `facade`: %d" % len(rep["merged"]),
          "- skipped (do not match the type): %d" % len(rep["skipped"]),
          "- used after dropping keys the type does not have: %d" % len(rep["dropped"]), ""]
    if rep["skipped"]:
        L += ["## Skipped", ""] + table(["file", "problem"], [[f, why] for f, why in rep["skipped"]]) + [""]
    if rep["dropped"]:
        L += ["## Keys dropped", ""] + table(["file", "keys"], [[f, ", ".join(keys)] for f, keys in rep["dropped"]]) + [""]
    if rep["merged"]:
        L += ["## Merged", "", ", ".join(rep["merged"]), ""]
    return "\n".join(L).rstrip("\n") + "\n"


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

def load_lidar_buildings(derived_dir):
    p = derived_dir / "buildings.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def build(out_dir=PUBLIC, derived_dir=DERIVED, quiet=False, reports_dir=None):
    """Write the game files into out_dir and the two reports into reports_dir (default: derived_dir/reports).

    The spec, props and override inputs are the module-level SPECS_DIR, PROPS_SRC and OVERRIDES
    (selftest.py points them at fixtures).
    """
    messages = []
    buildings, problems = osm.load_buildings()
    messages.extend(problems)
    areas = osm.load_areas()
    ways = osm.load_ways()
    points = osm.load_points()
    y0 = coords.Y0

    box = world_box(buildings)
    for name, on, mod, why in (("city layers", CITY_LAYERS, city, globals().get("CITY_IMPORT")), ("city photos", PHOTO_FIXES, photo_fixes, globals().get("PHOTO_IMPORT"))):
        if on and mod is None:
            messages.append("%s left out: pipeline module not loaded (%s)" % (name, why))
    use_city, use_photo = CITY_LAYERS and city is not None, PHOTO_FIXES and photo_fixes is not None
    if use_city:
        # buildings the map lacks (Overture); they lie inside the box, so the world keeps its size
        buildings.extend(other_track("city layers: buildings", messages, [], lambda: city.buildings(box, buildings, messages)))
    terrain = Terrain.from_ground(derived_dir, y0)
    if terrain is None:
        if (derived_dir / "buildings.json").exists() or (derived_dir / "trees.json").exists():
            # never mix lidar heights with a flat ground: every baseY and every tree would float or sink
            raise SystemExit("data/derived/ has lidar products but no ground raster (ground_1m.f32 + ground_1m.json). "
                             "Restore them from git, or rebuild with: python pipeline/run.py --lidar")
        terrain = Terrain.flat(box)
        messages.append("no data/derived/ground_1m.f32: flat terrain (run python pipeline/run.py --lidar)")
    elif tuple(float(v) for v in box) != terrain.box():
        messages.append("the lidar ground raster covers %s but the data now needs %s: re-run python pipeline/run.py --lidar"
                        % (terrain.box(), box))
    lidar = load_lidar_buildings(derived_dir)
    if lidar:
        missing = [b["id"] for b in buildings if b["id"] not in lidar and b.get("osm_type") != "overture"]
        if missing:
            messages.append("%d buildings have no record in data/derived/buildings.json (re-run --lidar): %s" % (len(missing), missing[:8]))
        meta_p = derived_dir / "lidar_meta.json"
        if meta_p.exists():
            measured = json.loads(meta_p.read_text(encoding="utf-8")).get("y0", {}).get("navd88Meters")
            if measured is not None and abs(measured - y0) > 0.005:
                messages.append("shared/frame.json has y0 = %s but the lidar stage measured %s beside Tower Hall" % (y0, measured))
    campus_poly = find_campus(areas)
    parts, unattached = attach_parts(buildings, areas)

    info = {}
    entries = [make_entry(b, campus_poly, parts.get(b["id"], []), terrain, lidar, y0, info) for b in buildings]
    duplicates, inside = find_nested(buildings)
    mark_nested(entries, duplicates, inside)
    spec_rep = merge_specs(entries, SPECS_DIR)
    for f, why in spec_rep["skipped"]:
        messages.append("data/building-specs/%s skipped: %s" % (f, why))
    for f, keys in spec_rep["dropped"]:
        messages.append("data/building-specs/%s: keys not in FacadeSpec dropped: %s" % (f, ", ".join(keys)))
    photo_buildings = []
    if use_photo:
        # small buildings seen on the photos; before the lead's overrides, which may change or skip them
        more = other_track("city photos: buildings", messages, entries, lambda: photo_fixes.add_buildings(entries, terrain.at, messages))
        photo_buildings = [e["id"] for e in more[len(entries):]]
        entries = [{k: v for k, v in e.items() if v is not None or k == "name"} if e["id"] in photo_buildings else e for e in more]
    overridden = apply_overrides(entries, messages)
    entries, duplicates, inside = drop_skipped(entries, info, duplicates, inside, overridden["skipped"], messages)
    rebase_info(entries, info)
    roofs_colored = roof_colors(entries, derived_dir, messages)
    props = load_props(PROPS_SRC, messages)

    out_dir.mkdir(parents=True, exist_ok=True)
    write_text(out_dir / "manifest.json",
               '{"buildings":[\n' + ",\n".join(dumps(e) for e in entries)
               + '\n],"version":1,"y0":' + dumps(coords.r(y0, 3)) + "}\n")
    # Landmark structures: floors, walls and blocks go out as they are; their terrain patches change the
    # ground from here on (terrain.bin, points, trees). Every baseY above was taken from the lidar ground,
    # so a model's patches never move its own anchor.
    structs, patches, struct_problems, grounds = structures.load_all(LANDMARKS_DIR)
    messages.extend(struct_problems)
    structures.write(out_dir / "structures.json", structs, patches)
    patched = structures.apply_patches(terrain, patches)
    terrain.quantize()
    if patches and terrain.h is None:
        messages.append("%d terrain patches not applied: the terrain is flat" % len(patches))
    else:
        idle = ["%s: %s" % (q["from"], q["name"]) for q in patched if q["nodes"] == 0]
        if idle:
            messages.append("%d terrain patches hold no terrain node (1 m grid) and change nothing: %s" % (len(idle), "; ".join(idle)))
    tmeta = terrain.write(out_dir)
    # Paths, areas, points and trees, in the agreed order: map and lidar, our own fixes, the city's
    # layers, the corrections from the city photos, the lead's overrides. They are written at the end.
    paths = build_paths(ways)
    area_feats, skipped = build_areas(areas, ways, {b["id"] for b in buildings}, messages)
    area_feats, areas_added, areas_changed, areas_removed = fix_areas(area_feats, AREA_FIXES[:1], messages)
    statue = victory_salute(terrain, derived_dir)
    same = next((q for q in props if q["id"] == statue["id"]), None)
    statue_is_prop = same is not None
    if statue_is_prop:
        # The prop draws it. The point stays for the directory and the picture check: at the prop's place, under its name.
        statue["tags"]["position:lidar"] = "%s,%s" % (statue["x"], statue["z"])
        statue["x"], statue["z"] = rxz(same["x"]), rxz(same["z"])
        statue["y"] = ry(terrain.at(statue["x"], statue["z"]))
        if same.get("name"):
            statue["name"] = same["name"]
        drawn_by = same["id"]
    else:
        drawn_by = statue_prop(statue, props)
    if drawn_by:
        statue["tags"]["prop"] = drawn_by
    point_feats = build_points(points, terrain, statue)
    campus_ring = next((f["polygon"]["outer"] for f in area_feats if f["kind"] == "campus"), None)
    trees, n_osm_trees, n_osm_kept, tree_rep = build_trees(points, terrain, derived_dir, messages, entries, campus_ring)
    before = {"paths": len(paths), "areas": len(area_feats), "points": len(point_feats), "trees": len(trees)}
    city_rep = {}
    if use_city:
        area_feats, point_feats, trees, city_rep = other_track(
            "city layers", messages, (area_feats, point_feats, trees, {}),
            lambda: city.merge(entries, area_feats, point_feats, trees, terrain, paths, messages))
    after_city = {"paths": len(paths), "areas": len(area_feats), "points": len(point_feats), "trees": len(trees)}
    if use_photo:
        paths, area_feats, trees, point_feats = other_track(
            "city photos", messages, (paths, area_feats, trees, point_feats),
            lambda: photo_fixes.apply(paths, area_feats, trees, point_feats, terrain.at, messages, species=rules.TREE_KEYS))
    after_photo = {"paths": len(paths), "areas": len(area_feats), "points": len(point_feats), "trees": len(trees)}
    area_feats, more_added, more_changed, more_removed = fix_areas(area_feats, AREA_FIXES[1:], messages)
    left = {f["id"] for f in area_feats}
    areas_removed = areas_removed + [i for i in more_removed if i not in areas_removed]
    areas_added = sorted((set(areas_added) | set(more_added)) & left)
    areas_changed = sorted(((set(areas_changed) | set(more_changed)) & left) - set(areas_added))
    steps_modeled = mark_modeled_steps(paths, grounds)
    finish_tree_ids(trees)     # for trees another track added
    off_road = clear_roadway(trees, entries, terrain, messages)
    write_array(out_dir / "paths.json", paths)
    write_array(out_dir / "areas.json", area_feats)
    write_array(out_dir / "points.json", point_feats)
    write_array(out_dir / "trees.json", trees)
    write_array(out_dir / "props.json", props)

    reports = reports_dir if reports_dir is not None else derived_dir / "reports"
    write_text(reports / "heights.md", heights_report(entries, info, lidar, y0, duplicates, inside, overridden))
    write_text(reports / "building-specs.md", specs_report(spec_rep))

    stats = {
        "buildings": len(entries),
        "byTier": count(e["tier"] for e in entries),
        "byHeightSource": count(e["heightSource"] for e in entries),
        "byHeightSourceCampus": count(e["heightSource"] for e in entries if e["campus"] or e["tier"] != "backdrop"),
        "byRoof": count(e["roof"]["shape"] for e in entries),
        "byStyle": count(e["material"]["style"] for e in entries),
        "campusFlag": sum(1 for e in entries if e["campus"]),
        "withParts": sum(1 for e in entries if e.get("parts")),
        "parts": sum(len(e.get("parts") or []) for e in entries),
        "builtAfterLidar": [e["id"] for e in entries if e.get("qa", {}).get("builtAfterLidar")],
        "osmPartsAttached": sum(len(v) for v in parts.values()),
        "osmPartsUnattached": [u[0] for u in unattached],
        "duplicates": {k: duplicates[k] for k in sorted(duplicates, key=numeric_id)},
        "inside": {k: inside[k] for k in sorted(inside, key=numeric_id)},
        "specs": {"merged": len(spec_rep["merged"]), "skipped": len(spec_rep["skipped"]), "dropped": len(spec_rep["dropped"]),
                  "folder": spec_rep["folder"]},
        "overridesApplied": len(overridden["changed"]),
        "overridesSkipped": list(overridden["skipped"]),
        "overrideNotes": list(overridden["notes"]),
        "osmBuildings": len(buildings),
        "props": [q["id"] for q in props],
        "paths": len(paths), "areas": len(area_feats), "areasSkipped": skipped,
        "stepsNotDrawn": steps_modeled,
        "otherTracks": {"cityLayers": city_rep, "photoBuildings": photo_buildings,
                        "counts": {"mapAndLidar": before, "afterCityLayers": after_city, "afterCityPhotos": after_photo}},
        "areasByKind": count(f["kind"] for f in area_feats),
        "areaFixes": {"added": areas_added, "changed": areas_changed, "removed": areas_removed},
        "points": len(point_feats), "pointsByKind": count(f["kind"] for f in point_feats),
        "trees": len(trees), "treesBySource": count(t["source"] for t in trees),
        "treesBySpecies": count(t.get("species", "(none)") for t in trees),
        "treesInCampus": sum(1 for t in trees if geom.point_in_polygon(t["x"], t["z"], campus_poly)),
        "osmTrees": n_osm_trees, "osmTreesKept": n_osm_kept, "treesAdded": tree_rep["added"], "treeSpecies": tree_rep["species"],
        "treesOffRoad": off_road, "roofColors": roofs_colored,
        "terrain": tmeta, "y0": y0, "worldBox": list(box),
        "terrainFiles": {"terrain.bin": 4 * tmeta["width"] * tmeta["depth"], "terrain16.bin": terrain.packed_bytes, "stepsPerMeter": TERRAIN_STEPS},
        "structures": {"buildings": len(structs), "floors": sum(len(q["floors"]) for q in structs),
                       "walls": sum(len(q["walls"]) for q in structs), "blocks": sum(len(q["blocks"]) for q in structs),
                       "patches": len(patched), "patchedNodes": sum(q["nodes"] for q in patched)},
        "statue": {"x": statue["x"], "y": statue["y"], "z": statue["z"], "source": statue["tags"]["source:position"],
                   "in": "props.json and points.json" if statue_is_prop else "points.json", "drawnByProp": drawn_by},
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
    print("buildings: %d   (campus flag: %d, with parts: %d, parts: %d)" % (s["buildings"], s["campusFlag"], s["withParts"], s["parts"]))
    print("  by tier:         %s" % s["byTier"])
    print("  by heightSource: %s" % s["byHeightSource"])
    print("     campus and landmark buildings only: %s" % s["byHeightSourceCampus"])
    print("  by roof shape:   %s" % s["byRoof"])
    print("  by style:        %s" % s["byStyle"])
    print("  flagged qa.builtAfterLidar: %d %s" % (len(s["builtAfterLidar"]), s["builtAfterLidar"]))
    print("  OSM building:part attached: %d, unattached: %d %s"
          % (s["osmPartsAttached"], len(s["osmPartsUnattached"]), s["osmPartsUnattached"]))
    print("  drawn twice in OSM: duplicates %s, inside another %s" % (s["duplicates"], s["inside"]))
    sp = s["specs"]
    print("  building specs: %s" % ("merged %d, skipped %d, with dropped keys %d" % (sp["merged"], sp["skipped"], sp["dropped"])
                                    if sp["folder"] else "data/building-specs/ does not exist yet"))
    print("  overrides applied: %d; entries removed by \"skip\": %d %s (%d OSM buildings, %d entries)"
          % (s["overridesApplied"], len(s["overridesSkipped"]), s["overridesSkipped"], s["osmBuildings"], s["buildings"]))
    for m in s["overrideNotes"]:
        print("    %s" % m)
    print("paths: %d   areas: %d (skipped %s)   points: %d" % (s["paths"], s["areas"], s["areasSkipped"], s["points"]))
    if s["stepsNotDrawn"]:
        print("  mapped steps a landmark models itself (drawn: false): %s"
              % ", ".join("%s (%s, %d %%)" % (q["id"], q["landmark"], round(q["share"] * 100)) for q in s["stepsNotDrawn"]))
    ot = s["otherTracks"]["counts"]
    if ot["mapAndLidar"] != ot["afterCityPhotos"] or s["otherTracks"]["photoBuildings"]:
        step = lambda a, b: ", ".join("%s %d -> %d" % (k, ot[a][k], ot[b][k]) for k in ("paths", "areas", "points", "trees") if ot[a][k] != ot[b][k]) or "no counts changed"  # noqa: E731
        print("  city layers: %s" % step("mapAndLidar", "afterCityLayers"))
        print("  city photos: %s; buildings added: %s" % (step("afterCityLayers", "afterCityPhotos"), s["otherTracks"]["photoBuildings"] or "none"))
    fx = s["areaFixes"]
    if fx["added"] or fx["changed"] or fx["removed"]:
        print("  area corrections: added %s, changed %s, removed %s" % (fx["added"], fx["changed"], fx["removed"]))
    print("trees: %d %s, %d inside the campus outline (OSM trees: %d, kept: %d)"
          % (s["trees"], s["treesBySource"], s["treesInCampus"], s["osmTrees"], s["osmTreesKept"]))
    print("  by species: %s" % s["treesBySpecies"])
    if s.get("treesOffRoad"):
        r = s["treesOffRoad"]
        print("  trunks in a roadway: %d, moved behind the curb: %d (%d of them now within 1 m of another tree), left out (more than %.1f m to move, or nowhere to go): %d"
              % (r["inRoad"], r["moved"], r["crowded"], roadway.MAX_MOVE, len(r["dropped"])))
    print("roof colors from the city photos: %d buildings" % s.get("roofColors", 0))
    sp = s["treeSpecies"]
    if s["treesAdded"] or sp:
        print("  added by data/fixes/trees.json: %d (at the end of the list)%s" % (s["treesAdded"], "" if not sp else
              "; species: %d named by lidar or inventory, %d decided by the rule (%d palms in rows, %d tall thin palms, %d by eye)"
              % (sp["named"], sp["decided"], sp["palmsInRows"], sp["tallThinPalms"], sp["byEye"])))
    t = s["terrain"]
    print("terrain: %s, %d x %d nodes every %g m, origin (%g, %g), Y %g..%g, y0 = %g m NAVD88"
          % (t["source"], t["width"], t["depth"], t["cell"], t["minX"], t["minZ"], t["minY"], t["maxY"], s["y0"]))
    st = s["structures"]
    print("structures: %d buildings, %d floors, %d walls, %d blocks; %d terrain patches set %d terrain nodes"
          % (st["buildings"], st["floors"], st["walls"], st["blocks"], st["patches"], st["patchedNodes"]))
    print("props: %d %s" % (len(s["props"]), s["props"]))
    print("statue: %s" % s["statue"])
    for m in s["messages"]:
        print("  note: %s" % m)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    build()
