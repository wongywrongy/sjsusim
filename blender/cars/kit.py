"""Parts every car can use: seats, steering wheel, tires, rims, brakes, mirrors, plate, badges. Same axes as mesh.py.
Material slots and picture layers are shared by all cars; the order here is the order in src/cars/material.ts."""
import numpy as np

from mesh import Part, box, face_normals, grid, join, lathe, outward, rot, tube, unit

SLOTS = ["paint", "gloss", "trim", "gap", "rubber", "rim", "chrome", "glass", "cover", "red", "bucket", "amber", "cloth", "liner", "plastic", "decal", "under", "disc", "caliper", "led_white", "led_red", "mirror", "carpet", "exhaust"]
LAYERS = ["plain", "sidewall", "tread", "mesh", "facets", "cloth", "grain", "rotor", "signs", "engine"]
LAYER_OF = {"cloth": "cloth", "plastic": "grain", "trim": "grain", "carpet": "cloth", "liner": "cloth"}


def world_uv(part, size=0.12):
    """Texture coordinates from the position, along the axes the face looks at least."""
    n = np.abs(part.N)
    k = n.argmax(1)
    P = part.P
    part.uv = np.where((k == 0)[:, None], P[:, [1, 2]], np.where((k == 1)[:, None], P[:, [0, 2]], P[:, [0, 1]])) / size
    return part


POLE = 0.0041         # the sheet's first and last rows shrink to a point on the car: no correction there


def layered(part):
    """Gives fabric, plastic and trim their picture. Paint that is not on the car's own surface has no baked correction."""
    free = ~part.uv.any(1)
    w = world_uv(part.copy()).uv
    for s, l in LAYER_OF.items():
        m = (part.slot == s) & (part.layer == 0) & free
        part.uv[m] = w[m]
        part.layer[(part.slot == s) & (part.layer == 0)] = LAYERS.index(l)
    a = np.abs(part.uv[:, 0])
    part.layer[(part.slot == "paint") & ((a < 1) | (a - 1 < POLE) | (a > 2 - POLE))] = 1
    return part


def wheel_far(n=12, r=0.325, width=0.235, rim=0.243, arms=5, slot="rim"):
    """A wheel for 40 m and more: tire, a dark disc and flat arms on it. y toward the outside."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = lambda y, q: np.stack([q * np.cos(a), np.full(n, y), q * np.sin(a)], -1)
    R, w = r / np.cos(np.pi / n) ** 0.5, width / 2
    t = grid(np.stack([ring(-w, R), ring(w - 0.012, R), ring(w - 0.005, rim - 0.018)], 0), "rubber", wrap=True)
    mid = np.stack([np.arange(n), (np.arange(n) + 1) % n, np.full(n, n)], -1)
    d = Part(np.concatenate([ring(w - 0.032, rim - 0.017), [[0, w - 0.032, 0]]]), None, mid, "disc")
    k = np.pi / arms * 0.52
    g = 2 * np.pi * np.arange(arms) / arms + np.pi / 2
    q = rim - 0.02
    P = np.stack([np.stack([q * np.cos(g + s), 0 * g + w - 0.022, q * np.sin(g + s)], -1) for s in (-k, k)] + [np.stack([-0.06 * np.cos(g), 0 * g + w - 0.022, -0.06 * np.sin(g)], -1)], 1).reshape(-1, 3)
    d = d + Part(P, None, np.arange(3 * arms).reshape(-1, 3), slot)
    for p in (t, d):
        A, B, C_ = (p.P[p.F[:, j]] for j in range(3))
        c = np.cross(B - A, C_ - A)
        bad = (c * ((A + B + C_) / 3 * ([1, 0, 1] if p is t else [0, 1, 0]))).sum(1) < 0
        p.F[bad] = p.F[bad][:, ::-1]
        p.N = face_normals(p.P, p.F)
    return t + d


# ---- the page of signs: places in 0..1, v down as in the picture
SIGNS = {"plate": (0.0, 0.0, 0.25, 0.125), "cluster": (0.5, 0.0, 1.0, 0.25), "screen": (0.0, 0.25, 0.5, 0.5), "stickers": (0.5, 0.25, 1.0, 0.5), "tape": (0.0, 0.5, 1.0, 0.5625), "vent": (0.0, 0.5625, 0.25, 0.6875), "small": (0.25, 0.5625, 0.5, 0.6875)}


def flat_plate(c, n, out):
    """The number plate for the lighter levels: a picture on the skin at c, `out` meters in front of it."""
    n = np.asarray(n, float) * [1, 0, 1]
    n = n / np.linalg.norm(n)
    up = np.array([0, 0, 1]) - n * n[2]
    up = up / np.linalg.norm(up)
    q = lambda y, z: np.array([c[0], y, c[2]]) + up * z + n * out
    return sign("plate", [q(0.145, 0.075), q(-0.145, 0.075), q(-0.145, -0.075), q(0.145, -0.075)]).set(tag=7)


def sign(name, corners, slot="decal"):
    """A flat picture between four corners: top left, top right, bottom right, bottom left, seen from the front."""
    # a grid, not one quad: shade is measured at corners, and the outer ones often sit against a frame
    u0, v0, u1, v1 = SIGNS[name]
    a, b, c, d = np.array(corners, float)
    nx, ny = 8, 4
    x, y = (g.ravel()[:, None] for g in np.meshgrid(np.arange(nx + 1) / nx, np.arange(ny + 1) / ny))
    p = (1 - y) * ((1 - x) * a + x * b) + y * ((1 - x) * d + x * c)
    uv = np.concatenate([u0 + (u1 - u0) * x, v0 + (v1 - v0) * y], 1)
    f = []
    for j in range(ny):
        for i in range(nx):
            k = j * (nx + 1) + i
            f += [[k, k + nx + 2, k + nx + 1], [k, k + 1, k + nx + 2]]
    return Part(p, None, f, slot, uv, LAYERS.index("signs"))


def loft(path, half, thick, slot, k=20, side=0.0, crown=0.0, power=2.6):
    """A cushion: closed sections across y, along a path of (u, z). side: how far the edges rise toward the front face."""
    p = np.asarray(path, float)
    t = unit(np.gradient(p, axis=0))
    n = np.stack([-t[:, 1], t[:, 0]], -1)                      # the side you sit on
    half, thick, side = (np.broadcast_to(np.asarray(v, float), (len(p),)) for v in (half, thick, side))
    g = np.arange(k) * 2 * np.pi / k
    c, s = np.cos(g), np.sin(g)
    y = np.sign(c) * np.abs(c) ** (2 / power)
    h = np.sign(s) * np.abs(s) ** (2 / power)
    d = 0.5 * thick[:, None] * (h - 1) + side[:, None] * np.clip(np.abs(y) - 0.45, 0, 1) ** 1.5 * 2.4 - crown * (1 - np.abs(y))
    P = np.stack([p[:, None, 0] + n[:, None, 0] * d, half[:, None] * y, p[:, None, 1] + n[:, None, 1] * d], -1)
    s0 = grid(P, slot, wrap=True)
    for e in (0, -1):
        ring = P[e]
        s0 = s0 + Part(np.concatenate([ring, ring.mean(0)[None]]), None, np.stack([np.arange(k), (np.arange(k) + 1) % k, np.full(k, k)], -1), slot)
    return outward(s0)


def spline(pts, n):
    """An even curve through points."""
    p = np.asarray(pts, float)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))])
    x = np.linspace(0, d[-1], n)
    m = np.gradient(p, d, axis=0)
    i = np.clip(np.searchsorted(d, x, "right") - 1, 0, len(p) - 2)
    h = (d[i + 1] - d[i])[:, None]
    t = ((x - d[i]) / h[:, 0])[:, None]
    return (2 * t ** 3 - 3 * t ** 2 + 1) * p[i] + (t ** 3 - 2 * t ** 2 + t) * h * m[i] + (-2 * t ** 3 + 3 * t ** 2) * p[i + 1] + (t ** 3 - t ** 2) * h * m[i + 1]


def seat(slot="cloth"):
    """A sport seat. 0 is the hip point; you look toward -u."""
    base = spline([(-0.40, -0.135), (-0.30, -0.098), (-0.12, -0.112), (0.03, -0.128), (0.10, -0.120)], 12)
    a = loft(base, [0.235] * 2 + [0.25] * 10, 0.13, slot, side=0.055)
    back = spline([(0.055, -0.10), (0.115, 0.05), (0.175, 0.22), (0.245, 0.40), (0.290, 0.505)], 14)
    w = np.interp(np.linspace(0, 1, 14), [0, 0.35, 0.72, 1], [0.235, 0.262, 0.215, 0.130])
    b = loft(back, w, 0.115, slot, side=np.interp(np.linspace(0, 1, 14), [0, 0.4, 0.8, 1], [0.05, 0.075, 0.03, 0.0]))
    head = loft(spline([(0.268, 0.525), (0.292, 0.60), (0.318, 0.690)], 7), [0.105, 0.128, 0.135, 0.135, 0.132, 0.122, 0.09], 0.095, slot, k=16)
    posts = join([tube([(0.280, y, 0.47), (0.300, y, 0.55)], 0.007, "trim", 6) for y in (-0.05, 0.05)])
    rail = join([box((-0.13, y, -0.275), (0.56, 0.05, 0.06), 0.01, "plastic", 0) for y in (-0.19, 0.19)]) + box((-0.12, 0, -0.232), (0.44, 0.42, 0.05), 0.02, "plastic", 1)
    return a + b + head + posts + rail


def steering(make="Hyunday", r=0.182):
    """The wheel in its own plane: 0 is the hub, the driver sits toward +u."""
    g = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    flat = np.where(np.sin(g) < -0.86, 0.95, 1.0)
    rim_ = tube(np.stack([0.0 * g, r * flat * np.cos(g), r * flat * np.sin(g)], -1), 0.0155, "plastic", 10, up=(1, 0, 0), closed=True)
    hub = box((-0.012, 0, -0.004), (0.05, 0.135, 0.105), 0.024, "plastic", 2)
    arms = join([box((-0.010, s * 0.115, 0.006), (0.018, 0.13, 0.036), 0.007, "trim", 1) for s in (-1, 1)]) + box((-0.010, 0, -0.105), (0.018, 0.046, 0.12), 0.007, "trim", 1)
    column = tube([(-0.02, 0, 0), (-0.22, 0, 0)], 0.036, "plastic", 10)
    stalks = join([tube([(-0.05, s * 0.03, 0.0), (-0.055, s * 0.15, 0.022)], 0.007, "plastic", 6) for s in (-1, 1)])
    return rim_ + hub + arms + column + stalks + emblem(0.032, make=make).moved(by=(0.0135, 0, -0.002))


def emblem(size, slot="chrome", deep=0.0025, make="Hyunday"):
    """The badge of a make, our own drawings (spec.py, MAKES). Flat in the y z plane, facing +u, `size` wide; drawn with y to the reader's right.
    Hyunday: two upright bands and between them a third one folded like a paper roof. Toyoga: half a disc on a straight bar, the
    sun on the horizon. Merced-Benz: a narrow shield split by one diagonal. Fjord: an F in a hexagonal nut. Tezla: a flat ring
    open at the bottom with a small ripple in the gap."""
    out = Part()

    def slab(q, h=1.0):
        """A convex plate with slanted edges; h: how far each corner stands out."""
        nonlocal out
        q, h = np.array(q, float) * size, np.broadcast_to(np.asarray(h, float), (len(q),)) * deep
        n, c = len(q), q.mean(0)
        top = c + (q - c) * [0.90, 0.95]
        A = np.concatenate([np.stack([np.zeros(n), *q.T], -1), np.stack([h, *top.T], -1)])
        for f in [list(range(n, 2 * n))] + [[i, (i + 1) % n, (i + 1) % n + n, i + n] for i in range(n)]:
            out = out + Part(A[f], None, [[0, i, i + 1] for i in range(1, len(f) - 1)], slot)
    arc = lambda a, b, r, n: [(r * np.cos(t), r * np.sin(t)) for t in np.linspace(np.radians(a), np.radians(b), n)]

    def ring_(a, b, r0, r1, n):
        i, o = arc(a, b, r0, n + 1), arc(a, b, r1, n + 1)
        for k in range(n):
            slab([i[k], o[k], o[k + 1], i[k + 1]])
    if make == "Toyoga":
        slab([(-0.5, -0.27), (0.5, -0.27), (0.46, -0.14), (-0.46, -0.14)])
        q = [(y, z - 0.06) for y, z in arc(0, 180, 0.36, 13)]
        for k in range(12):                                                    # a dome of twelve wedges, high in the middle
            slab([(0.0, -0.06), q[k], q[k + 1]], [2.2, 0.6, 0.6])
    elif make == "Merced-Benz":
        slab([(-0.29, 0.50), (-0.33, -0.12), (0.20, 0.50)], [0.8, 0.8, 1.6])
        slab([(0.29, 0.50), (-0.30, -0.22), (0.0, -0.52), (0.33, -0.12)], [1.6, 0.8, 0.8, 1.0])
    elif make == "Fjord":
        ring_(30, 390, 0.37, 0.50, 6)
        slab([(-0.17, -0.24), (-0.06, -0.24), (-0.06, 0.24), (-0.17, 0.24)], 1.5)
        slab([(-0.06, 0.13), (0.19, 0.13), (0.19, 0.24), (-0.06, 0.24)], 1.5)
        slab([(-0.06, -0.05), (0.12, -0.05), (0.12, 0.06), (-0.06, 0.06)], 1.5)
    elif make == "Tezla":
        ring_(-58, 238, 0.39, 0.50, 20)
        w = [(y, -0.41 + 0.045 * np.sin(y * 26)) for y in np.linspace(-0.20, 0.20, 9)]
        for a, b in zip(w[:-1], w[1:]):
            slab([a, b, (b[0], b[1] + 0.065), (a[0], a[1] + 0.065)])
    else:
        for s in (-1, 1):
            a, b = sorted((s * 0.5, s * 0.33))
            slab([(a, -0.36), (b, -0.36), (b, 0.36), (a, 0.36)])
            q, h = [(-0.285, -0.30), (0.0, 0.02), (0.0, 0.30), (-0.285, -0.02)], [0.5, 2.2, 2.2, 0.5]
            slab(q if s < 0 else [(-y, z) for y, z in q[::-1]], h if s < 0 else h[::-1])
    return out.moved(turn=[[1, 0, 0], [0, -1, 0], [0, 0, 1]])                 # drawn as it is read; y grows to the reader's left


# ---------------------------------------------------------------- wheels: hub at 0, axle along y, outside toward +y
def tire(r=0.325, width=0.235, rim=0.243, k=48):
    """Sidewall with raised letters and a tread, both from pictures; the grooves are deep enough to show at the edge."""
    w = width / 2
    prof = [(rim - 0.006, w - 0.022), (rim + 0.006, w - 0.012), (rim + 0.030, w - 0.001), (rim + 0.056, w), (r - 0.020, w - 0.010), (r - 0.008, w - 0.021), (r - 0.0015, w - 0.036), (r, w - 0.055)]
    n = len(prof)
    full = [(a, b) for a, b in prof] + [(r + 0.0015, 0.0)] + [(a, -b) for a, b in prof[::-1]]
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(np.array(full), axis=0).T))])
    walls = d[4] - d[0]
    shoulder = d[4]
    across = d[len(full) - 5] - d[4]

    def uv(i, g):
        i = i.astype(int)
        return np.where((i <= 4)[..., None], np.stack([-g / (2 * np.pi) * 4, 1 - np.clip(d[i] / walls, 0, 1)], -1),
                        np.where((i >= len(full) - 5)[..., None], np.stack([g / (2 * np.pi) * 4, 1 - np.clip((d[-1] - d[i]) / walls, 0, 1)], -1), np.stack([(d[i] - shoulder) / across, g / (2 * np.pi) * 12], -1)))
    a = lathe(full[:5], k, "rubber", uv=uv, layer=1, sharp=80)
    b = lathe(full[4:-4], k, "rubber", uv=lambda i, g: uv(i + 4.001, g) if False else np.stack([(d[(i + 4).astype(int)] - shoulder) / across, g / (2 * np.pi) * 12], -1), layer=2, sharp=80)
    c = lathe(full[-5:], k, "rubber", uv=lambda i, g: uv(i + len(full) - 5, g), layer=1, sharp=80)
    # smooth over the seams between the three
    t = a + b + c
    key = np.round(t.P, 5)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    s = np.zeros((inv.max() + 1, 3))
    np.add.at(s, inv.ravel(), t.N)
    t.N = unit(s[inv.ravel()])
    _ = n
    return t


def barrel(rim=0.236, width=0.200, face=0.088, k=48, slot="rim"):
    """The drum of the rim: outer lip, a step, and the inside you see between the spokes."""
    w = width / 2
    drum = [(rim - 0.008, -w), (rim - 0.030, -w + 0.02), (rim - 0.030, face - 0.080), (rim - 0.020, face - 0.030), (rim - 0.010, w - 0.012), (rim - 0.004, w + 0.004)]
    return lathe(drum, k, slot, sharp=50) + lathe([(rim - 0.004, w + 0.004), (rim + 0.004, w), (rim + 0.007, w - 0.010)], k, slot, sharp=80)


def spoke(rows, slot="rim", deep=0.030):
    """One arm. rows from hub to rim: (radius, center angle in degrees, width, height of the face, bevel)."""
    P = []
    for r, a, w, h, b in rows:
        g = np.radians(a)
        c, t = np.array([np.cos(g), np.sin(g)]), np.array([-np.sin(g), np.cos(g)])
        line = [(-0.5 * w - 0.10 * b, h - deep), (-0.5 * w, h - 1.4 * b), (-0.5 * w + b, h), (0.5 * w - b, h), (0.5 * w, h - 1.4 * b), (0.5 * w + 0.10 * b, h - deep)]
        P.append([(r * c[0] + q * t[0], v, r * c[1] + q * t[1]) for q, v in line])
    P = np.array(P)
    out = Part()
    for i in range(5):                       # each face with its own normals, so the edges stay crisp
        s = grid(P[:, i:i + 2], slot)
        m = P[:, :].mean((0, 1)) - [0, deep, 0]
        A, B, C = (s.P[s.F[:, j]] for j in range(3))
        n = np.cross(B - A, C - A)
        if (n * ((A + B + C) / 3 - m)).sum() < 0:
            s.F, s.N = s.F[:, ::-1], -s.N
        out = out + s
    return out


def around(part, n, start=0.0):
    out = Part()
    for i in range(n):
        out = out + part.moved(turn=rot("y", start + 360 * i / n))
    return out


def center(r=0.066, h=0.074, bolts=5, slot="rim", make="Hyunday"):
    hub = lathe([(0.0, h), (0.028, h), (0.031, h - 0.003), (0.033, h - 0.010), (r - 0.008, h - 0.012), (r, h - 0.020), (r + 0.004, h - 0.050)], 30, slot, sharp=40)
    nut = lathe([(0.0, h - 0.002), (0.008, h - 0.003), (0.0095, h - 0.014)], 6, "chrome", sharp=20).moved(by=(0.0485, 0, 0))
    return hub + around(nut, bolts, 18) + emblem(0.034, make=make).moved(turn=[[0, -1, 0], [1, 0, 0], [0, 0, 1]]).moved(by=(0, h, 0))


def rim_split():
    """Design A, stock: five arms that split like a folded band, one half higher than the other."""
    a = spoke([(0.050, 0, 0.046, 0.066, 0.004), (0.090, 1, 0.034, 0.070, 0.004), (0.140, 7, 0.021, 0.078, 0.0035), (0.190, 12, 0.017, 0.086, 0.003), (0.226, 14.5, 0.020, 0.089, 0.003)])
    b = spoke([(0.060, -6, 0.030, 0.060, 0.004), (0.095, -8, 0.022, 0.064, 0.004), (0.140, -14, 0.017, 0.073, 0.0035), (0.190, -20, 0.015, 0.083, 0.003), (0.226, -23, 0.018, 0.088, 0.003)], slot="gloss")
    return barrel() + around(a + b, 5, 90) + center()


def rim_fan():
    """Design B, after market: ten narrow blades, dished toward the hub, with a stepped lip and open nuts."""
    a = spoke([(0.052, 0, 0.030, 0.034, 0.003), (0.090, 0, 0.018, 0.036, 0.003), (0.135, 0, 0.0145, 0.044, 0.003), (0.180, 0, 0.0145, 0.056, 0.003), (0.214, 0, 0.022, 0.066, 0.003)], deep=0.026)
    lip = lathe([(0.206, 0.060), (0.212, 0.066), (0.221, 0.072), (0.232, 0.094), (0.2385, 0.100), (0.236, 0.106)], 48, "rim", sharp=40)
    rivets = around(lathe([(0.0, 0.0075), (0.0032, 0.006), (0.0038, 0.0)], 5, "chrome", sharp=20).moved(by=(0.2165, 0.066, 0)), 30)
    return barrel(face=0.07) + around(a, 10, 90) + lip + rivets + center(h=0.044)


def rim_six():
    """After market, the other one: six thick arms that fall in toward the hub, each with a groove, a deep polished lip."""
    a = spoke([(0.050, 0, 0.050, 0.030, 0.005), (0.095, 0, 0.040, 0.034, 0.005), (0.150, 0, 0.034, 0.048, 0.005), (0.190, 0, 0.038, 0.058, 0.004), (0.212, 0, 0.060, 0.062, 0.003)], deep=0.034)
    groove = spoke([(0.080, 0, 0.012, 0.0345, 0.001), (0.150, 0, 0.011, 0.0495, 0.001), (0.195, 0, 0.010, 0.0600, 0.001)], slot="gloss", deep=0.004)
    lip = lathe([(0.204, 0.056), (0.211, 0.060), (0.217, 0.058), (0.227, 0.092), (0.2385, 0.102), (0.236, 0.107)], 48, "chrome", sharp=40)
    return barrel(face=0.066) + around(a + groove, 6, 90) + lip + center(h=0.042)


def rim_disc():
    """Design C: a closed aero face with six slots folded into it."""
    face = lathe([(0.045, 0.070), (0.090, 0.074), (0.150, 0.082), (0.222, 0.090)], 60, "rim", sharp=80)
    blade = spoke([(0.105, 0, 0.012, 0.083, 0.002), (0.150, 8, 0.022, 0.090, 0.002), (0.205, 14, 0.030, 0.096, 0.002)], slot="gloss", deep=0.012)
    return barrel() + face + around(blade, 9, 90) + center(h=0.078)


def brake(r=0.160):
    """The disc, seen between the spokes. It turns with the wheel."""
    uv = lambda i, g: np.stack([g / (2 * np.pi) * 6, i], -1)
    d = lathe([(0.085, 0.030), (r, 0.030)], 40, "disc", uv=uv, layer=LAYERS.index("rotor"), sharp=80)
    return d + lathe([(r, 0.030), (r, 0.004)], 40, "disc", sharp=80) + lathe([(0.060, 0.040), (0.082, 0.040), (0.085, 0.030)], 30, "disc", sharp=30)


def caliper(r=0.160, at=20):
    """Stays still while the wheel turns: a bridge over the disc, behind the axle."""
    g = np.radians(np.linspace(at - 27, at + 27, 11))
    sec = [(r - 0.066, 0.038), (r - 0.060, 0.056), (r - 0.008, 0.060), (r + 0.014, 0.050), (r + 0.016, 0.0), (r - 0.010, -0.012)]
    P = np.array([[(q * np.cos(a), h, q * np.sin(a)) for q, h in sec] for a in g])
    s = Part()
    for i in range(len(sec) - 1):
        s = s + outward(grid(P[:, i:i + 2], "caliper"))
    for e in (0, -1):
        ring = P[e]
        s = s + Part(np.concatenate([ring, ring.mean(0)[None]]), None, np.stack([np.arange(5), np.arange(1, 6), np.full(5, 6)], -1), "caliper")
    c = P.mean((0, 1))
    A, B, C = (s.P[s.F[:, j]] for j in range(3))
    n = np.cross(B - A, C - A)
    f = (n * ((A + B + C) / 3 - c)).sum(1) < 0
    s.F[f] = s.F[f][:, ::-1]
    s.N = np.zeros_like(s.N)
    q = Part(s.P[s.F].reshape(-1, 3), None, np.arange(len(s.F) * 3).reshape(-1, 3), "caliper")
    return q


def fitted(make, k=1.028):
    """A rim drawn at 0.236 m, brought to the tire's size."""
    def f():
        p = make()
        p.P = p.P * [k, 1, k]
        return p
    return f


RIMS = {"split": fitted(rim_split), "fan": fitted(rim_fan), "six": fitted(rim_six), "disc": fitted(rim_disc)}


def wheel(car, name):
    """A type's own wheel from designs.py: (rim, tire with brake disc, caliper) at the tire's true size.
    arms: how many times `rows` stand round the hub; rows: spokes as in spoke(), heights measured from the tire's outer face."""
    q = {**car.d["rims"][name]}
    r, w, seat_ = car.radii[0], car.tw[0], car.radii[0] - q.get("wall", 0.105)          # the tire's wall is what is left beside the rim
    k = seat_ / 0.236
    out = (w - 0.235) / 2
    p = barrel(face=q.get("face", 0.088))
    for rows, slot, *more in q["arms"]:
        n = more[0] if more else q.get("n", 5)
        p = p + around(spoke(rows, slot, deep=q.get("deep", 0.030)), n, q.get("start", 90) + (more[1] if len(more) > 1 else 0))
    if q.get("dish"):                                                                   # a closed face between the arms
        p = p + lathe(q["dish"][0], 60, q["dish"][1], sharp=60)
    if q.get("lip"):
        p = p + lathe([(0.206, 0.060), (0.212, 0.066), (0.221, 0.072), (0.232, 0.094), (0.2385, 0.100), (0.236, 0.106)], 48, "rim", sharp=40)
    p = p + center(h=q.get("hub", 0.074), bolts=q.get("bolts", 5), slot=q.get("hub_slot", "rim"), make=car.spec["make"])
    p.P = p.P * [k, 1, k] + [0, out, 0]
    b = min(0.160 * k, seat_ - 0.052)
    turn = tire(r, w, seat_ + 0.007) + brake(b).moved(by=(0, out, 0))
    return p, turn, caliper(b).moved(by=(0, out, 0))
