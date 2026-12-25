"""From dense triangle soups to game meshes: decimation, charts, unwrapping and packing."""
import numpy as np

import bpy


def new_object(name, V, T, coll=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([], [], [])
    n, m = len(V), len(T)
    me.vertices.add(n)
    me.vertices.foreach_set("co", np.asarray(V, np.float32).ravel())
    me.loops.add(m * 3)
    me.loops.foreach_set("vertex_index", np.asarray(T, np.int32).ravel())
    me.polygons.add(m)
    me.polygons.foreach_set("loop_start", np.arange(0, m * 3, 3, dtype=np.int32))
    me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    o = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def arrays(me):
    V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", V)
    me.calc_loop_triangles()
    T = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", T)
    return V.reshape(-1, 3).astype(np.float64), T.reshape(-1, 3)


def decimate(V, T, target, weight=None):
    """Quadric collapse to `target` triangles. weight (0..1 per vertex): higher keeps more detail there."""
    if len(T) <= target:
        return V, T
    o = new_object("tmp_decimate", V, T)
    m = o.modifiers.new("d", "DECIMATE")
    m.decimate_type = "COLLAPSE"
    m.ratio = target / len(T)
    m.use_collapse_triangulate = True
    if weight is not None:
        g = o.vertex_groups.new(name="w")
        q = np.clip(np.round(np.asarray(weight) * 20) / 20, 0, 1)
        for v in np.unique(q):
            g.add(np.nonzero(q == v)[0].tolist(), float(v), "REPLACE")
        m.vertex_group = "w"
        m.invert_vertex_group = True
        m.vertex_group_factor = 1.0
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    V2, T2 = arrays(me)
    ev.to_mesh_clear()
    old = o.data
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(old)
    return clean(V2, T2)


def clean(V, T):
    """Drop degenerate faces, doubled faces and unused vertices."""
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    ar = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    T = T[ar > 1e-10]
    _, first, inv = np.unique(np.sort(T, 1), axis=0, return_index=True, return_inverse=True)
    n = np.bincount(inv.ravel())
    T = T[np.sort(first[n == 1])]
    u, inv = np.unique(T.ravel(), return_inverse=True)
    return V[u], inv.reshape(-1, 3).astype(np.int32)


def face_normals(V, T):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    n = np.cross(b - a, c - a)
    l = np.linalg.norm(n, axis=1)
    return n / np.maximum(l, 1e-20)[:, None], l / 2


def neighbors(T):
    """Pairs of faces that share an edge, and the length-independent edge list."""
    E = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    f = np.tile(np.arange(len(T)), 3)
    k = np.sort(E, 1)
    key = k[:, 0].astype(np.int64) * (T.max() + 1) + k[:, 1]
    o = np.argsort(key, kind="stable")
    key, f = key[o], f[o]
    m = np.nonzero(key[1:] == key[:-1])[0]
    return f[m], f[m + 1], k[o][m]


def components(n, a, b):
    """Connected components of n items joined by the pairs (a, b)."""
    lab = np.arange(n)
    while True:
        m = np.minimum(lab[a], lab[b])
        new = lab.copy()
        np.minimum.at(new, a, m)
        np.minimum.at(new, b, m)
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    _, lab = np.unique(lab, return_inverse=True)
    return lab


def charts(V, T, dirs, smooth=12, min_area=0.004, prefer=None):
    """Split a surface into patches that face one of `dirs`; small crumbs join the neighbor they touch most."""
    N, A = face_normals(V, T)
    a, b, e = neighbors(T)
    n = N * A[:, None]
    for _ in range(smooth):
        s = n * 1.0
        np.add.at(s, a, n[b]); np.add.at(s, b, n[a])
        n = s / np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-20) * A[:, None]
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)
    D = np.asarray(dirs, float); D = D / np.linalg.norm(D, axis=1, keepdims=True)
    score = n @ D.T
    if prefer is not None:
        score = score + prefer
    lab = score.argmax(1)
    el = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)
    for _ in range(30):
        same = lab[a] == lab[b]
        comp = components(len(T), a[same], b[same])
        area = np.bincount(comp, A)
        small = area < min_area
        if not small.any() or comp.max() == 0:
            break
        # border length between each small patch and its neighbors
        x = ~same
        pa, pb, L = np.r_[comp[a[x]], comp[b[x]]], np.r_[comp[b[x]], comp[a[x]]], np.r_[el[x], el[x]]
        k = small[pa]
        if not k.any():
            break
        pa, pb, L = pa[k], pb[k], L[k]
        key = pa.astype(np.int64) * (comp.max() + 1) + pb
        u, inv = np.unique(key, return_inverse=True)
        tot = np.bincount(inv, L)
        pu, qu = u // (comp.max() + 1), u % (comp.max() + 1)
        o = np.lexsort((-tot, pu))
        first = np.r_[True, pu[o][1:] != pu[o][:-1]]
        src, dst = pu[o][first], qu[o][first]
        rep = np.zeros(comp.max() + 1, int)
        rep[comp] = lab
        new = rep.copy()
        order = np.argsort(area[src])
        for i in order:
            new[src[i]] = rep[dst[i]]
        lab2 = new[comp]
        if (lab2 == lab).all():
            break
        lab = lab2
    same = lab[a] == lab[b]
    return components(len(T), a[same], b[same])


def seen(parts, blockers, cell=0.02, rays=56, reach=1.1):
    """For every part (V, T): which triangles can be seen from anywhere outside. A small patch counts as seen when some ray from it
    gets a camera's distance away without hitting the statue or the ground."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    Vs, Ts, k = [], [], 0
    for V, T in list(parts) + list(blockers):
        Vs.append(V); Ts.append(T + k); k += len(V)
    tree = BVHTree.FromPolygons(np.vstack(Vs).tolist(), np.vstack(Ts).tolist(), all_triangles=True)
    i = np.arange(rays) + 0.5
    ct, ph = np.sqrt(1 - i / rays), i * np.pi * (1 + 5 ** 0.5)
    st = np.sqrt(1 - ct * ct)
    H = np.stack([np.cos(ph) * st, np.sin(ph) * st, ct], 1)
    out = []
    for V, T in parts:
        N, _ = face_normals(V, T)
        C = V[T].mean(1)
        lo = C.min(0) - 3 * cell
        g = np.floor((C - lo) / cell).astype(np.int64)
        n = g.max(0) + 4
        oc = (N[:, 0] > 0) * 1 + (N[:, 1] > 0) * 2 + (N[:, 2] > 0) * 4
        code = lambda g, o: ((g[..., 0] * n[1] + g[..., 1]) * n[2] + g[..., 2]) * 8 + o
        key = code(g, oc)
        u, first, inv = np.unique(key, return_index=True, return_inverse=True)
        ok = np.zeros(len(u), bool)
        for j, f in enumerate(first):
            z = N[f]
            if not z.any():
                continue
            x = np.cross(z, (0, 0, 1.0) if abs(z[2]) < 0.9 else (1.0, 0, 0)); x /= np.linalg.norm(x)
            D = H @ np.stack([x, np.cross(z, x), z])
            o = Vector(C[f] + z * 0.004)
            for d in D:
                if d[2] < 0 and o.z < 0.55 * -d[2]:
                    continue
                if tree.ray_cast(o, Vector(d), reach)[2] is None:
                    ok[j] = True
                    break
        good = u[ok]
        gu, ou = g[first], oc[first]
        keep = ok.copy()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for flip in (0, 1, 2, 4):
                        keep |= np.isin(code(gu + np.array([dx, dy, dz]), ou ^ flip), good)
        out.append(keep[inv])
    return out


def drop_crumbs(V, T, least=60):
    a, b, _ = neighbors(T)
    c = components(len(T), a, b)
    return clean(V, T[np.bincount(c)[c] >= least])


class Model:
    """Several parts merged into one mesh that shares one texture atlas."""

    def __init__(self):
        self.V, self.T, self.part, self.chart, self.names, self.density = [], [], [], [], [], []
        self.nv = self.nc = 0
        self.sharp = []

    def add(self, name, V, T, chart, density=1.0, sharp=None):
        """density: texel density relative to the rest, one number or one per triangle. sharp: crease angle in degrees."""
        self.V.append(V); self.T.append(T + self.nv); self.nv += len(V)
        self.part.append(np.full(len(T), len(self.names))); self.names.append(name)
        self.chart.append(chart + self.nc); self.nc += int(chart.max()) + 1
        self.density.append(np.broadcast_to(np.asarray(density, float), (len(T),)).copy())
        self.sharp.append(sharp)

    def build(self, name, size, margin_px=5, coll=None):
        V, T = np.vstack(self.V), np.vstack(self.T)
        self.part, self.chart, self.density = np.concatenate(self.part), np.concatenate(self.chart), np.concatenate(self.density)
        o = new_object(name, V, T, coll)
        me = o.data
        assert len(me.polygons) == len(T), "faces were dropped: %d of %d" % (len(T) - len(me.polygons), len(T))
        me.shade_smooth()
        self.obj, self.Vn, self.Tn = o, V, T
        self._sharp(me)
        self._unwrap(o, size, margin_px)
        return o

    def _edges(self, me):
        E = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", E)
        E = np.sort(E.reshape(-1, 2), 1)
        n = len(me.vertices)
        return E, E[:, 0].astype(np.int64) * n + E[:, 1]

    def _sharp(self, me):
        N, _ = face_normals(self.Vn, self.Tn)
        a, b, e = neighbors(self.Tn)
        ang = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", N[a], N[b]), -1, 1)))
        lim = np.array([999.0 if s is None else s for s in self.sharp])[self.part[a]]
        E, key = self._edges(me)
        want = e[:, 0].astype(np.int64) * len(me.vertices) + e[:, 1]
        bad = want[ang > lim]
        flag = np.isin(key, bad)
        at = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
        at.data.foreach_set("value", flag)

    def _unwrap(self, o, size, margin_px):
        me = o.data
        uv = me.uv_layers.new(name="UVMap")
        me.uv_layers.active = uv
        a, b, e = neighbors(self.Tn)
        E, key = self._edges(me)
        for turn in range(5):
            U = self._flatten(o, a, b, e, key)
            bad = self._folded(U)
            print("unwrap: %d patches, %d of them fold over themselves" % (self.nc, len(bad)), flush=True)
            if not len(bad) or turn == 4:
                break
            for c in bad:
                self._split(c, turn)
        me.uv_layers["UVMap"].data.foreach_set("uv", U.astype(np.float32).ravel())
        select(o)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=True, rotate_method="ANY", scale=True, margin_method="FRACTION", margin=margin_px / size, shape_method="CONCAVE")
        bpy.ops.object.mode_set(mode="OBJECT")

    def _split(self, c, turn):
        """Cut one patch: by direction first, then straight across its longest side."""
        k = np.nonzero(self.chart == c)[0]
        u, t = np.unique(self.Tn[k].ravel(), return_inverse=True)
        V, T = self.Vn[u], t.reshape(-1, 3)
        lab = None
        if turn == 0:
            lab = charts(V, T, [(0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)], smooth=8, min_area=0.004)
        if lab is None or lab.max() == 0:
            C = V[T].mean(1)
            q = C - C.mean(0)
            w = np.linalg.svd(q, full_matrices=False)[2][0]
            s = (q @ w > np.median(q @ w)).astype(int)
            a, b, _ = neighbors(T)
            m = s[a] == s[b]
            lab = components(len(T), a[m], b[m])
        self.chart[k] = np.where(lab == 0, c, self.nc + lab - 1)
        self.nc += int(lab.max())

    def _folded(self, U):
        """Patches whose flat copy covers some place twice."""
        import bake
        at = bake.Atlas(np.zeros((len(U), 3, 3)), np.zeros((len(U), 3, 3)), U, 4096, 1)
        k = at.tri[(at.hits > 1) & (at.tri >= 0)]
        n = np.bincount(self.chart[k], minlength=self.nc)
        return np.nonzero(n > 12)[0]

    def _flatten(self, o, a, b, e, key):
        me = o.data
        cutk = (e[:, 0].astype(np.int64) * len(me.vertices) + e[:, 1])[self.chart[a] != self.chart[b]]
        me.edges.foreach_set("use_seam", np.isin(key, cutk))
        select(o)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.unwrap(method="ANGLE_BASED", fill_holes=True, margin=0.0)
        bpy.ops.object.mode_set(mode="OBJECT")
        # one texel density for every patch, times its own factor
        U = np.empty(len(me.loops) * 2, np.float32); me.uv_layers["UVMap"].data.foreach_get("uv", U)
        U = U.reshape(-1, 3, 2).astype(np.float64)
        _, A = face_normals(self.Vn, self.Tn)
        d1, d2 = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]
        a2 = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2
        nc = self.nc
        Aw = np.bincount(self.chart, A * self.density ** 2, nc)
        Au = np.bincount(self.chart, a2, nc)
        self.density = (np.bincount(self.chart, A * self.density, nc) / np.maximum(np.bincount(self.chart, A, nc), 1e-12))[self.chart]
        k = np.sqrt(Aw / np.maximum(Au, 1e-12))
        cen = np.stack([np.bincount(self.chart, U[:, :, i].mean(1), nc) for i in (0, 1)], 1) / np.maximum(np.bincount(self.chart, minlength=nc), 1)[:, None]
        U = (U - cen[self.chart][:, None, :]) * k[self.chart][:, None, None]
        # spread the patches out so the packer sees separate islands
        s = np.abs(U).max() * 2.2
        g = int(np.ceil(np.sqrt(nc)))
        U += np.stack([self.chart % g, self.chart // g], 1)[:, None, :] * s
        lo = U.min((0, 1))
        return (U - lo) / (U - lo).max() * 0.998 + 0.001

    # ---- plain arrays for the baker
    def corners(self):
        """Corner positions (F,3,3), corner normals (F,3,3), UVs (F,3,2)."""
        me = self.obj.data
        U = np.empty(len(me.loops) * 2, np.float32); me.uv_layers["UVMap"].data.foreach_get("uv", U)
        N = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", N)
        L = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", L)
        P = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", P)
        return P.reshape(-1, 3)[L].reshape(-1, 3, 3), N.reshape(-1, 3, 3), U.reshape(-1, 3, 2)


def select(o):
    bpy.context.view_layer.update()
    for x in list(bpy.data.objects):
        x.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def lightmap_uv(objs, margin=0.004):
    """A second, non-overlapping UV set over all objects together, for a later lightmap."""
    bpy.context.view_layer.update()
    for x in list(bpy.data.objects):
        x.select_set(False)
    for o in objs:
        me = o.data
        src = me.uv_layers[0]
        U = np.empty(len(me.loops) * 2, np.float32); src.data.foreach_get("uv", U)
        lm = me.uv_layers.get("Lightmap") or me.uv_layers.new(name="Lightmap")
        lm.data.foreach_set("uv", U)
        me.uv_layers.active = lm
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="CARDINAL", scale=True, margin_method="FRACTION", margin=margin, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in objs:
        o.data.uv_layers.active = o.data.uv_layers[0]
        o.data.uv_layers[0].active_render = True
