"""OSM footprints in meters, the manifest anchor, and a building-aligned frame.

Three frames are used by landmark scripts:

    game     (x, z)   +x east, -z north, origin at the project origin   (shared/coords.py)
    blender  (X, Y)   +X east, +Y north, origin at the building anchor   (what is authored and exported)
    grid     (u, v)   the blender frame rotated by `theta` so the walls are axis-aligned;
                      +u is "grid east", +v is "grid north". Same origin as blender.

All lat/lon goes through coords.to_local(); nothing here does its own projection.
"""
import json
import math
import os

from . import paths
from .paths import coords


# ---------- raw OSM ----------

def _load(file):
    with open(os.path.join(paths.DATA_RAW, file), encoding="utf-8") as f:
        return json.load(f)["elements"]


def _ring(element):
    pts = [coords.to_local(p["lat"], p["lon"]) for p in element["geometry"]]
    out = []
    for p in pts:
        if not out or p != out[-1]:
            out.append(p)
    while len(out) > 1 and out[0] == out[-1]:
        out.pop()
    return out


def load_way(way_id, file="buildings.json"):
    """-> {"id", "tags", "ring"}; ring is [(x, z), ...] in the game frame, not closed."""
    for e in _load(file):
        if e.get("type") == "way" and e.get("id") == way_id:
            return {"id": "w%d" % way_id, "tags": e.get("tags", {}), "ring": _ring(e)}
    raise KeyError("way %s not in data/raw/%s" % (way_id, file))


def load_parts(ring, file="areas.json", margin=0.75):
    """building:part ways whose centroid lies inside `ring` (grown by `margin` m)."""
    cx, cz = centroid(ring)
    grown = [(cx + (x - cx) * (1 + margin / max(1e-6, math.hypot(x - cx, z - cz))),
              cz + (z - cz) * (1 + margin / max(1e-6, math.hypot(x - cx, z - cz)))) for x, z in ring]
    parts = []
    for e in _load(file):
        tags = e.get("tags", {})
        if e.get("type") != "way" or "building:part" not in tags or not e.get("geometry"):
            continue
        r = _ring(e)
        px, pz = centroid(r)
        if point_in_ring(px, pz, grown):
            def num(k):
                try:
                    return float(tags[k])
                except (KeyError, ValueError):
                    return None
            parts.append({"id": "w%d" % e["id"], "tags": tags, "ring": r, "height": num("height"),
                          "min_height": num("min_height") or 0.0, "ele": num("ele")})
    parts.sort(key=lambda p: p["id"])
    return parts


# ---------- 2D geometry (same formulas as pipeline/geom.py) ----------

def signed_area_xz(ring):
    s = 0.0
    n = len(ring)
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        s += x0 * z1 - x1 * z0
    return 0.5 * s


def area(ring):
    return abs(signed_area_xz(ring))


def centroid(ring):
    """Area centroid of a simple ring; this is the manifest `anchor` (x, z)."""
    a = cx = cz = 0.0
    n = len(ring)
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        w = x0 * z1 - x1 * z0
        a += w
        cx += (x0 + x1) * w
        cz += (z0 + z1) * w
    if abs(a) < 1e-12:
        return (sum(p[0] for p in ring) / n, sum(p[1] for p in ring) / n)
    return (cx / (3.0 * a), cz / (3.0 * a))


def point_in_ring(x, z, ring):
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, zi = ring[i]
        xj, zj = ring[j]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            inside = not inside
        j = i
    return inside


def grid_angle(ring):
    """Dominant wall direction, radians counter-clockwise from east, in (-45, 45] degrees.

    Length-weighted mean of edge directions modulo 90 degrees.
    """
    sx = sy = 0.0
    n = len(ring)
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        e, nn = x1 - x0, -(z1 - z0)
        length = math.hypot(e, nn)
        a = math.atan2(nn, e) * 4.0
        sx += length * math.cos(a)
        sy += length * math.sin(a)
    return math.atan2(sy, sx) / 4.0


def dist_point_ring(x, z, ring):
    """Distance from a point to the ring's boundary."""
    best = 1e30
    n = len(ring)
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        dx, dz = x1 - x0, z1 - z0
        L2 = dx * dx + dz * dz
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - x0) * dx + (z - z0) * dz) / L2))
        best = min(best, math.hypot(x - (x0 + t * dx), z - (z0 + t * dz)))
    return best


# ---------- frames ----------

class Frame:
    """Conversions between the game, blender and grid frames of one building."""

    def __init__(self, anchor_xz, theta):
        self.ax, self.az = anchor_xz
        self.theta = theta
        self.c, self.s = math.cos(theta), math.sin(theta)

    # game <-> blender
    def game_to_blender(self, x, z):
        return (x - self.ax, -(z - self.az))

    def blender_to_game(self, X, Y):
        return (X + self.ax, -Y + self.az)

    # blender <-> grid
    def blender_to_grid(self, X, Y):
        return (X * self.c + Y * self.s, -X * self.s + Y * self.c)

    def grid_to_blender(self, u, v):
        return (u * self.c - v * self.s, u * self.s + v * self.c)

    # game <-> grid
    def game_to_grid(self, x, z):
        return self.blender_to_grid(*self.game_to_blender(x, z))

    def grid_to_game(self, u, v):
        return self.blender_to_game(*self.grid_to_blender(u, v))


# ---------- manifest ----------

def manifest_entry(building_id):
    """The generated manifest entry for a building id ("w25774628"), or None if there is no manifest yet."""
    if not os.path.exists(paths.MANIFEST):
        return None
    with open(paths.MANIFEST, encoding="utf-8") as f:
        man = json.load(f)
    for b in man.get("buildings", []):
        if b.get("id") == building_id:
            return b
    return None


def building(way_id):
    """Everything a landmark script needs about one OSM building.

    -> {"id", "tags", "ring" (game), "parts", "anchor" (x, z), "anchor_source", "theta", "frame",
        "ring_grid" [(u, v)], "ring_blender" [(X, Y)], "manifest" (entry or None)}
    The anchor comes from the manifest when it exists, so the GLB origin is exactly where the game puts it;
    otherwise it is the footprint's area centroid, which is how the pipeline defines it.
    """
    b = load_way(way_id)
    own = centroid(b["ring"])
    entry = manifest_entry(b["id"])
    anchor, source = own, "footprint centroid (no manifest entry yet)"
    if entry and entry.get("anchor"):
        anchor = (float(entry["anchor"][0]), float(entry["anchor"][2]))
        source = "manifest anchor (own centroid differs by %.3f m)" % math.hypot(anchor[0] - own[0], anchor[1] - own[1])
    theta = grid_angle(b["ring"])
    frame = Frame(anchor, theta)
    b.update(
        anchor=anchor, anchor_source=source, theta=theta, frame=frame, manifest=entry,
        ring_grid=[frame.game_to_grid(x, z) for x, z in b["ring"]],
        ring_blender=[frame.game_to_blender(x, z) for x, z in b["ring"]],
        parts=load_parts(b["ring"]),
    )
    for p in b["parts"]:
        p["ring_grid"] = [frame.game_to_grid(x, z) for x, z in p["ring"]]
    return b
