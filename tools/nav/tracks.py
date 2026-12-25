"""Bike lanes that the map draws as lines of their own, beside the street: the tracks on 3rd, 4th, 10th, 11th,
San Fernando and San Salvador. They join the same graph as lanes with use "bike".

Stretches between junctions become lanes. The parts tagged as crossings, inside a junction, become turns of that
junction with its signal phase. Where a track ends, a turn carries riders on to the bike lane or access lane ahead,
if there is one within a few steps. Shared paths on campus are walkways, not tracks (walk.json).
"""
import re
from collections import defaultdict

import geo
from osm import clip

WIDTH, SPEED = 1.8, 6.0
ZONE = 24.0          # a crossing this close to a junction belongs to it
ACROSS = 90.0        # longest way through a junction
AHEAD = 11.0         # reach from the end of a track to the lane that takes over


def is_track(tags):
    return tags.get("highway") == "cycleway" and tags.get("foot") not in ("designated", "yes")


def feet(text):
    m = re.match(r"^(\d+)'\s*(\d+)?\"?$", text or "")
    return (int(m.group(1)) + int(m.group(2) or 0) / 12) * 0.3048 if m else None


def beside(R):
    """Lines that lie between the car lanes and the curb: [(points, half width, may park beyond it)]."""
    out = []
    for w in sorted(R.m.ways):
        nodes, t = R.m.ways[w]
        if is_track(t) and t.get("cycleway") not in ("crossing", "island"):
            # a track named after the street is a painted lane of it, with parked cars beyond; the others run at the curb
            out.append((R.m.line(w), 1.0, "name" in t))
        elif t.get("highway") == "service" and t.get("side_road") == "yes":
            out.append((R.m.line(w), 1.5, t.get("parking:lane") == "right" or t.get("parking:right") == "lane"))
    return out


def build(R):
    m = R.m
    pieces = []          # {nodes: [(key, p)], way, across}
    for w in sorted(m.ways):
        nodes, tags = m.ways[w]
        if not is_track(tags) or m.underground(w):
            continue
        known = {m.nodes[n]: n for n in nodes}
        for part, _, _ in clip([m.nodes[n] for n in nodes], m.edge):
            run = [(known.get(p, "%d.t%d" % (w, i)), p) for i, p in enumerate(part)]
            across = tags.get("cycleway") in ("crossing", "island")
            pieces.append({"run": run, "way": w, "across": across, "tags": tags})
            if tags.get("oneway") == "no":
                pieces.append({"run": run[::-1], "way": w, "across": across, "tags": tags})
    # split where another track starts or ends
    ends = {k for p in pieces for k in (p["run"][0][0], p["run"][-1][0])}
    parts = []
    for p in pieces:
        start = 0
        for i in range(1, len(p["run"])):
            if p["run"][i][0] in ends or i == len(p["run"]) - 1:
                parts.append(dict(p, run=p["run"][start:i + 1]))
                start = i
    zones = [j for _, j in sorted(R.junctions.items()) if j["control"] != "none" and any(x["chain"].street for x in j["legs"])]

    def junction_near(p, reach=ZONE):
        best = min(zones, key=lambda j: (geo.dist((j["x"], j["z"]), p) - (12.0 if len(j["legs"]) > 2 else 0.0), j["id"]), default=None)
        return best if best is not None and geo.dist((best["x"], best["z"]), p) <= reach else None

    for p in parts:
        pts = [q for _, q in p["run"]]
        p["zone"] = junction_near(geo.at(pts, geo.length(pts) / 2)) if p["across"] else None
        p["across"] = p["zone"] is not None
    # short leftovers between two crossings are part of the way across
    first, last = defaultdict(list), defaultdict(list)
    for p in parts:
        first[p["run"][0][0]].append(p)
        last[p["run"][-1][0]].append(p)
    for p in parts:
        if not p["across"] and geo.length([q for _, q in p["run"]]) < 9.0 and any(x["across"] for x in first[p["run"][-1][0]]) and any(x["across"] for x in last[p["run"][0][0]]):
            p["across"] = True
    # join what simply goes on
    lanes = [p for p in parts if not p["across"]]
    for k in sorted(set(first) & set(last), key=str):
        a, b = last[k], first[k]
        if len(a) == 1 and len(b) == 1 and a[0] is not b[0] and not a[0]["across"] and not b[0]["across"]:
            a, b = a[0], b[0]
            a["run"] = a["run"] + b["run"][1:]
            lanes = [x for x in lanes if x is not b]
            last[b["run"][-1][0]] = [a if x is b else x for x in last[b["run"][-1][0]]]
            first[k] = last[k] = []
    made = []
    for p in lanes:
        a, b = p["run"][0][0], p["run"][-1][0]
        pts = geo.clean([q for _, q in p["run"]], 0.02)
        L = geo.length(pts)
        fork_a, fork_b = bool(last[a]), bool(first[b])
        ta, tb = (min(1.0, L * 0.3) if fork_a else 0.0), (min(1.0, L * 0.3) if fork_b else 0.0)
        width = feet(p["tags"].get("width"))
        lid = "w%d.%sc" % (p["way"], a)
        if lid in R.lanes:
            lid += "2"
        R.lanes[lid] = {
            "id": lid, "way": "w%d" % p["way"], "kind": "cycleway", "name": p["tags"].get("street:name") or p["tags"].get("name"), "use": "bike",
            "points": geo.simplify(geo.cut(pts, ta, L - tb), 0.03), "width": max(1.2, min(2.4, width)) if width else WIDTH, "speed": SPEED,
            "guessed": ["speed"] + ([] if width else ["width"]), "chain": None, "dir": 1,
        }
        made.append((lid, a, b, pts))
    starts = defaultdict(list)
    for lid, a, b, _ in made:
        starts[a].append(lid)

    def zone_id(p, fallback):
        j = junction_near(p)
        if j is not None:
            return j["id"]
        jid = "n%s" % fallback
        if jid not in R.junctions:
            R.junctions[jid] = {"id": jid, "x": p[0], "z": p[1], "control": "none", "stops": [], "legs": [], "nodes": [], "real": False, "guessed": []}
        return jid

    mine = {x[0] for x in made}

    def lane_near(p, h, start, jid=None):
        """The painted bike lane or access lane that starts (or ends) by p and runs the way h points."""
        if not (m.edge[0] + 1 < p[0] < m.edge[2] - 1 and m.edge[1] + 1 < p[1] < m.edge[3] - 1):
            return None
        best = None
        for oid, o in sorted(R.lanes.items()):
            if oid in mine or o["use"] != "bike" and not side_road(R, o):
                continue
            q = o["points"][0 if start else -1]
            v = (q[0] - p[0], q[1] - p[1]) if start else (p[0] - q[0], p[1] - q[1])
            d = geo.dist(p, q)
            ho = geo.heading(o["points"], 0.0 if start else geo.length(o["points"]), 3.0)
            here = jid is not None and o.get("from" if start else "to") == jid and h[0] * v[0] + h[1] * v[1] > 0.85 * d
            if d < (ZONE if here else AHEAD) and h[0] * ho[0] + h[1] * ho[1] > (0.35 if here else 0.6) and h[0] * v[0] + h[1] * v[1] > -2.0 and (best is None or d < best[0] - 1e-9):
                best = (d, oid)
        return best[1] if best else None

    def join(a, b, pts, jid):
        tid = "%s>%s" % (a, b)
        if tid in R.turns or a == b:
            return
        la, lb = R.lanes[a], R.lanes[b]
        jid = la.get("to") or lb.get("from") or jid
        pts = geo.clean([la["points"][-1]] + pts + [lb["points"][0]], 0.05)
        if len(pts) < 2:
            pts = [la["points"][-1], lb["points"][0]]
        L = geo.length(la["points"])
        h = geo.bearing(*geo.heading(la["points"], L, 3.0))
        turn = geo.angle_diff(h, geo.bearing(*geo.heading(lb["points"], 0.0, 3.0)))
        if abs(turn) > 150:
            return
        kind = "straight" if abs(turn) <= 40 else "right" if turn > 0 else "left"
        R.turns[tid] = {"id": tid, "junction": jid, "from": a, "to": b, "kind": kind, "points": pts, "leg": None, "exit": None}
        la.setdefault("to", jid)
        lb.setdefault("from", jid)
        if R.junctions[jid]["control"] != "signal":
            return
        # riders go with the cars that leave in the same direction
        best = None
        for t in R.turns.values():
            if t["junction"] != jid or t.get("phase") is None or t["kind"] != "straight" or R.lanes[t["from"]]["use"] != "car":
                continue
            o = R.lanes[t["from"]]["points"]
            off = abs(geo.angle_diff(h, geo.bearing(*geo.heading(o, geo.length(o), 3.0))))
            off = min(off, 180 - off)
            if off < 40 and (best is None or (round(off), t["phase"]) < best):
                best = (round(off), t["phase"])
        if best:
            R.turns[tid]["phase"] = best[1]

    sources = [(lid, b, pts[-1], geo.heading(pts, geo.length(pts), 3.0)) for lid, a, b, pts in made]
    for p in parts:
        k, q = p["run"][0]
        if p["across"] and not last[k]:
            o = lane_near(q, geo.heading([x for _, x in p["run"]], 0.0, 3.0), False, (p["zone"] or {}).get("id"))
            if o:
                sources.append((o, k, q, geo.heading(R.lanes[o]["points"], geo.length(R.lanes[o]["points"]), 3.0)))
    for lid, b, end, h in sources:
        # every way on from the end of this lane: through the junction, or straight into the next track
        todo, seen = [(b, [end], 0.0, None, h)], {b}
        while todo:
            k, path, d, zone, h = todo.pop(0)
            jid = zone["id"] if zone else None
            for other in starts[k]:
                join(lid, other, path, jid or zone_id(end, b))
            if not starts[k] and not first[k]:
                o = lane_near(path[-1], h, True, jid)
                if o:
                    join(lid, o, path[:-1] if len(path) > 2 else path, jid or zone_id(end, b))
            for p in first[k]:
                if not p["across"]:
                    continue
                q = [x for _, x in p["run"]]
                e = p["run"][-1][0]
                if e in seen or d + geo.length(q) > ACROSS:
                    continue
                seen.add(e)
                todo.append((e, path + q[1:], d + geo.length(q), zone or p["zone"], geo.heading(q, geo.length(q), 12.0)))
    fed = {t["to"] for t in R.turns.values()}
    for lid, a, b, pts in made:
        if lid not in fed:
            o = lane_near(pts[0], geo.heading(pts, 0.0, 3.0), False)
            if o:
                join(o, lid, [], zone_id(pts[0], a))
    # painted lanes and tracks that face each other across a junction the map draws no line through
    bikes = [v for _, v in sorted(R.lanes.items()) if v["use"] == "bike"]
    gone = {t["from"] for t in R.turns.values()}
    for a in bikes:
        if a["id"] in gone or "to" not in a:
            continue
        p, h = a["points"][-1], geo.heading(a["points"], geo.length(a["points"]), 3.0)
        best = None
        for b in bikes:
            q, hb = b["points"][0], geo.heading(b["points"], 0.0, 3.0)
            d = geo.dist(p, q)
            if b.get("from") == a["to"] and 0.5 < d < 50 and h[0] * hb[0] + h[1] * hb[1] > 0.8 and h[0] * (q[0] - p[0]) + h[1] * (q[1] - p[1]) > 0.85 * d and (best is None or d < best[0]):
                best = (d, b["id"])
        if best:
            join(a["id"], best[1], [], a["to"])


def side_road(R, lane):
    return R.m.ways[int(lane["way"][1:])][1].get("side_road") == "yes"
