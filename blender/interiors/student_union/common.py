"""The Student Union's own look: colours, the wall bays that repeat along every corridor, gallery edges, terrazzo."""
import math

from ..kit.mesh import rect, unit
from ..kit.parts import Gap, along, door_shut, frame_bar, glazing, joists, railing, slot_light, strip_light, wall

# paints, read off the photos by eye
NAVY = ("satin", "#2f3d47")          # bulkhead over the white walls
WHITE = ("paint", "#e6e2d8")
CREAM = "beam"
CONCRETE = "board"
TEAL = ("backglass", "#234e43")
YELLOW = ("backglass", "#b39d1c")
FRAME = ("alu", "#aeb3b2")           # pale window frames of the old block
MULLION = ("alu", "#5d6466")         # dark frames of the new glass
DARK = ("satin", "#171b1d")
T_LIGHT, T_GREY, T_DARK, T_NAVY, T_BLUE = [("terrazzo", c) for c in ("#d6d3c8", "#a7a79f", "#77756c", "#33446f", "#b4bcc6")]
BASE = (("rubber", "#3a3c3c"), 0.1, 0.008)
MAHOG = "mahogany"
CURB = 0.15


def offset(path, o):
    """The path moved o metres to its left, mitred at the corners."""
    out = []
    for i, p in enumerate(path):
        ds = []
        if i: ds.append(along(path[i - 1], p)[:2])
        if i < len(path) - 1: ds.append(along(p, path[i + 1])[:2])
        if len(ds) == 1:
            n = ds[0][1]
            out.append((p[0] + n[0] * o, p[1] + n[1] * o))
        else:
            n0, n1 = ds[0][1], ds[1][1]
            k = 1 + n0[0] * n1[0] + n0[1] * n1[1]
            out.append((p[0] + (n0[0] + n1[0]) * o / k, p[1] + (n0[1] + n1[1]) * o / k))
    return out


def gallery_edge(B, path, h, kind, lights=True, board=CONCRETE):
    """The edge of a gallery over the void: raw concrete face with a low curb on top, a light line under it, painted beam
    behind. path runs with the void on its right-hand side. kind: 'ground' deep slab, one line; 'upper' slimmer, two lines."""
    m = B.m
    zb = h - 1.0 if kind == "ground" else h - 0.36
    p0, p1, p2 = path, offset(path, 0.2), offset(path, 0.55)
    for i in range(len(path) - 1):
        a, b, a1, b1, a2, b2 = p0[i], p0[i + 1], p1[i], p1[i + 1], p2[i], p2[i + 1]
        d, n, L = along(a, b)
        g = (d[0], d[1], 0)
        m.upright(a, b, zb, h + CURB, board, grain=(0, 0, 1))
        m.face([(*a, h + CURB), (*b, h + CURB), (*b1, h + CURB), (*a1, h + CURB)], "cast", grain=g)
        m.upright(b1, a1, h, h + CURB, "cast")
        m.face([(*a1, zb), (*b1, zb), (*b, zb), (*a, zb)], "cast", grain=g)
        m.upright(a1, b1, zb - 0.28, zb, CREAM)
        m.face([(*a2, zb - 0.28), (*b2, zb - 0.28), (*b1, zb - 0.28), (*a1, zb - 0.28)], CREAM, grain=g)
        m.upright(b2, a2, zb - 0.28, h - 0.25, CREAM)
        if lights and L > 1.5:
            z, o = zb - 0.10, 0.09
            P = lambda s, q=0.0: (a[0] + d[0] * s + n[0] * q, a[1] + d[1] * s + n[1] * q)
            strip_light(B, (*P(0.25, o), z), (*P(L - 0.25, o), z), r=0.065, tubes=1 if kind == "ground" else 2, gap=0.15, lm=2100 if kind == "ground" else 3000,
                        k=3400, side=(-n[0] * 0.3, -n[1] * 0.3, -0.954))


def bay_wall(B, a, b, h, top, bays, id="w", band=2.62, light=True):
    """A corridor wall made of bays, seen from the right-hand side of a -> b. bays: [(s0, s1, kind, options)] with kind
    white: painted, with the dark bulkhead and its light line   teal: back-painted glass, `yellow`: (s0, s1) of the strip
    column: raw concrete, standing out 12 cm   door: a shut door in a white bay (`w`, `room`, `name`, `surf`)
    store: pale-framed shop window with a dark room behind   open: nothing (`head`)   plain: painted, no bulkhead"""
    m = B.m
    d, n, L = along(a, b)
    P = lambda s, o=0.0: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
    for i, bay in enumerate(bays):
        s0, s1, kind = bay[:3]
        o = bay[3] if len(bay) > 3 else {}
        if s0 is None: s0 = 0.0
        if s1 is None: s1 = L
        w = s1 - s0
        if kind == "column":
            out = o.get("out", 0.12)
            for p, q in ((P(s0, 0), P(s0, -out)), (P(s0, -out), P(s1, -out)), (P(s1, -out), P(s1, 0))):
                m.upright(p, q, h, top, CONCRETE)
                B.stop(p, q, h - 0.1, top)
            continue
        if kind == "teal":
            m.upright(P(s0), P(s1), h, h + 0.12, ("satin", "#3c4244"))
            ys = o.get("yellow")
            cuts = [s0] + ([s0 + ys[0], s0 + ys[1]] if ys else []) + [s1]
            for k in range(len(cuts) - 1):
                x = cuts[k]
                pane = max(1, round((cuts[k + 1] - x) / 1.45))
                for j in range(pane):
                    p, q = x + (cuts[k + 1] - x) * j / pane, x + (cuts[k + 1] - x) * (j + 1) / pane
                    m.upright(P(p + 0.004), P(q - 0.004), h + 0.12, top, YELLOW if (ys and k == 1) else TEAL)
            m.upright(P(s0, 0.01), P(s1, 0.01), h + 0.12, top, DARK)
            B.stop(P(s0), P(s1), h - 0.1, top)
            continue
        if kind == "store":
            head = min(top, h + o.get("head", 3.4))
            if head < top:
                m.upright(P(s0), P(s1), head, top, NAVY)
            glazing(B, P(s0, 0.05), P(s1, 0.05), h, head, step=o.get("step", 1.7), transoms=(h + 2.3,), frame=FRAME, glass=o.get("glass", "glass"), w=0.07, d=0.12, stop=True)
            depth = o.get("depth", 2.2)
            if depth:                                       # a dim room behind the glass, so it is not a painted-on window
                c = [P(s0, 0.15), P(s1, 0.15), P(s1, depth), P(s0, depth)]
                m.flat(c, h + 0.002, ("carpet", "#6d6f6b"))
                m.flat(c, head, ("acoustic", "#c9c8c0"), up=False)
                for p, q in ((c[2], c[3]), (c[1], c[2]), (c[3], c[0])):
                    m.upright(q, p, h, head, ("paint", o.get("room_paint", "#a9b08f")))
            continue
        if kind == "open":
            head = h + o.get("head", 2.62)
            if head < top:
                m.upright(P(s0), P(s1), head, top, NAVY)
                if o.get("back", True):
                    m.upright(P(s1, 0.2), P(s0, 0.2), head, top, NAVY)
                m.face([(*P(s0), head), (*P(s0, 0.2), head), (*P(s1, 0.2), head), (*P(s1), head)], NAVY)
                B.stop(P(s0), P(s1), head, top)
            continue
        zb = min(h + band, top)
        gaps = []
        if kind == "door":
            dw = o.get("w", 1.02)
            c = o.get("at", (s0 + s1) / 2)
            hh = o.get("height", 2.14)
            gaps = [Gap(c - dw / 2 - s0, c + dw / 2 - s0, h, h + hh)]
        plain = kind == "plain" or (kind == "door" and o.get("plain"))
        wall(B, P(s0), P(s1), h, top if plain else zb, o.get("paint", WHITE), gaps=gaps, base=BASE, floor=h)
        if not plain and zb < top:
            m.upright(P(s0, -0.10), P(s1, -0.10), zb, top, NAVY)
            m.face([(*P(s0, 0), zb), (*P(s1, 0), zb), (*P(s1, -0.10), zb), (*P(s0, -0.10), zb)][::-1], NAVY)
            m.upright(P(s0, 0), P(s0, -0.10), zb, top, NAVY)
            m.upright(P(s1, -0.10), P(s1, 0), zb, top, NAVY)
            B.stop(P(s0), P(s1), zb, top)
            if light and w > 0.8:
                slot_light(B, (*P(s0 + 0.15, -0.05), zb), (*P(s1 - 0.15, -0.05), zb), w=0.05, lm=1300, k=3500)
        if kind == "door":
            g = gaps[0]
            door_shut(B, o.get("id", "%s.%d" % (id, i)), P(s0 + g.s0), P(s0 + g.s1), h, g.z1 - h, o.get("room", "closed"), o.get("frm"), o.get("name"),
                      surf=o.get("surf", "oak"), frame=o.get("frame", ("satin", "#8a8f8f")), vision=o.get("vision"))


def ribs(B, u0, v0, u1, v1, slab, depth=0.42, spacing=1.22, across="u", width=0.24):
    joists(B, u0, v0, u1, v1, slab, depth, spacing, width, CREAM, CREAM, across)


def terrazzo(B, u0, v0, u1, v1, h, across="v", pattern=((2.3, T_LIGHT), (1.5, T_GREY), (2.6, T_LIGHT), (0.9, T_DARK))):
    from ..kit.parts import bands
    bands(B, u0, v0, u1, v1, h, pattern, across)


def exit_sign(B, u, v, h, yaw):
    B.prop("exit_sign", u, v, h, yaw)
