"""The medal stand: concrete blocks 2 - 1 - 3 on a slab, with inlaid tile numbers and rings on both long faces.

Smith and Carlos stand on 1 and 3. The step for second place is empty, with a tiled panel for Peter Norman on top of it that
asks visitors to take a stand. The stand is the collision body of the prop.
"""
import numpy as np

import measure as M

Q = M.PODIUM
G = M.SLAB_TOP
SKIRT = 0.35  # the slab goes on below ground so uneven terrain never shows a gap


def frustum(xt, y0t, y1t, xb, y0b, y1b, z0, z1, bevel=0.012, top=True, bottom=True, ends=(True, True)):
    """A block with leaning sides and small worn edges along the top. Returns (V, faces as quads, outward)."""
    b = bevel
    rings = [(xb, y0b, y1b, z0)]
    k = (z1 - b - z0) / (z1 - z0)
    rings.append((xb + (xt - xb) * k, y0b + (y0t - y0b) * k, y1b + (y1t - y1b) * k, z1 - b))
    rings.append((xt - b * 0.35, y0t + b * 0.35, y1t - b * 0.35, z1 - b * 0.35))
    rings.append((xt - b, y0t + b, y1t - b, z1))
    V, F = [], []
    for x, y0, y1, z in rings:
        V += [(-x, y0, z), (x, y0, z), (x, y1, z), (-x, y1, z)]  # counter-clockwise from above
    for r in range(3):
        for i in range(4):
            if r == 0 and not ends[0] and i == 0 or r == 0 and not ends[1] and i == 2:
                continue
            a, c = r * 4 + i, r * 4 + (i + 1) % 4
            F.append((a, c, c + 4, a + 4))
    if top:
        F.append((12, 13, 14, 15))
    if bottom:
        F.append((3, 2, 1, 0))
    return np.array(V, float), F


def triangulate(V, F, zoff=0.0):
    T = []
    for f in F:
        T += [(f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1)]
    V = V.copy(); V[:, 2] += zoff
    return V, np.array(T, np.int32)


def without(V, T, hidden):
    """Leave out faces that lie against another block."""
    return V, T[~hidden(V[T].mean(1))]


def shapes():
    """name -> (V, T), z above ground."""
    out = {}
    q = Q
    V, T = triangulate(*frustum(q["wS"], -q["a3"], q["a2"], q["wS"], -q["a3"], q["a2"], -G - SKIRT, 0.0, 0.014, top=False, bottom=False), G)
    # top of the slab: only the walkway around the blocks
    x, y0, y1, b = q["wsB"] - 0.03, -q["e3B"] + 0.03, q["e2B"] - 0.03, len(V)
    V = np.vstack([V, [(-x, y0, G), (x, y0, G), (x, y1, G), (-x, y1, G)]])
    T = np.vstack([T] + [[(12 + i, 12 + (i + 1) % 4, b + (i + 1) % 4), (12 + i, b + (i + 1) % 4, b + i)] for i in range(4)]).astype(np.int32)
    out["p_slab"] = (V, T)
    # recessed base under the hanging centre block
    out["p_core"] = triangulate(*frustum(q["wsB"] - 0.02, -0.98, 0.98, q["wsB"] - 0.02, -0.98, 0.98, 0.0, q["z1b"] + 0.02, 0.004, top=False, bottom=False, ends=(False, False)), G)
    out["p_block"] = triangulate(*frustum(q["w1T"], -q["c1T"], q["c1T"], q["w1B"], -q["c1B"], q["c1B"], q["z1b"], q["h1"], 0.014), G)
    out["p_step2"] = without(*triangulate(*frustum(q["wsT"], 0.98, q["e2T"], q["wsB"], 0.98, q["e2B"], 0.0, q["hs"], 0.014, bottom=False), G), lambda c: c[:, 1] < 1.0)
    out["p_step3"] = without(*triangulate(*frustum(q["wsT"], -q["e3T"], -0.98, q["wsB"], -q["e3B"], -0.98, 0.0, q["hs"], 0.014, bottom=False), G), lambda c: c[:, 1] > -1.0)
    return out


def density(C, N):
    """Texels go where there is something to read: the panel on step 2, then the long faces."""
    d = np.where(np.abs(N[:, 0]) > 0.8, 1.15, 0.62)
    return np.where((N[:, 2] > 0.8) & (C[:, 1] > 1.0) & (C[:, 2] > G + 0.3), 1.9, d)
