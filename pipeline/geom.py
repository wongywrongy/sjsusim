"""Small pure-Python 2D geometry helpers for the pipeline (no dependencies).

All rings are lists of (x, z) in the world frame: +X east, -Z north.
"Counter-clockwise seen from above" therefore means counter-clockwise in
(east, north) = (x, -z), i.e. the plain shoelace sum over (x, z) is NEGATIVE.
"""
import math


def area_ccw_up(ring):
    """Signed area, positive when the ring is counter-clockwise seen from above (+Y)."""
    s = 0.0
    n = len(ring)
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        s += x0 * z1 - x1 * z0
    return -0.5 * s


def clean_ring(points):
    """Drop the closing vertex and consecutive duplicates. Returns a list of tuples."""
    out = []
    for p in points:
        p = (p[0], p[1])
        if not out or p != out[-1]:
            out.append(p)
    while len(out) > 1 and out[0] == out[-1]:
        out.pop()
    return out


def clean_line(points):
    """Drop consecutive duplicates of an open polyline (keeps a repeated closing point)."""
    out = []
    for p in points:
        p = (p[0], p[1])
        if not out or p != out[-1]:
            out.append(p)
    return out


def orient(ring, ccw_up=True):
    a = area_ccw_up(ring)
    if (a > 0) != ccw_up:
        return list(reversed(ring))
    return list(ring)


def bbox(ring):
    xs = [p[0] for p in ring]
    zs = [p[1] for p in ring]
    return (min(xs), min(zs), max(xs), max(zs))


def bbox_overlap(a, b):
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def point_in_ring(x, z, ring):
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, zi = ring[i]
        xj, zj = ring[j]
        if (zi > z) != (zj > z):
            if x < (xj - xi) * (z - zi) / (zj - zi) + xi:
                inside = not inside
        j = i
    return inside


def point_in_polygon(x, z, poly):
    """poly = {"outer": ring, "holes": [ring, ...]}"""
    if not point_in_ring(x, z, poly["outer"]):
        return False
    for h in poly.get("holes") or ():
        if point_in_ring(x, z, h):
            return False
    return True


def point_in_polygons(x, z, polys):
    return any(point_in_polygon(x, z, p) for p in polys)


def ring_centroid_area(ring):
    """(cx, cz, unsigned area) of a simple ring."""
    a = 0.0
    cx = 0.0
    cz = 0.0
    n = len(ring)
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        w = x0 * z1 - x1 * z0
        a += w
        cx += (x0 + x1) * w
        cz += (z0 + z1) * w
    if abs(a) < 1e-12:
        xs = [p[0] for p in ring]
        zs = [p[1] for p in ring]
        return (sum(xs) / len(xs), sum(zs) / len(zs), 0.0)
    return (cx / (3.0 * a), cz / (3.0 * a), abs(a) * 0.5)


def polygon_area(poly):
    a = abs(area_ccw_up(poly["outer"]))
    for h in poly.get("holes") or ():
        a -= abs(area_ccw_up(h))
    return a


def polygons_area(polys):
    return sum(polygon_area(p) for p in polys)


def polygons_centroid(polys):
    """Area-weighted centroid of a set of polygons, holes subtracted."""
    sx = sz = sa = 0.0
    for p in polys:
        cx, cz, a = ring_centroid_area(p["outer"])
        sx += cx * a
        sz += cz * a
        sa += a
        for h in p.get("holes") or ():
            cx, cz, a = ring_centroid_area(h)
            sx -= cx * a
            sz -= cz * a
            sa -= a
    if sa <= 1e-9:
        pts = [q for p in polys for q in p["outer"]]
        return (sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts))
    return (sx / sa, sz / sa)


def polygons_bbox(polys):
    bs = [bbox(p["outer"]) for p in polys]
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


def sample_points(polys, target=64):
    """Deterministic interior sample points on a regular grid (at least a few per polygon)."""
    x0, z0, x1, z1 = polygons_bbox(polys)
    w = max(x1 - x0, 1e-6)
    h = max(z1 - z0, 1e-6)
    step = math.sqrt(w * h / float(target))
    for _ in range(6):
        pts = []
        nx = max(1, int(math.ceil(w / step)))
        nz = max(1, int(math.ceil(h / step)))
        for iz in range(nz):
            z = z0 + (iz + 0.5) * h / nz
            for ix in range(nx):
                x = x0 + (ix + 0.5) * w / nx
                if point_in_polygons(x, z, polys):
                    pts.append((x, z))
        if len(pts) >= max(8, target // 4):
            return pts
        step *= 0.5
    if not pts:
        pts = [polygons_centroid(polys)]
    return pts


def overlap_fraction(polys_a, polys_b, target=64):
    """Share of A's area that lies inside B, estimated on a regular grid of sample points."""
    pts = sample_points(polys_a, target)
    hit = sum(1 for (x, z) in pts if point_in_polygons(x, z, polys_b))
    return hit / float(len(pts))


def _seg_intersect(p1, p2, p3, p4):
    """Proper intersection of open segments p1p2 and p3p4 (shared endpoints do not count)."""
    def orient2(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1 = orient2(p3, p4, p1)
    d2 = orient2(p3, p4, p2)
    d3 = orient2(p1, p2, p3)
    d4 = orient2(p1, p2, p4)
    return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0))


def ring_self_intersections(ring):
    """Number of properly crossing edge pairs (0 for a simple ring)."""
    n = len(ring)
    count = 0
    for i in range(n):
        a1 = ring[i]
        a2 = ring[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            b1 = ring[j]
            b2 = ring[(j + 1) % n]
            if max(a1[0], a2[0]) < min(b1[0], b2[0]) or max(b1[0], b2[0]) < min(a1[0], a2[0]):
                continue
            if max(a1[1], a2[1]) < min(b1[1], b2[1]) or max(b1[1], b2[1]) < min(a1[1], a2[1]):
                continue
            if _seg_intersect(a1, a2, b1, b2):
                count += 1
    return count


def convex_hull(points):
    pts = sorted(set((p[0], p[1]) for p in points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def min_area_rect(points):
    """Minimum-area bounding rectangle.

    Returns (long_side, short_side, azimuth_deg) where azimuth is the compass
    direction of the long side, degrees clockwise from north, in [0, 180).
    """
    hull = convex_hull(points)
    if len(hull) < 3:
        return (0.0, 0.0, 0.0)
    best = None
    n = len(hull)
    for i in range(n):
        x0, z0 = hull[i]
        x1, z1 = hull[(i + 1) % n]
        dx = x1 - x0
        dz = z1 - z0
        ln = math.hypot(dx, dz)
        if ln < 1e-9:
            continue
        ux, uz = dx / ln, dz / ln
        us = [p[0] * ux + p[1] * uz for p in hull]
        vs = [-p[0] * uz + p[1] * ux for p in hull]
        a = max(us) - min(us)
        b = max(vs) - min(vs)
        area = a * b
        if best is None or area < best[0] - 1e-9:
            if a >= b:
                long_dir = (ux, uz)
                best = (area, a, b, long_dir)
            else:
                long_dir = (-uz, ux)
                best = (area, b, a, long_dir)
    _, long_side, short_side, (dx, dz) = best
    az = math.degrees(math.atan2(dx, -dz)) % 180.0
    return (long_side, short_side, az)


def polyline_length(points):
    return sum(math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1]) for i in range(len(points) - 1))


def densify_ring(ring, step):
    """Points along a closed ring, at most `step` apart (includes the vertices)."""
    out = []
    n = len(ring)
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        ln = math.hypot(x1 - x0, z1 - z0)
        k = max(1, int(math.ceil(ln / step)))
        for j in range(k):
            t = j / float(k)
            out.append((x0 + (x1 - x0) * t, z0 + (z1 - z0) * t))
    return out
