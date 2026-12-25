"""Check public/data/ against shared/types.ts (a hand-written mirror of those types).

    python pipeline/validate.py          # exit code 1 on any error

Strict: unknown keys, wrong types, wrong ring winding, closed rings, NaN,
duplicate ids, a terrain.bin of the wrong size... are all errors.
Independent of build.py on purpose: it re-derives winding with its own code
and re-reads the raw building list to make sure nothing was dropped.
The FacadeSpec, HeroProp and model shapes come from specs.py, the same mirror
build.py uses to refuse bad input files.
Pure standard library.

Warnings (not errors): material, style and species keys that pipeline/README.md
does not list, rings that cross themselves, keys in props.json that HeroProp
does not have (that file is a copy of the lead's data/overrides/props.json).
"""
import json
import math
import os
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import roadway  # noqa: E402
import rules  # noqa: E402
import specs  # noqa: E402
import structures  # noqa: E402
import terrain16  # noqa: E402

PUBLIC = ROOT / "public" / "data"
RAW = ROOT / "data" / "raw"
OVERRIDES = ROOT / "data" / "overrides" / "buildings.json"
LANDMARKS_DIR = ROOT / "blender" / "landmarks"
OTHER_TRACKS = True       # False (selftest): the files were built without the city layers and the city photos
#: `model.path`, `lod1Path` and the paths of props are files under this folder. None switches that check off.
ASSETS = ROOT / "public"
#: A door may sit this far above or below the floor or ground in front of it (m), read this far out (m).
DOOR_STEP = 0.4
DOOR_REACH = 0.5
_listing = {}


def asset_problem(rel):
    """Why `rel` is not a file under ASSETS, or None. Upper and lower case count, as they do on the web host."""
    if ASSETS is None or not isinstance(rel, str) or not rel:
        return None
    parts = rel.split("/")
    if "\\" in rel or any(q in ("", ".", "..") for q in parts) or ":" in parts[0]:
        return "is not a plain path below public/"
    here = ASSETS
    for q in parts:
        if str(here) not in _listing:
            try:
                _listing[str(here)] = set(os.listdir(here))
            except OSError:
                _listing[str(here)] = set()
        if q not in _listing[str(here)]:
            return "is not a file in public/"
        here = here / q
    return None if here.is_file() else "is not a file in public/"


def check_assets(rep, where, obj):
    for k in ("path", "lod1Path"):
        why = asset_problem(obj.get(k)) if isinstance(obj, dict) else None
        if why:
            rep.err(where, "%s %r %s" % (k, obj[k], why))


def ground_at(tm, vals, x, z):
    """Bilinear height of terrain.bin at (x, z)."""
    w, d = tm["width"], tm["depth"]
    fx = min(max((x - tm["minX"]) / tm["cell"], 0.0), w - 1.0)
    fz = min(max((z - tm["minZ"]) / tm["cell"], 0.0), d - 1.0)
    ix, iz = min(int(fx), w - 2), min(int(fz), d - 2)
    tx, tz = fx - ix, fz - iz
    i = iz * w + ix
    return (vals[i] * (1 - tx) + vals[i + 1] * tx) * (1 - tz) + (vals[i + w] * (1 - tx) + vals[i + w + 1] * tx) * tz


def check_doors(rep, info, man, ground, structs):
    """Warn when a door of public/data/nav/doors.json is more than DOOR_STEP above or below what lies in front of it.

    A door's height is its own `y` (the floor in the doorway, which the landmark models give), or
    else the `y` of the same door id in interiors/index.json (world Y), or else the `baseY` of its
    building. In front of it: the terrain DOOR_REACH out along the door's bearing, or a structure
    floor under that point or under the door itself, whichever is nearest in height. Never an error:
    the files may be missing or stale, and a guessed door has no height of its own.
    """
    try:
        doors = json.loads((PUBLIC / "nav" / "doors.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(doors, list) or ground is None or not isinstance(man, dict) or not isinstance(man.get("buildings"), list):
        return
    inside = {}
    try:
        index = json.loads((PUBLIC / "interiors" / "index.json").read_text(encoding="utf-8"))
        for b in index.get("buildings") or []:
            for d in b.get("doors") or []:
                if isinstance(d, dict) and is_num(d.get("y")):
                    inside[d.get("id")] = d["y"]
    except (OSError, ValueError, AttributeError):
        pass
    base = {e.get("id"): e.get("baseY") for e in man["buildings"] if isinstance(e, dict)}
    floors = [(q.get("building"), f) for q in structs for f in q.get("floors", [])]
    tm, vals = ground
    off, checked, by_source = [], 0, {}
    for d in doors:
        if not (isinstance(d, dict) and all(is_num(d.get(k)) for k in ("x", "z", "bearingDeg"))):
            continue
        y, src = (d["y"], "y") if is_num(d.get("y")) else (inside[d.get("id")], "interior") if d.get("id") in inside else (base.get(d.get("building")), "baseY")
        if not is_num(y):
            continue
        checked += 1
        by_source[src] = by_source.get(src, 0) + 1
        b = math.radians(d["bearingDeg"])
        px, pz = d["x"] + math.sin(b) * DOOR_REACH, d["z"] - math.cos(b) * DOOR_REACH
        best = (abs(ground_at(tm, vals, px, pz) - y), ground_at(tm, vals, px, pz), "ground")
        for bid, f in floors:
            for qx, qz in ((px, pz), (d["x"], d["z"])):
                if in_ring(qx, qz, f["ring"]):
                    h = structures.height_at(f, qx, qz)
                    best = min(best, (abs(h - y), h, "floor %r of %s" % (f["id"], bid)))
        if best[0] > DOOR_STEP:
            off.append((best[0], "doors[%s]" % d.get("id"), "door at Y %.2f (%s%s), %s in front at %.2f: %.2f m %s"
                        % (y, src, ", service" if d.get("service") is True else "", best[2], best[1], best[0], "above it" if y > best[1] else "below it")))
    off.sort(key=lambda q: (-q[0], q[1]))
    for _, where, msg in off:
        rep.warn(where, msg)
    info["doors"] = "%d checked (height from %s), %d more than %.1f m off the ground in front" % (
        checked, ", ".join("%s %d" % (k, by_source[k]) for k in ("y", "interior", "baseY") if k in by_source), len(off), DOOR_STEP)



def other_buildings():
    """Ids of the buildings that data/overrides/ground.json adds (pipeline/city_photo/corrections.py)."""
    try:
        from city_photo import corrections
        return {e["id"] for e in corrections.add_buildings([], lambda x, z: 0.0, [])} if OTHER_TRACKS else set()
    except Exception:  # noqa: BLE001
        return set()


def skipped_ids():
    """Buildings the lead takes out of the manifest: {"<id>": {"skip": true}} in data/overrides/buildings.json."""
    if not OVERRIDES.exists():
        return set()
    try:
        data = json.loads(OVERRIDES.read_text(encoding="utf-8-sig"))
    except ValueError:
        return set()
    if not isinstance(data, dict):
        return set()
    return {k for k, v in data.items() if not k.startswith("_") and isinstance(v, dict) and v.get("skip") is True}

TIERS = {"landmark", "campus", "backdrop"}
HEIGHT_SOURCES = {"lidar", "osm:height", "osm:levels", "building:part", "default", "override"}
ROOF_SHAPES = {"flat", "gabled", "hipped", "shed", "pyramidal", "complex"}
TREE_SOURCES = {"lidar", "osm", "city"}
LANDMARKS = {"w25774628", "w25774796", "w25774831", "w25774723", "w25774741", "w25774742", "w25774740",
             "w594034896", "w411542659"}

ENTRY_KEYS = {"id", "name", "kind", "tier", "campus", "anchor", "footprint", "baseY", "height", "heightSource",
              "levels", "roof", "roofColor", "parts", "material", "collision", "model", "facade", "interior", "sources", "qa"}
ENTRY_REQUIRED = ENTRY_KEYS - {"parts", "model", "facade", "interior", "qa", "roofColor"}


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def err(self, where, msg):
        self.errors.append("%s: %s" % (where, msg))

    def warn(self, where, msg):
        self.warnings.append("%s: %s" % (where, msg))


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def is_str(v):
    return isinstance(v, str)


def shoelace_xz(ring):
    s = 0.0
    n = len(ring)
    for i in range(n):
        s += ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1]
    return 0.5 * s


def crossings(ring):
    def o(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    n = len(ring)
    c = 0
    for i in range(n):
        a1, a2 = ring[i], ring[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            b1, b2 = ring[j], ring[(j + 1) % n]
            d1, d2, d3, d4 = o(b1, b2, a1), o(b1, b2, a2), o(a1, a2, b1), o(a1, a2, b2)
            if ((d1 > 0 > d2) or (d1 < 0 < d2)) and ((d3 > 0 > d4) or (d3 < 0 < d4)):
                c += 1
    return c


def in_ring(x, z, ring):
    """Even-odd test: is (x, z) inside the ring?"""
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, zi = ring[i]
        xj, zj = ring[j]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            inside = not inside
        j = i
    return inside


def trunks_in_buildings(trees, buildings):
    """-> [(tree index, building id)] for every trunk inside a footprint (holes are outside)."""
    polys = []
    for b in buildings:
        if not isinstance(b, dict):
            continue
        for p in b.get("footprint") or []:
            try:
                outer = [(float(q[0]), float(q[1])) for q in p["outer"]]
                holes = [[(float(q[0]), float(q[1])) for q in h] for h in p.get("holes") or []]
            except (TypeError, ValueError, KeyError, IndexError):
                continue                      # a broken outline is reported by check_entry
            if len(outer) >= 3:
                xs = [q[0] for q in outer]
                zs = [q[1] for q in outer]
                polys.append((min(xs), min(zs), max(xs), max(zs), outer, holes, b.get("id")))
    out = []
    for i, t in enumerate(trees):
        if not (isinstance(t, dict) and is_num(t.get("x")) and is_num(t.get("z"))):
            continue
        x, z = t["x"], t["z"]
        for x0, z0, x1, z1, outer, holes, bid in polys:
            if x0 <= x <= x1 and z0 <= z <= z1 and in_ring(x, z, outer) and not any(in_ring(x, z, h) for h in holes):
                out.append((i, bid))
                break
    return out


def check_xz_list(rep, where, pts, min_len):
    if not isinstance(pts, list) or len(pts) < min_len:
        rep.err(where, "needs a list of at least %d [x, z] points" % min_len)
        return False
    for p in pts:
        if not (isinstance(p, list) and len(p) == 2 and is_num(p[0]) and is_num(p[1])):
            rep.err(where, "bad point %r" % (p,))
            return False
    return True


def check_ring(rep, where, ring, want_ccw_up):
    """Outer rings are CCW seen from above: with -Z north that is a NEGATIVE shoelace sum over (x, z)."""
    if not check_xz_list(rep, where, ring, 3):
        return 0.0
    if ring[0] == ring[-1]:
        rep.err(where, "ring is closed (first point repeated at the end)")
    for i in range(len(ring)):
        if ring[i] == ring[(i + 1) % len(ring)]:
            rep.err(where, "repeated consecutive point %r" % (ring[i],))
            break
    a = shoelace_xz(ring)
    if abs(a) < 1e-4:
        rep.err(where, "zero-area ring")
    elif (a < 0) != want_ccw_up:
        rep.err(where, "wrong winding (%s expected)" % ("counter-clockwise seen from above" if want_ccw_up else "clockwise seen from above"))
    x = crossings(ring)
    if x:
        rep.warn(where, "ring crosses itself %d time(s)" % x)
    return abs(a)


def check_polygon(rep, where, poly):
    if not isinstance(poly, dict) or set(poly) - {"outer", "holes"} or "outer" not in poly:
        rep.err(where, "polygon must be {outer, holes?}")
        return 0.0
    area = check_ring(rep, where + ".outer", poly["outer"], True)
    if "holes" in poly:
        if not isinstance(poly["holes"], list) or not poly["holes"]:
            rep.err(where, "holes must be a non-empty list when present")
        else:
            for i, h in enumerate(poly["holes"]):
                area -= check_ring(rep, "%s.holes[%d]" % (where, i), h, False)
    if area <= 0:
        rep.err(where, "polygon area is not positive")
    return area


def check_tags(rep, where, tags):
    if not isinstance(tags, dict) or not all(is_str(k) and is_str(v) for k, v in tags.items()):
        rep.err(where, "tags must be an object of strings")


def check_keys(rep, where, obj, allowed, required):
    if not isinstance(obj, dict):
        rep.err(where, "must be an object")
        return False
    extra = set(obj) - allowed
    missing = required - set(obj)
    if extra:
        rep.err(where, "unknown keys %s" % sorted(extra))
    if missing:
        rep.err(where, "missing keys %s" % sorted(missing))
    return not missing


def check_entry(rep, e):
    w = "manifest[%s]" % (e.get("id") if isinstance(e, dict) else "?")
    if not check_keys(rep, w, e, ENTRY_KEYS, ENTRY_REQUIRED):
        return
    if not (is_str(e["id"]) and re.match(r"^([wr]\d+|ov[0-9a-f]+)$", e["id"])):
        rep.err(w, "id must look like w123 or r123, or ov1a2b for a building from Overture")
    if not (e["name"] is None or (is_str(e["name"]) and e["name"])):
        rep.err(w, "name must be a non-empty string or null")
    if "roofColor" in e and not (is_str(e["roofColor"]) and re.match(r"^#[0-9a-f]{6}$", e["roofColor"])):
        rep.err(w, "roofColor must look like #a1b2c3")
    if not (is_str(e["kind"]) and e["kind"]):
        rep.err(w, "kind must be a non-empty string")
    if e["tier"] not in TIERS:
        rep.err(w, "bad tier %r" % (e["tier"],))
    if not isinstance(e["campus"], bool):
        rep.err(w, "campus must be boolean")
    a = e["anchor"]
    if not (isinstance(a, list) and len(a) == 3 and all(is_num(v) for v in a)):
        rep.err(w, "anchor must be [x, y, z]")
    if not (isinstance(e["footprint"], list) and e["footprint"]):
        rep.err(w, "footprint must be a non-empty list of polygons")
    else:
        for i, p in enumerate(e["footprint"]):
            check_polygon(rep, "%s.footprint[%d]" % (w, i), p)
    if not is_num(e["baseY"]):
        rep.err(w, "baseY must be a number")
    elif isinstance(a, list) and len(a) == 3 and is_num(a[1]) and abs(a[1] - e["baseY"]) > 1e-6 and "model" not in e:
        rep.warn(w, "anchor y %s differs from baseY %s" % (a[1], e["baseY"]))
    if not (is_num(e["height"]) and e["height"] > 0):
        rep.err(w, "height must be a positive number, got %r" % (e["height"],))
    elif e["height"] > 150:
        rep.warn(w, "height %s m is very tall" % e["height"])
    if e["heightSource"] not in HEIGHT_SOURCES:
        rep.err(w, "bad heightSource %r" % (e["heightSource"],))
    if not (e["levels"] is None or (is_num(e["levels"]) and e["levels"] > 0)):
        rep.err(w, "levels must be a positive number or null")
    r = e["roof"]
    if check_keys(rep, w + ".roof", r, {"shape", "ridgeHeight", "ridgeAzimuthDeg"}, {"shape"}):
        if r["shape"] not in ROOF_SHAPES:
            rep.err(w, "bad roof shape %r" % (r["shape"],))
        if "ridgeHeight" in r and not (is_num(r["ridgeHeight"]) and r["ridgeHeight"] >= e["height"] - 1e-6):
            rep.err(w, "roof.ridgeHeight must be a number at or above height (both are above baseY)")
        if "ridgeAzimuthDeg" in r and not (is_num(r["ridgeAzimuthDeg"]) and 0 <= r["ridgeAzimuthDeg"] < 180):
            rep.err(w, "roof.ridgeAzimuthDeg must be in [0, 180)")
    if "parts" in e:
        if not (isinstance(e["parts"], list) and e["parts"]):
            rep.err(w, "parts must be a non-empty list when present")
        else:
            for i, p in enumerate(e["parts"]):
                pw = "%s.parts[%d]" % (w, i)
                if not check_keys(rep, pw, p, {"footprint", "minHeight", "height", "roof"}, {"footprint", "minHeight", "height"}):
                    continue
                check_polygon(rep, pw + ".footprint", p["footprint"])
                if not (is_num(p["minHeight"]) and is_num(p["height"]) and p["height"] > p["minHeight"] >= 0):
                    rep.err(pw, "need height > minHeight >= 0")
                if "roof" in p and p["roof"] not in ROOF_SHAPES:
                    rep.err(pw, "bad roof %r" % (p["roof"],))
                elif is_num(p["height"]) and p["height"] > 200:
                    rep.warn(pw, "part top %s m is very tall" % p["height"])
    m = e["material"]
    if check_keys(rep, w + ".material", m, {"wall", "roof", "style"}, {"wall", "roof"}):
        if not all(is_str(v) and v for v in m.values()):
            rep.err(w, "material values must be non-empty strings")
        else:
            for key, known in (("wall", rules.WALL_KEYS), ("roof", rules.ROOF_KEYS), ("style", rules.STYLE_KEYS)):
                if key in m and m[key] not in known:
                    rep.warn(w, "material %s key %r is not in the documented list" % (key, m[key]))
    c = e["collision"]
    if not isinstance(c, dict) or c.get("type") not in ("footprint", "polygons", "none"):
        rep.err(w, "bad collision")
    elif c["type"] == "polygons":
        if set(c) != {"type", "polygons"} or not isinstance(c["polygons"], list):
            rep.err(w, "collision.polygons missing")
        else:
            for i, ring in enumerate(c["polygons"]):
                check_xz_list(rep, "%s.collision.polygons[%d]" % (w, i), ring, 3)
    elif set(c) != {"type"}:
        rep.err(w, "collision has unknown keys")
    if "model" in e:
        errs, extra = specs.model_problems(e["model"])
        for msg in errs:
            rep.err(w, msg)
        check_assets(rep, w + ".model", e["model"])
        if extra:
            rep.err(w + ".model", "unknown keys %s" % extra)
    if "facade" in e:
        errs, extra = specs.facade_problems(e["facade"])
        for msg in errs:
            rep.err(w + ".facade", msg)
        if extra:
            rep.err(w + ".facade", "unknown keys %s" % extra)
    if "interior" in e:
        it = e["interior"]
        if check_keys(rep, w + ".interior", it, {"tier", "status", "path"}, {"tier", "status"}):
            if it["tier"] not in (1, 2, 3) or it["status"] not in ("done", "approximate", "not started"):
                rep.err(w, "bad interior")
    s = e["sources"]
    if not (isinstance(s, list) and s and all(is_str(v) and v for v in s)):
        rep.err(w, "sources must be a non-empty list of strings")
    if "qa" in e:
        q = e["qa"]
        if check_keys(rep, w + ".qa", q, {"osmHeight", "lidarHeight", "lidarPoints", "builtAfterLidar"}, set()):
            for k in ("osmHeight", "lidarHeight", "lidarPoints"):
                if k in q and not is_num(q[k]):
                    rep.err(w, "qa.%s must be a number" % k)
            if "builtAfterLidar" in q and not isinstance(q["builtAfterLidar"], bool):
                rep.err(w, "qa.builtAfterLidar must be boolean")


def load(rep, name):
    p = PUBLIC / name
    if not p.exists():
        rep.err(name, "missing")
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"), parse_constant=lambda c: float("nan"))
    except ValueError as exc:
        rep.err(name, "not valid JSON: %s" % exc)
        return None


def unique_ids(rep, name, items):
    seen = set()
    for it in items:
        i = it.get("id") if isinstance(it, dict) else None
        if i in seen:
            rep.err(name, "duplicate id %r" % (i,))
        seen.add(i)
    return seen


def validate():
    rep = Report()
    info = {}
    _listing.clear()
    ground = None

    # ---- manifest ----
    man = load(rep, "manifest.json")
    if man is not None:
        if check_keys(rep, "manifest", man, {"version", "y0", "buildings"}, {"version", "y0", "buildings"}):
            if man["version"] != 1:
                rep.err("manifest", "version must be 1")
            if not is_num(man["y0"]):
                rep.err("manifest", "y0 must be a number")
            if not isinstance(man["buildings"], list):
                rep.err("manifest", "buildings must be a list")
            else:
                for e in man["buildings"]:
                    check_entry(rep, e)
                ids = unique_ids(rep, "manifest", man["buildings"])
                raw = json.loads((RAW / "buildings.json").read_text(encoding="utf-8"))["elements"]
                in_raw = {("w" if e["type"] == "way" else "r") + str(e["id"]) for e in raw}
                skipped = skipped_ids() & in_raw
                want = in_raw - skipped
                if want - ids:
                    rep.err("manifest", "%d raw buildings are missing: %s" % (len(want - ids), sorted(want - ids)[:10]))
                # buildings the map lacks: Overture (pipeline/city_layers) and the ones seen on the city photos
                others = {i for i in ids if re.match(r"^ov[0-9a-f]+$", i)} | other_buildings()
                if ids - in_raw - others:
                    rep.err("manifest", "ids not in the raw data: %s" % sorted(ids - in_raw - others)[:10])
                if ids & others:
                    info["buildingsNotOnTheMap"] = len(ids & others)
                if ids & skipped:
                    rep.err("manifest", "entries an override marks \"skip\" are still there: %s" % sorted(ids & skipped)[:10])
                by_id = {e.get("id"): e for e in man["buildings"] if isinstance(e, dict)}
                for lid in sorted(LANDMARKS):
                    if lid in skipped:
                        continue
                    if lid not in by_id:
                        rep.err("manifest", "landmark %s missing" % lid)
                    elif by_id[lid].get("tier") != "landmark":
                        rep.err("manifest", "%s should be tier landmark" % lid)
                for e in man["buildings"]:
                    for s in (e.get("sources") or []) if isinstance(e, dict) else []:
                        if isinstance(s, str) and s.startswith(("inside:", "duplicate-of:")):
                            lost = [i for i in s.split(":", 1)[1].split("+") if i not in ids]
                            if lost:
                                rep.warn("manifest[%s]" % e.get("id"), "marker %r points at %s, which has no entry" % (s, ", ".join(lost)))
                info["buildings"] = len(man["buildings"])
                if skipped:
                    info["skippedByOverride"] = len(skipped)

    # ---- terrain ----
    tm = load(rep, "terrain.json")
    if tm is not None and check_keys(rep, "terrain.json", tm,
                                     {"minX", "minZ", "cell", "width", "depth", "minY", "maxY", "source"},
                                     {"minX", "minZ", "cell", "width", "depth", "minY", "maxY", "source"}):
        for k in ("minX", "minZ", "cell", "minY", "maxY"):
            if not is_num(tm[k]):
                rep.err("terrain.json", "%s must be a number" % k)
        for k in ("width", "depth"):
            if not (isinstance(tm[k], int) and tm[k] >= 2):
                rep.err("terrain.json", "%s must be an integer >= 2" % k)
        if tm["source"] not in ("lidar", "flat"):
            rep.err("terrain.json", "bad source")
        bp = PUBLIC / "terrain.bin"
        if not bp.exists():
            rep.err("terrain.bin", "missing")
        elif not rep.errors or True:
            raw_b = bp.read_bytes()
            n = tm["width"] * tm["depth"] if isinstance(tm["width"], int) and isinstance(tm["depth"], int) else -1
            if len(raw_b) != 4 * n:
                rep.err("terrain.bin", "is %d bytes, expected width*depth*4 = %d" % (len(raw_b), 4 * n))
            else:
                vals = struct.unpack("<%df" % n, raw_b)
                if not all(math.isfinite(v) for v in vals):
                    rep.err("terrain.bin", "contains NaN or infinity")
                else:
                    lo, hi = min(vals), max(vals)
                    if abs(lo - tm["minY"]) > 2e-3 or abs(hi - tm["maxY"]) > 2e-3:
                        rep.err("terrain.json", "minY/maxY %s..%s do not match the data %s..%s" % (tm["minY"], tm["maxY"], lo, hi))
                    info["terrain"] = "%dx%d %s Y %.2f..%.2f" % (tm["width"], tm["depth"], tm["source"], lo, hi)
                    if all(is_num(tm[k]) for k in ("minX", "minZ", "cell")) and tm["cell"] > 0:
                        ground = (tm, vals)
                    # terrain16.bin is the same ground, packed: it has to unpack to these very numbers
                    pp = PUBLIC / "terrain16.bin"
                    if not pp.exists():
                        rep.err("terrain16.bin", "missing")
                    else:
                        try:
                            pw, pd, per, q = terrain16.unpack(pp.read_bytes())
                        except ValueError as exc:
                            rep.err("terrain16.bin", str(exc))
                        else:
                            if (pw, pd) != (tm["width"], tm["depth"]):
                                rep.err("terrain16.bin", "is %d x %d nodes, terrain.json says %d x %d" % (pw, pd, tm["width"], tm["depth"]))
                            elif struct.pack("<%df" % n, *[v / per for v in q]) != raw_b:
                                rep.err("terrain16.bin", "does not unpack to the heights of terrain.bin")
                            else:
                                info["terrain"] += ", terrain16.bin %d bytes" % pp.stat().st_size

    # ---- paths ----
    grounds = structures.load_all(LANDMARKS_DIR)[3]
    paths = load(rep, "paths.json")
    if paths is not None:
        if not isinstance(paths, list):
            rep.err("paths.json", "must be an array")
        else:
            unique_ids(rep, "paths.json", paths)
            for f in paths:
                w = "paths[%s]" % (f.get("id") if isinstance(f, dict) else "?")
                if not check_keys(rep, w, f, {"id", "kind", "name", "surface", "width", "points", "tags", "drawn"},
                                  {"id", "kind", "width", "points", "tags"}):
                    continue
                if "drawn" in f and f["drawn"] is not False:
                    rep.err(w, "drawn may only be false (leave it out for a path that is drawn)")
                if not (is_str(f["id"]) and is_str(f["kind"]) and f["kind"]):
                    rep.err(w, "id and kind must be strings")
                for k in ("name", "surface"):
                    if k in f and not is_str(f[k]):
                        rep.err(w, "%s must be a string" % k)
                if not (is_num(f["width"]) and 0 < f["width"] <= 60):
                    rep.err(w, "width must be in (0, 60] m, got %r" % (f["width"],))
                ok_points = check_xz_list(rep, w + ".points", f["points"], 2)
                check_tags(rep, w, f["tags"])
                if f["kind"] == "steps" and ok_points:
                    # the same measure as build.py: steps on a landmark's own stairs are marked, no others
                    share, name = structures.on_landmark(f["points"], grounds)
                    if (share > structures.STEPS_SHARE) != (f.get("drawn") is False):
                        rep.err(w, "%d %% of these steps lie on what blender/landmarks/%s models itself, so drawn: false is expected: re-run npm run data"
                                % (round(share * 100), name) if share > structures.STEPS_SHARE else
                                "drawn: false, but no landmark models these steps (%d %% on one): re-run npm run data" % round(share * 100))
            info["paths"] = len(paths)
            not_drawn = sorted(f["id"] for f in paths if isinstance(f, dict) and f.get("drawn") is False)
            if not_drawn:
                info["pathsNotDrawn"] = "%d (%s)" % (len(not_drawn), ", ".join(not_drawn[:8]))

    # ---- areas ----
    areas = load(rep, "areas.json")
    if areas is not None:
        if not isinstance(areas, list):
            rep.err("areas.json", "must be an array")
        else:
            unique_ids(rep, "areas.json", areas)
            n_campus = 0
            for f in areas:
                w = "areas[%s]" % (f.get("id") if isinstance(f, dict) else "?")
                if not check_keys(rep, w, f, {"id", "kind", "name", "polygon", "line", "tags"}, {"id", "kind", "polygon", "tags"}):
                    continue
                if not (is_str(f["id"]) and is_str(f["kind"]) and f["kind"]):
                    rep.err(w, "id and kind must be strings")
                if "name" in f and not is_str(f["name"]):
                    rep.err(w, "name must be a string")
                if "line" in f and not isinstance(f["line"], bool):
                    rep.err(w, "line must be boolean")
                if f.get("line"):
                    if not isinstance(f["polygon"], dict) or set(f["polygon"]) != {"outer"}:
                        rep.err(w, "a line feature carries only polygon.outer")
                    else:
                        check_xz_list(rep, w + ".polygon.outer", f["polygon"]["outer"], 2)
                else:
                    check_polygon(rep, w + ".polygon", f["polygon"])
                check_tags(rep, w, f["tags"])
                n_campus += f["kind"] == "campus"
            if n_campus != 1:
                rep.err("areas.json", "expected exactly one campus outline, found %d" % n_campus)
            info["areas"] = len(areas)

    # ---- props (a copy of the lead's data/overrides/props.json, sorted by id) ----
    prop_ids = set()
    props = load(rep, "props.json")
    if props is not None:
        if not isinstance(props, list):
            rep.err("props.json", "must be an array")
        else:
            for i, q in enumerate(props):
                w = "props[%s]" % (q.get("id") if isinstance(q, dict) and is_str(q.get("id")) else i)
                errs, extra = specs.prop_problems(q)
                for msg in errs:
                    rep.err(w, msg)
                check_assets(rep, w, q)
                if extra:
                    rep.warn(w, "keys that HeroProp does not have: %s" % extra)
            ids_in_order = [q.get("id") for q in props if isinstance(q, dict) and is_str(q.get("id"))]
            if ids_in_order != sorted(ids_in_order):
                rep.err("props.json", "must be sorted by id")
            prop_ids = unique_ids(rep, "props.json", props)
            info["props"] = len(props)

    # ---- points ----
    pts = load(rep, "points.json")
    if pts is not None:
        if not isinstance(pts, list):
            rep.err("points.json", "must be an array")
        else:
            ids = unique_ids(rep, "points.json", pts)
            for f in pts:
                w = "points[%s]" % (f.get("id") if isinstance(f, dict) else "?")
                if not check_keys(rep, w, f, {"id", "kind", "name", "x", "y", "z", "tags"}, {"id", "kind", "x", "y", "z", "tags"}):
                    continue
                if not (is_str(f["id"]) and is_str(f["kind"]) and f["kind"]):
                    rep.err(w, "id and kind must be strings")
                if "name" in f and not is_str(f["name"]):
                    rep.err(w, "name must be a string")
                if not all(is_num(f[k]) for k in ("x", "y", "z")):
                    rep.err(w, "x, y, z must be numbers")
                check_tags(rep, w, f["tags"])
            # The statue is always a point (the directory and QA read it). When a prop draws it, with the same
            # id or another one on the same spot, the point names that prop in tags.prop.
            for f in pts:
                if isinstance(f, dict) and isinstance(f.get("tags"), dict) and "prop" in f["tags"] and f["tags"]["prop"] not in prop_ids:
                    rep.err("points[%s]" % f.get("id"), "tags.prop names %r, which is not in props.json" % (f["tags"]["prop"],))
            statue = next((f for f in pts if isinstance(f, dict) and f.get("id") == "victory_salute"), None)
            if statue is None:
                rep.err("points.json", "the Olympic Black Power Statue (id victory_salute) is missing")
            elif statue.get("kind") != "statue":
                rep.err("points.json", "victory_salute must have kind 'statue'")
            elif "victory_salute" in prop_ids and (statue.get("tags") or {}).get("prop") != "victory_salute":
                rep.err("points.json", "victory_salute is in props.json, so the point must name it in tags.prop")
            info["points"] = len(pts)

    # ---- structures (merged from blender/landmarks/<name>/structure.json) ----
    for msg in structures.load(LANDMARKS_DIR)[2]:
        rep.err("structures", msg)
    st = load(rep, "structures.json")
    good_structs = []
    if st is not None:
        if not (isinstance(st, dict) and set(st) == {"structures", "terrain"} and isinstance(st["structures"], list)
                and isinstance(st["terrain"], list)):
            rep.err("structures.json", 'must be {"structures": [...], "terrain": [...]}')
        else:
            # terrain patches: well formed, and the terrain has them (applied in this order, a later one wins)
            want = {}
            for i, q in enumerate(st["terrain"]):
                w = "structures.terrain[%s]" % (q.get("name", i) if isinstance(q, dict) else i)
                if not check_keys(rep, w, q, set(structures.PATCH_KEYS), {"name", "from", "ring"}):
                    continue
                try:
                    if not (isinstance(q["name"], str) and isinstance(q["from"], str) and q["name"] and q["from"]):
                        raise ValueError("%s: name and from must be text" % w)
                    lvl = dict(q, ring=structures.ring_of(q["ring"], w), **structures.level_of(q, w))
                except ValueError as exc:
                    rep.err(w, str(exc))
                    continue
                if ground:
                    gm = ground[0]
                    for j, y in structures.patch_nodes(gm["minX"], gm["minZ"], gm["cell"], gm["width"], gm["depth"], lvl):
                        want[j] = (y, w)
            off = sorted((abs(ground[1][j] - y), w) for j, (y, w) in want.items() if abs(ground[1][j] - y) > 0.006) if ground else []
            if off:
                rep.err(off[-1][1], "the terrain does not have this patch: %d of its nodes differ, by up to %.3f m (%d nodes over all patches)"
                        % (sum(1 for d, w in off if w == off[-1][1]), off[-1][0], len(off)))
            info["terrainPatches"] = "%d, %d terrain nodes" % (len(st["terrain"]), len(want))
            known = prop_ids | ({e.get("id") for e in man["buildings"] if isinstance(e, dict)}
                                if isinstance(man, dict) and isinstance(man.get("buildings"), list) else set())
            names = [q.get("building") for q in st["structures"] if isinstance(q, dict)]
            if names != sorted(set(names)):
                rep.err("structures.json", "must hold one structure per building, sorted by building")
            for q in st["structures"]:
                w = "structures[%s]" % (q.get("building") if isinstance(q, dict) else "?")
                if not check_keys(rep, w, q, {"building", "floors", "walls", "blocks"}, {"building", "floors", "walls", "blocks"}):
                    continue
                try:
                    structures.parse(q, w)
                except ValueError as exc:
                    rep.err(w, str(exc))
                    continue
                good_structs.append(q)
                if q["building"] not in known:
                    rep.err(w, "building %r is neither a manifest entry nor a prop" % (q["building"],))
            info["structures"] = len(st["structures"])
    check_doors(rep, info, man, ground, good_structs)

    # ---- trees ----
    trees = load(rep, "trees.json")
    if trees is not None:
        if not isinstance(trees, list):
            rep.err("trees.json", "must be an array")
        else:
            tree_ids = set()
            for i, t in enumerate(trees):
                w = "trees[%d]" % i
                if not check_keys(rep, w, t, {"id", "x", "y", "z", "height", "crownRadius", "species", "source"},
                                  {"id", "x", "y", "z", "height", "crownRadius", "source"}):
                    continue
                if not (is_str(t["id"]) and t["id"]):
                    rep.err(w, "id must be a non-empty string")
                elif t["id"] in tree_ids:
                    rep.err(w, "id %r is used twice" % (t["id"],))
                else:
                    tree_ids.add(t["id"])
                if not all(is_num(t[k]) for k in ("x", "y", "z", "height", "crownRadius")):
                    rep.err(w, "x, y, z, height, crownRadius must be numbers")
                elif not (0 < t["height"] <= 80 and 0 < t["crownRadius"] <= 25):
                    rep.err(w, "implausible size: height %s, crownRadius %s" % (t["height"], t["crownRadius"]))
                if "species" in t and not (is_str(t["species"]) and t["species"]):
                    rep.err(w, "species must be a non-empty string")
                elif "species" in t and t["species"] not in rules.TREE_KEYS:
                    rep.warn(w, "species key %r is not in the documented list" % (t["species"],))
                if t["source"] not in TREE_SOURCES:
                    rep.err(w, "bad source %r" % (t["source"],))
            # no trunk inside a building: roofs, masts and overhanging crowns must not become trees
            # (a tree in a courtyard, that is inside a hole of the outline, is fine)
            if isinstance(man, dict) and isinstance(man.get("buildings"), list):
                inside = trunks_in_buildings(trees, man["buildings"])
                for i, bid in inside[:20]:
                    rep.err("trees[%d]" % i, "the trunk at (%s, %s) stands inside the outline of building %s"
                            % (trees[i].get("x"), trees[i].get("z"), bid))
                if len(inside) > 20:
                    rep.err("trees.json", "%d trunks stand inside building outlines" % len(inside))
                info["treesInBuildings"] = len(inside)
            # no trunk in a roadway that the rule of roadway.py would move behind the curb
            road = roadway.load()
            if road is not None:
                left, kept = [], 0
                for i, t in enumerate(trees):
                    if not (isinstance(t, dict) and is_num(t.get("x")) and is_num(t.get("z"))):
                        continue
                    out = road.way_out(t["x"], t["z"])
                    if out is None:
                        continue
                    move, to = out
                    free = to is not None and move <= roadway.MAX_MOVE and not road.inside(round(to[0], 2), round(to[1], 2))
                    if free and isinstance(man, dict) and isinstance(man.get("buildings"), list):
                        free = not trunks_in_buildings([{"x": round(to[0], 2), "z": round(to[1], 2)}], man["buildings"])
                    if free:
                        left.append((i, move))
                    else:
                        kept += 1
                for i, move in left[:20]:
                    rep.err("trees[%d]" % i, "the trunk at (%s, %s) stands in a roadway, %.1f m from the place behind the curb"
                            % (trees[i].get("x"), trees[i].get("z"), move))
                if len(left) > 20:
                    rep.err("trees.json", "%d trunks stand in a roadway" % len(left))
                if kept:
                    rep.warn("trees.json", "%d trunks stay in a roadway: more than %.0f m from the place behind the nearest curb, or nowhere to go there"
                             % (kept, roadway.MAX_MOVE))
                info["treesInRoadway"] = "%d to move, %d kept" % (len(left), kept)
            info["trees"] = len(trees)
    return rep, info


def main():
    rep, info = validate()
    if "--doors" in sys.argv:
        for wmsg in rep.warnings:
            if wmsg.startswith("doors["):
                print(wmsg)
        return 0
    kinds = {}
    for wmsg in rep.warnings:
        k = wmsg.split(": ", 1)[1].split(" ")[0:3]
        kinds[" ".join(k)] = kinds.get(" ".join(k), 0) + 1
    doors = [m for m in rep.warnings if m.startswith("doors[")]
    rest = [m for m in rep.warnings if not m.startswith("doors[")]
    for wmsg in rest[:12] + doors[:8]:
        print("  warning: %s" % wmsg)
    if len(rest) > 12 or len(doors) > 8:
        print("  ... %d warnings in total, %d of them doors (python pipeline/validate.py --doors lists them all)" % (len(rep.warnings), len(doors)))
    for e in rep.errors[:60]:
        print("  ERROR: %s" % e)
    if len(rep.errors) > 60:
        print("  ... %d errors in total" % len(rep.errors))
    print("validate: %s, %d errors, %d warnings %s" % ("FAILED" if rep.errors else "ok", len(rep.errors), len(rep.warnings), info))
    return 1 if rep.errors else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    sys.exit(main())
