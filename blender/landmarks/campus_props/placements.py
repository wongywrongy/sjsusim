"""Where everything goes: writes props.json here (HeroProp entries for public/data/props.json, which the lead owns)
and furniture_placements.json (the repeating furniture, for the nature track)."""
import json
import math
import os

import arch
import kit
import lawn
import paseo
import silva
from dims import ARCH_POS, LAWN_POS, LAWN_R, PASEO_POS, SILVA_POS

P = "models/landmarks/campus_props/"


def prop(pid, name, file, pos, collision=None, y=None, rot=None, lod1=None):
    d = {"id": pid, "name": name, "path": P + file + ".glb", "lod1Path": P + file + "_lod1.glb",
         "x": round(pos[0], 2), "z": round(-pos[1], 2)}
    if lod1:
        d["lod1Distance"] = lod1
    if y is not None:
        d["y"] = round(y, 3)
    if rot:
        d["rotationYDeg"] = round(rot, 2)
    if collision:
        d["collision"] = collision
    return d


def hero():
    out = [
        prop("arch", "Arch of Dignity, Equality and Justice", "arch", ARCH_POS, arch.collision(+1)),
        prop("arch_plaque", "Arch, plaque on the south leg", "arch_plaque", ARCH_POS, arch.collision(-1)),
        prop("arch_plaza", "Arch plaza paving", "arch_plaza", ARCH_POS),
        prop("silva_fountain", "Silva Family Fountain", "silva_fountain", SILVA_POS, silva.collision()),
        prop("paseo_fountain", "Paseo fountain", "paseo_fountain", PASEO_POS, paseo.collision()),
        prop("paseo_paving", "Paseo fountain paving", "paseo_paving", PASEO_POS),
        prop("tower_lawn_fountain", "Tower Lawn fountain", "tower_lawn_fountain", LAWN_POS),
    ]
    g = kit.Ground()
    y0 = g.at(g.raw, *PASEO_POS)
    for i, (e, n, rot, z) in enumerate(paseo.cubes()):
        out.append(prop("paseo_seat_%02d" % (i + 1), "Seat cube", "paseo_seat_cube", (e, n), paseo.cube_collision(e, n, rot), y=y0 + z, rot=rot, lod1=40))
    try:
        import gates
        out += gates.props(prop)
    except ImportError:
        pass
    return out


# ------------------------------------------------------------------------------------------- repeating furniture
# Compass bearings of the campus grid's directions
CAMPUS_EAST, CAMPUS_NORTH, CAMPUS_WEST, CAMPUS_SOUTH = 59.0, 329.0, 239.0, 149.0
STREETS = {"primary", "secondary", "tertiary", "residential", "service", "unclassified", "secondary_link", "primary_link"}


def load(name):
    with open(os.path.join(kit.REPO, "public", "data", name), encoding="utf-8") as f:
        return json.load(f)


def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / max(dx * dx + dy * dy, 1e-9)
    t = max(0.0, min(1.0, t))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def inside(p, ring):
    hit = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        if (ay > p[1]) != (by > p[1]) and p[0] < (bx - ax) * (p[1] - ay) / (by - ay) + ax:
            hit = not hit
    return hit


class Site:
    """What is already there, in game (x, z): walls, trunks, carriageways, narrow walks, mapped furniture, my props."""

    def __init__(self, hero_props):
        self.rings = [poly["outer"] for b in load("manifest.json")["buildings"] for poly in b["footprint"]]
        self.trees = [(t["x"], t["z"]) for t in load("trees.json")]
        self.streets, self.walks = [], []
        for w in load("paths.json"):
            pts = w["points"]
            if w["kind"] in STREETS:
                self.streets += [(a, b, w["width"] / 2) for a, b in zip(pts, pts[1:])]
            elif w["kind"] in ("footway", "path", "steps") and w["width"] <= 4:
                self.walks += [(a, b, w["width"] / 2) for a, b in zip(pts, pts[1:])]
        self.solid = [p["collision"] for p in hero_props if "collision" in p]
        self.used = [(p["x"], p["z"]) for p in load("points.json") if p["kind"] in ("bench", "waste_basket", "street_lamp", "bike_rack")]

    def free(self, x, z, walks=True, apart=1.5, wall=1.0):
        p = (x, z)
        near = lambda q, r: abs(q[0] - x) < r and abs(q[1] - z) < r and math.hypot(q[0] - x, q[1] - z) < r      # noqa: E731
        if any(near(t, 1.3) for t in self.trees) or any(near(u, apart) for u in self.used):
            return False
        for ring in self.rings + self.solid:
            if min(abs(q[0] - x) for q in ring) > 200:
                continue
            if inside(p, ring) or any(seg_dist(p, a, b) < wall for a, b in zip(ring, ring[1:] + ring[:1])):
                return False
        if any(seg_dist(p, a, b) < h + 0.6 for a, b, h in self.streets):
            return False
        return not (walks and any(seg_dist(p, a, b) < h + 0.25 for a, b, h in self.walks))


ARCH_V = -ARCH_POS[0] * math.sin(math.radians(31)) + ARCH_POS[1] * math.cos(math.radians(31))      # north on the campus grid


def grid(u, v):
    """Campus-grid metres from the Tower Hall origin -> game (x, z)."""
    x, y = kit.FRAME.grid_to_blender(u, v)
    return x, -y


def furniture(hero_props):
    site, out, left_out = Site(hero_props), [], []

    def put(kind, name, x, z, bearing, source, walks=True, slide=None, apart=1.5, wall=1.0):
        """slide: (dx, dz) unit direction along which the thing may move up to 4 m to a free spot."""
        for k in [0.0] + [s * d / 2 for d in range(1, 9) for s in (1, -1)] if slide else [0.0]:
            px, pz = x + (slide[0] * k if slide else 0.0), z + (slide[1] * k if slide else 0.0)
            if site.free(px, pz, walks, apart, wall):
                site.used.append((px, pz))
                out.append({"id": name, "kind": kind, "x": round(px, 2), "z": round(pz, 2), "bearing": round(bearing % 360, 1), "source": source})
                return True
        left_out.append(name)
        return False
    ax_u, ax_v = grid(1, 0), grid(0, 1)

    # 1. Mall lamps: two rows, each lamp's shade over the mall and its banner away from it, gold and blue in turn
    est = "estimated spacing 20 m (rule from single photos)"
    k = 0
    for side, u, b in (("w", 144.0, CAMPUS_EAST), ("e", 161.0, CAMPUS_WEST)):                   # in the lidar palm rows
        for i in range(16):
            v = 135.0 - 20.0 * i + (10.0 if side == "e" else 0.0)
            if side == "w" and v > 100.0:                                                       # a car park there
                continue
            if side == "e" and abs(v - ARCH_V) < 9.0:                                           # keep the view of the arch open; globe lamps stand here
                continue
            if put(("mall_lamp", "mall_lamp_blue")[k % 2], "chavez_%s_%02d" % (side, i + 1), *grid(u, v), b, est, walks=False, slide=ax_v):
                k += 1
    for part, u0, n, rows in (("west", -150.0, 15, ((-177.0, CAMPUS_NORTH), (-188.5, CAMPUS_SOUTH))),       # in the lawn between walk and cycle path
                              ("event_center", 172.0, 10, ((-189.0, CAMPUS_NORTH),)),                       # in the tree strip south of the plaza
                              ("east", 370.0, 5, ((-173.8, CAMPUS_SOUTH), (-201.5, CAMPUS_NORTH)))):        # by Campus Village
        for r, (v, b) in enumerate(rows):
            for i in range(n):
                if put(("mall_lamp", "mall_lamp_blue")[k % 2], "carlos_%s_%s_%02d" % (part, "ns"[r], i + 1), *grid(u0 + 20.0 * i + 10.0 * r, v), b, est, slide=ax_u):
                    k += 1

    # 2. Plaza and globe lamps
    def at(pos, u, v):
        x, y = kit.FRAME.grid_to_blender(u, v)
        return pos[0] + x, -(pos[1] + y)
    seen = "kind and place seen in a photo, position estimated"
    for i, (u, v) in enumerate(((-19.0, -9.6), (-19.0, 9.4), (-6.5, 9.4), (-6.5, -9.6))):
        put("plaza_lamp", "arch_plaza_%d" % (i + 1), *at(ARCH_POS, u, v), CAMPUS_EAST, seen, slide=ax_u)
    for i, v in enumerate((-10.0, 12.0, 34.0)):
        put("plaza_lamp", "union_front_%d" % (i + 1), *grid(166.0, v), CAMPUS_WEST, "estimated, 22 m apart along the Student Union's west front", slide=ax_v)
    for i, (u, v) in enumerate(((-21.0, 5.5), (-21.0, -5.5))):
        put("globe_lamp", "arch_globe_%d" % (i + 1), *at(ARCH_POS, u, v), 0.0, seen, slide=ax_v)
    for i in range(4):
        a = math.radians(45 + 90 * i)
        put("globe_lamp", "paseo_fountain_globe_%d" % (i + 1), *at(PASEO_POS, 6.6 * math.cos(a), 6.6 * math.sin(a)), 0.0,
            "one seen in a photo beside the fountain, the other three estimated", walks=False, slide=ax_v)
    for i in range(4):
        put("globe_lamp", "library_plaza_globe_%d" % (i + 1), -103.0 + 9.0 * (i % 2) - 4.5, -3.0 + 14.0 * (i // 2) - 7.0, 0.0,
            "kind seen on the library plaza, positions estimated", slide=(0.0, 1.0))

    # 3. Path bollard lights: one side of the Paseo de San Antonio walk across the lawns
    line = [q for wid in ("w25774801", "w558375345") for q in next(w for w in load("paths.json") if w["id"] == wid)["points"][:: 1 if wid == "w25774801" else -1]]
    half, step, due, n = 1.25, 9.0, 4.5, 0
    for a, b in zip(line, line[1:]):
        d = math.dist(a, b)
        if d > 60 or d < 1e-6:
            continue
        t = ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
        s = due
        while s < d:
            n += 1
            nx, nz = -t[1], t[0]                                     # right-hand side when walking campus east = south side
            put("path_bollard_light", "san_antonio_%02d" % n, a[0] + t[0] * s + nx * (half + 0.45), a[1] + t[1] * s + nz * (half + 0.45),
                math.degrees(math.atan2(-nx, nz)), "estimated spacing 9 m along OSM walks w25774801 and w558375345", slide=t, wall=0.6)
            s += step
        due = s - d

    # 4. Emergency phones, every 100 m or so on the malls
    est = "estimated spacing 100 m (one seen beside Paseo de San Carlos)"
    for i, v in enumerate((110.0, 10.0, -90.0)):
        put("emergency_phone", "phone_chavez_%d" % (i + 1), *grid(163.5, v), CAMPUS_WEST, est, slide=ax_v)
    for i, u in enumerate((-120.0, -20.0, 80.0)):
        put("emergency_phone", "phone_carlos_%d" % (i + 1), *grid(u, -178.0), CAMPUS_NORTH, est, slide=ax_u)
    for i, u in enumerate((205.0, 305.0, 400.0)):
        put("emergency_phone", "phone_carlos_%d" % (i + 4), *grid(u, -189.0), CAMPUS_NORTH, est, slide=ax_u)

    # 5. Bins: the mapped ones, as the campus kind with its blue twin beside it
    for p in load("points.json"):
        if p["kind"] != "waste_basket" or not (-165 < p["x"] < 520 and -340 < p["z"] < 260):
            continue
        best = min(((seg_dist((p["x"], p["z"]), a, b) - h, a, b) for a, b, h in site.walks), key=lambda t: t[0])
        _, a, b = best
        d = math.dist(a, b)
        t = ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
        side = (p["x"] - a[0]) * -t[1] + (p["z"] - a[1]) * t[0]
        nx, nz = (t[1], -t[0]) if side > 0 else (-t[1], t[0])             # toward the walk
        bearing = round(math.degrees(math.atan2(nx, -nz)) % 360, 1)
        x, z, moved = p["x"], p["z"], ""
        cx, cz = LAWN_POS[0], -LAWN_POS[1]
        r = math.hypot(x - cx, z - cz)
        if r < LAWN_R + 0.75:                                             # mapped on the fountain's paving: just off it, facing it
            nx, nz = (cx - x) / r, (cz - z) / r
            moved = ", moved %.1f m off the fountain's paving" % (LAWN_R + 0.75 - r)
            x, z, t = cx - nx * (LAWN_R + 0.75), cz - nz * (LAWN_R + 0.75), (-nz, nx)
            bearing = round(math.degrees(math.atan2(nx, -nz)) % 360, 1)
        out.append({"id": p["id"], "kind": "precast_bin", "x": round(x, 2), "z": round(z, 2), "bearing": bearing,
                    "source": "OSM " + p["id"] + " (stands in for the waste_bin the game draws there)" + moved})
        out.append({"id": p["id"] + "_blue", "kind": "recycling_bin", "x": round(x + t[0] * 0.75, 2), "z": round(z + t[1] * 0.75, 2),
                    "bearing": bearing, "source": "beside OSM " + p["id"] + "; the pair is seen in photos"})
    return out, left_out


def dump(path, data):
    rows = ",\n".join("  " + json.dumps(d, ensure_ascii=False) for d in data)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("[\n" + rows + "\n]\n")


def run():
    h = hero()
    dump(os.path.join(kit.HERE, "props.json"), h)
    dump(os.path.join(kit.TMP, "props.json"), h)
    items, left_out = furniture(h)
    dump(os.path.join(kit.HERE, "furniture_placements.json"), items)
    count = {}
    for it in items:
        count[it["kind"]] = count.get(it["kind"], 0) + 1
    print("[props] %d prop entries, %d pieces of furniture %s, no free spot for %s" % (len(h), len(items), count, left_out))
