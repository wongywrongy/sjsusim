"""Collects the ways into buildings for public/data/nav/doors.json. Pure standard library.

Four sources, the best one wins where two mean the same door:
  model  blender/landmarks/*/dims.json or structure.json, `doors`: where the building's own model has its doors.
         That list is complete: every door in it is taken, and map and photo doors of that building are dropped.
         A door has `y`, the floor height in the doorway, where the record says it (floorY, else sill, else y).
         Service doors (`service: true`, kind service or shut, or "service" in the name) are listed, but
         build.py gives them no walk node, so no route starts or ends there.
  map    entrance nodes, places where a walkway meets the outline, places where a driveway enters a garage
  photo  entrances read from photos in data/building-specs/*.json
  guess  nothing known: the wall that faces the closest walkway

overrides.json, by hand:
  `doors`  a door {building, x, z, ...}. With `"source": "model"` it is a door from a modeler's report: it stays where
           the report has it, faces the way `bearingDeg` says or else the way the nearest wall does, and the building's
           list counts as complete, like a list in dims.json. `"y": "floor"` takes the height from the building's own
           floor. Other sources are moved onto the outline. An entry {id, ...} without a position changes the door of
           that id (width, y, service, name, bearingDeg), whoever lists it.
  `walks`  a piece of walk between two doors where no walkway of the map runs, on a built floor: a bridge, a gallery.
           {from, to, via, width, over}: each end names a door as {building, x, z}; the `from` door is tied to the walk
           graph by this piece alone (no outside stair is made up for it), the `to` door by whatever ties it anyway.
           `over` lists the buildings the piece may cross.

Door numbers live in door-ids.json. A door keeps its number as long as something still puts it in the same place, so
new models and specs can arrive in any order. Never renumber that file by hand: interiors point at these ids.
"""
import json
import math

import geo
from osm import ROOT

REGISTRY = ROOT / "tools" / "nav" / "door-ids.json"
RANK = {"model": 0, "map": 1, "photo": 2, "guess": 3}
SAME = 4.0             # two sources this close on one side of a building mean the same door
KEEP_ID = 3.0          # a door that moved less than this is still the same door
RAISED = 2.0           # floor this far above or below the campus ground: reached by an outside stair


def rings(b):
    for poly in b["polys"]:
        for ring in poly:
            yield poly, ring


def normal(poly, a, b):
    """Outward normal of the edge a-b."""
    d = geo.unit(a, b)
    n = (-d[1], d[0])
    mid = geo.lerp(a, b, 0.5)
    return (-n[0], -n[1]) if geo.in_poly((mid[0] + n[0] * 0.05, mid[1] + n[1] * 0.05), poly) else n


def on_wall(b, p, toward=None, width=1.0):
    """The place on the outline nearest to p, and the bearing you face walking out. `toward` breaks ties at corners."""
    best = None
    for poly, ring in rings(b):
        n = len(ring)
        for i in range(n):
            u, v = ring[i], ring[(i + 1) % n]
            L = geo.dist(u, v)
            if L < 0.8:
                continue
            d, t = geo.seg_dist(p, u, v)
            nrm = normal(poly, u, v)
            face = nrm[0] * toward[0] + nrm[1] * toward[1] if toward else 0.0
            score = d - 0.9 * face - 0.02 * min(L, 10.0)
            if best is None or score < best[0] - 1e-9:
                half = min(width / 2 + 0.15, L / 2)
                s = min(L - half, max(half, t * L))
                best = (score, geo.lerp(u, v, s / L), geo.bearing(*nrm), d)
    return best[1:] if best else None


HEIGHTS = ("floorY", "sill", "y")      # where a record keeps the floor height in the doorway; the first one found counts


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def is_service(r):
    """Staff and delivery doors: they are listed, but no walkway leads to them and nobody is sent there."""
    words = "".join(c if c.isalpha() else " " for c in str(r.get("name") or "").lower()).split()
    return r.get("service") is True or r.get("kind") in ("service", "shut") or "service" in words


def model_rows(d):
    """The door records of one landmark file, dims.json or structure.json -> [(record, building id or None)].

    dims.json: `doors` as a list or as {name: record}; Tower Hall lists every opening of its walls instead.
    structure.json: `doors` in a structure (the building is the structure's), or beside `structures`.
    """
    def listed(v):
        rows = [dict(r, name=k) for k, r in sorted(v.items()) if isinstance(r, dict)] if isinstance(v, dict) else v if isinstance(v, list) else []
        return [r for r in rows if isinstance(r, dict)]

    out = []
    for s in d if isinstance(d, list) else [d] + (d.get("structures") if isinstance(d.get("structures"), list) else []) if isinstance(d, dict) else []:
        if not isinstance(s, dict):
            continue
        bid = s.get("building") if isinstance(s.get("building"), str) else s.get("id") if isinstance(s.get("id"), str) else None
        out += [(r, bid) for r in listed(s.get("doors"))]
        out += [({"name": o["id"], "x": o["world"][0], "z": o["world"][2], "y": o["world"][1], "bearingDeg": o["bearing_out"], "width": o["width"]}, bid)
                for o in s.get("openings") or [] if isinstance(o, dict) and o.get("type") == "door" and "world" in o]
    return out


def from_models(m, notes):
    """Doors the landmark models publish: every one they list. The files differ, so read what is there and say what was skipped."""
    out, complete = [], set()
    root = ROOT / "blender" / "landmarks"
    for folder in sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []:
        rows, rot = [], 0.0
        for name in ("dims.json", "structure.json"):
            f = folder / name
            if not f.exists():
                continue
            try:
                d = json.loads(f.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError) as exc:
                notes["model file skipped"].append((folder.name, name, str(exc)[:60]))
                continue
            rows += model_rows(d)
            if name == "dims.json" and isinstance(d, dict):
                rot = math.radians((d.get("frame") or {}).get("rotationDeg", 0.0))
        if not rows:
            if (folder / "dims.json").exists():
                notes["model file skipped"].append((folder.name, "no list of doors in it"))
            continue
        got = []
        for r, bid in rows:
            c, at = r.get("centreWorld"), r.get("at")
            x, z = (c[0], c[2]) if c else (at[0], at[1]) if isinstance(at, list) and len(at) == 2 else (r.get("x"), r.get("z"))
            if not (is_num(x) and is_num(z)) or r.get("outside") is False:
                notes["model door skipped"].append((folder.name, r.get("name") or r.get("id")))
                continue
            if is_num(r.get("bearingDeg")):
                bearing = float(r["bearingDeg"])
            elif isinstance(r.get("outwardGrid"), list) and len(r["outwardGrid"]) == 2:
                u, v = r["outwardGrid"]
                bearing = geo.bearing(u * math.cos(rot) - v * math.sin(rot), -(u * math.sin(rot) + v * math.cos(rot)))
            else:
                notes["model door skipped"].append((folder.name, r.get("name") or r.get("id"), "no bearing"))
                continue
            y = next((float(r[k]) for k in HEIGHTS if is_num(r.get(k))), None)
            floor = y or 0.0
            own = r["id"] if ":" in str(r.get("id", "")) else None
            bid = own.split(":")[0] if own else r["building"] if isinstance(r.get("building"), str) else bid
            if bid is None:
                bid = min(m.buildings, key=lambda b: min(geo.ring_dist((x, z), ring)[0] for _, ring in rings(b)))["id"]
            got.append({"building": bid, "p": (x, z), "bearing": bearing, "width": float(r.get("clearWidth") or r.get("width") or 1.8), "source": "model",
                        "id": own, "name": r.get("name"), "rise": abs(floor) if abs(floor) > RAISED else 0.0, "y": y, "service": is_service(r)})
        complete |= {g["building"] for g in got}
        out += got
    # interiors already carry door ids; where a model door has none of its own, it takes the one of the same doorway inside
    f = ROOT / "public" / "data" / "interiors" / "index.json"
    inside = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    for b in inside.get("buildings") or []:
        mine = [g for g in out if g["building"] == b.get("id") and not g["id"]]
        for x in b.get("doors") or []:
            best = min(mine, key=lambda g: geo.dist(g["p"], (x["x"], x["z"])), default=None)
            if best is not None and geo.dist(best["p"], (x["x"], x["z"])) < 1.0 and x["id"].startswith(b["id"] + ":"):
                best["id"] = x["id"]
                mine.remove(best)
    return out, complete


def from_map(m, walk, R):
    out = []
    near = geo.Grid(30.0)
    for i, b in enumerate(m.buildings):
        for _, ring in rings(b):
            near.add(i, geo.bounds(ring))
    for n in sorted(m.ntags):
        t = m.ntags[n]
        if "entrance" not in t and "door" not in t:
            continue
        if t.get("indoor") in ("door", "yes") or t.get("entrance") in ("emergency", "exit", "no") or t.get("level", "0") != "0":
            continue
        p = m.nodes[n]
        found = [(min(geo.ring_dist(p, ring)[0] for _, ring in rings(m.buildings[i])), m.buildings[i]["open"], i) for i in near.near(geo.grow((*p, *p), 2.0))]
        found = [x for x in found if x[0] < 1.6 and not x[1]]
        if not found:
            continue            # campus gates carry the same tag
        b = m.buildings[min(found)[2]]
        kind = t["entrance"] if "entrance" in t else "yes"
        width = float(t["width"]) if t.get("width", "").replace(".", "", 1).isdigit() else 1.9 if kind == "main" else 1.8 if b["campus"] and kind == "yes" else 1.0
        # the walkway that arrives here shows which way the door faces
        toward = None
        for w, (nodes, tags) in m.ways.items():
            if n in nodes and tags.get("highway") in ("footway", "path", "pedestrian", "steps", "service"):
                k = nodes.index(n)
                for q in (k - 1, k + 1):
                    if 0 <= q < len(nodes) and not any(geo.in_poly(geo.lerp(p, m.nodes[nodes[q]], 0.5), poly) for poly in b["polys"]):
                        toward = geo.unit(p, m.nodes[nodes[q]])
        q, bearing, _ = on_wall(b, p, toward, width)
        out.append({"building": b["id"], "p": q, "bearing": bearing, "width": width, "source": "map", "node": n if n in walk.at_node and walk.at_node[n] and geo.dist(p, q) < 0.1 else None})
    for e in walk.entries:
        b = m.building(e["building"])
        if e["through"] < 1.5 and not b["campus"]:
            continue
        if e["node"] not in walk.at_node or not walk.at_node[e["node"]]:
            continue
        eid = next(iter(walk.at_node[e["node"]]))
        ed = walk.edges[eid]
        other = ed["points"][1] if ed["a"] == e["node"] else ed["points"][-2]
        width = 1.8 if b["campus"] else 1.0
        q, bearing, _ = on_wall(b, e["p"], geo.unit(e["p"], other), 0.4)
        out.append({"building": b["id"], "p": q, "bearing": bearing, "width": width, "source": "map", "node": e["node"] if geo.dist(e["p"], q) < 0.1 else None})
    # where cars drive in
    for k in sorted(R.ends_as, key=str):
        if R.ends_as[k] != "mouth" or not R.ends[k] or k not in R.xz:
            continue
        i, side = R.ends[k][0]
        if not any(l["chain"] == i for l in R.lanes.values()):
            continue
        p = R.xz[k]
        d = geo.heading(R.chains[i].out(side), 0.0, 3.0)
        found = [(min(geo.ring_dist(p, ring)[0] for _, ring in rings(m.buildings[x])), x) for x in near.near(geo.grow((*p, *p), 3.0))]
        if not found or min(found)[0] > 2.5:
            continue
        b = m.buildings[min(found)[1]]
        if b["campus"] or b["style"] == "parking_garage":
            width = max(3.0, min(6.0, R.chains[i].section.total()))
            q, bearing, _ = on_wall(b, p, d, width)
            out.append({"building": b["id"], "p": q, "bearing": bearing, "width": width, "source": "map", "cars": True})
    # where they drive through: an opening in the wall at each end
    for i in sorted({l["chain"] for l in R.lanes.values() if l["use"] == "car" and "chain" in l}):
        c = R.chains[i]
        for a, z, bid in R.obs.spans(c.pts):
            b = m.building(bid)
            if not b["campus"]:
                continue
            for s, turn in ((a, -1), (z, 1)):
                h = geo.heading(c.pts, s, 3.0)
                width = max(3.0, min(6.0, c.section.total()))
                q, bearing, _ = on_wall(b, geo.at(c.pts, s), (h[0] * turn, h[1] * turn), width)
                out.append({"building": bid, "p": q, "bearing": bearing, "width": width, "source": "map", "cars": True})
    return out


def from_photos(m, notes):
    """Entrances of the building specs, placed the way the facade kit does (src/facade/core/plan.ts, locateEntrance)."""
    out = []
    for f in sorted((ROOT / "data" / "building-specs").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        spec = d.get("facade", d)
        b = next((x for x in m.buildings if x["id"] == f.stem), None)
        for h in spec.get("entrances") or []:
            if b is None:
                notes["spec without a building"].append((f.stem,))
                continue
            at = locate(b, h["bearingDeg"], h["along"])
            if at is None:
                notes["photo entrance without a wall"].append((f.stem, h["bearingDeg"], h["along"]))
                continue
            out.append({"building": b["id"], "p": at[0], "bearing": at[1], "width": float(h.get("width") or 1.8), "cars": h.get("kind") == "garage", "wide": h.get("kind") in ("lobby", "arcade"),
                        "source": "photo" if spec.get("confidence") == "photo" else "guess"})
    return out


def locate(b, bearing_deg, along):
    n = geo.from_bearing(bearing_deg)
    tx, tz = n[1], -n[0]
    outer = [poly[0] for poly in b["polys"]]
    ts = [p[0] * tx + p[1] * tz for ring in outer for p in ring]
    lo, hi = min(ts), max(ts)
    target = lo + along * (hi - lo)
    best = None
    for poly in b["polys"]:
        ring = poly[0]
        for i in range(len(ring)):
            u, v = ring[i], ring[(i + 1) % len(ring)]
            L = geo.dist(u, v)
            nrm = normal(poly, u, v)
            facing = nrm[0] * n[0] + nrm[1] * n[1]
            if L < 1.4 or facing < 0.64:
                continue
            ta, tb = u[0] * tx + u[1] * tz, v[0] * tx + v[1] * tz
            if ta > tb:
                u, v, ta, tb = v, u, tb, ta
            if tb - ta < 1e-6:
                continue
            miss = ta - target if target < ta else target - tb if target > tb else 0.0
            out = (u[0] + v[0]) / 2 * n[0] + (u[1] + v[1]) / 2 * n[1]
            score = -100 * miss + out + facing
            if best is None or score > best[0] + 1e-9:
                best = (score, geo.lerp(u, v, min(1.0, max(0.0, (target - ta) / (tb - ta)))), geo.bearing(*nrm))
    return best[1:] if best else None


def guess(b, walk):
    """The wall that faces the closest walkway."""
    grid = walk.index()
    main = walk.parts()[0]

    def any_way(p, reach=60.0):
        """The nearest walkway whatever stands between: for a building that is boxed in, the door finds its way round."""
        found = None
        for eid in grid.near((p[0] - reach, p[1] - reach, p[0] + reach, p[1] + reach)):
            e = walk.edges.get(eid)
            if e is None or e["a"] not in main or e["kind"] in ("crossing", "steps"):
                continue
            d, s, q = geo.nearest(e["points"], p)
            if d <= reach and (found is None or (round(d, 4), eid) < found[:2]):
                found = (round(d, 4), eid, s, q)
        return found

    best = None
    for straight in (True, False):
        for poly, ring in rings(b):
            for i in range(len(ring)):
                u, v = ring[i], ring[(i + 1) % len(ring)]
                L = geo.dist(u, v)
                if L < 1.8:
                    continue
                nrm = normal(poly, u, v)
                p = geo.lerp(u, v, 0.5)
                out = (p[0] + nrm[0] * 0.5, p[1] + nrm[1] * 0.5)
                hit = walk.closest(out, grid, 60.0, lambda e: walk.edges[e]["a"] in main, fences=False) if straight else any_way(out)
                if not hit:
                    continue
                d, _, _, q = hit
                face = nrm[0] * (q[0] - p[0]) + nrm[1] * (q[1] - p[1])
                score = d + (15.0 if face <= 0 else 0.0) - 0.2 * min(L, 30.0)
                if best is None or score < best[0] - 1e-9:
                    best = (score, p, geo.bearing(*nrm))
        if best is not None:
            break
    if best is None:
        return None
    return {"building": b["id"], "p": best[1], "bearing": best[2], "width": 1.8, "source": "guess"}


def from_overrides(m, notes):
    """Doors of overrides.json -> (rows, changes to doors that other sources list). See the top of this file."""
    rows, changes = [], []
    for x in m.overrides.get("doors") or []:
        if not (is_num(x.get("x")) and is_num(x.get("z"))):
            if isinstance(x.get("id"), str):
                changes.append(x)
            else:
                notes["override door skipped"].append((str(x)[:60],))
            continue
        b = next((b for b in m.buildings if b["id"] == x.get("building")), None)
        if b is None:
            notes["override door skipped"].append((x.get("building"), "no such building"))
            continue
        given = is_num(x.get("bearingDeg"))
        width = float(x.get("width", 1.8))
        source = x.get("source", "photo")
        q, bearing, _ = on_wall(b, (x["x"], x["z"]), geo.from_bearing(x["bearingDeg"]) if given else None, width)
        if source == "model":
            q, bearing = (float(x["x"]), float(x["z"])), float(x["bearingDeg"]) if given else bearing
        row = {"building": b["id"], "p": q, "bearing": bearing, "width": width, "source": source, "listed": True}
        y = floor_of(b["id"], q, bearing) if x.get("y") == "floor" else x.get("y")
        if is_num(y):
            row["y"] = float(y)
        if x.get("name"):
            row["name"] = x["name"]
        if is_service(x):
            row["service"] = True
        if source == "model":
            row["rise"] = abs(row.get("y") or 0.0) if abs(row.get("y") or 0.0) > RAISED else 0.0
            if isinstance(x.get("id"), str) and x["id"].startswith(b["id"] + ":"):
                row["id"] = x["id"]
        rows.append(row)
    return rows, changes


_floors = None


def floor_of(bid, p, bearing):
    """Floor height at a door that names none: a level floor the building's own structure has there, else the building's base."""
    global _floors
    if _floors is None:
        f, g = ROOT / "public" / "data" / "structures.json", ROOT / "public" / "data" / "manifest.json"
        built = json.loads(f.read_text(encoding="utf-8")).get("structures", []) if f.exists() else []
        _floors = ([(s.get("building"), fl) for s in built for fl in s.get("floors", []) if is_num(fl.get("y"))],
                   {e["id"]: e.get("baseY") for e in json.loads(g.read_text(encoding="utf-8"))["buildings"]})
    n = geo.from_bearing(bearing)
    for q in ((p[0] + n[0] * 0.5, p[1] + n[1] * 0.5), p):
        for b, fl in _floors[0]:
            if b == bid and geo.in_poly(q, [[tuple(c) for c in fl["ring"]]]):
                return fl["y"]
    return _floors[1].get(bid)


def change(rows, changes, notes):
    """{id, field: value} entries of overrides.json: what a hand check knows better than the door's source."""
    for x in changes:
        d = next((d for d in rows if d["id"] == x["id"]), None)
        if d is None:
            notes["override names a door that is not there"].append((x["id"],))
            continue
        if is_num(x.get("width")):
            d["width"] = float(x["width"])
        if is_num(x.get("y")):
            d["y"] = float(x["y"])
        if is_num(x.get("bearingDeg")):
            d["bearing"] = float(x["bearingDeg"])
        if x.get("name"):
            d["name"] = x["name"]
        if isinstance(x.get("service"), bool):
            d["service"] = x["service"]


def door_at(end, rows, reach=1.5):
    """The door an end of a walk piece names: the nearest one of that building. Rows of this module or of doors.json."""
    at = lambda d: d["p"] if "p" in d else (d["x"], d["z"])  # noqa: E731
    mine = [d for d in rows if d["building"] == end.get("building") and not d.get("service")]
    best = min(mine, key=lambda d: geo.dist(at(d), (end["x"], end["z"])), default=None)
    return best if best is not None and geo.dist(at(best), (end["x"], end["z"])) <= reach else None


def walks(m, rows, notes=None):
    """Walk pieces of overrides.json -> [(from door, to door, piece)]. A door starts one piece at most."""
    out, seen = [], set()
    for w in m.overrides.get("walks") or []:
        a, b = door_at(w["from"], rows), door_at(w["to"], rows)
        if a is None or b is None or a is b or a["id"] in seen:
            if notes is not None:
                notes["walk piece skipped"].append((w.get("name"), "no door at its %s" % ("start" if a is None else "end") if a is None or b is None else "its start is taken"))
            continue
        seen.add(a["id"])
        out.append((a, b, w))
    return out


def tie(W, pieces):
    """Lays the walk pieces: each joins its `from` door to the node of its `to` door. -> doors that stay untied."""
    left = list(pieces)
    while left:
        ready = [x for x in left if "p_node" in x[1]]
        if not ready:
            break
        for x in ready:
            a, b, w = x
            node = "door:" + a["id"]
            W.xz[node] = a["p"]
            pts = geo.clean([a["p"]] + [tuple(p) for p in w.get("via") or []] + [W.xz[b["p_node"]]], 0.05)
            W.add("door", node, b["p_node"], pts, "path", float(w.get("width", 2.0)), ["points", "width"], name="door.%s" % a["id"])
            W.door_at[node] = a["id"]
            a["p_node"] = node
            left.remove(x)
    for a, b, w in left:
        W.notes["walk piece without an end on the walkways"].append((w.get("name"), a["id"], b["id"]))
    return [a for a, _, _ in left]


def merge(rows):
    """One entry per real door: the best source wins, the others lend what it lacks."""
    rows = sorted(rows, key=lambda d: (d["building"], RANK[d["source"]], not d.get("listed"), d.get("node") is None, round(d["p"][0], 2), round(d["p"][1], 2)))
    out = []
    for d in rows:
        twin = None
        for o in out:
            if o["building"] != d["building"] or bool(o.get("cars")) != bool(d.get("cars")):
                continue
            gap = geo.dist(o["p"], d["p"])
            turn = abs(geo.angle_diff(o["bearing"], d["bearing"]))
            reach = SAME if not (d.get("wide") or o.get("wide")) else max(SAME, max(d["width"], o["width"]) / 2 + 3.0)
            if d.get("cars"):
                reach = 8.0
            close = 1.2 if d["source"] == "photo" else 2.6
            if d["source"] == o["source"] and d["source"] in ("photo", "model"):
                reach = close = 0.5         # one source never lists a door twice
            if gap < reach and turn < 60 or gap < close:
                twin = o
                break
        if twin is None:
            out.append(dict(d))
            continue
        if d["source"] == "model":
            for k in ("id", "y", "name"):       # the same door from a list by hand and from the model's file
                if twin.get(k) is None and d.get(k) is not None:
                    twin[k] = d[k]
        if d["source"] == "photo" and twin["source"] == "map":
            twin["width"] = d["width"]
            twin["wide"] = d.get("wide")
        if gap < 0.1 and twin.get("node") is None and d.get("node") is not None and d["source"] == "map" and twin["source"] == "map":
            twin["node"] = d["node"]
    return out


def number(rows):
    """Gives every door its id, from the registry where it is known."""
    reg = json.loads(REGISTRY.read_text(encoding="utf-8")) if REGISTRY.exists() else {}
    for bid in sorted({d["building"] for d in rows}):
        mine = [d for d in rows if d["building"] == bid]
        known = reg.setdefault(bid, [])
        fixed = {int(d["id"].split(":")[1]): d for d in mine if d.get("id")}
        # a number the model hands out belongs to the model's door
        known[:] = [k for k in known if k["n"] not in fixed]
        for n, d in fixed.items():
            known.append({"n": n, "x": 0.0, "z": 0.0})
            d["n"] = n
        pairs = []
        for i, d in enumerate(mine):
            if "n" in d:
                continue
            for k in known:
                if k["n"] in fixed:
                    continue
                if d.get("name") and k.get("name"):
                    if d["name"] == k["name"]:
                        pairs.append((-1.0, i, k["n"]))
                elif geo.dist(d["p"], (k["x"], k["z"])) <= KEEP_ID:
                    pairs.append((round(geo.dist(d["p"], (k["x"], k["z"])), 3), i, k["n"]))
        taken = set(fixed)
        for _, i, n in sorted(pairs):
            if "n" not in mine[i] and n not in taken:
                mine[i]["n"] = n
                taken.add(n)
        nxt = max([k["n"] for k in known] + [0]) + 1
        for d in sorted((d for d in mine if "n" not in d), key=lambda d: (RANK[d["source"]], d.get("name") or "", round(d["p"][0], 2), round(d["p"][1], 2))):
            d["n"] = nxt
            known.append({"n": nxt, "x": 0.0, "z": 0.0})
            nxt += 1
        for d in mine:
            d["id"] = "%s:%d" % (bid, d["n"])
            k = next(k for k in known if k["n"] == d["n"])
            k.update({"x": round(d["p"][0], 2) + 0.0, "z": round(d["p"][1], 2) + 0.0})
            if d.get("name"):
                k["name"] = d["name"]
        known.sort(key=lambda k: k["n"])
    rows_text = ",\n".join(' "%s": [\n%s\n ]' % (b, ",\n".join("  " + json.dumps(k, ensure_ascii=False, sort_keys=True) for k in reg[b])) for b in sorted(reg) if reg[b])
    REGISTRY.write_text("{\n" + rows_text + "\n}\n", encoding="utf-8", newline="\n")


def collect(m, walk, R, notes):
    models, complete = from_models(m, notes)
    listed, changes = from_overrides(m, notes)
    complete |= {d["building"] for d in listed if d["source"] == "model"}
    rows = models + [d for d in from_map(m, walk, R) + from_photos(m, notes) if d["building"] not in complete] + listed
    out = merge(rows)
    # a building with nothing but a car entrance still needs a way in on foot
    have = {d["building"] for d in out if not d.get("cars")}
    for b in m.buildings:
        if not b["campus"] or b["id"] in have:
            continue
        if b["open"]:
            notes["no walls, no door"].append((b["id"], b["name"] or b["kind"]))
            continue
        if b["style"] == "parking_garage" and any(d["building"] == b["id"] for d in out):
            pass
        g = guess(b, walk)
        if g:
            out.append(g)
        else:
            notes["no door found"].append((b["id"], b["name"]))
    number(out)
    change(out, changes, notes)
    out.sort(key=lambda d: (d["building"], d["n"]))
    return out
