"""Clothes: cut from the skin, made wider and longer than the body, then left to fall (cloth simulation).

    node tools/blender.mjs blender/people/next/cloth.py -- jeans          then: -- hoodie
Reads high/posed_student.npz. Writes high/cloth_<name>.npz: v (fallen), v0 (place on the resting body, for seams and
weights), rest (the shape it was sewn in, for the flat patterns), tri, zone (pattern piece of each triangle).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from kit import *
from mathutils.bvhtree import BVHTree

what = sys.argv[sys.argv.index("--") + 1]
sc = empty()
d = load("posed_student")
J = json.loads(str(d["joints"]))
at = {j["name"]: np.array(j["head"]) for j in J}
names = [j["name"] for j in J]
V, W, Q = d["v"].astype(float), d["weights"], d["body_quads"]
ARM = [i for i, n in enumerate(names) if n.startswith(("upperarm", "lowerarm", "hand", "index", "middle", "ring", "pinky", "thumb"))]
FORE = [i for i, n in enumerate(names) if n.startswith(("lowerarm", "hand", "index", "middle", "ring", "pinky", "thumb"))]
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
rng = np.random.default_rng(4)


def cut(keep, level, planes):
    """Part of the skin, finer, cut by planes. planes: (point, normal, test(center) -> bool or None, drop outer side)."""
    used, inv = np.unique(Q[keep], return_inverse=True)
    o = mesh("cut", V[used], inv.reshape(-1, 4))
    m = o.modifiers.new("s", "SUBSURF")
    m.levels = level
    m.boundary_smooth = "PRESERVE_CORNERS"
    me = evaluated(o)
    bpy.data.objects.remove(o)
    b = bmesh.new()
    b.from_mesh(me)
    # the skin is much finer at some spots: even it out
    for _ in range(3):
        r = bmesh.ops.find_doubles(b, verts=b.verts[:], dist=0.0075)
        bmesh.ops.weld_verts(b, targetmap=r["targetmap"])
        bmesh.ops.smooth_vert(b, verts=[v for v in b.verts if not v.is_boundary], factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    cuts = []
    for co_, no_, test, drop in planes:
        faces = [f for f in b.faces if test is None or test(np.array(f.calc_center_median()))]
        # corners that nearly lie on the plane go onto it: no slivers
        c0, n0 = np.array(co_, float), np.array(no_, float) / np.linalg.norm(no_)
        for x in {v for f in faces for v in f.verts}:
            q = (np.array(x.co) - c0) @ n0
            if abs(q) < 0.32 * min(e.calc_length() for e in x.link_edges):
                x.co -= Vector(n0 * q)
        geom = list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + faces
        r = bmesh.ops.bisect_plane(b, geom=geom, dist=1e-5, plane_co=co_, plane_no=no_, clear_outer=False)
        cuts += [x for x in r["geom_cut"] if isinstance(x, bmesh.types.BMVert)]
        if drop:
            c, n = Vector(co_), Vector(no_)
            bmesh.ops.delete(b, geom=[f for f in b.faces if (test is None or test(np.array(f.calc_center_median()))) and (f.calc_center_median() - c).dot(n) > 0], context="FACES")
    bmesh.ops.triangulate(b, faces=b.faces[:])
    keepv = [x for x in set(cuts) if x.is_valid]
    r = bmesh.ops.find_doubles(b, verts=b.verts[:], keep_verts=keepv, dist=0.0045)
    bmesh.ops.weld_verts(b, targetmap=r["targetmap"])
    # tiny slivers from the cuts
    bmesh.ops.dissolve_degenerate(b, dist=0.0008, edges=b.edges[:])
    bmesh.ops.triangulate(b, faces=b.faces[:])
    loose = [v for v in b.verts if not v.link_faces]
    bmesh.ops.delete(b, geom=loose, context="VERTS")
    b.to_mesh(me)
    b.free()
    return me


def arrays(me):
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    return co(me).astype(float), t.reshape(-1, 3)


def nearest_weights(p):
    """Skin weights at the closest place of the body."""
    tri = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
    tree = BVHTree.FromPolygons(V.tolist(), tri.tolist())
    out = np.zeros((len(p), W.shape[1]), np.float32)
    for i, x in enumerate(p):
        l, n, k, _ = tree.find_nearest(Vector(x))
        a, b, c = V[tri[k]]
        M = np.stack([b - a, c - a], 1)
        s, *_ = np.linalg.lstsq(M, np.array(l) - a, rcond=None)
        w = np.clip([1 - s.sum(), s[0], s[1]], 0, 1)
        out[i] = w @ W[tri[k]] / w.sum()
    return out


def soften(x, tri, rounds, fixed=None, lam=0.5):
    n = len(x)
    i, j = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]).T
    deg = np.maximum(np.bincount(i, minlength=n) + np.bincount(j, minlength=n), 1)[:, None]
    x = x.copy()
    for _ in range(rounds):
        y = np.stack([np.bincount(i, x[j, k], n) + np.bincount(j, x[i, k], n) for k in range(x.shape[1])], 1) / deg
        nx = x + lam * (y - x)
        if fixed is not None:
            nx[fixed] = x[fixed]
        x = nx
    return x


def fnormals(v, tri):
    fn = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    n = np.zeros_like(v)
    for k in range(3):
        np.add.at(n, tri[:, k], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def finer(tri, *fields):
    """Every triangle in four, rounded: the same for all fields."""
    out = []
    for x in fields:
        o = mesh("fine", x, tri)
        m = o.modifiers.new("s", "SUBSURF")
        m.levels = 1
        m.boundary_smooth = "ALL"
        me = evaluated(o)
        # quads in order, three to a triangle: split here, so that the order stays known
        f = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", f)
        f = f.reshape(-1, 4)
        t = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]], 1).reshape(-1, 3)
        p = co(me).astype(float)
        out.append(p)
        bpy.data.objects.remove(o)
    return t, out


def collider(name, v, faces, thick=0.002, friction=8):
    o = mesh(name, v, faces)
    o.modifiers.new("c", "COLLISION")
    o.collision.thickness_outer = thick
    o.collision.thickness_inner = 0.05
    o.collision.cloth_friction = friction
    o.collision.use_culling = True
    return o


def fall(start, rest, tri, pin, frames, mass=0.35, tension=25, bend=0.6, shear=8, shrink=0, dist=0.0035, quality=8, gravity=1.0, damp=6, air=1.5, grow=30, swell=None):
    o = mesh("cloth", start, tri)
    o.shape_key_add(name="Basis")
    k = o.shape_key_add(name="rest")
    k.data.foreach_set("co", rest.astype(np.float32).ravel())
    k.value = 0
    g = o.vertex_groups.new(name="pin")
    for x in np.unique(np.round(pin[pin > 0], 2)):
        g.add(np.flatnonzero(np.round(pin, 2) == x).tolist(), float(x), "REPLACE")
    m = o.modifiers.new("cloth", "CLOTH")
    s = m.settings
    s.quality = quality
    s.mass, s.air_damping = mass, air
    s.tension_stiffness = s.compression_stiffness = tension
    s.shear_stiffness, s.bending_stiffness = shear, bend
    s.tension_damping = s.compression_damping = s.shear_damping = damp
    s.bending_damping = 0.5
    s.vertex_group_mass = "pin"
    s.pin_stiffness = 1
    # `rest_shape_key` does nothing in Blender 5.3. Instead the shape it was sewn in grows under the cloth in the first frames.
    s.use_dynamic_mesh = True
    if swell is not None:
        e = np.round(swell / swell.max(), 2)
        g = o.vertex_groups.new(name="swell")
        for x in np.unique(e[e > 0]):
            g.add(np.flatnonzero(e == x).tolist(), float(x), "REPLACE")
        s.vertex_group_shrink = "swell"
        s.shrink_min, s.shrink_max = 0.0, -float(swell.max())
    k.keyframe_insert("value", frame=2)
    k.value = 1
    k.keyframe_insert("value", frame=grow)
    s.effector_weights.gravity = gravity
    c = m.collision_settings
    c.use_collision, c.distance_min, c.collision_quality = True, dist, 4
    c.use_self_collision, c.self_distance_min, c.self_friction = True, dist, 5
    m.point_cache.frame_start, m.point_cache.frame_end = 1, frames
    last = start
    for f in range(1, frames + 1):
        sc.frame_set(f)
        if f % 10 == 0 or f == frames:
            p, _ = arrays(evaluated(o))
            print("frame", f, "moved", np.abs(p - last).max().round(4), np.linalg.norm(p - last, axis=1).mean().round(5), flush=True)
            last = p
    bpy.data.objects.remove(o)
    return last


body = mesh("body", V, Q)
body.modifiers.new("s", "SUBSURF").levels = 1
bv, bt = arrays(evaluated(body))
bpy.data.objects.remove(body)
sh = load("shoes_rough")
cen = V[Q].mean(1)
wq = W[Q].mean(1)
armq = wq[:, ARM].sum(1)


def around(p, cx, cy, k):
    """Wider about an upright line."""
    out = p.copy()
    out[:, 0] = cx + (p[:, 0] - cx) * k
    out[:, 1] = cy + (p[:, 1] - cy) * k
    return out


def rings(p, h, lo, hi, step, sel):
    """Mean center and girth of the points, by height."""
    z = np.arange(lo, hi, step)
    c = []
    for a in z:
        m = sel & (np.abs(h - a) < step)
        q = p[m]
        cc = (q.max(0) + q.min(0)) / 2
        c.append([*cc, np.linalg.norm(q - cc, axis=1).mean() * 2 * np.pi])
    return z, np.array(c)


if what == "hood":
    h = load("cloth_hoodie")
    hv, h0, ht = h["v"].astype(float), h["v0"], h["tri"]
    e = np.sort(np.concatenate([ht[:, [0, 1]], ht[:, [1, 2]], ht[:, [2, 0]]]), 1)
    ue, cnt = np.unique(e, axis=0, return_counts=True)
    rim = np.unique(ue[cnt == 1])
    rim = rim[(h0[rim, 2] > 1.44) & (np.abs(h0[rim, 0]) < .13)]
    q = hv[rim]
    C = np.array([0, -0.018])
    a = np.arctan2(q[:, 0] - C[0], -(q[:, 1] - C[1]))  # 0 in front, + to the person's left
    N, M = 120, 34
    th = np.linspace(-np.pi, np.pi, N, endpoint=False)
    o = np.argsort(a)
    ring = np.stack([np.interp(th, a[o], q[o, k], period=2 * np.pi) for k in range(3)], 1)
    for _ in range(6):
        ring = 0.5 * ring + 0.25 * (np.roll(ring, 1, 0) + np.roll(ring, -1, 0))
    out = np.stack([ring[:, 0] - C[0], ring[:, 1] - C[1]], 1)
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    # cross sections (outward, up) from the seam, over the outside, the edge of the hood, and down inside to the neck
    back = np.array([(.000, .000), (.020, -.012), (.050, -.050), (.078, -.082), (.098, -.080), (.108, -.050), (.106, -.012), (.096, .020), (.084, .034), (.070, .030), (.062, .008), (.050, -.016), (.034, -.014), (.020, .008), (.010, .020), (.002, .012), (-.003, .000)])
    side = np.array([(.000, .000), (.012, -.003), (.026, -.006), (.040, -.002), (.048, .010), (.048, .026), (.042, .040), (.034, .050), (.026, .054), (.018, .050), (.014, .040), (.011, .030), (.008, .022), (.005, .016), (.002, .010), (-.001, .005), (-.003, .000)])
    front = np.array([(.000, .000), (.006, -.006), (.014, -.013), (.023, -.016), (.030, -.012), (.033, -.003), (.031, .008), (.026, .017), (.020, .022), (.014, .021), (.010, .017), (.007, .013), (.005, .010), (.003, .007), (.001, .004), (-.001, .002), (-.003, .000)])
    def fine(c):
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        t = np.linspace(0, d[-1], M)
        x = np.stack([np.interp(t, d, c[:, k]) for k in range(2)], 1)
        for _ in range(3):
            x[1:-1] = 0.5 * x[1:-1] + 0.25 * (x[2:] + x[:-2])
        return x
    b, s_, f = fine(back), fine(side), fine(front)
    ang = np.abs(th)
    wb = ss(1.75, 2.75, ang)[:, None, None]
    wf = ss(1.15, 0.25, ang)[:, None, None]
    sec = b[None] * wb + f[None] * wf + s_[None] * np.clip(1 - wb - wf, 0, 1)
    P = ring[:, None] + np.concatenate([out[:, None] * sec[..., :1], sec[..., 1:]], 2)
    # hood hangs straight back, not fanned out
    P[..., 0] *= 1 - 0.18 * wb[..., 0] * np.clip(sec[..., 0] / 0.1, 0, 1)
    start = P.reshape(-1, 3)
    i = np.arange(N * M).reshape(N, M)
    j = np.roll(i, -1, 0)
    quad = np.stack([i[:, :-1], j[:, :-1], j[:, 1:], i[:, 1:]], -1).reshape(-1, 4)
    flip = (np.add.outer(np.arange(N), np.arange(M - 1)) % 2).ravel()[:, None].astype(bool)
    tri = np.where(np.repeat(flip, 6, 1), quad[:, [0, 1, 2, 0, 2, 3]], quad[:, [0, 1, 3, 1, 2, 3]]).reshape(-1, 3)
    if (np.einsum("ij,ij->i", fnormals(start, tri)[i[:, 8]], np.stack([out[:, 0], out[:, 1], 0 * out[:, 0]], 1)).mean() < 0):
        tri = tri[:, ::-1]
    pin = np.zeros(len(start))
    pin[i[:, 0]] = pin[i[:, -1]] = 1
    # the edge of the hood is a stiff doubled band: it keeps some of its place
    rest = start.copy()
    y = np.repeat(np.linspace(0, 1, M)[None], N, 0).ravel()
    swell = np.repeat((0.05 + 0.07 * wb[:, 0, 0])[:, None], M, 1).ravel() * ss(0, .1, y) * ss(1, .9, y)
    start += rng.normal(0, 0.0008, start.shape)
    collider("body", bv, bt)
    collider("hoodie", hv, ht, 0.0015, friction=20)
    v = fall(start, rest, tri, pin, 26, mass=0.05, tension=25, bend=1.5, shear=8, dist=0.002, swell=swell, grow=8)
    # angle as a direction: it goes round without a jump
    p = pn = np.stack([np.cos(np.repeat(th, M)), np.sin(np.repeat(th, M)), y], 1)
    zone = np.zeros(len(tri), int)
elif what == "jeans":
    TOP = 0.985
    yc = -0.018
    keep = (cen[:, 2] < TOP + 0.05) & (cen[:, 2] > 0.06) & (armq < 0.3)
    HEM = 0.10
    me = cut(keep, 1, [((0, 0, TOP), (0, -.12, 1), None, True), ((0, 0, HEM), (0, 0, -1), None, True), ((0, yc, 0), (0, 1, 0), None, False), ((0, 0, 0), (1, 0, 0), None, False)])
    p, tri = arrays(me)
    side = np.where(p[:, 0] >= 0, 1.0, -1.0)
    leg = p.copy()
    leg[:, 0] *= side
    z, r = rings(leg[:, :2], leg[:, 2], HEM, 0.80, 0.02, np.ones(len(p), bool))
    cx, cy, girth = [np.interp(p[:, 2], z, np.convolve(np.pad(r[:, k], 2, "edge"), np.ones(5) / 5, "valid")) for k in range(3)]
    # girth of the trouser leg by height
    want = np.interp(p[:, 2], [0.1, 0.3, 0.5, 0.65, 0.8, 0.9], [.56, .57, .61, .645, .68, .68])
    k = np.maximum(want / girth, 1.02)
    low = 1 - ss(0.76, 0.90, p[:, 2])
    legc = np.stack([side * cx, cy + 0.004], 1)
    n = fnormals(p, tri)
    hipk = 1.03 + 0.07 * ss(TOP - 0.03, TOP - 0.12, p[:, 2])
    hipc = np.array([0, -0.012])
    wide = p.copy()
    wide[:, :2] = (legc + (p[:, :2] - legc) * k[:, None]) * low[:, None] + (hipc + (p[:, :2] - hipc) * hipk[:, None] + n[:, :2] * 0.004) * (1 - low[:, None])
    # crotch hangs a little
    crotch = np.exp(-(p[:, 0] / 0.045) ** 2) * np.exp(-((p[:, 2] - 0.80) / 0.05) ** 2)
    wide[:, 2] -= 0.022 * crotch
    start = wide.copy()
    leg_ = low > 0.5
    start[leg_, 0] = side[leg_] * np.maximum(np.abs(start[leg_, 0]), 0.0035)
    mid = np.abs(p[:, 0]) < 1e-5
    start[mid, 0] = 0
    # longer than the leg: it stacks on the shoe
    extra = lambda z: 0.050 * ss(0.23, 0.10, z) + 0.014 * ss(0.56, 0.47, z) + 0.015 * ss(0.92, 0.6, z)
    rest = wide.copy()
    zz = np.linspace(TOP, HEM, 200)
    rest[:, 2] = p[:, 2] - np.interp(-p[:, 2], -zz, np.cumsum(np.concatenate([[0], -np.diff(zz)]) * 0) + extra(zz)) * (1 - 0.45 * ss(0.02, -0.07, p[:, 1] - cy) * low) - 0.022 * crotch
    grow = 1 + 0.015 * low
    rest[:, 0] = side * (cx + (np.abs(rest[:, 0]) - cx) * grow)
    rest[:, 1] = cy + (rest[:, 1] - cy) * grow
    start += rng.normal(0, 0.0006, start.shape)
    start[mid, 0] = 0
    pin = np.where(p[:, 2] > TOP - 0.035 + 0.12 * p[:, 1], 1.0, 0.0)
    pin = np.maximum(pin, 0.0)
    keepb = V[Q].mean(1)[:, 2] > 0.09
    collider("body", bv, bt)
    collider("shoes", sh["v"], sh["tri"], 0.0015, friction=5)
    g = np.array([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0.0]])
    collider("ground", g, np.array([[0, 1, 2, 3]]))
    L = np.linalg.norm(p[tri] - p[np.roll(tri, 1, 1)], axis=2)
    print("verts", len(p), "tris", len(tri), "edge mm", np.percentile(L * 1000, [0, 1, 10, 50, 90, 100]).round(1))
    v = fall(start, rest, tri, pin, 90, mass=0.12, tension=40, bend=6, shear=20, quality=12, dist=0.0025)
    c = p[tri].mean(1)
    zone = (c[:, 0] < 0) * 1 + (c[:, 1] > yc) * 2
    pn = p
elif what == "hoodie":
    HEM = 0.865
    yc = -0.012
    jl = {s: [at[f"{b}_{s}"] for b in ("upperarm", "lowerarm", "hand")] for s in "lr"}
    keep = (cen[:, 2] > HEM - 0.05) & (cen[:, 2] < 1.60) & ((armq > 0.5) | (cen[:, 2] > HEM - 0.05))
    # no legs, no fingers
    keep &= ~((armq > 0.5) & (wq[:, [i for i in ARM if names[i][:5] in ("index", "middl", "ring_", "pinky", "thumb")]].sum(1) > 0.1))
    isarm = lambda c: abs(c[0]) > 0.17 + 0.25 * max(0, 1.36 - c[2]) * 0 + 0.0 and c[2] < 1.43 and abs(c[0]) > np.interp(c[2], [0.8, 1.2, 1.36], [0.19, 0.19, 0.165])
    pl = [((0, 0, HEM), (0, 0, -1), lambda c: not isarm(c), True), ((0, -0.08, 1.485), (0, -.52, 1), lambda c: c[2] > 1.42, True)]
    for s, t in (("l", 1), ("r", -1)):
        a, e, h = jl[s]
        on = lambda c, t=t: isarm(c) and c[0] * t > 0
        f = (h - e) / np.linalg.norm(h - e)
        pl.append((h + f * 0.012, f, on, True))
        x = np.array([1.0, 0, 0])
        for q0, q1, lo in ((a, e, False), (e, h, True)):
            nrm = np.cross(q1 - q0, x)
            pl.append((q0, nrm / np.linalg.norm(nrm), (lambda c, t=t, e=e, lo=lo: isarm(c) and c[0] * t > 0 and (c[2] < e[2]) == lo), False))
        # armhole
        pl.append(((0.178 * t, 0, 1.40), (t, 0, 0.42), (lambda c, t=t: c[0] * t > 0.08 and c[2] > 1.25 and not (c[2] < 1.33 and c[0] * t > 0.2)), False))
    pl.append(((0, yc, 0), (0, 1, 0), lambda c: not isarm(c), False))
    me = cut(keep, 1, pl)
    p, tri = arrays(me)
    # only the biggest connected piece
    comp = np.arange(len(p))
    for _ in range(4000):
        low = comp[tri].min(1)
        new = comp.copy()
        for k in range(3):
            np.minimum.at(new, tri[:, k], low)
        if (new == comp).all():
            break
        comp = new
    big = comp == np.bincount(comp).argmax()
    m = np.cumsum(big) - 1
    tri = m[tri[big[tri[:, 0]]]]
    p = p[big]
    w = nearest_weights(p)
    wa, wf = w[:, ARM].sum(1), w[:, FORE].sum(1)
    n = fnormals(p, tri)
    side = np.where(p[:, 0] >= 0, 1.0, -1.0)
    # --- sleeves: wider about the arm
    A, E, H = [np.where(side[:, None] > 0, jl["l"][k], jl["r"][k]) for k in range(3)]
    def on_axis(q, a, b):
        dd = b - a
        L = np.linalg.norm(dd, axis=1, keepdims=True)
        dd = dd / L
        s = ((q - a) * dd).sum(1, keepdims=True)
        return a + s * dd, (s / L)[:, 0], dd, L[:, 0]
    cu, su, du, lu = on_axis(p, A, E)
    cf, sf, df, lf = on_axis(p, E, H)
    c = cu * (1 - wf[:, None]) + cf * wf[:, None]
    s = np.where(wf < 0.5, np.clip(su, -0.3, 1), 1 + np.clip(sf, 0, 1.3))
    ra = np.linalg.norm(p - c, axis=1)
    # radius of the sleeve along the arm, meters
    want = np.interp(s, [0, .4, 1, 1.5, 1.80, 1.86, 2.06], [.066, .060, .054, .050, .045, .037, .0325])
    mean = np.interp(s, *(lambda b: (b, [ra[(np.abs(s - x) < .06) & (wa > .7)].mean() for x in b]))(np.linspace(.3, 1.95, 18)))
    ks = np.clip(want / mean, 1.03, 2)
    puff = ss(-0.05, 0.55, s)
    sleeve = (c + (p - c) * ks[:, None]) * puff[:, None] + (p + n * 0.012) * (1 - puff[:, None])
    # --- body: hangs from chest and shoulders
    dx, dy = p[:, 0], p[:, 1] - yc
    r = np.hypot(dx, dy)
    ax = np.interp(p[:, 2], [.86, .915, .93, .98, 1.2, 1.38], [.200, .202, .216, .214, .200, .185])
    by = np.interp(p[:, 2], [.86, .915, .93, .98, 1.2, 1.38], [.142, .144, .160, .158, .152, .135])
    cy = np.interp(p[:, 2], [.86, 1.0, 1.25, 1.4], [-.012, -.014, -.024, -.02])
    dy = p[:, 1] - cy
    ux, uy = dx / np.maximum(np.hypot(dx, dy), 1e-6), dy / np.maximum(np.hypot(dx, dy), 1e-6)
    re = 1 / ((np.abs(ux) / ax) ** 2.4 + (np.abs(uy) / by) ** 2.4) ** (1 / 2.4)
    rr = np.maximum(np.hypot(dx, dy) + 0.010, re)
    hang = np.stack([ux * rr, cy + uy * rr, p[:, 2]], 1)
    up = ss(1.30, 1.42, p[:, 2])[:, None]
    neck = ss(0.13, 0.075, np.abs(p[:, 0]))[:, None] * ss(1.42, 1.47, p[:, 2])[:, None]
    torso = hang * (1 - up) + (p + n * (0.011 - 0.005 * neck)) * up
    wb = ss(0.25, 0.75, wa)[:, None]
    start = torso * (1 - wb) + sleeve * wb
    start = soften(start, tri, 6, None, 0.4)
    # under the arm nothing may touch at the start
    edge = lambda: None
    # --- sewn longer and wider: how much, by place
    rest = start.copy()
    swell = (0.075 + .06 * ss(1.12, 1.0, p[:, 2]) + .06 * ss(.10, .16, np.abs(p[:, 0])) * ss(1.10, 1.25, p[:, 2])) * ss(HEM + 0.055, HEM + 0.10, p[:, 2]) * ss(1.46, 1.36, p[:, 2])
    arm_ = np.interp(s, [0, .3, .9, 1.1, 1.5, 1.80, 1.85], [.03, .06, .13, .15, .12, .10, 0])
    swell = swell * (1 - wb[:, 0]) + arm_ * wb[:, 0]
    start += rng.normal(0, 0.0005, start.shape)
    e = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), 1)
    ue, cnt = np.unique(e, axis=0, return_counts=True)
    rim = np.zeros(len(p), bool)
    rim[np.unique(ue[cnt == 1])] = True
    print("open edge loops", rim.sum(), "z", np.round(np.unique(np.round(p[rim][:, 2], 2)), 2)[:60])
    pin = np.where(rim, 1.0, 0.0)
    pin[(wa > .5) & (s > 1.97)] = 1
    pin[(wa < .5) & (p[:, 2] < HEM + 0.012)] = 1
    pin[(p[:, 2] > 1.485 + .52 * (p[:, 1] + .08) - .012) & (np.abs(p[:, 0]) < .12)] = 1
    collider("body", bv, bt)
    j = load("cloth_jeans")
    jv = j["v"]
    collider("jeans", jv, j["tri"], 0.001)
    L = np.linalg.norm(p[tri] - p[np.roll(tri, 1, 1)], axis=2)
    print("verts", len(p), "tris", len(tri), "edge mm", np.percentile(L * 1000, [0, 1, 10, 50, 90, 100]).round(1))
    v = fall(start, rest, tri, pin, 80, mass=0.12, tension=25, bend=.45, shear=6, dist=0.0025, swell=swell)
    c = p[tri].mean(1)
    arm = np.zeros(len(tri), bool)
    t = np.where(c[:, 0] > 0, 1, -1)
    armh = (np.abs(c[:, 0]) - 0.178) * 1 + (c[:, 2] - 1.40) * 0.42 > 0
    arm = np.array([isarm(x) for x in c]) | (armh & (c[:, 2] > 1.25))
    zone = np.zeros(len(tri), int)
    zone[~arm] = (c[~arm][:, 1] > yc) * 1
    for sgn, base, sd in ((1, 2, "l"), (-1, 4, "r")):
        m = arm & (t == sgn)
        a, e_, h = jl[sd]
        x = np.array([1.0, 0, 0])
        n1, n2 = np.cross(e_ - a, x), np.cross(h - e_, x)
        f = np.where(c[m][:, 2] > e_[2], (c[m] - a) @ n1, (c[m] - e_) @ n2)
        zone[m] = base + (f > 0)
    np.savez_compressed(os.path.join(HIGH, "cloth_hoodie_extra.npz"), s=s, wa=wa, start=start)
    pn = p
def hem(v, tri, sel, rounds=30):
    """Open edges run smooth, and the cloth just above follows."""
    e = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), 1)
    ue, cnt = np.unique(e, axis=0, return_counts=True)
    b = ue[cnt == 1]
    b = b[sel[b].all(1)]
    n = len(v)
    deg = np.maximum(np.bincount(b.ravel(), minlength=n), 1)[:, None]
    on = np.zeros(n, bool)
    on[b.ravel()] = True
    x = v.copy()
    for _ in range(rounds):
        y = np.stack([np.bincount(b[:, 0], x[b[:, 1], k], n) + np.bincount(b[:, 1], x[b[:, 0], k], n) for k in range(3)], 1) / deg
        x[on] += 0.5 * (y[on] - x[on])
    # two rounds of the rest keep up
    return soften(x, tri, 6, ~sel | on, 0.5)


def deeper(v, tri, much, wide, most, free):
    """Folds as they fell, but more of them: what stands out from the smoothed cloth stands out further."""
    low = soften(v, tri, wide, None, 0.6)
    d = v - low
    l = np.linalg.norm(d, axis=1, keepdims=True)
    return v + d * much * np.minimum(1, most / np.maximum(l * much, 1e-9)) * free[:, None]


def straight(v, p):
    """Baggy trousers hang like tubes: width, depth and middle of each leg run evenly from the thigh to the hem. Folds stay."""
    v = v.copy()
    zz = np.linspace(HEM, .80, 57)
    for sg in (1, -1):
        m = np.flatnonzero((p[:, 0] * sg >= 0) & (p[:, 2] < .80))
        box = []
        for z in zz:
            k = m[np.abs(p[m, 2] - z) < .014]
            box.append([np.percentile(v[k, 0], 2), np.percentile(v[k, 0], 98), np.percentile(v[k, 1], 2), np.percentile(v[k, 1], 98)])
        box = np.array(box)
        for _ in range(8):
            box[1:-1] = .5 * box[1:-1] + .25 * (box[2:] + box[:-2])
        t = ss(.10, .74, zz) * .0 + (zz - HEM) / (.74 - HEM)
        i = np.argmin(np.abs(zz - .74))
        out = np.zeros((len(m), 2))
        for a, hemw in ((0, .188), (1, .232)):
            lo, hi = box[:, 2 * a], box[:, 2 * a + 1]
            mid, wid = (lo + hi) / 2, hi - lo
            wt = np.interp(zz, [HEM, .30, .74], [hemw, hemw - .006, wid[i]])
            mt = np.interp(zz, [HEM, .74], [mid[:6].mean(), mid[i]]) if a == 0 else mid
            on = ss(.78, .66, zz)
            kx = 1 + (wt / wid - 1) * on
            mx = mid + (mt - mid) * on
            z_ = p[m, 2]
            out[:, a] = np.interp(z_, zz, mx) + (v[m, a] - np.interp(z_, zz, mid)) * np.interp(z_, zz, kx)
            print("leg", sg, "xy"[a], "width was", wid[::8].round(3), "now", (wid * kx)[::8].round(3))
        v[m, :2] = out
        v[m, 0] = sg * np.maximum(v[m, 0] * sg, .0015)
    return v


if what == "jeans":
    v = deeper(v, tri, 0.7, 14, 0.010, ss(HEM + .02, HEM + .07, p[:, 2]) * ss(TOP - .04, TOP - .12, p[:, 2]))
    v = straight(v, p)
    v = hem(v, tri, p[:, 2] < HEM + 0.05, 24)
    v = soften(v, tri, 1, pin > 0, 0.35)
    v[:, 2] = np.maximum(v[:, 2], 0.004)
if what == "hood":
    v = soften(v, tri, 2, pin > 0, 0.4)
if what == "hoodie":
    near = rim.copy()
    for _ in range(2):
        near[tri[near[tri].any(1)]] = True
    away = np.minimum(ss(1.44, 1.38, p[:, 2]), ss(HEM + .055, HEM + .09, p[:, 2])) * (1 - wb[:, 0]) + ss(1.9, 1.75, s) * ss(0, .3, s) * wb[:, 0]
    v = deeper(v, tri, 1.2, 14, 0.012, away * (1 - np.clip(pin, 0, 1)))
    v = hem(v, tri, near, 10)
tri0 = tri
tri, (v, pn, rest) = finer(tri0, v, pn, rest)
from_ = np.repeat(np.arange(len(tri0)), 6)  # three quads of two triangles each
assert len(from_) == len(tri), (len(from_), len(tri))
zone = zone[from_]
print("fine", len(v), len(tri))
if what == "hood":
    zone[:] = 0
    pn = np.stack([np.arctan2(pn[:, 1], pn[:, 0]), np.clip(pn[:, 2], 0, 1), 0 * pn[:, 0]], 1)
save("cloth_" + what, v=v.astype(np.float32), v0=pn.astype(np.float32), rest=rest.astype(np.float32), tri=tri, zone=zone)
save("piece_" + what, v=v.astype(np.float32), tri=tri)
save("piece_" + what + "0", v=start.astype(np.float32), tri=tri0)
print("zones", np.bincount(zone))
