"""Procedural textures for the Campus Village kit. numpy only, seeded, no photo input, same bytes every run.

    brick   running bond, 10 stretchers x 30 courses = 2.032 m square, full colour + normal
    panel   precast stucco, 2 x 2 modules with a joint on every module edge; neutral grey, tinted by vertex colour
    seam    standing-seam metal, 4 seams = 1.8 m square, full colour + normal
    rooms   what is behind the glass: small ray-traced rooms with blinds, curtains, bunks, desks, lamps + emission

The facade cells of the distant models are painted by kit.far_atlas() from the same colours and rooms.
Images are row 0 = top. UV v runs up, so v = 1 - row / height.
"""
import math
import os
import struct
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, "textures")

BRICK_M = 2.032       # texture size in meters
SEAM_M = 1.8


# ------------------------------------------------------------------------------------------------ helpers
def srgb(x):
    x = np.clip(np.asarray(x, dtype=np.float64), 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def lin(h):
    """'#rrggbb' -> linear rgb tuple."""
    v = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return tuple(float(q) for q in np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4))


def write_png(path, img):
    """img: float 0..1 (h, w, 3), already display-encoded. Deterministic bytes."""
    a = np.clip(np.rint(np.asarray(img) * 255), 0, 255).astype(np.uint8)
    h, w = a.shape[:2]
    raw = np.zeros((h, 1 + w * 3), np.uint8)
    raw[:, 1:] = a.reshape(h, -1)
    # filter type 2 (up) keeps smooth textures small on disk
    raw[1:, 1:] = (a[1:].astype(np.int16) - a[:-1].astype(np.int16)).astype(np.uint8).reshape(h - 1, -1)
    raw[1:, 0] = 2

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw.tobytes(), 6)) + chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        with open(path, "rb") as f:
            if f.read() == data:
                return path
    with open(path, "wb") as f:
        f.write(data)
    return path


def noise(n, cells, rng, octaves=1, falloff=0.5):
    """Tileable value noise, n x n, zero mean, unit-ish range."""
    out = np.zeros((n, n))
    amp = 1.0
    for _ in range(octaves):
        c = min(cells, n)
        g = rng.random((c, c)) * 2 - 1
        x = np.arange(n) * c / n
        i = np.floor(x).astype(int)
        f = x - i
        f = f * f * (3 - 2 * f)
        a = g[i % c][:, i % c]
        b = g[i % c][:, (i + 1) % c]
        d = g[(i + 1) % c][:, i % c]
        e = g[(i + 1) % c][:, (i + 1) % c]
        fx, fy = f[None, :], f[:, None]
        out += amp * ((a * (1 - fx) + b * fx) * (1 - fy) + (d * (1 - fx) + e * fx) * fy)
        amp *= falloff
        cells *= 2
    return out


def blur(a, r):
    """Tileable box blur, three passes."""
    if r < 1:
        return a
    k = 2 * r + 1
    for _ in range(3):
        for ax in (0, 1):
            c = np.cumsum(np.concatenate([np.take(a, range(-r - 1, 0), axis=ax), a, np.take(a, range(0, r), axis=ax)], axis=ax), axis=ax)
            n = a.shape[ax]
            a = (np.take(c, range(k, k + n), axis=ax) - np.take(c, range(0, n), axis=ax)) / k
    return a


def normal_map(h, px_per_m, strength=1.0):
    """Height in meters -> tangent-space normal map (OpenGL, +Y up)."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * px_per_m * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * px_per_m * strength     # rows run down, so +dy is toward -v
    n = np.stack([-dx, dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def down(a, k):
    h, w = a.shape[:2]
    return a.reshape(h // k, k, w // k, k, -1).mean((1, 3))


# ------------------------------------------------------------------------------------------------ surfaces
def brick(n=1024):
    rng = np.random.default_rng(4101)
    cols, rows = 10, 30
    y = (np.arange(n) + 0.5) / n * rows
    x = (np.arange(n) + 0.5) / n * cols
    r = np.floor(y).astype(int)
    fy = y - r
    X = x[None, :] + 0.5 * (r % 2)[:, None]
    c = np.floor(X).astype(int) % cols
    fx = X - np.floor(X)
    # distance to the mortar joint, in meters
    dx = np.minimum(fx, 1 - fx) * BRICK_M / cols
    dy = (np.minimum(fy, 1 - fy) * BRICK_M / rows)[:, None] * np.ones((1, n))
    edge = np.minimum(dx, dy) + 0.0009 * noise(n, 64, rng, 2)
    face = np.clip((edge - 0.0042) / 0.0022, 0, 1)
    tone = rng.random((rows, cols))
    hue = rng.random((rows, cols))
    t = tone[r[:, None], c]
    q = hue[r[:, None], c]
    base = np.array(lin("#924f3c"))
    dark = np.array(lin("#783f31"))
    warm = np.array(lin("#a35e46"))
    col = base[None, None] * np.ones((n, n, 1))
    col = col + (dark - base) * np.clip((t - 0.62) / 0.38, 0, 1)[..., None] * 0.9
    col = col + (warm - base) * np.clip((0.34 - t) / 0.34, 0, 1)[..., None] * 0.8
    col *= (0.96 + 0.08 * q)[..., None]
    g = noise(n, 128, rng, 3, 0.6)
    m = noise(n, 5, rng, 3, 0.55)
    col *= (1 + 0.07 * g + 0.035 * m)[..., None]
    mortar = np.array(lin("#9f8d7d")) * (1 + 0.08 * noise(n, 96, rng, 2) + 0.05 * m)[..., None]
    img = mortar * (1 - face[..., None]) + col * face[..., None]
    h = 0.0045 * blur(face, 1) + 0.00035 * g * face
    return srgb(img), down(normal_map(h, n / BRICK_M, 0.8), 2)


def panel(n=1024):
    """2 x 2 precast modules. The joint is 14 mm on a 3 m module; colour is neutral with mean close to 1."""
    rng = np.random.default_rng(4102)
    m = n // 2
    x = (np.arange(n) % m + 0.5) / m
    d = np.minimum(x, 1 - x) * m            # pixels to the module edge
    e = np.minimum(d[None, :], d[:, None])
    groove = np.clip((2.6 - e) / 1.3, 0, 1)
    tone = np.array([[0.0, 0.7], [-0.8, 0.25]])[np.arange(n)[:, None] // m, np.arange(n)[None, :] // m]
    fine = noise(n, 256, rng, 2, 0.7)
    cloud = noise(n, 6, rng, 4, 0.55)
    streak = blur(noise(n, 48, rng, 2), 0)
    streak = np.mean([np.roll(streak, k, 0) for k in range(0, 160, 8)], 0)
    v = 0.955 + 0.016 * tone + 0.022 * fine + 0.02 * cloud + 0.018 * streak
    v = v * (1 - 0.42 * groove)
    img = np.repeat(np.clip(v, 0, 1)[..., None], 3, -1) * np.array([1.0, 0.998, 0.99])
    h = -0.006 * groove + 0.0011 * fine
    return srgb(img), down(normal_map(blur(h, 1), n / 6.1, 0.9), 2)


def seam(n=512):
    rng = np.random.default_rng(4103)
    x = (np.arange(n) + 0.5) / n * 4
    f = np.abs(x - np.floor(x) - 0.5)       # 0.5 at a panel edge, where the seam stands
    d = (0.5 - f) * SEAM_M / 4              # meters from the seam axis
    rib = np.clip((0.016 - d) / 0.006, 0, 1)
    tone = rng.random(4)[np.floor(x).astype(int)] - 0.5
    base = np.array(lin("#823a2e"))
    wave = noise(n, 4, rng, 3)
    grain = noise(n, 128, rng, 2)
    v = (1 + 0.07 * tone)[None, :] * (1 + 0.045 * wave + 0.03 * grain)
    v = v * (1 + 0.16 * rib - 0.34 * np.clip((0.030 - d) / 0.010, 0, 1) * (1 - rib))[None, :]
    img = base[None, None] * v[..., None]
    h = np.repeat((0.03 * rib)[None, :], n, 0) + 0.0012 * wave
    return srgb(img), normal_map(h, n / SEAM_M, 0.55)


# ------------------------------------------------------------------------------------------------ rooms behind the glass
ROOM_N = 1024
#   class: (columns, rows, cell width, cell height, first row in pixels, physical width, physical height)
ROOM_GRID = {"W": (8, 3, 128, 160, 0, 1.15, 1.55), "T": (8, 1, 128, 240, 480, 1.20, 2.35), "S": (4, 1, 256, 304, 720, 2.45, 3.05)}
LIT = {"W": {3, 9, 12, 17, 22}, "T": {2, 5}, "S": {1, 3}}


def room_uv(cls, i):
    """(u0, v0, u1, v1) of a room cell, pulled in by one pixel so neighbours never bleed."""
    nc, nr, w, h, y0, _, _ = ROOM_GRID[cls]
    i %= nc * nr
    c, r = i % nc, i // nc
    x0, yt = c * w + 1.5, y0 + r * h + 1.5
    return x0 / ROOM_N, 1 - (yt + h - 3) / ROOM_N, (x0 + w - 3) / ROOM_N, 1 - yt / ROOM_N


def _trace(w, h, pw, ph, rng, lit, look_up, wide, kind):
    """One room seen through a pw x ph meter opening. Returns linear colour and emission."""
    X, Z = np.meshgrid((np.arange(w) + 0.5) / w * pw - pw / 2, ph - (np.arange(h) + 0.5) / h * ph)
    eye = np.array([rng.uniform(-3, 3), -16.0, ph / 2 - look_up])
    D = np.stack([X - eye[0], np.full_like(X, 16.0), Z - eye[2]], -1)
    D /= np.linalg.norm(D, axis=-1, keepdims=True)
    O = np.stack([X, np.zeros_like(X), Z], -1)
    sill = 0.65 if kind == "W" else 0.05
    zf, zc = -sill, 2.55 - sill
    half = (3.9 if wide else 1.75)
    ox = rng.uniform(-0.5, 0.5) if not wide else 0.0
    depth = rng.uniform(3.4, 4.6) if not wide else 6.5
    wall = np.array([0.60, 0.56, 0.49]) * rng.uniform(0.85, 1.1)
    best = np.full((h, w), 1e9)
    col = np.zeros((h, w, 3))
    nrm_y = np.zeros((h, w))

    def plane(ax, val, c):
        nonlocal best
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (val - O[..., ax]) / D[..., ax]
        ok = (t > 1e-4) & (t < best)
        best = np.where(ok, t, best)
        col[ok] = c
    plane(1, depth, wall)
    plane(0, half + ox, wall * 0.92)
    plane(0, -half + ox, wall * 0.92)
    plane(2, zc, np.array([0.66, 0.65, 0.61]))
    plane(2, zf, np.array([0.20, 0.17, 0.15]))

    def box(lo, hi, c):
        nonlocal best
        lo, hi = np.array(lo, float), np.array(hi, float)
        with np.errstate(divide="ignore", invalid="ignore"):
            t0 = (lo - O) / D
            t1 = (hi - O) / D
        a = np.minimum(t0, t1)
        b = np.maximum(t0, t1)
        tn, tx = a.max(-1), b.min(-1)
        ok = (tn < tx) & (tn > 1e-4) & (tn < best)
        best = np.where(ok, tn, best)
        ax = a.argmax(-1)
        shade = np.choose(ax, [0.72, 0.9, 1.1])
        col[ok] = (np.array(c)[None] * shade[ok][:, None])

    if wide and kind == "S":            # lounge or stair landing: columns, a stair flight, a sofa
        if rng.random() < 0.5:
            for k in range(9):
                box((-2.6 + 0.3 * k, 3.0, zf + 0.17 * k), (-2.3 + 0.3 * k, 4.4, zf + 0.17 * (k + 1)), (0.42, 0.40, 0.37))
            box((-2.8, 4.4, zf), (0.3, 4.5, zf + 2.4), (0.52, 0.49, 0.43))
        else:
            box((-1.6, 2.2, zf), (0.6, 3.0, zf + 0.45), (0.12, 0.17, 0.22))
            box((-1.6, 2.9, zf), (0.6, 3.1, zf + 0.85), (0.10, 0.15, 0.20))
            box((1.2, 3.4, zf), (1.9, 4.0, zf + 0.75), (0.35, 0.24, 0.14))
    else:                               # bedroom: bunk or bed, desk with things on it, shelf, posters (plain colour blocks)
        s = 1 if rng.random() < 0.5 else -1
        a = ox + s * (half - 1.0)
        b = ox + s * half
        lo, hi = min(a, b), max(a, b)
        wood = np.array([0.36, 0.23, 0.12]) * rng.uniform(0.7, 1.2)
        if rng.random() < 0.6:
            box((lo, 1.0, zf + 1.35), (hi, 3.0, zf + 1.62), np.array([rng.uniform(.15, .5), rng.uniform(.15, .4), rng.uniform(.15, .5)]))
            for yy in (1.0, 2.94):
                for xx in (lo, hi - 0.06):
                    box((xx, yy, zf), (xx + 0.06, yy + 0.06, zf + 1.9), wood)
        else:
            box((lo, 0.9, zf + 0.35), (hi, 2.9, zf + 0.62), np.array([rng.uniform(.2, .55), rng.uniform(.2, .5), rng.uniform(.2, .55)]))
        a = ox - s * (half - 0.65)
        b = ox - s * half
        lo, hi = min(a, b), max(a, b)
        box((lo, 0.35, zf + 0.72), (hi, 1.75, zf + 0.76), wood)
        box((lo + 0.1, 0.8, zf + 0.76), (lo + 0.5, 1.0, zf + 1.12), (0.05, 0.05, 0.06))
        box((lo, 1.9, zf), (hi, 2.9, zf + 2.05), wood * 1.15)
        for _ in range(rng.integers(1, 4)):
            px, pz = ox + rng.uniform(-half + 0.3, half - 0.8), zf + rng.uniform(1.2, 1.7)
            box((px, depth - 0.02, pz), (px + rng.uniform(.3, .6), depth + 0.01, pz + rng.uniform(.4, .7)), rng.uniform(0.08, 0.6, 3))
    P = O + D * best[..., None]
    day = 0.50 / (1 + (P[..., 1] / 1.5) ** 2) + 0.055
    img = col * day[..., None] * np.array([0.92, 1.0, 1.06])
    emit = np.zeros_like(img)
    if lit:
        warm = np.array([1.0, 0.80, 0.52]) if rng.random() < 0.7 else np.array([0.92, 0.97, 1.0])
        lamp = np.array([ox + rng.uniform(-0.6, 0.6), rng.uniform(1.6, 2.4), zc - 0.12])
        d2 = ((P - lamp) ** 2).sum(-1)
        emit = col * (0.95 / (0.55 + d2))[..., None] * warm
        dl = np.linalg.norm(np.cross(D, lamp - O), axis=-1)
        glow = np.clip(1.25 - dl / 0.16, 0, 1) * (best > 1.2)
        emit = emit + glow[..., None] * warm * 1.1
    return img, emit, X, Z


def rooms_linear():
    """(room atlas, glow atlas at half size), linear colour, computed once per run."""
    if not _ROOMS:
        _ROOMS.extend(_paint_rooms())
    return _ROOMS


_ROOMS = []


def _paint_rooms():
    N = ROOM_N
    base = np.zeros((N, N, 3))
    glow = np.zeros((N, N, 3))
    for cls, (nc, nr, w, h, y0, pw, ph) in ROOM_GRID.items():
        for i in range(nc * nr):
            rng = np.random.default_rng(5000 + 100 * ord(cls) + i)
            k = 2                                                   # supersample
            lit = i in LIT[cls]
            up = rng.uniform(5, 13) if i % 4 else rng.uniform(-1, 1.5)
            img, em, X, Z = _trace(w * k, h * k, pw, ph, rng, lit, up, cls == "S", cls)
            z = Z / ph
            x = X / pw + 0.5
            cover = np.zeros(z.shape)
            cloth = np.zeros(z.shape + (3,))
            style = (i * 7 + ord(cls)) % 8
            if cls != "S":
                if style in (0, 1, 2, 4):                           # horizontal blind, drawn part way
                    drop = {0: 1.0, 1: rng.uniform(.35, .6), 2: rng.uniform(.62, .85), 4: rng.uniform(.12, .3)}[style]
                    m = z > 1 - drop
                    s = 0.80 + 0.20 * np.cos(Z * 2 * np.pi / 0.052)
                    c = np.array([0.56, 0.54, 0.48]) * rng.uniform(0.8, 1.08)
                    cloth[m] = c * s[m][:, None]
                    cover[m] = 0.93
                    rail = (z > 1 - drop) & (z < 1 - drop + 0.022)
                    cloth[rail] = c * 1.15
                elif style in (3, 6):                               # curtains drawn to the sides
                    a, b = rng.uniform(.12, .42), rng.uniform(.12, .42)
                    m = (x < a) | (x > 1 - b)
                    f = 0.72 + 0.28 * np.sin(X * 2 * np.pi / 0.13 + rng.uniform(0, 6) + 0.6 * np.sin(Z * 3))
                    c = np.array([(0.46, 0.44, 0.42), (0.20, 0.25, 0.36), (0.42, 0.33, 0.24), (0.33, 0.13, 0.13)][rng.integers(0, 4)])
                    cloth[m] = c * f[m][:, None]
                    cover[m] = 0.97
            img = img * (1 - cover[..., None]) + cloth * 0.62 * cover[..., None]
            em = em * (1 - 0.72 * cover[..., None])
            tint = np.array([0.74, 0.86, 0.80])
            sky = np.array([0.30, 0.38, 0.44]) * (0.35 + 0.65 * z)[..., None]
            r = 0.03 + 0.06 * rng.random()
            img = img * tint * (1 - r) + sky * r
            Y = slice(y0 + (i // nc) * h, y0 + (i // nc + 1) * h)
            Xs = slice((i % nc) * w, (i % nc + 1) * w)
            base[Y, Xs] = down(img, k)
            glow[Y, Xs] = down(em, k)
    return base, down(np.clip(glow, 0, 1), 2)


def all_textures():
    """Write every texture and return {name: path}."""
    out = {}
    b, bn = brick()
    out["brick"] = write_png(os.path.join(DIR, "cv_brick.png"), b)
    out["brick_n"] = write_png(os.path.join(DIR, "cv_brick_n.png"), bn)
    p, pn = panel()
    out["panel"] = write_png(os.path.join(DIR, "cv_panel.png"), p)
    out["panel_n"] = write_png(os.path.join(DIR, "cv_panel_n.png"), pn)
    s, sn = seam()
    out["seam"] = write_png(os.path.join(DIR, "cv_seam.png"), s)
    out["seam_n"] = write_png(os.path.join(DIR, "cv_seam_n.png"), sn)
    r, g = (srgb(x) for x in rooms_linear())
    out["rooms"] = write_png(os.path.join(DIR, "cv_rooms.png"), r)
    out["rooms_e"] = write_png(os.path.join(DIR, "cv_rooms_glow.png"), g)
    return out


if __name__ == "__main__":
    for k, v in all_textures().items():
        print(k, v, os.path.getsize(v) // 1024, "KB")
