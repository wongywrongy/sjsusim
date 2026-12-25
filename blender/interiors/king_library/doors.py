"""The outside doors, the outer shell and the ground around the building, from what the exterior model publishes."""
import math

from ..kit.mesh import ccw
from . import facts as F

# door number: (room behind it, zone that must be on screen, kit item of its leaves)
INTO = {1: ("browsing", "east", "kl_leaf_swing"), 2: ("campus_lobby", "east", "kl_leaf_slide"), 3: ("campus_lobby", "east", "kl_leaf_slide"),
        4: ("city_lobby", "west", "kl_leaf_swing"), 5: ("city_lobby", "west", "kl_leaf_swing"), 6: ("city_lobby", "west", "kl_leaf_swing"),
        7: ("city_lobby", "west", "kl_leaf_swing"), 8: ("cafe", "west", "kl_leaf_swing")}


def number(d):
    return int(d["id"].split(":")[1])


def openings():
    """[(a, b, head)] for the walls that need a gap."""
    return [(d["a"], d["b"], d["h"] + d["height"]) for d in F.X["doors"]]


def outside(B):
    for d in sorted(F.X["doors"], key=number):
        room, zone, leaf = INTO[number(d)]
        B.door(d["id"], d["kind"], d["a"], d["b"], d["h"], d["height"], d["out"], room, outside=True, name=d["name"][0].upper() + d["name"][1:], leaf=leaf, zone=zone, level="1",
               source=d["source"].split(" ")[0].strip(":,"))
    shell(B)
    ground(B)


def shell(B):
    """The outer wall as something that stops a body, with gaps where doors open. It has to be complete: this file takes the
    place of the building's solid outline. Marked clear, because the walls that stop light are drawn (and written) by common.perimeter."""
    ring = ccw(F.OUTLINE["1"])
    gaps = [(d["a"], d["b"]) for d in F.X["doors"]]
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
            B.stop((p[0] + e[0] * x, p[1] + e[1] * x), (p[0] + e[0] * y, p[1] + e[1] * y), -6.0, 5.0, clear=True)


def to_plan(x, z):
    c, s = math.cos(math.radians(F.FRAME["yawDeg"])), math.sin(math.radians(F.FRAME["yawDeg"]))
    dx, dz = x - F.FRAME["x"], F.FRAME["z"] - z
    return dx * c + dz * s, dz * c - dx * s


PORTICO = [(42.17, 3.38), (42.95, 10.0), (40.2, 16.2), (39.15, 21.2), (38.8, 23.865), (52.9, 23.85), (43.9, 5.1), (43.0, 3.3)]


def ground(B):
    """What people walk on outside the walls. Upper floors hang over some of it, so it must be written down even where it is
    plain ground: the lowest floor at a point is the one somebody outdoors stands on."""
    for s in F.X["surfaces"]:
        B.walk("out." + s["id"].split(":out:")[1], [tuple(p) for p in s["ring"]], s.get("h"), slope=s.get("slope"), riser=s.get("riser"), feel=s.get("feel", "stone"))
    B.walk("out.portico", PORTICO, -0.28)
    # piers, planters and step walls outside: they belong to the same collision entry as the outline, so they vanish with it
    for ring in F.COLLISION[1:]:
        B.block([to_plan(x, z) for x, z in ring], -1.5, 1.2)
