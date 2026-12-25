"""Proves the three nav files. Exits with an error when something is wrong; finishes in well under a minute.

    python tools/nav/check.py            # problems, then the notes worth reading
    python tools/nav/check.py --all      # every note in full

PROBLEM lines fail the run. NOTE lines are true but not errors: places where the map, the photos and paths.json disagree.
"""
import json
import math
import os
import subprocess
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402
import osm  # noqa: E402

NAV = osm.ROOT / "public" / "data" / "nav"
PASEOS = ("w45409564", "w1431447662")       # the closed parts of 7th Street and San Carlos, as areas
problems, notes = [], defaultdict(list)


def bad(what, *more):
    problems.append("%s: %s" % (what, " ".join(str(x) for x in more)))


def note(what, *more):
    notes[what].append(" ".join(str(x) for x in more))


# ---------- shapes ----------

NUM, STR, LIST = (int, float), str, list
SHAPES = {
    "lane": ({"id": STR, "way": STR, "kind": STR, "use": ("car", "bike"), "points": LIST, "width": NUM, "speed": NUM},
             {"name": STR, "left": STR, "right": STR, "from": STR, "to": STR, "guessed": LIST}),
    "turn": ({"id": STR, "junction": STR, "from": STR, "to": STR, "kind": ("straight", "left", "right", "uturn"), "points": LIST}, {"crosses": LIST, "phase": int}),
    "junction": ({"id": STR, "x": NUM, "z": NUM, "control": ("signal", "stop", "yield", "none")}, {"stops": LIST, "phases": LIST, "guessed": LIST}),
    "spot": ({"id": STR, "x": NUM, "z": NUM, "bearingDeg": NUM, "kind": ("curb", "lot")}, {"guessed": LIST}),
    "node": ({"id": STR, "x": NUM, "z": NUM}, {"door": STR}),
    "edge": ({"id": STR, "a": STR, "b": STR, "kind": ("sidewalk", "path", "crossing", "steps", "ramp", "open"), "points": LIST, "width": NUM},
             {"junction": STR, "phase": int, "guessed": LIST}),
    "door": ({"id": STR, "building": STR, "x": NUM, "z": NUM, "bearingDeg": NUM, "width": NUM, "source": ("map", "model", "photo", "guess")},
             {"y": NUM, "service": True}),       # True: the field may only say true
}


def shape(kind, rows):
    must, may = SHAPES[kind]
    seen = {}
    for r in rows:
        for k, t in must.items():
            if k not in r:
                bad("%s without %s" % (kind, k), r.get("id"))
        for k, v in r.items():
            t = must.get(k) or may.get(k)
            if t is None:
                bad("%s with an unknown field" % kind, r["id"], k)
            elif t is True:
                if v is not True:
                    bad("%s %s may only be true" % (kind, k), r["id"], v)
            elif isinstance(t[0] if isinstance(t, tuple) else None, str):
                if v not in t:
                    bad("%s %s" % (kind, k), r["id"], v)
            elif not isinstance(v, t) or isinstance(v, bool):
                bad("%s %s has the wrong type" % (kind, k), r["id"], v)
        if "points" in r and (len(r["points"]) < 2 or any(len(p) != 2 or not all(math.isfinite(c) for c in p) for p in r["points"])):
            bad("%s points" % kind, r["id"])
        if r["id"] in seen:
            bad("%s id used twice" % kind, r["id"])
        seen[r["id"]] = r
    if [r["id"] for r in rows] != sorted(r["id"] for r in rows) and kind != "door":
        bad("%ss are not sorted by id" % kind)
    return seen


def typed(roads, walk, doors):
    """Lets the TypeScript compiler hold the real data against shared/types.ts."""
    out = osm.ROOT / ".tmp" / "nav" / "typed"
    out.mkdir(parents=True, exist_ok=True)
    text = ["import type { DoorLink, RoadGraph, WalkGraph } from '../../../shared/types.ts';"]
    for name, rows, t in [(k, roads[k], "RoadGraph['%s']" % k) for k in ("lanes", "turns", "junctions", "parking")] + \
                         [(k, walk[k], "WalkGraph['%s']" % k) for k in ("nodes", "edges")] + [("doors", doors, "DoorLink[]")]:
        text.append("export const %s: %s = [\n%s\n];" % (name, t, ",\n".join(json.dumps(x, ensure_ascii=False) for x in rows)))
    text.append("export const all: [RoadGraph, WalkGraph, DoorLink[]] = [{ version: 1, lanes, turns, junctions, parking }, { version: 1, nodes, edges }, doors];")
    (out / "data.ts").write_text("\n".join(text) + "\n", encoding="utf-8")
    (out / "tsconfig.json").write_text(json.dumps({"compilerOptions": {
        "strict": True, "noEmit": True, "allowImportingTsExtensions": True, "module": "esnext", "moduleResolution": "bundler", "target": "es2022", "skipLibCheck": True, "types": []},
        "files": ["data.ts"]}), encoding="utf-8")
    run = subprocess.run(["node", str(osm.ROOT / "node_modules/typescript/bin/tsc"), "-p", str(out)], capture_output=True, text=True, encoding="utf-8")
    if run.returncode:
        bad("shared/types.ts disagrees", (run.stdout or run.stderr)[:600])


# ---------- graph helpers ----------

def components(starts, step):
    seen, todo = set(starts), list(starts)
    while todo:
        for y in step[todo.pop()]:
            if y not in seen:
                seen.add(y)
                todo.append(y)
    return seen


def where_out(m, obs, p):
    """What lies past a lane that stops without a junction: the edge of the data, or a garage."""
    if min(abs(p[0] - m.edge[0]), abs(p[0] - m.edge[2]), abs(p[1] - m.edge[1]), abs(p[1] - m.edge[3])) < 9.0:
        return "outside"
    best = min(((min(geo.ring_dist(p, ring)[0] for poly in b["polys"] for ring in poly), b["id"]) for b in m.solid if geo.dist(p, (b["anchor"][0], b["anchor"][2])) < 150), default=(99, None))
    if best[0] < 9.0:
        return "garage %s" % best[1]
    return None


# ---------- checks ----------

def check_roads(m, obs, R):
    lanes = shape("lane", R["lanes"])
    turns = shape("turn", R["turns"])
    junctions = shape("junction", R["junctions"])
    shape("spot", R["parking"])
    way = lambda l: m.ways[int(l["way"][1:])]  # noqa: E731
    passages = [[m.nodes[n] for n in ids] for w, (ids, t) in sorted(m.ways.items()) if t.get("highway") and m.passage(w)]
    out_of, into = defaultdict(list), defaultdict(list)
    for t in R["turns"]:
        a, b = lanes.get(t["from"]), lanes.get(t["to"])
        if a is None or b is None or t["junction"] not in junctions:
            bad("turn points at nothing", t["id"])
            continue
        out_of[t["from"]].append(t)
        into[t["to"]].append(t)
        if geo.dist(t["points"][0], a["points"][-1]) > 0.06 or geo.dist(t["points"][-1], b["points"][0]) > 0.06:
            bad("turn does not join its lanes", t["id"])
        if a.get("to") != t["junction"] or b.get("from") != t["junction"]:
            bad("turn and lanes name different junctions", t["id"])
        h0 = geo.heading(a["points"], geo.length(a["points"]), 3.0)
        h1 = geo.heading(b["points"], 0.0, 3.0)
        ang = geo.angle_diff(geo.bearing(*h0), geo.bearing(*h1))
        if a["use"] == "car" and (t["kind"] == "left" and ang > 5 or t["kind"] == "right" and ang < -5 or t["kind"] == "straight" and abs(ang) > 60):
            bad("turn of the wrong kind", t["id"], t["kind"], round(ang))
    for l in R["lanes"]:
        nodes, tags = way(l)
        for s, o in (("left", "right"), ("right", "left")):
            if s in l and (l[s] not in lanes or lanes[l[s]].get(o) != l["id"]):
                bad("neighbour lanes disagree", l["id"], s)
            elif s in l:
                # right-hand side of the driver is (-dz, dx)
                mid = geo.length(l["points"]) / 2
                p, d = geo.at(l["points"], mid), geo.heading(l["points"], mid, 4.0)
                q = geo.nearest(lanes[l[s]]["points"], p)[2]
                side = -(q[0] - p[0]) * d[1] + (q[1] - p[1]) * d[0]
                if (side > 0) != (s == "right"):
                    bad("neighbour on the wrong side", l["id"], s)
        for s in ("from", "to"):
            if s in l and l[s] not in junctions:
                bad("lane names an unknown junction", l["id"], l[s])
        # nobody drives where cars are kept out
        if l["use"] == "car":
            if m.cars(int(l["way"][1:])):
                bad("lane on a way closed to cars", l["id"], m.cars(int(l["way"][1:])))
            for a in m.areas:
                if a["id"] in PASEOS and any(geo.in_poly(p, [a["polygon"]["outer"]]) for p in l["points"]):
                    bad("lane on the paseo", l["id"], a["id"])
        if tags.get("oneway") in ("yes", "true", "1"):
            line = [m.nodes[n] for n in nodes]
            mid = geo.length(l["points"]) / 2
            far, s, _ = geo.nearest(line, geo.at(l["points"], mid))
            u, v = geo.heading(line, s, 3.0), geo.heading(l["points"], mid, 3.0)
            if far < 9 and 1.0 < s < geo.length(line) - 1.0 and u[0] * v[0] + u[1] * v[1] < 0:
                bad("lane runs against a one-way street", l["id"])
        # through a building?
        # (one lane can join several ways of the map, so every covered stretch is held against the mapped passages)
        inside = sum(b - a for a, b, _ in obs.spans(l["points"])
                     if not all(any(geo.nearest(q, geo.at(l["points"], a + (b - a) * f))[0] < 3.5 for q in passages) for f in (0.1, 0.5, 0.9)))
        if inside > (0.6 if tags.get("highway") == "service" else 0.1):
            bad("lane runs through a building", l["id"], "%.1f m" % inside)
        # dead ends
        if l["use"] == "car":
            for s, step, p in (("to", out_of, l["points"][-1]), ("from", into, l["points"][0])):
                if s in l and not step[l["id"]]:
                    bad("dead end", l["id"], s, l[s])
                elif s not in l and where_out(m, obs, p) is None:
                    bad("lane stops in the middle of nowhere", l["id"], "%.0f %.0f" % tuple(p))
        else:
            for s, step in (("to", out_of), ("from", into)):
                if s in l and not step[l["id"]]:
                    note("bike lane ends or starts at a junction with nothing to join", l["id"], l.get("name"), l[s])
    # a barrier no car passes, on a lane?
    grid = geo.Grid(10.0)
    cars = [l for l in R["lanes"] if l["use"] == "car"]
    for i, l in enumerate(cars):
        for a, b in zip(l["points"], l["points"][1:]):
            grid.add(i, geo.bounds([a, b]))
    for n in m.ntags:
        if m.blocks_cars(n):
            p = m.nodes[n]
            for i in grid.near((p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1)):
                l = cars[i]
                d, s, _ = geo.nearest(l["points"], p)
                if d < l["width"] / 2 and n in way(l)[0] and 1.0 < s < geo.length(l["points"]) - 1.0:
                    bad("lane drives through a barrier", l["id"], n)
    # from every street to every other, going out of the area and back in where a road does
    nxt, prv = defaultdict(set), defaultdict(set)
    for l in cars:
        a, b = l["id"], l["id"]
        for t in out_of[a]:
            nxt[a].add(t["to"])
            prv[t["to"]].add(a)
        for s, p in (("to", l["points"][-1]), ("from", l["points"][0])):
            if s not in l:
                v = where_out(m, obs, p) or "nowhere"
                x, y = (a, v) if s == "to" else (v, b)
                nxt[x].add(y)
                prv[y].add(x)
    for g in sorted(k for k in set(nxt) | set(prv) if k.startswith("garage")):
        # the way out (or in) is under cover or not on the map: assume it is there
        if not nxt[g] or not prv[g]:
            note("garage with only a way %s on the map" % ("in" if not nxt[g] else "out"), g[7:])
        nxt[g].add("outside")
        prv["outside"].add(g)
        nxt["outside"].add(g)
        prv[g].add("outside")
    # a yard whose only link to the world is the wall it stands against
    both = defaultdict(set)
    for t in R["turns"]:
        both[t["from"]].add(t["to"])
        both[t["to"]].add(t["from"])
    left = {l["id"] for l in cars}
    while left:
        group = components([min(left)], both)
        left -= group
        if not any("outside" in nxt[i] | prv[i] for i in group):
            bad("lanes with no way to any street", min(group), len(group))
    ids = {l["id"] for l in cars}
    good = components(["outside"], nxt) & components(["outside"], prv)
    if ids - good:
        bad("lanes cut off from the rest", len(ids - good), sorted(ids - good)[:6])
    # signals
    for j in R["junctions"]:
        mine = [t for t in R["turns"] if t["junction"] == j["id"]]
        for s in j.get("stops", []):
            if s not in lanes or lanes[s].get("to") != j["id"]:
                bad("stop names a lane that does not arrive here", j["id"], s)
        if j["control"] != "signal":
            if "phases" in j or any("phase" in t for t in mine):
                bad("phases without a signal", j["id"])
            continue
        if not j.get("phases"):
            bad("signal without phases", j["id"])
            continue
        for t in mine:
            if "phase" not in t and t["from"] not in j.get("stops", []):
                if lanes[t["from"]]["use"] == "bike":
                    note("bike path across a signal without a phase", t["id"])
                else:
                    bad("turn without a phase", t["id"])
            if t.get("phase", 0) >= len(j["phases"]):
                bad("turn in a phase that does not exist", t["id"])
        for i, t in enumerate(mine):
            for u in mine[i + 1:]:
                if t.get("phase") is None or t.get("phase") != u.get("phase") or t["from"] == u["from"] or not {t["kind"], u["kind"]} <= {"straight"}:
                    continue
                if lanes[t["from"]]["use"] == "bike" and lanes[u["from"]]["use"] == "bike":
                    continue
                if geo.crossings(t["points"], u["points"]):
                    bad("two streets have green at once", j["id"], t["id"], u["id"])
    # the leftmost lane turns left
    for j in R["junctions"]:
        for l in cars:
            if l.get("to") != j["id"] or "right" not in l or lanes[l["right"]]["use"] != "car":
                continue
            order = {"uturn": 0, "left": 0, "straight": 1, "right": 2}
            mine = [order[t["kind"]] for t in out_of[l["id"]]]
            other = [order[t["kind"]] for t in out_of[l["right"]]]
            if mine and other and max(mine) > max(other):
                bad("a lane turns right across the lane on its right", l["id"])
            if mine and other and min(other) < min(mine):
                bad("a lane turns left across the lane on its left", l["right"])
    return lanes, turns, junctions


def check_parking(m, obs, R, W, lanes):
    grid = geo.Grid(10.0)
    spots = R["parking"]
    for i, s in enumerate(spots):
        grid.add(i, (s["x"], s["z"], s["x"], s["z"]))
        if obs.at((s["x"], s["z"])):
            bad("parking in a building", s["id"])
    for i, s in enumerate(spots):
        for k in grid.near(geo.grow((s["x"], s["z"], s["x"], s["z"]), 3.0)):
            if k > i and geo.dist((s["x"], s["z"]), (spots[k]["x"], spots[k]["z"])) < 2.2:
                bad("two parked cars in one place", s["id"], spots[k]["id"])
    ways = geo.Grid(20.0)
    rows = list(lanes.values())
    for i, l in enumerate(rows):
        for a, b in zip(l["points"], l["points"][1:]):
            ways.add(i, geo.bounds([a, b]))
    for s in spots:
        if s["kind"] == "curb":
            for i in ways.near(geo.grow((s["x"], s["z"], s["x"], s["z"]), 3.0)):
                if geo.nearest(rows[i]["points"], (s["x"], s["z"]))[0] < rows[i]["width"] / 2 + 0.6:
                    bad("parked car on a lane", s["id"], rows[i]["id"])
    foot = [e for e in W["edges"] if e["kind"] in ("sidewalk", "crossing") and "points" not in e.get("guessed", [])]
    near = geo.Grid(20.0)
    for i, e in enumerate(foot):
        near.add(i, geo.bounds(e["points"]))
    for s in spots:
        for i in near.near((s["x"], s["z"], s["x"], s["z"])):
            if geo.nearest(foot[i]["points"], (s["x"], s["z"]))[0] < 0.8:
                bad("parked car on a sidewalk or crosswalk", s["id"], foot[i]["id"])


def check_walk(m, obs, W, D, junctions):
    nodes, edges = shape("node", W["nodes"]), shape("edge", W["edges"])
    doors = shape("door", D)
    import doors as door_rules
    over = {"door.%s" % a["id"]: set(w.get("over") or []) | {b["building"]} for a, b, w in door_rules.walks(m, D)}     # overrides.json: pieces on bridges
    step = defaultdict(set)
    degree = defaultdict(list)
    for e in W["edges"]:
        if e["a"] not in nodes or e["b"] not in nodes:
            bad("edge without its nodes", e["id"])
            continue
        step[e["a"]].add(e["b"])
        step[e["b"]].add(e["a"])
        degree[e["a"]].append(e)
        degree[e["b"]].append(e)
        for k, p in (("a", e["points"][0]), ("b", e["points"][-1])):
            if geo.dist(p, (nodes[e[k]]["x"], nodes[e[k]]["z"])) > 0.06:
                bad("edge does not start at its node", e["id"], k)
        if "junction" in e:
            j = junctions.get(e["junction"])
            if j is None:
                bad("crossing names an unknown junction", e["id"], e["junction"])
            elif ("phase" in e) and (j["control"] != "signal" or e["phase"] >= len(j["phases"])):
                bad("crossing in a phase that does not exist", e["id"])
            elif j["control"] == "signal" and e["kind"] == "crossing" and "phase" not in e:
                note("crosswalk at a signal without a walk phase", e["id"], e["junction"])
        way = e["id"].split(".")[0]
        own = {e["id"].split(".")[1].split(":")[0]} | over.get(e["id"], set()) if way == "door" else set()
        if way[0] == "w" and way[1:].isdigit() and int(way[1:]) in m.ways and (m.passage(int(way[1:])) or m.underground(int(way[1:]))):
            continue
        inside = obs.inside_length(e["points"], own)
        if inside > 0.6:
            bad("walkway runs through a building", e["id"], "%.1f m" % inside)
        if own and doors.get(e["id"].split(".")[1], {}).get("source") != "model" and obs.inside_length(e["points"]) > 0.6:
            bad("way to a door runs through its own building", e["id"])
    if W["nodes"]:
        got = components([W["nodes"][0]["id"]], step)
        if len(got) != len(nodes):
            bad("walkways fall apart", len(got), "of", len(nodes), "nodes connected")
    real = defaultdict(int)
    for w, (ids, t) in m.ways.items():
        if t.get("highway"):
            for i, n in enumerate(ids):
                real["n%d" % n] += 1 if i in (0, len(ids) - 1) else 2
    for n, es in degree.items():
        if len(es) == 1 and "door" not in nodes[n]:
            p = (nodes[n]["x"], nodes[n]["z"])
            if real.get(n) == 1 or min(abs(p[0] - m.edge[0]), abs(p[0] - m.edge[2]), abs(p[1] - m.edge[1]), abs(p[1] - m.edge[3])) < 0.1:
                continue        # it ends there on the map too, or goes on outside
            note("walkway ends where the map goes on", n, "%.0f %.0f" % p, es[0]["id"])
    # doors
    at = {n["door"]: n for n in W["nodes"] if "door" in n}
    for d in D:
        n = at.get(d["id"])
        if d.get("service"):
            if n is not None:
                bad("service door on the walkways", d["id"])        # listed, but no route starts or ends there
        elif n is None:
            bad("door not on the walkways", d["id"])
        elif geo.dist((n["x"], n["z"]), (d["x"], d["z"])) > 0.12:
            bad("door and its node lie apart", d["id"], "%.2f m" % geo.dist((n["x"], n["z"]), (d["x"], d["z"])))
        b = next((b for b in m.buildings if b["id"] == d["building"]), None)
        if b is None or d["id"].split(":")[0] != d["building"]:
            bad("door of an unknown building", d["id"])
            continue
        if d["source"] == "model":
            continue        # a model knows its porches better than the outline does
        p, h = (d["x"], d["z"]), geo.from_bearing(d["bearingDeg"])
        far = min(geo.ring_dist(p, ring)[0] for poly in b["polys"] for ring in poly)
        if far > 0.1:
            bad("door off the outline", d["id"], "%.2f m" % far)
        inside = lambda t: any(geo.in_poly((p[0] + h[0] * t, p[1] + h[1] * t), poly) for poly in b["polys"])  # noqa: E731
        if inside(0.3) or not inside(-0.3):
            bad("door does not face out", d["id"])
    for d in at:
        if d not in doors:
            bad("node of a door that is not in doors.json", d)
    have = {d["building"] for d in D}
    for b in m.buildings:
        if b["campus"] and b["id"] not in have:
            if b["open"]:
                note("campus roof without walls, so without a door", b["id"], b["name"] or b["kind"])
            else:
                bad("campus building without a door", b["id"], b["name"])
    return nodes, edges


def check_clear(m, W):
    """No walking line runs into a lamp, a rack, a meter, a bench, a bin or a trunk."""
    import around
    import types
    edges = {e["id"]: e for e in W["edges"]}
    grid = geo.Grid(15.0)
    for k, e in edges.items():
        grid.add(k, geo.bounds(e["points"]))
    least = 99.0
    for x, z, r, what in around.things(types.SimpleNamespace(edges=edges, index=lambda: grid)):
        for k in sorted(grid.near(geo.grow((x, z, x, z), 1.6))):
            way = k.split(".")[0]
            if edges[k]["kind"] == "steps" or way[0] == "w" and way[1:].isdigit() and int(way[1:]) in m.ways and m.underground(int(way[1:])):
                continue
            d = geo.nearest(edges[k]["points"], (x, z))[0] - r
            least = min(least, d)
            if d < 0.33:
                bad("walking line runs into something solid", k, what, "%.2f m" % d)
            elif d < 0.57:
                note("walking line is tight beside something solid", k, what, "%.2f m" % d)
    return least


def check_widths(m, R):
    """Lanes and parked cars side by side against the strip the ground is painted with."""
    lanes = defaultdict(list)
    for l in R["lanes"]:
        lanes[l["way"]].append(l)
    curb = defaultdict(list)
    for s in R["parking"]:
        if s["kind"] == "curb":
            curb[s["id"].split(".")[0]].append((s["x"], s["z"]))
    n = 0
    for w in sorted(lanes):
        p = m.paths.get(w)
        if p is None or not p.get("width") or m.ways[int(w[1:])][1].get("highway") not in osm.STREETS:
            continue
        line = [m.nodes[k] for k in m.ways[int(w[1:])][0]]
        mid = max(lanes[w], key=lambda l: geo.length(l["points"]))
        c = geo.at(mid["points"], geo.length(mid["points"]) / 2)
        _, s, q = geo.nearest(line, c)
        d = geo.heading(line, s, 4.0)
        lo = hi = None
        for l in lanes[w]:
            dist, sl, v = geo.nearest(l["points"], q)
            if not 0.5 < sl < geo.length(l["points"]) - 0.5:
                continue
            off = -(v[0] - q[0]) * d[1] + (v[1] - q[1]) * d[0]
            if abs(off) < 25 and dist < abs(off) + 1.0:
                lo = min(off - l["width"] / 2, lo if lo is not None else 99)
                hi = max(off + l["width"] / 2, hi if hi is not None else -99)
        if lo is None:
            continue
        lo0, hi0 = lo, hi
        for x in curb.get(w, []):
            off = -(x[0] - q[0]) * d[1] + (x[1] - q[1]) * d[0]
            along = (x[0] - q[0]) * d[0] + (x[1] - q[1]) * d[1]
            if abs(along) < 25 and abs(off) < 15:
                lo, hi = min(lo, off - 1.2), max(hi, off + 1.2)
        n += 1
        half = p["width"] / 2
        if hi0 - lo0 > p["width"] + 0.6:
            bad("lanes wider than the road", w, p.get("name"), "%.1f of %.1f m" % (hi0 - lo0, p["width"]))
        elif max(-lo0, hi0) > half + 0.3:
            note("lanes reach past the painted road (it is drawn off centre)", w, p.get("name"), "%.1f m" % (max(-lo0, hi0) - half))
        if max(-lo, hi) > half + 0.6:
            note("parked cars stand past the painted road", w, p.get("name"), "%.1f m" % (max(-lo, hi) - half))
        elif hi - lo < p["width"] * 0.6:
            note("much narrower than the painted road", w, p.get("name"), "%.1f of %.1f m" % (hi - lo, p["width"]))
    return n


def check_sidewalks(m, W):
    """Both sides of every street have a sidewalk, unless the map says there is none."""
    grid = geo.Grid(15.0)
    lines = [e["points"] for e in W["edges"] if e["kind"] in ("sidewalk", "path", "open")]
    for i, q in enumerate(lines):
        for a, b in zip(q, q[1:]):
            grid.add(i, geo.bounds([a, b]))
    for w in sorted(m.ways):
        t = m.ways[w][1]
        if t.get("highway") not in osm.STREETS or t["highway"].endswith("_link") or m.cars(w):
            continue
        for side, name in ((-1, "left"), (1, "right")):
            tag = t.get("sidewalk:" + name) or t.get("sidewalk:both") or t.get("sidewalk")
            if tag in ("no", "none") or tag in ("left", "right") and tag != name:
                continue
            for part, _, _ in osm.clip(m.line(w), m.box):
                miss, L = 0.0, geo.length(part)
                s = 6.0
                while s < L - 6.0:
                    p, d = geo.at(part, s), geo.heading(part, s, 4.0)
                    ray = [(p[0] - d[1] * side * k, p[1] + d[0] * side * k) for k in (3.0, 16.0)]
                    miss = 0.0 if any(geo.crossings(ray, lines[i]) for i in grid.near(geo.bounds(ray))) else miss + 4.0
                    if miss == 24.0:
                        note("no sidewalk for over 20 m", "w%d" % w, t.get("name"), name, "at %.0f %.0f" % p)
                    s += 4.0


def main():
    read = lambda f: json.loads((NAV / f).read_text(encoding="utf-8"))  # noqa: E731
    R, W, D = read("roads.json"), read("walk.json"), read("doors.json")
    m = osm.Map()
    obs = geo.Obstacles(m.solid)
    lanes, turns, junctions = check_roads(m, obs, R)
    check_parking(m, obs, R, W, lanes)
    _, edges = check_walk(m, obs, W, D, junctions)
    for t in R["turns"]:
        for c in t.get("crosses", []):
            if edges.get(c, {}).get("kind") != "crossing":
                bad("turn crosses an unknown crosswalk", t["id"], c)
            elif t["kind"] == "straight" and "phase" in t and edges[c].get("phase") == t["phase"] and edges[c].get("junction") == t["junction"] and lanes[t["from"]]["use"] == "car":
                bad("people walk while cars drive straight at them", t["id"], c)
    clear = check_clear(m, W)
    n = check_widths(m, R)
    check_sidewalks(m, W)
    typed(R, W, D)
    for p in problems:
        print("PROBLEM", p)
    for k in sorted(notes):
        rows = notes[k]
        print("NOTE %s (%d)" % (k, len(rows)))
        for x in rows if "--all" in sys.argv else rows[:4]:
            print("    ", x)
    guess = lambda rows, *skip: sum(1 for r in rows if set(r.get("guessed", [])) - set(skip))  # noqa: E731
    print("%d lanes (%d bike), %d turns, %d junctions (%d signals), %d parking places, %d walkway pieces, %d doors; widths held against %d streets" % (
        len(lanes), sum(l["use"] == "bike" for l in R["lanes"]), len(turns), len(junctions), sum(j["control"] == "signal" for j in R["junctions"]), len(R["parking"]), len(edges), len(D), n))
    total = max(1, len(lanes))
    print("guessed: lane count %d%%, speed %d%%, width %d%% of lanes; control %d%% of junctions; %d%% of parking; %d%% of walkway pieces; %d doors" % (
        100 * sum("lanes" in l.get("guessed", []) for l in R["lanes"]) // total, 100 * sum("speed" in l.get("guessed", []) for l in R["lanes"]) // total, 100 * sum("width" in l.get("guessed", []) for l in R["lanes"]) // total,
        100 * guess(R["junctions"], "phases") // max(1, len(junctions)), 100 * guess(R["parking"]) // max(1, len(R["parking"])), 100 * guess(W["edges"], "width") // max(1, len(edges)), sum(d["source"] == "guess" for d in D)))
    print("walking lines keep at least %.2f m from the side of lamps, racks, meters, benches, bins and trunks" % clear)
    print("%d problems" % len(problems) if problems else "OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
