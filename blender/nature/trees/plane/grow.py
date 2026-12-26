"""How a London plane grows: twigs with every leaf, boughs made of twigs, and trees made of limbs that carry boughs.

Everything is data (numpy), so the same tree is rendered in full detail for the bakes (high.py) and written as cards for
the game (cards.py). Blender axes, meters. A twig or bough lies along +y from its foot, z is its upper side.

A crown is not a filled egg here. A handful of limbs rise from the trunk at different heights; each carries its own mass
of leaves on side branches along its outer part. The masses differ in size, and between them you see sky and wood.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from treegen.core import GOLDEN, UP, rng, unit  # noqa: E402

LEAVES = 4   # leaf pictures (Leaf Set 010)
TWIGS = 8    # different twigs, one picture each in the near sheet
BOUGHS = 5   # different boughs, three pictures each in the middle sheet

# height, crown radius, bare trunk, breast-height diameter, limbs, how round (0 = tall, 1 = spreading), lean
SHAPES = [
    dict(name="plane_0", height=13.2, radius=4.3, base=3.3, dbh=0.36, limbs=8, spread=0.55, lean=0.02),
    dict(name="plane_1", height=17.0, radius=5.2, base=4.4, dbh=0.48, limbs=10, spread=0.40, lean=0.05),
    dict(name="plane_2", height=8.6, radius=2.7, base=2.6, dbh=0.19, limbs=7, spread=0.45, lean=0.03),
    dict(name="plane_3", height=21.0, radius=6.6, base=5.6, dbh=0.64, limbs=11, spread=0.45, lean=0.03),
    dict(name="plane_4", height=12.0, radius=5.0, base=3.0, dbh=0.42, limbs=7, spread=0.95, lean=0.07),
]


def frame(d, up=UP):
    """Columns: side, along, upper side. (n,3) -> (n,3,3), so world = F @ local."""
    d = unit(np.atleast_2d(d))
    up = np.broadcast_to(up, d.shape)
    z = up - d * np.sum(up * d, 1, keepdims=True)
    weak = np.linalg.norm(z, axis=1) < 1e-3
    z[weak] = np.cross(d[weak], [1.0, 0.2, 0.1])
    z = unit(z)
    return np.stack([np.cross(d, z), d, z], 2)


def roll(F, a):
    """Turn frames about their own long axis."""
    c, s = np.cos(a)[:, None], np.sin(a)[:, None]
    x, y, z = F[..., 0], F[..., 1], F[..., 2]
    return np.stack([x * c + z * s, y, z * c - x * s], 2)


def along(pts, t):
    """Points and directions at shares t of a line's length."""
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.r_[0, np.cumsum(seg)] / max(seg.sum(), 1e-9)
    t = np.atleast_1d(t)
    p = np.stack([np.interp(t, s, pts[:, k]) for k in range(3)], 1)
    q = np.stack([np.interp(np.clip(t + 0.03, 0, 1), s, pts[:, k]) - np.interp(np.clip(t - 0.03, 0, 1), s, pts[:, k]) for k in range(3)], 1)
    return p, unit(q)


# ---------- twigs ----------

def twig(k):
    """leaves: foot of the blade, frame, width, picture, hue (0 green, 1 yellow, 2 brown), light; stems: lines."""
    r = rng("plane twig", k)
    length = r.uniform(0.44, 0.56)
    n = int(r.integers(16, 20))
    s = np.linspace(0, 1, 9)
    bow = r.uniform(-0.05, 0.05)
    stem = np.stack([bow * np.sin(s * 3.0) + 0.012 * np.sin(s * 17 + k), s * length, 0.05 * s - 0.10 * s**2], 1)
    t = np.linspace(0.10, 1.0, n) ** 0.92
    p, d = along(stem, t)
    side = np.where(np.arange(n) % 2 == 0, 1.0, -1.0)
    ang = np.radians(r.uniform(42, 78, n)) * (1 - 0.8 * (t > 0.97))
    F = frame(d)
    stalk_dir = unit(F[..., 1] * np.cos(ang)[:, None] + F[..., 0] * (side * np.sin(ang))[:, None] + F[..., 2] * r.uniform(0.0, 0.5, n)[:, None])
    stalk = r.uniform(0.040, 0.100, n) * (1 - 0.3 * t)
    foot = p + stalk_dir * stalk[:, None]
    # blades hang from the end of the stalk: the tip falls, the face looks up and out
    blade = unit(stalk_dir * [1, 1, 0.3] - UP * r.uniform(0.10, 0.75, n)[:, None] + r.normal(0, 0.16, (n, 3)))
    face = unit(UP + r.normal(0, 0.34, (n, 3)))
    width = r.uniform(0.150, 0.232, n) * (1.08 - 0.36 * t)
    # a few leaves have turned, more on some twigs than on others
    turned = [0.0, 0.04, 0.0, 0.07, 0.0, 0.0, 0.34, 0.04][k]
    u = r.random(n)
    hue = np.where(u < turned * 0.3, r.uniform(1.4, 2.0, n), np.where(u < turned, r.uniform(0.6, 1.2, n), np.clip(r.normal(0.02, 0.05, n), 0, 0.2)))
    stems = [(stem, 0.0042, 0.0016)] + [(np.stack([p[i], (p[i] + foot[i]) / 2 + [0, 0, 0.004], foot[i]]), 0.0013, 0.0011) for i in range(n)]
    return dict(foot=foot, frame=frame(blade, face), width=width, picture=r.integers(0, LEAVES, n), hue=hue, light=np.exp(r.normal(0, 0.13, n)), curl=r.uniform(0.0, 1.0, n), stems=stems, length=length)


# ---------- boughs ----------

def bough(k):
    """twigs: foot, frame, scale, kind, light; stems. About 1.7 m long, 1.3 m wide, with some depth of its own."""
    r = rng("plane bough", k)
    length = [1.45, 1.65, 1.30, 1.75, 1.50][k]
    s = np.linspace(0, 1, 12)
    stem = np.stack([0.06 * np.sin(s * 4 + k), s * length * 0.86, 0.10 * s + 0.03 * np.sin(s * 9 + k) - 0.16 * s**2], 1)
    stems = [(stem, 0.013, 0.004)]
    feet, dirs, size = [], [], []
    n = 7
    for i, t in enumerate(np.linspace(0.12, 0.88, n)):
        p, d = along(stem, t)
        F = frame(d)[0]
        a = np.radians(r.uniform(38, 62))
        turn = (1 if i % 2 else -1) * np.radians(r.uniform(52, 112))  # around the stem, 90 = flat to the side
        out = F[:, 0] * np.sin(turn) + F[:, 2] * np.cos(turn)
        long = length * (0.46 - 0.26 * abs(t - 0.35)) * r.uniform(0.75, 1.12)
        q = np.linspace(0, 1, 5)[:, None]
        dir2 = unit(d[0] * np.cos(a) + out * np.sin(a))
        line = p[0] + dir2 * q * long * 0.62 + UP * (0.05 * q - 0.10 * q**2)
        stems.append((line, 0.006, 0.0035))
        tip, dt = along(line, 1.0)
        feet.append(tip[0]); dirs.append(dt[0]); size.append(r.uniform(0.88, 1.12))
        m, dm = along(line, 0.45)
        flip = -1 if r.random() < 0.5 else 1
        feet.append(m[0]); dirs.append(unit(dm[0] * 0.75 + np.cross(dm[0], UP) * flip * 0.7 + UP * r.uniform(-0.1, 0.5))); size.append(r.uniform(0.74, 0.95))
    tip, dt = along(stem, 1.0)
    feet.append(tip[0]); dirs.append(dt[0]); size.append(1.08)
    feet.append(along(stem, 0.8)[0][0]); dirs.append(unit(dt[0] + UP * 0.8)); size.append(0.9)
    m = len(feet)
    # turned leaves sit together: one kind of bough carries most of them, another a few, the rest none
    kinds = r.permutation(np.arange(m) % TWIGS)
    turned = np.nonzero(kinds == 6)[0]
    for i in turned[[0, 1, 1, 0, 9][k]:]:
        kinds[i] = [2, 4, 5, 7][i % 4]
    return dict(foot=np.array(feet), frame=roll(frame(np.array(dirs)), np.where(np.arange(m) % 2 == 0, 1, -1) * r.uniform(0.15, 1.05, m)), scale=np.array(size), kind=kinds, light=np.exp(r.normal(0, 0.08, m)), stems=stems, length=length)


# ---------- trees ----------

def grow_line(r, start, d, length, lift, crook, steps):
    """A branch that starts along d and bends towards the light (lift > 0) or down (< 0)."""
    h = length / steps
    p, pts, d = np.array(start, float), [np.array(start, float)], unit(d)
    side = unit(np.cross(d, UP) + 1e-4)
    swing = r.uniform(0, 6.28)
    for i in range(steps):
        d = unit(d + UP * lift * h + side * crook * np.sin(swing + i * 1.9) + r.normal(0, crook * 0.5, 3))
        p = p + d * h
        pts.append(p.copy())
    return np.array(pts)


def tree(spec, parts):
    """The tree of a spec: grown a few times until its leaves reach the wanted height and radius."""
    tall, wide = spec["height"], spec["radius"]
    for _ in range(4):
        lines, b = attempt({**spec, "height": tall, "radius": wide})
        L = leaves_of_tree(b, parts)
        tip = L["foot"] + L["frame"][..., 1] * L["width"][:, None] * 0.6
        tall *= spec["height"] / np.percentile(tip[:, 2], 99.8)
        wide *= spec["radius"] / np.percentile(np.hypot(tip[:, 0], tip[:, 1]), 97)
    return lines, b


def attempt(spec):
    """lines: list of dict(pts, rad, order, flex, phase); boughs: foot, frame, scale, kind, light, phase, flex."""
    r = rng(spec["name"], 7)
    H, R, base, dbh = spec["height"], spec["radius"], spec["base"], spec["dbh"]
    lines, B = [], {k: [] for k in ("foot", "dir", "scale", "kind", "light", "phase", "flex")}

    # trunk and leader, slightly crooked
    top = H * (0.78 - 0.20 * spec["spread"])
    z = np.r_[np.linspace(0, 0.5, 6), np.linspace(0.5, top, 16)[1:]]
    a = r.uniform(0, 6.28)
    off = spec["lean"] * z[:, None] * [np.cos(a), np.sin(a)] + 0.012 * H * np.stack([np.sin(z / H * 7 + a) - np.sin(a), np.cos(z / H * 6) - 1], 1) * np.clip(z / H * 2, 0, 1)[:, None]
    trunk = np.column_stack([off, z])
    s = z / top
    rad = dbh / 2 * (1.03 - 0.30 * np.clip(s * top / base, 0, 1) - 0.52 * np.clip((z - base) / (top - base), 0, 1) ** 0.8)
    lines.append(dict(pts=trunk, rad=rad, order=0, phase=0.5, flex=0.02))

    def leafy(line, limb_phase, t, scale, tilt=0.0):
        """Boughs at shares t of a line."""
        p, d = along(line, t)
        for i in range(len(p)):
            B["foot"].append(p[i]); B["dir"].append(d[i] + UP * tilt); B["scale"].append(scale * r.uniform(0.86, 1.14))
            B["kind"].append(int(r.integers(0, BOUGHS))); B["light"].append(np.exp(r.normal(0, 0.10))); B["phase"].append(limb_phase); B["flex"].append(0.55 + 0.3 * r.random())

    size = 1.10 * np.clip(0.35 + 0.65 * H / 13.0, 0.78, 1.38)  # small trees carry smaller boughs
    n = spec["limbs"]
    az = r.uniform(0, 6.28)
    for i in range(n + 1):
        lead = i == n                     # the last one is the leader itself
        f = i / max(1, n - 1)
        if lead:
            start, d0 = along(trunk, 1.0)
            start, d0 = start[0], d0[0]
            reach, lift = (H - top) * 0.80, 0.0
            d0 = unit(d0 + r.normal(0, 0.12, 3))
            mass = 0.85
        else:
            az += GOLDEN + r.normal(0, 0.28)
            h = base + (top - base) * (0.02 + 0.86 * f ** 0.9)
            start = along(trunk, h / top)[0][0]
            steep = np.radians(62 - 22 * f - 14 * (1 - spec["spread"]) + r.normal(0, 5))   # from upright
            out = np.array([np.cos(az), np.sin(az), 0.0])
            d0 = unit(out * np.sin(steep) + UP * np.cos(steep))
            # crown outline: widest a third up, uneven from limb to limb
            wide = (0.92 + 0.16 * spec["spread"]) * (1 - 0.42 * max(0.0, (f - 0.35) / 0.65) ** 1.6) * (0.86 if f < 0.05 else 1.0)
            mass = r.uniform(0.70, 1.12) if i % 3 else r.uniform(1.0, 1.18)
            reach = max(0.8, (R * wide * np.clip(mass, 0.78, 1.06) - 0.85 * size) / np.sin(steep) * 0.96)
            lift = 0.10 if f < 0.5 else 0.04
        phase = (i * 0.381966) % 1
        limb = grow_line(r, start, d0, reach, lift, 0.055, 9)
        r0 = np.interp(start[2], z, rad) * (0.92 if lead else r.uniform(0.44, 0.58))
        q = np.linspace(0, 1, len(limb))
        lines.append(dict(pts=limb, rad=r0 * (1 - 0.72 * q ** 0.9), order=1, phase=phase, flex=0.12))
        # side branches along the outer part; each limb is a mass of its own
        m = max(3, int(round(reach * 2.35 * mass / size ** 1.6 + 1.8)))
        turn = r.uniform(0, 6.28)
        for j, t in enumerate(np.linspace(0.24 if not lead else 0.12, 0.94, m)):
            p, d = along(limb, t)
            F = frame(d)[0]
            turn += GOLDEN + r.normal(0, 0.3)
            o = F[:, 0] * np.cos(turn) + F[:, 2] * np.sin(turn) * 0.85 + UP * 0.10
            aa = np.radians(r.uniform(42, 66))
            long = (0.55 + 0.95 * np.sin(np.pi * min(1.0, 0.25 + 0.75 * t)) ** 0.8) * mass * size * r.uniform(0.75, 1.15)
            line = grow_line(r, p[0], unit(d[0] * np.cos(aa) + o * np.sin(aa)), long, 0.12, 0.07, 5)
            r1 = max(0.010, np.interp(t, q, r0 * (1 - 0.72 * q ** 0.9)) * 0.42)
            lines.append(dict(pts=line, rad=r1 * (1 - 0.6 * np.linspace(0, 1, 6)), order=2, phase=phase, flex=0.3))
            leafy(line, phase, [0.99], 0.98 * size)
            if long > 0.8:
                leafy(line, phase, [0.45], 0.80 * size, 0.25)
        leafy(limb, phase, [0.99], 1.05 * size)
    foot = np.array(B["foot"])
    d = unit(np.array(B["dir"]))
    # leaves turn to the open side: a little up and out from the middle of the crown
    mid = np.array([foot[:, 0].mean(), foot[:, 1].mean(), base + 0.45 * (H - base)])
    out = unit((foot - mid) * [1, 1, 0.8])
    d = unit(d + 0.35 * out - 0.10 * UP)
    boughs = dict(foot=foot, frame=roll(frame(d, unit(UP + 0.85 * out)), r.normal(0, 0.30, len(d))), scale=np.array(B["scale"]), kind=np.array(B["kind"]), light=np.array(B["light"]), phase=np.array(B["phase"]), flex=np.array(B["flex"]))
    keep = foot[:, 2] > base * 0.92
    return lines, {k: v[keep] for k, v in boughs.items()}


# ---------- everything in one list ----------

def leaves_of_bough(b, twigs):
    """All leaves of a bough in the bough's own space."""
    out = {k: [] for k in ("foot", "frame", "width", "picture", "hue", "light", "curl", "twig")}
    for i in range(len(b["foot"])):
        t = twigs[b["kind"][i]]
        F, s = b["frame"][i], b["scale"][i]
        out["foot"].append(b["foot"][i] + s * t["foot"] @ F.T)
        out["frame"].append(F @ t["frame"])
        out["width"].append(s * t["width"])
        out["light"].append(t["light"] * b["light"][i])
        out["twig"].append(np.full(len(t["foot"]), i))
        for k in ("picture", "hue", "curl"):
            out[k].append(t[k])
    return {k: np.concatenate(v) for k, v in out.items()}


def leaves_of_tree(boughs, parts):
    """All leaves of a tree. parts: leaves_of_bough per kind."""
    out = {k: [] for k in ("foot", "frame", "width", "picture", "hue", "light", "curl", "bough")}
    for i in range(len(boughs["foot"])):
        p = parts[boughs["kind"][i]]
        F, s = boughs["frame"][i], boughs["scale"][i]
        out["foot"].append(boughs["foot"][i] + s * p["foot"] @ F.T)
        out["frame"].append(F @ p["frame"])
        out["width"].append(s * p["width"])
        out["light"].append(p["light"] * boughs["light"][i])
        out["bough"].append(np.full(len(p["foot"]), i))
        for k in ("picture", "hue", "curl"):
            out[k].append(p[k])
    return {k: np.concatenate(v) for k, v in out.items()}


def grown():
    twigs = [twig(k) for k in range(TWIGS)]
    boughs = [bough(k) for k in range(BOUGHS)]
    return twigs, boughs, [leaves_of_bough(b, twigs) for b in boughs]
