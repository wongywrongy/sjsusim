"""Crowns of the palms. The trunks come from the first build (treegen/palm.py); the leaves are new: a fan is a round sheet
that follows its loose tips down, so its outline droops like the real one.

The game's middle, near and close versions are the same leaves with fewer and fewer corners; the distant pictures are
taken from the close one."""
import numpy as np

from treegen import palm
from treegen.core import GOLDEN, UP, rng, rotate, smooth, unit
from treegen.palm import SECOND, frond_axes, petiole, to_sheet  # noqa: F401

REACH = 0.665   # how far the longest tips get in the fan picture, meters


def rings(level):
    """Corners around a fan, and how far out its rings are (the last one is the outline)."""
    return ((17, (0.34, 0.60, 0.82, 1.0)), (10, (0.45, 0.76, 1.0)), (6, (0.62, 1.0)))[level]


def blade(mesh, hub, e, side, n, scale, m, level, phase, tint, droop, cup, r, foot):
    cols, out = rings(level)
    th = np.linspace(-1, 1, cols) * np.radians(161)
    step = th[1] - th[0]
    edge = REACH * (1 - 0.20 * (np.abs(th) / th[-1]) ** 2.2) / np.cos(step / 2) ** 0.8
    a, b = np.cos(th)[:, None], np.sin(th)[:, None]
    ways = unit(e * a + side * b + n * np.abs(b) * np.tan(cup))
    lazy = 1 + 0.30 * np.sin(2 * th + r.uniform(0, 6.28)) + 0.18 * np.sin(5 * th + r.uniform(0, 6.28))
    K = 16
    pos, path = np.repeat(hub[None], cols, 0), [np.repeat(hub[None], cols, 0)]
    for i in range(K):
        t = (i + 0.5) / K
        q = np.clip(droop * lazy * smooth(0.30, 1.05, t) * 1.25, 0, 0.93)[:, None]
        d = unit(ways * (1 - q) - UP * q)
        pos = pos + d * (edge * scale / K)[:, None]
        path.append(pos)
    path = np.array(path)                                   # (K + 1, cols, 3)
    grid = np.stack([path[int(round(v * K))] for v in out])
    P = np.concatenate([hub[None], grid.reshape(-1, 3)])
    X = np.r_[0, np.concatenate([v * edge * np.sin(th) for v in out])]
    Y = np.r_[0, np.concatenate([v * edge * np.cos(th) for v in out])]
    UV = to_sheet(m, X, Y)
    full = np.concatenate([hub[None, None].repeat(cols, 1), grid])
    N = unit(np.cross(np.gradient(full, axis=0), np.gradient(full, axis=1)) + 1e-9)
    N = np.where((N @ n).mean() < 0, -N, N)
    N = np.concatenate([n[None], N[1:].reshape(-1, 3)])
    j = np.arange(cols - 1)
    T = [np.stack([np.zeros(cols - 1, int), 1 + j, 2 + j], 1)]
    for i in range(len(out) - 1):
        q = 1 + i * cols + j
        T.append(np.concatenate([np.stack([q, q + cols, q + 1], 1), np.stack([q + 1, q + cols, q + cols + 1], 1)]))
    rho = np.r_[0, np.repeat(out, cols)]
    data = np.zeros((len(P), 4))
    data[:, 0], data[:, 1], data[:, 2], data[:, 3] = 1, 0.45 + 0.5 * rho**2, phase, tint
    T = np.concatenate(T)
    mesh.add(P, N, UV, foot, data, T, len(T))


def fan_leaf(mesh, r, foot, az, lift, stalk, scale, info, level, phase, sprite, droop, cup, sag, tint):
    d, side, _ = frond_axes(az, lift)
    s = np.linspace(0, 1, 5 if level < 2 else 3)[:, None]
    pts = foot + d * s * stalk - UP * sag * stalk * s**2
    petiole(mesh, pts, 0.040 * scale, info, sprite < 2, foot, phase, tint, level)
    e = unit(pts[-1] - pts[-2])
    e = unit(e - UP * droop * 0.30)
    side = rotate(side, e, r.normal(0, 0.38))
    n = unit(np.cross(side, e))
    n = -n if n[2] < 0 else n
    blade(mesh, pts[-1], e, side, n, scale, info[sprite], level, phase, tint, droop, cup, r, foot)


def build_fan(mesh, spec, r, info, level):
    top, at = palm.trunk(mesh, spec, r, level)
    if spec.get("booted") and level < 2:
        palm.leaf_bases(mesh, spec, r, at, level)
    r = rng("new crown", spec["name"])                       # the same crown at every level
    n = spec["fronds"]
    for i in range(n):
        q = rng("frond", spec["name"], i)
        f = (i + 0.5) / n                                    # 0 youngest, 1 oldest
        lift = np.radians(np.interp(f, [0, 0.12, 0.42, 0.75, 1], [87, 76, 46, 4, -34])) + q.normal(0, 0.15)
        az = i * GOLDEN + q.normal(0, 0.16)
        foot = top + np.array([np.cos(az), np.sin(az), 0]) * 0.10 - UP * 0.55 * f
        tired = f > 0.80 and q.random() < 0.65
        fan_leaf(mesh, q, foot, az, lift, spec["stalk"] * np.interp(f, [0, 0.2, 0.6, 1], [0.60, 0.92, 1.08, 0.95]) * q.uniform(0.82, 1.16), spec["fan"] * np.interp(f, [0, 0.1, 1], [0.60, 0.9, 1.0]) * q.uniform(0.88, 1.10),
                 info, level, (i * 0.618) % 1, 2 if tired else i % 2, np.interp(f, [0, 0.15, 0.5, 1], [0.05, 0.32, 0.68, 0.95]), np.interp(f, [0, 0.2, 1], [0.95, 0.42, 0.22]), np.interp(f, [0, 0.4, 1], [0.02, 0.15, 0.34]),
                 float(np.clip(q.normal(0.62 - 0.24 * f, 0.16), 0, 1)))
    girth = spec["girth"][-1][1]
    m = spec.get("dead", 0)
    for i in range(m):
        q = rng("dead", spec["name"], i)
        az = i * GOLDEN * 1.3 + 0.7
        f = (i + q.uniform(0.2, 0.8)) / m
        foot = top + np.array([np.cos(az), np.sin(az), 0]) * (girth * 0.9) - UP * (0.50 + f * spec["skirt"])
        spread = np.interp(f, [0, 0.25, 1], spec.get("skirt_wide", (0.55, 0.42, 0.16))) * q.uniform(0.6, 1.4)
        palm.hanging_leaf(mesh, q, foot, az, spread, spec.get("dead_length", 1.25) * q.uniform(0.70, 1.2), info, level, (i * 0.618) % 1, 3 + i % 2)


def build_date(mesh, spec, r, info, level):
    """Canary Island date palm: stout trunk, a ball of cut stalks, a dense fountain of long feathers."""
    top, _ = palm.trunk(mesh, spec, r, level)
    n = spec["fronds"] if level < 2 else int(spec["fronds"] * 0.72)
    for i in range(n):
        q = rng("feather", spec["name"], i)
        f = (i + 0.5) / n
        lift = np.radians(np.interp(f, [0, 0.10, 0.35, 0.7, 1], [86, 74, 50, 12, -26])) + q.normal(0, 0.09)
        az = i * GOLDEN + q.normal(0, 0.12)
        foot = top + np.array([np.cos(az), np.sin(az), 0]) * np.interp(f, [0, 1], [0.05, 0.34]) - UP * 0.75 * f + UP * 0.1
        L = spec["frond"] * np.interp(f, [0, 0.12, 0.5, 1], [0.62, 0.9, 1.0, 0.92]) * q.uniform(0.90, 1.08)
        curve = np.radians(np.interp(f, [0, 0.3, 0.7, 1], [30, 72, 82, 62])) * q.uniform(0.82, 1.2)
        palm.feather_leaf(mesh, q, foot, az, lift, L, curve, info, level, (i * 0.618) % 1, i % 2, width=(1.0 if level < 2 else 1.25))
    for i in range(spec.get("dead", 0)):
        q = rng("dead feather", spec["name"], i)
        az = i * GOLDEN * 1.7
        foot = top + np.array([np.cos(az), np.sin(az), 0]) * 0.36 - UP * q.uniform(0.7, 1.0)
        palm.feather_leaf(mesh, q, foot, az, np.radians(-30), spec["frond"] * 0.75, np.radians(48), info, level, (i * 0.618) % 1, 2, width=0.8)


def build_clump(mesh, spec, r, info, level):
    """Mediterranean fan palm: several short leaning trunks, small stiff fans down to the ground."""
    n = spec["stems"]
    for s in range(n):
        az0 = s * 2 * np.pi / n + r.normal(0, 0.3)
        h = spec["heights"][s % len(spec["heights"])]
        lean = spec.get("lean", 0.32) * r.uniform(0.6, 1.2) * h
        foot = np.array([np.cos(az0), np.sin(az0), 0]) * spec.get("gap", 0.32) * r.uniform(0.6, 1.2)
        top, _ = palm.trunk(mesh, spec, rng("stem", spec["name"], s), level, foot, foot + np.array([np.cos(az0) * lean, np.sin(az0) * lean, h]), h)
        m = spec["fronds"]
        for i in range(m):
            q = rng("small fan", spec["name"], s, i)
            f = (i + 0.5) / m
            lift = np.radians(np.interp(f, [0, 0.15, 0.5, 1], [82, 64, 26, -28])) + q.normal(0, 0.1)
            az = i * GOLDEN + s + q.normal(0, 0.15)
            fan_leaf(mesh, q, top + np.array([np.cos(az), np.sin(az), 0]) * 0.05 - UP * 0.22 * f, az, lift, spec["stalk"] * q.uniform(0.85, 1.15), spec["fan"] * q.uniform(0.85, 1.1), info, level,
                     ((i + s * 7) * 0.618) % 1, 2 if f > 0.88 else i % 2, 0.10 + 0.25 * f, 0.55 - 0.25 * f, 0.10, float(np.clip(q.normal(0.5, 0.15), 0, 1)))
        for i in range(spec.get("dead", 0)):
            q = rng("small dead", spec["name"], s, i)
            az = i * GOLDEN * 1.3 + s
            palm.hanging_leaf(mesh, q, top + np.array([np.cos(az), np.sin(az), 0]) * 0.08 - UP * (0.25 + 0.5 * i / max(1, spec["dead"]) * h * 0.6), az, 0.22, min(0.55, h * 0.5), info, level, (i * 0.618) % 1, 3 + i % 2)


MAKE = {"fan": build_fan, "date": build_date, "clump": build_clump}
