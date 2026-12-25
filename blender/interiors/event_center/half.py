"""One half of the building. Everything symmetric is described for the south; for the north the same calls are mirrored at v = AXIS.
A Half can be handed to the kit's parts (kit/parts.py) in place of the Interior. '@' in an id becomes s or n."""
import math

from ..kit.mesh import Mesh, dot, normal, tint_of, triangulate
from . import facts as F


class Half:
    def __init__(self, B, north):
        self.B, self.north, self.key = B, north, "n" if north else "s"
        self.m, self.into = None, None

    def id(self, s):
        return s.replace("@", self.key)

    def p(self, q):
        return (q[0], 2 * F.AXIS - q[1], *q[2:]) if self.north else tuple(q)

    def zone(self, id, **k):
        self.flush()
        self.into = self.B.zone(self.id(id), **k)
        self.m = Mesh() if self.north else self.into
        return self.m

    def on(self, level):
        return self.B.on(level)

    @property
    def h(self):
        return self.B.h

    def flush(self):
        if self.north and self.m is not None:
            for k, b in self.m.b.items():
                t = self.into.b[k]
                for p, n, uv, st, tt, tri, ch in zip(b.p, b.n, b.uv, b.st, b.t, b.i, b.charts):
                    p, n = p.copy(), n.copy()
                    p[:, 1] = 2 * F.AXIS - p[:, 1]
                    n[:, 1] *= -1
                    t.add(p, n, uv, st, tt[0], (tri - ch[0])[:, ::-1])
            self.m = Mesh()

    # ---- data
    def walk(self, id, ring, h=None, slope=None, holes=None, riser=None, feel="stone"):
        if slope:
            slope = (*self.p(slope[:2]), slope[2], *self.p(slope[3:5]), slope[5])
        self.B.walk(self.id(id), [self.p(q) for q in ring], h, slope, [[self.p(q) for q in r] for r in holes] if holes else None, riser, feel)

    def stop(self, a, b, lo, hi, clear=False):
        self.B.stop(self.p(a[:2]), self.p(b[:2]), lo, hi, clear)

    def stops(self, path, lo, hi, closed=False, clear=False):
        self.B.stops([self.p(q[:2]) for q in path], lo, hi, closed, clear)

    def block(self, ring, lo, hi):
        self.B.block([self.p(q) for q in ring], lo, hi)

    def room(self, id, use, ring, lo, hi, name=None, level=None, zone=None, seats=None):
        self.B.room(self.id(id), use, [self.p(q) for q in ring], lo, hi, name, level, self.id(zone) if zone else None, seats)

    def door(self, id, kind, a, b, h, height, out, room, frm=None, outside=False, **k):
        a, b = (self.p(b), self.p(a)) if self.north else (a, b)
        self.B.door(self.id(id), kind, a, b, h, height, (out[0], -out[1] if self.north else out[1]), self.id(room), self.id(frm) if frm else None, outside, **k)

    def light(self, kind, p, lm, k=3500, q=None):
        self.B.light(kind, self.p(p), lm, k, self.p(q) if q else None)

    def prop(self, item, u, v, h=None, yaw=0.0, tint=None):
        self.B.prop(item, *self.p((u, v)), h, -yaw if self.north else yaw, tint)

    def spot(self, id, kind, u, v, yaw, room, h=None, seat=None, of=None, n=None):
        self.B.spot(self.id(id), kind, *self.p((u, v)), -yaw if self.north else yaw, self.id(room), h, seat, self.id(of) if of else None, n)

    # ---- lettering is not mirrored
    def text(self, a, b, z, height, words, surf, middle=True, out=0.012):
        a, b = (self.p(b), self.p(a)) if self.north else (a, b)
        text(self.into, a, b, z, height, words, surf, middle, out)


def turn(m, pts, to, surf, **k):
    """A face turned so that it is seen from the direction `to`."""
    m.face(pts if dot(normal(pts), to) >= 0 else pts[::-1], surf, **k)


def polys(m, rings, at, n, surf):
    """Flat shapes with holes. rings: [(outline, holes), ...] in the plane; at(x, y) -> 3D point."""
    for ring, holes in rings:
        q, tri = triangulate(ring, holes)
        P = [at(*p) for p in q]
        a, b, c = (P[i] for i in tri[0])
        flip = dot(normal([a, b, c]), n) < 0
        m._bucket(surf).add(P, n, q, q, tint_of(surf), [t[::-1] for t in tri] if flip else tri)


_glyphs = {}


def lettering(words):
    """Outlines of a line of text, capital height 1: [(outline, holes), ...] and its width. Plain bold sans (DejaVu, free licence)."""
    if words not in _glyphs:
        from matplotlib.font_manager import FontProperties
        from matplotlib.path import Path
        from matplotlib.textpath import TextPath
        path = TextPath((0, 0), words, size=1.0, prop=FontProperties(family="DejaVu Sans", weight="bold"))
        loops = []
        for q in path.to_polygons(closed_only=True):
            q = [tuple(p) for p in q[:-1]]
            keep = [p for i, p in enumerate(q) if math.dist(p, q[i - 1]) > 0.02]
            if len(keep) > 2:
                loops.append(keep)
        top = 0.729                                     # capital height of this font at size 1
        loops = [[(x / top, y / top) for x, y in q] for q in loops]
        solid = [q for q in loops if not any(o is not q and Path(o).contains_point(q[0]) for o in loops)]
        out = [(s, [q for q in loops if q is not s and Path(s).contains_point(q[0])]) for s in solid]
        _glyphs[words] = out, max(x for q in loops for x, _ in q)
    return _glyphs[words]


def text(m, a, b, z, height, words, surf, middle=True, out=0.012):
    """Letters `height` high on the wall a -> b, seen from its right-hand side, feet at z."""
    L = math.dist(a[:2], b[:2])
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (d[1], -d[0], 0.0)
    shapes, w = lettering(words)
    s0 = (L - w * height) / 2 if middle else 0.0
    polys(m, shapes, lambda x, y: (a[0] + d[0] * (s0 + x * height) + n[0] * out, a[1] + d[1] * (s0 + x * height) + n[1] * out, z + y * height), n, surf)


def disc(m, c, d, n, r0, r1, surf, seg=20, off=0.0):
    """A flat ring (r0 = 0: a disc) on an upright wall. d: direction along the wall, n: towards the eye."""
    P = lambda r, w: (c[0] + d[0] * r * math.cos(w) + n[0] * off, c[1] + d[1] * r * math.cos(w) + n[1] * off, c[2] + r * math.sin(w))
    for i in range(seg):
        a, b = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
        turn(m, [P(r0, a), P(r1, a), P(r1, b), P(r0, b)] if r0 > 0 else [P(0, 0), P(r1, a), P(r1, b)], (*n[:2], 0), surf)
