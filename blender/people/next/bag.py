"""The backpack: a soft box that is filled and sags (cloth simulation), a front pocket, and straps laid over the hoodie.

    node tools/blender.mjs blender/people/next/bag.py
Reads high/cloth_hoodie.npz (for where the straps lie). Writes high/cloth_bag.npz with flat patches 0..1 (u, v down).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

sc = empty()
rng = np.random.default_rng(3)
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
nrm = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)
parts = []


def grid(P, U, zone, flip=False):
    n, m = P.shape[:2]
    i = np.arange(n * m).reshape(n, m)
    q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    if flip:
        q = q[:, ::-1]
    t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]], 1).reshape(-1, 3)
    return dict(v=P.reshape(-1, 3), tri=t, uv=U.reshape(-1, 2)[t], zone=np.full(len(t), zone))


# ---- box: around the outline (x, z), then from the back panel over the side to the middle of the front
BACK_Y, W2, Z0, Z1 = 0.112, 0.150, 0.955, 1.375


def outline(n, w, z0, z1, top):
    """A rounded arch: flat bottom, round top. Starts in the middle of the bottom."""
    pts = []
    r0, r1 = 0.045, top
    c = [(w - r0, z0 + r0, -90, 0, r0), (w - r1, z1 - r1, 0, 90, r1), (-(w - r1), z1 - r1, 90, 180, r1), (-(w - r0), z0 + r0, 180, 270, r0)]
    pts.append((0, z0))
    for cx, cz, a0, a1, r in c:
        for a in np.radians(np.linspace(a0, a1, 16)):
            pts.append((cx + r * np.cos(a), cz + r * np.sin(a)))
    pts.append((0, z0))
    p = np.array(pts)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    t = np.linspace(0, d[-1], n)
    return np.stack([np.interp(t, d, p[:, k]) for k in range(2)], 1), d[-1]


def pillow(n, m, w, z0, z1, top, y0, depth, dome, rects, zone, back=True, taper=0.0):
    """rects: side strip, front, back in the flat picture."""
    o, per = outline(n, w, z0, z1, top)
    c = np.array([0, (z0 + z1) / 2])
    out = []
    side, front, rear = rects
    # side wall
    s = np.linspace(0, 1, m)
    dep = depth * (1 - taper * ss(z0 + 0.1, z1, o[:, 1]))[:, None]
    P = np.empty((n, m, 3))
    bulge = 0.006 * np.sin(np.pi * s)[None]
    on = nrm(o - c)
    P[..., 0] = o[:, None, 0] + on[:, None, 0] * bulge
    P[..., 2] = o[:, None, 1] + on[:, None, 1] * bulge
    P[..., 1] = y0 + dep * s
    x, y = np.meshgrid(np.linspace(0, 1, n), s, indexing="ij")
    out.append(grid(P, np.stack([side[0] + (side[2] - side[0]) * x, side[1] + (side[3] - side[1]) * y], -1), zone))
    for lo, rect, yy, sg, z in ((True, front, dep[:, 0] + y0, 1, zone + 1), (False, rear, np.full(n, y0), -1, zone + 2)):
        if not lo and not back:
            continue
        k = np.linspace(1, 0.0, 14)
        P = np.empty((n, 14, 3))
        P[..., 0] = c[0] + (o[:, None, 0] - c[0]) * k
        P[..., 2] = c[1] + (o[:, None, 1] - c[1]) * k
        P[..., 1] = (yy.mean() + (yy - yy.mean())[:, None] * k) + sg * (dome if lo else 0.004) * (1 - k ** 2.2)
        U = np.stack([rect[0] + (rect[2] - rect[0]) * (P[..., 0] * sg / w + 1) / 2, rect[1] + (rect[3] - rect[1]) * (z1 - P[..., 2]) / (z1 - z0)], -1)
        out.append(grid(P, U, z, flip=lo is False))
    return out


SIDE, FRONT, REAR = (0, 0, 1, .115), (0, .125, .36, .62), (.37, .125, .73, .62)
PSIDE, PFRONT = (0, .635, .70, .685), (0, .695, .34, .985)
STRAP, WEB, HANDLE = (.75, .125, .87, .98), (.89, .125, .93, .98), (.95, .125, .99, .40)

d = load("cloth_hoodie")
HV, HT = d["v"].astype(float), d["tri"]
HZ = d["zone"]


PUFF = float(sys.argv[sys.argv.index('--') + 1]) if '--' in sys.argv else 120.0


def weld_sim(ps, pinned, swell, frames, pressure, others):
    """One soft shell from several grids."""
    v = np.concatenate([p["v"] for p in ps])
    off = np.cumsum([0] + [len(p["v"]) for p in ps])
    tri = np.concatenate([p["tri"] + o for p, o in zip(ps, off)])
    _, first, inv = np.unique(np.round(v * 5000), axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    w, t = v[first], inv[tri]
    ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    o = mesh("shell", w + rng.normal(0, .0006, w.shape), t[ok])
    # facing out everywhere
    bpy.context.view_layer.objects.active = o
    import bmesh
    b = bmesh.new()
    b.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(b, faces=b.faces[:])
    # the air pushes along the normals: on the front they have to point away from the back
    b.normal_update()
    mid_y = np.mean([q.co.y for q in b.verts])
    s_ = sum(f.normal.y * f.calc_area() for f in b.faces if f.calc_center_median().y > mid_y)
    print("front faces out", round(s_, 4))
    if s_ < 0:
        bmesh.ops.reverse_faces(b, faces=b.faces[:])
    b.to_mesh(o.data)
    b.free()
    pin = pinned(w)
    g = o.vertex_groups.new(name="pin")
    g.add(np.flatnonzero(pin > 0).tolist(), 1.0, "REPLACE")
    m = o.modifiers.new("cloth", "CLOTH")
    s = m.settings
    s.quality, s.mass, s.air_damping = 8, 0.10, 2
    s.tension_stiffness = s.compression_stiffness = 40
    s.shear_stiffness, s.bending_stiffness = 12, 1.2
    s.tension_damping = s.compression_damping = s.shear_damping = 6
    s.vertex_group_mass = "pin"
    s.shrink_min = -swell
    s.use_pressure, s.uniform_pressure_force = True, pressure * PUFF
    s.effector_weights.gravity = 0.06        # the fabric holds its shape; a tenth of a kilo per point would pull it flat
    m.collision_settings.use_collision = True
    m.collision_settings.distance_min = 0.002
    m.collision_settings.use_self_collision = True
    m.collision_settings.self_distance_min = 0.002
    m.point_cache.frame_end = frames
    for f in range(1, frames + 1):
        sc.frame_set(f)
    me = evaluated(o)
    x = co(me).astype(float)
    print("shell moved", np.abs(x - w).max(0).round(3), "range", x.min(0).round(3), x.max(0).round(3))
    bpy.data.objects.remove(o)
    x = x[inv]
    for p, a, b_ in zip(ps, off[:-1], off[1:]):
        p["v0"], p["v"] = p["v"], x[a:b_]
    return ps


main = pillow(121, 13, W2, Z0, Z1, 0.10, BACK_Y, 0.135, 0.022, (SIDE, FRONT, REAR), 0, taper=0.30)
main = weld_sim(main, lambda w: np.where((w[:, 1] < BACK_Y + 0.012) & (w[:, 2] > Z0 + .06), 1.0, 0), 0.035, 50, 0.9, [])
sh = np.concatenate([p["v"] for p in main])
tri_all = np.concatenate([p["tri"] + o for p, o in zip(main, np.cumsum([0] + [len(p["v"]) for p in main]))])
front_y = BACK_Y + 0.135
pocket = pillow(97, 9, 0.122, Z0 + 0.02, Z0 + 0.225, 0.05, front_y - 0.004, 0.036, 0.019, (PSIDE, PFRONT, None), 3, back=False)
# full of things, so it keeps its shape: as built, with a few soft dents (a simulated one crumpled)
for q in pocket:
    q["v0"] = q["v"].copy()
    x_, z_ = q["v"][:, 0], q["v"][:, 2]
    k_ = ss(front_y + .012, front_y + .036, q["v"][:, 1])
    q["v"][:, 1] += k_ * (.0022 * np.sin(x_ * 55 + z_ * 21) * np.sin(z_ * 47 - 1.0) - .0030 * np.exp(-((z_ - (Z0 + .150 - .9 * x_ * x_)) / .010) ** 2))
# sewn onto the filled front: every point as far out as the front is at its place
from mathutils.kdtree import KDTree
fv = main[1]["v"]
near_ = KDTree(len(fv))
for i, q in enumerate(fv):
    near_.insert((q[0], 0, q[2]), i)
near_.balance()
for q in pocket:
    lift = np.array([np.mean([fv[i][1] for _, i, _ in near_.find_n((a[0], 0, a[2]), 12)]) for a in q["v"]])
    q["v"][:, 1] += lift - front_y + .003
parts += main + pocket

# ---- straps: guesses that are pushed out until they lie on the hoodie
from mathutils.bvhtree import BVHTree
tree = BVHTree.FromPolygons(HV.tolist(), HT[HZ < 2].tolist())      # not over the sleeves


def lay(ctrl, n, wide, gap):
    """ctrl: (x, y, z, outward x, y, z). Returns points on the cloth and the outward directions."""
    c = np.array(ctrl, float)
    t = np.linspace(0, 1, n)
    k = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c[:, :3], axis=0), axis=1))])
    k /= k[-1]
    a = np.stack([np.interp(t, k, c[:, i]) for i in range(6)], 1)
    for _ in range(8):
        a[1:-1] = .5 * a[1:-1] + .25 * (a[2:] + a[:-2])
    p, o_ = a[:, :3], nrm(a[:, 3:])
    along = nrm(np.gradient(p, axis=0))
    o_ = nrm(o_ - along * (o_ * along).sum(1, keepdims=True))
    across = np.cross(along, o_)
    h = np.zeros(n)
    for i in range(n):
        best = []
        for s in np.linspace(-.5, .5, 5):
            q = p[i] + across[i] * wide * s
            hit = tree.ray_cast(Vector(q + o_[i] * 0.10), Vector(-o_[i]), 0.16)
            if hit[0] is not None:
                best.append((np.array(hit[0]) - q) @ o_[i])
        h[i] = np.mean(best) * .6 + np.max(best) * .4 if best else np.nan
    bad = np.isnan(h)
    if bad.any():
        h[bad] = np.interp(t[bad], t[~bad], h[~bad]) if (~bad).any() else 0
    for _ in range(4):
        h[1:-1] = np.maximum(h[1:-1], .5 * h[1:-1] + .25 * (h[2:] + h[:-2]))
    for _ in range(6):
        h[1:-1] = .5 * h[1:-1] + .25 * (h[2:] + h[:-2])
    return p + o_ * (h + gap)[:, None], o_


def band(p, o_, wide, thick, rect, zone, rnd=True):
    along = nrm(np.gradient(p, axis=0))
    across = nrm(np.cross(along, o_))
    n = len(p)
    if np.isscalar(wide):
        wide = np.full(n, wide)
    sec = [(-.5, 0), (-.5, .55), (-.44, .95), (-.2, 1.0), (0, 1.0), (.2, 1.0), (.44, .95), (.5, .55), (.5, 0), (0, -.05), (-.5, 0)] if rnd else [(-.5, 0), (-.5, 1), (.5, 1), (.5, 0), (-.5, 0)]
    sec = np.array(sec)
    P = p[:, None] + across[:, None] * sec[None, :, :1] * wide[:, None, None] + o_[:, None] * sec[None, :, 1:] * thick
    x = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(sec * [1, .3], axis=0), axis=1))])
    x /= x[-1]
    a, b, c, d_ = rect
    s = np.linspace(0, 1, n)
    U = np.stack(np.broadcast_arrays(a + (c - a) * x[None], b + (d_ - b) * s[:, None]), -1)
    return grid(P, U, zone)


for sx in (1, -1):
    pad = [(.062 * sx, .098, 1.345, 0, .7, .45), (.080 * sx, .070, 1.455, 0, .55, .8), (.095 * sx, .010, 1.500, 0, 0, 1), (.104 * sx, -.055, 1.465, 0, -.6, .8), (.112 * sx, -.115, 1.36, 0, -1, .15), (.128 * sx, -.135, 1.22, .15 * sx, -1, 0)]
    p, o_ = lay(pad, 40, .055, .001)
    wide = .062 - .018 * ss(.72, 1.0, np.linspace(0, 1, 40)) - .010 * ss(.12, 0, np.linspace(0, 1, 40))
    parts.append(band(p, o_, wide, .012, STRAP, 5))
    web = [(*p[-3], *o_[-3]), (.160 * sx, -.115, 1.10, .7 * sx, -.7, 0), (.192 * sx, -.02, 1.045, 1 * sx, 0, 0), (.175 * sx, .07, 1.01, .8 * sx, .6, 0), (.140 * sx, .118, .99, .3 * sx, .9, 0)]
    q, oq = lay(web, 34, .025, .0015)
    q[-6:] = q[-6:] + (np.array([.142 * sx, .122, .990]) - q[-1]) * np.linspace(0, 1, 6)[:, None]
    parts.append(band(q, oq, .025, .0022, WEB, 6, False))
    # loose end of the webbing below the buckle
    e = np.stack([np.full(9, p[-2, 0]) + sx * np.linspace(0, .006, 9), p[-2, 1] - .012 - .006 * np.sin(np.linspace(0, 2.4, 9)), p[-2, 2] + .01 - np.linspace(0, .115, 9)], 1)
    parts.append(band(e, np.repeat(np.array([[0, -1.0, 0]]), 9, 0), .025, .0018, WEB, 6, False))
    # buckle
    b0, bo = p[-2] + o_[-2] * .008, o_[-2]
    al = nrm(p[-1] - p[-4])
    bp = np.stack([b0 + al * t for t in np.linspace(-.016, .018, 4)])
    parts.append(band(bp, np.repeat(bo[None], 4, 0), .036, .008, (.95, .45, .99, .52), 7))
# handle
a = np.linspace(-1, 1, 15)
hp = np.stack([.045 * a, np.full(15, BACK_Y + .008) + .004 * (1 - a * a), 1.372 + .030 * (1 - a ** 4)], 1)
hn = np.stack([0 * a, 0 * a + .2, 1 - a * a + .15], 1)
parts.append(band(hp, nrm(hn), .024, .006, HANDLE, 8))

off = np.cumsum([0] + [len(p["v"]) for p in parts])
v = np.concatenate([p["v"] for p in parts])
tri = np.concatenate([p["tri"] + o for p, o in zip(parts, off)])
uv = np.concatenate([p["uv"] for p in parts])
zone = np.concatenate([p["zone"] for p in parts])
save("cloth_bag", v=v.astype(np.float32), tri=tri, uv=uv.astype(np.float32), zone=zone)
save("piece_bag", v=v.astype(np.float32), tri=tri)
save("piece_bag0", v=v.astype(np.float32), tri=tri)
print("bag", len(v), len(tri))
