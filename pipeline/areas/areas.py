"""The areas of the world: data/areas.json, their boxes in world meters, who owns what.

One grid for all: world meters from Tower Hall. Terrain nodes sit on whole meters, aerial photo tiles on the Web Mercator grid
of fetch_city_aerial.py, streaming tiles on multiples of 96 m. An area's terrain starts on the last node row of the areas above
it, so both have that row and nothing else in common.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [p for p in (str(ROOT / "pipeline"), str(ROOT / "shared")) if p not in sys.path]
import coords  # noqa: E402
import geom  # noqa: E402

FILE = ROOT / "data" / "areas.json"
#: ground around the boundary, for things that stick out of it (campus: 10 m past its outermost building)
MARGIN = 60
#: heights, trees and roofs are measured this far past the terrain, so nothing changes at its edge
WORK_MARGIN = 20
RASTER = 128
#: downloads reach this far past that
FETCH_MARGIN = 30


class Area:
    def __init__(self, entry, cache=None, public=None):
        self.name, self.priority, self.hold = entry["name"], entry["priority"], entry.get("hold")
        b = entry["boundary"]
        self.lonlat = [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])] if not isinstance(b[0], list) else [tuple(p) for p in b]
        self.ring = [coords.to_local(lat, lon) for lon, lat in self.lonlat]
        self.campus = self.name == "campus"
        self.terrain = None      # (minX, minZ, maxX, maxZ), whole meters
        self.fetch = tuple(entry["fetch"]) if "fetch" in entry else None
        self.above = []          # the areas that come first, highest priority first
        self.neighbors = []      # names
        self.uncovered = 0.0     # m2 of the boundary on nobody's terrain
        cache = Path(cache or ROOT / "data" / "cache" / "areas") / self.name
        self.cache = cache
        self.raw = ROOT / "data" / "raw" if self.campus else cache / "raw"
        self.derived = ROOT / "data" / "derived" if self.campus else cache / "derived"
        self.public = ROOT / "public" / "data" if self.campus else Path(public or ROOT / "public" / "data" / "areas") / self.name

    def work(self):
        """The box everything is measured and built on: terrain, boundary and WORK_MARGIN around. border.py cuts it down.

        Its corner lies a multiple of RASTER from the corner of campus: gaps in the lidar are filled on ever coarser rasters,
        and they are filled with the same heights only where those rasters coincide."""
        a, b, m, c = self.terrain, self.frame(), WORK_MARGIN, campus_terrain()
        x0, z0 = min(a[0], math.floor(b[0])) - m, min(a[1], math.floor(b[1])) - m
        return (c[0] + math.floor((x0 - c[0]) / RASTER) * RASTER, c[1] + math.floor((z0 - c[1]) / RASTER) * RASTER,
                max(a[2], math.ceil(b[2])) + m, max(a[3], math.ceil(b[3])) + m)

    def ask_box(self):
        """What OpenStreetMap is asked for: the work box as west, south, east, north. Campus was asked for its boundary."""
        return self.box() if self.campus else lonlat_box(self.work())

    def box(self):
        """West, south, east, north of the boundary."""
        lon, lat = zip(*self.lonlat)
        return min(lon), min(lat), max(lon), max(lat)

    def frame(self):
        """The boundary's box in world meters."""
        x, z = zip(*self.ring)
        return min(x), min(z), max(x), max(z)

    def touches(self, polygons):
        """Does a footprint (or a ring, or one point) lie in the boundary or cross it?"""
        for p in polygons:
            pts = p["outer"] if isinstance(p, dict) else p
            if any(geom.point_in_ring(x, z, self.ring) for x, z in pts):
                return True
            if len(pts) > 2 and any(geom.point_in_ring(x, z, pts) for x, z in self.ring):
                return True
            a, b = list(zip(pts, pts[1:] + pts[:1])), list(zip(self.ring, self.ring[1:] + self.ring[:1]))
            if len(pts) > 1 and any(geom._seg_intersect(s, t, u, v) for s, t in a for u, v in b):
                return True
        return False


def overlap(a, b):
    """Area two boxes share, m2."""
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def size(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def beside(box, other):
    """The largest part of `box` that lies wholly on one side of `other`. They share the edge between them."""
    if not overlap(box, other):
        return box
    x0, z0, x1, z1 = box
    parts = [(x0, z0, min(x1, other[0]), z1), (max(x0, other[2]), z0, x1, z1), (x0, z0, x1, min(z1, other[1])), (x0, max(z0, other[3]), x1, z1)]
    return max(parts, key=lambda p: (size(p), p))


def campus_terrain():
    """What the campus terrain file says; campus was there first and never moves."""
    m = json.loads((ROOT / "data" / "derived" / "ground_1m.json").read_text(encoding="utf-8"))
    return (m["minX"], m["minZ"], m["minX"] + (m["width"] - 1) * m["cell"], m["minZ"] + (m["depth"] - 1) * m["cell"])


def lonlat_box(box, margin=0.0):
    """World box -> west, south, east, north."""
    south, west = coords.to_latlon(box[0] - margin, box[3] + margin)
    north, east = coords.to_latlon(box[2] + margin, box[1] - margin)
    return tuple(round(v, 6) for v in (west, south, east, north))


def load(path=FILE, cache=None, public=None):
    """-> {name: Area}, highest priority first. SystemExit says what is wrong with the file.

    `cache`, `public`: other folders than data/cache/areas/ and public/data/areas/, for the self-test."""
    entries = json.loads(Path(path).read_text(encoding="utf-8"))["areas"]
    out = [Area(e, cache, public) for e in sorted(entries, key=lambda e: (e["priority"], e["name"]))]
    for what in ("name", "priority"):
        if len({getattr(a, what) for a in out}) != len(out):
            raise SystemExit("%s: every area needs its own %s" % (path, what))
    for i, a in enumerate(out):
        a.above = out[:i]
        if a.campus:
            a.terrain = campus_terrain()
            continue
        x0, z0, x1, z1 = a.frame()
        box = (float(math.floor(x0) - MARGIN), float(math.floor(z0) - MARGIN), float(math.ceil(x1) + MARGIN), float(math.ceil(z1) + MARGIN))
        for b in a.above:
            box = beside(box, b.terrain)
        if min(box[2] - box[0], box[3] - box[1]) < 8:
            raise SystemExit("area %s lies wholly on the terrain of %s: move its boundary outward" % (a.name, ", ".join(b.name for b in a.above)))
        a.terrain = box
        a.fetch = a.fetch or lonlat_box(a.work(), FETCH_MARGIN)
        # on a 2 m raster: the part of the boundary that no terrain carries
        boxes = [b.terrain for b in a.above] + [box]
        bare = [1 for x in range(int(x0) + 1, int(x1), 2) for z in range(int(z0) + 1, int(z1), 2)
                if geom.point_in_ring(x, z, a.ring) and not any(q[0] <= x <= q[2] and q[1] <= z <= q[3] for q in boxes)]
        a.uncovered = 4.0 * len(bare)
    for a in out:
        a.neighbors = [b.name for b in out if b is not a and a.terrain[0] <= b.terrain[2] and b.terrain[0] <= a.terrain[2]
                       and a.terrain[1] <= b.terrain[3] and b.terrain[1] <= a.terrain[3]]
    return {a.name: a for a in out}


def owner(areas, polygons):
    """The area a footprint, ring or point belongs to: the highest whose boundary it touches. None outside all of them."""
    return next((a for a in areas.values() if a.touches(polygons)), None)


def on_terrain(area, x, z):
    """Does this spot stand on the area's own terrain? The shared edge belongs to the higher area."""
    inside = lambda b: b[0] <= x <= b[2] and b[1] <= z <= b[3]  # noqa: E731
    return inside(area.terrain) and not any(inside(b.terrain) for b in area.above)


def world(areas):
    """public/data/world.json: the list the game and the tile builder read. Only areas that are built."""
    out = []
    for a in areas.values():
        meta = a.public / "terrain.json"
        if not meta.exists():
            continue
        files = {p.relative_to(a.public).as_posix(): p.stat().st_size for p in sorted(a.public.glob("*.json")) + sorted(a.public.glob("*.bin"))
                 + sorted((a.public / "nav").glob("*.json")) if p.name != "world.json"}
        out.append({"id": a.name, "priority": a.priority, "path": "data/" if a.campus else "data/areas/%s/" % a.name,
                    "bounds": list(a.terrain), "boundary": [[coords.r(x, 2), coords.r(z, 2)] for x, z in a.ring],
                    "neighbors": a.neighbors, "terrain": json.loads(meta.read_text(encoding="utf-8")), "files": files})
    return {"version": 1, "areas": out}
