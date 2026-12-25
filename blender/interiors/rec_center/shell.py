"""The outside doors under the exterior model's numbers, the outer wall as something that stops a body, and the ground under what overhangs."""
import math

from ..kit.mesh import ccw
from . import common as C, facts as F


def build(B):
    F.agree()
    doors(B)
    outline(B)
    ground(B)


def doors(B):
    levels = {"ground": "ground", "second": "second"}
    extra = max(int(d["id"].split(":")[1]) for d in F.X["doors"])
    for d in F.X["doors"]:
        use, room, zone, name = F.DOORS[d["name"]]
        if use != "shut":                                           # the floor in the doorway: without it the storey above is the only floor there
            a, b, o = d["a"], d["b"], d["out"]
            at = lambda p, s: (p[0] + o[0] * s, p[1] + o[1] * s)
            B.walk("sill." + d["id"].split(":")[1], [at(a, -0.6), at(b, -0.6), at(b, 0.12), at(a, 0.12)], d["h"])
        src = "photo" if "photo" in d["source"] else "model"
        kw = dict(name=name, level=levels[d["level"]], source=src)
        if d["name"] == "main":                                     # six leaves: three pairs. The middle pair keeps the number.
            for i, (b, a) in enumerate(B.main):
                n = d["id"] if i == 1 else "%s:%d" % (F.ID, extra + (1 if i == 0 else 2))
                B.door(n, "swing", a, b, d["h"], d["height"], d["out"], room, outside=True, leaf="leaf_glass", zone=zone, **kw)
        elif use == "open":
            B.door(d["id"], "swing", d["a"], d["b"], d["h"], d["height"], d["out"], room, outside=True, leaf="leaf_glass", zone=zone, **kw)
        elif use == "up":
            frm = "second.west" if room == "terrace_n" else "second.bay"
            B.door(d["id"], "swing", d["a"], d["b"], d["h"], d["height"], d["out"], room, frm, leaf="leaf_glass", zone=zone, **kw)
        else:
            B.door(d["id"], "shut", d["a"], d["b"], d["h"], d["height"], d["out"], "closed", outside=True, **kw)


def outline(B):
    """Complete, because it takes the place of the building's solid outline; gaps where doors open. Marked clear: the walls that stop light are drawn inside it."""
    ring = ccw(F.OUTLINE)
    gaps = [(d["a"], d["b"]) for d in F.X["doors"] if F.DOORS[d["name"]][0] == "open"]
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
            if off > 0.5 or s[1] < 0 or s[0] > L:
                continue
            cut = [r for x, y in cut for r in ((x, min(y, s[0])), (max(x, s[1]), y)) if r[1] - r[0] > 0.02]
        for x, y in cut:
            B.stop((p[0] + e[0] * x, p[1] + e[1] * x), (p[0] + e[0] * y, p[1] + e[1] * y), -3.0, 4.5, clear=True)


def ground(B):
    """The second floor hangs over the entrance and over the pool deck. The lowest floor at a point is the one somebody outdoors stands on, so the
    paving there has to be written down [X: structure.json]."""
    d = F.door("main")
    mid = C.mid(d["a"], d["b"])
    out = d["out"]
    B.walk("out.recess", [(-37.6, 26.2), (-35.43, 25.38), (-34.45, 25.47), (-30.1, 29.7), (-34.6, 32.8), (-34.6, 33.95), (-37.6, 33.95)],
           slope=(mid[0] + out[0] * 0.6, mid[1] + out[1] * 0.6, F.G, mid[0] + out[0] * 3.2, mid[1] + out[1] * 3.2, F.RECESS))
    up = [p for p in F.UPPER if p[1] > -32.2]
    B.walk("out.deck", [(-19.4, -32.2), (-17.4, -32.6)] + up + [(43.2, -22.4), (43.2, -20.4)] + F.LOWER[::-1][1:], F.DECK)
