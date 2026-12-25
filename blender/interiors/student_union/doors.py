"""The outside doors, the outer shell and the terraces, taken from what the exterior model publishes (dims.json)."""
import json
import math
import os

from . import facts as F

DIMS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "landmarks", "student_union", "dims.json")
with open(DIMS, encoding="utf-8") as f:
    X = json.load(f)

# "<building id>:<n>": the numbers belong to the Nav track, which hands them out once and keeps them (tools/nav/door-ids.json).
with open(os.path.join(os.path.dirname(DIMS), "..", "..", "..", "tools", "nav", "door-ids.json"), encoding="utf-8") as f:
    NUMBER = {r["name"].replace("SU_Door_", ""): r["n"] for r in json.load(f)[F.ID] if "name" in r}
# Theater_1 has no number: it stands beside Theater_2 and the nav list counts the pair as one door. Both are shut.
# door: (level, room it opens into, zone that must be on screen, kit item of the moving leaves). None: shut, nothing behind it yet.
INTO = {
    "West": ("ground", "west.lobby", "west", "leaf_slide"), "South": ("ground", "link", "link", "leaf_slide"), "North": ("ground", "link", "link", "leaf_slide"),
    "East": ("ground", "east.lobby", "east", "leaf_slide"),
    "Terrace_1": ("ground", "square", "square", "leaf_glass"), "Terrace_2": ("ground", "square", "square", "leaf_glass"),
    "Terrace_3": ("ground", "square", "square", "leaf_glass"), "Terrace_4": ("ground", "square", "square", "leaf_glass"),
}
NAMES = {"West": "West entrance", "South": "South entrance", "North": "North entrance", "East": "East entrance", "Welcome": "Welcome Center", "WestNook": "West stair",
         "NorthWest": "Offices", "SouthShop": "Shop", "SouthCourt": "South court", "EastTerrace_1": "East terrace", "EastTerrace_2": "East terrace", "EastTerrace_3": "East terrace",
         "Theater_1": "Theater", "Theater_2": "Theater", "UpperEast": "Upper terrace"}
for i in range(1, 5):
    NAMES["Terrace_%d" % i] = "Dining terrace"
SOURCE = {"P": "photo", "F": "model", "E": "guess", "L": "model"}


def opening(name):
    """(a, b, sill, height, outward) of a door in the building's grid."""
    d = X["doors"]["SU_Door_" + name]
    c, o, w = d["centreGrid"], d["outwardGrid"], d["clearWidth"] / 2
    n = math.hypot(*o)
    o = (o[0] / n, o[1] / n)
    return (c[0] - o[1] * w, c[1] + o[0] * w), (c[0] + o[1] * w, c[1] - o[0] * w), d["sill"], d["clearHeight"], o, d


def outside(B):
    """Call last: a door opens only when the zone behind it has been built."""
    for name, number in sorted(NUMBER.items(), key=lambda q: q[1]):
        a, b, h, height, out, d = opening(name)
        lv, room, zone, leaf = INTO.get(name, (None, None, None, None))
        live = zone in B.zones and B.zones[zone].tris() > 0 and any(r["id"] == room for r in B.rooms)
        level = lv or ("lower" if h < -2 else "upper" if h > 3 else "ground")
        B.door("%s:%d" % (B.id, number), d["kind"] if live else "shut", a, b, h, height, out, room if live else "closed", outside=True, name=NAMES[name], leaf=leaf if live else None,
               zone=zone if live else None, level=level, source=SOURCE[d["source"]])
    shell(B)
    terraces(B)


def outline():
    return [tuple(p) for p in X["outerWallsGroundGrid"]["rings"][0]["ring"]]


def shell(B):
    """The outer wall, with gaps where doors open. It has to be complete: this file takes the place of the building's solid outline."""
    ring = outline()
    gaps = [(d["a"], d["b"]) for d in B.doors if d["outside"] and d["kind"] != "shut"]
    for i, p in enumerate(ring):
        q = ring[(i + 1) % len(ring)]
        L = math.dist(p, q)
        if L < 0.02:
            continue
        e = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        cut = [(0.0, L)]
        for a, b in gaps:
            s = sorted((x[0] - p[0]) * e[0] + (x[1] - p[1]) * e[1] for x in (a, b))
            off = max(abs((x[0] - p[0]) * e[1] - (x[1] - p[1]) * e[0]) for x in (a, b))
            if off > 0.75 or s[1] < 0 or s[0] > L:
                continue
            cut = [r for x, y in cut for r in ((x, min(y, s[0])), (max(x, s[1]), y)) if r[1] - r[0] > 0.02]
        for x, y in cut:
            B.stop((p[0] + e[0] * x, p[1] + e[1] * x), (p[0] + e[0] * y, p[1] + e[1] * y), -4.5, 9.3)
    for r in X["outerWallsGroundGrid"]["rings"][1:]:
        B.block([tuple(p) for p in r["ring"]], r["lo"], r["hi"])


def terraces(B):
    """Floors outside that are built, not ground: terraces and stairs. Published by the exterior model in this format."""
    o = X["outdoorFloors"]
    for s in o["surfaces"]:
        B.walk("out." + s["id"].replace(" ", "-"), [tuple(p) for p in s["ring"]], s.get("h"), slope=s.get("slope"), riser=s.get("riser"))
    for w in o["walls"]:
        B.stop(w[0:2], w[2:4], w[4], w[5], clear=True)
