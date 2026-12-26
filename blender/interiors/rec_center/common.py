"""Pieces this building is made of: slabs with coloured edges, cheap rails, columns, window bands seen from inside, light lines."""
import math

from ..kit.mesh import ccw, cross, rect, sub, tint_of, triangulate, unit
from ..kit.parts import along, frame_bar
from . import facts as F

G_ = F.G

# read off the photographs by eye
WHITE = ("paint", "#eef0ef")
WARM = ("paint", "#e3e1da")
CEILING = ("gypsum", "#f1f2f0")
TRAY = ("gypsum", "#e4e6e4")
STONE = ("tile", "#b3a697")                                          # long boards of stone look, warm grey brown [2024 tour]
STONE2 = ("terrazzo", "#b8b2a7")
JOINT = ("rubber", "#7f766b")
RUB = ("rubber", "#b0aa9f")                                          # pale fields with grey triangles [P 24, 32]
RUB2 = ("rubber", "#96928b")
RUB3 = ("rubber", "#75736f")
BLACKRUB = ("rubber", "#26282a")
TRACK = ("rubber", "#1f3350")                                        # dark navy in the 2024 tour
LINE = ("satin", "#f3f4f2")
MAPLE = ("laminate", "#d8bd8f")
MAPLES = [("laminate", c) for c in ("#dac092", "#d5b98a", "#ddc497", "#d2b685")]
WOOD = ("laminate", "#cda878")
WOODS = [("laminate", c) for c in ("#d2ae80", "#c7a16f", "#d6b488", "#c19a68")]
PLY = ("laminate", "#d3b78b")
TAUPE = ("rubber", "#91897d")
TURQ = ("satin", "#4aaec4")
TURQ2 = ("satin", "#86c7d3")
TURQ3 = ("satin", "#2a8cab")
YELLOW = ("satin", "#f2b41b")
NAVY = ("satin", "#1d2f5e")
GOLD = ("satin", "#e6a81e")
BLUE = ("satin", "#2f66ad")
PAD = ("leather", "#24407c")
STEEL = "steel"
BAR = ("alu", "#a9aeb0")
FRAME = ("alu", "#8b9194")
DARK = ("powder", "#2a2d2f")
TRUSS = ("powder", "#eceeed")
AQUA = ("glass_frost", "#c4deda")
MIRROR = ("chrome", "#dfe5e6")
BASE = (("rubber", "#50555a"), 0.10, 0.012)
DOOR = ("laminate", "#d8d2c4")


# ------------------------------------------------------------------------------------------------ paths and polygons
def loop(u0, v0, u1, v1, r, n=8):
    """A rounded rectangle, counter-clockwise from the start of its south side."""
    out = []
    for cu, cv, a in ((u1 - r, v0 + r, -90), (u1 - r, v1 - r, 0), (u0 + r, v1 - r, 90), (u0 + r, v0 + r, 180)):
        for i in range(n + 1):
            q = math.radians(a + 90 * i / n)
            out.append((cu + r * math.cos(q), cv + r * math.sin(q)))
    return out


def track(d=0.0, n=8):
    """The line d metres inside the outer edge of the running track."""
    t = F.TR
    return loop(t["u0"] + d, t["v0"] + d, t["u1"] - d, t["v1"] - d, t["r"] - d, n)


def west(path, at=F.SPLIT):
    """The part of a loop west of u = at, from its north crossing round to its south crossing; east(): the rest."""
    return _part(path, at, lambda p: p[0] < at)


def east(path, at=F.SPLIT):
    return _part(path, at, lambda p: p[0] > at)


def _part(path, at, keep):
    n = len(path)
    out = []
    for i in range(n):
        p, q = path[i], path[(i + 1) % n]
        if keep(q) and not keep(p):
            start = i
    i = start
    p, q = path[i], path[(i + 1) % n]
    cross = lambda p, q: (at, p[1] + (q[1] - p[1]) * (at - p[0]) / (q[0] - p[0]))
    out.append(cross(p, q))
    while True:
        i = (i + 1) % n
        p, q = path[i], path[(i + 1) % n]
        out.append(p)
        if not keep(q):
            out.append(cross(p, q))
            return out


def arc(cu, cv, a, b, d0, d1, n):
    return [(cu + a * math.cos(math.radians(d0 + (d1 - d0) * i / n)), cv + b * math.sin(math.radians(d0 + (d1 - d0) * i / n))) for i in range(n + 1)]


def ribbon(m, path, w, h, surf, closed=False):
    """A painted line or band of width w, middle on the path, seen from above."""
    n = len(path)
    k = n if closed else n - 1
    side = []
    for i in range(n):
        a = path[i - 1] if (i or closed) else path[i]
        c = path[(i + 1) % n] if (i < n - 1 or closed) else path[i]
        d = unit((c[0] - a[0], c[1] - a[1], 0))
        side.append((-d[1], d[0]))
    for i in range(k):
        j = (i + 1) % n
        p, q, s, t = path[i], path[j], side[i], side[j]
        m.face([(p[0] - s[0] * w / 2, p[1] - s[1] * w / 2, h), (q[0] - t[0] * w / 2, q[1] - t[1] * w / 2, h), (q[0] + t[0] * w / 2, q[1] + t[1] * w / 2, h), (p[0] + s[0] * w / 2, p[1] + s[1] * w / 2, h)], surf)


def between(m, outer, inner, h, surf, up=True):
    """The strip between two lines with the same number of points (outer on the right of the walking direction)."""
    for a, b, c, d in zip(outer, outer[1:], inner[1:], inner):
        q = [(*a, h), (*b, h), (*c, h), (*d, h)]
        if (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0]) < 0:
            q.reverse()
        m.face(q if up else q[::-1], surf)


def patches(m, ring, h, surfs, size=3.2, holes=(), seed=3):
    """A rubber floor in large triangular fields of close greys [P 30]."""
    m.flat(ring, h, surfs[0], True, holes)
    import random
    rng = random.Random(seed)
    us, vs = [p[0] for p in ring], [p[1] for p in ring]
    u = min(us)
    while u < max(us):
        v = min(vs)
        while v < max(vs):
            c = [(u, v), (u + size, v), (u + size, v + size), (u, v + size)]
            k = rng.randrange(6)
            if k < 4:
                t = [c[k], c[(k + 1) % 4], c[(k + 2) % 4]]
                g = (sum(p[0] for p in t) / 3, sum(p[1] for p in t) / 3)
                if all(inside(ring, p) and not any(inside(q, p) for q in holes) for p in [*t, g, mid(t[0], t[1]), mid(t[1], t[2]), mid(t[2], t[0])]):
                    m.flat(t, h + 0.004, surfs[1 + rng.randrange(len(surfs) - 1)])
            v += size
        u += size


def boards(m, ring, h, base, tones, w=0.34, L=3.4, share=0.72, seed=7):
    """A pale wood floor [P 35, 38]: groups of boards along u in close tones. The kit's wood pictures are too red for it."""
    m.flat(ring, h, base)
    import random
    rng = random.Random(seed)
    u0, u1 = min(p[0] for p in ring), max(p[0] for p in ring)
    v0, v1 = min(p[1] for p in ring), max(p[1] for p in ring)
    for j in range(int((v1 - v0) / w)):
        v = v0 + j * w
        u = u0 + 0.01 - L * rng.random()
        while u < u1:
            a, b = max(u, u0 + 0.01), min(u + L, u1 - 0.01)
            if b - a > 0.2 and rng.random() < share and all(inside(ring, p) for p in ((a, v + 0.02), (b, v + 0.02), (b, v + w - 0.02), (a, v + w - 0.02), ((a + b) / 2, v + w / 2))):
                m.flat([(a, v), (b, v), (b, v + w), (a, v + w)], h + 0.003, tones[rng.randrange(len(tones))])
            u += L


def mid(a, b):
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def inside(ring, p):
    hit = False
    for i in range(len(ring)):
        a, b = ring[i], ring[i - 1]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            hit = not hit
    return hit


def shift(path, d):
    """A line moved d metres to its left."""
    out = []
    n = len(path)
    for i, p in enumerate(path):
        ds = []
        if i:
            ds.append(along(path[i - 1], p)[1])
        if i < n - 1:
            ds.append(along(p, path[i + 1])[1])
        s = unit((sum(x[0] for x in ds), sum(x[1] for x in ds), 0))
        c = max(0.4, s[0] * ds[0][0] + s[1] * ds[0][1])
        out.append((p[0] + s[0] * d / c, p[1] + s[1] * d / c))
    return out


# ------------------------------------------------------------------------------------------------------------- slabs
def sheet(m, grid, surf):
    """A smooth curved surface through grid[i][j], seen from the side where i runs right and j runs up."""
    a, b = len(grid), len(grid[0])
    p, nn, uv, tri = [], [], [], []
    s = 0.0
    for i in range(a):
        if i:
            s += math.dist(grid[i][0], grid[i - 1][0])
        for j in range(b):
            q = grid[i][j]
            du = sub(grid[min(a - 1, i + 1)][j], grid[max(0, i - 1)][j])
            dv = sub(grid[i][min(b - 1, j + 1)], grid[i][max(0, j - 1)])
            p.append(q)
            nn.append(unit(cross(du, dv)))
            uv.append((s, q[2]))
            if i < a - 1 and j < b - 1:
                k = i * b + j
                tri += [(k, k + b, k + b + 1), (k, k + b + 1, k + 1)]
    m._bucket(surf).add(p, nn, uv, uv, tint_of(surf), tri)


def stone(m, ring, L=1.2, w=0.3):
    """Joints of the long stone boards, laid along v and staggered by thirds."""
    u0, u1 = min(p[0] for p in ring), max(p[0] for p in ring)
    v0, v1 = min(p[1] for p in ring), max(p[1] for p in ring)
    for i in range(int((u1 - u0) / w) + 1):
        u = u0 + w * i
        run = None
        for k in range(int((v1 - v0) / 0.3) + 2):                       # the long joint, as far as the floor goes
            v = v0 + 0.3 * k
            here = inside(ring, (u + 0.01, v)) and inside(ring, (u + 0.01, v + 0.3))
            if here and run is None:
                run = v
            if not here and run is not None:
                m.flat(rect(u - 0.0035, run, u + 0.0035, v), G_ + 0.004, JOINT)
                run = None
        v = v0 + L * (i % 3) / 3
        while v < v1:
            if inside(ring, (u + 0.02, v)) and inside(ring, (u + w - 0.02, v)):
                m.flat(rect(u, v - 0.0035, u + w, v + 0.0035), G_ + 0.004, JOINT)
            v += L


def fascia(m, path, lo, hi, surf):
    """The upright edge of a floor along an opening, seen from the right-hand side of the path."""
    for a, b in zip(path, path[1:]):
        m.upright(a, b, lo, hi, surf)


def rail(B, path, h, top=1.08, step=2.0, stop=True, glass="glass", cap=STEEL, posts=True):
    """Glass panels, slim posts and a flat steel top [P 30]. Light in triangles: there are 300 metres of it."""
    m = B.m
    for i, (a, b) in enumerate(zip(path, path[1:])):
        d, n, L = along(a, b)
        P = lambda s, o=0.0: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
        m.upright(P(0), P(L), h + 0.06, h + top - 0.05, glass)
        for o, k in ((-0.03, 1), (0.03, -1)):
            m.upright(*((P(0, o), P(L, o))[::k]), h + top - 0.045, h + top, cap)
        m.face([(*P(0, -0.03), h + top), (*P(L, -0.03), h + top), (*P(L, 0.03), h + top), (*P(0, 0.03), h + top)], cap)
        if posts and L > 0.8:
            k = max(1, round(L / step))
            for j in range(k):
                s = L * j / k + 0.02
                q = [P(s - 0.02, -0.02), P(s + 0.02, -0.02), P(s + 0.02, 0.02), P(s - 0.02, 0.02)]
                for x in range(4):
                    m.upright(q[x], q[(x + 1) % 4], h, h + top - 0.05, cap)
        if stop:
            B.stop(a, b, h - 0.4, h + top, clear=True)


def column(B, u, v, lo, hi, s=0.46, surf=WHITE, block=True):
    m = B.m
    r = rect(u - s / 2, v - s / 2, u + s / 2, v + s / 2)
    for i in range(4):
        m.upright(r[i], r[(i + 1) % 4], lo, hi, surf)
    if block:
        B.block(r, lo - 0.2, hi)


def rods(m, points, lo, hi, r=0.022):
    for u, v in points:
        q = [(u + r, v), (u, v + r), (u - r, v), (u, v - r)]
        for i in range(4):
            m.upright(q[i], q[(i + 1) % 4], lo, hi, TRUSS)


def places(path, step, start=0.0):
    """Points every `step` metres along a line."""
    out, s = [], start
    for a, b in zip(path, path[1:]):
        L = math.dist(a, b)
        while s <= L:
            out.append((a[0] + (b[0] - a[0]) * s / L, a[1] + (b[1] - a[1]) * s / L))
            s += step
        s -= L
    return out


# ------------------------------------------------------------------------------------------------- windows from inside
def band(B, path, rows, frost=(True, True), step=2.06, stop=None, day=1.0, solid=None):
    """The inside of the exterior's glass front along a line that has the room on its left: bars, transoms and the printed rows.
    The clear panes themselves belong to the exterior model."""
    m = B.m
    for i, (a, b) in enumerate(zip(path, path[1:])):
        d, n, L = along(a, b)
        P = lambda s, o=0.0: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
        k = max(1, round(L / step))
        for j in range(k + (1 if i == len(path) - 2 else 0)):
            s = L * j / k
            q0, q1 = max(0.0, s - 0.03), min(L, s + 0.03)
            m.upright(P(q1, 0.09), P(q0, 0.09), rows[0], rows[-1], BAR)
            m.upright(P(q0, 0.09), P(q0, 0.0), rows[0], rows[-1], BAR)
            m.upright(P(q1, 0.0), P(q1, 0.09), rows[0], rows[-1], BAR)
        for z in rows:
            m.upright(P(L, 0.07), P(0, 0.07), z - 0.025, z + 0.025, BAR)
        for on, z0, z1 in ((frost[0], rows[0], rows[1]), (frost[1], rows[-2], rows[-1])):
            if on:
                m.upright(P(L, 0.03), P(0, 0.03), z0, z1, AQUA)
        if stop:
            B.stop(P(0, stop[2] if len(stop) > 2 else 0.0), P(L, stop[2] if len(stop) > 2 else 0.0), stop[0], stop[1], clear=True)
    if day:
        daylight(B, path, rows[1] if frost[0] else rows[0], rows[-2] if frost[1] else rows[-1], day)


def daylight(B, path, z0, z1, share=0.8, size=7.0):
    """Daylight through a front, one source for about every 7 metres. The room is on the left of the path."""
    for a, b in zip(path, path[1:]):
        d, n, L = along(a, b)
        k = max(1, round(L / size))
        for i in range(k):
            s = L * (i + 0.5) / k
            B.window((a[0] + d[0] * s + n[0] * 0.4, a[1] + d[1] * s + n[1] * 0.4, (z0 + z1) / 2), (n[0], n[1], 0), 1.0, 1.0, L / k * (z1 - z0) * share)


# ------------------------------------------------------------------------------------------------------------- light
def line_light(B, path, h, w=0.12, lm=1500, k=4000, surf="lamp", drop=0.0, close=False):
    """A curved line of light in or under a ceiling [P 22, 24]."""
    pts = path + path[:1] if close else path
    m = B.m
    for a, b in zip(pts, pts[1:]):
        d, n, L = along(a, b)
        q = [(a[0] + n[0] * w / 2, a[1] + n[1] * w / 2), (b[0] + n[0] * w / 2, b[1] + n[1] * w / 2), (b[0] - n[0] * w / 2, b[1] - n[1] * w / 2), (a[0] - n[0] * w / 2, a[1] - n[1] * w / 2)]
        m.face([(*p, h - 0.006 - drop) for p in q], surf)
        if drop:
            m.upright(q[0], q[1], h - drop - 0.006, h - drop + 0.06, TRUSS)
            m.upright(q[2], q[3], h - drop - 0.006, h - drop + 0.06, TRUSS)
        B.light("strip", (a[0], a[1], h - 0.07 - drop), lm * L, k, (b[0], b[1], h - 0.07 - drop))


def bounce(B, ring, h, lm=2600, step=6.2, k=4000):
    """What a pale floor and the lines of light throw back at a low ceiling: soft light from below, one source every few metres [P 24]."""
    us, vs = [p[0] for p in ring], [p[1] for p in ring]
    for i in range(int((max(us) - min(us)) / step) + 1):
        for j in range(int((max(vs) - min(vs)) / step) + 1):
            p = (min(us) + step * (i + 0.5), min(vs) + step * (j + 0.5))
            if inside(ring, p):
                B.light("up", (*p, h), lm, k)


def cove(B, u0, v0, u1, v1, h, depth=0.35, lm=700, k=3000, surf=TRAY):
    """A tray in the ceiling with light hidden round its rim. The ceiling has a hole of this size; this is what is over it."""
    m = B.m
    r = rect(u0, v0, u1, v1)
    for i in range(4):
        m.upright(r[(i + 1) % 4], r[i], h, h + depth, ("lamp_soft", "#ffe6bd") if i % 2 == 0 else surf)
    m.flat(r, h + depth, surf, up=False)
    for a, b in ((r[0], r[1]), (r[2], r[3])):
        s = 0.25 if a is r[0] else -0.25
        B.light("strip", (a[0], a[1] + s, h - 0.02), lm * math.dist(a, b), k, (b[0], b[1] + s, h - 0.02))


def bay(B, u, v, h, lm=22000, k=4500, size=(1.2, 0.5), glow="lamp", up=0.0):
    """A flat LED high-bay lamp under a high roof."""
    m = B.m
    a, b = size[0] / 2, size[1] / 2
    m.box(u - a, v - b, h, u + a, v + b, h + 0.09, TRUSS, skip="B")
    m.flat(rect(u - a + 0.04, v - b + 0.04, u + a - 0.04, v + b - 0.04), h - 0.002, glow, up=False)
    m.flat(rect(u - a, v - b, u + a, v + b), h, TRUSS, up=False)
    B.light("panel", (u, v, h - 0.08), lm, k)
    if up:                                                          # what the pale floor throws back at the roof, and the trusses' own uplight [P 35]
        B.light("up", (u, v, h + 0.14), lm * up, k)


def truss(m, a, b, lo, hi, n=8, w=0.10, surf=TRUSS):
    """An open truss from a to b (plan points) between two heights [P 30, 36]."""
    at = lambda t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    m.bar((*a, hi), (*b, hi), w, w, surf, caps=False)
    m.bar((*a, lo), (*b, lo), w, w, surf, caps=False)
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        p, q = (lo, hi) if i % 2 else (hi, lo)
        m.bar((*at(t0), p), (*at(t1), q), w * 0.7, w * 0.7, surf, caps=False)


def slope_rail(B, a, b, top=1.02, cap=STEEL, glass="glass", step=1.5):
    """A stair's rail between two 3D points: glass, posts, flat top. Stops in short pieces so nobody bumps into its far end."""
    m = B.m
    up = lambda p, z: (p[0], p[1], p[2] + z)
    at = lambda t: tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
    L = math.dist(a[:2], b[:2])
    m.face([up(a, 0.05), up(b, 0.05), up(b, top - 0.05), up(a, top - 0.05)], glass)
    m.bar(up(a, top - 0.02), up(b, top - 0.02), 0.06, 0.045, cap)
    k = max(1, round(L / step))
    for i in range(k + 1):
        p = at(min(0.98, max(0.02, i / k)))
        m.bar(up(p, -0.05), up(p, top - 0.04), 0.04, 0.04, cap, caps=False)
    parts = max(1, math.ceil(abs(b[2] - a[2]) / 0.6))
    for i in range(parts):
        p, q = at(i / parts), at((i + 1) / parts)
        B.stop(p, q, min(p[2], q[2]) - 0.3, max(p[2], q[2]) + top, clear=True)


def window_bars(B, a, b, z0, z1, posts=(), rows=(), o=0.16, stop=True, frame=BAR, w=0.05):
    """Bars just inside a pane of the exterior model, in a wall opening seen from the right-hand side of a -> b, o metres behind its face."""
    m = B.m
    d, n, L = along(a, b)
    P = lambda s, q=0.0: (a[0] + d[0] * s + n[0] * q, a[1] + d[1] * s + n[1] * q)
    for s in (w / 2, *posts, L - w / 2):
        frame_bar(m, P, s - w / 2, s + w / 2, z0, z1, o - 0.05, o, frame)
    for z in (z0 + w / 2, *rows, z1 - w / 2):
        m.upright(P(w, o - 0.05), P(L - w, o - 0.05), z - w / 2, z + w / 2, frame)
    if stop:
        B.stop(a, b, z0 - 0.3, z1, clear=True)


def shut(B, id, a, b, name, height=2.15, h=None, room="closed", surf=DOOR, frm=None, sign=None, vision=None):
    """A closed door in a wall's opening; the wall leaves the gap."""
    from ..kit.parts import door_shut
    door_shut(B, id, a, b, B.h if h is None else h, height, room, frm, name, surf, ("satin", "#8d9496"), vision=vision)
