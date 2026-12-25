"""Buildings that OpenStreetMap lacks, from Overture Maps -> city_overture.json, which merge.py reads.

    .venv/Scripts/python -I -X utf8 pipeline/city_layers/overture.py            campus
    .venv/Scripts/python -I -X utf8 pipeline/city_layers/overture.py --list     every outline and why it is in or out

An outline gets in when all of this holds:
  - none of its sources is OpenStreetMap, and at least one is not a Google dataset;
  - it touches the area's box (the box OpenStreetMap was fetched with), lies wholly on its terrain and is no building
    of the map already;
  - it is at least 15 m2 and not underground;
  - lidar (2020) has a roof inside it: 2 m or higher on at least a third of it;
  - somebody looked at it in the 2026 photo and wrote its kind in seen.json ("overture"). New ones are printed.
Height: the 90th percentile of the lidar roof points inside. Outline: Overture, moved by SHIFT.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(ROOT / "shared")]
import numpy as np  # noqa: E402
import shapely  # noqa: E402
from shapely.geometry import Polygon, shape  # noqa: E402

import coords  # noqa: E402
import geom  # noqa: E402

MIN_AREA, MIN_HEIGHT, MIN_ROOF = 15.0, 2.0, 0.33
BUILDING = 6            # lidar class
SHIFT = (0.6, 0.25)     # m, east and south: what puts the outlines without OpenStreetMap on the lidar roofs (13 measured)


def local(g):
    return shapely.transform(g, lambda a: np.array([coords.to_local(lat, lon) for lon, lat in a]) + SHIFT)


def ring(points, ccw):
    return geom.orient(geom.clean_ring([(coords.r(x, 2), coords.r(z, 2)) for x, z in points]), ccw_up=ccw)


class Lidar:
    def __init__(self, derived):
        self.height, self.cls = (np.load(derived / f, mmap_mode="r") for f in ("dsm_height.npy", "dsm_class.npy"))
        m = json.loads((derived / "dsm_height.json").read_text(encoding="utf-8"))
        self.cell, self.x0, self.z0 = m["cell"], m["minX"], m["minZ"]

    def under(self, g):
        """Height and class of the cells inside `g`, half a meter in from its edge."""
        x0, z0, x1, z1 = g.bounds
        ix = np.arange(int((x0 - self.x0) / self.cell), int((x1 - self.x0) / self.cell) + 2)
        iz = np.arange(int((z0 - self.z0) / self.cell), int((z1 - self.z0) / self.cell) + 2)
        X, Z = np.meshgrid(ix * self.cell + self.x0, iz * self.cell + self.z0)
        q = shapely.contains_xy(shapely.buffer(g, -0.5), X, Z)
        cut = np.s_[iz[0]:iz[-1] + 1, ix[0]:ix[-1] + 1]
        return np.asarray(self.height[cut])[q], np.asarray(self.cls[cut])[q]


def build(features, have, frame, terrain, lidar, seen):
    """-> (buildings in merge.py's form, [(id, area, x, z, why it is in or out)]). Boxes are minX, minZ, maxX, maxZ."""
    taken = [shapely.make_valid(Polygon(p["outer"], p.get("holes") or [])) for b in have for p in b["polygons"]]
    tree, frame, terrain = shapely.STRtree(taken), shapely.box(*frame), shapely.box(*terrain)
    out, log = [], []
    for f in sorted(features, key=lambda f: f["id"]):
        p, bid = f["properties"], "ov" + f["id"].replace("-", "")[:12]
        sources = {s["dataset"] for s in p["sources"] if s.get("property") in (None, "")}
        if "OpenStreetMap" in sources or all("google" in s.lower() for s in sources):
            continue
        g = shapely.make_valid(local(shape(f["geometry"])))
        polys = [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and q.area > 1]
        why = None
        if p.get("is_underground"):
            why = "underground"
        elif not (g.intersects(frame) and terrain.contains(g)):
            why = "outside this area"
        elif g.area < MIN_AREA:
            why = "smaller than %d m2" % MIN_AREA
        elif sum(shapely.intersection(g, taken[i]).area for i in tree.query(g)) > 0.02 * g.area:
            why = "already on the map"
        else:
            h, c = lidar.under(g)
            roof = h[(c == BUILDING) & (h >= MIN_HEIGHT)]
            if roof.size < MIN_ROOF * max(h.size, 1):
                why = "no roof in the lidar"
            elif f["id"][:8] not in seen:
                why = "LOOK at it in the photo, then add it to seen.json"
            elif not seen[f["id"][:8]].get("building"):
                why = seen[f["id"][:8]]["note"]
        if why is None:
            top = coords.r(float(np.percentile(roof, 90)), 1)
            out.append({"id": bid, "polygons": [
                {"outer": ring(q.exterior.coords, True), "holes": [ring(i.coords, False) for i in q.interiors]} for q in polys],
                "tags": {"building": seen[f["id"][:8]]["building"], "height": "%.1f" % top, "source": "Overture: " + ", ".join(sorted(sources))}})
            why = "IN, %.1f m high" % top
        log.append((f["id"][:8], g.area, g.centroid.x, g.centroid.y, why))
    return out, log


def write(path, buildings, release):
    data = {"source": "Overture Maps, buildings, release %s" % release, "buildings": buildings}
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")


def frame_box():
    b = coords._FRAME["bbox"]
    x0, z1 = coords.to_local(b["minLat"], b["minLon"])
    x1, z0 = coords.to_local(b["maxLat"], b["maxLon"])
    return x0, z0, x1, z1


def run(src=ROOT / "data" / "cache" / "overture_buildings.geojson", derived=ROOT / "data" / "derived", raw=ROOT / "data" / "raw",
        frame=None, terrain=None, argv=()):
    """Campus without arguments. `frame`: box of the boundary, `terrain`: box of the area's own ground, both in world meters."""
    import osm
    m = json.loads((derived / "dsm_height.json").read_text(encoding="utf-8"))
    terrain = terrain or (m["minX"], m["minZ"], m["minX"] + (m["width"] - 1) * m["cell"], m["minZ"] + (m["depth"] - 1) * m["cell"])
    seen = json.loads((HERE / "seen.json").read_text(encoding="utf-8"))["overture"]
    features = json.loads(src.read_text(encoding="utf-8"))["features"]
    release = json.loads(Path(str(src) + ".state").read_text(encoding="utf-8"))["last_release"]
    out, log = build(features, osm.load_buildings()[0], frame or frame_box(), terrain, Lidar(derived), seen)
    write(raw / "city_overture.json", out, release)
    count = {}
    for r in log:
        count[r[4].split(",")[0]] = count.get(r[4].split(",")[0], 0) + 1
        if "--list" in argv or r[4].startswith(("LOOK", "IN")):
            print("%s %5.0f m2 at %5.0f %5.0f  %s" % r)
    print("%d outlines without an OpenStreetMap source: %s" % (len(log), dict(sorted(count.items()))))


if __name__ == "__main__":
    run(argv=sys.argv[1:])
