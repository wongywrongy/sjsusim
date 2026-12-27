"""Full-detail palm leaves, flat on: x to the side, y from the foot of the blade outwards, z towards the viewer. Meters.

Every leaf is made of strips: a strip is a narrow blade folded along its middle, four points across (the fold is a hard
edge). build.py renders them into the sheet that all game versions of a palm wear.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from treegen.core import rng, smooth, srgb_to_linear, unit  # noqa: E402

lin = lambda *c: srgb_to_linear(np.array(c) / 255)
LIVE, FRESH, TIRED, STRAW, ASH = lin(82, 102, 58), lin(106, 122, 62), lin(150, 138, 74), lin(152, 122, 84), lin(112, 94, 74)
DATE, DATE_FRESH, DATE_DEAD = lin(84, 106, 54), lin(112, 126, 58), lin(140, 116, 80)


def strips(P, W, U, C, fold=0.55):
    """P (m, k, 3) middle lines, W (m, k) half widths, U (m, 3) upper sides, C (m, k, 3) colors."""
    m, k = W.shape
    T = unit(np.gradient(P, axis=1))
    side = unit(np.cross(T, np.broadcast_to(U[:, None], T.shape)) + 1e-9)
    up = unit(np.cross(side, T))
    f = np.broadcast_to(np.asarray(fold, float).reshape(-1, 1, 1), (m, k, 1))
    w = W[..., None]
    a, b = P - side * w * np.cos(f) + up * w * np.sin(f), P + side * w * np.cos(f) + up * w * np.sin(f)
    V = np.stack([a, P, P, b], 2).reshape(-1, 3)
    n0, n1 = unit(up * np.cos(f) + side * np.sin(f)), unit(up * np.cos(f) - side * np.sin(f))
    N = np.stack([n0, n0, n1, n1], 2).reshape(-1, 3)
    col = np.stack([C * 0.97, C * 1.06, C * 1.06, C * 0.97], 2).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(k - 1), [0, 2], indexing="ij")
    q = (i * 4 + j).ravel()
    t = np.concatenate([np.stack([q, q + 1, q + 5], 1), np.stack([q, q + 5, q + 4], 1)])
    return dict(pos=V, nrm=N, albedo=col, tri=(np.arange(m)[:, None, None] * k * 4 + t[None]).reshape(-1, 3))


def join(parts):
    out, c = {k: [] for k in ("pos", "nrm", "albedo", "tri")}, 0
    for p in parts:
        for k in ("pos", "nrm", "albedo"):
            out[k].append(p[k])
        out["tri"].append(p["tri"] + c)
        c += len(p["pos"])
    return {k: np.concatenate(v) for k, v in out.items()}


def fan(key, color=LIVE, tip=TIRED, n=58, R=0.62, spread=318.0, joined=0.46, wander=0.22, broken=0.10, brown=0.35, threads=46):
    """A Washingtonia leaf: pleats grown together for the first half, then loose pointed tips, some of them snapped."""
    r = rng("palm fan", key)
    a = np.radians(np.linspace(-spread / 2, spread / 2, n)) + r.normal(0, 0.012, n)
    k = np.abs(np.linspace(-1, 1, n))
    L = R * (1 - 0.24 * k**2.2) * r.uniform(0.88, 1.05, n)
    J = R * joined * (1 - 0.30 * k**2) * r.uniform(0.86, 1.12, n)
    half = np.radians(spread / n) / 2
    t = np.r_[0.03, 0.16, 0.30, 0.42, 0.52, 0.61, 0.70, 0.78, 0.86, 0.93, 1.0]
    turn = r.normal(0, wander, n)                       # where a loose tip drifts
    snap = np.where(r.random(n) < broken, r.uniform(0.55, 0.85, n), 9.0)
    kink = r.choice([-1.0, 1.0], n) * r.uniform(0.7, 1.7, n)
    pos = np.stack([np.sin(a), np.cos(a), np.zeros(n)], 1) * 0.01
    P, W = [], []
    last = 0.0
    for v in t:
        s = L * v
        free = np.clip((s - J) / np.maximum(L - J, 1e-3), 0, 1)
        b = a + turn * free**1.3 + kink * (v > snap)
        d = np.stack([np.sin(b), np.cos(b), -0.30 * free - 0.5 * (v > snap)], 1)
        pos = pos + unit(d) * (L * (v - last))[:, None]
        last = v
        P.append(pos)
        W.append(np.minimum(s, J) * np.tan(half) * 1.10 * (1 - free) ** 0.72 + 0.0009 + 0.005 * (v < 0.1))
    P, W = np.stack(P, 1), np.stack(W, 1)
    tone = 1 + r.normal(0, 0.07, n)
    c = color * tone[:, None]
    dry = (r.random(n) < brown) * r.uniform(0.5, 1.0, n)
    f = smooth(np.where(snap < 2, snap, 0.86)[:, None] - 0.06, np.where(snap < 2, snap, 0.86)[:, None] + 0.10, t[None]) * np.where(snap < 2, 1.0, dry)[:, None]
    heart = np.exp(-t / 0.13)[None, :, None]            # paler where the stalk comes in
    C = c[:, None] * (1 + 0.55 * heart * np.array([1.25, 1.0, 0.7]))
    C = C + (tip * tone[:, None, None] - C) * f[..., None]
    parts = [strips(P, W, np.tile([0, 0, 1.0], (n, 1)), C, 0.62)]
    if threads:                                          # pale fibers between the tips
        i = r.integers(1, n - 1, threads)
        p = P[i, 5] + r.normal(0, 0.006, (threads, 3))
        d = unit(np.stack([np.sin(a[i]), np.cos(a[i]), np.zeros(threads)], 1) + r.normal(0, 0.55, (threads, 3)) * [1, 1, 0.2])
        s = np.linspace(0, 1, 5)[None, :, None]
        bow = np.stack([d[:, 1], -d[:, 0], np.zeros(threads)], 1) * r.normal(0, 0.05, (threads, 1))
        ln = r.uniform(0.05, 0.17, (threads, 1, 1))
        Q = p[:, None] + d[:, None] * s * ln + bow[:, None] * (s * (1 - s) * 4) + [0, 0, 0.004]
        parts.append(strips(Q, np.full((threads, 5), 0.0011), np.tile([0, 0, 1.0], (threads, 1)), np.broadcast_to(lin(176, 164, 128), (threads, 5, 3)), 0.2))
    s = np.linspace(0, 0.34 * R, 5)                      # the stalk runs a little way into the blade
    rib = np.stack([np.zeros(5), s - 0.02, np.full(5, 0.006)], 1)[None]
    parts.append(strips(rib, np.linspace(0.017, 0.003, 5)[None], np.array([[0, 0, 1.0]]), np.broadcast_to(FRESH * 1.35 if color is LIVE else color * 1.2, (1, 5, 3)), -0.5))
    return join(parts)


def broom(key, n=70, R=0.95, wide=15.0):
    """A dead leaf that hangs folded against the trunk."""
    r = rng("palm broom", key)
    a = np.radians(r.normal(0, wide, n))
    k = 9
    t = np.linspace(0, 1, k)
    L = R * r.uniform(0.55, 1.05, n)
    bend, wave = r.normal(0, 0.16, n), r.uniform(0, 6.28, n)
    ang = a[:, None] * (1.25 - 0.95 * t[None]) + bend[:, None] * t[None] ** 2 + 0.10 * np.sin(t[None] * 7 + wave[:, None]) * t[None]
    d = np.stack([np.sin(ang), np.cos(ang), 0.25 * np.sin(3 * t[None] + wave[:, None])], 2)
    P = np.cumsum(d * (L / (k - 1))[:, None, None], 1) - d[:, :1] * (L / (k - 1))[:, None, None]
    P[..., 0] += (np.sin(a) * 0.02)[:, None]
    P[..., 2] += r.normal(0, 0.035, n)[:, None]
    W = (0.013 * r.uniform(0.6, 1.4, n))[:, None] * np.interp(t, [0, 0.3, 0.7, 1], [0.5, 1, 0.7, 0.08])[None]
    C = (STRAW + (ASH - STRAW) * r.random((n, 1))) * (1 + r.normal(0, 0.16, (n, 1)))
    U = unit(np.stack([r.normal(0, 0.9, n), np.zeros(n), np.ones(n)], 1))
    s = np.linspace(-0.02, 0.22 * R, 4)
    rib = np.stack([np.zeros(4), s, np.full(4, 0.05)], 1)[None]
    return join([strips(P, W, U, np.repeat(C[:, None], k, 1) * np.linspace(0.85, 1.1, k)[None, :, None], 0.7), strips(rib, np.linspace(0.020, 0.008, 4)[None], np.array([[0, 0, 1.0]]), np.broadcast_to(STRAW * 0.8, (1, 4, 3)), -0.4)])


def feather(key, dead=False, L=4.4, wide=0.52, pairs=118):
    """A date palm leaf: a stout rib and two rows of stiff folded leaflets that point forwards and a little up."""
    r = rng("palm feather", key)
    m = pairs * 2
    t = np.repeat(np.linspace(0.035, 0.995, pairs), 2) + r.normal(0, 0.0022, m)
    s = np.tile([1.0, -1.0], pairs)
    reach = np.interp(t, [0, 0.07, 0.17, 0.45, 0.8, 1], [0.10, 0.20, 0.78, 1.0, 0.74, 0.34]) * wide
    ang = np.radians(np.interp(t, [0, 0.2, 0.7, 1], [64, 57, 45, 14]) + r.normal(0, 4.5 if not dead else 13, m))
    ln = np.minimum(reach / np.maximum(np.sin(ang), 0.5), wide * 1.15) * r.uniform(0.9, 1.06, m)
    k = 7
    q = np.linspace(0, 1, k)
    hang = np.abs(r.normal(0.10, 0.08, m)) + (0.35 if dead else 0)
    b = ang[:, None] - hang[:, None] * q[None] ** 1.5
    lift = r.normal(0.12, 0.22 if not dead else 0.45, m)
    d = unit(np.stack([s[:, None] * np.sin(b), np.cos(b), np.repeat(lift[:, None], k, 1) - 0.25 * q[None]], 2))
    P = np.stack([s * 0.012, t * L, np.zeros(m)], 1)[:, None] + (np.cumsum(d, 1) - d[:, :1]) * (ln / (k - 1))[:, None, None]
    W = (0.0165 if not dead else 0.011) * r.uniform(0.85, 1.12, (m, 1)) * np.interp(q, [0, 0.12, 0.6, 1], [0.5, 1, 0.82, 0.05])[None]
    base = DATE_DEAD if dead else DATE
    C = np.repeat((base * (1 + r.normal(0, 0.09, (m, 1))))[:, None], k, 1)
    if not dead:
        C = C + (DATE_FRESH - C) * (np.exp(-q / 0.12)[None, :, None] * 0.7)
        C = C + (DATE_DEAD - C) * ((q[None] > 0.9) * (r.random(m) < 0.4)[:, None])[..., None]
    keep = r.random(m) > (0.015 if not dead else 0.16)
    U = unit(np.stack([-s * 0.35, np.zeros(m), np.ones(m)], 1) + r.normal(0, 0.18, (m, 3)))
    y = np.linspace(0, L * 0.995, 12)
    rib = np.stack([np.zeros(12), y, np.full(12, 0.012)], 1)[None]
    rib_color = lin(150, 146, 72) if not dead else DATE_DEAD * 0.8
    return join([strips(P[keep], W[keep], U[keep], C[keep], 0.5), strips(rib, np.linspace(0.036, 0.005, 12)[None], np.array([[0, 0, 1.0]]), np.broadcast_to(rib_color, (1, 12, 3)), -0.5)])


def stalk(w, h):
    """Color (linear) and data of the strip leaf stalks wear: living upper half with thorny brown edges, dry lower half."""
    r = rng("palm stalk")
    t = np.linspace(0, 1, w)[None, :, None]
    v = np.linspace(0, 1, h)[:, None, None]
    edge = np.abs(t - 0.5) * 2
    green = lin(116, 130, 64) * (1 - 0.45 * edge**4) + lin(146, 100, 50) * 0.45 * edge**4
    dry = lin(142, 114, 80) * (1 - 0.3 * edge**2)
    c = np.where(v < 0.5, green, dry) * (1 + 0.13 * r.normal(size=(1, w, 1)) + 0.05 * r.normal(size=(h, w, 1)))
    data = np.dstack([np.broadcast_to(0.35 * (t[..., 0] - 0.5) * 2, (h, w)), np.zeros((h, w)), np.full((h, w), 0.92), np.full((h, w), 0.35)])
    return np.clip(c, 0, 1), data
