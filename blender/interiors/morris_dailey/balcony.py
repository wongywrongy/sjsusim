"""The balcony: an aisle at the doors, five steps down with seats, a panelled front with a brass rail. The photos only show its
dark flat underside and where its front edge hangs."""
from ..kit.mesh import rect
from ..kit.parts import downlight
from . import common as C, facts as F
from .hall import BANDS, row


def tiers():
    """(back edge, front edge, height) of every step, from the top aisle down. The lowest one reaches the front."""
    out = [(F.U0, F.B_TOP_AISLE, F.UPPER)]
    for i in range(1, F.B_ROWS + 1):
        u = F.B_TOP_AISLE + F.PITCH * (i - 1)
        out.append((u, F.B_EDGE - 0.2 if i == F.B_ROWS else u + F.PITCH, F.UPPER - F.B_RISE * i))
    return out


def build(B):
    m = B.zone("hall")
    B.on("upper")
    T = tiers()
    n = 0
    for i, (u0, u1, h) in enumerate(T):
        for v0, v1, surf in (BANDS if i else [(F.V0, F.V1, C.CARPET)]):
            m.flat(rect(u0, v0, u1, v1), h, surf, grain=(1, 0, 0))
            if i:                                           # the step up behind it, with a pale nosing in the aisles
                aisle = surf[0] == "fabric"
                k = F.B_RISE
                m.upright((u0, v0), (u0, v1), h, h + k - (0.035 if aisle else 0), surf)
                if aisle:
                    m.upright((u0, v0), (u0, v1), h + k - 0.035, h + k, ("satin", "#b9a27a"))
        B.walk("balcony.%d" % i, rect(u0, F.V0, u1, F.V1), h, feel="carpet")
        if i:
            skip = {(0, 0)} if i == F.B_ROWS else ()        # 781 places: one stays free beside the aisle for a wheelchair
            n += row(B, u0 + 0.42, h, skip)
    front(B)
    under(B)
    B.room("balcony", "theater", rect(F.U0, F.V0, F.B_EDGE, F.V1), F.B_UNDER, F.CEIL + 0.3, name="Balcony", level="upper", seats=n)
    return n


def front(B):
    """The balustrade: cream panels toward the hall, wood toward the seats, a wide wooden cap, a brass rail above."""
    m = B.m
    u, h = F.B_EDGE, F.B_FRONT_H
    cap = h + 0.72
    w = C.W(m, (u, F.V0), (u, F.V1))
    lo = F.B_UNDER - 0.16
    w.quad(0, w.L, lo, cap, C.PLASTER)
    w.bar(0, w.L, lo, lo + 0.14, -0.05, 0.0, C.PLASTER, skip="LR", grain=w.dir(1, 0, 0))
    w.bar(0, w.L, lo + 0.36, lo + 0.42, -0.035, 0.0, C.PLASTER, skip="LR", grain=w.dir(1, 0, 0))
    n = 14
    for i in range(n):
        a, b = w.L * i / n, w.L * (i + 1) / n
        C.panel(w, a + 0.12, b - 0.12, lo + 0.52, cap - 0.10, C.PLASTER, 0.0, 0.05, 0.03)
        w.bar(a - 0.06, a + 0.06, lo + 0.42, cap, -0.035, 0.0, C.PLASTER, skip="TB")
    i = C.W(m, (u - 0.2, F.V1), (u - 0.2, F.V0))
    C.panelling(i, 0, i.L, h, cap, small=0, cap=False)
    w.bar(0, w.L, cap, cap + 0.05, -0.06, 0.27, C.WOOD, skip="LR", grain=w.dir(1, 0, 0))
    w.turn([(0, cap, 0.27), (w.L, cap, 0.27), (w.L, cap + 0.05, 0.27), (0, cap + 0.05, 0.27)], (0, 0, 1), C.WOOD, grain=w.dir(1, 0, 0))
    m.cyl((u - 0.1, F.V0, F.B_RAIL), (u - 0.1, F.V1, F.B_RAIL), 0.022, C.BRASS, 8)
    k = 16
    for j in range(k):
        v = F.V0 + (F.V1 - F.V0) * (j + 0.5) / k
        m.cyl((u - 0.1, v, cap + 0.05), (u - 0.1, v, F.B_RAIL), 0.014, C.BRASS, 6)
    B.stop((u, F.V0), (u, F.V1), lo, F.B_RAIL + 0.1, clear=True)
    B.stop((u - 0.2, F.V0), (u - 0.2, F.V1), lo, F.B_RAIL + 0.1, clear=True)


def under(B):
    m = B.m
    h = F.B_UNDER
    m.flat(rect(F.U0, F.V0, F.B_EDGE - 0.2, F.V1), h, C.SOFFIT, up=False)
    m.upright((F.B_EDGE - 0.2, F.V1), (F.B_EDGE - 0.2, F.V0), h - 0.16, h, C.PLASTER)
    m.flat(rect(F.B_EDGE - 0.2, F.V0, F.B_EDGE, F.V1), h - 0.16, C.PLASTER, up=False)
    for u in (-4.0, -7.6):
        for k in (-10.0, -6.0, -2.0, 2.0, 6.0, 10.0):
            downlight(B, u, F.AX + k, h, size=0.14, square=False, light=False)
            B.light("globe", (u, F.AX + k, h - 0.75), 1000, 2850)
