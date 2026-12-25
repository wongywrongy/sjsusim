"""Stand-in rooms behind the clear glass, one object: `stub_interior`. They only exist so that nobody looks through the building and
the windows are lit at night. Whoever builds the real interior hides or deletes this object; nothing else depends on it."""
import math

import look as K
import params as P
import tex
from kit import AB, FE, FN, FS, FW, offset_line, rect
from pool import lower_line, upper_line

W = (1.0, 1.0, 1.0)


def _tile(m, cell, corner, da, db, n, la, lb, size=6.0, k=1.0):
    na, nb = max(1, int(round(la / size))), max(1, int(round(lb / size))) if cell != "wall" else 1
    for i in range(na):
        for j in range(nb):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            pts = [tuple(corner[c] + da[c] * la * a / na + db[c] * lb * b / nb for c in range(3)) for a, b in q]
            uv = [tex.inside_uv(cell, a - i, b - j) for a, b in q]
            m.poly(pts, "inside", n, uv=uv, col=(k, k, k))


def room(m, u0, u1, v0, v1, z0, z1, open_="", k=1.0):
    """A box seen from inside. open_: sides without a wall (N S E W), where the glass is."""
    lu, lv = u1 - u0, v1 - v0
    _tile(m, "floor", (u0, v0, z0), (1, 0, 0), (0, 1, 0), (0, 0, 1), lu, lv, k=k)
    _tile(m, "ceiling", (u0, v0, z1), (1, 0, 0), (0, 1, 0), (0, 0, -1), lu, lv, k=k)
    h = z1 - z0
    for s, c, d, n, l in (("S", (u0, v0, z0), (1, 0, 0), (0, 1, 0), lu), ("N", (u0, v1, z0), (1, 0, 0), (0, -1, 0), lu), ("W", (u0, v0, z0), (0, 1, 0), (1, 0, 0), lv),
                          ("E", (u1, v0, z0), (0, 1, 0), (-1, 0, 0), lv)):
        if s not in open_:
            _tile(m, "wall", c, d, (0, 0, 1), n, l, h, k=k)


def ribbon_room(m, line, depth, z0, z1, k=1.0):
    """Floor, ceiling and back wall behind a curved glass front (outside on its right)."""
    back = offset_line(line, depth)
    for i in range(len(line) - 1):
        a, b, c, d = line[i], line[i + 1], back[i + 1], back[i]
        for z, cell, n in ((z0, "floor", (0, 0, 1)), (z1, "ceiling", (0, 0, -1))):
            t0, t1 = (i % 4) / 4, (i % 4 + 1) / 4
            m.poly([(*a, z), (*b, z), (*c, z), (*d, z)], "inside", n, uv=[tex.inside_uv(cell, *q) for q in ((0, t0), (0, t1), (1, t1), (1, t0))], col=(k, k, k))
        t0, t1 = (i % 5) / 5, (i % 5 + 1) / 5
        f = AB(d, c)
        m.poly([(*d, z0), (*c, z0), (*c, z1), (*d, z1)], "inside", f.n3(), uv=[tex.inside_uv("wall", *q) for q in ((t0, 0), (t1, 0), (t1, 1), (t0, 1))], col=(k, k, k))


def build(m, reg):
    F1, F2, C2 = P.FLOOR - .02, P.FLOOR2 - .04, 10.03
    with m.obj("stub_interior"):
        room(m, -36.4, 14.9, 22.7, 34.45, F2 - .8, C2, "NWE")                        # running track and fitness, paseo side
        room(m, 14.9, 20.8, 22.7, 34.05, F2 - .8, C2, "NW")                          # behind the slanted end, the metal wall stands further in
        room(m, -23.6, 6.0, 26.0, 33.6, F1, 3.4, "N", 0.8)
        # lobby behind the slanted door line
        ring = [(-34.45, 25.47), (-34.45, 22.8), (-24.0, 22.8), (-24.0, 33.5), (-30.1, 33.5), (-30.1, 29.70)]
        for z, cell, n in ((F1, "floor", (0, 0, 1)), (3.35, "ceiling", (0, 0, -1))):
            m.poly([(u, v, z) for u, v in ring], "inside", n, uv=[tex.inside_uv(cell, (u + 34.5) / 11, (v - 22.7) / 11) for u, v in ring], col=W)
        _tile(m, "wall", (-24.0, 22.8, F1), (0, 1, 0), (0, 0, 1), (-1, 0, 0), 10.7, 3.2)
        _tile(m, "wall", (-36.8, 22.65, F1), (1, 0, 0), (0, 0, 1), (0, 1, 0), 12.8, 3.2)
        # climbing hall: two storeys behind the terrace block
        room(m, -50.2, -36.9, 3.0, 20.2, F1, 4.3, "NW", 0.9)
        room(m, -50.4, -36.9, 8.3, 15.7, 4.4, 10.2, "NWS", 1.0)
        a = AB((-50.4, 1.9), (-36.9, 8.4), left=True)
        m.poly([a.P(0, 4.4), a.P(a.L, 4.4), a.P(a.L, 10.2), a.P(0, 10.2)], "inside", a.n3(), uv=[tex.inside_uv("wall", *q) for q in rect(0, 1, 0, 1)], col=W)
        for z, cell, n in ((4.4, "floor", (0, 0, 1)), (10.2, "ceiling", (0, 0, -1))):
            m.poly([(-50.4, 1.9, z), (-36.9, 8.4, z), (-50.4, 8.4, z)], "inside", n, uv=[tex.inside_uv(cell, .1, .3), tex.inside_uv(cell, .9, .9), tex.inside_uv(cell, .1, .9)], col=W)
        room(m, -50.6, -45.0, -49.0, -43.6, 5.5, 9.1, "WS", 0.8)                      # corner window
        room(m, -50.3, -44.6, -48.7, -42.2, F1, 3.2, "WS", 0.8)
        room(m, -42.5, -27.0, -48.1, -40.5, F2, C2, "SE", 0.95)                       # south bay
        up = upper_line(1.44) + [(8.0, -22.22), (14.0, -22.22), (20.0, -22.22), (26.0, -22.22), (32.0, -22.22), (38.6, -22.22)]
        up = [(p[0], p[1]) for p in offset_line(up, 0.06)]
        ribbon_room(m, up, 6.4, F2 - .8, C2)
        f = FW(38.6)
        m.poly([f.P(-22.2, 4.8), f.P(-15.8, 4.8), f.P(-15.8, C2), f.P(-22.2, C2)], "inside", f.n3(), uv=[tex.inside_uv("wall", *q) for q in rect(0, 1, 0, 1)], col=W)
        lo = [p[0] for p in lower_line()] + [(4.1, -20.4)]
        ribbon_room(m, offset_line(lo, 0.08), 5.5, F1, 4.5, 0.9)
        for f, a, b in ((FW(4.1), -20.4, -14.8), (FN(-32.1), -24.9, -19.4)):
            m.poly([f.P(a, F1), f.P(b, F1), f.P(b, 4.5), f.P(a, 4.5)], "inside", f.n3(), uv=[tex.inside_uv("wall", *q) for q in rect(0, 1, 0, 1)], col=W)
        room(m, 44.0, 49.3, -19.5, -13.2, F1, 3.7, "S", 0.9)
