"""Palms: a trunk and a crown of real fronds, each a bent and folded sheet of its own, plus the skirt of dead leaves."""
import numpy as np

from .bark import BOOTS
from .core import GOLDEN, UP, rng, rotate, smooth, unit
from .mesh import Mesh, sheet_triangles, tube

SECOND = 0.25  # "kind" of a vertex that uses the model's other bark


def frond_axes(az, lift):
    """Direction out from the crown, side and upper face for a frond at this azimuth and elevation (radians)."""
    out = np.array([np.cos(az), np.sin(az), 0.0])
    d = out * np.cos(lift) + UP * np.sin(lift)
    side = np.array([-np.sin(az), np.cos(az), 0.0])
    return d, side, np.cross(d, side) * -1 if np.cross(d, side)[2] < 0 else np.cross(d, side)


def grid(mesh, P, UV, N, foot, flex, phase, tint):
    """A sheet given as (rows, cols, 3) points."""
    a, b = P.shape[:2]
    tri = sheet_triangles(a, b)
    data = np.zeros((a * b, 4))
    data[:, 0] = 1
    data[:, 1] = np.asarray(flex, float).reshape(-1) if np.ndim(flex) else flex
    data[:, 2], data[:, 3] = phase, tint
    mesh.add(P.reshape(-1, 3), N.reshape(-1, 3), UV.reshape(-1, 2), foot, data, tri)


def sheet_normals(P):
    du, dv = np.gradient(P, axis=1), np.gradient(P, axis=0)
    n = unit(np.cross(du, dv))
    return np.where(n[..., 2:].mean() < 0, -n, n)


def to_sheet(m, u, v):
    """Sprite coordinates in meters from the stem's foot to sheet uv."""
    x = m["origin"][0] + u / m["size"][0]
    y = m["origin"][1] + v / m["size"][1]
    c = m["cell"]
    return np.stack([c[0] + np.clip(x, 0.004, 0.996) * c[2], c[1] + (1 - np.clip(y, 0.004, 0.996)) * c[3]], -1)


def petiole(mesh, pts, width, info, live, foot, phase, tint, level):
    """Leaf stalk: a flat strip folded into a shallow V, colored from the stalk strip of the fan sheet."""
    x0, y0, w, h = info[-1]["stalk"]
    k = len(pts)
    d = unit(np.gradient(pts, axis=0))
    side = unit(np.cross(d, UP) + 1e-6)
    up = unit(np.cross(side, d))
    wd = np.linspace(width * 1.5, width * 0.8, k)[:, None]
    half = h * 0.5
    ys = y0 + (0 if live else half) + half * np.linspace(0.96, 0.04, k)
    if level < 2:
        P = np.stack([pts - side * wd / 2 + up * wd * 0.2, pts - up * wd * 0.35, pts + side * wd / 2 + up * wd * 0.2], 1)
        us = np.array([0.08, 0.5, 0.92])
    else:
        P = np.stack([pts - side * wd / 2, pts + side * wd / 2], 1)
        us = np.array([0.08, 0.92])
    UV = np.stack(np.broadcast_arrays(x0 + w * us[None], ys[:, None]), -1)
    N = np.repeat(up[:, None], len(us), 1) + (us[None, :, None] - 0.5) * 1.2 * side[:, None]
    grid(mesh, P, UV, unit(N), foot, np.repeat(np.linspace(0.05, 0.45, k)[:, None], len(us), 1), phase, tint)


def fan_leaf(mesh, r, foot, az, lift, stalk, scale, info, level, phase, sprite=0, droop=0.55, fold=0.45, sag=0.35):
    """Stalk, then the round pleated blade: folded along its rib, tips and sides bending down."""
    d, side, up = frond_axes(az, lift)
    k = 5 if level < 2 else 3
    s = np.linspace(0, 1, k)[:, None]
    pts = foot + d * s * stalk - UP * sag * stalk * s**2
    tint = float(np.clip(r.normal(0.5, 0.2), 0, 1))
    petiole(mesh, pts, 0.042 * scale / 1.0, info, sprite < 2, foot, phase, tint, level)
    e = unit(pts[-1] - pts[-2])
    e = unit(e - UP * droop * 0.45)
    side = unit(np.cross(e, UP) * -1 if abs(e[2]) < 0.98 else side)
    roll = r.normal(0, 0.28)
    side = rotate(side, e, roll)
    n = unit(np.cross(e, side))
    n = -n if n[2] < 0 else n
    m = info[sprite]
    R = 0.62 * scale
    cols, rows = ((11, 9), (7, 6), (3, 3))[level]
    x = np.linspace(-1, 1, cols)
    y = np.linspace(-0.62, 1.0, rows)
    X, Y = np.meshgrid(x, y)
    # keep the outline round: corners pulled in
    q = np.sqrt(np.clip(1 - 0.42 * np.minimum(X**2, Y**2), 0.3, 1))
    X, Y = X * q, Y * q
    rho2 = X**2 + Y**2
    bend = droop * (0.40 * rho2 + 0.30 * np.maximum(Y, 0) ** 2)
    P = pts[-1] + e * (Y * R * (1 - 0.22 * bend))[..., None] + side * (X * R * np.cos(fold * np.abs(X)))[..., None] + n * (np.abs(X) * np.sin(fold) * R * 0.8 - bend * R)[..., None]
    P = P - UP * (bend * R * 0.35)[..., None]
    UV = to_sheet(m, X * 0.62, Y * 0.62)
    N = sheet_normals(P)
    grid(mesh, P, UV, N, foot, 0.45 + 0.5 * np.clip(rho2, 0, 1), phase, tint)


def hanging_leaf(mesh, r, foot, az, spread, length, info, level, phase, sprite):
    """A dead leaf in the skirt, hanging against the trunk."""
    out = np.array([np.cos(az), np.sin(az), 0.0])
    side = np.array([-np.sin(az), np.cos(az), 0.0])
    m = info[sprite]
    x0, x1 = (m["box"][0] - m["origin"][0]) * m["size"][0], (m["box"][2] - m["origin"][0]) * m["size"][0]
    y0, y1 = (m["box"][1] - m["origin"][1]) * m["size"][1], (m["box"][3] - m["origin"][1]) * m["size"][1]
    s = length / (y1 - min(y0, 0))
    ys = np.linspace(y0, y1, (5, 3, 2)[level])
    xs = np.array([x0, 0, x1]) if level < 2 else np.array([x0, x1])
    X, Y = np.meshgrid(xs, ys)
    t = (Y - y0) / (y1 - y0)
    drop = foot + out * (spread * np.sin(np.clip(t * 1.9, 0, 1.6)))[..., None] - UP * ((Y - y0) * s)[..., None]
    P = drop + side * (X * s * 0.72)[..., None] - out * (np.abs(X) * s * 0.55)[..., None]
    N = unit(np.broadcast_to(out + 0.25 * UP, P.shape) + side * (np.sign(X) * 0.45)[..., None])
    grid(mesh, P, to_sheet(m, X, Y), N, foot, 0.1 + 0.25 * t, phase, float(np.clip(r.normal(0.45, 0.25), 0, 1)))


def feather_leaf(mesh, r, foot, az, lift, length, curve, info, level, phase, sprite=0, width=1.0):
    """A date palm frond: the rib bends under its weight, leaflets rise from it in a V and close up towards the tip."""
    d, side, up = frond_axes(az, lift)
    m = info[sprite]
    k = (13, 9, 5)[level]
    s = np.linspace(0, 1, k)
    pts = [foot]
    ang = lift
    out = np.array([np.cos(az), np.sin(az), 0.0])
    twist = r.normal(0, 0.12)
    dirs = []
    for i in range(k - 1):
        a = ang - curve * ((s[i] + s[i + 1]) / 2) ** 1.25
        v = out * np.cos(a) + UP * np.sin(a) + side * twist * s[i]
        dirs.append(unit(v))
        pts.append(pts[-1] + dirs[-1] * length / (k - 1))
    pts = np.array(pts)
    D = unit(np.gradient(pts, axis=0))
    S = unit(np.cross(D, np.broadcast_to(UP, D.shape)) + 1e-5 * side)
    roll = r.normal(0, 0.30) + np.linspace(0, r.normal(0, 0.5), k)
    S = rotate(S, D, roll)
    N = unit(np.cross(S, D))
    x0, x1 = (m["box"][0] - m["origin"][0]) * m["size"][0], (m["box"][2] - m["origin"][0]) * m["size"][0]
    y0, y1 = 0.0, (m["box"][3] - m["origin"][1]) * m["size"][1]
    vee = np.radians(np.interp(s, [0, 0.5, 1], [34, 24, 10]))[:, None]
    w0, w1 = abs(x0) * width, abs(x1) * width
    L = pts - S * w0 * np.cos(vee) + N * w0 * np.sin(vee)
    Q = pts + S * w1 * np.cos(vee) + N * w1 * np.sin(vee)
    P = np.stack([L, pts, Q], 1)
    X = np.broadcast_to(np.array([x0, 0, x1]), (k, 3))
    Y = np.broadcast_to((y0 + (y1 - y0) * s)[:, None], (k, 3))
    nl = unit(N * np.cos(vee) + S * np.sin(vee))
    nq = unit(N * np.cos(vee) - S * np.sin(vee))
    grid(mesh, P, to_sheet(m, X, Y), np.stack([nl, N, nq], 1), foot, np.repeat((0.08 + 0.7 * s**1.5)[:, None], 3, 1), phase, float(np.clip(r.normal(0.5, 0.2), 0, 1)))


def trunk(mesh, spec, r, level, foot=np.zeros(3), top=None, H=None):
    """The trunk. Returns its top, and a function (height) -> (center, radius)."""
    H = H or spec["trunk"]
    n = max(6, int(H / (0.45, 0.9, 3.0)[level]))
    z = np.r_[-0.3, np.linspace(0, 1, n + 1) * H]
    if level < 2:
        z = np.unique(np.r_[z, [0.06, 0.14, 0.25, 0.4, 0.65, 1.0], H - np.array([1.3, 0.9, 0.5, 0.2])])
        z = z[(z >= -0.31) & (z <= H + 1e-6)]
    bow = spec.get("bow", 0.0) * H
    a = r.uniform(0, 6.28)
    end = np.array([0, 0, H]) if top is None else np.asarray(top) - foot
    f = spec.get("foot_flare", 0.42)
    ph = r.uniform(0, 6.28)
    rough = spec.get("rough", 0.015)
    thick = max(g for _, g in spec["girth"])
    sides = ((30, 18, 9) if thick > 0.24 else (22, 14, 7) if thick > 0.1 else (10, 8, 5))[level]

    def at(z):
        z = np.asarray(z, float)
        t = np.clip(z / H, 0, 1)
        pts = foot + t[..., None] * (end * [1, 1, 0]) + np.stack([np.cos(a) * bow * np.sin(np.pi * t) * 0.8, np.sin(a) * bow * np.sin(np.pi * t) * 0.8, z], -1)
        rad = np.interp(t, *zip(*spec["girth"])) * (1 + f * np.exp(-np.maximum(z, 0) / 0.30))
        if spec.get("bulb"):  # the ball of cut leaf stalks under a date palm's crown
            rad = rad + spec["bulb"] * np.exp(-(((H - z) - 0.65) / 0.50) ** 2)
        return pts, rad

    def piece(z, bark, cap, kind=0.0, tint=0.5):
        pts, rad = at(z)
        # rings, old roots at the foot, and never quite round
        shape = lambda th, i: (1 + rough * np.sin(3 * th[None] + ph + z[i][:, None] * 5) + rough * np.sin(7 * th[None] - z[i][:, None] * 9)
                               + 0.10 * np.exp(-np.maximum(z[i], 0) / 0.12)[:, None] * np.cos(9 * th[None] + ph) * np.cos(4 * th[None] - ph))
        part = Mesh()
        tube(part, pts, rad, sides, bark, 0.30 * np.clip(z / H, 0, 1) ** 2, 0.0, tint, shape, cap=cap)
        d = part.data[0].copy()
        d[:, 0] = kind
        mesh.add(part.pos[0], part.nrm[0], part.uv[0], part.pivot[0], d, part.tri[0])

    cut = spec.get("booted")
    if cut:
        piece(np.r_[z[z < cut - 0.05], cut + 0.12], spec["bark_tile"], False, 0.0, 0.42)
        piece(np.r_[cut - 0.05, z[z > cut + 0.02]], spec["second_tile"], True, SECOND, 0.36 if level < 2 else 0.5)
    else:
        piece(z, spec["bark_tile"], True)
    return at(H)[0], at


def leaf_bases(mesh, spec, r, at, level):
    """The criss-cross of old leaf bases on a California fan palm, modelled: split stubs that lean out and up, and the
    ragged dark collar where the trimming stopped."""
    lo, hi = spec["booted"], spec["trunk"] - 0.25
    dz = (0.092, 0.150)[level]
    rows = int((hi - lo) / dz)
    P, N, UV, piv, D, T = [], [], [], [], [], []
    count = 0

    def stub(z, az, w, h, lean, tint, curl=0.0):
        nonlocal count
        c, rad = at(z)
        out = np.array([np.cos(az), np.sin(az), 0.0])
        side = np.array([-np.sin(az), np.cos(az), 0.0])
        skew = r.normal(0, 0.12)
        up = unit(UP + side * skew)
        foot = c + out * (rad - 0.012)
        e = lambda x, y, o: foot + side * (x * w) + up * (y * h) + out * o
        notch = r.uniform(0.55, 0.85)
        tl, tr = r.uniform(0.85, 1.12, 2)
        q = [e(-0.52, 0, 0.0), e(0, -0.05, 0.030), e(0.52, 0, 0.0),
             e(-0.46, 0.55, lean * 0.50), e(0, 0.50, lean * 0.62 + 0.016), e(0.46, 0.55, lean * 0.50),
             e(-0.36, tl, lean - curl * h * 0.4), e(0, notch, lean * 0.86), e(0.36, tr, lean - curl * h * 0.4)]
        s = 0.55
        n = [out - side * s, out, out + side * s] * 3
        n = unit(np.array(n) + UP * 0.12)
        # onto one painted stub of the bark picture
        row, col = int(r.integers(0, BOOTS[1])), int(r.integers(0, BOOTS[0]))
        u0, v0 = (col + 0.5 + 0.5 * (row % 2)) / BOOTS[0], (row + 0.5) / BOOTS[1]
        uv = np.array([[-0.5, -0.8], [0, -0.8], [0.5, -0.8], [-0.4, 0], [0, 0], [0.4, 0], [-0.25, 0.7], [0, 0.45], [0.25, 0.7]]) * [0.62 / BOOTS[0], 0.62 / BOOTS[1]]
        P.append(np.array(q)); N.append(n); UV.append(uv + [u0, 1 - v0]); piv.append(np.repeat(c[None], 9, 0))
        d = np.zeros((9, 4))
        d[:, 0], d[:, 1] = SECOND, 0.30 * (z / spec["trunk"]) ** 2
        d[:, 3] = np.clip(tint + np.array([-0.16] * 3 + [0.0] * 3 + [0.10] * 3), 0, 1)
        D.append(d)
        T.append(np.array([[0, 1, 4], [0, 4, 3], [1, 2, 5], [1, 5, 4], [3, 4, 7], [3, 7, 6], [4, 5, 8], [4, 8, 7]]) + count)
        count += 9

    for k in range(rows):
        z = lo + 0.10 + k * dz
        around = max(6, int(round(2 * np.pi * float(at(z)[1]) / (0.185 if level == 0 else 0.235))))
        for j in range(around):
            if r.random() < 0.05:
                continue
            az = (j + 0.5 * (k % 2)) * 2 * np.pi / around + r.normal(0, 0.05)
            stub(z + r.normal(0, 0.012), az, (0.19, 0.25)[level] * r.uniform(0.85, 1.15), (0.17, 0.24)[level] * r.uniform(0.8, 1.25), r.uniform(0.045, 0.085), np.clip(r.normal(0.58, 0.13), 0.2, 0.95))
    for j in range((34, 20)[level]):  # the collar: old bases that curl away and turn black
        az = j * GOLDEN + r.normal(0, 0.1)
        down = r.random() < 0.55
        stub(lo + r.uniform(-0.16, 0.20), az, r.uniform(0.17, 0.26), (-1 if down else 1) * r.uniform(0.20, 0.34), r.uniform(0.09, 0.17), r.uniform(0.02, 0.22) if down else r.uniform(0.12, 0.5), 0.3)
    mesh.add(np.concatenate(P), np.concatenate(N), np.concatenate(UV), np.concatenate(piv), np.concatenate(D), np.concatenate(T), 8)


def build_fan(mesh, spec, r, info, level):
    """Washingtonia and windmill palm: long stalks, round fans, old leaves hanging below."""
    top, at = trunk(mesh, spec, r, level)
    if spec.get("booted") and level < 2:
        leaf_bases(mesh, spec, r, at, level)
    r = rng("crown", spec["name"])  # the same crown at every level
    n = spec["fronds"]
    for i in range(n):
        f = (i + 0.5) / n  # 0 youngest, 1 oldest
        lift = np.radians(np.interp(f, [0, 0.14, 0.45, 0.78, 1], [87, 74, 42, 2, -36])) + r.normal(0, 0.13)
        az = i * GOLDEN + r.normal(0, 0.12)
        foot = top + np.array([np.cos(az), np.sin(az), 0]) * 0.10 - UP * 0.55 * f
        fan_leaf(mesh, r, foot, az, lift, spec["stalk"] * np.interp(f, [0, 0.2, 0.6, 1], [0.62, 0.92, 1.06, 0.92]) * r.uniform(0.86, 1.12), spec["fan"] * np.interp(f, [0, 0.1, 1], [0.62, 0.9, 1.0]) * r.uniform(0.92, 1.08),
                 info, level, (i * 0.618) % 1, sprite=0 if f < 0.84 else 1, droop=np.interp(f, [0, 0.5, 1], [0.10, 0.42, 0.95]), fold=np.interp(f, [0, 0.2, 1], [1.0, 0.55, 0.35]), sag=np.interp(f, [0, 0.4, 1], [0.02, 0.15, 0.34]))
    girth = spec["girth"][-1][1]
    # dead leaves: first some that still stick out, then the thatch against the trunk
    m = spec.get("dead", 0)
    m = m if level < 2 else m // 2
    for i in range(m):
        az = i * GOLDEN * 1.3 + 0.7
        f = (i + r.uniform(0.2, 0.8)) / m
        z = -0.55 - f * spec["skirt"]
        foot = top + np.array([np.cos(az), np.sin(az), 0]) * (girth * 0.9) + UP * z
        spread = np.interp(f, [0, 0.25, 1], spec.get("skirt_wide", (0.55, 0.42, 0.16))) * r.uniform(0.7, 1.3)
        hanging_leaf(mesh, r, foot, az, spread, spec.get("dead_length", 1.25) * r.uniform(0.75, 1.15), info, level, (i * 0.618) % 1, 3 if r.random() < 0.72 else 2)


def build_date(mesh, spec, r, info, level):
    """Canary Island date palm: stout trunk, cut-stalk ball, a dense fountain of long feather leaves."""
    top, _ = trunk(mesh, spec, r, level)
    n = spec["fronds"] if level < 2 else int(spec["fronds"] * 0.72)
    for i in range(n):
        f = (i + 0.5) / n
        lift = np.radians(np.interp(f, [0, 0.10, 0.35, 0.7, 1], [86, 74, 50, 12, -24])) + r.normal(0, 0.08)
        az = i * GOLDEN + r.normal(0, 0.10)
        foot = top + np.array([np.cos(az), np.sin(az), 0]) * np.interp(f, [0, 1], [0.05, 0.34]) - UP * 0.75 * f + UP * 0.1
        L = spec["frond"] * np.interp(f, [0, 0.12, 0.5, 1], [0.62, 0.9, 1.0, 0.92]) * r.uniform(0.92, 1.07)
        curve = np.radians(np.interp(f, [0, 0.3, 0.7, 1], [30, 72, 82, 62])) * r.uniform(0.85, 1.15)
        feather_leaf(mesh, r, foot, az, lift, L, curve, info, level, (i * 0.618) % 1, 0, width=(1.0 if level < 2 else 1.25))
    for i in range(spec.get("dead", 0) if level < 2 else spec.get("dead", 0) // 2):
        az = i * GOLDEN * 1.7
        foot = top + np.array([np.cos(az), np.sin(az), 0]) * 0.36 - UP * r.uniform(0.7, 1.0)
        feather_leaf(mesh, r, foot, az, np.radians(-30), spec["frond"] * 0.75, np.radians(48), info, level, (i * 0.618) % 1, 1, width=0.8)


def build_clump(mesh, spec, r, info, level):
    """Mediterranean fan palm: several short leaning trunks, small stiff fans down to the ground."""
    n = spec["stems"]
    for s in range(n):
        az0 = s * 2 * np.pi / n + r.normal(0, 0.3)
        h = spec["heights"][s % len(spec["heights"])]
        lean = spec.get("lean", 0.32) * r.uniform(0.6, 1.2) * h
        foot = np.array([np.cos(az0), np.sin(az0), 0]) * spec.get("gap", 0.32) * r.uniform(0.6, 1.2)
        end = foot + np.array([np.cos(az0) * lean, np.sin(az0) * lean, h])
        top, _ = trunk(mesh, spec, r, level, foot, end, h)
        m = spec["fronds"]
        for i in range(m):
            f = (i + 0.5) / m
            lift = np.radians(np.interp(f, [0, 0.15, 0.5, 1], [82, 64, 26, -28])) + r.normal(0, 0.1)
            az = i * GOLDEN + s + r.normal(0, 0.15)
            fan_leaf(mesh, r, top + np.array([np.cos(az), np.sin(az), 0]) * 0.05 - UP * 0.22 * f, az, lift, spec["stalk"] * r.uniform(0.85, 1.15), spec["fan"] * r.uniform(0.85, 1.1), info, level,
                     ((i + s * 7) * 0.618) % 1, sprite=0 if f < 0.85 else 1, droop=0.15 + 0.25 * f, fold=0.6 - 0.25 * f, sag=0.10)
        for i in range(spec.get("dead", 0)):
            az = i * GOLDEN * 1.3 + s
            foot2 = top + np.array([np.cos(az), np.sin(az), 0]) * 0.08 - UP * (0.25 + 0.5 * i / max(1, spec["dead"]) * h * 0.6)
            hanging_leaf(mesh, r, foot2, az, 0.22, min(0.55, h * 0.5), info, level, (i * 0.618) % 1, 3)
