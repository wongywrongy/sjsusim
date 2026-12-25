"""Plane geometry for the nav builder. Pure standard library.

Points are (x, z) tuples in world meters: +X east, -Z north. Seen from above with north up, z grows
downward, so the RIGHT of a direction (dx, dz) is (-dz, dx), and a positive offset means "to the right".
"""
import math

EPS = 1e-9


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def unit(a, b):
    d = dist(a, b)
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d) if d > EPS else (0.0, 0.0)


def bearing(dx, dz):
    """Compass bearing of a direction in degrees: 0 = north, 90 = east."""
    return math.degrees(math.atan2(dx, -dz)) % 360.0


def from_bearing(deg):
    a = math.radians(deg)
    return (math.sin(a), -math.cos(a))


def angle_diff(a, b):
    """Signed turn from bearing a to bearing b, -180..180. Positive = to the right (clockwise)."""
    return (b - a + 180.0) % 360.0 - 180.0


# ---------- polylines ----------

def length(pts):
    return sum(dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def clean(pts, tol=0.02):
    """Drops points that repeat the one before."""
    out = [pts[0]]
    for p in pts[1:]:
        if dist(p, out[-1]) > tol:
            out.append(p)
    if len(out) == 1 and len(pts) > 1:
        out.append(pts[-1])
    return out


def at(pts, s):
    """Point at distance s along the line (clamped)."""
    if s <= 0:
        return pts[0]
    for i in range(len(pts) - 1):
        d = dist(pts[i], pts[i + 1])
        if s <= d and d > EPS:
            return lerp(pts[i], pts[i + 1], s / d)
        s -= d
    return pts[-1]


def heading(pts, s, span=1.0):
    """Unit direction of travel around distance s, averaged over `span` meters."""
    L = length(pts)
    a = at(pts, max(0.0, min(s - span / 2, L - span)))
    b = at(pts, min(L, max(s + span / 2, span)))
    return unit(a, b)


def cut(pts, s0, s1):
    """The part of the line between distances s0 and s1."""
    L = length(pts)
    s0 = max(0.0, min(L, s0))
    s1 = max(s0, min(L, s1))
    out = [at(pts, s0)]
    s = 0.0
    for i in range(1, len(pts) - 1):
        s += dist(pts[i - 1], pts[i])
        if s0 + 0.01 < s < s1 - 0.01:
            out.append(pts[i])
    out.append(at(pts, s1))
    return out


def offset(pts, d):
    """Parallel line, d meters to the right (negative = left). Mitred joins."""
    if abs(d) < EPS:
        return list(pts)
    pts = clean(pts, 0.05)
    n = len(pts)
    dirs = [unit(pts[i], pts[i + 1]) for i in range(n - 1)]
    out = []
    for i in range(n):
        a = dirs[max(0, i - 1)]
        b = dirs[min(n - 2, i)]
        mx, mz = a[0] + b[0], a[1] + b[1]
        m = math.hypot(mx, mz)
        if m < 0.2:
            mx, mz, m = b[0], b[1], 1.0
        mx, mz = mx / m, mz / m
        cos = max(0.5, mx * b[0] + mz * b[1])
        out.append((pts[i][0] - mz * d / cos, pts[i][1] + mx * d / cos))
    # a tight bend offset to its inside can fold back on itself: drop the points that run backwards
    keep = [out[0]]
    for i in range(1, n):
        v = (out[i][0] - keep[-1][0], out[i][1] - keep[-1][1])
        if v[0] * dirs[i - 1][0] + v[1] * dirs[i - 1][1] > 0 or i == n - 1:
            keep.append(out[i])
    return keep


def simplify(pts, tol):
    """Douglas-Peucker."""
    if len(pts) < 3:
        return list(pts)
    a, b = pts[0], pts[-1]
    worst, at_i = -1.0, 0
    for i in range(1, len(pts) - 1):
        d = seg_dist(pts[i], a, b)[0]
        if d > worst:
            worst, at_i = d, i
    if worst <= tol:
        return [a, b]
    return simplify(pts[:at_i + 1], tol)[:-1] + simplify(pts[at_i:], tol)


def seg_dist(p, a, b):
    """(distance, t) of p to segment ab, t in 0..1."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dz * dz
    t = 0.0 if L2 < EPS else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / L2))
    return math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dz * t), t


def nearest(pts, p):
    """(distance, s, point) of the closest place on the line to p."""
    best = (math.inf, 0.0, pts[0])
    s = 0.0
    for i in range(len(pts) - 1):
        d, t = seg_dist(p, pts[i], pts[i + 1])
        seg = dist(pts[i], pts[i + 1])
        if d < best[0] - 1e-12:
            best = (d, s + seg * t, lerp(pts[i], pts[i + 1], t))
        s += seg
    return best


def seg_cross(a, b, c, d):
    """(t on ab, u on cd) where the segments cross, or None."""
    rx, rz = b[0] - a[0], b[1] - a[1]
    sx, sz = d[0] - c[0], d[1] - c[1]
    den = rx * sz - rz * sx
    if abs(den) < 1e-12:
        return None
    t = ((c[0] - a[0]) * sz - (c[1] - a[1]) * sx) / den
    u = ((c[0] - a[0]) * rz - (c[1] - a[1]) * rx) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return t, u
    return None


def crossings(p, q):
    """Distances along p where line p crosses line q, sorted."""
    out = []
    s = 0.0
    for i in range(len(p) - 1):
        d = dist(p[i], p[i + 1])
        ax0, ax1 = sorted((p[i][0], p[i + 1][0]))
        az0, az1 = sorted((p[i][1], p[i + 1][1]))
        for j in range(len(q) - 1):
            c, e = q[j], q[j + 1]
            if max(c[0], e[0]) < ax0 - 0.01 or min(c[0], e[0]) > ax1 + 0.01:
                continue
            if max(c[1], e[1]) < az0 - 0.01 or min(c[1], e[1]) > az1 + 0.01:
                continue
            hit = seg_cross(p[i], p[i + 1], c, e)
            if hit:
                out.append(s + d * hit[0])
        s += d
    out.sort()
    return [v for i, v in enumerate(out) if i == 0 or v - out[i - 1] > 0.02]


def curve(a, da, b, db, step=1.4):
    """Smooth path from a (leaving along da) to b (arriving along db)."""
    d = dist(a, b)
    if d < 0.3:
        return [a, b]
    # where the two headings meet, if they do in front of a and behind b
    den = da[0] * db[1] - da[1] * db[0]
    ka = kb = d * 0.4
    if abs(den) > 0.12:
        rx, rz = b[0] - a[0], b[1] - a[1]
        t = (rx * db[1] - rz * db[0]) / den
        u = (rx * da[1] - rz * da[0]) / den
        if t > 0.2 and u < -0.2:
            # 0.5523 turns two tangents of equal length into a quarter circle
            ka, kb = min(t, 1.6 * d) * 0.58, min(-u, 1.6 * d) * 0.58
    c1 = (a[0] + da[0] * ka, a[1] + da[1] * ka)
    c2 = (b[0] - db[0] * kb, b[1] - db[1] * kb)
    n = max(4, int(math.ceil(d * 1.2 / step)))
    out = []
    for i in range(n + 1):
        t = i / n
        k0, k1, k2, k3 = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
        out.append((k0 * a[0] + k1 * c1[0] + k2 * c2[0] + k3 * b[0], k0 * a[1] + k1 * c1[1] + k2 * c2[1] + k3 * b[1]))
    return simplify(out, 0.03)


# ---------- polygons ----------

def in_ring(p, ring):
    x, z = p
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, zi = ring[i]
        xj, zj = ring[j]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            inside = not inside
        j = i
    return inside


def in_poly(p, rings):
    """rings[0] is the outside, the rest are holes."""
    return in_ring(p, rings[0]) and not any(in_ring(p, h) for h in rings[1:])


def ring_dist(p, ring):
    """(distance, index of the edge, t) to the closest edge of a closed ring."""
    best = (math.inf, 0, 0.0)
    n = len(ring)
    for i in range(n):
        d, t = seg_dist(p, ring[i], ring[(i + 1) % n])
        if d < best[0] - 1e-12:
            best = (d, i, t)
    return best


def area(ring):
    """Signed area: negative when the ring runs counter-clockwise seen from above with north up."""
    s = 0.0
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        s += a[0] * b[1] - b[0] * a[1]
    return s / 2


def bounds(pts):
    xs = [p[0] for p in pts]
    zs = [p[1] for p in pts]
    return min(xs), min(zs), max(xs), max(zs)


class Grid:
    """Finds the boxes near a place. add(key, box), then near(box)."""

    def __init__(self, cell=20.0):
        self.cell = cell
        self.cells = {}

    def _span(self, box):
        c = self.cell
        for i in range(int(math.floor(box[0] / c)), int(math.floor(box[2] / c)) + 1):
            for j in range(int(math.floor(box[1] / c)), int(math.floor(box[3] / c)) + 1):
                yield (i, j)

    def add(self, key, box):
        for c in self._span(box):
            self.cells.setdefault(c, []).append(key)

    def near(self, box):
        seen = {}
        for c in self._span(box):
            for k in self.cells.get(c, ()):
                seen[k] = True
        return list(seen)


def grow(box, m):
    return (box[0] - m, box[1] - m, box[2] + m, box[3] + m)


class Obstacles:
    """Building footprints, asked: does this line run through one?"""

    def __init__(self, buildings):
        self.items = {b["id"]: b for b in buildings}
        self.grid = Grid(25.0)
        for b in buildings:
            for poly in b["polys"]:
                self.grid.add(b["id"], bounds(poly[0]))

    def at(self, p):
        """Id of the building p stands in, or None."""
        for k in self.grid.near((p[0], p[1], p[0], p[1])):
            if any(in_poly(p, poly) for poly in self.items[k]["polys"]):
                return k
        return None

    def spans(self, pts):
        """[(s0, s1, building id)] of the parts of a line that lie inside buildings."""
        out = []
        for k in sorted(self.grid.near(bounds(pts))):
            for poly in self.items[k]["polys"]:
                cuts = [0.0]
                for ring in poly:
                    cuts += crossings(pts, ring + [ring[0]])
                cuts.append(length(pts))
                cuts.sort()
                for a, b in zip(cuts, cuts[1:]):
                    if b - a <= 0.05:
                        continue
                    mid = at(pts, (a + b) / 2)
                    # a line drawn exactly on the outline runs beside the building, not through it
                    if in_poly(mid, poly) and min(ring_dist(mid, ring)[0] for ring in poly) > 0.12:
                        if out and out[-1][2] == k and a - out[-1][1] < 0.05:
                            out[-1] = (out[-1][0], b, k)
                        else:
                            out.append((a, b, k))
        out.sort()
        return out

    def inside_length(self, pts, skip=()):
        return sum(b - a for a, b, k in self.spans(pts) if k not in skip)
