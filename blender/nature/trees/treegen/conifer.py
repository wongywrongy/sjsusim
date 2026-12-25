"""Conifers: one straight trunk, whorls of branches whose length and droop follow the species, flat sprays on both sides."""
import numpy as np

from .core import GOLDEN, UP, rotate, smooth, unit
from .mesh import Cards


def trunk_line(spec, r, n=22):
    H = spec["H"]
    z = np.r_[-0.3, np.linspace(0, 1, n) ** 1.05 * H]
    k = r.uniform(0, 6.28, 2)
    amp = spec.get("wobble", 0.006) * H
    x = amp * np.sin(z / H * 3.1 + k[0]) * smooth(0, 0.4 * H, z)
    y = amp * np.sin(z / H * 2.4 + k[1]) * smooth(0, 0.4 * H, z)
    if spec.get("nod"):  # a deodar's top bends over
        t = smooth(0.90, 1.0, z / H)
        x += spec["nod"] * t * np.cos(k[0])
        y += spec["nod"] * t * np.sin(k[0])
        z = z - 0.35 * spec["nod"] * t
    t = np.clip(z / H, 0, 1)
    rad = spec["dbh"] / 2 * np.maximum((1 - t) ** spec.get("taper", 0.85), 0.012 / spec["dbh"] * 2) * 1.06
    return np.stack([x, y, z], 1), rad


def build(spec, r, info):
    """Returns (lines, cards) like broadleaf.build."""
    H, R, base = spec["H"], spec["R"], spec["base"]
    pts, rad = trunk_line(spec, r)
    lines = [{"pts": pts, "rad": rad, "flex": 0.12 * np.clip(pts[:, 2] / H, 0, 1) ** 2, "phase": 0.0, "trunk": True}]
    prof = np.array(spec["profile"])
    n = spec["branches"]
    t = (np.arange(n) + 0.5) / n
    t = t ** spec.get("crowd", 0.9)
    tiers = spec.get("tiers", 0)
    if tiers:  # pull branches together into layers with air between
        near = (np.round(t * tiers - 0.5) + 0.5) / tiers
        t = t + (near - t) * spec.get("layered", 0.6)
    t = np.clip(t + r.normal(0, 0.25 / n, n), 0, 0.995)
    az = np.arange(n) * GOLDEN + r.normal(0, 0.35, n)
    parts = []
    total = 0.0
    todo = []
    for i in range(n):
        L = np.interp(t[i], prof[:, 0], prof[:, 1]) * R * r.uniform(*spec.get("vary", (0.72, 1.12)))
        z = base + (H - base) * t[i]
        todo.append((i, L, z))
        total += L
    per_m = spec["cards"] / total
    for i, L, z in todo:
        p0 = np.array([np.interp(z, pts[:, 2], pts[:, k]) for k in range(3)])
        r0 = np.interp(z, pts[:, 2], rad)
        out = np.array([np.cos(az[i]), np.sin(az[i]), 0])
        rise = np.interp(t[i], [0, 0.5, 1], spec["rise"]) + r.normal(0, 0.06)
        sag, lift = spec.get("sag", 0.25), spec.get("lift", 0.15)
        s = np.linspace(0, 1, max(4, int(L / 0.45) + 3))
        side = np.cross(UP, out)
        path = p0 + np.outer(s * L, out) + np.outer(L * (rise * s - sag * s**2 + lift * s**3), UP) + np.outer(np.sin(s * 3 + i) * 0.05 * L * s, side)
        br = np.clip(spec.get("branch", 0.016) * L ** 0.9 + 0.006, 0.008, r0 * 0.6) * (1 - 0.86 * s)
        flex = 0.12 * (z / H) ** 2 + 0.75 * s**1.4 * min(1, L / (0.6 * R + 0.1))
        lines.append({"pts": path, "rad": np.maximum(br, 0.0035), "flex": flex, "phase": (i * 0.618) % 1, "trunk": False})
        m = max(3, int(round(per_m * L)))
        ts = np.sort(np.clip(np.linspace(spec.get("bare", 0.12), 1, m) + r.normal(0, 0.3 / m, m), 0.03, 1))
        q = np.stack([np.interp(ts, s, path[:, k]) for k in range(3)], 1)
        d = unit(np.stack([np.interp(ts, s, np.gradient(path[:, k])) for k in range(3)], 1))
        w = np.where(np.arange(m) % 2 == 0, 1.0, -1.0)
        w[-1] = 0
        nrm = unit(np.cross(np.cross(d, UP), d))
        fan = np.radians(r.normal(spec.get("fan", 55), 9, m)) * w * (1 - 0.45 * smooth(0.7, 1, ts))
        cd = rotate(d, nrm, fan)
        cd = cd + r.normal(0, 0.12, (m, 3))
        cd[:, 2] += r.normal(spec.get("tilt", -0.25), spec.get("tilt_vary", 0.18), m)
        face = nrm + r.normal(0, spec.get("ruffle", 0.35), (m, 3))
        reach = np.clip(L / (0.55 * R), 0.62, 1.15) * (1 - 0.35 * smooth(0.6, 1, ts))
        parts.append(Cards(foot=q, dir=cd, face=face, scale=spec.get("card_scale", 1.0) * reach * r.uniform(0.85, 1.15, m), sprite=r.integers(0, 2, m),
                           flex=np.interp(ts, s, flex) * 0.85 + 0.12, phase=(i * 0.618) % 1, tint=np.clip(r.normal(0.5, 0.2, m), 0, 1)))
    # the leading shoot
    k = 5
    parts.append(Cards(foot=np.repeat(pts[-3:-2], k, 0) + [0, 0, 0.05], dir=np.stack([0.3 * np.cos(np.arange(k) * 2.4), 0.3 * np.sin(np.arange(k) * 2.4), np.ones(k)], 1),
                       face=r.normal(0, 1, (k, 3)), scale=0.8, sprite=r.integers(0, 2, k), flex=0.3, phase=0.0, tint=0.7))
    return lines, Cards.join(parts)


def build_column(spec, r, info):
    """Italian cypress: a narrow flame of upright sprays that hides its trunk."""
    H, R, base = spec["H"], spec["R"], spec["base"]
    pts, rad = trunk_line(spec, r)
    lines = [{"pts": pts, "rad": rad, "flex": 0.25 * np.clip(pts[:, 2] / H, 0, 1) ** 2, "phase": 0.0, "trunk": True}]
    prof = np.array(spec["profile"])
    n = spec["cards"]
    t = np.sort(r.random(n)) ** 0.92
    az = np.arange(n) * GOLDEN + r.normal(0, 0.3, n)
    lump = 1 + 0.10 * np.sin(az * 3 + t * 9) + 0.08 * np.sin(az * 5 - t * 23) + r.normal(0, 0.07, n)
    rr = np.interp(t, prof[:, 0], prof[:, 1]) * R * lump
    depth = r.uniform(0.62, 0.98, n)
    out = np.stack([np.cos(az), np.sin(az), np.zeros(n)], 1)
    z = base + (H - base) * t
    axis = np.stack([np.interp(z, pts[:, 2], pts[:, k]) for k in range(2)], 1)
    foot = np.stack([axis[:, 0], axis[:, 1], z - 0.25], 1) + out * (rr * depth - 0.10)[:, None]
    foot[:, 2] = np.maximum(foot[:, 2], 0.05)
    d = UP + out * r.uniform(0.10, 0.34, n)[:, None] + r.normal(0, 0.10, (n, 3))
    face = out + r.normal(0, 0.45, (n, 3))
    scale = spec.get("card_scale", 1.0) * r.uniform(0.8, 1.15, n) * (1 - 0.35 * smooth(0.85, 1, t))
    cards = Cards(foot=foot, dir=d, face=face, scale=scale, sprite=r.integers(0, 2, n), flex=0.25 * t**2 + 0.12, phase=(np.floor(az * 1.5) * 0.618) % 1, tint=np.clip(r.normal(0.5, 0.2, n), 0, 1))
    return lines, cards
