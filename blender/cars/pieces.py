"""Small shapes and helpers every car's parts are made of; nothing here knows which car it is for."""
from copy import copy

import numpy as np

import kit
from mesh import Part, box, components, face_normals, grid, outward, tube, unit


def push(v, d):
    v = np.asarray(v, float)
    return lambda P, N: P + v * d


def sink(d):
    return lambda P, N: P - N * d


def faces(p, m):
    F = p.F[m]
    use, inv = np.unique(F, return_inverse=True)
    r = Part()
    r.P, r.N, r.uv, r.slot, r.layer, r.tag, r.F = p.P[use], p.N[use], p.uv[use], p.slot[use], p.layer[use], p.tag[use], inv.reshape(-1, 3)
    return r


def mesh_uv(p, size=0.055):
    p.uv = p.P[:, [1, 2]] / size
    p.layer[:] = kit.LAYERS.index("mesh")
    return p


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


def sorted_line(a, b):
    a, b = (a, b) if a[0] < b[0] else (b, a)
    return [a[0], b[0]], [a[1], b[1]]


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


def mirror_shape():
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
    foot = outward(tube(kit.spline([(1.872, 0.664, 0.888), (1.880, 0.710, 0.896), (1.893, 0.755, 0.910), (1.905, 0.805, 0.930)], 9), np.array([0.042, 0.038, 0.034, 0.031, 0.029, 0.029, 0.030, 0.032, 0.033]), "gloss", 12, flat=0.52))
    pad = box((1.868, 0.688, 0.876), (0.128, 0.030, 0.040), 0.013, "gloss", 2)
    return upper + lower + rim + glass + foot + pad


def far_strips(d, level, pillar="gloss", slots=None):
    """Narrow strips on the side (the pillars between the windows, rubbing strips), air intakes and the dark band along the foot don't survive the thinning of the
    lighter levels: they turn into spikes. So the skin loses them, and flat strips with the same edges lie on top.
    -> the mesh without them, the strips."""
    d, out = copy(d), Part()
    d.label = d.label.copy()
    lift, n = ((0.016, 4), (0.028, 3))[level - 2]
    for k, slot in {"pillar": pillar, **(slots or {})}.items():
        at = np.flatnonzero(d.label == k)
        if not len(at):
            continue
        comp = components(d.F[at], len(d.P))
        for c in np.unique(comp):
            own = at[comp == c]
            if k in ("slit", "sill"):                                              # not where it runs over the top or under the floor
                own = own[abs(d.N[d.F[own]][:, :, 1]).min(1) > 0.6]
            v = np.unique(d.F[own])
            if len(v) < 6:
                continue
            P, N = d.P[v], d.N[v]
            size = np.ptp(P, axis=0)
            along, across = (2, 0) if k in ("pillar", "slit") else (0, 2)
            if size[along] < (0.1 if k == "slit" else 0.2) or (k not in ("pillar", "slit", "sill") and (size[2] > 0.09 or abs(N[:, 1]).mean() < 0.8)):
                continue
            rows = []
            lo, hi = P[:, along].min() + 0.004, P[:, along].max() - 0.004
            for t in (lo, lo + 0.12, hi - 0.12, hi) if k == "sill" else np.linspace(lo, hi, n):
                near = np.flatnonzero(abs(P[:, along] - t) < max(0.020, np.sort(abs(P[:, along] - t))[min(5, len(P) - 1)] + 1e-6))
                rows.append([P[i] + N[i] * lift for i in (near[P[near, across].argmin()], near[P[near, across].argmax()])])
            g = grid(np.array(rows), slot)
            a, b, e = (g.P[g.F[:, j]] for j in range(3))
            if np.cross(b - a, e - a)[:, 1].sum() < 0:
                g.F = g.F[:, ::-1]
            g.N[:] = N.mean(0) / np.linalg.norm(N.mean(0))
            out = out + g
            d.label[own] = "glass_side" if k == "pillar" else "scrap"
    out.layer[out.slot == "paint"] = 1
    return d, out


def tipped(u, z, half, k=0.2):
    """Tips a wing's blade nose down, 11 degrees: at eye height a level one is only a line. Its legs stay."""
    def fn(P):
        a = P[:, 0] - u + 0.10 * (np.abs(P[:, 1]) / half) ** 2.2
        return P + np.stack([0 * a, 0 * a, k * a * np.clip((P[:, 2] - z + 0.10) / 0.05, 0, 1)], -1)
    return fn
