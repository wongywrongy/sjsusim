"""Landmark structure files -> public/data/structures.json and patches for the terrain.

Every blender/landmarks/<name>/structure.json is a `Structure` of shared/types.ts in world meters
(floors, walls, blocks) plus `terrain`: patches {name, ring, y | slope}. A file may hold one
structure, a list of them, or {"structures": [...]}. Other keys (about, why...) are ignored.

A file with a problem is left out as a whole and named: build.py prints it, validate.py fails on it.
Pure standard library; build.py and validate.py both read the files through load() or load_all().

on_landmark() answers how much of a mapped path lies on the ground a landmark models itself, so that
mapped steps are not drawn a second time over modeled ones (build.py marks them `drawn: false`).
"""
import json
import math

import geom

ND = 3                     # millimeters: these edges come from models and have to meet their walls
MIN_RING_AREA = 1e-4       # m2


def r(v):
    v = round(float(v), ND)
    return 0.0 if v == 0 else v


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def ring_of(v, where):
    """-> a clean ring, counter-clockwise seen from above, rounded. Raises ValueError."""
    if not isinstance(v, list) or any(not (isinstance(p, list) and len(p) == 2 and is_num(p[0]) and is_num(p[1])) for p in v):
        raise ValueError("%s: ring must be a list of [x, z]" % where)
    ring = geom.clean_ring([(r(p[0]), r(p[1])) for p in v])
    if len(ring) < 3 or abs(geom.area_ccw_up(ring)) < MIN_RING_AREA:
        raise ValueError("%s: ring has no area" % where)
    return [[x, z] for x, z in geom.orient(ring)]


def level_of(item, where):
    """The `y` or `slope` of a floor or patch -> {"y": ..} or {"slope": [..]}. Raises ValueError."""
    has_y, has_slope = "y" in item, "slope" in item
    if has_y == has_slope:
        raise ValueError("%s: needs exactly one of y and slope" % where)
    if has_y:
        if not is_num(item["y"]):
            raise ValueError("%s: y must be a number" % where)
        return {"y": r(item["y"])}
    s = item["slope"]
    if not (isinstance(s, list) and len(s) == 6 and all(is_num(v) for v in s)):
        raise ValueError("%s: slope must be [x0, z0, y0, x1, z1, y1]" % where)
    s = [r(v) for v in s]
    if s[0] == s[3] and s[1] == s[4]:
        raise ValueError("%s: the two points of the slope are the same" % where)
    return {"slope": s}


def height_at(item, x, z):
    """Height of a level or sloped floor or patch at (x, z): linear between the two lines of a slope, constant beyond."""
    if "slope" not in item:
        return item["y"]
    x0, z0, y0, x1, z1, y1 = item["slope"]
    dx, dz = x1 - x0, z1 - z0
    t = ((x - x0) * dx + (z - z0) * dz) / (dx * dx + dz * dz)
    return y0 + (y1 - y0) * min(1.0, max(0.0, t))


def parse(s, where):
    """One structure of a file -> (Structure, patches). Raises ValueError on the first problem."""
    if not isinstance(s, dict):
        raise ValueError("%s: must be an object" % where)
    if not (isinstance(s.get("building"), str) and s["building"]):
        raise ValueError("%s: building must be the id of a manifest entry or prop" % where)
    for key in ("floors", "walls", "blocks", "terrain"):
        if not isinstance(s.get(key, []), list):
            raise ValueError("%s: %s must be a list" % (where, key))
    floors, seen = [], set()
    for i, f in enumerate(s.get("floors", [])):
        w = "%s floor %s" % (where, f.get("id", i) if isinstance(f, dict) else i)
        if not isinstance(f, dict) or not (isinstance(f.get("id"), str) and f["id"]):
            raise ValueError("%s: needs an id" % w)
        if f["id"] in seen:
            raise ValueError("%s: id used twice" % w)
        seen.add(f["id"])
        out = {"id": f["id"], "ring": ring_of(f.get("ring"), w)}
        out.update(level_of(f, w))
        if "riser" in f:
            if not (is_num(f["riser"]) and f["riser"] > 0):
                raise ValueError("%s: riser must be a positive number" % w)
            out["riser"] = r(f["riser"])
        floors.append(out)
    walls = []
    for i, v in enumerate(s.get("walls", [])):
        if not (isinstance(v, list) and len(v) == 6 and all(is_num(n) for n in v)):
            raise ValueError("%s wall %d: must be [x0, z0, x1, z1, lo, hi]" % (where, i))
        v = [r(n) for n in v]
        if v[4] >= v[5]:
            raise ValueError("%s wall %d: lo %s is not below hi %s" % (where, i, v[4], v[5]))
        if v[0] == v[2] and v[1] == v[3]:
            raise ValueError("%s wall %d: has no length" % (where, i))
        walls.append(v)
    blocks = []
    for i, b in enumerate(s.get("blocks", [])):
        w = "%s block %d" % (where, i)
        if not isinstance(b, dict) or not (is_num(b.get("lo")) and is_num(b.get("hi"))):
            raise ValueError("%s: needs ring, lo and hi" % w)
        if b["lo"] >= b["hi"]:
            raise ValueError("%s: lo %s is not below hi %s" % (w, b["lo"], b["hi"]))
        blocks.append({"ring": ring_of(b.get("ring"), w), "lo": r(b["lo"]), "hi": r(b["hi"])})
    patches = []
    for i, p in enumerate(s.get("terrain", [])):
        w = "%s terrain patch %s" % (where, p.get("name", i) if isinstance(p, dict) else i)
        if not isinstance(p, dict):
            raise ValueError("%s: must be an object" % w)
        out = {"name": str(p.get("name", i)), "ring": ring_of(p.get("ring"), w)}
        out.update(level_of(p, w))
        patches.append(out)
    return {"building": s["building"], "floors": floors, "walls": walls, "blocks": blocks}, patches


def load(landmarks_dir):
    """-> (structures sorted by building, patches in the order they apply, problems). See load_all()."""
    return load_all(landmarks_dir)[:3]


def load_all(landmarks_dir):
    """-> (structures sorted by building, patches in the order they apply, problems, grounds).

    Files in the order of their folder names, structures and patches in the order of the file.
    Two structures for one building are merged. A patch is {"from": "<folder>", name, ring, y | slope}.
    grounds: what each landmark models of the ground, for on_landmark(): one
    {"from": "<folder>", "floors": [ring, ...], "patches": [ring, ...], "box": (x0, z0, x1, z1)} per folder.
    """
    by_building, patches, problems, grounds = {}, [], [], []
    files = sorted(landmarks_dir.glob("*/structure.json"), key=lambda p: p.parent.name) if landmarks_dir.is_dir() else []
    for path in files:
        name = path.parent.name
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            items = data if isinstance(data, list) else data["structures"] if isinstance(data, dict) and "structures" in data else [data]
            if not isinstance(items, list) or not items:
                raise ValueError("no structure in it")
            got = [parse(s, "structure %d" % (i + 1) if len(items) > 1 else "structure") for i, s in enumerate(items)]
            ids = {}
            for s, _ in got:
                have = {f["id"] for f in by_building.get(s["building"], {}).get("floors", [])} | ids.setdefault(s["building"], set())
                twice = sorted(have & {f["id"] for f in s["floors"]})
                if twice:
                    raise ValueError("floor ids used twice for %s: %s" % (s["building"], ", ".join(twice[:5])))
                ids[s["building"]] |= {f["id"] for f in s["floors"]}
        except (OSError, ValueError, KeyError, TypeError) as exc:
            problems.append("blender/landmarks/%s/structure.json left out: %s" % (name, str(exc)[:200]))
            continue
        ground = {"from": name, "floors": [], "patches": []}
        for s, ps in got:
            into = by_building.setdefault(s["building"], {"building": s["building"], "floors": [], "walls": [], "blocks": []})
            for key in ("floors", "walls", "blocks"):
                into[key].extend(s[key])
            patches.extend(dict(p, **{"from": name}) for p in ps)
            ground["floors"].extend(f["ring"] for f in s["floors"])
            ground["patches"].extend(p["ring"] for p in ps)
        rings = ground["floors"] + ground["patches"]
        if rings:
            boxes = [geom.bbox(ring) for ring in rings]
            ground["box"] = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
            grounds.append(ground)
    out = []
    for bid in sorted(by_building):
        s = by_building[bid]
        s["floors"].sort(key=lambda f: f["id"])
        s["walls"].sort()
        s["blocks"].sort(key=lambda b: (b["lo"], b["hi"], b["ring"]))
        out.append(s)
    return out, patches, problems, grounds


STEPS_REACH = 1.0          # m: this near a landmark's floor or patch still counts as lying on it
STEPS_SHARE = 0.5          # more than this share of a path's length has to lie on it
STEPS_STEP = 0.25          # m between the points a path is tested at


def ring_gap(ring, x, z):
    """Meters from (x, z) to a ring, 0 inside it."""
    if geom.point_in_ring(x, z, ring):
        return 0.0
    best = math.inf
    for i in range(len(ring)):
        ax, az = ring[i]
        bx, bz = ring[(i + 1) % len(ring)]
        dx, dz = bx - ax, bz - az
        d2 = dx * dx + dz * dz
        t = 0.0 if d2 == 0 else min(1.0, max(0.0, ((x - ax) * dx + (z - az) * dz) / d2))
        best = min(best, math.hypot(x - ax - t * dx, z - az - t * dz))
    return best


def path_samples(points, step=STEPS_STEP):
    """Points along a polyline, about `step` apart -> [(x, z, the length each one stands for)]."""
    out = []
    for (ax, az), (bx, bz) in zip(points, points[1:]):
        length = math.hypot(bx - ax, bz - az)
        n = max(1, int(math.ceil(length / step)))
        for i in range(n):
            t = (i + 0.5) / n
            out.append((ax + t * (bx - ax), az + t * (bz - az), length / n))
    return out


def on_landmark(points, grounds, reach=STEPS_REACH, step=STEPS_STEP):
    """How much of a path lies on ground that one landmark models itself -> (share 0..1, "<folder>" or None).

    A landmark's own ground is its floors (stairs, landings, terraces) and, for a path that touches one
    of its floors, its terrain patches too: there the patch says what the ground is where the stairs
    end. A terrain patch alone never counts, or it would hide steps that nobody modeled. `reach` meters
    beside a ring still count. Each landmark is measured by itself; the one that holds most is named,
    the first in folder order when two hold the same.
    """
    samples = path_samples(points, step)
    total = sum(w for _, _, w in samples)
    if total <= 0:
        return 0.0, None
    x0, x1 = min(p[0] for p in points) - reach, max(p[0] for p in points) + reach
    z0, z1 = min(p[1] for p in points) - reach, max(p[1] for p in points) + reach
    best, name = 0.0, None
    for g in grounds:
        bx0, bz0, bx1, bz1 = g["box"]
        if bx1 < x0 or bx0 > x1 or bz1 < z0 or bz0 > z1:
            continue
        near = lambda rings, x, z: any(ring_gap(ring, x, z) <= reach for ring in rings)      # noqa: E731
        on_floor = [near(g["floors"], x, z) for x, z, _ in samples]
        if not any(on_floor):
            continue
        length = sum(w for (x, z, w), f in zip(samples, on_floor) if f or near(g["patches"], x, z))
        if length / total > best:
            best, name = length / total, g["from"]
    return best, name


def patch_nodes(min_x, min_z, cell, width, depth, p):
    """The terrain nodes inside the ring of a patch -> [(index, height)], index = iz * width + ix."""
    out = []
    x0, z0, x1, z1 = geom.bbox(p["ring"])
    ix0 = max(0, int(math.ceil((x0 - min_x) / cell)))
    ix1 = min(width - 1, int(math.floor((x1 - min_x) / cell)))
    iz0 = max(0, int(math.ceil((z0 - min_z) / cell)))
    iz1 = min(depth - 1, int(math.floor((z1 - min_z) / cell)))
    for iz in range(iz0, iz1 + 1):
        z = min_z + iz * cell
        for ix in range(ix0, ix1 + 1):
            x = min_x + ix * cell
            if geom.point_in_ring(x, z, p["ring"]):
                out.append((iz * width + ix, round(height_at(p, x, z), 3)))
    return out


def apply_patches(terrain, patches):
    """Set every terrain node inside a patch ring to its height, in order, so a later patch wins.

    -> [{"from", "name", "nodes"}].
    """
    done = []
    for p in patches:
        n = 0
        if terrain.h is not None:
            for i, y in patch_nodes(terrain.min_x, terrain.min_z, terrain.cell, terrain.width, terrain.depth, p):
                terrain.h[i] = y
                n += 1
        done.append({"from": p["from"], "name": p["name"], "nodes": n})
    return done


PATCH_KEYS = ("name", "from", "ring", "y", "slope")


def patch_out(p):
    """A patch as it stands in structures.json: TerrainPatch in shared/types.ts."""
    return {k: p[k] for k in PATCH_KEYS if k in p}


def write(path, structures, patches=()):
    """{"structures": [...], "terrain": [...]}, one structure and one patch per line, keys sorted.

    The structures are sorted by building. The patches stay in the order they were applied to the
    terrain: a later one wins.
    """
    dumps = lambda v: json.dumps(v, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))      # noqa: E731
    block = lambda rows: "[\n" + ",\n".join(rows) + "\n]" if rows else "[]"      # noqa: E731
    text = '{"structures":' + block([dumps(s) for s in structures]) + ',"terrain":' + block([dumps(patch_out(p)) for p in patches]) + "}\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
