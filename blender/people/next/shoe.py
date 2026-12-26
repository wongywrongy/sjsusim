"""A plain low sneaker of our own, from curves. numpy only: used here and inside Blender.

Local frame of the left shoe: a toward the toes, b toward the outside, z up, meters, ankle joint at a = b = 0.
Every piece is a grid with its own flat patch, so seams and stitches are drawn in the flat picture (paint.py).
"""
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

SOLE = 0.027
# around the shoe from the middle of the heel over the outside: outline (a, b), throat (a, b, z)
RING = np.array([
    # outline        throat
    (-.072, .002, -.056, .002, .090), (-.061, .027, -.046, .021, .086), (-.022, .036, -.012, .032, .071), (.030, .037, .030, .027, .069),
    (.080, .047, .060, .017, .073), (.125, .055, .084, .014, .066), (.167, .049, .101, .011, .059), (.200, .028, .108, .006, .056),
    (.214, -.002, .110, -.001, .055), (.205, -.030, .108, -.007, .056), (.176, -.046, .101, -.011, .059), (.135, -.049, .084, -.014, .067),
    (.080, -.040, .060, -.017, .075), (.030, -.033, .030, -.027, .073), (-.022, -.034, -.012, -.031, .074), (-.061, -.024, -.046, -.019, .087)])


def ring(n):
    p = np.vstack([RING, RING[:1]])
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))])
    c = CubicSpline(d, p, bc_type="periodic")
    fine = c(np.linspace(0, d[-1], 2001))
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine[:, :2], axis=0), axis=1))])
    return np.array([np.interp(np.linspace(0, s[-1], n), s, fine[:, k]) for k in range(5)]).T, s[-1]


def grid(P, U, zone):
    """(n, m, 3) points and (n, m, 2) flat places to triangles."""
    n, m = P.shape[:2]
    i = np.arange(n * m).reshape(n, m)
    q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]], 1).reshape(-1, 3)
    return dict(v=P.reshape(-1, 3), tri=t, uv=U.reshape(-1, 2)[t], zone=np.full(len(t), zone))


def join(parts):
    v, tri, uv, zone, n = [], [], [], [], 0
    for p in parts:
        v.append(p["v"]), tri.append(p["tri"] + n), uv.append(p["uv"]), zone.append(p["zone"])
        n += len(p["v"])
    return dict(v=np.concatenate(v), tri=np.concatenate(tri), uv=np.concatenate(uv), zone=np.concatenate(zone))


def tube(path, wide, high, U, zone, sides=6, up=(0, 0, 1)):
    path = np.asarray(path, float)
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    up = np.broadcast_to(np.asarray(up, float), t.shape)
    s = np.cross(t, up)
    s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9)
    n = np.cross(s, t)
    w = np.linspace(0, 2 * np.pi, sides + 1)
    P = path[:, None] + s[:, None] * (np.cos(w) * wide / 2)[None, :, None] + n[:, None] * (np.sin(w) * high / 2)[None, :, None]
    x, y = np.meshgrid(np.linspace(0, 1, len(path)), np.linspace(0, 1, sides + 1), indexing="ij")
    a, b, c, d = U
    return grid(P, np.stack([a + (c - a) * x, b + (d - b) * y], -1), zone)


# flat patches, 0..1 of the shoe's part of the sheet, v down
UPPER, WALL, TONGUE, LACE, LINING, BOTTOM = (0, 0, 1, .56), (0, .58, 1, .74), (.0, .76, .30, 1), (.32, .76, .62, .84), (.32, .86, .62, .98), (.66, .76, .98, .98)


def at(rect, x, y):
    a, b, c, d = rect
    return np.stack([a + (c - a) * x, b + (d - b) * y], -1)


def surface(r, t):
    """Outline to throat: r (n,5), t (m)."""
    toe = np.clip((r[:, 0] - 0.02) / 0.19, 0, 1)[:, None]
    f = 1 - np.cos(t * np.pi / 2) ** (0.75 + 0.35 * toe)
    g = np.sin(t * np.pi / 2) ** (0.95 - 0.2 * toe)
    P = np.empty((len(r), len(t), 3))
    P[..., 0] = r[:, None, 0] + (r[:, None, 2] - r[:, None, 0]) * f
    P[..., 1] = r[:, None, 1] + (r[:, None, 3] - r[:, None, 1]) * f
    P[..., 2] = SOLE - 0.004 + (r[:, None, 4] - SOLE + 0.004) * g
    # the heel swells a little above the sole and draws in under the collar
    heel = np.clip(1 - (r[:, 0] + 0.072) / 0.05, 0, 1)[:, None]
    P[..., 0] += heel * (0.004 * np.sin(np.pi * np.clip(t * 1.3, 0, 1)) - 0.003 * np.sin(np.pi * np.clip(t * 1.3 - .3, 0, 1)))[None] * -1
    return P


def spring(P):
    """The toe of the sole lifts off the floor a little."""
    k = np.clip((P[..., 0] - 0.135) / 0.08, 0, 1)
    P[..., 2] += 0.011 * k * k
    return P


def shoe(n=96, m=20, laces=True):
    r, _ = ring(n + 1)
    x = np.linspace(0, 1, n + 1)
    parts = []
    t = np.linspace(0, 1, m + 1)
    X, Y = np.meshgrid(x, t, indexing="ij")
    parts.append(grid(spring(surface(r, t)), at(UPPER, X, 1 - Y), 0))
    # sole: out over the upper's foot, down, in under
    nrm = np.gradient(r[:, :2], axis=0)
    nrm[0] = nrm[-1] = r[1, :2] - r[-2, :2]
    nrm = np.stack([nrm[:, 1], -nrm[:, 0]], 1)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    if (nrm[0, 0] > 0):
        nrm = -nrm
    W = np.array([(-.001, SOLE + .002), (.0035, SOLE + .0015), (.0055, SOLE - .002), (.0055, .012), (.0045, .003), (.001, 0.0)])
    P = np.empty((n + 1, len(W), 3))
    P[..., :2] = r[:, None, :2] + nrm[:, None] * W[None, :, :1]
    P[..., 2] = W[None, :, 1]
    X, Y = np.meshgrid(x, np.linspace(0, 1, len(W)), indexing="ij")
    parts.append(grid(spring(P), at(WALL, X, Y), 1))
    mid = np.array([0.07, 0])
    P2 = np.empty((n + 1, 3, 3))
    for k, s in enumerate((1, .5, .02)):
        P2[:, k, :2] = mid + (P[:, -1, :2] - mid) * s
        P2[:, k, 2] = 0
    P2[:, 0, 2] = 0
    c = np.stack([(P2[..., 0] + .08) / .31, (P2[..., 1] + .06) / .125], -1)
    g = grid(spring(P2), at(BOTTOM, c[..., 0], c[..., 1]), 2)
    parts.append(g)
    # collar: rolls in and goes down
    c0 = np.array([-0.012, 0])
    inn = r[:, 2:4] - np.stack([np.clip(r[:, 2], -0.03, 0.085), 0 * r[:, 2]], 1)
    inn = -inn / np.maximum(np.linalg.norm(inn, axis=1, keepdims=True), 1e-9)
    R = np.array([(0, 0), (.003, .0012), (.006, -.002), (.0075, -.012), (.0075, -.035)])
    P = np.empty((n + 1, len(R), 3))
    k = np.clip((0.045 - r[:, 2]) / 0.02, 0.25, 1)[:, None]
    P[..., :2] = r[:, None, 2:4] + inn[:, None] * R[None, :, :1] * k[..., None]
    P[..., 2] = r[:, None, 4] + R[None, :, 1]
    X, Y = np.meshgrid(x, np.linspace(0, 1, len(R)), indexing="ij")
    parts.append(grid(spring(P), at(LINING, X, Y), 3))
    # tongue
    s = np.linspace(0, 1, 13)
    a = np.interp(s, [0, .7, 1], [.108, .036, .014])
    z = np.interp(s, [0, .3, .7, 1], [.050, .061, .078, .106])
    a, z = [np.convolve(np.pad(q, 2, "reflect", reflect_type="odd"), np.ones(5) / 5, "valid") for q in (a, z)]
    wide = np.interp(s, [0, .4, 1], [.016, .021, .026])
    e = np.linspace(-1, 1, 9)
    P = np.empty((13, 9, 3))
    P[..., 0] = a[:, None] - 0.006 * e[None] ** 2 * s[:, None]
    P[..., 1] = wide[:, None] * e[None]
    P[..., 2] = z[:, None] - (0.004 + 0.010 * s[:, None]) * e[None] ** 2
    X, Y = np.meshgrid(s, (e + 1) / 2, indexing="ij")
    parts.append(grid(P, at(TONGUE, X, Y), 4))
    if laces:
        for k, a0 in enumerate(np.linspace(.098, .050, 5)):
            i = np.argmin(np.where(r[:, 1] > 0, np.abs(r[:, 2] - a0), 9))
            j = np.argmin(np.where(r[:, 1] < 0, np.abs(r[:, 2] - a0), 9))
            y = np.linspace(-1, 1, 8)
            reach = 0.007
            bo, bi = r[i, 3] + reach, r[j, 3] - reach
            path = np.stack([np.full(8, a0) + 0.001 * k * (y ** 3), bi + (bo - bi) * (y + 1) / 2, (r[i, 4] + r[j, 4]) / 2 + 0.0055 - 0.0075 * np.abs(y) ** 3], 1)
            parts.append(tube(path, .0072, .0026, LACE, 5, up=(0.35, 0, 1)))
        a0, z0 = .046, .0815
        for sgn in (1, -1):
            w = np.linspace(0, 1, 12)
            ang = w * 2 * np.pi
            loop = np.stack([a0 + .010 + .013 * np.sin(ang), sgn * (.003 + .012 * (1 - np.cos(ang)) / 1), z0 - .0065 * (1 - np.cos(ang)) + .002 * np.sin(ang)], 1)
            parts.append(tube(loop, .006, .0024, LACE, 5))
        k = np.linspace(-1, 1, 5)
        parts.append(tube(np.stack([a0 + 0 * k, .007 * k, z0 + .003 - .002 * k * k], 1), .010, .007, LACE, 5))
    out = join(parts)
    # outward facing
    return out


def weights(v, names, side):
    """Ankle, then toes past the ball."""
    k = np.clip((v[:, 0] - 0.112) / 0.045, 0, 1)
    k = k * k * (3 - 2 * k)
    W = np.zeros((len(v), len(names)), np.float32)
    W[:, names.index("ball_" + side)] = k
    W[:, names.index("foot_" + side)] = 1 - k
    return W


def place(v, joints, side):
    """Local to body space (Blender axes). The right one is the mirror image."""
    g = {j["name"]: np.array(j["head"]) for j in joints}
    s = 1 if side == "l" else -1
    d = (g["ball_" + side] - g["foot_" + side]) * [1, 1, 0]
    d = d / np.linalg.norm(d)
    # toes point out a bit more than the bones say
    ang = 0.07 * s
    d = np.array([d[0] * np.cos(ang) - d[1] * np.sin(ang), d[0] * np.sin(ang) + d[1] * np.cos(ang), 0])
    out = np.array([-d[1], d[0], 0])
    out = out * (1 if out[0] * s > 0 else -1)
    o = g["foot_" + side] * [1, 1, 0]
    return o + v[:, :1] * d + v[:, 1:2] * out + v[:, 2:] * [0, 0, 1]


def pair(s, joints):
    """Both shoes in body space."""
    vs, ts = [], []
    for k, side in enumerate("lr"):
        vs.append(place(s["v"], joints, side))
        ts.append((s["tri"] if side == "r" else s["tri"][:, ::-1]) + k * len(s["v"]))
    return np.concatenate(vs), np.concatenate(ts)


if __name__ == "__main__":
    import json
    from geom import load, save
    J = json.loads(str(load("posed_student")["joints"]))
    # what the trousers fall on: a closed lump, so that no hem gets caught in the collar or under a lace
    from scipy.spatial import ConvexHull
    r = shoe(48, 10)
    r["v"] = np.concatenate([r["v"], np.stack([.030 * np.cos(np.linspace(0, 6, 16)) - .008, .028 * np.sin(np.linspace(0, 6, 16)), np.full(16, .125)], 1)])
    h = ConvexHull(r["v"])
    t = h.simplices.copy()
    n = np.cross(r["v"][t[:, 1]] - r["v"][t[:, 0]], r["v"][t[:, 2]] - r["v"][t[:, 0]])
    flip = (n * h.equations[:, :3]).sum(1) < 0
    t[flip] = t[flip][:, ::-1]
    # `pair` turns the left one round because its picture is mirrored; this lump is not
    v, t2 = pair(dict(v=r["v"], tri=t), J)
    c = v[t2].mean(1)
    n = np.cross(v[t2[:, 1]] - v[t2[:, 0]], v[t2[:, 2]] - v[t2[:, 0]])
    mid = np.stack([np.where(c[:, 0] > 0, .114, -.114), np.full(len(c), -.08), np.full(len(c), .04)], 1)
    bad = (n * (c - mid)).sum(1) < 0
    t2[bad] = t2[bad][:, ::-1]
    save("shoes_rough", v=v, tri=t2)
    v, t = pair(shoe(), J)
    save("piece_shoes", v=v, tri=t)
