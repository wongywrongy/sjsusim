"""Leaf pictures. One 2048 x 2048 sheet per kind of foliage, holding four pictures ("sprites") in a 2 x 2 grid:

    twig A    | twig B        for the close models: about 0.6 m of twig, every leaf readable
    cluster A | cluster B     for the middle model: about 1.3 m of branch, the same leaves at the same real size

Leaves have the size they have on the tree. Cards may only be scaled a little, or a crown turns into giant leaves.

Palms use the four places for fronds instead. Every picture has its stem at the bottom center.
Two maps per sheet: color + coverage, and (normal x, normal y, occlusion, light let through).
"""
from pathlib import Path

import numpy as np

from .core import linear_to_srgb, rng, rotate, side_of, smooth, srgb_to_linear, unit
from .images import blur, bleed, read_rgba, shrink
from .raster import Tris, draw

SOURCES = Path(__file__).resolve().parents[1] / "sources" / "leaves"
PX = 1024  # one sprite
SS = 2  # drawn this much larger, then averaged down


# ---------- building blocks ----------

def leaf_mesh(tris, base, d, up, length, aspect, fold, curl, tex, tint):
    """m leaves at once. Each is a strip of 4 x 2 quads, folded along the midrib and drooping towards the tip."""
    m = len(base)
    d = unit(d)
    b = unit(np.cross(d, up))
    n = unit(np.cross(b, d))
    length, aspect, fold, curl = (np.broadcast_to(np.asarray(x, float), (m,)) for x in (length, aspect, fold, curl))
    half = (length * aspect * 0.5)[:, None]
    seg = 4
    cf, sf = np.cos(fold)[:, None], np.sin(fold)[:, None]
    mid, nrow = [np.asarray(base, float)], [n]
    for k in range(seg):
        mid.append(mid[-1] + rotate(d, b, -(k + 0.5) / seg * curl) * (length / seg)[:, None])
        nrow.append(rotate(n, b, -(k + 1) / seg * curl))
    for s in (-1, 1):
        edge = [p + half * (s * cf * b + sf * q) for p, q in zip(mid, nrow)]
        face = [cf * q - s * sf * b for q in nrow]
        u = 0.5 + 0.5 * s
        for k in range(seg):
            v0, v1 = k / seg, (k + 1) / seg
            n0, n1 = face[k], face[k + 1]
            tris.add(np.stack([mid[k], edge[k], edge[k + 1]], 1), np.stack([n0, n0, n1], 1),
                     np.broadcast_to([[0.5, v0], [u, v0], [u, v1]], (m, 3, 2)), tex, tint)
            tris.add(np.stack([mid[k], edge[k + 1], mid[k + 1]], 1), np.stack([n0, n1, n1], 1),
                     np.broadcast_to([[0.5, v0], [u, v1], [0.5, v1]], (m, 3, 2)), tex, tint)


def stem_mesh(tris, pts, r0, r1, color):
    """A round stem along pts (k,3), drawn as a strip that faces the viewer with normals like a cylinder's."""
    pts = np.asarray(pts, float)
    k = len(pts)
    d = unit(np.gradient(pts, axis=0))
    side = unit(np.cross(d, [0.0, 0.0, 1.0]))
    rad = np.linspace(r0, r1, k)[:, None]
    lo, hi = pts - side * rad, pts + side * rad
    front = np.array([0.0, 0.0, 1.0])
    nl, nh, nc = unit(-side + 0.35 * front), unit(side + 0.35 * front), np.broadcast_to(front, side.shape)
    for a, na in ((lo, nl), (hi, nh)):
        tris.add(np.stack([pts[:-1], a[:-1], a[1:]], 1), np.stack([nc[:-1], na[:-1], na[1:]], 1), np.zeros((k - 1, 3, 2)), -1, color)
        tris.add(np.stack([pts[:-1], a[1:], pts[1:]], 1), np.stack([nc[:-1], na[1:], nc[1:]], 1), np.zeros((k - 1, 3, 2)), -1, color)


def ribbon_mesh(tris, base, d, up, length, width, curl, fold, tint, profile=((0, 0.5), (0.25, 1), (0.7, 0.85), (1, 0.02))):
    """m narrow blades (needles, palm leaflets) of plain color: a folded ribbon following a width profile."""
    m = len(base)
    d = unit(d)
    b = unit(np.cross(d, up))
    n = unit(np.cross(b, d))
    length, width, curl, fold = (np.broadcast_to(np.asarray(x, float), (m,)) for x in (length, width, curl, fold))
    tint = np.broadcast_to(np.asarray(tint, float), (m, 3))
    ts = [t for t, _ in profile]
    p = np.asarray(base, float)
    cf, sf = np.cos(fold)[:, None], np.sin(fold)[:, None]
    zero = np.zeros((m, 3, 2))
    for (t0, w0), (t1, w1) in zip(profile[:-1], profile[1:]):
        a = -(t0 + t1) / 2 * curl
        dk, nk = rotate(d, b, a), rotate(n, b, a)
        q = p + dk * (length * (t1 - t0))[:, None]
        for s in (-1, 1):
            r0 = (width * w0 * 0.5)[:, None] * (s * cf * b + sf * nk)
            r1 = (width * w1 * 0.5)[:, None] * (s * cf * b + sf * nk)
            face = cf * nk - s * sf * b
            nn = np.repeat(face[:, None], 3, 1)
            shade = tint * (1.0 if s > 0 else 0.93)
            tris.add(np.stack([p, p + r0, q + r1], 1), nn, zero, -1, shade)
            tris.add(np.stack([p, q + r1, q], 1), nn, zero, -1, shade)
        p = q
    assert ts[0] == 0 and ts[-1] == 1


def tints(r, m, spread=0.16, warm=0.10, old=0.06):
    """Per-leaf color factors: brightness, a drift between blue-green and yellow-green, now and then a yellowing leaf."""
    v = np.exp(r.normal(0, spread, m))
    h = r.normal(0, warm, m)
    c = np.stack([v * (1 + h), v * (1 + 0.25 * h), v * (1 - 0.8 * h)], 1)
    aged = r.random(m) < old
    c[aged] *= np.array([1.55, 1.15, 0.8])
    return np.maximum(c, 0.05)


def load_leaves(names, target, contrast=0.85, saturation=1.0):
    """Leaf photos as linear RGBA, moved to the wanted average color (sRGB 0..255) but keeping their veins and spots."""
    out, aspects = [], []
    goal = srgb_to_linear(np.array(target) / 255)
    for name in names:
        im = read_rgba(SOURCES / f"{name}.png")
        rgb, a = srgb_to_linear(im[..., :3]), im[..., 3]
        w = a > 0.6
        mean = rgb[w].mean(0)
        rel = np.clip(rgb / mean, 0.02, 6) ** contrast
        lum = rel.mean(-1, keepdims=True)
        rel = lum + (rel - lum) * saturation
        rel /= rel[w].mean(0)
        out.append(np.dstack([rel * goal, a]).astype(np.float32))
        aspects.append(im.shape[1] / im.shape[0])
    return out, np.array(aspects)


# ---------- broadleaf twigs ----------

def bough(r, L, lean=0.12, z=0.0, n=9):
    """A slightly crooked stem from the origin up y."""
    t = np.linspace(0, 1, n)
    x = np.cumsum(np.r_[0, r.normal(0, lean, n - 1)]) * L / n
    return np.stack([x, t * L, z * t * t * L + np.cumsum(np.r_[0, r.normal(0, lean, n - 1)]) * L / n], 1)


def along(pts, t):
    s = np.linspace(0, 1, len(pts))
    p = np.stack([np.interp(t, s, pts[:, i]) for i in range(3)], -1)
    d = np.stack([np.interp(t, s, np.gradient(pts[:, i])) for i in range(3)], -1)
    return p, unit(d)


def grow_spray(tris, r, spec, pts, order, state):
    """Leaves along the stem pts and, for order > 0, side twigs that carry more leaves."""
    L = np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()
    thick = spec.get("stem", 0.004) * (0.55 + 0.45 * order) * (0.7 + 0.6 * L)
    stem_mesh(tris, pts, thick, thick * 0.35, spec["stem_color"])
    start = 0.05 if order == 0 else 0.25
    m = max(3, int(L * (1 - start) / spec["gap"]))
    t = np.linspace(start, 1.0, m) + r.normal(0, 0.12 / m, m)
    t = np.clip(t, 0, 1)
    p, d = along(pts, t)
    sides = np.where(np.arange(m) % 2 == 0, 1.0, -1.0) * (1 if r.random() < 0.5 else -1)
    if spec.get("opposite"):
        sides = np.where(np.arange(m) % 2 == 0, 1.0, -1.0)
        t = np.repeat(t[::2], 2)[:m]
        p, d = along(pts, t)
    up = unit(np.array([0, 0.15, 1.0]) + r.normal(0, spec.get("tilt", 0.45), (m, 3)) * [1, 1, 0.3])
    open_ = np.radians(spec.get("angle", 55)) * (1 - 0.6 * smooth(0.75, 1, t)) * r.uniform(0.75, 1.25, m)
    axis = unit(up)
    ld = rotate(d, axis, -sides * open_)
    ld = unit(ld + np.stack([np.zeros(m), np.full(m, -spec.get("hang", 0.1)), r.normal(0, 0.25, m)], 1))
    size = spec["leaf"] * r.uniform(0.72, 1.12, m) * (1 - 0.3 * smooth(0.7, 1, t))
    k = r.integers(0, len(spec["tex"]), m)
    spec["place"](tris, r, spec, p, ld, up, size, k)
    state["leaves"] += m
    if order > 0:
        side = spec["side"][order - 1]
        ts = np.clip(np.linspace(0.06, 0.92, side) + r.normal(0, 0.35 / side, side), 0.03, 0.95)
        p, d = along(pts, ts)
        flip = 1 if r.random() < 0.5 else -1
        for i in range(side):
            s = flip * (1 if i % 2 == 0 else -1) * (-1 if r.random() < 0.18 else 1)
            reach = L * spec.get("reach", 0.58) * (1 - 0.50 * ts[i] ** 1.6) * (0.72 + 0.28 * smooth(0, 0.25, ts[i])) * r.uniform(0.70, 1.15)
            q = bough(r, reach, 0.12, n=7)
            a = -s * np.radians(r.uniform(30, 74) * (1 - 0.35 * ts[i]))
            z = np.radians(r.normal(0, spec.get("depth", 26)))
            q = rotate(q, [0, 0, 1.0], a)
            q = rotate(q, unit(np.cross([0, 0, 1.0], unit(q[-1]))), -z)
            q[:, 1] -= spec.get("sag", 0.0) * np.linspace(0, 1, len(q)) ** 2 * reach
            grow_spray(tris, r, spec, q + p[i], order - 1, state)


def simple_leaf(tris, r, spec, p, d, up, size, k):
    m = len(p)
    leaf_mesh(tris, p, d, up, size, spec["aspect"][k], np.radians(r.normal(spec.get("fold", 14), 6, m)),
              np.radians(r.normal(spec.get("curl", 30), 14, m)), k, tints(r, m, spec.get("spread", 0.16), spec.get("warm", 0.10), spec.get("old", 0.05)))


def pinnate_leaf(tris, r, spec, p, d, up, size, k):
    """A compound leaf: leaflets in two rows along a thin rachis."""
    pairs = spec.get("pairs", 6)
    m = len(p)
    b = unit(np.cross(d, up))
    n = unit(np.cross(b, d))
    tone = tints(r, m, 0.12, 0.10, 0.04)
    for i in range(m):
        t = np.linspace(0, 1, 7)
        droop = np.radians(r.uniform(15, 45))
        rach = p[i] + np.outer(t * size[i], d[i]) - np.outer((t * size[i]) ** 2 * droop / max(size[i], 1e-3), n[i])
        stem_mesh(tris, rach, 0.0014, 0.0007, spec["rachis_color"])
        tt = np.repeat(np.linspace(0.18, 0.97, pairs), 2) + r.normal(0, 0.012, pairs * 2)
        q, qd = along(rach, np.clip(tt, 0, 1))
        s = np.tile([1.0, -1.0], pairs)[:, None]
        ld = unit(s * b[i] + 0.55 * qd + r.normal(0, 0.12, (pairs * 2, 3)))
        ll = size[i] * spec.get("leaflet", 0.36) * (1 - 0.45 * np.abs(tt - 0.45)) * r.uniform(0.85, 1.1, pairs * 2)
        kk = r.integers(0, len(spec["tex"]), pairs * 2)
        leaf_mesh(tris, q, ld, n[i] + r.normal(0, 0.2, (pairs * 2, 3)), ll, spec["aspect"][kk], np.radians(12), np.radians(r.normal(25, 10, pairs * 2)), kk,
                  tone[i] * tints(r, pairs * 2, 0.07, 0.04, 0.0))


# ---------- conifers ----------

def needle_spray(tris, r, L, needle, width, gap, sides, color, order=1, hang=0.0, depth=16, rows=2, stem_color=(0.05, 0.03, 0.018)):
    """Redwood style: a flat spray, needles in two rows along every shoot."""
    def shoot(pts):
        length = np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()
        stem_mesh(tris, pts, 0.0022 * (0.6 + length), 0.0007, stem_color)
        m = int(length / gap) * rows
        t = np.sort(r.random(m))
        p, d = along(pts, t)
        s = np.where(np.arange(m) % 2 == 0, 1.0, -1.0)
        nd = rotate(d, np.broadcast_to([0, 0, 1.0], d.shape), -s * np.radians(r.normal(58, 8, m)) * (1 - 0.5 * smooth(0.9, 1, t)))
        nd = unit(nd + np.stack([np.zeros(m), np.zeros(m), r.normal(0.05, 0.28, m)], 1))
        size = needle * r.uniform(0.7, 1.1, m) * (1 - 0.45 * smooth(0.8, 1, t)) * (0.55 + 0.45 * smooth(0, 0.15, t))
        up = unit(np.array([0, 0, 1.0]) + r.normal(0, 0.35, (m, 3)))
        young = smooth(0.6, 1, t)[:, None] * np.array([0.55, 0.42, 0.10])
        ribbon_mesh(tris, p, nd, up, size, width, 0.35, 0.18, np.array(color) * tints(r, m, 0.16, 0.08, 0.02) * (1 + young))

    def branch(pts, order):
        shoot(pts)
        if order == 0:
            return
        length = np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()
        k = sides[order - 1]
        ts = np.clip(np.linspace(0.08, 0.94, k) + r.normal(0, 0.25 / k, k), 0.04, 0.97)
        p, _ = along(pts, ts)
        for i in range(k):
            s = 1 if i % 2 == 0 else -1
            reach = length * 0.48 * (1 - 0.70 * ts[i] ** 1.5) * r.uniform(0.6, 1.2) + 0.03
            q = bough(r, reach, 0.07, n=7)
            q = rotate(q, [0, 0, 1.0], -s * np.radians(r.uniform(42, 60)))
            q = rotate(q, unit(np.cross([0, 0, 1.0], unit(q[-1]))), -np.radians(r.normal(0, depth)))
            q[:, 1] -= hang * np.linspace(0, 1, 7) ** 2 * reach
            branch(q + p[i], order - 1)

    branch(bough(r, L, 0.05), order)


def tuft_spray(tris, r, L, needle, color, sides, order=1, hang=0.12, stem_color=(0.09, 0.06, 0.04)):
    """Cedar style: short rosettes of needles sitting along the shoots."""
    def shoot(pts):
        length = np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()
        stem_mesh(tris, pts, 0.0030 * (0.5 + length), 0.0011, stem_color)
        k = max(3, int(length / 0.017))
        p, d = along(pts, np.clip(np.linspace(0.06, 1, k) + r.normal(0, 0.01, k), 0, 1))
        per = 15
        m = k * per
        base = np.repeat(p, per, 0)
        axis = unit(np.repeat(d, per, 0) * 0.25 + r.normal(0, 1, (m, 3)) + np.array([0, 0, 0.35]))
        size = needle * r.uniform(0.65, 1.1, m)
        tone = np.repeat(tints(r, k, 0.15, 0.06, 0.03), per, 0) * tints(r, m, 0.10, 0.04, 0.0)
        ribbon_mesh(tris, base, axis, np.array([0, 0, 1.0]) + r.normal(0, 0.4, (m, 3)), size, 0.0024, 0.1, 0.0, np.array(color) * tone, ((0, 0.8), (0.6, 1), (1, 0.15)))

    def branch(pts, order):
        shoot(pts)
        if order == 0:
            return
        length = np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()
        k = sides[order - 1]
        ts = np.linspace(0.15, 0.9, k)
        p, _ = along(pts, ts)
        for i in range(k):
            s = 1 if i % 2 == 0 else -1
            reach = length * 0.46 * (1 - 0.65 * ts[i]) * r.uniform(0.75, 1.15) + 0.05
            q = bough(r, reach, 0.10, n=7)
            q = rotate(q, [0, 0, 1.0], -s * np.radians(r.uniform(38, 62)))
            q = rotate(q, unit(np.cross([0, 0, 1.0], unit(q[-1]))), -np.radians(r.normal(0, 20)))
            q[:, 1] -= hang * np.linspace(0, 1, 7) ** 2 * reach
            branch(q + p[i], order - 1)

    branch(bough(r, L, 0.08), order)


# ---------- palms ----------

def fan_frond(tris, r, radius, color, dead=False, segments=60, spread=300.0, split=0.40, droop=0.75):
    """A Washingtonia-type leaf seen flat on: pleats that touch up to half way, then free tips that hang, and threads."""
    a = np.radians(np.linspace(-spread / 2, spread / 2, segments))
    k = np.abs(np.linspace(-1, 1, segments))
    length = radius * (1 - 0.26 * k**2.0) * r.uniform(0.92, 1.05, segments)
    joined = radius * split * (1 - 0.30 * k**2) * r.uniform(0.93, 1.07, segments)
    half = np.radians(spread / segments) / 2
    pleat = np.where(np.arange(segments) % 2 == 0, 1.0, -1.0)
    tone = tints(r, segments, 0.08, 0.05, 0.0) * np.asarray(color)
    ts = np.array([0.0, 0.2, 0.36, 0.5, 0.62, 0.73, 0.83, 0.92, 1.0])
    bend = droop * r.uniform(0.6, 1.4, segments)
    pos = np.stack([np.sin(a), np.cos(a), np.zeros(segments)], 1) * 0.02
    prev = None
    for j, t in enumerate(ts):
        reach = 0.02 + length * t
        free = np.clip((reach - joined) / np.maximum(length - joined, 1e-3), 0, 1)
        d = unit(np.stack([np.sin(a), np.cos(a), np.zeros(segments)], 1) + np.stack([np.zeros(segments), -bend * free**1.2, np.zeros(segments)], 1))
        if j:
            pos = pos + d * (length * (t - ts[j - 1]))[:, None]
        tan = np.stack([d[:, 1], -d[:, 0], np.zeros(segments)], 1)
        full = np.minimum(reach, joined) * np.tan(half) * 1.06
        w = (full * (1 - free) ** 0.62 + 0.0010)[:, None]
        n = unit(tan * (pleat * 0.62)[:, None] + [0, 0, 1.0])
        shade = tone * (0.80 + 0.20 * t) * (1 + 0.10 * free)[:, None] * np.where(pleat > 0, 1.07, 0.93)[:, None]
        z = pos + np.array([0, 0, 1.0]) * (0.004 * pleat)[:, None] * free[:, None]
        cur = (z - tan * w, z + tan * w, n, shade)
        if prev is not None:
            l0, r0, n0, c0 = prev
            l1, r1, n1, c1 = cur
            zero = np.zeros((segments, 3, 2))
            tris.add(np.stack([l0, r0, r1], 1), np.stack([n0, n0, n1], 1), zero, -1, (c0 + c1) / 2)
            tris.add(np.stack([l0, r1, l1], 1), np.stack([n0, n1, n1], 1), zero, -1, (c0 + c1) / 2)
            rib = np.repeat(unit(n0 * [1, 1, 0.3])[:, None], 3, 1)
            tris.add(np.stack([z0 + [0, 0, 0.002] - tan * 0.0011, z0 + [0, 0, 0.002] + tan * 0.0011, z + [0, 0, 0.002]], 1), rib, zero, -1, c0 * 1.35)
        prev, z0 = cur, z
    if not dead:
        m = 60  # pale threads between the tips
        i = r.integers(1, segments - 1, m)
        p = np.stack([np.sin(a[i]), np.cos(a[i]), np.full(m, 0.01)], 1) * (joined[i] * r.uniform(1.0, 1.4, m))[:, None]
        td = unit(np.stack([np.sin(a[i]), np.cos(a[i]), np.zeros(m)], 1) * 0.5 + r.normal(0, 0.6, (m, 3)) * [1, 1, 0.1] + [0, -0.5, 0])
        ribbon_mesh(tris, p, td, np.broadcast_to([0, 0, 1.0], (m, 3)), r.uniform(0.05, 0.16, m), 0.0022, 1.0, 0, np.array([0.40, 0.35, 0.22]), ((0, 1), (1, 0.6)))
    stem_mesh(tris, np.array([[0, -0.02, 0.012], [0, radius * 0.16, 0.012], [0, radius * 0.40, 0.006]]), 0.015, 0.003, np.asarray(color) * (1.5, 1.35, 0.9))


def dead_fan(tris, r, radius, color):
    """An old leaf folded together and hanging: a narrow brown broom."""
    m = 84
    a = np.radians(np.sort(r.normal(0, 21, m)))
    d = np.stack([np.sin(a), np.cos(a), r.normal(0, 0.18, m)], 1)
    length = radius * r.uniform(0.62, 1.05, m)
    fold = np.where(np.arange(m) % 2 == 0, 1.0, -1.0)
    up = np.stack([fold * 0.8, np.zeros(m), np.ones(m)], 1) + r.normal(0, 0.25, (m, 3))
    base = np.stack([np.sin(a) * 0.03, np.full(m, 0.0), r.normal(0, 0.02, m)], 1)
    ribbon_mesh(tris, base, d, up, length, 0.026 * r.uniform(0.6, 1.3, m), np.radians(r.normal(10, 22, m)), 0.3,
                np.asarray(color) * tints(r, m, 0.24, 0.08, 0.0), ((0, 0.35), (0.4, 1), (0.75, 0.6), (1, 0.05)))
    stem_mesh(tris, np.array([[0, -0.02, 0.02], [0, radius * 0.2, 0.02]]), 0.014, 0.006, np.asarray(color) * 0.8)


def feather_frond(tris, r, L, width, color, dead=False, pairs=92):
    """A date palm leaf seen flat on: a stout rachis and two rows of narrow leaflets."""
    pts = np.stack([np.zeros(9), np.linspace(0, L, 9), np.zeros(9)], 1)
    rib = np.array([0.30, 0.33, 0.09]) if not dead else np.asarray(color) * 0.8
    stem_mesh(tris, pts, 0.034, 0.006, rib)
    t = np.repeat(np.linspace(0.03, 0.995, pairs), 2) + r.normal(0, 0.002, pairs * 2)
    s = np.tile([1.0, -1.0], pairs)
    m = len(t)
    p, d = along(pts, np.clip(t, 0, 1))
    reach = np.interp(t, [0, 0.08, 0.16, 0.45, 0.8, 1], [0.12, 0.25, 0.75, 1.0, 0.72, 0.30]) * width * 0.5
    ang = np.radians(np.interp(t, [0, 0.2, 0.7, 1], [62, 58, 46, 16]) + r.normal(0, 5 if not dead else 14, m))
    ld = np.stack([s * np.sin(ang), np.cos(ang), r.normal(0.10, 0.20 if not dead else 0.4, m)], 1)
    keep = r.random(m) > (0.02 if not dead else 0.18)
    length = reach / np.maximum(np.sin(ang), 0.45)
    tone = np.asarray(color) * tints(r, m, 0.12, 0.06, 0.02 if not dead else 0)
    up = np.stack([-s * 0.25, np.zeros(m), np.ones(m)], 1) + r.normal(0, 0.2, (m, 3))
    ribbon_mesh(tris, p[keep], ld[keep], up[keep], length[keep], 0.030 if not dead else 0.022, np.radians(r.normal(12, 8, m))[keep], 0.35, tone[keep],
                ((0, 0.45), (0.12, 1), (0.65, 0.8), (1, 0.04)))


# ---------- finishing one picture ----------

def finish(tris, textures, window, px_w, px_h, ao_depth, through=0.42):
    """Draw at high resolution, add occlusion from the depth of the leaves, average down."""
    w, h = px_w * SS, px_h * SS
    color, alpha, normal, depth, layers = draw(tris, textures, window, w, h)
    solid = alpha > 0
    z = np.where(solid, depth, 0)
    ao = np.ones_like(z)
    for rad, strength in ((w // 60, 0.35), (w // 22, 0.55)):
        cover = blur(alpha, rad)
        mean = blur(z, rad) / np.maximum(cover, 1e-3)
        ao -= strength * np.clip((mean - z) / ao_depth, 0, 1) * np.clip(cover * 1.4, 0, 1)
    ao = np.where(solid, np.clip(ao, 0.25, 1), 1)
    light = np.where(solid, through ** np.maximum(layers - 1, 0), 1)
    a = shrink(alpha, SS)
    weight = np.maximum(a, 1e-6)[..., None]
    rgb = shrink(color * alpha[..., None], SS) / weight
    data = shrink(np.dstack([normal[..., 0], normal[..., 1], ao, light]) * alpha[..., None], SS) / weight
    rgb = bleed(rgb.astype(np.float64), a)
    data = bleed(data.astype(np.float64), a)
    return rgb, a, data


def frame(tris, square=True, pad=0.012):
    """The part of the picture plane to draw: x centered on the stem, y from the stem's foot upwards."""
    P = np.concatenate(tris.p)
    half = np.percentile(np.abs(P[..., 0]), 99.8) + pad
    top = np.percentile(P[..., 1], 99.9) + pad
    low = min(0.0, np.percentile(P[..., 1], 0.3)) - pad
    if square:
        s = max(2 * half, top - low)
        return (-s / 2, low, s / 2, low + s)
    return (-half, low, half, top)


def measure(alpha, window):
    """What the mesh builder needs: size in meters, the box that holds the leaves (0..1, v up), share of it covered."""
    h, w = alpha.shape
    ys, xs = np.nonzero(alpha > 0.25)
    u0, u1 = xs.min() / w, (xs.max() + 1) / w
    v0, v1 = 1 - (ys.max() + 1) / h, 1 - ys.min() / h
    box = alpha[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    x0, y0, x1, y1 = window
    return {"size": [x1 - x0, y1 - y0], "origin": [-x0 / (x1 - x0), -y0 / (y1 - y0)], "box": [u0, v0, u1, v1], "cover": float(box.mean())}


# ---------- the sheets ----------

BROWN = (0.085, 0.055, 0.032)

LEAFY = {
    "plane": dict(files=["leafset010_0", "leafset010_1", "leafset010_2", "leafset010_3"], target=(88, 108, 54), leaf=0.135, gap=0.030, side=[8, 9], twig=0.56,
                  cluster=1.22, angle=62, tilt=0.55, curl=30, fold=12, stem=0.0042, stem_color=(0.12, 0.095, 0.05), hang=0.30, contrast=0.7, warm=0.08, sag=0.22),
    "elm": dict(files=["leafset001_0", "leafset001_1", "leafset001_2", "leafset001_3", "leafset001_4", "leafset001_5"], target=(80, 100, 52), leaf=0.058, gap=0.0165,
                side=[13, 13], twig=0.52, cluster=1.18, angle=52, curl=24, stem=0.0030, stem_color=BROWN, hang=0.30, warm=0.08, sag=0.40),
    "mulberry": dict(files=["leafset023_0", "leafset023_1", "leafset023_3", "leafset023_4", "leafset014_1", "leafset014_3"], target=(88, 116, 50), leaf=0.115, gap=0.028,
                     side=[8, 9], twig=0.56, cluster=1.22, angle=58, tilt=0.48, curl=40, fold=14, stem=0.0042, stem_color=(0.16, 0.13, 0.08), hang=0.45, contrast=0.7, warm=0.08, sag=0.42),
    "oak": dict(files=["leafset024_0", "leafset024_1", "leafset024_2", "leafset024_3", "leafset024_4", "leafset024_5"], target=(62, 78, 43), leaf=0.044, gap=0.0135,
                side=[14, 14], twig=0.48, cluster=1.12, angle=50, tilt=0.6, curl=-18, fold=-10, stem=0.0034, stem_color=(0.10, 0.08, 0.06), spread=0.2, contrast=0.75, warm=0.08, sag=0.12),
    "magnolia": dict(files=["leafset022_1", "leafset022_2", "leafset022_4", "leafset022_5"], target=(58, 78, 40), leaf=0.145, gap=0.020, side=[8, 9], twig=0.52, cluster=1.18,
                     angle=48, tilt=0.6, curl=14, fold=18, stem=0.006, stem_color=(0.10, 0.075, 0.05), spread=0.18, old=0.05, contrast=0.7, warm=0.07),
    "crape": dict(files=["leafset018_0", "leafset018_1", "leafset018_2"], target=(80, 104, 50), leaf=0.056, gap=0.0165, side=[12, 12], twig=0.48, cluster=1.12, angle=56,
                  curl=24, stem=0.0028, stem_color=(0.16, 0.10, 0.06), opposite=True, contrast=0.75, warm=0.08, sag=0.18),
    "pistache": dict(files=["leafset013_0", "leafset013_1", "leafset013_3", "leafset013_4"], target=(78, 104, 48), leaf=0.20, gap=0.036, side=[6, 8], twig=0.52, cluster=1.18,
                     angle=58, tilt=0.4, stem=0.0045, stem_color=BROWN, rachis_color=(0.16, 0.13, 0.05), place="pinnate", pairs=6, leaflet=0.38, hang=0.45, contrast=0.55, warm=0.08, sag=0.25),
}


def leafy_sheet(name):
    spec = dict(LEAFY[name])
    spec["tex"], spec["aspect"] = load_leaves(spec["files"], spec["target"], spec.get("contrast", 0.8), spec.get("saturation", 0.85))
    spec["place"] = pinnate_leaf if spec.get("place") == "pinnate" else simple_leaf
    out = []
    for i, (L, order) in enumerate(((spec["twig"], 1), (spec["twig"], 1), (spec["cluster"], 2), (spec["cluster"], 2))):
        r = rng("sprite", name, i)
        t, state = Tris(), {"leaves": 0}
        grow_spray(t, r, spec, bough(r, L, 0.10), order, state)
        out.append((t, spec["tex"], 0.10 if order == 1 else 0.22, state["leaves"]))
    return out


def redwood_sheet(name):
    color = srgb_to_linear(np.array([64, 90, 50]) / 255)
    out = []
    for i, (L, order, sides) in enumerate(((0.62, 1, [19]), (0.56, 1, [18]), (1.05, 2, [10, 17]), (1.05, 2, [10, 16]))):
        r = rng("sprite", name, i)
        t = Tris()
        needle_spray(t, r, L, 0.024, 0.0038, 0.0034 if order == 1 else 0.0044, sides, color, order, hang=0.25)
        out.append((t, [], 0.05 if order == 1 else 0.14, 0))
    return out


def cedar_sheet(name):
    color = srgb_to_linear(np.array([88, 106, 86]) / 255)
    out = []
    for i, (L, order, sides) in enumerate(((0.58, 1, [12]), (0.54, 1, [11]), (1.02, 2, [9, 10]), (1.02, 2, [9, 10]))):
        r = rng("sprite", name, i)
        t = Tris()
        tuft_spray(t, r, L, 0.036, color, sides, order, hang=0.3)
        out.append((t, [], 0.06 if order == 1 else 0.14, 0))
    return out


def cypress_sheet(name):
    tex, aspect = load_leaves(["leafset019_0", "leafset019_1", "leafset019_2"], (50, 70, 42), 0.8, 0.7)
    out = []
    for i, (L, n) in enumerate(((0.50, 34), (0.46, 32), (0.95, 110), (0.95, 116))):
        r = rng("sprite", name, i)
        t = Tris()
        pts = bough(r, L * 0.8, 0.05)
        stem_mesh(t, pts, 0.006, 0.002, BROWN)
        tt = np.sort(r.random(n)) ** 0.9
        p, d = along(pts, tt)
        side = r.normal(0, 1, n)
        ld = unit(d + np.stack([side * 0.42, np.zeros(n), r.normal(0.1, 0.35, n)], 1))
        k = r.integers(0, 3, n)
        leaf_mesh(t, p + np.stack([side * 0.012, np.zeros(n), r.normal(0, 0.03, n)], 1), ld, np.array([0, 0, 1.0]) + r.normal(0, 0.5, (n, 3)), r.uniform(0.17, 0.25, n), aspect[k], 0.1, 0.1, k,
                  tints(r, n, 0.16, 0.08, 0.01))
        out.append((t, tex, 0.07 if i < 2 else 0.14, n))
    return out


def fan_sheet(name):
    live = srgb_to_linear(np.array([84, 100, 62]) / 255)
    older = srgb_to_linear(np.array([100, 106, 64]) / 255)
    straw = srgb_to_linear(np.array([142, 114, 82]) / 255)
    out = []
    for i, kind in enumerate(("live", "older", "dead_open", "dead_folded")):
        r = rng("sprite", name, i)
        t = Tris()
        if kind == "live":
            fan_frond(t, r, 0.62, live)
        elif kind == "older":
            fan_frond(t, r, 0.62, older, droop=1.25, split=0.36)
        elif kind == "dead_open":
            fan_frond(t, r, 0.60, straw, dead=True, droop=1.9, spread=240, split=0.30)
        else:
            dead_fan(t, r, 0.95, straw * 0.80)
        out.append((t, [], 0.05, 0))
    return out


def feather_sheet(name):
    live = srgb_to_linear(np.array([88, 108, 58]) / 255)
    dead = srgb_to_linear(np.array([146, 122, 86]) / 255)
    out = []
    for i, kind in enumerate(("live", "dead")):
        r = rng("sprite", name, i)
        t = Tris()
        feather_frond(t, r, 4.4, 1.0, live if i == 0 else dead, dead=i == 1)
        out.append((t, [], 0.08, 0))
    return out


SHEETS = {**{k: leafy_sheet for k in LEAFY}, "redwood": redwood_sheet, "cedar": cedar_sheet, "cypress": cypress_sheet, "fan": fan_sheet, "feather": feather_sheet}
ORDER = ["plane", "elm", "mulberry", "oak", "magnolia", "crape", "pistache", "redwood", "cedar", "cypress", "fan", "feather"]


def build_sheet(name):
    """Returns (color + coverage, data) as (2 PX, 2 PX, 4) arrays (sRGB color) and the list of sprite measurements."""
    parts = SHEETS[name](name)
    color = np.zeros((2 * PX, 2 * PX, 4))
    data = np.zeros((2 * PX, 2 * PX, 4))
    info = []
    tall = name == "feather"  # two tall pictures side by side instead of four square ones
    for i, (tris, tex, ao_depth, n) in enumerate(parts):
        window = frame(tris, square=not tall, pad=0.10 if name == "fan" and i == 3 else 0.012)
        w, h = PX, 2 * PX if tall else PX
        rgb, a, extra = finish(tris, tex, window, w, h, ao_depth)
        y, x = (0, i) if tall else divmod(i, 2)
        color[y * PX:y * PX + h, x * PX:x * PX + w] = np.dstack([linear_to_srgb(rgb), a])
        extra[..., :2] = extra[..., :2] * 0.5 + 0.5
        data[y * PX:y * PX + h, x * PX:x * PX + w] = extra
        m = measure(a, window)
        # place in the whole sheet, 0..1, v down as in the file
        cell = [x * 0.5, y * 0.5, 0.5, 1.0 if tall else 0.5]
        m["cell"] = cell
        m["leaves"] = n
        info.append(m)
    if name == "fan":
        paint_stalk(color, data, info)
    return color, data, info


def paint_stalk(color, data, info):
    """A strip for the leaf stalks in the free margin of the last picture: green upper half, dry lower half."""
    r = rng("stalk")
    x0, y0, w = PX, PX, PX * 7 // 128
    t = np.linspace(0, 1, w)[None, :, None]
    v = np.linspace(0, 1, PX)[:, None, None]
    edge = np.abs(t - 0.5) * 2
    green = srgb_to_linear(np.array([112, 130, 62]) / 255) * (1 - 0.35 * edge**3) + srgb_to_linear(np.array([150, 112, 52]) / 255) * 0.35 * edge**3
    dry = srgb_to_linear(np.array([142, 114, 80]) / 255) * (1 - 0.3 * edge**2)
    streak = 1 + 0.16 * r.normal(size=(1, w, 1)) + 0.05 * r.normal(size=(PX, w, 1))
    c = np.where(v < 0.5, green, dry) * streak
    color[y0:y0 + PX, x0:x0 + w] = np.dstack([linear_to_srgb(c), np.ones((PX, w))])
    data[y0:y0 + PX, x0:x0 + w] = np.dstack([np.broadcast_to(0.5 + 0.35 * (t[..., 0] - 0.5) * 2, (PX, w)), np.full((PX, w), 0.5), np.full((PX, w), 0.9), np.full((PX, w), 0.35)])
    info[-1]["stalk"] = [x0 / (2 * PX), y0 / (2 * PX), (w - 4) / (2 * PX), 0.5]
