"""Where the things in the city layers really stand. Raw city records in, one list of points and lines in world meters out.

    .venv/Scripts/python -I -X utf8 pipeline/city_layers/place.py [--area campus]

The city's positions are off by a fixed 1.28 m (its NAD83 against the map's WGS84) and then by whatever the surveyor was off:
nothing for sidewalks and curbs, 0.4 m for meters, 1 to 6 m for lamps over the road, more for bike racks (street addresses).
So the fixed part is taken out of everything, and then
  lamps over the road   go to the lamp arm the lidar shows within 3 m, else straight to the curb beside them;
  meters and racks      go to the curb beside them;
  bike share stations   come from OSM or the photo (seen.json): the city marks the middle of the junction;
  anything still inside a building, on a road or off the map is dropped and counted.
Writes data/raw/city_placed.json (data/cache/areas/<area>/raw/ for other areas). merge.py, which has no packages and runs in
every build, only reads that file. Same input, same bytes.
"""
import argparse
import collections
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from scipy import ndimage
from scipy.optimize import linear_sum_assignment
from shapely.geometry import Polygon

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "pipeline"), str(ROOT / "shared")]
import coords  # noqa: E402
from fetch import raw_dir  # noqa: E402

#: added to every city position: WGS84 minus NAD83 here, read off 687 meters that carry both
DATUM = np.array([-1.16, -0.55])
#: the same for lamps over the road, measured on the lidar's lamp arms
DATUM_LAMPS = np.array([-1.94, -0.68])
SETBACK = {"street_light": 0.6, "street_lamp": 0.6, "parking_meter": 0.45, "bike_rack": 0.9}   # middle of the thing behind the curb
#: how far in the road or behind the curb a thing may be and still belong to that curb
BELONGS = {"street_light": (-4.0, 4.0), "street_lamp": (-2.0, 0.6), "parking_meter": (-2.0, 2.0), "bike_rack": (-1.5, 0.9)}
WALK_CLEAR = 1.2            # kept from the middle of a walkway
ROADS = ("motorway", "trunk", "primary", "secondary", "tertiary", "residential", "unclassified", "living")
DOOR_OUT = 6.0              # and from the first meters in front of a door
LAMP_HEIGHT = 9.6           # median height of the lamp heads in the lidar
ARMS = {"8 FT": 2.4, "6 FT": 1.8, "4 FT TO 6 FT": 1.5, "6 FT OR 8 FT": 2.1, "10 FT OR 12 FT": 3.4, "30 INCHES": 0.8, "OTHER": 2.4}
CLASSES = {"Class 4": "protected", "Class 2 (Buffered)": "buffered", "Class 2 (Basic)": "lane",
           "Class 3 (Sharrow)": "shared", "Class 3 (Bike Blvd)": "shared", "Class 1": "path"}


def bearing(dx, dz):
    return round(math.degrees(math.atan2(dx, -dz)) % 360)


class Curb:
    """The road outline the game draws, and which way is away from it."""

    def __init__(self, area, paths):
        path = ROOT / "src" / "streets" / "carriageway.json"
        if area == "campus" and path.exists():
            d = json.loads(path.read_text(encoding="utf-8"))
            self.road = shapely.union_all([shapely.make_valid(Polygon(r["outer"], r.get("holes") or [])) for r in d["roads"]])
        else:                                   # no carriageway drawn yet: the mapped roads at their width
            self.road = shapely.union_all([shapely.LineString(w["points"]).buffer(w["width"] / 2, cap_style="flat") for w in paths
                                           if w["kind"].split("_")[0] in ROADS] or [shapely.Point(1e6, 1e6).buffer(1)])
        self.line = self.road.boundary
        shapely.prepare(self.road)

    def frame(self, xz):
        """Meters behind the curb (negative: in the road), direction away from the road, nearest point on the curb."""
        pt = shapely.points(xz)
        near = shapely.get_point(shapely.shortest_line(self.line, pt), 0)
        c = np.stack([shapely.get_x(near), shapely.get_y(near)], 1)
        d = np.hypot(*(xz - c).T)
        inside = shapely.contains(self.road, pt)
        n = (xz - c) / np.maximum(d, 1e-6)[:, None]
        n[inside] *= -1
        return np.where(inside, -d, d), n, c


def lamp_arms(curb):
    """Poles of the lamp arms the lidar shows beside a road: x, z, height of the head."""
    import lidar_arms
    p = lidar_arms.high_points()
    p = p[(p[:, 2] > 6.8) & (p[:, 2] < 12.2)]
    x0, z0, cell = p[:, 0].min() - 2, p[:, 1].min() - 2, 0.25
    ix, iz = ((p[:, 0] - x0) / cell).astype(int), ((p[:, 1] - z0) / cell).astype(int)
    grid = np.zeros((iz.max() + 9, ix.max() + 9), bool)
    grid[iz, ix] = True
    lab, _ = ndimage.label(ndimage.binary_dilation(grid, np.ones((3, 3))), np.ones((3, 3)))
    which = lab[iz, ix]
    order = np.argsort(which, kind="stable")
    rows = []
    for q in np.split(p[order], np.flatnonzero(np.diff(which[order])) + 1):
        lo, hi = np.percentile(q[:, 2], [10, 90])
        mid = q[:, :2].mean(0)
        d = q[:, :2] - mid
        _, axes = np.linalg.eigh(d.T @ d / len(q))
        wide = d @ axes[:, 0]
        length = np.ptp(d @ axes[:, 1])
        if len(q) >= 5 and length <= 4.2 and np.percentile(wide, 95) - np.percentile(wide, 5) <= 1.3 and hi - lo <= 1.3:
            rows.append((*mid, np.median(q[:, 2]), length, *axes[:, 1]))
    rows = np.array(rows)
    s, n, c = curb.frame(rows[:, :2])
    across = np.abs((rows[:, 4:6] * n).sum(1))
    ok = (s > -4) & (s < 1.5) & ((rows[:, 3] < 1.2) | (across > 0.75))
    return np.c_[c[ok] + n[ok] * SETBACK["street_light"], rows[ok, 2]]


def pairs(a, b, reach):
    """One-to-one matches closer than `reach`: index in a -> index in b."""
    if not len(a) or not len(b):
        return {}
    d = np.hypot(a[:, None, 0] - b[None, :, 0], a[:, None, 1] - b[None, :, 1])
    i, j = linear_sum_assignment(np.minimum(d, reach))
    return {int(p): int(q) for p, q in zip(i, j) if d[p, q] < reach}


def groups(items, reach):
    """Records that stand on one spot, in the order of their ids."""
    out = []
    for it in sorted(items, key=lambda t: t["key"]):
        g = next((g for g in out if math.hypot(g[0]["x"] - it["x"], g[0]["z"] - it["z"]) < reach), None)
        g.append(it) if g else out.append([it])
    return out


class Placer:
    def __init__(self, area="campus", raw=None, base=None):
        self.area, self.raw = area, raw or raw_dir(area)
        base = base or (ROOT / "public" / "data" if area == "campus" else ROOT / "public" / "data" / "areas" / area)
        self.base = base
        read = lambda p: json.loads((base / p).read_text(encoding="utf-8"))  # noqa: E731
        t = read("terrain.json")
        self.box = (t["minX"], t["minZ"], t["minX"] + (t["width"] - 1) * t["cell"], t["minZ"] + (t["depth"] - 1) * t["cell"])
        paths = read("paths.json")
        self.curb = Curb(area, paths)
        self.buildings = shapely.union_all([shapely.make_valid(Polygon(f["outer"], f.get("holes") or []))
                                            for e in read("manifest.json")["buildings"] for f in e["footprint"]
                                            if e["collision"]["type"] != "none"])
        shapely.prepare(self.buildings)
        self.trunks = np.array([(q["x"], q["z"]) for q in read("trees.json")])
        # the mapped lines, not nav/walk.json: nav bends its lines around the things placed here
        self.walks = shapely.MultiLineString([w["points"] for w in paths if w["kind"] in ("footway", "path", "pedestrian", "cycleway")])
        shapely.prepare(self.walks)
        # the way out of every door: its place does not depend on the things placed here either
        doors = self.base / "nav" / "doors.json"
        doors = json.loads(doors.read_text(encoding="utf-8")) if doors.exists() else []
        out = [(d["x"], d["z"], math.radians(d["bearingDeg"])) for d in (doors["doors"] if isinstance(doors, dict) else doors)]
        self.exits = shapely.MultiLineString([[(x, z), (x + DOOR_OUT * math.sin(b), z - DOOR_OUT * math.cos(b))] for x, z, b in out])
        self.seen = json.loads((HERE / "seen.json").read_text(encoding="utf-8")) if area == "campus" else {}
        self.points, self.lines, self.placed = [], [], []
        self.report = {}

    def load(self, name):
        p = self.raw / ("city_%s.json" % name)
        return json.loads(p.read_text(encoding="utf-8"))["records"] if p.exists() else []

    def items(self, name, keep, shift=DATUM):
        """Records inside the map as {x, z, key, r}. Counts what is left out."""
        rows = self.load(name)
        rep = self.report.setdefault(name, collections.OrderedDict(city=len(rows), notInUse=0, offTheMap=0))
        out = []
        for r in rows:
            if not keep(r):
                rep["notInUse"] += 1
                continue
            x, z = coords.to_local(r["at"][1], r["at"][0])
            x, z = x + shift[0], z + shift[1]
            if not (self.box[0] + 1 < x < self.box[2] - 1 and self.box[1] + 1 < z < self.box[3] - 1):
                rep["offTheMap"] += 1
                continue
            out.append({"x": x, "z": z, "key": r["id"], "r": r})
        return out

    def settle(self, kind, x, z, name, exact=False):
        """Free spot for a thing: beside its curb, clear of trunks, other things and the walking line. None = drop it."""
        rep = self.report[name]
        s, n, c = (q[0] for q in self.curb.frame(np.array([[x, z]])))
        lo, hi = BELONGS[kind]
        at_curb = lo <= s <= hi
        if not at_curb and s < 0:
            rep["onARoad"] = rep.get("onARoad", 0) + 1
            return None
        if not at_curb and self.buildings.contains(shapely.Point(x, z)):
            rep["inABuilding"] = rep.get("inABuilding", 0) + 1
            return None
        base = c + n * SETBACK[kind] if at_curb and not exact else np.array([x, z])
        along = np.array([-n[1], n[0]])
        best = None
        for step in (0, 0.5, -0.5, 1, -1, 1.5, -1.5, 2, -2):
            q = base + along * step
            if at_curb:                                  # stay beside the curb where it bends
                _, n2, c2 = (v[0] for v in self.curb.frame(q[None]))
                q = c2 + n2 * SETBACK[kind]
            pt = shapely.Point(q)
            if self.buildings.contains(pt) or (not at_curb and self.curb.road.contains(pt)):
                continue
            tight = 0.0
            if len(self.trunks):
                tight += max(0.0, 0.7 - np.hypot(*(self.trunks - q).T).min()) * 3
            if self.placed:
                tight += max(0.0, 0.8 - np.hypot(*(np.array(self.placed) - q).T).min()) * 3
            tight += max(0.0, WALK_CLEAR - self.walks.distance(pt))
            if not self.exits.is_empty:
                tight += max(0.0, WALK_CLEAR - self.exits.distance(pt)) * 2
            cost = tight + abs(step) * 0.1
            if best is None or cost < best[0] - 1e-9:
                best = (cost, q, n)
        if best is None:
            rep["inABuilding"] = rep.get("inABuilding", 0) + 1
            return None
        self.placed.append(best[1])
        return best[1], (bearing(*-best[2]) if at_curb else None)

    def point(self, pid, kind, q, tags, name=None):
        p = {"id": pid, "kind": kind, "x": coords.r(q[0], 2), "z": coords.r(q[1], 2),
             "tags": {k: str(v) for k, v in tags.items() if v is not None}}
        if name:
            p["name"] = name
        self.points.append(p)

    def lamps(self):
        poles = {r["BADGEID"]: r for r in self.load("light_poles") if "BADGEID" in r}
        gone = {b for b, r in poles.items() if r.get("POLESTATUS", "").upper() == "REMOVED"}
        use = lambda r: r.get("LIGHTSTATUS") == "EXISTING" and r.get("BADGEID") not in gone  # noqa: E731
        top = lambda r: "POST TOP" in r.get("LIGHTFIXTURETYPE", "") or r.get("LIGHTFIXTURETYPE") == "MARTINI"  # noqa: E731
        road = lambda r: r.get("LIGHTFIXTURETYPE", "").startswith("ROADWAY")  # noqa: E731
        # low lamps first: they stand where the city says
        name = "lamps on posts"
        low = self.items("light_fixtures", lambda r: use(r) and top(r))
        self.report[name] = self.report.pop("light_fixtures")
        self.report[name]["notInUse"] = sum(1 for r in self.load("light_fixtures") if top(r) and not use(r))
        self.report[name]["city"] = sum(1 for r in self.load("light_fixtures") if top(r))
        both = groups(low, 1.5)
        self.report[name]["twoLampsOnOnePost"] = len(low) - len(both)
        for g in both:
            hit = self.settle("street_lamp", g[0]["x"], g[0]["z"], name)
            if hit:
                self.point("city-lamp-%d" % g[0]["key"], "street_lamp", hit[0],
                           {"highway": "street_lamp", "lamp_mount": "straight_mast", "light:count": len(g) if len(g) > 1 else None})
        name = "lamps over the road"
        high = self.items("light_fixtures", lambda r: use(r) and road(r), DATUM_LAMPS)
        self.report[name] = self.report.pop("light_fixtures")
        self.report[name]["notInUse"] = sum(1 for r in self.load("light_fixtures") if road(r) and not use(r))
        self.report[name]["city"] = sum(1 for r in self.load("light_fixtures") if road(r))
        both = groups(high, 0.5)
        self.report[name]["twoLampsOnOnePost"] = len(high) - len(both)
        arms = lamp_arms(self.curb) if self.area == "campus" else np.zeros((0, 3))
        match = pairs(np.array([(g[0]["x"], g[0]["z"]) for g in both]), arms, 3.0)
        self.report[name]["onALidarArm"] = len(match)
        for i, g in sorted(enumerate(both), key=lambda t: t[0] not in match):      # measured ones take their place first
            x, z = arms[match[i]][:2] if i in match else (g[0]["x"], g[0]["z"])
            hit = self.settle("street_light", x, z, name, exact=i in match)
            if not hit:
                continue
            pole = poles.get(g[0]["r"].get("BADGEID"), {})
            self.point("city-light-%d" % g[0]["key"], "street_light", hit[0],
                       {"lamp_mount": "bent_mast", "height": round(float(arms[match[i]][2]) if i in match else LAMP_HEIGHT, 1),
                        "arm": ARMS.get(pole.get("LUMIARMLENGTH"), 2.4), "bearing": hit[1], "lumens": g[0]["r"].get("LUMENS"),
                        "placed": "lidar" if i in match else "curb" if hit[1] is not None else "city"})

    def meters(self):
        its = self.items("meters", lambda r: r.get("DEACTIVATED") != "Yes")
        both = groups(its, 1.2)
        self.report["meters"]["twoMetersOnOnePole"] = len(its) - len(both)
        for g in both:
            hit = self.settle("parking_meter", g[0]["x"], g[0]["z"], "meters")
            if hit:
                self.point("city-meter-%d" % g[0]["key"], "parking_meter", hit[0],
                           {"amenity": "vending_machine", "vending": "parking_tickets", "bearing": hit[1],
                            "meters": len(g) if len(g) > 1 else None})

    def racks(self):
        its = self.items("bike_racks", lambda r: True)
        both = groups(its, 1.0)
        self.report["bike_racks"]["sameSpot"] = len(its) - len(both)
        for g in both:
            hit = self.settle("bike_rack", g[0]["x"], g[0]["z"], "bike_racks")
            if hit:
                locker = "Locker" in g[0]["r"].get("RACKTYPE", "")
                self.point("city-rack-%d" % g[0]["key"], "bike_rack", hit[0],
                           {"amenity": "bicycle_parking", "bicycle_parking": "lockers" if locker else "stands",
                            "capacity": sum(q["r"].get("BIKECAPACITY") or 2 for q in g), "bearing": hit[1]})

    def docks(self):
        its = {q["r"]["NAME"]: q for q in self.items("bike_docks", lambda r: r.get("STATUS") == "Existing")}
        for d in self.seen.get("docks", []):
            q = its.get(d["station"])
            if q:
                self.point("city-dock-%d" % q["key"], "bicycle_rental", (d["x"], d["z"]),
                           {"amenity": "bicycle_rental", "bicycle_rental": "docking_station", "capacity": q["r"]["DOCKS"],
                            "bearing": d["bearing"]}, d["station"])
        self.report["bike_docks"]["seenInThePhoto"] = len(self.seen.get("docks", []))

    def signals(self):
        path = self.base / "nav" / "roads.json"
        if not path.exists():
            return                              # no nav here yet
        roads = json.loads(path.read_text(encoding="utf-8"))["junctions"]
        have = [j for j in roads if j["control"] == "signal"]
        taken = set()
        kinds = {"Traffic Signal": "signal", "Traffic Signal (Ped Crossing)": "pedestrian", "RRFB": "beacon"}
        # a signal without a start date is planned: 6th at San Fernando still has a painted STOP in the 2026 photo
        on = lambda r: "DEACTIVATIONDATE" not in r and ("ORIGINALACTIVATIONDATE" in r or r["SHOPTYPE"] == "RRFB")  # noqa: E731
        for q in self.items("signals", on):
            r = q["r"]
            far = lambda j: math.hypot(j["x"] - q["x"], j["z"] - q["z"])  # noqa: B023,E731
            near = [j for j in have if far(j) < 30]
            taken.update(j["id"] for j in near)
            j = min(near or roads, key=lambda j: (far(j), j["id"]))
            known = far(j) < 30
            if not near and r["SHOPTYPE"] != "RRFB":
                self.report["signals"].setdefault("noSignalInNav", []).append(
                    "%s at %.0f,%.0f (nav: %s %s)" % (r["INTERSECTIONNAME1"], q["x"], q["z"], j["id"] if known else "no junction", j["control"] if known else ""))
            self.point("city-signal-%d" % q["key"], "traffic_signals", (q["x"], q["z"]),
                       {"highway": "traffic_signals", "type": kinds.get(r["SHOPTYPE"], "beacon"), "junction": j["id"] if known else None},
                       r["INTERSECTIONNAME1"].title().replace("&", "and"))
        self.report["signals"]["onlyInNav"] = ["%s at %.0f,%.0f" % (j["id"], j["x"], j["z"]) for j in have if j["id"] not in taken]

    def line_layers(self):
        x0, z0, x1, z1 = self.box
        frame = shapely.box(x0, z0, x1, z1)
        def parts(r):
            g = [r["LineString"]] if "LineString" in r else r.get("MultiLineString", [])
            for ln in g:
                xz = np.array([coords.to_local(b, a) for a, b in ln]) + DATUM
                cut = shapely.intersection(shapely.simplify(shapely.LineString(xz), 0.05), frame)
                for q in shapely.get_parts(cut):
                    if q.geom_type == "LineString" and q.length > 0.3:
                        yield q
        for name, kind, tags in (
                ("curbs", "kerb", lambda r: {"barrier": "kerb", "colour": r.get("CURBCOLOR", "grey").lower(), "use": r.get("CURBFUNCTION")}),
                ("bikeways", "bikeway", lambda r: {"class": CLASSES.get(r.get("EXISTINGBIKEWAYCLASS"), "shared"),
                                                   "name": r.get("FULLSTREETNAME")})):
            rows = self.load(name)
            rep = self.report[name] = collections.OrderedDict(city=len(rows), offTheMap=0)
            for r in rows:
                got = list(parts(r))
                rep["offTheMap"] += not got
                for k, q in enumerate(got):
                    self.lines.append({"id": "city-%s-%d%s" % (kind, r["id"], "-%d" % k if k else ""), "kind": kind, "line": True,
                                       "polygon": {"outer": [[coords.r(a, 2), coords.r(b, 2)] for a, b in q.coords]},
                                       "tags": {a: str(b) for a, b in tags(r).items() if b}})

    def sidewalks(self):
        rows = self.load("sidewalks")
        rep = self.report["sidewalks"] = collections.OrderedDict(city=len(rows), offTheMap=0)
        frame = shapely.box(*self.box)
        for r in rows:
            n = 0
            for rings in [r["Polygon"]] if "Polygon" in r else r.get("MultiPolygon", []):
                rings = [np.array([coords.to_local(b, a) for a, b in ring]) + DATUM for ring in rings]
                poly = shapely.simplify(shapely.make_valid(Polygon(rings[0], rings[1:])), 0.05)
                for q in shapely.get_parts(shapely.intersection(poly, frame)):
                    if q.geom_type != "Polygon" or q.area < 1:
                        continue
                    ring = lambda g, up: [[coords.r(a, 2), coords.r(b, 2)] for a, b in shapely.get_coordinates(g)[:-1][::1 if g.is_ccw != up else -1]]  # noqa: E731
                    out = {"outer": ring(q.exterior, True)}
                    holes = [ring(h, False) for h in q.interiors if Polygon(h).area > 0.2]
                    if holes:
                        out["holes"] = holes
                    self.lines.append({"id": "city-sidewalk-%d%s" % (r["id"], "-%d" % n if n else ""), "kind": "sidewalk", "polygon": out,
                                       "tags": {"footway": "sidewalk"}})
                    n += 1
            rep["offTheMap"] += not n

    def write(self):
        self.points.sort(key=lambda p: p["id"])
        self.lines.sort(key=lambda p: p["id"])
        dump = lambda v: json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))  # noqa: E731
        out = self.raw / "city_placed.json"
        body = ('{"about":"Made by pipeline/city_layers/place.py from the city layers, the lidar, the curbs and the 2026 photo. World meters.",\n'
                '"areas":[\n%s\n],\n"points":[\n%s\n],\n"report":%s}\n'
                % (",\n".join(map(dump, self.lines)), ",\n".join(map(dump, self.points)), json.dumps(self.report)))
        out.write_text(body, encoding="utf-8", newline="\n")
        for k, v in self.report.items():
            print("  %-20s %s" % (k, dict(v)))
        print("  points %s" % dict(collections.Counter(p["kind"] for p in self.points)))
        print("  areas  %s   %d KB" % (dict(collections.Counter(p["kind"] for p in self.lines)), out.stat().st_size // 1024))


def run(area="campus", raw=None, base=None):
    p = Placer(area, raw, base)
    p.lamps()
    p.meters()
    p.racks()
    p.docks()
    p.signals()
    p.line_layers()
    p.sidewalks()
    p.write()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--area", default="campus")
    run(a.parse_args().area)
