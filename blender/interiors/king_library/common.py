"""The King Library's own look and the pieces every floor is made of: floors cut to any outline, the outer walls with the
exterior's windows, columns, ceilings, gallery edges, escalators, the open stair."""
import math

from ..kit.mesh import ccw, rect, tint_of, triangulate, unit
from ..kit.parts import Gap, along, door_shut, flight, frame_bar, glazing, plate, railing, wall
from . import facts as F

# read off the photos by eye
WHITE = ("paint", "#eef0ef")
CREAM = ("paint", "#eae4d6")
WARM = ("paint", "#d9d5ca")
VENEER = ("oak", "#dfa066")            # honey-coloured columns and counters
CHERRY = ("oak", "#ad6440")            # red-brown bands, reading-room ceiling
STEEL = "steel"
DARK = ("satin", "#1b1e20")
CEILING = ("acoustic", "#cfd2d2")      # grey perforated metal between the lights
CARPET = ("carpet", "#8d8f8e")
RUNNER = ("carpet", "#6a6d70")
BLUECARPET = ("fabric", "#4c5164")      # floor 8's reading room: plain, small weave, dark blue-grey [video]
HONEY = ("oak", "#e8c18a")              # floor 8: panels, columns and band [video]
DARKCEIL = ("acoustic", "#3b3d3e")      # floor 8, over the shelves [video]
T_CREAM, T_GREY, T_BLUE = ("terrazzo", "#d3d0c6"), ("terrazzo", "#7f8386"), ("terrazzo", "#2f4c93")
FRAME = ("alu", "#aab0b2")
SASH = ("satin", "#d5d8d8")
PALEGLASS = ("backglass", "#c4dcd8")
LITGLASS = ("lamp_soft", "#5f808c")     # glass with light behind it
ABOVE = 0.3                             # sources stand this far above the ceiling they shine from, or they leave bright spots around them
EYE = 0.5                               # lamps are written at half their real strength: the eye adapts to a bright building
BASE = (("rubber", "#55585a"), 0.1, 0.01)
CUT, CUT_V = 1.0, F.SW                  # long floors are cut here, along u and v: one mesh may span 64 m


# ------------------------------------------------------------------------------------------------- polygons, cut to size
def clip(poly, nx, ny, d, less=True):
    """The part of a convex polygon where nx*u + ny*v <= d (or >=)."""
    k = 1 if less else -1
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        a, b = (p[0] * nx + p[1] * ny - d) * k, (q[0] * nx + q[1] * ny - d) * k
        if a <= 1e-9:
            out.append(p)
        if (a < -1e-9 and b > 1e-9) or (b < -1e-9 and a > 1e-9):
            t = a / (a - b)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out if len(out) > 2 and abs(_area(out)) > 1e-4 else []


def _area(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r))) / 2


def minus(poly, hole):
    """A convex polygon without a convex hole, in convex pieces."""
    out, rest = [], poly
    h = ccw(hole)
    for i, a in enumerate(h):
        b = h[(i + 1) % len(h)]
        nx, ny = b[1] - a[1], a[0] - b[0]                 # points out of the hole
        d = nx * a[0] + ny * a[1]
        out.append(clip(rest, nx, ny, d, less=False))
        rest = clip(rest, nx, ny, d)
        if not rest:
            break
    return [p for p in out if p]


def pieces(ring, holes=()):
    q, tri = triangulate(ring)
    polys = [[q[i] for i in t] for t in tri]
    for h in holes:
        polys = [r for p in polys for r in minus(p, h)]
    return polys


def cut(polys, nx, ny, at):
    """Sorts convex pieces into the strips between the lines nx*u + ny*v = at[i]: {strip: pieces}"""
    out = {}
    for p in polys:
        ds = [x * nx + y * ny for x, y in p]
        for i in range(len(at) + 1):
            lo, hi = at[i - 1] if i else -1e9, at[i] if i < len(at) else 1e9
            if max(ds) <= lo + 1e-9 or min(ds) >= hi - 1e-9:
                continue
            r = p
            if min(ds) < lo:
                r = clip(r, nx, ny, lo, less=False)
            if r and max(ds) > hi:
                r = clip(r, nx, ny, hi)
            if r:
                out.setdefault(i, []).append(r)
    return out


def sheet(m, polys, h, surf, up=True, grain=(0, 1)):
    """Level (or, with h a function of u and v, nearly level) pieces as one patch."""
    if not polys:
        return
    g = unit((*grain, 0))
    s = (g[1], -g[0])
    f = h if callable(h) else lambda u, v: h
    p, tri = [], []
    for q in polys:
        q = ccw(q)
        k = len(p)
        p += [(x, y, f(x, y)) for x, y in q]
        for i in range(1, len(q) - 1):
            tri.append((k, k + i, k + i + 1) if up else (k, k + i + 1, k + i))
    st = [(x * s[0] + y * s[1], x * g[0] + y * g[1]) for x, y, _ in p]
    m._bucket(surf).add(p, (0, 0, 1 if up else -1), st, st, tint_of(surf), tri)


def level(m, ring, h, surf, up=True, holes=(), grain=(0, 1), extra=()):
    """A floor or ceiling of any outline with convex holes, cut where long floors are cut (and at the lines u = extra)."""
    for ps in quarters(pieces(ring, holes), extra):
        sheet(m, ps, h, surf, up, grain)


def quarters(polys, extra=()):
    """Pieces sorted into patches that never cross a line where a zone is split into meshes."""
    vs = [y for p in polys for _, y in p]
    across = [CUT_V] if vs and max(vs) - min(vs) > 62 else []
    for part in cut(polys, 1, 0, sorted({CUT, *extra})).values():
        yield from cut(part, 0, 1, across).values()


def _band_axis():
    """Unit vector across the terrazzo bands: they follow the street grid (true bearing 59 degrees), not the slabs. [photo]"""
    along_u = 90 + abs(F.FRAME["yawDeg"])                 # bearing of +u
    a = math.radians(along_u - 59)                        # angle of the bands from +u, counter-clockwise
    return -math.sin(a), math.cos(a)


def terrazzo(m, ring, h, holes=(), extra=(), period=6.8, phase=1.2, line=0.32):
    """Cream and grey bands across the building, a thin blue line in the middle of every grey one."""
    nx, ny = _band_axis()
    lo, hi = -90.0, 90.0
    at, kind = [], []
    k = math.floor((lo - phase) / period)
    while phase + k * period < hi:
        o = phase + k * period
        for d, s in ((0.0, T_GREY), (period / 4 - line / 2, T_BLUE), (period / 4 + line / 2, T_GREY), (period / 2, T_CREAM)):
            at.append(o + d)
            kind.append(s)
        k += 1
    for whole in quarters(pieces(ring, holes), extra):
        for i, part in cut(whole, nx, ny, at).items():
            sheet(m, part, h, kind[i - 1] if i else T_CREAM, True, (-ny, nx))


# ------------------------------------------------------------------------------------------------------ outer walls
def _line(p, q):
    d, n, L = along(p, q)
    return d, n, L


def _on_edge(p, d, n, L, a, b, off=0.8):
    """Where the segment a-b lies along the edge from p: (s0, s1), or None when it is not on it."""
    s = sorted((x[0] - p[0]) * d[0] + (x[1] - p[1]) * d[1] for x in (a, b))
    o = max(abs((x[0] - p[0]) * n[0] + (x[1] - p[1]) * n[1]) for x in (a, b))
    if o > off or s[1] < 0.1 or s[0] > L - 0.1 or s[1] - s[0] < 0.2:
        return None
    return max(0.0, s[0]), min(L, s[1])


def sash(m, P, s0, s1, z0, z1, o, step=1.45, rows=()):
    """A window: one pane and slim bars, seen from inside only. P(s, o): point on the wall, o metres behind its face."""
    m.upright(P(s0, o), P(s1, o), z0, z1, "glass")
    k = max(1, round((s1 - s0) / step))
    w, t = 0.05, 0.05
    for i in range(k + 1):
        s = s0 + (s1 - s0) * i / k
        a, b = max(s0, s - w / 2), min(s1, s + w / 2)
        m.upright(P(a, o - t), P(b, o - t), z0, z1, SASH)
        m.upright(P(a, o), P(a, o - t), z0, z1, SASH)
        m.upright(P(b, o - t), P(b, o), z0, z1, SASH)
    for z in (z0, z1 - w, *rows):
        m.upright(P(s0, o - t * 0.8), P(s1, o - t * 0.8), z, z + w, SASH)
        m.face([(*P(s0, o - t * 0.8), z + w), (*P(s1, o - t * 0.8), z + w), (*P(s1, o), z + w), (*P(s0, o), z + w)], SASH)


def outside(area):
    """How far outside a pane of this size its one source of daylight stands. At the glass itself, what is right behind would burn out."""
    return 0.75 * math.sqrt(area / math.pi)


def daylight(B, a, b, z0, z1, n, share):
    """One source of daylight per about 8 m of glass. Its power is area times share; the field takes it as one point."""
    L = math.dist(a, b)
    k = max(1, round(L / 8))
    o = outside(L / k * (z1 - z0))
    for i in range(k):
        t = (i + 0.5) / k
        B.window((a[0] + (b[0] - a[0]) * t - n[0] * o, a[1] + (b[1] - a[1]) * t - n[1] * o, (z0 + z1) / 2), (n[0], n[1], 0), 1.0, 1.0, L / k * (z1 - z0) * share)


def perimeter(B, lv, ring, lo, hi, surf=WHITE, top=None, floor=None, open_at=(), only=None, base=BASE, shelf=True, day=True, step=1.5, flush=None, rails=(2.6, 5.2)):
    """Inner faces of the outer walls of one floor: walls with the exterior's windows, glass where the exterior has glass fronts.
    ring: the exterior outline. open_at: [(a, b, head)] door openings. only: function (p, q) -> bool, edges to draw.
    flush: function (p, q) -> bool, edges without a wall, where the floor runs to the outline.
    Returns the inner outline."""
    m = B.m
    top = hi if top is None else top
    r = ccw(ring)
    n_ = len(r)
    E = []
    for i, p in enumerate(r):
        q = r[(i + 1) % n_]
        d, n, L = _line(p, q)
        fronts = []
        for g in F.X["glazedFronts"]:
            if g["h"] <= lo + 1.5 <= g["h"] + g["height"] and g["kind"] != "skylight":
                s = _on_edge(p, d, n, L, g["a"], g["b"], 0.42)          # 0.35 missed the glass at the sail's north side by 5 mm
                if s:
                    fronts.append(s)
        glass = sum(b - a for a, b in fronts) > 0.6 * L
        E.append(dict(p=p, q=q, d=d, n=n, L=L, fronts=fronts, glass=glass, o=0.0 if flush and flush(p, q) else 0.12 if glass else F.WALL))
    # inner corners
    for i, e in enumerate(E):
        f = E[(i + 1) % n_]
        a, b = (e["p"][0] + e["n"][0] * e["o"], e["p"][1] + e["n"][1] * e["o"]), (f["p"][0] + f["n"][0] * f["o"], f["p"][1] + f["n"][1] * f["o"])
        c = e["d"][0] * f["d"][1] - e["d"][1] * f["d"][0]
        if abs(c) < 0.08:
            e["b"] = (e["q"][0] + e["n"][0] * e["o"], e["q"][1] + e["n"][1] * e["o"])
            f["a"] = b
        else:
            t = ((b[0] - a[0]) * f["d"][1] - (b[1] - a[1]) * f["d"][0]) / c
            e["b"] = f["a"] = (a[0] + e["d"][0] * t, a[1] + e["d"][1] * t)
    inner = []
    for i, e in enumerate(E):
        inner.append(e["a"])
        if math.dist(e["b"], E[(i + 1) % n_]["a"]) > 0.02:
            inner.append(e["b"])
    for i, e in enumerate(E):
        if only and not only(e["p"], e["q"]):
            continue
        nxt = E[(i + 1) % n_]["a"]
        if math.dist(e["b"], nxt) > 0.02:
            wall(B, nxt, e["b"], lo, top, surf, t=0.1, reveal=False)
        a, b, d, n = e["a"], e["b"], e["d"], e["n"]
        L = math.dist(a, b)
        if L < 0.05 or (b[0] - a[0]) * d[0] + (b[1] - a[1]) * d[1] < 0:
            continue
        off = (a[0] - e["p"][0]) * d[0] + (a[1] - e["p"][1]) * d[1]         # start of the inner line along the outer edge
        doors = []
        for x, y, head in open_at:
            s = _on_edge(a, d, n, L, x, y, 0.75)
            if s:
                doors.append((s[0], s[1], head))
        spans = [(max(0.0, x - off), min(L, y - off)) for x, y in e["fronts"]] if e["glass"] else []
        P = lambda s: (a[0] + d[0] * s, a[1] + d[1] * s)
        for x, y in spans:
            tr = tuple(lo + t for t in rails if lo + t < top - 0.6)
            g = [(y - s1, y - s0, head) for s0, s1, head in doors if s0 > x - 0.1 and s1 < y + 0.1]
            glazing(B, P(y), P(x), floor if floor is not None else lo, top, step=step, transoms=tr, frame=FRAME, w=0.06, d=0.12, gaps=g)
            if day:
                daylight(B, P(x), P(y), lo + 0.2, top, n, 0.45)
        solid = [(0.0, L)]
        for x, y in spans:
            solid = [t for s0, s1 in solid for t in ((s0, min(s1, x)), (max(s0, y), s1)) if t[1] - t[0] > 0.05]
        for x, y in solid:
            gaps, wins = [], []
            for w in F.X["windows"]:
                if str(w["floor"]) != lv or w["h"] < lo or w["h"] > top:
                    continue
                s = _on_edge(e["p"], d, n, e["L"], w["a"], w["b"], 0.6)
                if not s:
                    continue
                s0, s1 = max(x + 0.02, s[0] - off), min(y - 0.02, s[1] - off)
                if s1 - s0 > 0.2:
                    z1 = min(top - 0.03, w["h"] + w["height"])
                    gaps.append(Gap(y - s1, y - s0, w["h"], z1))
                    wins.append((y - s1, y - s0, w["h"], z1))
            for s0, s1, head in doors:
                if s0 > x - 0.1 and s1 < y + 0.1:
                    gaps.append(Gap(y - s1, y - s0, lo, head))
            wall(B, P(y), P(x), lo, top, surf, gaps, t=0.36, base=base, floor=floor)
            spare = 0.0                                     # tiny windows add their light to the next one
            Q = lambda s, o=0.0: (P(y)[0] - d[0] * s - n[0] * o, P(y)[1] - d[1] * s - n[1] * o)
            for s0, s1, z0, z1 in wins:
                tall = z1 - z0 > 1.5
                sash(m, Q, s0, s1, z0, z1, 0.30, rows=((z0 + 0.64, z0 + 1.23) if tall and s1 - s0 > 4 else ()))
                if tall and s1 - s0 > 4 and shelf:                          # the metal band across the slot windows, as a light shelf
                    c = [Q(s0, 0.28), Q(s1, 0.28), Q(s1, -0.12), Q(s0, -0.12)]
                    m.face([(*c[3], z0 + 0.69), (*c[2], z0 + 0.69), (*c[2], z0 + 1.23), (*c[3], z0 + 1.23)], SASH)
                    m.face([(*c[3], z0 + 1.23), (*c[2], z0 + 1.23), (*c[1], z0 + 1.23), (*c[0], z0 + 1.23)], SASH)
                    m.face([(*c[0], z0 + 0.69), (*c[1], z0 + 0.69), (*c[2], z0 + 0.69), (*c[3], z0 + 0.69)], SASH)
                area = (s1 - s0) * (z1 - z0)
                if day and area + spare > 1.2:
                    daylight(B, Q(s1, 0), Q(s0, 0), z0, z1, n, 0.55 * (area + spare) / area)
                    spare = 0.0
                elif day:
                    spare += area
    return inner


# ------------------------------------------------------------------------------------------------------- small parts
def ring_of(u0, v0, u1, v1):
    return rect(min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1))


def solid_box(B, u0, v0, u1, v1, lo, hi, surf, skip="B", top=None):
    B.m.box(u0, v0, lo, u1, v1, hi, surf, skip=skip, top=top)
    B.block(ring_of(u0, v0, u1, v1), lo - 0.2, hi)


def core(B, box, lo, hi, surf=WHITE, doors=(), skip="", base=BASE, name="core"):
    """A closed block with walls all round. doors: [(side, s, width, name)], side S E N W, s along it from the low end."""
    u0, v0, u1, v1 = box
    c = {"S": ((u0, v0), (u1, v0)), "E": ((u1, v0), (u1, v1)), "N": ((u1, v1), (u0, v1)), "W": ((u0, v1), (u0, v0))}
    for k, (a, b) in c.items():
        if k in skip:
            continue
        L = math.dist(a, b)
        here = [(s if k in "SE" else L - s - w, w, n) for side, s, w, n in doors if side == k]
        wall(B, a, b, lo, hi, surf, [Gap(s, s + w, lo, lo + 2.14) for s, w, n in here], t=0.12, base=base)
        d = along(a, b)[0]
        for i, (s, w, n) in enumerate(here):
            door_shut(B, "%s.%s%s%d" % (name, k.lower(), B.level, i), (a[0] + d[0] * s, a[1] + d[1] * s), (a[0] + d[0] * (s + w), a[1] + d[1] * (s + w)), lo, 2.14, "closed", name=n,
                      surf=("oak", "#d9a877"), frame=("satin", "#8a8f8f"))


def post(B, ring, lo, hi):
    """Stops bodies but not light: light cells whose middle falls into a column would turn the ceiling around it black."""
    for a, b in zip(ring, ring[1:] + ring[:1]):
        B.stop(a, b, lo, hi, clear=True)


def column(B, u, v, lo, hi, w=0.76, surf=WHITE, block=True):
    B.m.box(u - w / 2, v - w / 2, lo, u + w / 2, v + w / 2, hi, surf, skip="TB")
    if block:
        post(B, ring_of(u - w / 2, v - w / 2, u + w / 2, v + w / 2), lo - 0.2, hi)


def wood_column(B, u, v, lo, hi, r=0.72, collar=1.08, face=None, veneer=None, wood=VENEER, head=0.38, strip=None):
    """The round columns of the ground floor: honey veneer over a polished steel foot, a glowing slot on the hall side. [photo]"""
    m = B.m
    top = veneer or min(hi - 0.25, lo + 4.75)
    m.cyl((u, v, lo), (u, v, lo + collar), r + 0.02, STEEL, 28)
    m.cyl((u, v, lo + collar), (u, v, lo + collar + 0.012), r + 0.02, STEEL, 28, caps=True)
    m.cyl((u, v, lo + collar + 0.012), (u, v, top), r, wood, 28)
    m.cyl((u, v, top - 0.001), (u, v, top), r, wood, 28, caps=True)
    if hi > top + 0.02:
        m.box(u - head, v - head, top, u + head, v + head, hi, WHITE, skip="B")
    if strip:                                               # a dark strip up one side [video]
        a = math.atan2(strip[1], strip[0])
        q = [(u + (r + 0.006) * math.cos(a + s), v + (r + 0.006) * math.sin(a + s)) for s in (-0.24, 0.0, 0.24)]
        for p0, p1 in zip(q, q[1:]):
            m.upright(p0, p1, lo + collar + 0.02, top, DARK)
    if face:
        a = math.atan2(face[1], face[0])
        e = 0.03 / r
        q = [(u + (r + 0.004) * math.cos(a + s), v + (r + 0.004) * math.sin(a + s)) for s in (-e, e)]
        m.upright(q[0], q[1], lo + collar + 0.05, top - 0.05, "lamp_soft")
    post(B, [(u + r * math.cos(t * math.pi / 5), v + r * math.sin(t * math.pi / 5)) for t in range(10)], lo - 0.2, hi)


def lamp_row(B, a, b, h, w=0.14, lm=3200, k=3700, surf="lamp", gap=0.0, every=6.2, kind="panel", dash=None):
    """A line of light set into a ceiling. The light field gets one source per `every` metres, not one per tube."""
    m = B.m
    d, n, L = along(a, b)
    parts = max(1, math.ceil(L / 11)) if not dash else max(1, round(L / dash[1]))      # dash: (length of a lamp, from lamp to lamp)
    if dash:
        gap = L / parts - min(dash[0], L / parts)
    for i in range(parts):
        s0, s1 = L * i / parts + gap / 2, L * (i + 1) / parts - gap / 2
        c = [(a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o, h - 0.004) for s, o in ((s0, w / 2), (s1, w / 2), (s1, -w / 2), (s0, -w / 2))]
        m.face(c, surf)
    k_ = max(1, round(L / every))
    for i in range(k_):
        s = L * (i + 0.5) / k_
        B.light(kind, (a[0] + d[0] * s, a[1] + d[1] * s, h + ABOVE), lm * EYE * L / k_ / 1.2, k)


def spot_lamp(B, u, v, h, lm=1500, k=3200, light=True, r=0.09):
    B.m.face([(u + r * math.cos(-t * math.pi / 5), v + r * math.sin(-t * math.pi / 5), h - 0.004) for t in range(10)], "lamp")
    if light:
        B.light("down", (u, v, h + ABOVE), lm * EYE, k)


# ------------------------------------------------------------------------------------------------------- gallery edges
def beam(B, a, b, h, depth=0.98, w=0.55, surf=WHITE, inside=True):
    """The deep white beam under a floor's edge. a -> b has the void on its right-hand side."""
    m = B.m
    d, n, L = along(a, b)
    a2, b2 = (a[0] + n[0] * w, a[1] + n[1] * w), (b[0] + n[0] * w, b[1] + n[1] * w)
    m.upright(a, b, h - depth, h + 0.03, surf, grain=(d[0], d[1], 0))
    m.face([(*a2, h - depth), (*b2, h - depth), (*b, h - depth), (*a, h - depth)], surf)
    if inside:
        m.upright(b2, a2, h - depth, h - 0.4, surf)


def band_edge(B, a, b, h, joint=2.45, light=True):
    """Floor edge with the red-brown veneer band, a strip of glass on top and a line of light under the beam. [photo]"""
    m = B.m
    beam(B, a, b, h)
    d, n, L = along(a, b)
    P = lambda s, o: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
    t0, t1 = h + 0.06, h + 1.02
    frame_bar(m, P, 0.0, L, t0, t1, -0.05, 0.03, CHERRY)
    k = max(1, round(L / joint))
    for i in range(1, k):
        s = L * i / k
        frame_bar(m, P, s - 0.02, s + 0.02, t0 + 0.45, t1 + 0.16, -0.075, -0.045, STEEL)
    m.upright(P(0, 0.0), P(L, 0.0), t1, h + 1.36, "glass")
    m.upright(P(L, 0.03), P(0, 0.03), h, t0 + 0.02, WHITE)
    B.stop(a, b, h - 0.98, t1)
    B.stop(a, b, t1, h + 1.36, clear=True)
    if light:
        z = h - 1.0
        m.face([(*P(0.4, 0.30), z), (*P(L - 0.4, 0.30), z), (*P(L - 0.4, 0.14), z), (*P(0.4, 0.14), z)], "lamp")
        for i in range(max(1, round(L / 4.9))):
            s = L * (i + 0.5) / max(1, round(L / 4.9))
            B.light("panel", (*P(s, 0.05), z - 0.08), 4200 * EYE, 3800)


def glass_edge(B, a, b, h, post=1.5, step=1.2, full=None):
    """Floor edge with a glass guard on tall steel posts (the campus end of the atrium). full: height of a glass wall above. [photo]"""
    m = B.m
    beam(B, a, b, h)
    d, n, L = along(a, b)
    P = lambda s, o: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
    k = max(1, round(L / step))
    for i in range(k + 1):
        s = min(max(L * i / k, 0.05), L - 0.05)
        m.cyl((*P(s, 0.16), h), (*P(s, 0.16), h + post), 0.026, STEEL, 8, caps=True)
    m.upright(P(0, 0.06), P(L, 0.06), h + 0.04, h + (full or 1.2), "glass")
    frame_bar(m, P, 0, L, h, h + 0.05, 0.03, 0.09, STEEL)
    m.cyl((*P(0, 0.2), h + 1.05), (*P(L, 0.2), h + 1.05), 0.022, STEEL, 8)
    B.stop(a, b, h - 0.98, h + 0.05)
    B.stop(a, b, h + 0.05, h + (full or post), clear=True)


def guard(B, path, h, **o):
    """Glass guard with a wood handrail round an opening in a floor. [photo of the lift lobby]"""
    railing(B, [(p[0], p[1], h) for p in path], wood=VENEER, **{"step": 1.6, **o})


# --------------------------------------------------------------------------------------------------------- escalators
TAN = math.tan(math.radians(30))
FLAT = 1.05
LANE = 0.55                             # half the width one can stand on


def escalator(B, id, v, h0, h1, u1, pit=None, floor_to=1e9):
    """One escalator rising along +u; u1: end of its upper landing plate. It stands still: a stair to climb. pit: floor under it.
    floor_to: where that floor ends (from there on people come up from below)."""
    m = B.m
    rise = h1 - h0
    ub = u1 - FLAT                                          # top of the slope
    ua = ub - rise / TAN                                    # foot of the slope
    u0 = ua - FLAT
    z = lambda u: h0 if u <= ua else h1 if u >= ub else h0 + (u - ua) * TAN
    # comb plates and steps
    for x0, x1, h in ((u0, ua, h0), (ub, u1, h1)):
        m.flat(rect(x0, v - LANE, x1, v + LANE), h + 0.004, ("steel", "#8f9396"), grain=(1, 0, 0))
    n = round(rise / 0.2)
    for i in range(n):
        a, b = ua + (ub - ua) * i / n, ua + (ub - ua) * (i + 1) / n
        ha, hb = h0 + rise * i / n, h0 + rise * (i + 1) / n
        m.face([(a, v + LANE, ha), (a, v - LANE, ha), (a, v - LANE, hb), (a, v + LANE, hb)], ("steel", "#55595c"))
        m.face([(a, v - LANE, hb), (b, v - LANE, hb), (b, v + LANE, hb), (a, v + LANE, hb)], ("steel", "#6a6e71"), grain=(1, 0, 0))
        m.face([(a, v - LANE, hb + 0.002), (a + 0.03, v - LANE, hb + 0.002), (a + 0.03, v + LANE, hb + 0.002), (a, v + LANE, hb + 0.002)], ("satin", "#c9a72c"))
    # skirts, glass, handrails on both sides
    line = [(u0 + 0.35, h0), (ua, h0), (ub, h1), (u1 - 0.35, h1)]
    for sg in (-1, 1):
        a, b = v + sg * LANE, v + sg * (LANE + 0.20)
        for (x0, z0), (x1, z1) in zip(line, line[1:]):
            q = [(x0, a, z0), (x1, a, z1), (x1, a, z1 + 0.22), (x0, a, z0 + 0.22)]
            m.face(q[::-1] if sg < 0 else q, STEEL, grain=(x1 - x0, 0, z1 - z0))      # inner skirt, seen from the steps
            m.face([(x0, a, z0 + 0.22), (x1, a, z1 + 0.22), (x1, b, z1 + 0.22), (x0, b, z0 + 0.22)][::1 if sg > 0 else -1], ("steel", "#a9adb0"), grain=(x1 - x0, 0, z1 - z0))
            g = v + sg * (LANE + 0.10)
            m.face([(x0, g, z0 + 0.22), (x1, g, z1 + 0.22), (x1, g, z1 + 0.93), (x0, g, z0 + 0.93)], "glass")
        g = v + sg * (LANE + 0.10)
        top = [(x, g, y + 0.98) for x, y in line]
        nose = [(line[0][0] - 0.32, g, h0 + 0.62), (line[0][0] - 0.22, g, h0 + 0.88)]
        tail = [(line[-1][0] + 0.22, g, h1 + 0.88), (line[-1][0] + 0.32, g, h1 + 0.62)]
        m.tube([(line[0][0] - 0.1, g, h0 + 0.34), *nose, *top, *tail, (line[-1][0] + 0.1, g, h1 + 0.34)], 0.042, ("rubber", "#15171a"), 8, caps=True)
        # what stops a body: short pieces that follow the slope
        k = max(1, math.ceil(rise / 0.6))
        e = v + sg * (LANE + 0.02)
        B.stop((u0 + 0.05, e), (ua, e), h0 - 0.2, h0 + 1.0, clear=True)
        B.stop((ub, e), (u1 - 0.05, e), h1 - 0.9, h1 + 1.0, clear=True)
        for i in range(k):
            x0, x1 = ua + (ub - ua) * i / k, ua + (ub - ua) * (i + 1) / k
            B.stop((x0, e), (x1, e), z(x0) - 0.35, z(x1) + 0.95, clear=True)
    # the polished steel body
    deep = 1.02
    foot = pit if pit is not None else h0
    uf = ua + (deep + foot - h0) / TAN
    for sg in (-1, 1):
        y = v + sg * (LANE + 0.20)
        ring = [(u0 + 0.3, y, foot), (uf, y, foot), (ub + 0.2, y, h1 - deep + 0.1), (u1 - 0.3, y, h1 - deep + 0.1), (u1 - 0.3, y, h1 + 0.22), (ub, y, h1 + 0.22), (ua, y, h0 + 0.22), (u0 + 0.3, y, h0 + 0.22)]
        m.face(ring if sg < 0 else ring[::-1], ("steel", "#b9bdc0"), grain=(ub - ua, 0, rise))
    y0, y1 = v - LANE - 0.2, v + LANE + 0.2
    m.face([(uf, y1, foot), (ub + 0.2, y1, h1 - deep + 0.1), (ub + 0.2, y0, h1 - deep + 0.1), (uf, y0, foot)], ("paint", "#b4b8ba"), grain=(ub - ua, 0, rise))
    m.flat(rect(ub + 0.2, y0, u1 - 0.3, y1), h1 - deep + 0.1, ("paint", "#b4b8ba"), up=False)
    # walking
    B.walk(id + ".step", rect(ua, v - LANE, ub, v + LANE), slope=(ua, v, h0, ub, v, h1), riser=0.2, feel="metal")
    # too low to stand under
    for i in range(6):
        lim = min(ub, floor_to, ua + (deep + 2.0 + foot - h0) / TAN)
        x0, x1 = ua + (lim - ua) * i / 6, ua + (lim - ua) * (i + 1) / 6
        t = z(x0) - 0.45
        if t > foot + 0.05:
            B.block(rect(x0, y0, x1, y1), foot - 0.2, t)
    return dict(u0=u0, ua=ua, ub=ub, u1=u1, y0=y0, y1=y1)


# -------------------------------------------------------------------------------------------------- the open-well stair
def stair(B, lo, hi, id, bottom=False):
    """One storey of the square stair round an open well: three flights and two corner landings; the floor itself is the fourth
    side (v0). Pale treads with three dark lines, glass and steel rails. [photo; the place is a guess]"""
    m = B.m
    u0, v0, u1, v1 = F.STAIR
    w = F.STAIR_W
    clear = (u1 - u0) - 2 * w
    n = 12 if hi - lo > 5 else 9
    r = (hi - lo) / (3 * n)
    tread = clear / 11 if n == 12 else 0.32
    run = tread * (n - 1)
    h1, h2 = lo + n * r, lo + 2 * n * r
    va = v0 + w
    side = ("cast", "#e4dfd2")
    st = dict(step=("terrazzo_step", "#ded9c8"), side=side, waist=0.26)
    fa = flight(B, id + ".a", (u1 - w / 2, va), (0, 1), w, lo, n, r, tread, under=lo if bottom else None, **st)
    fb = flight(B, id + ".b", (u1 - w, v1 - w / 2), (-1, 0), w, h1, n, r, tread, **st)
    fc = flight(B, id + ".c", (u0 + w / 2, va + run), (0, -1), w, h2, n, r, tread, **st)
    ub = u1 - w - run
    plate(B, id + ".l1", [(u1 - w, va + run), (u1, va + run), (u1, v1), (u1 - w, v1)], h1, 0.26, ("terrazzo", "#d9d4c4"), side, bottom=side)
    l2 = [(u0, va + run), (u0 + w, va + run), (u0 + w, v1 - w), (ub, v1 - w), (ub, v1), (u0, v1)] if ub > u0 + w + 0.02 else [(u0, va + run), (u0 + w, va + run), (u0 + w, v1), (u0, v1)]
    plate(B, id + ".l2", l2, h2, 0.26, ("terrazzo", "#d9d4c4"), side, bottom=side)
    # rails round the well
    i0, i1, j0, j1 = u0 + w, u1 - w, va, v1 - w
    b = 0.06
    rail = dict(step=1.3, top=1.05)
    railing(B, [(i1 + b, j0, lo + r), (i1 + b, j0 + run, h1 + 0.03)], **rail)
    railing(B, [(i1, j1 + b, h1 + r), (i1 - run, j1 + b, h2 + 0.03)], **rail)
    railing(B, [(i0 - b, j0 + run, h2 + r), (i0 - b, j0, hi + 0.03)], **rail)
    if j0 + run < j1 - 0.05:
        railing(B, [(i1 + b, j0 + run, h1), (i1 + b, j1 + b, h1)], **rail)
        railing(B, [(ub, j1 + b, h2), (i0 - b, j1 + b, h2), (i0 - b, j0 + run, h2)], **rail)
    if bottom:                                              # nobody fits under the first landing: closed off
        s = 0.7
        k = r / tread
        lid = h1 - 0.26
        m.face([(i1, j1, lo), (i1 - s, j1, lo), (i1 - s, j1, lid + s * k), (i1, j1, lid)][::-1], CREAM)
        m.upright((i1 - s, v1), (i1 - s, j1), lo, lid + s * k, CREAM)
        m.upright((i1, j1), (u1, j1), lo, lid, CREAM)
        B.block(rect(i1 - s, j1, u1, v1), lo - 0.2, h1 - 0.45)
    return dict(h1=h1, h2=h2)


def stair_hole():
    u0, v0, u1, v1 = F.STAIR
    return rect(u0, v0 + F.STAIR_W, u1, v1)
