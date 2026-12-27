"""How a broadleaf tree grows: twigs with every leaf, boughs made of twigs, and trees made of limbs that carry boughs.
The numbers of each species are in leafy.py.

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

TWIGS = 8    # different twigs, one picture each in the near sheet
BOUGHS = 5   # different boughs, three pictures each in the middle sheet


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

def spray(S, k):
    """A twig with small leaves: side shoots left and right in one flat plane, each with leaves left and right. Same form as `twig`.
    With `bare` near 1 the shoots are feather leaves: a stalk with leaflets on both sides."""
    T = S["twig"]
    H = T["shoots"]
    r = rng(f"{S['kind']} twig", k)
    length = r.uniform(*T["length"])
    s = np.linspace(0, 1, 9)
    bow = r.uniform(-T["bow"], T["bow"])
    stem = np.stack([bow * np.sin(s * 3.0) + 0.010 * np.sin(s * 17 + k), s * length, 0.05 * s - 0.11 * s**2], 1)
    lines, stems = [(stem, H.get("bare", 0.10))], [(stem, *T["stem"])]   # bare: share of the twig without leaves of its own
    n = int(r.integers(*H["count"]))
    for i, t in enumerate(np.linspace(0.10, 0.90, n) + r.uniform(-0.02, 0.02, n)):
        p, d = along(stem, t)
        F = frame(d)[0]
        a = np.radians(r.uniform(*H["angle"]))
        out = unit(d[0] * np.cos(a) + F[:, 0] * (1 if i % 2 else -1) * np.sin(a) + F[:, 2] * r.normal(0, H["lift"]))
        long = length * (H["length"][0] + (H["length"][1] - H["length"][0]) * t) * r.uniform(0.80, 1.15)
        q = np.linspace(0, 1, 5)[:, None]
        line = p[0] + out * q * long + (d[0] * 0.10 * q**2 - UP * 0.10 * q**2) * long
        lines.append((line, 0.12))
        stems.append((line, *T["side"]))
    out = {key: [] for key in ("foot", "frame", "width", "hue")}
    for at, (line, first) in enumerate(lines):
        long = np.linalg.norm(np.diff(line, axis=0), axis=1).sum()
        m = max(3, int(round(long * (1 - first) / H["gap"])))
        t = np.linspace(first, 1.0, m)
        p, d = along(line, t)
        side = np.where(np.arange(m) % 2 == 0, 1.0, -1.0)
        ang = np.radians(r.uniform(*T["angle"], m)) * np.where(np.arange(m) == m - 1, 0.15, 1.0)
        F = frame(d)
        go = unit(F[..., 1] * np.cos(ang)[:, None] + F[..., 0] * (side * np.sin(ang))[:, None])
        foot = p + go * r.uniform(*T["stalk"], m)[:, None]
        blade = unit(go - UP * r.uniform(*T["droop"], m)[:, None] + r.normal(0, 0.12, (m, 3)))
        out["foot"].append(foot)
        out["frame"].append(frame(blade, unit(UP + r.normal(0, T["face"], (m, 3)))))
        out["width"].append(r.uniform(*T["width"], m) * (1.05 - T["taper"] * t) * np.where(t < 0.2, 0.85, 1.0))
        # a shoot turns as a whole
        gone = r.random() < T["turned"][k]
        out["hue"].append(r.uniform(0.5, 1.5, m) if gone else np.clip(r.normal(0.02, 0.05, m), 0, 0.2))
        if k in T.get("flowers", ()) and at == 0:            # a loose cone of small petals around the end of the twig, in the leaf's `yellow`
            q = T["petals"]
            n = q["count"]
            u = r.random(n) ** 0.8
            p2, d2 = along(line, 1.0)
            cone = q["length"]
            off = unit(r.normal(0, 1, (n, 3)))
            out["foot"].append(p2 + d2 * (u[:, None] - 0.25) * cone + off * (q["radius"] * (1.1 - u) * r.uniform(0.5, 1.0, n))[:, None])
            out["frame"].append(frame(unit(off + d2 * 0.4 + r.normal(0, 0.3, (n, 3))), unit(off + UP)))
            out["width"].append(r.uniform(*q["width"], n))
            out["hue"].append(r.uniform(0.86, 1.0, n))
        stems += [(np.stack([p[i], foot[i]]), *T["stalks"]) for i in range(m)]
    out = {key: np.concatenate(v) for key, v in out.items()}
    n = len(out["foot"])
    return dict(**out, picture=r.integers(0, len(S["leaf"]["files"]), n), light=np.exp(r.normal(0, 0.13, n)), curl=r.uniform(0.0, 1.0, n), stems=stems, length=length)


def twig(S, k):
    """leaves: foot of the blade, frame, width, picture, hue (0 green, 1 yellow, 2 brown), light; stems: lines."""
    T = S["twig"]
    r = rng(f"{S['kind']} twig", k)
    length = r.uniform(*T["length"])
    n = int(r.integers(*T["leaves"]))
    s = np.linspace(0, 1, 9)
    bow = r.uniform(-T["bow"], T["bow"])
    stem = np.stack([bow * np.sin(s * 3.0) + 0.012 * np.sin(s * 17 + k), s * length, 0.05 * s - 0.10 * s**2], 1)
    t = np.linspace(0.10, 1.0, n) ** 0.92
    p, d = along(stem, t)
    side = np.where(np.arange(n) % 2 == 0, 1.0, -1.0)
    ang = np.radians(r.uniform(*T["angle"], n)) * (1 - 0.8 * (t > 0.97))
    F = frame(d)
    stalk_dir = unit(F[..., 1] * np.cos(ang)[:, None] + F[..., 0] * (side * np.sin(ang))[:, None] + F[..., 2] * r.uniform(0.0, 0.5, n)[:, None])
    stalk = r.uniform(*T["stalk"], n) * (1 - 0.3 * t)
    foot = p + stalk_dir * stalk[:, None]
    # blades hang from the end of the stalk: the tip falls, the face looks up and out
    blade = unit(stalk_dir * [1, 1, 0.3] - UP * r.uniform(*T["droop"], n)[:, None] + r.normal(0, 0.16, (n, 3)))
    face = unit(UP + r.normal(0, T["face"], (n, 3)))
    width = r.uniform(*T["width"], n) * (1.08 - T["taper"] * t)
    # a few leaves have turned, more on some twigs than on others
    turned = T["turned"][k]
    u = r.random(n)
    hue = np.where(u < turned * 0.3, r.uniform(1.4, 2.0, n), np.where(u < turned, r.uniform(0.6, 1.2, n), np.clip(r.normal(0.02, 0.05, n), 0, 0.2)))
    stems = [(stem, *T["stem"])] + [(np.stack([p[i], (p[i] + foot[i]) / 2 + [0, 0, 0.004], foot[i]]), *T["stalks"]) for i in range(n)]
    return dict(foot=foot, frame=frame(blade, face), width=width, picture=r.integers(0, len(S["leaf"]["files"]), n), hue=hue, light=np.exp(r.normal(0, 0.13, n)), curl=r.uniform(0.0, 1.0, n), stems=stems, length=length)


# ---------- boughs ----------

def bough(S, k):
    """twigs: foot, frame, scale, kind, light; stems. About 1.7 m long, 1.3 m wide, with some depth of its own."""
    B = S["bough"]
    r = rng(f"{S['kind']} bough", k)
    length = B["lengths"][k]
    s = np.linspace(0, 1, 12)
    stem = np.stack([0.06 * np.sin(s * 4 + k), s * length * 0.86, 0.10 * s + 0.03 * np.sin(s * 9 + k) - B["sag"] * s**2], 1)
    stems = [(stem, *B["stem"])]
    feet, dirs, size = [], [], []
    n = B["sides"]
    for i, t in enumerate(np.linspace(0.12, 0.88, n)):
        p, d = along(stem, t)
        F = frame(d)[0]
        a = np.radians(r.uniform(*B["angle"]))
        turn = (1 if i % 2 else -1) * np.radians(r.uniform(*B["turn"]))  # around the stem, 90 = flat to the side
        out = F[:, 0] * np.sin(turn) + F[:, 2] * np.cos(turn)
        long = length * (0.46 - 0.26 * abs(t - 0.35)) * r.uniform(0.75, 1.12)
        q = np.linspace(0, 1, 5)[:, None]
        dir2 = unit(d[0] * np.cos(a) + out * np.sin(a))
        line = p[0] + dir2 * q * long * 0.62 + UP * (0.05 * q - 0.10 * q**2)
        stems.append((line, *B["side"]))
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
    for yellow in np.atleast_1d(B["yellow"]):
        turned = np.nonzero(kinds == yellow)[0]
        for i in turned[B.get("most", [0, 1, 1, 0, 9])[k]:]:
            kinds[i] = B["others"][i % len(B["others"])]
    if k in B.get("bloom", ()):          # flowers at the end of every shoot, side by side: seen from afar single ones only make the green muddy
        tips = np.r_[np.arange(0, 2 * n, 2), 2 * n, 2 * n + 1]
        kinds[tips] = np.array(S["twig"]["flowers"])[np.arange(len(tips)) % len(S["twig"]["flowers"])]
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


def tree(S, spec, parts):
    """The tree of a spec: grown a few times until its leaves reach the wanted height and radius."""
    tall, wide = spec["height"], spec["radius"]
    for _ in range(4):
        lines, b = attempt(S, {**spec, "height": tall, "radius": wide})
        L = leaves_of_tree(b, parts)
        tip = L["foot"] + L["frame"][..., 1] * L["width"][:, None] * S["leaf"]["reach"]
        tall *= spec["height"] / np.percentile(tip[:, 2], 99.8)
        wide *= spec["radius"] / np.percentile(np.hypot(tip[:, 0], tip[:, 1]), 97)
    return lines, b


def attempt(S, spec):
    """lines: list of dict(pts, rad, order, flex, phase); boughs: foot, frame, scale, kind, light, phase, flex."""
    r, T = rng(spec["name"], 7), {**S["tree"], **spec.get("tree", {})}      # a shape may have numbers of its own
    H, R, base, dbh = spec["height"], spec["radius"], spec["base"], spec["dbh"]
    lines, B = [], {k: [] for k in ("foot", "dir", "scale", "kind", "light", "phase", "flex")}

    # trunk and leader, slightly crooked
    top = H * (T["top"][0] - T["top"][1] * spec["spread"])
    z = np.r_[np.linspace(0, 0.5, 6), np.linspace(0.5, top, 16)[1:]]
    a = r.uniform(0, 6.28)
    off = spec["lean"] * z[:, None] * [np.cos(a), np.sin(a)] + 0.012 * H * np.stack([np.sin(z / H * 7 + a) - np.sin(a), np.cos(z / H * 6) - 1], 1) * np.clip(z / H * 2, 0, 1)[:, None]
    trunk = np.column_stack([off, z])
    s = z / top
    rad = dbh / 2 * (1.03 - 0.30 * np.clip(s * top / base, 0, 1) - 0.52 * np.clip((z - base) / (top - base), 0, 1) ** 0.8)
    many = spec.get("stems", 0)          # several slender stems from the ground instead of one trunk
    if many:
        a0, stems = r.uniform(0, 6.28), []
        for k in range(many):
            a = a0 + (k + r.uniform(-0.18, 0.18)) * 2 * np.pi / many
            flat = np.array([np.cos(a), np.sin(a), 0.0])
            lean = np.radians(r.uniform(*T["stem_lean"]))
            tall = top * r.uniform(0.86, 1.08)
            line = grow_line(r, flat * r.uniform(0.55, 1.0) * dbh * 1.3 - UP * 0.12, flat * np.sin(lean) + UP * np.cos(lean), tall / np.cos(lean), 0.02, T["crook"], 12)
            q = np.linspace(0, 1, len(line))
            thick = dbh / 2 * r.uniform(0.78, 1.10) * (1 - 0.50 * q) * (1 + 0.25 * np.exp(-q * 14))
            stems.append((line, thick, a))
            lines.append(dict(pts=line, rad=thick, order=1, phase=(k * 0.381966) % 1, flex=0.05))
    else:
        lines.append(dict(pts=trunk, rad=rad, order=0, phase=0.5, flex=0.02))

    def leafy(line, limb_phase, t, scale, tilt=0.0):
        """Boughs at shares t of a line."""
        p, d = along(line, t)
        for i in range(len(p)):
            B["foot"].append(p[i]); B["dir"].append(d[i] + UP * tilt); B["scale"].append(scale * r.uniform(0.86, 1.14))
            B["kind"].append(spec.get("boughs", range(BOUGHS))[int(r.integers(0, BOUGHS))]); B["light"].append(np.exp(r.normal(0, 0.10))); B["phase"].append(limb_phase); B["flex"].append(0.55 + 0.3 * r.random())

    dome = T.get("dome", 0)      # height of an umbrella's surface in the middle, as a share of the height; 0 = no umbrella

    def under(line):
        """A side branch grows no further than the umbrella's surface."""
        zc = H * spec.get("aim", T.get("aim"))[0]
        for k in (1.0, 0.8, 0.62, 0.46, 0.32):
            p = line[0] + (line[-1] - line[0]) * k
            if p[2] < zc or (np.hypot(p[0], p[1]) / (1.10 * R)) ** 2 + ((p[2] - zc) / (dome * H - zc)) ** 2 < 1:
                break
        return line[0] + (line - line[0]) * k

    size = T["size"] * np.clip(0.35 + 0.65 * H / 13.0, 0.78, 1.38)  # small trees carry smaller boughs
    n = spec["limbs"]
    az = r.uniform(0, 6.28)
    for i in range(n + 1):
        lead = i == n                     # the last one is the leader itself
        f = i / max(1, n - 1)
        if lead:
            start, d0 = along(stems[0][0] if many else trunk, 1.0)
            start, d0 = start[0], d0[0]
            if many:                       # it fills the middle
                d0 = unit(d0 - 1.6 * np.array([start[0], start[1], 0.0]) / max(0.8, H - start[2]))
            reach, lift = (H - top) * T.get("lead", 0.80), 0.0
            d0 = unit(d0 + r.normal(0, 0.12, 3))
            mass = 0.85
        else:
            az += GOLDEN + r.normal(0, 0.28)
            h = base + (top - base) * (T["fork"][0] + T["fork"][1] * f ** T["fork"][2])
            start = along(trunk, h / top)[0][0]
            steep = np.radians(T["rise"][0] - T["rise"][1] * f - T["rise"][2] * (1 - spec["spread"]) + r.normal(0, 5))   # from upright
            if many:                       # each stem forks: its limbs leave to both sides of the way it leans
                own = stems[i % many]
                turn_ = i // many
                az = own[2] + (0.0 if turn_ == 0 else (0.75 if turn_ % 2 else -0.75) * (1 + 0.25 * (turn_ // 3))) + r.normal(0, 0.16)
                start = along(own[0], min(1.0, 0.98 - 0.13 * turn_))[0][0]
            out = np.array([np.cos(az), np.sin(az), 0.0])
            # crown outline: widest a third up, uneven from limb to limb
            wide = (0.92 + 0.16 * spec["spread"]) * (1 - T["outline"][1] * max(0.0, (f - T["outline"][0]) / (1 - T["outline"][0])) ** 1.6) * (T["first"] if f < 0.05 else 1.0)
            mass = r.uniform(0.70, 1.12) if i % 3 else r.uniform(1.0, 1.18)
            reach = max(0.8, (R * wide * np.clip(mass, 0.78, 1.06) - 0.85 * size) / np.sin(steep) * 0.96)
            lift = T["lift"][0] if f < 0.5 else T["lift"][1]
            if "aim" in T or "aim" in spec:                # a vase: each limb goes to its own place on the outline, first up, then out
                z0, z1, x0, x1 = spec.get("aim", T.get("aim"))
                x, y = R * (x0 + (x1 - x0) * f) * np.clip(mass, 0.80, 1.06) - 0.6 * size, H * (z0 + (z1 - z0) * f) * r.uniform(0.94, 1.03) - start[2]
                if dome:                                   # an umbrella: the limb ends on a flat round surface, not on a cone
                    y = H * (z0 + (dome - z0) * np.sqrt(max(0.0, 1 - ((x + 0.6 * size) / (1.10 * R)) ** 2))) - start[2]
                if many:                                   # it starts away from the middle already
                    x = max(0.15 * R, x - float(start[:2] @ out[:2]))
                reach, steep = np.hypot(x, y), np.arctan2(x, y) - np.radians(T["arch"])
            d0 = unit(out * np.sin(steep) + UP * np.cos(steep))
        phase = (i * 0.381966) % 1
        limb = grow_line(r, start, d0, reach, lift, T["crook"], 9)
        r0 = np.interp(start[2], z, rad) * (0.92 if lead else r.uniform(*T["thick"]))
        if many:
            r0 = dbh / 2 * 0.50 * (0.8 if lead else r.uniform(*T["thick"]))
        q = np.linspace(0, 1, len(limb))
        lines.append(dict(pts=limb, rad=r0 * (1 - 0.72 * q ** 0.9), order=1, phase=phase, flex=0.12))
        # side branches along the outer part; each limb is a mass of its own
        m = max(3, int(round(reach * T["side"] * mass / size ** 1.6 + 1.8)))
        turn = r.uniform(0, 6.28)
        for j, t in enumerate(np.linspace(0.24 if not lead else 0.12, 0.94, m)):
            p, d = along(limb, t)
            F = frame(d)[0]
            turn += GOLDEN + r.normal(0, 0.3)
            o = F[:, 0] * np.cos(turn) + F[:, 2] * np.sin(turn) * 0.85 + UP * 0.10
            aa = np.radians(r.uniform(42, 66))
            long = (0.55 + 0.95 * np.sin(np.pi * min(1.0, 0.25 + 0.75 * t)) ** 0.8) * mass * size * r.uniform(0.75, 1.15)
            line = grow_line(r, p[0], unit(d[0] * np.cos(aa) + o * np.sin(aa)), long, T["lift2"], 0.07, 5)
            if dome:
                line = under(line)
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
    held = np.ones(len(foot), bool)
    if dome:                # boughs that would stand out of the umbrella lie down along its surface; those that start outside go
        zc, wide_ = H * spec.get("aim", T.get("aim"))[0], 1.10 * R
        high_ = dome * H - zc
        reach_ = 1.35 * np.array(B["scale"])[:, None]
        q = lambda p, more: (np.hypot(p[:, 0], p[:, 1]) / (wide_ + more)) ** 2 + (np.maximum(p[:, 2] - zc, 0) / (high_ + more)) ** 2
        n_ = unit(np.stack([foot[:, 0] / wide_**2, foot[:, 1] / wide_**2, np.maximum(foot[:, 2] - zc, 0) / high_**2], 1) + 1e-9)
        for _ in range(4):
            far = (q(foot + d * reach_, 0.45 * size) > 1) & (foot[:, 2] > zc)
            d = np.where(far[:, None], unit(d - n_ * (np.maximum(np.sum(d * n_, 1), 0) * 0.6 + 0.12)[:, None]), d)
        held = q(foot, 0.45 * size) < 1.0
    kind = np.array(B["kind"])
    if "blooms" in spec:    # flowering boughs on the upper outside of the crown only
        tip = foot + d * 1.35 * np.array(B["scale"])[:, None]
        high_ = H - base
        shell = (np.hypot(tip[:, 0], tip[:, 1]) / R) ** 2 + (np.maximum(tip[:, 2] - base - 0.35 * high_, 0) / (0.65 * high_)) ** 2
        up = (tip[:, 2] > base + 0.42 * high_) & (shell > 0.62)
        kind = np.where(up, np.array(spec["blooms"])[kind % len(spec["blooms"])], kind)
    boughs = dict(foot=foot, frame=roll(frame(d, unit(UP + 0.85 * out)), r.normal(0, 0.30, len(d))), scale=np.array(B["scale"]), kind=kind, light=np.array(B["light"]), phase=np.array(B["phase"]), flex=np.array(B["flex"]))
    keep = (foot[:, 2] > base * 0.92) & held
    if T.get("tidy"):       # no lone bough far out below the crown
        keep &= (foot[:, 2] > base + 0.22 * (H - base)) | (np.hypot(foot[:, 0], foot[:, 1]) < 0.7 * R)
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


def grown(S):
    twigs = [(spray if "shoots" in S["twig"] else twig)(S, k) for k in range(TWIGS)]
    boughs = [bough(S, k) for k in range(BOUGHS)]
    return twigs, boughs, [leaves_of_bough(b, twigs) for b in boughs]
