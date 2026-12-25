"""Builds public/data/nav/roads.json, walk.json and doors.json from the saved map data.

    python tools/nav/build.py            # offline, a few seconds, same input -> same bytes
    python tools/nav/check.py            # then prove it

See README.md beside this file.
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402
import around  # noqa: E402
import osm  # noqa: E402
import control  # noqa: E402
import doors  # noqa: E402
import parking  # noqa: E402
import roads  # noqa: E402
import tracks  # noqa: E402
import walk  # noqa: E402
from coords import r  # noqa: E402

OUT = osm.ROOT / "public" / "data" / "nav"


def xz(p):
    return [r(p[0], 2), r(p[1], 2)]


def line(pts):
    out = []
    for p in pts:
        q = xz(p)
        if not out or q != out[-1]:
            out.append(q)
    return out if len(out) > 1 else out + out


def compact(d):
    return {k: v for k, v in d.items() if v is not None and v != []}


def roads_json(R, spots):
    lanes = [compact({
        "id": v["id"], "way": v["way"], "kind": v["kind"], "name": v["name"], "use": v["use"], "points": line(v["points"]), "width": r(v["width"], 2),
        "speed": r(v["speed"], 2), "left": v.get("left"), "right": v.get("right"), "from": v.get("from"), "to": v.get("to"), "guessed": v["guessed"],
    }) for v in R.lanes.values()]
    turns = [compact({
        "id": t["id"], "junction": t["junction"], "from": t["from"], "to": t["to"], "kind": t["kind"], "points": line(t["points"]),
        "crosses": sorted(t.get("crosses", [])), "phase": t.get("phase"),
    }) for t in R.turns.values()]
    used = {t["junction"] for t in turns}
    junctions = [compact({
        "id": j["id"], "x": r(j["x"], 2), "z": r(j["z"], 2), "control": j["control"], "stops": [s for s in j["stops"] if s in R.lanes],
        "phases": j.get("phases"), "guessed": j["guessed"],
    }) for j in R.junctions.values() if j["id"] in used]
    spots = [compact({
        "id": s["id"], "x": r(s["p"][0], 2), "z": r(s["p"][1], 2), "bearingDeg": r(geo.bearing(*s["d"]), 1) % 360, "kind": s["kind"], "guessed": s["guessed"],
    }) for s in spots]
    by_id = lambda rows: sorted(rows, key=lambda x: x["id"])  # noqa: E731
    return {"version": 1, "lanes": by_id(lanes), "turns": by_id(turns), "junctions": by_id(junctions), "parking": by_id(spots)}


def walk_json(W, junctions):
    nodes = [compact({"id": walk.key_str(n), "x": r(W.xz[n][0], 2), "z": r(W.xz[n][1], 2), "door": W.door_at.get(n)}) for n in W.at_node if W.at_node[n]]
    edges = [compact({
        "id": e["id"], "a": walk.key_str(e["a"]), "b": walk.key_str(e["b"]), "kind": e["kind"], "points": line(e["points"]), "width": r(e["width"], 2),
        "junction": e["junction"] if e["junction"] in junctions else None, "phase": e["phase"], "guessed": sorted(set(e["guessed"])),
    }) for e in W.edges.values()]
    by_id = lambda rows: sorted(rows, key=lambda x: x["id"])  # noqa: E731
    return {"version": 1, "nodes": by_id(nodes), "edges": by_id(edges)}


def doors_json(rows, W):
    """Every door that is tied to a walkway, and the service doors, which on purpose are not. `y` where the source knows the floor height."""
    on_walk = lambda d: W.door_at.get(d.get("p_node")) == d["id"] and W.at_node[d["p_node"]]  # noqa: E731
    return [compact({"id": d["id"], "building": d["building"], "x": r(d["p"][0], 2), "z": r(d["p"][1], 2), "y": None if d.get("y") is None else r(d["y"], 2),
                     "bearingDeg": r(d["bearing"], 1) % 360, "width": r(d["width"], 2), "source": d["source"], "service": True if d.get("service") else None})
            for d in rows if d.get("service") or on_walk(d)]


def write(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    (OUT / name).write_text(text + "\n", encoding="utf-8", newline="\n")


def main():
    m = osm.Map()
    obs = geo.Obstacles(m.solid)
    R = roads.Roads(m, obs)
    control.assign(R)
    tracks.build(R)
    W = walk.Walk(m, obs, R)
    W.join()
    found = doors.collect(m, W, R, W.notes)
    pieces = doors.walks(m, found, W.notes)                            # bridges and galleries: those doors get no made-up stair
    led = {a["id"] for a, _, _ in pieces}
    W.connect_doors([d for d in found if not d.get("service") and d["id"] not in led])       # a service door is listed, but no route starts or ends there
    W.connect_doors(doors.tie(W, pieces))
    W.finish(around.Around(W).run)
    walk_lines = [m.line(w) for w in sorted(m.ways) if m.ways[w][1].get("highway") in ("footway", "path", "pedestrian", "steps") and m.ways[w][1].get("area") != "yes"] + W.bent_lines
    spots = parking.curb(R, walk_lines) + parking.lots(R, walk_lines)
    data = roads_json(R, spots)
    write("roads.json", data)
    feet, ways_in = walk_json(W, {j["id"] for j in data["junctions"]}), doors_json(found, W)
    write("walk.json", feet)
    write("doors.json", ways_in)
    if "--notes" in sys.argv:
        for notes in (R.notes, W.notes):
            for k in sorted(notes):
                print("## %s: %d" % (k, len(notes[k])))
                for x in notes[k]:
                    print("   ", *x)
    print("lanes %s  turns %s  junctions %s  parking %s" % (
        dict(Counter(x["use"] for x in data["lanes"])), dict(Counter(x["kind"] for x in data["turns"])),
        dict(Counter(x["control"] for x in data["junctions"])), dict(Counter(x["kind"] for x in data["parking"]))))
    print("walking lines: %d nodes moved and %d pieces bent around things, %d places too tight" % (*W.bent, len(W.notes["too tight to walk around"])))
    print("walk nodes %d  edges %s  doors %s in %d buildings" % (
        len(feet["nodes"]), dict(Counter(x["kind"] for x in feet["edges"])), dict(Counter(x["source"] for x in ways_in)), len({x["building"] for x in ways_in})))


if __name__ == "__main__":
    main()
