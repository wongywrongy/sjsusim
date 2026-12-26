"""What stands under the decks of one garage besides concrete, as plain data: floors, bays, lamps, signs, columns.

The garage's own script is run with listeners on its parts, so the data always matches the model. Ids are made of level, row
and place (L2.B07), never of a position in a list, so they stay the same when something else changes.
Every length is in meters in the garage's grid: u, v on the plan, z above the building's baseY.

Guessed: how many lamps hang where and which are out, the words, numbers and colours on the signs.
"""
import hashlib
import importlib
import math

import garage as G

LEVEL_COLORS = ["#2868b8", "#23875a", "#c47d0a", "#c94a38", "#7a4796"]
STEEL, GREEN, RED = "#2b3136", "#1d6b45", "#a5362c"


def seed(key):
    return int.from_bytes(hashlib.blake2b(key.encode(), digest_size=6).digest(), "big") / 2 ** 48


class Record:
    """The parts a garage script asks for while it builds."""

    def __init__(self):
        self.decks, self.rows, self.arrows, self.columns, self.posts = [], [], [], [], []


def listen(mod):
    """Build the near model with light left out of its colours, and write down its parts."""
    r = Record()
    keep = {n: getattr(G.Garage, n) for n in ("shade", "deck", "row", "arrow", "column", "lamp", "post")}
    G.Garage.shade = lambda self, p, n: 1.0

    def deck(self, name, u0, u1, v0, v1, z0, z1=None, axis="u", t=0.22, **k):
        r.decks.append({"name": name, "u": (u0, u1), "v": (v0, v1), "z": (z0, z0 if z1 is None else z1), "axis": axis, "t": t})
        return keep["deck"](self, name, u0, u1, v0, v1, z0, z1, axis, t, **k)

    def row(self, k, p, d, n, into, zf, pitch, *a, **q):
        first = len(self.stalls)
        out = keep["row"](self, k, p, d, n, into, zf, pitch, *a, **q)
        made, spots = first, []
        for i in range(n):
            m = (p[0] + d[0] * pitch * (i + 0.5) + into[0] / 2, p[1] + d[1] * pitch * (i + 0.5) + into[1] / 2)
            ok = self.keep(m[0], m[1], k)
            spots.append(made if ok else -1)
            made += ok
        r.rows.append({"level": k, "p": p, "d": d, "into": into, "pitch": pitch, "spots": spots})
        return out

    def arrow(self, u, v, d, zf, *a, **q):
        r.arrows.append((u, v, d, zf(u, v)))
        return keep["arrow"](self, u, v, d, zf, *a, **q)

    def column(self, u, v, z0, z1, a=0.5, b=0.5, *x, **q):
        r.columns.append((u, v, z0, z1, a, b))
        return keep["column"](self, u, v, z0, z1, a, b, *x, **q)

    def post(self, u, v, z, h=6.5, heads=2, *a, **q):
        r.posts.append((u, v, z, h, heads))
        return keep["post"](self, u, v, z, h, heads, *a, **q)

    G.Garage.deck, G.Garage.row, G.Garage.arrow, G.Garage.column, G.Garage.post = deck, row, arrow, column, post
    G.Garage.lamp = lambda self, *a, **q: None                                   # ours take the place of the plain white boxes
    try:
        g = mod.build(0)
    finally:
        for n, f in keep.items():
            setattr(G.Garage, n, f)
    return g, r


def heights(decks, u, v, slack=0.0):
    """Deck heights over a point, lowest first."""
    out = []
    for d in decks:
        if d["u"][0] - slack <= u <= d["u"][1] + slack and d["v"][0] - slack <= v <= d["v"][1] + slack:
            a, x = (d["u"], u) if d["axis"] == "u" else (d["v"], v)
            out.append(G.lerp(*d["z"], min(1.0, max(0.0, (x - a[0]) / (a[1] - a[0])))))
    out.sort()
    return [z for i, z in enumerate(out) if i == 0 or z - out[i - 1] > 0.5]


# ------------------------------------------------------------------------------------------------ South Garage
def south(m, r):
    """Lamps, signs and column marks of the helix. m: south.py"""
    lamps, signs, marks = [], [], []
    top = 4
    lanes = m.AISLES
    ways = [1, -1, 1, -1, 1, -1]                       # which way each aisle is driven: the arrows on the deck
    down = (1, 4)                                      # the lanes that lead to the street, west on the north side, east on the south
    mids = [b + 4.4 for b in m.BAY[:-1]]

    def lamp(id, k, u, v, z, along, power=1.0, kind="strip", L=1.3):
        x = seed("w25774762 " + id)
        state = "on"
        if kind == "strip" and power <= 1.0:
            state = "out" if x < 0.05 else "dim" if x < 0.115 else "on"
        lamps.append({"id": id, "level": k, "kind": kind, "u": round(u, 3), "v": round(v, 3), "z": round(z, 3), "along": along, "length": L, "power": power, "state": state})

    for k in range(top):
        n, up = "L%d" % (k + 1), m.zf(k + 1)
        for i, v in enumerate(lanes):
            row = "ABCDEF"[i]
            for j, u in enumerate(mids):
                if i in down:                          # two in every bay: the way out is the brightest lane
                    for s, du in (("a", -2.2), ("b", 2.2)):
                        lamp("%s.%s%02d%s" % (n, row, j + 1, s), k, u + du, v, up(u + du, v) - 0.22, "v", 1.12)
                else:
                    lamp("%s.%s%02d" % (n, row, j + 1), k, u, v, up(u, v) - 0.22, "v")
            for tag, u in (("W1", -59.8), ("W2", -50.0), ("E1", 50.0), ("E2", 60.2)):
                turn = tag in ("W2", "E1")
                lamp("%s.%s%s" % (n, tag, row), k, u, v, up(u, v) - 0.22, "u", 1.15 if turn else 0.9)
    # stairs: one under every landing, one over the way in at the top of each flight
    for name, (u0, u1, v0, v1), zs, start in (("nw", m.NW, m.W[:5], 0), ("ne", m.NE, m.E, 1), ("sw", m.SW, m.W[1:], 0), ("se", m.SE, m.E, 1)):
        for i in range(1, len(zs)):
            u = (u0 + 0.68) if start == 0 else (u1 - 0.68)
            lamp("L%d.stair-%s" % (i, name), i - 1, u, (v0 + v1) / 2, zs[i] - 0.2, "v", 0.75, "round", 0.34)
            zm = (zs[i - 1] + zs[i]) / 2
            if i > 1:
                far = (u1 - 0.8) if start == 0 else (u0 + 0.8)
                lamp("L%d.stair-%s-half" % (i - 1, name), i - 2, far, (v0 + v1) / 2, zm - 0.18, "v", 0.75, "round", 0.34)
    # the four car openings
    for name, u, v, along in (("north", 59.2, 41.6, "u"), ("south", 25.4, -41.6, "u"), ("west", -64.2, -26.0, "v"), ("east", 64.2, -4.7, "v")):
        k = 0
        for j, d in enumerate((-1.5, 1.5)):
            a, b = (u + d, v) if along == "u" else (u, v + d)
            lamp("L1.gate-%s-%d" % (name, j + 1), k, a, b, m.zf(1)(a, b) - 0.22, along, 1.35)
    # two tubes that are on their way out
    for id in ("L2.C04", "L4.F08"):
        q = next(x for x in lamps if x["id"] == id)
        q["state"] = "flicker"
    for id in ("L1.A05", "L3.D06"):                     # whatever the dice say, these two are out: one near each front
        next(x for x in lamps if x["id"] == id)["state"] = "out"

    def sign(id, k, u, v, z, face, w, h, text, color, lit=0.0, ink="#ffffff", kind="sign"):
        signs.append({"id": id, "level": k, "kind": kind, "u": round(u, 3), "v": round(v, 3), "z": round(z, 3), "face": face, "w": w, "h": h, "text": text, "color": color, "ink": ink, "lit": lit})

    # on the side of the beams, over the lane, facing whoever drives there
    for k in range(top):
        n, z = "L%d" % (k + 1), m.zf(k + 1)
        for i, v in enumerate(lanes):
            row, s = "ABCDEF"[i], ways[i]
            at = lambda u: z(u, v) - 0.45             # middle of the beam's side  # noqa: E731
            first = m.BAY[0] if s > 0 else m.BAY[-1]
            last = m.BAY[-1] if s > 0 else m.BAY[0]
            u = first - s * 0.215
            sign("%s.name-%s" % (n, row), k, u, v, at(u), [-s, 0], 2.1, 0.4, "LEVEL %d" % (k + 1), LEVEL_COLORS[k], 0.8)
            w = first + s * 0.215                      # and on the back of the same beam, for people who walk the other way
            sign("%s.name-%s-back" % (n, row), k, w, v, at(w), [s, 0], 2.1, 0.4, "LEVEL %d" % (k + 1), LEVEL_COLORS[k], 0.8)
            mid, end = m.BAY[5] - s * 0.215, last - s * 0.215
            if k == 0 and i in (0, 1, 2):              # the north half of the lowest level is left at its east end
                if i != 1:
                    sign("%s.out-%s" % (n, row), k, end, v, at(end), [-s, 0], 2.8, 0.4, "< EXIT 7TH ST", GREEN, 0.9)
            elif i in down:
                sign("%s.out-%s" % (n, row), k, mid, v, at(mid), [-s, 0], 2.1, 0.4, "EXIT ^", GREEN, 0.9)
                sign("%s.turn-%s" % (n, row), k, end, v, at(end), [-s, 0], 2.1, 0.4, "< EXIT", GREEN, 0.9)
            else:
                sign("%s.up-%s" % (n, row), k, mid, v, at(mid), [-s, 0], 2.1, 0.4, "UP ^" if k < 3 else "ROOF ^", STEEL, 0.8)
        # stairs: a lit box over each opening, seen from the deck
        for name, a, v, s in (("nw", -50.08, m.V1, -1), ("ne", 49.72, m.V1, -1), ("sw", -50.08, m.V0, 1), ("se", 49.72, m.V0, 1)):
            vv = v + s * 0.42
            zz = z(a, v - 0.5 if v > 0 else v + 0.5) - 0.42
            sign("%s.stairs-%s" % (n, name), k, a + (1.0 if a < 0 else -1.0), vv, zz, [0, s], 1.9, 0.34, "/ STAIRS", GREEN, 1.0, kind="box")
    # the ways out, on the lowest level
    z = m.zf(1)
    sign("L1.gate-north", 0, 59.2, 43.1, z(59.2, 43) - 0.45, [0, -1], 3.4, 0.42, "EXIT 7TH ST", GREEN, 1.0, kind="box")
    sign("L1.gate-south", 0, 25.4, -43.0, z(25.4, -43) - 0.45, [0, 1], 4.2, 0.42, "EXIT SAN SALVADOR ST", GREEN, 1.0, kind="box")
    sign("L1.gate-west", 0, -65.4, -26.0, z(-65.4, -26) - 0.45, [1, 0], 3.4, 0.42, "EXIT 6TH ST", GREEN, 1.0, kind="box")
    sign("L1.gate-east", 0, 65.4, -4.7, z(65.4, -4.7) - 0.45, [-1, 0], 3.4, 0.42, "NO EXIT", RED, 1.0, kind="box")
    u = m.BAY[7] - 0.215                               # before the turn-off to San Salvador Street, on the lane that leads there
    sign("L1.to-south", 0, u, -22.5, z(u, -22.5) - 0.45, [-1, 0], 3.6, 0.4, "SAN SALVADOR ST >", GREEN, 0.9)

    # columns: a band in the level's colour with level and place, on every side
    cols = {}
    for u, v, z0, z1, a, b in r.columns:
        cols[(round(u, 2), round(v, 2))] = (a, b)
    us = sorted({u for u, _ in cols})
    for k in range(top):
        for (u, v), (a, b) in sorted(cols.items()):
            for half in ((1, -1) if v == 0 else (0,)):
                z = m.zf(k)(u, half if half else v)
                name = "%d%s" % (k + 1, "ABCDEFGHJKLMN"[us.index(u)])
                marks.append({"id": "L%d.%s%+d%s" % (k + 1, name[1:], round(v), {1: "n", -1: "s", 0: ""}[half]), "level": k, "u": u, "v": v, "z": round(z + 1.35, 3), "a": a, "b": b, "h": 0.62, "side": half, "text": name, "color": LEVEL_COLORS[k]})
    return {"levels": [{"id": "L%d" % (k + 1), "name": "ROOF" if k == top else str(k + 1), "color": LEVEL_COLORS[k]} for k in range(top + 1)], "lamps": lamps, "signs": signs, "columns": marks,
            "bounds": [m.U0, m.U1, m.V0, m.V1], "towers": [list(t) for t in (m.NW, m.NE, m.SW, m.SE)]}


PLANS = {"south": south}


def make(name):
    m = importlib.import_module(name)
    g, r = listen(m)
    p = PLANS[name](m, r)
    floors, rows = [], []
    order = {}
    for d in r.decks:
        um, vm = sum(d["u"]) / 2, sum(d["v"]) / 2
        z = sum(d["z"]) / 2
        hs = heights(r.decks, um, vm)
        k = min(range(len(hs)), key=lambda i: abs(hs[i] - z))
        order[id(d)] = k
        floors.append({"id": "L%d.%s" % (k + 1, d["name"].rsplit(" ", 1)[0].replace(" ", "-")) if d["name"][-1].isdigit() else "L%d.%s" % (k + 1, d["name"].replace(" ", "-")),
                       "level": k, "kind": "ramp" if abs(d["z"][0] - d["z"][1]) > 0.05 else "deck", "u": list(d["u"]), "v": list(d["v"]), "z": list(d["z"]), "axis": d["axis"]})
    n = {}
    for q in r.rows:
        i = n[q["level"]] = n.get(q["level"], 0) + 1
        rows.append({"id": "L%d.%s" % (q["level"] + 1, "ABCDEFGHJKLMNPQRSTUV"[i - 1]), "level": q["level"], "from": [round(x, 3) for x in q["p"]], "step": [round(x * q["pitch"], 3) for x in q["d"]], "into": list(q["into"]), "spots": q["spots"]})
    arrows = [{"id": "arrow-%d" % (i + 1), "u": round(u, 2), "v": round(v, 2), "z": round(z, 3), "to": list(d)} for i, (u, v, d, z) in enumerate(r.arrows)]
    posts = [{"id": "roof.post-%d" % (i + 1), "u": u, "v": v, "z": round(z, 3), "height": h, "heads": c} for i, (u, v, z, h, c) in enumerate(r.posts)]
    g_u0, g_u1, g_v0, g_v1 = p["bounds"]
    # car openings: middle of the opening at the deck's edge, the way out, width
    side = {"N": (0, 1, g_v1), "S": (0, -1, g_v0), "W": (-1, 0, g_u0), "E": (1, 0, g_u1)}
    gates = [{"id": "gate-" + {"N": "north", "S": "south", "W": "west", "E": "east"}[k], "u": round((a + b) / 2 if side[k][1] else side[k][2], 2), "v": round(side[k][2] if side[k][1] else (a + b) / 2, 2),
              "out": list(side[k][:2]), "width": round(b - a, 2)} for k, (a, b) in getattr(m, "CARS", {}).items()]
    data = {"about": "One garage as plain data (blender/landmarks/parking_garages/plan.py). Grid in meters: u, v on the plan, z above anchor y; x = ax + u sin(turn) - v cos(turn), z = az - u cos(turn) - v sin(turn). "
                     "A bay is row id + two digits (L2.B07); its entry in `spots` is the number the parked cars use (<building>.<level>.<number>), -1 where no car can stand. "
                     "Lamps are on, dim, out or flicker. Lamp places, lamp states and all sign texts are made up.",
            "building": g.osm, "name": name, "anchor": [round(g.fr.ax, 3), g.base, round(g.fr.az, 3)], "turn": round(math.pi / 2 - g.fr.theta, 6),
            "levels": p["levels"], "bounds": p["bounds"], "towers": p["towers"], "gates": gates, "floors": floors, "rows": rows, "lamps": p["lamps"], "posts": posts, "signs": p["signs"], "columns": p["columns"], "arrows": arrows}
    return g, r, data
