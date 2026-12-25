"""Buildings, freeway decks, streets and lane lines of the surrounding city, from backdrop_osm.json.

Rules that matter:
  - Nothing here may touch the detailed area or a building that is already in public/data/manifest.json. Tested by
    geometry, not only by id: the volumes (building:part) of a manifest building carry ids of their own.
  - Houses become one to three boxes with a gable or hip roof; everything else is its simplified outline, extruded.
  - Every record gets a rank from its apparent size. build.py turns ranks into quality tiers.
"""
import math

import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import unary_union

import bd_common as bd
from bd_common import CITY, INNER, coords, rules

# Keep in step with STYLE in src/backdrop/facade.ts.
STYLE = {"plain": 0, "house": 1, "apartment": 2, "shop": 3, "office": 4, "ribbon": 5, "glass": 6, "tower": 7,
         "garage": 8, "hall": 9, "deck": 10}

WALLS = {
    "house": ["#e9e4d8", "#f2efe8", "#d9cdb8", "#cdbfa6", "#c7c9c4", "#a9b3b5", "#b9c2b0", "#dccb9f", "#b0896a",
              "#a39889", "#e3d3bd", "#efe6cf", "#d6d2c8", "#c2a58a"],
    "apartment": ["#e5d9c3", "#d8c5a7", "#efe9dc", "#c9b294", "#cbb8a0", "#bfae9a", "#dcd6cc", "#b98f73", "#e8dfcf",
                  "#c8c4ba"],
    "shop": ["#e6dfd0", "#d6cbb8", "#f0ede6", "#c4b7a3", "#b9b4ab", "#a5705a", "#d9d4c7", "#cfc1a8", "#e2d8c2"],
    "office": ["#dcd6ca", "#cfc6b6", "#e8e4dc", "#b8b2a7", "#c9beb0", "#d8d3c9", "#bfb09c"],
    "industrial": ["#d5d3cc", "#c3c6c4", "#b5b9bb", "#dcd7c9", "#c9c0ae", "#e4e2dc"],
    "garage": ["#cbc6bc", "#d5d1c8", "#bdb8ae"],
    "hall": ["#efeae0", "#e2d6c2", "#d2c4ac", "#c7a488"],
}
SHINGLES = ["#6d665f", "#7c746a", "#5c5a58", "#8a7c6c", "#77695c", "#9a8878", "#69625e", "#a27e67"]
FLAT_ROOFS = ["#b9b6b0", "#cfccc6", "#a5a29b", "#dedcd6", "#97948d"]

CSS = {"white": "#f2f0ea", "gray": "#8c8c8c", "grey": "#8c8c8c", "lightgray": "#cfcfcf", "lightgrey": "#cfcfcf",
       "brown": "#8a6248", "beige": "#e3d8c0", "tan": "#cdb491", "red": "#a2503f", "yellow": "#d9c37c",
       "black": "#34343a", "blue": "#6d86a0", "green": "#7e9178", "orange": "#c47f4e", "cream": "#ece2c8",
       "silver": "#bcbfc2", "maroon": "#6e3a34", "darkgray": "#6e6e6e", "darkgrey": "#6e6e6e", "pink": "#d6a99f"}

FREEWAY = ("motorway", "motorway_link")
STREET = ("primary", "secondary", "tertiary", "residential", "unclassified", "living_street", "busway",
          "primary_link", "secondary_link", "tertiary_link")


def hex01(s):
    s = s.lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    return tuple(int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def tag_color(v):
    if not v:
        return None
    v = v.strip().lower().replace(" ", "")
    v = CSS.get(v, v)
    if v.startswith("#") and len(v) in (4, 7) and all(ch in "0123456789abcdef" for ch in v[1:]):
        return hex01(v)
    return None


# ---------------------------------------------------------------------------- reading


def ring_xz(geometry):
    return [coords.to_local(p["lat"], p["lon"]) for p in geometry]


def polygon_of(e):
    """Shapely polygon (x, z) of a building way or multipolygon relation, or None."""
    if e["type"] == "way":
        g = e.get("geometry") or []
        if len(g) < 4 or g[0] != g[-1]:
            return None
        p = Polygon(ring_xz(g))
    else:
        outer, inner = [], []
        for m in e.get("members", []):
            g = m.get("geometry") if m["type"] == "way" else None
            if not g or len(g) < 4 or g[0] != g[-1]:
                continue
            (inner if m.get("role") == "inner" else outer).append(Polygon(ring_xz(g)).buffer(0))
        if not outer:
            return None
        p = unary_union(outer)
        if inner:
            p = p.difference(unary_union(inner))
    p = p if p.is_valid else p.buffer(0)
    return None if p.is_empty else p


def biggest(p):
    if isinstance(p, MultiPolygon) or p.geom_type == "GeometryCollection":
        ps = [g for g in p.geoms if g.geom_type == "Polygon"]
        return max(ps, key=lambda g: g.area) if ps else None
    return p if p.geom_type == "Polygon" else None


def polygons(p):
    if p.geom_type == "Polygon":
        return [p]
    return [g for g in getattr(p, "geoms", []) if g.geom_type == "Polygon"]


class Osm:
    def __init__(self):
        els = bd.read_json(bd.RAW / "backdrop_osm.json")["elements"]
        self.buildings, self.parts, self.ways, self.landuse = [], [], [], []
        for e in els:
            t = e.get("tags") or {}
            eid = {"way": "w", "relation": "r", "node": "n"}[e["type"]] + str(e["id"])
            if t.get("building") and t["building"] != "no":
                self.buildings.append((eid, t, e))
            elif t.get("building:part") and t["building:part"] != "no":
                self.parts.append((eid, t, e))
            elif e["type"] == "way" and "highway" in t and e.get("geometry"):
                self.ways.append((e["id"], t, ring_xz(e["geometry"]), e.get("nodes") or []))
            if e["type"] in ("way", "relation") and (t.get("landuse") or t.get("leisure") in ("park", "golf_course")
                                                     or t.get("amenity") in ("school", "parking")):
                p = polygon_of(e)
                if p is not None:
                    self.landuse.append((eid, t, p))
        key = lambda r: (r[0][0], int(r[0][1:]))  # noqa: E731
        self.buildings.sort(key=key)
        self.parts.sort(key=key)
        self.landuse.sort(key=key)
        self.ways.sort(key=lambda r: r[0])


# ---------------------------------------------------------------------------- what a building looks like


def height_of(tags, kind, area):
    h = rules.parse_length(tags.get("height"))
    if h is not None and 1.5 <= h <= 200:
        return h, True
    lv = rules.parse_levels(tags)
    if lv:
        return lv * rules.storey_height(kind) + 0.8, True
    return rules.default_height(kind, area), False


def min_height_of(tags, kind):
    h = rules.parse_length(tags.get("min_height"))
    if h is not None:
        return max(0.0, h)
    lv = rules.parse_number(tags.get("building:min_level"))
    return max(0.0, lv * rules.storey_height(kind)) if lv else 0.0


def pick_style(bid, tags, kind, area, height, zone):
    """-> (style, wall palette). Same first-match-wins idea as pipeline/rules.py, on fewer styles."""
    amenity = tags.get("amenity")
    if kind in ("roof", "carport", "silo", "service", "storage_tank", "hut"):
        return "plain", "industrial"
    if kind == "parking" or tags.get("parking") == "multi-storey" or (amenity == "parking" and height > 5):
        return "garage", "garage"
    if kind in ("church", "chapel", "cathedral", "religious", "temple", "synagogue") or amenity == "place_of_worship":
        return "hall", "hall"
    if height >= 38:
        return ("tower" if kind in ("apartments", "residential", "hotel") else ("ribbon", "office", "glass")[int(bd.stable(bid, "st") * 3)]), "office"
    if kind in ("industrial", "warehouse", "hangar") or (zone == "industrial" and kind == "yes"):
        return "hall", "industrial"
    if kind in ("apartments", "hotel", "dormitory"):
        return "apartment", "apartment"
    if kind in ("retail", "supermarket", "commercial", "kiosk") or (zone in ("retail", "commercial") and kind == "yes"):
        return ("shop", "shop") if height < 9.5 else ("office", "office")
    if kind in ("office", "civic", "public", "government", "hospital", "school", "university", "college", "grandstand"):
        return ("ribbon", "office") if height >= 7 else ("shop", "office")
    if area < 62 and height < 5.2:
        return "plain", "house"
    if area < 340 and height < 10.5:
        return "house", "house"
    if height >= 6.0 and area < 2600:
        return "apartment", "apartment"
    return "shop", "shop"


def is_pitched(bid, tags, style, area, height):
    shape = tags.get("roof:shape")
    if shape:
        return shape not in ("flat", "skillion")
    if style == "house":
        return True
    if style == "plain":
        return area > 24 and bd.stable(bid, "p") < 0.75 and height < 6
    if style == "apartment":
        return area < 900 and height < 13 and bd.stable(bid, "p") < 0.62
    return False


# ---------------------------------------------------------------------------- shapes


def wall_angle(p):
    """Direction of the walls in [-45, 45) degrees as radians: length-weighted, folded to a right angle."""
    xy = np.asarray(p.exterior.coords)
    d = np.diff(xy, axis=0)
    a4 = np.arctan2(d[:, 1], d[:, 0]) * 4
    w = np.hypot(d[:, 0], d[:, 1])
    return math.atan2(float((w * np.sin(a4)).sum()), float((w * np.cos(a4)).sum())) / 4


def merge_close(v, tol):
    v = np.sort(v)
    out = [[v[0]]]
    for q in v[1:]:
        if q - out[-1][-1] < tol:
            out[-1].append(q)
        else:
            out.append([q])
    return [float(np.mean(g)) for g in out]


def rectangles(p, limit=3):
    """Cover a mostly right-angled outline with up to `limit` rectangles.

    Returns (angle, [(u0, v0, u1, v1), ...], covered fraction) in the frame turned by `angle`; largest first.
    """
    a = wall_angle(p)
    ca, sa = math.cos(a), math.sin(a)
    xy = np.asarray(p.exterior.coords)[:-1]
    u = xy[:, 0] * ca + xy[:, 1] * sa
    v = -xy[:, 0] * sa + xy[:, 1] * ca
    us, vs = merge_close(u, 0.7), merge_close(v, 0.7)
    if len(us) < 2 or len(vs) < 2 or len(us) > 16 or len(vs) > 16:
        return a, [], 0.0
    cu = [(us[i] + us[i + 1]) / 2 for i in range(len(us) - 1)]
    cv = [(vs[j] + vs[j + 1]) / 2 for j in range(len(vs) - 1)]
    gu, gv = np.meshgrid(cu, cv, indexing="ij")
    inside = shapely.contains_xy(p, gu * ca - gv * sa, gu * sa + gv * ca)
    total = sum((us[i + 1] - us[i]) * (vs[j + 1] - vs[j]) for i in range(len(cu)) for j in range(len(cv)) if inside[i, j])
    left = inside.copy()
    out, covered = [], 0.0
    while len(out) < limit:
        best = None
        for i0 in range(len(cu)):
            ok = np.ones(len(cv), dtype=bool)
            for i1 in range(i0, len(cu)):
                ok &= left[i1]
                j = 0
                while j < len(cv):
                    if ok[j]:
                        j0 = j
                        while j < len(cv) and ok[j]:
                            j += 1
                        w, h = us[i1 + 1] - us[i0], vs[j] - vs[j0]
                        if min(w, h) >= 2.2 and (best is None or w * h > best[0] + 1e-6):
                            best = (w * h, i0, i1, j0, j - 1)
                    else:
                        j += 1
        if best is None or best[0] < 9:
            break
        _, i0, i1, j0, j1 = best
        out.append((us[i0], vs[j0], us[i1 + 1], vs[j1 + 1]))
        left[i0:i1 + 1, j0:j1 + 1] = False
        covered += best[0]
    return a, out, (covered / total if total > 0 else 0.0)


def gable_boxes(bid, p, top, hip_share=0.45):
    """Boxes with a ridge for a house outline: [(x, z, angle, halfL, halfW, wallH, rise, hip)], or None."""
    a, rects, cover = rectangles(p)
    if not rects or cover < 0.8 or p.area < 0.7 * sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects):
        return None
    ca, sa = math.cos(a), math.sin(a)
    pitch = 0.36 + 0.14 * bd.stable(bid, "pitch")
    hip = bd.stable(bid, "hip") < hip_share
    out = []
    m = rects[0]
    for k, (u0, v0, u1, v1) in enumerate(rects):
        along_u = (u1 - u0) >= (v1 - v0)
        if k > 0:
            # A wing: its ridge runs into the main roof, so push the box in as far as the main ridge.
            mu, mv = (m[0] + m[2]) / 2, (m[1] + m[3]) / 2
            if u0 >= m[2] - 0.8:
                u0, along_u = min(u0, max(m[0], mu)), True
            elif u1 <= m[0] + 0.8:
                u1, along_u = max(u1, min(m[2], mu)), True
            elif v0 >= m[3] - 0.8:
                v0, along_u = min(v0, max(m[1], mv)), False
            elif v1 <= m[1] + 0.8:
                v1, along_u = max(v1, min(m[3], mv)), False
        hl, hw = (u1 - u0) / 2, (v1 - v0) / 2
        ang = a
        if not along_u:
            hl, hw, ang = hw, hl, a + math.pi / 2
        cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
        rise = min(pitch * hw, 0.5 * top, 4.0)
        wall = max(2.3, top - rise)
        out.append((cu * ca - cv * sa, cu * sa + cv * ca, ang % math.pi, hl, hw, wall, rise, hip and k == 0))
    return out


def outline(p, tol):
    """Simplified single ring of a polygon, holes joined in by a slit. Counter-clockwise seen from above."""
    q = p.simplify(tol)
    if q.is_empty or not q.is_valid or q.geom_type != "Polygon" or q.area < 0.6 * p.area:
        q = p.simplify(tol / 4)
        q = q if q.is_valid and q.geom_type == "Polygon" else p
    ring = [tuple(c) for c in q.exterior.coords][:-1]
    if Polygon(ring).exterior.is_ccw:  # (x, z) with z pointing south: is_ccw here means clockwise seen from above
        ring.reverse()
    for h in q.interiors:
        hr = [tuple(c) for c in h.coords][:-1]
        if Polygon(hr).area < 150:
            continue
        if not Polygon(hr).exterior.is_ccw:
            hr.reverse()
        i, j = min(((i, j) for i in range(len(ring)) for j in range(len(hr))),
                   key=lambda ij: (math.hypot(ring[ij[0]][0] - hr[ij[1]][0], ring[ij[0]][1] - hr[ij[1]][1]), ij))
        ring = ring[:i + 1] + hr[j:] + hr[:j + 1] + ring[i:]
    return ring


# ---------------------------------------------------------------------------- roof colours from the imagery


def roof_colors(records, tiles):
    """Mean picture colour (linear) over each footprint, from public-domain aerial imagery. None if hidden by trees."""
    h, w = tiles.rgb.shape[:2]
    lab = Image.new("I", (w, h), 0)
    draw = ImageDraw.Draw(lab)
    for i, r in enumerate(records):
        for p in polygons(r["poly"]):
            xy = np.asarray(p.exterior.coords)
            px, py = tiles.pixel(xy[:, 0], xy[:, 1])
            draw.polygon([(float(a), float(b)) for a, b in zip(px, py)], fill=i + 1)
    lab = np.asarray(lab).ravel()
    n = np.bincount(lab, minlength=len(records) + 1).astype(np.float64)
    out = np.zeros((len(records) + 1, 3))
    for k in range(3):
        out[:, k] = np.bincount(lab, weights=bd.srgb_to_linear(tiles.rgb[..., k].ravel() / 255.0), minlength=len(records) + 1)
    out /= np.maximum(n, 1)[:, None]
    return out[1:], n[1:]


# ---------------------------------------------------------------------------- the build


def manifest_shapes():
    m = bd.read_json(bd.ROOT / "public" / "data" / "manifest.json")
    ids, shapes = set(), []
    for b in m["buildings"]:
        ids.add(b["id"])
        for poly in b["footprint"]:
            q = Polygon(poly["outer"], poly.get("holes") or [])
            shapes.append(q if q.is_valid else q.buffer(0))
    return ids, shapes


def build_buildings(osm, tiles, overrides, report):
    ids, shapes = manifest_shapes()
    known = shapely.STRtree(shapes)
    known_union = unary_union(shapes)
    shapely.prepare(known_union)
    box = shapely.box(*INNER)
    city = shapely.box(*CITY)
    zones = [(t.get("landuse") or t.get("leisure") or t.get("amenity"), p) for _, t, p in osm.landuse]
    zone_tree = shapely.STRtree([p for _, p in zones])
    rank = {"industrial": 0, "commercial": 1, "retail": 2, "school": 3, "residential": 4}

    def zone_at(p):
        c = p.representative_point()
        hits = [zones[i][0] for i in sorted(zone_tree.query(c, predicate="within"))]
        hits = [z for z in hits if z in rank]
        return min(hits, key=lambda z: rank[z]) if hits else None

    dropped = {"in manifest": 0, "same place as a manifest building": 0, "inside the detailed area": 0, "outside": 0,
               "no shape": 0, "too small": 0, "trimmed": 0, "part of a manifest building": 0, "override: skip": 0}

    def admit(p):
        """The polygon with anything that belongs to the detailed area removed, or None."""
        if p.intersects(box):
            dropped["inside the detailed area"] += 1
            return None
        if known_union.intersects(p):
            over = p.intersection(known_union).area
            if over > 0.4 * p.area:
                dropped["same place as a manifest building"] += 1
                return None
            if over > 0.02:
                near = unary_union([shapes[i] for i in sorted(known.query(p))]).buffer(0.25)
                p = biggest(p.difference(near))
                dropped["trimmed"] += 1
                if p is None:
                    return None
        return p

    # Volumes first: which building does each one belong to?
    polys = {}
    for bid, tags, e in osm.buildings:
        p = polygon_of(e)
        if p is not None:
            polys[bid] = p
    order = [b[0] for b in osm.buildings if b[0] in polys]
    tree = shapely.STRtree([polys[b] for b in order])
    parts_of = {}
    for pid, tags, e in osm.parts:
        p = polygon_of(e)
        if p is None or p.area < 4:
            continue
        hits = [(p.intersection(polys[order[i]]).area, order[i]) for i in sorted(tree.query(p))]
        hits = [h for h in hits if h[0] > 0.3 * p.area]
        home = max(hits)[1] if hits else None
        if home in ids or known_union.intersection(p).area > 0.4 * p.area:
            dropped["part of a manifest building"] += 1
            continue
        parts_of.setdefault(home, []).append((pid, tags, p))

    records = []

    def add(bid, tags, kind, p, h, lo, style, palette, over, sure):
        wall = tag_color(over.get("wall")) or tag_color(tags.get("building:colour"))
        if wall is None:
            pal = WALLS[palette]
            wall = hex01(pal[int(bd.stable(bid, "wall") * len(pal))])
        roof = tag_color(over.get("roof")) or tag_color(tags.get("roof:colour"))
        records.append({"id": bid, "tags": tags, "poly": p, "h": h, "lo": lo, "style": style, "wall": wall,
                        "roof": roof, "sure": sure, "tower": h >= 38 or "style" in over})

    for bid, tags, _ in osm.buildings:
        if bid in ids:
            dropped["in manifest"] += 1
            continue
        over = overrides.get(bid, {})
        if over.get("skip"):
            dropped["override: skip"] += 1
            continue
        p = polys.get(bid)
        if p is None:
            dropped["no shape"] += 1
            continue
        if not p.representative_point().within(city):
            dropped["outside"] += 1
            continue
        p = admit(p)
        if p is None:
            continue
        kind = tags["building"]
        if p.area < 20:
            dropped["too small"] += 1
            continue
        h, sure = height_of(tags, kind, p.area)
        h = over.get("height", h)
        style, palette = pick_style(bid, tags, kind, p.area, h, zone_at(p))
        style = over.get("style", style)
        volumes = []
        for pid, pt, q in parts_of.get(bid, []):
            q = admit(q)
            if q is None or pid in over.get("dropParts", []):
                continue
            o2 = overrides.get(pid, {})
            ph, _ = height_of({**{k: v for k, v in tags.items() if k in ("height", "building:levels")}, **pt}, kind, q.area)
            volumes.append((pid, pt, q, o2.get("height", ph), min_height_of(pt, kind), o2))
        covered = unary_union([v[2] for v in volumes]).intersection(p).area / p.area if volumes else 0.0
        if covered < 0.7:
            # Without full cover the outline itself is a volume; next to parts it is the low base.
            base_h = h
            if volumes and "height" not in over and rules.parse_length(tags.get("height")) is not None:
                tallest = max(v[3] for v in volumes)
                base_h = min(h, 8.0) if tallest > 1.4 * h or abs(tallest - h) < 1 else h
            add(bid, tags, kind, p, base_h, 0.0, style, palette, over, sure)
        for pid, pt, q, ph, lo, o2 in volumes:
            merged = {**over, **o2}
            st = o2.get("style") or over.get("style") or style
            add(pid, {**tags, **pt}, kind, q, ph, lo if lo < ph - 0.5 else 0.0, st, palette, {**merged, "style": st} if (over or o2) else {}, True)
        for k, ex in enumerate(over.get("add", [])):
            # Hand-placed volume on this building: a scaled copy of its outline, e.g. a crown or a plant room.
            q = shapely.affinity.scale(p, ex.get("sx", 0.6), ex.get("sz", 0.6), origin="centroid")
            add("%s+%d" % (bid, k), tags, kind, q, ex["to"], ex["from"], ex.get("style", "plain"), palette, {**over, **ex}, True)
    # Volumes nobody claims (a tower mapped only as parts).
    for pid, pt, q in parts_of.get(None, []):
        q = admit(q)
        if q is None or not q.representative_point().within(city):
            continue
        kind = pt["building:part"] if pt["building:part"] != "yes" else "office"
        o2 = overrides.get(pid, {})
        ph, sure = height_of(pt, kind, q.area)
        style, palette = pick_style(pid, pt, kind, q.area, ph, None)
        add(pid, pt, kind, q, o2.get("height", ph), min_height_of(pt, kind), o2.get("style", style), palette, o2, sure)

    # Roof colours: what the roof really looks like from the air, tree-covered ones from a shingle list.
    seen, count = roof_colors(records, tiles)
    for r, c, n in zip(records, seen, count):
        if r["roof"] is not None:
            continue
        pal = SHINGLES if r["style"] in ("house", "plain") else FLAT_ROOFS
        green = c[1] - max(c[0], c[2])
        if n < 4 or green > 0.012 or float(c.mean()) < 0.03:
            r["roof"] = hex01(pal[int(bd.stable(r["id"], "roof") * len(pal))])
        else:
            lum = float(c @ (0.2126, 0.7152, 0.0722))
            c = lum + (c - lum) * 1.15
            r["roof"] = tuple(bd.linear_to_srgb(np.clip(c * 0.72, 0.03, 0.62)))

    boxes, outlines = [], []
    for r in records:
        p, h, lo = r["poly"], r["h"], r["lo"]
        c = p.centroid
        d = float(bd.dist_to_inner(c.x, c.y))
        seed = int(bd.stable(r["id"], "seed") * 256)
        base = {"id": r["id"], "style": STYLE[r["style"]], "wall": bd.rgb565(r["wall"]), "roof": bd.rgb565(r["roof"]),
                "seed": seed, "x": c.x, "z": c.y, "d": d, "tower": r["tower"]}
        size = math.sqrt(p.area)
        rank_value = float(bd.apparent(size * (h - lo), c.x, c.y))
        done = False
        if lo == 0 and is_pitched(r["id"], r["tags"], r["style"], p.area, h) and p.geom_type == "Polygon":
            bx = gable_boxes(r["id"], p, h)
            if bx and all(b[3] <= 38 and b[4] <= 38 and b[5] <= 25 for b in bx):
                keep = bx if d < 700 else bx[:1]
                for k, b in enumerate(keep):
                    boxes.append({**base, "box": b, "rank": rank_value * (1 if k == 0 else 0.7), "tris": 14, "part": k})
                done = True
        if done:
            continue
        # Far or plain rectangles: a flat box is enough.
        mrr = p.minimum_rotated_rectangle
        if mrr.geom_type == "Polygon" and mrr.area > 0 and lo == 0 and h <= 25 and not r["tower"]:
            fill = p.area / mrr.area
            if fill > (0.9 if d < 500 else 0.72):
                xy = list(mrr.exterior.coords)
                e0 = math.hypot(xy[1][0] - xy[0][0], xy[1][1] - xy[0][1])
                e1 = math.hypot(xy[2][0] - xy[1][0], xy[2][1] - xy[1][1])
                ang = math.atan2(xy[1][1] - xy[0][1], xy[1][0] - xy[0][0]) % math.pi
                k = math.sqrt(fill)
                if e0 / 2 * k <= 38 and e1 / 2 * k <= 38:
                    boxes.append({**base, "box": (mrr.centroid.x, mrr.centroid.y, ang, e0 / 2 * k, e1 / 2 * k, h, 0.0, False),
                                  "rank": rank_value, "tris": 14, "part": 0})
                    continue
        tol = 0.35 if d < 200 or r["tower"] else (0.8 if d < 700 else 1.8)
        for k, q in enumerate(polygons(p)):
            if q.area < 12:
                continue
            ring = outline(q, tol)
            if len(ring) < 3 or len(ring) > 250:
                continue
            outlines.append({**base, "ring": ring, "h": h, "lo": lo, "rank": rank_value, "tris": 3 * len(ring) - 2, "part": k})

    # The promise of this module, measured on what is shipped.
    worst, touching = 0.0, 0
    shipped = [box_polygon(b["box"]) for b in boxes] + [Polygon(o["ring"]).buffer(0) for o in outlines]
    for q in shipped:
        if known_union.intersects(q):
            over = q.intersection(known_union).area
            worst = max(worst, over)
            touching += over > 1.0
    in_box = sum(q.intersection(box).area > 0.5 for q in shipped)
    report["buildings"] = {"records": len(records), "boxes": len(boxes), "outlines": len(outlines),
                           "dropped": {k: v for k, v in sorted(dropped.items()) if v}}
    report["overlap"] = {"withManifestOver1m2": int(touching), "largestM2": coords.r(worst, 2), "insideDetailedArea": int(in_box)}
    return boxes, outlines


def box_polygon(b):
    x, z, a, hl, hw = b[:5]
    ca, sa = math.cos(a), math.sin(a)
    return Polygon([(x + ca * u - sa * v, z + sa * u + ca * v) for u, v in ((-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw))])


# ---------------------------------------------------------------------------- streets


def street_width(tags):
    if tags["highway"] in FREEWAY:
        lanes = rules.parse_number(tags.get("lanes")) or (3 if tags["highway"] == "motorway" else 1)
        return lanes * 3.65 + (4.6 if tags["highway"] == "motorway" else 3.0)
    return rules.path_width({**tags, "highway": "unclassified" if tags["highway"] in ("living_street", "busway") else tags["highway"]})


def on_ground(tags):
    """False for anything that does not lie on the ground: bridges, tunnels, other layers."""
    if tags.get("bridge", "no") != "no" or tags.get("tunnel", "no") != "no":
        return False
    layer = rules.parse_number(tags.get("layer"))
    return not layer


def build_streets(osm, report):
    """Ground-level streets as simplified lines, and painted lane lines with gaps at crossings."""
    streets, use = [], {}
    for wid, t, pts, nodes in osm.ways:
        if t["highway"] not in STREET or not on_ground(t) or len(pts) < 2:
            continue
        w = street_width(t)
        streets.append({"id": wid, "tags": t, "pts": pts, "nodes": nodes, "w": w})
        for n in nodes:
            use.setdefault(n, []).append((t.get("name") or str(wid), w))
    lines = []
    for s in streets:
        t = s["tags"]
        name = t.get("name") or str(s["id"])
        ls = LineString(s["pts"])
        if ls.length < 6:
            continue
        # Stay clear of every crossing street: half its width, the crosswalk and the stop line.
        cuts = []
        for n, q in zip(s["nodes"], s["pts"]):
            others = [w for nm, w in use.get(n, []) if nm != name]
            if others:
                cuts.append(Point(q).buffer(max(others) / 2 + 6.5, 6))
        body = ls.difference(unary_union(cuts)) if cuts else ls
        body = body.difference(shapely.box(*INNER))
        parts = [body] if body.geom_type == "LineString" else [g for g in getattr(body, "geoms", []) if g.geom_type == "LineString"]
        lanes = rules.parse_number(t.get("lanes")) or (4 if t["highway"] == "primary" else 2)
        oneway = t.get("oneway") == "yes"
        major = t["highway"] in ("primary", "secondary", "tertiary")
        marks = []
        if oneway:
            marks = [((i - lanes / 2) * 3.3, 1) for i in range(1, int(lanes))]
        elif major or lanes >= 3:
            marks = [(0.0, 0)]
            side = int(lanes // 2)
            for i in range(1, side):
                marks += [(i * 3.3, 1), (-i * 3.3, 1)]
        for g in parts:
            if g.length < 10:
                continue
            for off, kind in marks:
                q = g if off == 0 else g.parallel_offset(abs(off), "left" if off > 0 else "right", join_style=2)
                if q.is_empty or q.geom_type != "LineString":
                    continue
                xy = list(q.simplify(0.25).coords)
                for a, b in zip(xy, xy[1:]):
                    if math.hypot(b[0] - a[0], b[1] - a[1]) > 1.5:
                        mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
                        lines.append({"seg": (a[0], a[1], b[0], b[1]), "kind": kind, "d": float(bd.dist_to_inner(mx, mz))})
    out = []
    for s in streets:
        ls = LineString(s["pts"]).simplify(0.2)
        out.append({"pts": list(ls.coords), "w": s["w"], "kind": s["tags"]["highway"], "name": s["tags"].get("name"), "id": s["id"]})
    report["streets"] = {"ways": len(out), "km": coords.r(sum(LineString(o["pts"]).length for o in out) / 1000, 1), "laneLines": len(lines)}
    return out, lines


def build_lamps(streets):
    """Street lamp positions, most visible first: one every 45 m, on alternating sides. Lit points at night, nothing else."""
    out = []
    for s in streets:
        side, left = 1, 22.0
        for (ax, az), (bx, bz) in zip(s["pts"], s["pts"][1:]):
            n = math.hypot(bx - ax, bz - az)
            if n < 1e-6:
                continue
            ux, uz = (bx - ax) / n, (bz - az) / n
            while left < n:
                off = side * (s["w"] / 2 + 0.6)
                x, z = ax + ux * left - uz * off, az + uz * left + ux * off
                d = float(bd.dist_to_inner(x, z))
                if d > 1.0:
                    out.append((d, round(x, 1), round(z, 1)))
                side, left = -side, left + 45.0
            left -= n
    # Nearer first, but thinned evenly: every fourth lamp of the whole city comes before the rest.
    out.sort()
    order = [p for k in range(4) for p in out[k::4]]
    return [(x, z) for _, x, z in order]


def build_exits(streets):
    """Where a street leaves the detailed area: what a barrier or a closure has to cover."""
    edge = shapely.box(*INNER).exterior
    out = []
    for s in streets:
        hit = LineString(s["pts"]).intersection(edge)
        for g in ([hit] if hit.geom_type == "Point" else list(getattr(hit, "geoms", []))):
            if g.geom_type == "Point":
                side = min((abs(g.x - INNER[0]), "west"), (abs(g.x - INNER[2]), "east"), (abs(g.y - INNER[1]), "north"), (abs(g.y - INNER[3]), "south"))[1]
                out.append({"kind": s["kind"], "name": s["name"], "side": side, "width": coords.r(s["w"], 1), "x": coords.r(g.x, 1), "z": coords.r(g.y, 1)})
    out.sort(key=lambda e: (e["side"], e["x"], e["z"], e["name"] or ""))
    return out


# ---------------------------------------------------------------------------- freeways


def build_decks(osm, dem, ground, report):
    """Freeway carriageways as ribbons with their own heights: I-280 passes 320 m south of campus on a 6 m bank.

    `dem` is the real surface, `ground` the same with the freeway banks taken out. Bridges are bare in the elevation
    data (it shows the street below), so their height is interpolated between the banks at both ends.
    """
    ways = [(wid, t, pts, nodes) for wid, t, pts, nodes in osm.ways
            if t["highway"] in FREEWAY and t.get("tunnel", "no") == "no" and len(pts) >= 2]
    node_y = {}
    raised = lambda t: not on_ground(t)  # noqa: E731
    for wid, t, pts, nodes in ways:
        if raised(t):
            continue
        for n, q in zip(nodes, pts):
            node_y.setdefault(n, []).append(float(dem(np.array([q[0]]), np.array([q[1]]))[0]))
    fixed = {n: sum(v) / len(v) for n, v in node_y.items()}
    # Bridge nodes: relax along the ways between fixed ends, never lower than 5.4 m over the ground below.
    links, pos = {}, {}
    for wid, t, pts, nodes in ways:
        if not raised(t):
            continue
        for a, b, pa, pb in zip(nodes, nodes[1:], pts, pts[1:]):
            d = max(1.0, math.hypot(pb[0] - pa[0], pb[1] - pa[1]))
            links.setdefault(a, []).append((b, d))
            links.setdefault(b, []).append((a, d))
            pos[a], pos[b] = pa, pb
    free = sorted(n for n in links if n not in fixed)
    low = {n: float(ground(np.array([pos[n][0]]), np.array([pos[n][1]]))[0]) for n in free}
    y = {**fixed, **{n: low[n] + 6.5 for n in free}}
    for _ in range(400):
        for n in free:
            w = [(1 / d, y[m]) for m, d in links[n]]
            y[n] = max(low[n] + 5.4, sum(a * b for a, b in w) / sum(a for a, _ in w))
    out = []
    for wid, t, pts, nodes in ways:
        mid = LineString(pts).interpolate(0.5, normalized=True)
        d = float(bd.dist_to_inner(mid.x, mid.y))
        if d > 1700 or not (CITY[0] < mid.x < CITY[2] and CITY[1] < mid.y < CITY[3]):
            continue
        ls = LineString(pts)
        along = [ls.project(Point(q)) for q in pts]
        ys = [y[n] for n in nodes]
        # Fewer, evenly useful points: keep the simplified line, heights by interpolation.
        q = ls.simplify(0.6)
        stations = sorted({coords.r(ls.project(Point(c)), 2) for c in q.coords} | {coords.r(v, 2) for v in np.arange(0, ls.length, 60.0)})
        if len(stations) < 2:
            continue
        rows = []
        for s in stations:
            g = ls.interpolate(s)
            top = float(np.interp(s, along, ys))
            gy = float(ground(np.array([g.x]), np.array([g.y]))[0])
            rows.append((g.x, g.y, top, gy))
        lift = max(r[2] - r[3] for r in rows)
        out.append({"id": wid, "rows": rows, "w": street_width(t), "bridge": raised(t), "d": d, "lift": lift,
                    "tris": (len(rows) - 1) * (8 if raised(t) else 6), "rank": float(bd.apparent(ls.length * max(1.5, lift), mid.x, mid.y))})
    report["freeway"] = {"ribbons": len(out), "bridges": sum(o["bridge"] for o in out), "highestDeckM": coords.r(max(o["lift"] for o in out), 1)}
    return out


def freeway_lines(osm):
    return [(LineString(pts), street_width(t)) for _, t, pts, _ in osm.ways if t["highway"] in FREEWAY and len(pts) >= 2]
