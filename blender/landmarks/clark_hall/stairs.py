"""White painted steel stairs that climb around both south towers to the second-floor doors, and the wall lights."""
import math

import params as P
from kit import Mirrored, lerp, lin, norm

Z = P.Z
S = P.STAIR
WHITE = "white"
PIPE = 0.017
POST = 0.05


def rail(part, path, posts=None, start=True, end=True):
    """Guard rail along a list of floor points (u, v, h): posts, a top rail and eight thin pipes, as in the photo."""
    top, n = S["rail"], S["rails"]
    if part.lod:
        for a, b in zip(path, path[1:]):
            for f in (0.35, 0.68, 1.0):
                part.beam((a[0], a[1], Z(a[2]) + top * f), (b[0], b[1], Z(b[2]) + top * f), 0.03, 0.05, "satin", col=WHITE, caps=False)
        for p in path:
            part.beam((p[0], p[1], Z(p[2])), (p[0], p[1], Z(p[2]) + top), POST, POST, "satin", col=WHITE, up=(0, 1, 0), caps=False)
        return
    pts = []
    for i, (a, b) in enumerate(zip(path, path[1:])):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        k = max(1, int(math.ceil(L / 1.95)))
        for j in range(k):
            pts.append(tuple(lerp(x, y, j / k) for x, y in zip(a, b)))
    pts.append(path[-1])
    if not start:
        pts = pts[1:]
    if not end:
        pts = pts[:-1]
    for p in pts:
        part.beam((p[0], p[1], Z(p[2]) - 0.05), (p[0], p[1], Z(p[2]) + top), POST, POST, "satin", col=WHITE, up=(0, 1, 0))
    for a, b in zip(path, path[1:]):
        for i in range(n):
            f = lerp(0.13, 1.0, i / (n - 1))
            r = PIPE if i < n - 2 else 0.024                # the top pipe and the grab rail under it are thicker
            p, q = (a[0], a[1], Z(a[2]) + top * f), (b[0], b[1], Z(b[2]) + top * f)
            part.cyl(p, q, r, "satin", n=4, col=WHITE, smooth=False)


def wall_rail(part, face, h=0.90, off=0.08):
    """Handrail on small brackets along the tower wall. face: floor points (u, v, h) on the wall, outside on the right
    of travel. It follows the upper flight, the cut corner and the lower flight."""
    nor = [norm((b[1] - a[1], -(b[0] - a[0]), 0.0)) for a, b in zip(face, face[1:])]
    pts = []
    for i, p in enumerate(face):
        a, b = nor[max(0, i - 1)], nor[min(len(nor) - 1, i)]
        q = off / (1.0 + a[0] * b[0] + a[1] * b[1])
        pts.append((p[0] + (a[0] + b[0]) * q, p[1] + (a[1] + b[1]) * q, Z(p[2]) + h))
    for a, b, n in zip(pts, pts[1:], nor):
        if part.lod:
            part.beam(a, b, 0.045, 0.045, "satin", col=WHITE, caps=False)
            continue
        part.cyl(a, b, 0.024, "satin", n=5, col=WHITE)
        L = math.dist(a, b)
        k = max(1, round(L / 1.25)) if L > 0.5 else 0
        for j in range(k):
            p = tuple(lerp(x, y, (j + 0.5) / k) for x, y in zip(a, b))
            q = (p[0] - n[0] * off, p[1] - n[1] * off, p[2] - 0.085)
            part.beam((p[0], p[1], p[2] - 0.02), q, 0.022, 0.022, "satin", col=WHITE, caps=False)
            part.beam(q, (q[0] + n[0] * 0.012, q[1] + n[1] * 0.012, q[2]), 0.07, 0.07, "satin", col=WHITE)


def flight(part, axis, a0, a1, b0, b1, h0, h1, risers):
    """Open-riser flight. axis 'u' or 'v' is the direction of travel, from a0 (height h0) to a1 (height h1);
    b0..b1 is its width."""
    n = risers
    if part.lod:
        def q(a, b, h):
            return (a, b, Z(h)) if axis == "u" else (b, a, Z(h))
        s = 1 if a1 > a0 else -1
        up = (s * (h0 - h1), 0, abs(a1 - a0)) if axis == "u" else (0, s * (h0 - h1), abs(a1 - a0))
        part.poly([q(a0, b0, h0), q(a1, b0, h1), q(a1, b1, h1), q(a0, b1, h0)], "satin", up, col=lin(WHITE, 0.38))
    else:
        for i in range(1, n):                       # treads
            a = lerp(a0, a1, (i - 1) / (n - 1))
            c = lerp(a0, a1, i / (n - 1))
            h = lerp(h0, h1, i / n)
            lo, hi = min(a, c), max(a, c)
            if axis == "u":
                part.box(lo - 0.02, hi + 0.02, b0 + 0.05, b1 - 0.05, Z(h - 0.055), Z(h), "satin", col=lin(WHITE, 0.62), skip="SN")
            else:
                part.box(b0 + 0.05, b1 - 0.05, lo - 0.02, hi + 0.02, Z(h - 0.055), Z(h), "satin", col=lin(WHITE, 0.62), skip="WE")
    for b, t in ((b0, 1), (b1, -1)):                # stringers
        w = b + t * 0.03
        p, q = ((a0, w, Z(h0) - 0.12), (a1, w, Z(h1) - 0.02)) if axis == "u" else ((w, a0, Z(h0) - 0.12), (w, a1, Z(h1) - 0.02))
        part.beam(p, q, 0.06, 0.30, "satin", col=WHITE)


def slab(part, ring, h, fascia_edges, t=0.09):
    """Landing: a deck with a deep white fascia along the listed edges. The ring runs counter-clockwise."""
    n = len(ring)
    part.poly([(p[0], p[1], Z(h)) for p in ring], "matte", (0, 0, 1), col=lin("#a9a79e", 0.8))
    part.poly([(p[0], p[1], Z(h - t)) for p in ring], "satin", (0, 0, -1), col=lin(WHITE, 0.45))
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        nr = (b[1] - a[1], -(b[0] - a[0]), 0)
        lo = h - (S["fascia"] if i in fascia_edges else t)
        part.poly([(a[0], a[1], Z(lo)), (b[0], b[1], Z(lo)), (b[0], b[1], Z(h + 0.02)), (a[0], a[1], Z(h + 0.02))], "satin", nr, col=WHITE)
        if i in fascia_edges and not part.lod:      # back of the fascia, seen from under the landing
            d = norm(nr)
            k = 0.03
            part.poly([(a[0] - d[0] * k, a[1] - d[1] * k, Z(lo)), (b[0] - d[0] * k, b[1] - d[1] * k, Z(lo)), (b[0] - d[0] * k, b[1] - d[1] * k, Z(h - t)),
                       (a[0] - d[0] * k, a[1] - d[1] * k, Z(h - t))], "satin", (-nr[0], -nr[1], 0), col=lin(WHITE, 0.5))
            part.poly([(a[0], a[1], Z(lo)), (b[0], b[1], Z(lo)), (b[0] - d[0] * k, b[1] - d[1] * k, Z(lo)), (a[0] - d[0] * k, a[1] - d[1] * k, Z(lo))], "satin",
                      (0, 0, -1), col=lin(WHITE, 0.6))


def column(part, u, v, h, ground):
    part.box(u - 0.06, u + 0.06, v - 0.06, v + 0.06, Z(ground - 0.4), Z(h), "satin", col=WHITE, skip="TB")
    if not part.lod:
        part.box(u - 0.11, u + 0.11, v - 0.11, v + 0.11, Z(ground - 0.1), Z(ground + 0.045), "satin", col=lin(WHITE, 0.85), skip="B")
        part.box(u - 0.09, u + 0.09, v - 0.09, v + 0.09, Z(h - 0.04), Z(h), "satin", col=WHITE, skip="T")


def one(part, tower_u, mid_h, ground):
    """West coordinates; the east stair goes through Mirrored."""
    part.comp = "stairs"
    u0, u1, v0, v1, hl = S["landing"]
    u1 = tower_u
    # upper landing by the second-floor door
    slab(part, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], hl, {0, 3})
    (a0, _), (a1, _) = S["flight1"]
    flight(part, "v", a0, a1, u0, u1 - 0.04, hl, mid_h, S["flight1_risers"])
    # the landing that wraps around the cut corner
    ring = [(u0 + 0.10, a1), (-38.30, -20.90), (-36.20, -23.00), (-34.50, -23.00), (-34.50, -20.86), (tower_u + P.CHAMFER, -20.86), (tower_u, -19.46), (tower_u, a1)]
    slab(part, ring, mid_h, {0, 1, 2})
    (b0, _), (b1, g) = S["flight2"]
    w0, w1 = S["flight2_v"]
    flight(part, "u", b0, b1, w0, w1, mid_h, g, S["flight2_risers"])
    e = 0.05
    rail(part, [(u0 + e, v1 - 0.03, hl), (u0 + e, v0, hl), (u0 + e, a1, mid_h), (-38.30 + e, -20.90 + 0.02, mid_h), (-36.20 + 0.02, -23.0 + e, mid_h),
                (b0, -23.0 + e, mid_h), (b1, -23.0 + e, g)])
    ch, sv = P.CHAMFER, P.SW["v0"]
    wall_rail(part, [(tower_u, v0 + 0.25, hl), (tower_u, v0, hl), (tower_u, a1, mid_h), (tower_u, sv + ch, mid_h), (tower_u + ch, sv, mid_h),
                     (b0, sv, mid_h), (b1, sv, g), (b1 + 0.3, sv, g)])
    column(part, u0 + 0.07, v0 + 0.07, hl - S["fascia"], ground)
    for u, v in ((-38.22, -19.6), (-38.18, -20.95), (-37.2, -21.93), (-36.2, -22.92), (-34.6, -22.92)):
        column(part, u, v, mid_h - S["fascia"], ground)


def wall_light(part, p, n, w=0.46):
    """Bronze box light. p: point on the wall (u, v, h); n: horizontal outward direction."""
    if part.lod:
        return
    n = norm((n[0], n[1], 0.0))
    a = (-n[1], n[0], 0.0)

    def q(s, d, z):
        return (p[0] + a[0] * s + n[0] * d, p[1] + a[1] * s + n[1] * d, Z(p[2]) + z)

    dk = lin("bronze", 0.75)
    h, d = 0.17, 0.30
    f = [q(-w / 2, 0, 0), q(w / 2, 0, 0), q(w / 2, 0, h), q(-w / 2, 0, h)]
    g = [q(-w / 2, d, 0.03), q(w / 2, d, 0.03), q(w / 2, d, h), q(-w / 2, d, h)]
    part.poly(g, "paint", n, col=dk)
    part.poly([f[3], f[2], g[2], g[3]], "paint", (0, 0, 1), col=dk)
    part.poly([f[0], f[3], g[3], g[0]], "paint", (-a[0], -a[1], 0), col=dk)
    part.poly([f[1], f[2], g[2], g[1]], "paint", a, col=dk)
    part.poly([f[0], f[1], g[1], g[0]], "paint", (0, 0, -1), col=lin("#d8d2bf", 0.8))


def lights(part, tower_u):
    part.comp = "wall lights"
    ch = P.CHAMFER
    v0 = P.SW["v0"]
    for kind, a, h in P.WALL_LIGHTS:
        if kind == "W":
            wall_light(part, (tower_u, a, h), (-1, 0))
        elif kind == "S":
            wall_light(part, (a, v0, h), (0, -1))
        else:
            wall_light(part, (tower_u + ch / 2, v0 + ch / 2, h), (-1, -1))


def build(part):
    one(part, P.SW["u0"], S["mid_h"], -0.2)
    lights(part, P.SW["u0"])
    m = Mirrored(part, P.MIRROR_U)
    east = 2 * P.MIRROR_U - P.SE["u1"]
    one(m, east, S["mid_h_east"], -0.3)
    lights(m, east)
