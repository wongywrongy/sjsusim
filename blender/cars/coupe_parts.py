"""Rear drive coupe: its parts. assemble() returns nodes for the near model, body(level) the closed shells for far away."""
import numpy as np

import coupe as C
import coupe_lines as K
import kit
from mesh import FRONT, REAR, SIDE, TOP, Part, box, components, face_normals, fine, grid, inside, join, lathe, outward, panel, pick, rot, soft, tube, unit
from surface import smooth

SK = C.SKIN
IN_FRONT, IN_BACK, IN_SIDE = np.array([1.0, 0, 0]), np.array([-1.0, 0, 0]), np.array([0, -1.0, 0])
IN_LAMP = unit([0.86, -0.42, -0.10])
IN_TAIL = unit([-0.95, -0.30, 0.0])
PAINT = ["hood", "fender", "quarter", "bumper_front", "bumper_rear", "trunk", "trunk_low", "roof", "scrap"]
TAGS = {"hood": 1, "door": 2, "bumper_front": 3, "bumper_rear": 4, "trunk": 5, "trunk_low": 5, "fender": 6}
HINGE = np.array([1.46, 0.760, 0.50])
SEAT = np.array([2.400, 0.355, 0.420])
WHEEL_AT = np.array([2.020, 0.355, 0.790])


def edge(o):
    """How a painted panel ends, by what lies beyond."""
    if o in ("gap",):
        return (0.0018, 0.011, None, None)
    if o == "well":
        return (0.005, 0.040, IN_SIDE, None)
    if o == "mouth":
        return (0.012, 0.075, IN_FRONT, "under")
    if o == "intake":
        return (0.011, 0.070, unit([1, -0.25, 0]), "under")
    if o == "slot":
        return (0.006, 0.040, IN_FRONT, "trim")
    if o == "plate":
        return (0.008, 0.034, IN_BACK, None)
    if o == "handle":
        return (0.004, 0.020, IN_SIDE, None)
    if o in ("head_seal", "tail_seal"):
        return (0.0018, 0.012, None, None)
    if o in ("diffuser", "lip", "sill", "cowl", "seal", "reflector"):
        return (0.0015, 0.007, None, None)
    return None


def trim_edge(o):
    if o in ("gap", "well") or o in PAINT or o == "door":
        return (0.0012, 0.006, None, None)
    if o == "mouth":
        return (0.010, 0.060, IN_FRONT, "under")
    return None


def push(v, d):
    v = np.asarray(v, float)
    return lambda P, N: P + v * d


def sink(d):
    return lambda P, N: P - N * d


def tag(part):
    """Which panel a corner belongs to, for the one panel that was replaced and never painted."""
    u, y, z = part.P[:, 0], np.abs(part.P[:, 1]), part.P[:, 2]
    hood = inside(np.concatenate([K.HOOD_SIDE, [(1.57, -0.3)]]), np.stack([u, y], -1)) & (z > 0.5)
    t = np.where(hood, 1, 0)
    t = np.where((t == 0) & (u < 0.60) & (z < 0.70), 3, t)
    t = np.where((t == 0) & (u > 3.55) & (z < 0.650), 4, t)
    t = np.where((t == 0) & (u > 3.80) & (y < 0.550), 5, t)
    t = np.where((t == 0) & (u < 1.41) & (z < 0.90), 6, t)
    part.tag[:] = t
    return part


def on(view, pts, out=0.0):
    p = view.on(SK, np.asarray(pts, float))
    q = p.copy()
    q[:, 1] = np.abs(q[:, 1])
    n = SK.normal(q)
    n[:, 1] *= np.where(p[:, 1] < 0, -1, 1)
    return p + n * out


# ---------------------------------------------------------------- outside
def shell(d):
    """Painted body without the doors, black trim, glass and lamps; half the car."""
    body = join([panel(d, k, "paint", edge).set(tag=TAGS.get(k, 0)) for k in PAINT if (d.label == k).any()])
    trim = join([panel(d, k, "trim", trim_edge) for k in ("sill", "lip", "diffuser")]) + panel(d, "cowl", "under", trim_edge)
    seal = pick(d, "seal", "gloss", sink(0.0005))
    seal = faces(seal, ~door_seal(seal))
    frit = pick(d, ["frit_side", "frit_shield", "frit_back", "pillar"], "gloss", sink(0.004), normals=False)
    gap = pick(d, "gap", "gap", sink(0.0105))
    gap = gap + pick(d, ["head_seal", "tail_seal"], "gap", sink(0.011))
    glass = pick(d, ["glass_shield", "glass_back"], "glass", sink(0.004), normals=False)
    return body, trim + seal + gap, frit, glass


def door_seal(p):
    """The rubber along the foot of the door glass."""
    c = p.P[p.F].mean(1)
    return (c[:, 1] > 0.3) & (c[:, 2] < 0.926) & (c[:, 0] > 1.72) & (c[:, 0] < 2.83 - (c[:, 2] - 0.80) * 0.146)


def split_side(d, front):
    """The side glass and its black border, the part in the door (front) or behind the black pillar."""
    q = pick(d, ["glass_side"], "glass", sink(0.004), normals=False)
    f = pick(d, ["frit_side", "pillar"], "gloss", sink(0.0036), normals=False)
    s = pick(d, "seal", "gloss", sink(0.0005))
    cut = lambda p, at: at(p.P[p.F].mean(1))
    line = lambda c: (c[:, 0] < 2.83 - (c[:, 2] - 0.80) * 0.146) & (c[:, 2] > 0.86) & (c[:, 1] > 0.3)
    r = []
    for p in (q, f):
        m = cut(p, line)
        r.append(faces(p, m if front else ~m))
    return r + [s]


def faces(p, m):
    F = p.F[m]
    use, inv = np.unique(F, return_inverse=True)
    r = Part()
    r.P, r.N, r.uv, r.slot, r.layer, r.tag, r.F = p.P[use], p.N[use], p.uv[use], p.slot[use], p.layer[use], p.tag[use], inv.reshape(-1, 3)
    return r


def blades(view, tops, bottoms, back, thick, slot, deep):
    """Upright slats in an opening: from top points to bottom points, set back from the surface."""
    out = Part()
    for t, b in zip(tops, bottoms):
        l = on(view, fine(np.array([t, b]), 0.05))
        l[:, 0] += back
        P = np.stack([l + [deep, 0, 0], l + [0.004, thick / 2, 0], l + [0, 0, 0], l + [0.004, -thick / 2, 0], l + [deep, 0, 0]], 1)
        P[:, 0, 1] += thick / 2
        P[:, 4, 1] -= thick / 2
        s = grid(P, slot)
        A, B, D = (s.P[s.F[:, j]] for j in range(3))
        n = np.cross(B - A, D - A)
        if (n[:, 0]).sum() > 0:
            s.F, s.N = s.F[:, ::-1], -s.N
        out = out + s
    return out


def mesh_uv(p, size=0.055):
    p.uv = p.P[:, [1, 2]] / size
    p.layer[:] = kit.LAYERS.index("mesh")
    return p


def face(d):
    """The openings in the nose: mesh deep inside, one bar across, slats at the sides."""
    m = mesh_uv(pick(d, "mouth", "trim", push(IN_FRONT, 0.060), normals=False))
    s = pick(d, "slot", "gap", push(IN_FRONT, 0.030), normals=False)
    i = mesh_uv(pick(d, "intake", "trim", push(IN_FRONT, 0.065), normals=False))
    y = np.linspace(0, 0.47, 14)
    bar = on(FRONT, np.stack([y, np.full_like(y, 0.302)], -1))
    P = np.stack([bar + [0.050, 0, 0.010], bar + [0.014, 0, 0.009], bar + [0.009, 0, 0.002], bar + [0.014, 0, -0.008], bar + [0.050, 0, -0.010]], 1)
    b = grid(P, "gloss")
    A, B, D = (b.P[b.F[:, j]] for j in range(3))
    if np.cross(B - A, D - A)[:, 0].sum() > 0:
        b.F, b.N = b.F[:, ::-1], -b.N
    sl = blades(FRONT, [(0.598, 0.420), (0.638, 0.428), (0.676, 0.432)], [(0.618, 0.226), (0.656, 0.228), (0.694, 0.250)], 0.010, 0.010, "gloss", 0.055)
    return m + s + i + b + sl


def lamp_line(view, poly, inset, a, b):
    """Part of a lamp's border, moved inward; a, b: from where to where, as shares of its length."""
    from mesh import grow
    p = fine(grow(poly, -inset), 0.004, True)
    n = len(p)
    i = np.arange(int(a * n), int(b * n)) % n
    return p[i]


def head(d, only_line=False):
    """Headlight: black bucket 7 cm deep, two projectors in steps, a folded band of light."""
    deep = 0.075
    floor = pick(d, "head", "bucket", push(IN_LAMP, deep), normals=False)
    wall = panel(d, "head", "bucket", lambda o: (0.0008, deep, IN_LAMP, None), base_too=False).flipped()
    lens = pick(d, "head", "cover", sink(0.0006))
    P2 = K.HEAD
    c = P2.mean(0)
    # corners of the outline, to steer by
    inner, outer = P2[P2[:, 0].argmin()], P2[P2[:, 0].argmax()]
    if K.LAMP.a[1] < 0:
        inner, outer = outer, inner
    out = floor + wall
    look = -IN_LAMP
    side = unit(np.cross((0, 0, 1), look))
    M = np.stack([side, look, np.cross(side, look)], 1)               # lathe axis y -> out of the lamp
    for t, r in ((0.36, 0.030), (0.56, 0.026)):
        q = inner * (1 - t) + outer * t
        q = q * 0.62 + c * 0.38 + np.array([0, -0.026])
        at = K.LAMP.on(SK, q[None])[0] + IN_LAMP * 0.066
        lens_ = lathe([(0.0, 0.021), (r * 0.36, 0.0195), (r * 0.66, 0.0135), (r * 0.82, 0.006)], 24, "mirror", sharp=80)
        ring_ = lathe([(r * 0.82, 0.004), (r * 0.86, 0.013), (r * 0.97, 0.013), (r, 0.008), (r * 1.02, -0.024)], 28, "chrome", sharp=50)
        out = out + (lens_ + ring_).moved(turn=M, by=at)
    # the band of light: along the lower edge from the nose out, a fold, and back over the top
    s = fine(K.HEAD, 0.004, True)
    from mesh import grow
    g = fine(grow(K.HEAD, -0.017), 0.004, True)
    low = g[(g[:, 1] < np.interp(g[:, 0], *sorted_line(inner, outer)))]
    low = low[np.argsort((low - inner) @ unit(outer - inner))]
    ax = unit(outer - inner)
    k = (low - inner) @ ax / np.linalg.norm(outer - inner)
    low = low[(k > 0.07) & (k < 0.74)]
    up = np.array([low[-1], low[-1] + [0, 0.030] + ax * 0.012])
    top_ = g[(g[:, 1] >= np.interp(g[:, 0], *sorted_line(inner, outer)))]
    top_ = top_[np.argsort((top_ - inner) @ ax)]
    kt = (top_ - inner) @ ax / np.linalg.norm(outer - inner)
    top_ = top_[(kt > 0.62) & (kt < 0.93)]
    band = np.concatenate([low[::4], top_[::4]])
    band = soft(band, 0.010, k=3)
    band = band[np.concatenate([[True], np.linalg.norm(np.diff(band, axis=0), axis=1) > 0.002])]
    line = K.LAMP.on(SK, band) + IN_LAMP * 0.016
    if only_line:
        return line
    out = out + ribbon(line, 0.0062, 0.030, "led_white", "bucket", IN_LAMP, K.LAMP)
    _ = s, up
    return out, lens


def sorted_line(a, b):
    a, b = (a, b) if a[0] < b[0] else (b, a)
    return [a[0], b[0]], [a[1], b[1]]


def ribbon(line, half, deep, light, side, way, view):
    """A flat bar of light with dark flanks that reach back into the lamp."""
    t = unit(np.gradient(line, axis=0))
    m = unit(np.cross(t, way))
    f = grid(np.stack([line - m * half, line - way * half * 0.5, line + m * half], 1), light)
    w = grid(np.stack([line - m * half + way * deep, line - m * half], 1), side) + grid(np.stack([line + m * half, line + m * half + way * deep], 1), side)
    for q in (f, w):
        A, B, D = (q.P[q.F[:, j]] for j in range(3))
        n = np.cross(B - A, D - A)
        want = -np.asarray(way) if q is f else None
        if want is not None:
            if (n @ want).sum() < 0:
                q.F, q.N = q.F[:, ::-1], -q.N
        else:
            c = line.mean(0)
            _ = c
            k = len(line)
            mid = line[np.argmin(((((A + B + D) / 3)[:, None] - line[None]) ** 2).sum(-1), 1)]
            bad = (n * ((A + B + D) / 3 - mid - way * deep / 2)).sum(1) < 0
            q.F[bad] = q.F[bad][:, ::-1]
            q.N = face_normals(q.P, q.F)
            _ = k
    _ = view
    return f + w


def tail(d, only_line=False):
    """Tail lights: one band across the car under the lip; in each end the light folds down and back in."""
    deep = 0.050
    floor = pick(d, "tail", "bucket", push(IN_TAIL, deep), normals=False)
    floor.uv = np.stack([floor.P[:, 1] * 9 + floor.P[:, 0] * 9, floor.P[:, 2] * 9], -1)
    floor.layer[:] = kit.LAYERS.index("facets")
    wall = panel(d, "tail", "bucket", lambda o: (0.0008, deep, IN_TAIL, None), base_too=False).flipped()
    lens = pick(d, "tail", "red", sink(0.0008))
    a = np.stack([np.linspace(0.085, 0.640, 30), np.full(30, 0.899)], -1)
    b = np.array([(0.690, 0.892), (0.676, 0.858)])
    e = np.stack([np.linspace(0.650, 0.430, 9), np.full(9, 0.853)], -1)
    pts = soft(np.concatenate([a, b, e]), 0.008, k=2)
    line = on(REAR, pts) + IN_TAIL * 0.013
    ok = ~np.isnan(line).any(1)
    if only_line:
        return line[ok]
    out = floor + wall + ribbon(line[ok], 0.0062, 0.022, "led_red", "bucket", IN_TAIL, REAR)
    inner = np.stack([np.linspace(0.44, 0.63, 9), np.full(9, 0.876)], -1)
    out = out + ribbon(on(REAR, inner) + IN_TAIL * 0.026, 0.0075, 0.016, "amber", "bucket", IN_TAIL, REAR)
    return out, lens


def reflector(d):
    p = pick(d, "reflector", "red", sink(0.002))
    q = pick(d, "reflector", "bucket", sink(0.006))
    q.uv = q.P[:, [1, 2]] * 22
    q.layer[:] = kit.LAYERS.index("facets")
    return q, p


def plate(d):
    floor = pick(d, "plate", "paint", push(IN_BACK, 0.032), normals=False).set(tag=5)
    c = on(REAR, [(0, 0.743)])[0] + IN_BACK * 0.026
    n = SK.normal(on(REAR, [(0.02, 0.743)]))[0]
    up = unit(np.array([0, 0, 1]) - n * n[2])
    w, h = 0.140, 0.070
    q = lambda y, z, o=0.0: c + np.array([0, y, 0]) + up * z + n * o
    p = kit.sign("plate", [q(w, h, 0.004), q(-w, h, 0.004), q(-w, -h, 0.004), q(w, -h, 0.004)]).set(tag=7)
    fw, fh = w + 0.0057, h + 0.0057                             # just outside, or its corners shade the whole plate black
    fr = join([tube([q(a[0], a[1], 0.004), q(b[0], b[1], 0.004)], 0.0055, "gloss", 5) for a, b in (((-fw, fh), (fw, fh)), ((fw, fh), (fw, -fh)), ((fw, -fh), (-fw, -fh)), ((-fw, -fh), (-fw, fh)))])
    light = join([box(q(s * 0.075, h + 0.0085, 0.004), (0.014, 0.045, 0.005), 0.004, "cover", 0) for s in (-1, 1)])
    return floor, p + fr + light


def badges():
    f = on(FRONT, [(0.012, 0.548)], 0.0)[0]
    nf = SK.normal(np.array([[f[0], 0.012, f[2]]]))[0]
    r = on(REAR, [(0.012, 0.8815)], 0.0)[0]
    nr = SK.normal(np.array([[r[0], 0.012, r[2]]]))[0]
    out = Part()
    for p, n, size, base in ((f, nf, 0.088, 0.0), (r, nr, 0.105, 0.0005)):
        n = unit(n * [1, 0, 1])
        side = np.array([0, 1.0, 0]) * np.sign(n[0])
        up = np.cross(n, side)
        if up[2] < 0:
            up, side = -up, -side
        M = np.stack([n, side, up], 1)
        q = kit.emblem(size, deep=0.004).moved(turn=M, by=np.array([p[0], 0, p[2]]) + n * base)
        A, B, D = (q.P[q.F[:, j]] for j in range(3))
        cr = np.cross(B - A, D - A)
        if (cr @ n).sum() < 0:
            q.F, q.N = q.F[:, ::-1], -q.N
        out = out + q
    return out


def mirror():
    """Door mirror: a rounded shell in body color, its lower part and rim black, glass set back in it, on a black arm that
    stands on the door."""
    c, wide, up, down, deep = np.array([1.945, 0.872, 0.962]), 0.114, 0.092, 0.054, 0.122

    def ring(a, s, back):
        """A ring of the shell: a rounded rectangle, `s` of its full size, `back` meters behind the widest one."""
        e = 2 / 2.7
        co, si = np.cos(a), np.sin(a)
        y = wide * np.sign(co) * np.abs(co) ** e * s
        z = np.where(si > 0, up, down) * np.sign(si) * np.abs(si) ** e * s
        t = (y / wide + 1) / 2                                                  # 0 at the car, 1 at the tip
        return np.stack([c[0] + back * (1 - 0.18 * t) + 0.046 * t ** 1.6 + 0.10 * z, c[1] + y, c[2] + z * (1 - 0.16 * t) + 0.012 * t], -1)
    dome = [(np.cos(q) ** (2 / 2.3), -deep * np.sin(q) ** (2 / 2.3)) for q in np.linspace(0, np.pi / 2, 13)]
    upper = outward(grid(np.array([ring(np.linspace(0, np.pi, 33), s, b) for s, b in dome]), "paint"))
    lower = outward(grid(np.array([ring(np.linspace(np.pi, 2 * np.pi, 33), s, b) for s, b in dome]), "gloss"))
    a = np.linspace(0, 2 * np.pi, 49)
    rim = grid(np.array([ring(a, s, b) for s, b in ((0.90, -0.012), (0.905, 0.003), (0.94, 0.008), (0.98, 0.005), (1.0, 0.0))]), "gloss")
    g = ring(a[:-1], 0.90, -0.009)
    k = len(g)
    glass = Part(np.concatenate([g, g.mean(0)[None]]), None, np.stack([np.arange(k), (np.arange(k) + 1) % k, np.full(k, k)], -1), "mirror")
    if glass.N[:, 0].mean() < 0:
        glass = glass.flipped()
    if rim.N[2 * len(a):3 * len(a), 0].mean() < 0:
        rim = rim.flipped()
    foot = outward(tube(spline_([(1.872, 0.664, 0.888), (1.880, 0.710, 0.896), (1.893, 0.755, 0.910), (1.905, 0.805, 0.930)], 9), np.array([0.042, 0.038, 0.034, 0.031, 0.029, 0.029, 0.030, 0.032, 0.033]), "gloss", 12, flat=0.52))
    pad = box((1.868, 0.688, 0.876), (0.128, 0.030, 0.040), 0.013, "gloss", 2)
    return upper + lower + rim + glass + foot + pad


def spline_(p, n):
    return kit.spline(p, n)


def tuck(p, gap=0.012):
    """Whatever lies inside the car stays under its skin."""
    q = p.P * [1, 1, 1]
    m = SK.field(q[:, 0], np.abs(q[:, 1]), q[:, 2]) > -gap
    if m.any():
        s = SK.snap(q[m], reach=0.2)
        p.P[m] = s - SK.normal(s) * gap
    return p


def handle(d):
    pocket = pick(d, "handle", "paint", push(IN_SIDE, 0.018), normals=False)
    x = np.linspace(2.603, 2.785, 12)
    line = on(SIDE, np.stack([x, np.interp(x, [2.60, 2.79], [0.768, 0.786])], -1))
    t = np.linspace(-1, 1, 12)
    line[:, 1] += 0.004 - 0.012 * np.abs(t) ** 5
    bar = tube(line, 0.0125 * (1 - 0.25 * np.abs(t) ** 6), "paint", 10, flat=0.62, up=(0, 1, 0))
    return pocket + bar


def wipers():
    out = Part()
    for line, arm in ((np.array([(1.600, -0.56), (1.560, -0.30), (1.548, 0.02)]), (1.500, 0.05)), (np.array([(1.556, -0.02), (1.555, 0.24), (1.592, 0.50)]), (1.545, 0.54))):
        l = on(TOP, soft(line, 0.2, k=6), 0.012)
        out = out + tube(l, 0.0055, "trim", 5, flat=1.6)
        a = on(TOP, fine(np.array([arm, line[1]]), 0.06), 0.020)
        out = out + tube(a, 0.0075, "trim", 5)
    return out


def fin():
    """Shark fin antenna on the roof."""
    p = on(TOP, [(2.90, 0.0)])[0]
    g = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    P = np.array([[(p[0] + 0.052 * t + (0.080 - 0.050 * t) * np.cos(a), (0.021 - 0.017 * t) * np.sin(a), p[2] - 0.022 + 0.068 * t - 0.012 * t * np.cos(a)) for a in g] for t in (0, 0.35, 0.7, 0.92, 1.0)])
    s = grid(P, "gloss", wrap=True)
    return outward(s + Part(np.concatenate([P[-1], P[-1].mean(0)[None]]), None, np.stack([np.arange(14), (np.arange(14) + 1) % 14, np.full(14, 14)], -1), "gloss"))


def wells():
    """Black liners in the wheel openings, and the flat floor."""
    out = Part()
    for x in (C.A0, C.A1):
        a = np.radians(np.linspace(-24, 204, 40))
        r = K.ARCH + 0.010
        ring_ = np.stack([x + K.ARCH * np.cos(a), C.R + K.ARCH * np.sin(a)], -1)
        y = SIDE.on(SK, ring_)[:, 1]
        y = np.where(np.isnan(y), 0.80, y) - 0.034
        rows = [np.stack([x + r * np.cos(a), y * 0 + yy, C.R + r * np.sin(a)], -1) for yy in (0.52, 0.66)] + [np.stack([x + r * np.cos(a), y, C.R + r * np.sin(a)], -1), np.stack([x + (r - 0.02) * np.cos(a), y, C.R + (r - 0.02) * np.sin(a)], -1)]
        s = grid(np.stack(rows, 0), "under")
        A, B, D = (s.P[s.F[:, j]] for j in range(3))
        m = (A + B + D) / 3 - [x, 0, C.R]
        if (np.cross(B - A, D - A) * m)[:, [0, 2]].sum() > 0:
            s.F, s.N = s.F[:, ::-1], -s.N
        ring2 = rows[0]
        mid = np.array([x, 0.52, C.R])
        w = Part(np.concatenate([ring2, mid[None]]), None, np.stack([np.arange(39), np.arange(1, 40), np.full(39, 40)], -1), "under")
        if w.N[-1, 1] < 0:
            w = w.flipped()
        out = out + s + w
    return out


def exhaust(kind):
    if kind == "stock":
        tips = [(0.520, 0.043)]
    else:
        tips = [(0.455, 0.050), (0.575, 0.050)]
    out = Part()
    for y, r in tips:
        z = 0.232
        end = float(on(REAR, [(y, 0.30)])[0, 0]) + (0.012 if kind == "stock" else 0.045)
        o = lathe([(r - 0.002, 0.26), (r, 0.02), (r, 0.003), (r - 0.002, 0.0), (r - 0.0045, 0.002), (r - 0.0055, 0.02)], 26, "exhaust", sharp=70)
        i = lathe([(r - 0.0055, 0.02), (r - 0.0065, 0.15), (0.0, 0.15)], 22, "gap", sharp=40)
        q = (o + i).moved(turn=[[0, -1, 0], [1, 0, 0], [0, 0, 1]])
        A, B, D = (o.P[o.F[:, j]] for j in range(3))
        out = out + q.moved(by=(end, y, z))
    return out


def diffuser(kind=0):
    out = Part()
    for y in (0.130, 0.330):
        P = []
        z0 = [0.325, 0.27, 0.215, 0.165]
        l = on(REAR, [(y, z) for z in z0])
        for s in (-0.5, 0.5):
            P.append(l + np.stack([np.array([0.0, 0.020, 0.030, 0.018]), np.full(4, s * 0.012), np.zeros(4)], -1))
        P = [l + [-0.03, -0.006, 0]] + P + [l + [-0.03, 0.006, 0]]
        P[1][:, 1], P[2][:, 1] = y - 0.006, y + 0.006
        s = grid(np.stack(P, 1), "trim")
        A, B, D = (s.P[s.F[:, j]] for j in range(3))
        if np.cross(B - A, D - A)[:, 0].sum() < 0:
            s.F, s.N = s.F[:, ::-1], -s.N
        out = out + s
    return out


def splitter(kind):
    """Front lip. 0: a small black edge. 1: a flat blade that stands out, with an upturned end."""
    a = np.linspace(0, 1, 30)
    y = 0.80 * np.sin(a * np.pi / 2) ** 0.85
    y = np.linspace(0, 0.775, 30)
    l = on(FRONT, np.stack([y, np.full(30, 0.205)], -1))
    l = l[~np.isnan(l).any(1) & (l[:, 0] < 0.55)]
    n = unit(SK.normal(l) * [1, 1, 0])
    out_, z = (0.010, 0.150) if kind == 0 else (0.055, 0.128)
    th = 0.016 if kind == 0 else 0.010
    k = np.linspace(0, 1, len(l))
    lift = 0 * k if kind == 0 else 0.05 * smooth(0.86, 1.0, k)
    p = l * [1, 1, 0]
    s = [p - n * 0.09 + np.stack([0 * k, 0 * k, z + th + lift], -1), p + n * (out_ - 0.006) + np.stack([0 * k, 0 * k, z + th * 0.9 + lift], -1), p + n * out_ + np.stack([0 * k, 0 * k, z + th * 0.55 + lift], -1),
         p + n * (out_ - 0.004) + np.stack([0 * k, 0 * k, z + lift * 0.9], -1), p - n * 0.09 + np.stack([0 * k, 0 * k, z + 0 * k], -1)]
    g = grid(np.stack(s, 1), "trim" if kind == 0 else "gloss")
    A, B, D = (g.P[g.F[:, j]] for j in range(3))
    f = np.cross(B - A, D - A)
    if (f[:, 0]).sum() > 0:
        g.F, g.N = g.F[:, ::-1], -g.N
    out = g
    if kind:
        for yy in (0.30,):
            top_ = on(FRONT, [(yy, 0.245)])[0]
            out = out + tube([top_ + [0.01, 0, 0], np.array([float(np.interp(yy, l[:, 1], l[:, 0])) - 0.040, yy, 0.139])], 0.004, "chrome", 6)
    return out


def wing(kind):
    """0: nothing beyond the body's own lip. 1: a raised blade on two legs."""
    y = np.linspace(0, 0.70, 18)
    sec = [(-0.105, 0.004), (-0.090, 0.013), (-0.030, 0.017), (0.045, 0.012), (0.095, 0.022), (0.098, 0.018), (0.045, 0.002), (-0.040, -0.004), (-0.095, -0.003)]
    c = np.stack([4.085 - 0.10 * (y / 0.70) ** 2.2, y, 1.135 - 0.028 * (y / 0.70) ** 3], -1)
    P = np.array([[(p[0] + a, p[1], p[2] + b) for a, b in sec] for p in c])
    g = outward(grid(P, "gloss", wrap=True))
    A, B, D = (g.P[g.F[:, j]] for j in range(3))
    n = np.cross(B - A, D - A)
    m = (A + B + D) / 3
    axis = np.stack([np.interp(m[:, 1], y, c[:, 0]), m[:, 1], np.interp(m[:, 1], y, c[:, 2]) + 0.006], -1)
    if (n * (m - axis)).sum() < 0:
        g.F, g.N = g.F[:, ::-1], -g.N
    plate_ = box((c[-1][0] + 0.0, 0.704, c[-1][2] - 0.010), (0.235, 0.008, 0.090), 0.003, "gloss", 0)
    foot = float(on(TOP, [(4.06, 0.42)])[0, 2])
    leg = box((4.075, 0.42, (foot + 1.13) / 2), (0.085, 0.010, 1.13 - foot + 0.01), 0.004, "gloss", 0).moved(fn=lambda p: p + np.stack([(1.13 - p[:, 2]) * -0.35, 0 * p[:, 0], 0 * p[:, 0]], -1))
    base = box((4.030, 0.42, foot + 0.004), (0.120, 0.035, 0.010), 0.004, "gloss", 0)
    return g + plate_ + leg + base


def tape():
    """Silver tape over a cracked bumper corner: three strips that follow the surface. One side only."""
    out = Part()
    for a, b in (((0.505, 0.470), (0.640, 0.555)), ((0.560, 0.520), (0.520, 0.440)), ((0.590, 0.470), (0.665, 0.500))):
        a, b = np.array(a), np.array(b)
        t = unit(b - a)
        m = np.array([-t[1], t[0]]) * 0.024
        k = np.linspace(0, 1, 9)[:, None]
        l = a * (1 - k) + b * k
        P = np.stack([on(FRONT, l - m, 0.0012), on(FRONT, l, 0.0014), on(FRONT, l + m, 0.0012)], 1)
        v = np.stack([np.repeat(0.505 + 0.050 * 0, 9), np.repeat(0.53, 9), np.repeat(0.56, 9)], 1)
        uv = np.stack([np.repeat(k * 0.6, 3, 1), v], -1)
        g = grid(P, "decal", uv=uv, layer=kit.LAYERS.index("signs"))
        if g.N[:, 0].mean() > 0:
            g = g.flipped()
        out = out + g
    return out


def stickers():
    """Three on the rear side glass and one on the rear bumper, left side only."""
    out = Part()
    L = kit.LAYERS.index("signs")
    for view, c, w, h, box_, a in ((SIDE, (3.02, 1.000), 0.16, 0.080, (0.5, 0.25, 0.75, 0.375), 4), (SIDE, (3.17, 0.985), 0.075, 0.075, (0.75, 0.25, 0.875, 0.375), 8), (REAR, (0.46, 0.560), 0.20, 0.050, (0.5, 0.375, 0.75, 0.4375), 0)):
        x, y = np.meshgrid(np.linspace(-w / 2, w / 2, 7), np.linspace(-h / 2, h / 2, 4), indexing="ij")
        r = np.radians(a)
        p = np.stack([c[0] + x * np.cos(r) - y * np.sin(r), c[1] + x * np.sin(r) + y * np.cos(r)], -1)
        P = on(view, p.reshape(-1, 2), 0.0008 if view is REAR else -0.0028).reshape(7, 4, 3)
        s = np.linspace(0, 1, 7)
        # seen from the left side the front of the car is on the left; from behind +y is on the left
        uu = s if view is SIDE else 1 - s
        uv = np.stack(np.broadcast_arrays((box_[0] + (box_[2] - box_[0]) * uu)[:, None], (box_[3] - (box_[3] - box_[1]) * np.linspace(0, 1, 4))[None]), -1)
        g = grid(P, "decal", uv=uv, layer=L)
        n = SK.normal(P[3, 1][None])[0]
        if (g.N @ n).mean() < 0:
            g = g.flipped()
        out = out + g
    return out


# ---------------------------------------------------------------- inside
def cabin(d):
    """Headliner and pillars, floor, dash, console, rear seats. Simple shapes, dark materials."""
    c = d.P[d.F].mean(1)
    m = np.isin(d.label, PAINT + ["seal", "frit_side", "frit_shield", "frit_back", "pillar"]) & (c[:, 2] > 0.93) & (c[:, 0] < 3.76)
    F = d.F[m]
    use, inv = np.unique(F, return_inverse=True)
    lin = Part(d.P[use] - d.N[use] * 0.030, d.N[use], inv.reshape(-1, 3), "liner").flipped()
    q = np.isin(d.label, PAINT) & (c[:, 0] > 2.86) & (c[:, 0] < 3.72) & (c[:, 2] > 0.36) & (c[:, 2] <= 0.865) & (d.face_n[:, 1] > 0.3)
    F = d.F[q]
    use, inv = np.unique(F, return_inverse=True)
    side = Part(d.P[use] * [1, 0, 1] + [0, 0.640, 0], None, inv.reshape(-1, 3)[:, ::-1], "plastic")
    half = lin + side
    full = half.both()
    y = lambda w, n=9: np.linspace(-w, w, n)
    # dash: one profile across, drawn back at the ends
    prof = kit.spline([(1.500, 0.882), (1.660, 0.898), (1.800, 0.900), (1.880, 0.886), (1.912, 0.850), (1.900, 0.790), (1.862, 0.735), (1.835, 0.660), (1.800, 0.520), (1.620, 0.470)], 26)
    yy = y(0.665, 21)
    hump = lambda v: np.exp(-((v - 0.355) / 0.17) ** 4)
    P = np.array([[(a + 0.035 * hump(v) * smooth(0.80, 0.87, b) - 0.05 * (abs(v) / 0.665) ** 4, v, b + 0.030 * hump(v) * smooth(0.84, 0.90, b) * smooth(1.62, 1.80, a)) for v in yy] for a, b in prof])
    dash = grid(P, "plastic")
    if dash.N[len(yy) * 8, 2] < 0:
        dash = dash.flipped()
    cl = np.array([1.934, 0.355, 0.866])
    tilt = unit([0.30, 0, 1.0])
    rt = np.array([0, -1.0, 0])                                              # to the right, seen from the driver
    qd = lambda c0, a, b, w, h: c0 + rt * a * w + tilt * b * h
    cluster = kit.sign("cluster", [qd(cl, *k, 0.150, 0.052) for k in ((-1, 1), (1, 1), (1, -1), (-1, -1))], "decal")
    hood = tube([(1.955, 0.355 + 0.178 * np.cos(a), 0.855 + 0.068 * np.sin(a)) for a in np.linspace(0.05, np.pi - 0.05, 13)], 0.012, "plastic", 6, flat=2.2, up=(1, 0, 0))
    sc = np.array([1.926, 0.0, 0.858])
    screen = kit.sign("screen", [qd(sc, *k, 0.118, 0.058) for k in ((-1, 1), (1, 1), (1, -1), (-1, -1))], "decal")
    frame = box((1.912, 0, 0.858), (0.022, 0.252, 0.132), 0.008, "gloss", 1, turn=None)
    vents = join([kit.sign("vent", [qd(np.array([1.918, s, 0.800]), *k, 0.060, 0.024) for k in ((-1, 1), (1, 1), (1, -1), (-1, -1))], "decal") for s in (0.0, 0.565, -0.565)])
    console = box((2.24, 0, 0.36), (1.10, 0.215, 0.30), 0.045, "plastic", 2).moved(fn=lambda p: p + np.stack([0 * p[:, 0], 0 * p[:, 0], np.where(p[:, 2] > 0.4, 0.10 * smooth(2.05, 1.80, p[:, 0]) + 0.045 * smooth(2.45, 2.52, p[:, 0]), 0)], -1))
    lever = tube([(2.13, 0.0, 0.50), (2.118, 0.0, 0.585)], 0.009, "chrome", 6) + box((2.116, 0, 0.605), (0.046, 0.046, 0.052), 0.021, "plastic", 2) + lathe([(0.05, 0.500), (0.036, 0.530), (0.012, 0.560)], 12, "cloth", axis="z").moved(by=(2.13, 0, 0))
    brake_ = tube([(2.42, -0.045, 0.520), (2.25, -0.045, 0.560)], 0.013, "plastic", 6)
    floor = grid(np.array([[(a, v, 0.215 + (0.12 if a < 1.5 else 0)) for v in y(0.70, 5)] for a in (1.32, 1.58, 2.30, 3.10)]), "carpet")
    if floor.N[0, 2] < 0:
        floor = floor.flipped()
    wall = grid(np.array([[(1.36, v, b) for v in y(0.70, 3)] for b in (0.2, 0.80)]), "carpet")
    if wall.N[0, 0] < 0:
        wall = wall.flipped()
    rear = Part()
    for s in (-1, 1):
        a = kit.loft(kit.spline([(2.86, 0.40), (3.02, 0.420), (3.20, 0.395)], 7), 0.235, 0.12, "cloth", side=0.03)
        b = kit.loft(kit.spline([(3.17, 0.42), (3.28, 0.62), (3.36, 0.815), (3.375, 0.86)], 8), [0.24] * 6 + [0.21, 0.16], 0.11, "cloth", side=0.03)
        rear = rear + (a + b).moved(by=(0, s * 0.285, 0))
    shelf = grid(np.array([[(a, v, z) for v in y(0.64, 7)] for a, z in ((3.34, 0.850), (3.42, 0.872), (3.74, 0.905))]), "carpet")
    if shelf.N[0, 2] < 0:
        shelf = shelf.flipped()
    look = box((2.055, 0, 1.140), (0.018, 0.215, 0.062), 0.009, "plastic", 1) + tube([(2.05, 0, 1.165), (2.07, 0, 1.225)], 0.006, "plastic", 5)
    mir = Part(np.array([(2.0645, y_, z_) for y_, z_ in ((-0.098, 1.113), (0.098, 1.113), (0.098, 1.167), (-0.098, 1.167))]), None, [[0, 1, 2], [0, 2, 3]], "mirror")
    return kit.layered(tuck(full + dash + cluster + hood + frame + screen + vents + console + lever + brake_ + floor + wall + rear + shelf + look + mir))


def door(d):
    """The left door, closed: outer skin with its edges, glass, mirror, handle and the card inside."""
    skin = panel(d, "door", "paint", edge).set(tag=2)
    glass, frit, seal = split_side(d, True)
    frit = frit + faces(seal, door_seal(seal))
    c = d.P[d.F].mean(1)
    m = (d.label == "door") & (c[:, 2] > 0.24)
    F = d.F[m]
    use, inv = np.unique(F, return_inverse=True)
    P = d.P[use].copy()
    z = P[:, 2]
    P[:, 1] = 0.690 - 0.012 * smooth(0.60, 0.88, z) + 0.022 * smooth(0.50, 0.30, z)
    card = Part(P, None, inv.reshape(-1, 3)[:, ::-1], "plastic")
    rest = box((2.36, 0.655, 0.600), (0.62, 0.075, 0.050), 0.022, "cloth", 2)
    pull = tube([(2.06, 0.668, 0.665), (2.10, 0.640, 0.690), (2.22, 0.640, 0.705), (2.27, 0.668, 0.700)], 0.010, "chrome", 6)
    top_ = np.linspace(1.72, 2.84, 14)
    cap = on(SIDE, np.stack([top_, np.full(14, 0.904) + 0.012 * (top_ - 1.72)], -1), -0.012)
    sill_ = grid(np.stack([cap, cap * [1, 0, 1] + [0, 0.672, -0.012]], 1), "plastic")
    if sill_.N[0, 2] < 0:
        sill_ = sill_.flipped()
    speaker = lathe([(0.0, 0.006), (0.075, 0.004), (0.082, 0.0)], 24, "trim", sharp=60, uv=lambda i, g: np.stack([np.cos(g) * i, np.sin(g) * i], -1)).moved(turn=[[1, 0, 0], [0, -1, 0], [0, 0, 1]], by=(1.72, 0.708, 0.36))
    return skin + frit, mirror(), handle(d).set(tag=2) + kit.layered(tuck(card + rest + pull + sill_ + speaker)), glass


def assemble(d):
    """{node: {"solid": Part, "pane": Part, "at": pivot, "goal": triangles}} in car axes, closed doors, stock parts apart."""
    body, trim, frit, glass = shell(d)
    qg, qf, _ = split_side(d, False)
    c = frit.P[frit.F].mean(1)
    front_side = (c[:, 1] > 0.3) & (c[:, 2] > 0.86) & np.isin(np.arange(len(frit.F)), side_faces(d, frit))
    frit = faces(frit, ~front_side) + qf
    hl, hc = head(d)
    tl, tc = tail(d)
    rs, rc = reflector(d)
    pf, pl = plate(d)
    under = pick(d, "under", "under")
    skin = kit.layered(body + trim + frit + pf + under)
    lamps = kit.layered(hl + tl + rs)
    small = kit.layered(face(d) + diffuser())
    one = kit.layered(pl + badges() + wipers())
    pane = glass + qg + hc + tc + rc
    ds, dm, dc, dp = door(d)
    ds, dm, dc = kit.layered(ds), kit.layered(dm), kit.layered(dc)
    nodes = {
        # a number below 0: half of the car, mirrored once it is thinned out, so both sides are the same mesh
        "body": dict(solid=[(skin, -5400), (lamps, -1100), (small, -620), (one, 760), (fin(), 126), (wells(), -150)], pane=(pane, -550)),
        "cabin": dict(solid=[(cabin(d), 1700)]),
        "door_L": dict(solid=[(ds, 1500), (dm, 620), (dc, 560)], pane=(dp, 180), at=HINGE),
        "seat_L": dict(solid=[(kit.layered(kit.seat()).moved(by=SEAT), 620)], at=SEAT),
        "seat_R": dict(solid=[(kit.layered(kit.seat()).moved(by=SEAT * [1, -1, 1]), 620)], at=SEAT * [1, -1, 1]),
        "steering": dict(solid=[(kit.layered(kit.steering()).moved(turn=rot("y", 22), by=WHEEL_AT), 620)], at=WHEEL_AT),
        "exhaust_stock": dict(solid=[(exhaust("stock").both(), 260)]),
        "exhaust_quad": dict(solid=[(exhaust("quad").both(), 520)]),
        "lip_stock": dict(solid=[(kit.layered(splitter(0).both()), 200)]),
        "lip_blade": dict(solid=[(kit.layered(splitter(1).both()), 360)]),
        "spoiler_wing": dict(solid=[(wing(1).both(), 420)]),
        "tape": dict(solid=[(tape(), 80)]),
        "stickers": dict(solid=[(stickers(), 80)]),
    }
    return nodes


def side_faces(d, frit):
    """Faces of the black border that belong to the side glass."""
    return np.flatnonzero(np.abs(frit.N[frit.F].mean(1)[:, 1]) > 0.62)


def far(d, level):
    """The closed car for 10 m and more: no turned edges, gaps as dark lines, then not even those."""
    slot = {"gap": "gap", "well": None, "under": "under", "seal": "gloss", "head_seal": "gap", "tail_seal": "gap", "frit_side": "gloss", "frit_shield": "gloss", "frit_back": "gloss", "pillar": "gloss", "sill": "trim", "lip": "trim",
            "diffuser": "trim", "cowl": "trim", "mouth": "under", "intake": "under", "slot": "gap", "plate": "paint", "handle": "paint", "reflector": "led_red", "head": "gloss", "tail": "gloss", "glass_side": "gloss", "glass_shield": "gloss", "glass_back": "gloss"}
    out = Part()
    for k in sorted(set(d.label)):
        s = slot.get(k, "paint")
        if s is None:
            q = pick(d, k, "under")                            # the wheel opening: a black wall behind the wheel
            use = np.unique(d.F[d.label == k])
            rim = np.isin(use, np.unique(d.F[d.label != k]))
            q.P[:, 1] = np.where(rim, q.P[:, 1], np.minimum(q.P[:, 1], 0.56))
            out = out + q
            continue
        if level >= 2 and s == "gap" and k == "gap":
            s = "paint"
        p = pick(d, k, s)
        if k in TAGS:
            p.tag[:] = TAGS[k]
        elif s == "paint":
            tag(p)
        out = out + p
    out.layer[out.slot == "paint"] = 1                              # the baked correction belongs to the near model
    return out


def far_lights(d, level):
    """The bands of light lie on the dark lamps as flat strips, so a car is known by its lamps far away."""
    n, w, out_ = ((14, 0.008, 0.020), (7, 0.011, 0.030), (3, 0.016, 0.040))[level - 1]
    out = Part()
    for line, slot, way in ((head(d, True), "led_white", IN_LAMP), (tail(d, True), "led_red", IN_TAIL)):
        i = corners(line, n)
        l = line[i] - way * out_
        t = unit(np.gradient(l, axis=0))
        m = unit(np.cross(t, way)) * w
        g = grid(np.stack([l - m, l + m], 1), slot)
        A, B, D = (g.P[g.F[:, j]] for j in range(3))
        bad = np.cross(B - A, D - A) @ way > 0
        g.F[bad] = g.F[bad][:, ::-1]
        g.N[:] = -way
        out = out + g
    return out


def corners(line, n):
    """The n points that keep a line's bends."""
    keep = [0, len(line) - 1]
    while len(keep) < min(n, len(line)):
        best = (0, None)
        for a, b in zip(sorted(keep)[:-1], sorted(keep)[1:]):
            if b - a < 2:
                continue
            s = unit(line[b] - line[a])
            v = line[a + 1:b] - line[a]
            e = np.linalg.norm(v - (v @ s)[:, None] * s, axis=1)
            if e.max() > best[0]:
                best = (e.max(), a + 1 + int(e.argmax()))
        if best[1] is None:
            break
        keep.append(best[1])
    return np.array(sorted(keep))


_ = components
