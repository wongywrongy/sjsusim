"""Builder for the parts seen up close at the south entrance and the dining terrace: sweeps with real bevels, tubes, turned
parts and slabs. Every piece brings its own flat chart in meters for the unique bake, a kind (which shared sheet it wears),
a tint, how far each point lies below the edge water hangs from, and how high it stands over the ground.

Frame: the building grid (u, v, z). Pure numpy."""
import contextlib
import json
import math
import os

import numpy as np

KINDS = ("paint", "precast", "board", "panel", "trim", "metal", "rubber", "fabric", "doors", "light")
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../public/textures/detail/trim.json"), encoding="utf-8") as _f:
    TRIM = json.load(_f)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../public/textures/detail/doors.json"), encoding="utf-8") as _f:
    DOORS = json.load(_f)
CREASE = math.cos(math.radians(50))


def vec(*a):
    return np.array(a, float)


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def chamfer(pts, b, closed=True, only=None):
    """Cuts every corner of a 2D polygon by b (a number or one per corner; 0 keeps it)."""
    out, n = [], len(pts)
    for i, p in enumerate(pts):
        c = b[i] if isinstance(b, (list, tuple)) else b
        if c <= 0 or (not closed and i in (0, n - 1)) or (only is not None and i not in only):
            out.append(tuple(p))
            continue
        p, q, r = vec(*pts[i]), vec(*pts[i - 1]), vec(*pts[(i + 1) % n])
        out += [tuple(p + unit(q - p) * c), tuple(p + unit(r - p) * c)]
    return out


def rrect(w, h, b, a0=None, z0=0.0):
    """Rectangle with cut corners, centred on a unless a0 is given, from z0 up. Counter-clockwise."""
    a = -w / 2 if a0 is None else a0
    return chamfer([(a, z0), (a + w, z0), (a + w, z0 + h), (a, z0 + h)], b)


def bend(pts, r, k=5):
    """A 3D polyline with its corners rounded: r per corner or one number."""
    pts = [vec(*p) for p in pts]
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, p, c = pts[i - 1], pts[i], pts[i + 1]
        d, e = unit(a - p), unit(c - p)
        ang = math.acos(np.clip(d @ e, -1, 1))
        if math.pi - ang < 0.03:
            out.append(p)
            continue
        q = r[i - 1] if isinstance(r, (list, tuple)) else r
        t = min(q / math.tan(ang / 2), 0.49 * np.linalg.norm(a - p), 0.49 * np.linalg.norm(c - p))
        q = t * math.tan(ang / 2)
        m = p + unit(d + e) * q / math.sin(ang / 2)
        x, y = unit(p + d * t - m), unit(p + e * t - m)
        w = math.acos(np.clip(x @ y, -1, 1))
        for j in range(k + 1):
            f = j / k
            out.append(m + q * (math.sin((1 - f) * w) * x + math.sin(f * w) * y) / math.sin(w))
    return out + [pts[-1]]


def ears(poly):
    """Triangles of a simple 2D polygon, counter-clockwise."""
    idx, out = list(range(len(poly))), []
    p = [vec(*q) for q in poly]
    x = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    while len(idx) > 3:
        best = None
        for i in range(len(idx)):
            a, b, c = idx[i - 1], idx[i], idx[(i + 1) % len(idx)]
            if x(p[a], p[b], p[c]) <= 1e-12:
                continue
            if any(q not in (a, b, c) and x(p[a], p[b], p[q]) >= -1e-12 and x(p[b], p[c], p[q]) >= -1e-12 and x(p[c], p[a], p[q]) >= -1e-12 for q in idx):
                continue
            best = i
            break
        if best is None:
            best = int(np.argmax([x(p[idx[i - 1]], p[idx[i]], p[idx[(i + 1) % len(idx)]]) for i in range(len(idx))]))
        out.append((idx[best - 1], idx[best], idx[(best + 1) % len(idx)]))
        idx.pop(best)
    return out + [tuple(idx)]


class Profile:
    """A 2D outline ready to be swept: points split where it is sharp, normals that keep big faces flat and let the small
    cuts between them shade round."""

    def __init__(self, pts, closed):
        P = np.array(pts, float)
        n = len(P)
        seg = n if closed else n - 1
        d = np.array([P[(i + 1) % n] - P[i] for i in range(seg)])
        L = np.linalg.norm(d, axis=1)
        N = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(L, 1e-9)[:, None]
        T = np.concatenate([[0], np.cumsum(L)])
        self.p, self.n, self.t, self.quads = [], [], [], []
        self.convex = []                              # places along the outline where an edge can be knocked
        self.closed, self.raw, self.length = closed, P, T[-1]

        def corner(i, side):
            """Normal of outline point i as seen from the segment before (0) or after (1) it."""
            a, b = i - 1, i
            if closed:
                a %= seg
                b %= seg
            elif a < 0 or b >= seg:
                return N[min(max(b if a < 0 else a, 0), seg - 1)]
            if N[a] @ N[b] < CREASE:
                return N[(a, b)[side]]
            if L[a] > 2.2 * L[b]:
                return N[a]
            if L[b] > 2.2 * L[a]:
                return N[b]
            return unit(N[a] + N[b])
        last = None
        for s in range(seg):
            i, j = s, (s + 1) % n
            na, nb = corner(i if closed or s else 0, 1), corner(j if closed else s + 1, 0)
            if last is None or np.abs(self.n[last] - na).max() > 1e-6:
                self.p.append(P[i]); self.n.append(na); self.t.append(T[s])
                last = len(self.p) - 1
            self.p.append(P[j]); self.n.append(nb); self.t.append(T[s + 1])
            self.quads.append((last, len(self.p) - 1))
            last = len(self.p) - 1
            prev = N[s - 1] if closed or s else None
            if prev is not None and prev[0] * N[s][1] - prev[1] * N[s][0] > 0.35:
                self.convex.append(T[s])
        self.p, self.n, self.t = map(np.array, (self.p, self.n, self.t))
        # drop: meters below the top of the upright face this point belongs to; -1 on what is not upright
        self.drop = np.full(len(self.p), -1.0)
        up = np.abs(N[:, 1]) < 0.5
        tops = np.zeros(seg)
        for s in range(seg):
            if not up[s]:
                continue
            k, hi = s, max(P[s][1], P[(s + 1) % n][1])
            for step in (-1, 1):
                k = s
                for _ in range(seg):
                    k += step
                    if (not closed and not 0 <= k < seg) or not up[k % seg]:
                        break
                    hi = max(hi, P[k % seg][1], P[(k % seg + 1) % n][1])
            tops[s] = hi
        for (a, b), s in zip(self.quads, range(seg)):
            if up[s]:
                self.drop[a], self.drop[b] = tops[s] - self.p[a][1], tops[s] - self.p[b][1]

    def inset(self, e):
        """The outline moved inward by e."""
        P, n = self.raw, len(self.raw)
        out = []
        for i in range(n):
            a = unit(P[i] - P[i - 1]) if self.closed or i else unit(P[1] - P[0])
            b = unit(P[(i + 1) % n] - P[i]) if self.closed or i < n - 1 else a
            m = vec(a[1], -a[0]) + vec(b[1], -b[0])
            out.append(P[i] - m * (e / max(0.5, 1 + a @ b)))
        return np.array(out)


class Kit:
    def __init__(self):
        self.parts = {}
        self.part = "still"
        self.charts = []                              # [w, h, s edges, t edges, res]
        self.shared = None                            # (dictionary, counter, is this the one that gets baked)
        self.seed = 0
        self.ground = None
        self.res = 1.0
        self.scuff = 0.0

    def mesh(self):
        return self.parts.setdefault(self.part, dict(p=[], n=[], uv=[], st=[], ch=[], col=[], kind=[], drop=[], foot=[], scuff=[], tri=[], ras=[], count=0))

    @contextlib.contextmanager
    def on(self, part=None, ground=None, res=None, scuff=None):
        old = self.part, self.ground, self.res, self.scuff
        self.part = part or old[0]
        self.ground = ground if ground is not None else old[1]
        self.res = res or old[2]
        self.scuff = scuff if scuff is not None else old[3]
        try:
            yield
        finally:
            self.part, self.ground, self.res, self.scuff = old

    @contextlib.contextmanager
    def same(self, store, rep):
        """Pieces made inside use the same charts every time: `store` is one dict per kind of thing, `rep` the one baked."""
        self.shared = [store, 0, rep]
        try:
            yield
        finally:
            self.shared = None

    def chart(self, w, h, se=(), te=()):
        if self.part == "shade":
            return 0
        if self.shared:
            k = self.shared[1]
            self.shared[1] += 1
            if k in self.shared[0]:
                return self.shared[0][k]
            self.shared[0][k] = len(self.charts)
        self.charts.append((max(w, .004), max(h, .004), tuple(se), tuple(te), self.res))
        return len(self.charts) - 1

    def put(self, p, n, uv, st, ch, col, kind, tris, drop=None):
        m = self.mesh()
        p, n = np.asarray(p, float).reshape(-1, 3), unit(np.asarray(n, float).reshape(-1, 3))
        k = len(p)
        tris = np.asarray(tris, int).reshape(-1, 3)
        # wind every triangle toward its normals
        g = np.cross(p[tris[:, 1]] - p[tris[:, 0]], p[tris[:, 2]] - p[tris[:, 0]])
        area = np.linalg.norm(g, axis=1)
        flip = (g * n[tris].sum(1)).sum(1) < 0
        tris = np.where(flip[:, None], tris[:, ::-1], tris)[area > 1e-10]
        m["p"].append(p); m["n"].append(n)
        m["uv"].append(np.asarray(uv, float).reshape(-1, 2)); m["st"].append(np.asarray(st, float).reshape(-1, 2))
        m["ch"].append(np.full(k, ch)); m["col"].append(np.tile(np.asarray(col, float), (k, 1))); m["kind"].append(np.full(k, KINDS.index(kind)))
        m["drop"].append(np.full(k, -1.0) if drop is None else np.asarray(drop, float).ravel())
        g = self.ground
        m["foot"].append(np.full(k, 9.0) if g is None else p[:, 2] - (np.array([g(*q[:2]) for q in p]) if callable(g) else g))
        m["scuff"].append(np.full(k, self.scuff))
        m["tri"].append(tris + m["count"]); m["ras"].append(np.full(len(tris), not self.shared or self.shared[2]))
        m["count"] += k

    def grid(self, p, n, uv, st, ch, col, kind, quads=None, drop=None):
        """A sheet of rows x columns points. quads: pairs of neighboring columns that are joined (default: all)."""
        r, c = p.shape[:2]
        quads = quads if quads is not None else [(i, i + 1) for i in range(c - 1)]
        t = []
        for i in range(r - 1):
            for a, b in quads:
                a0, b0, a1, b1 = i * c + a, i * c + b, (i + 1) * c + a, (i + 1) * c + b
                t += [(a0, b0, b1), (a0, b1, a1)]
        self.put(p, n, uv, st, ch, col, kind, t, drop)

    def look(self, uvmode, s, t, total):
        """UV of the shared sheet at s meters along and t meters across a piece."""
        self.seed += 1
        if callable(uvmode):
            return uvmode(s, t)
        if uvmode is None:
            return np.stack([s * 0, t * 0], -1)
        if isinstance(uvmode, (int, float)):
            f = (self.seed * 0.6180339887) % 1, (self.seed * 0.7548776662) % 1
            return np.stack([s / uvmode + f[0], t / uvmode + f[1]], -1)
        name, _ = uvmode                              # a strip of the trim sheet: repeats along s, spans the whole outline
        _, v0, _, v1 = TRIM["rects"][name]["uv"]
        return np.stack([s / TRIM["meters"][0] + (self.seed * 0.618034) % 1, v0 + (v1 - v0) * t / total], -1)

    def sweep(self, path, prof, kind, col, uv=None, closed=False, ring=False, up=(0, 0, 1), caps=True, bevel=0.0, turn=0.5):
        """`prof` (a to the right of travel, b along `up`) along a polyline. ring: the path ends where it began.
        caps: True, or (start, end). bevel: the ends are cut like the edges. turn: corners sharper than this (cosine) stay sharp."""
        path = [vec(*q) for q in path]
        up = unit(vec(*up))
        pr = prof if isinstance(prof, Profile) else Profile(prof, closed)
        n = len(path)
        segs = n if ring else n - 1
        d = [unit(path[(i + 1) % n] - path[i]) for i in range(segs)]
        flat = [unit(q - up * (q @ up)) for q in d]
        side = [np.cross(q, up) for q in flat]
        mit, sharp = [], []
        for i in range(n + (1 if ring else 0)):
            k = i % n
            if not ring and k in (0, n - 1):
                mit.append(side[0 if k == 0 else -1]); sharp.append(False)
                continue
            a, b = side[k - 1], side[k % segs]
            mit.append((a + b) / max(0.25, 1 + a @ b)); sharp.append(a @ b < turn)
        caps = (caps, caps) if isinstance(caps, bool) else caps
        if ring:
            caps = (False, False)
        runs, now = [], [0]
        for i in range(1, segs + 1):
            now.append(i)
            if i == segs or sharp[i]:
                runs.append(now)
                now = [i]
        for run in runs:
            s = np.concatenate([[0], np.cumsum([np.linalg.norm(path[j % n] - path[i % n]) for i, j in zip(run[:-1], run[1:])])])
            rows = [(path[i % n], mit[i], None, s[k]) for k, i in enumerate(run)]
            first, last = caps[0] and run[0] == 0, caps[1] and run[-1] == segs
            e = min(bevel, s[-1] * 0.3)
            if first and e:
                rows[0] = (path[run[0]] + d[0] * e, mit[run[0]], None, e)
                rows.insert(0, (path[run[0]], mit[run[0]], -d[0], 0.0))
            if last and e:
                rows[-1] = (path[run[-1]] - d[-1] * e, mit[run[-1]], None, s[-1] - e)
                rows.append((path[run[-1]], mit[run[-1]], d[-1], s[-1]))
            c = len(pr.p)
            P, N, S = np.zeros((len(rows), c, 3)), np.zeros((len(rows), c, 3)), np.zeros((len(rows), c))
            small = None
            if e:
                q = pr.inset(e)
                small = q[[int(np.argmin(np.abs(pr.raw - x).sum(1))) for x in pr.p]]
            for k, (o, m, end, at) in enumerate(rows):
                sh = np.zeros(3)
                for i in run[:-1]:
                    sh = sh + side[i % segs]
                sm = unit(m) if len(run) > 2 else unit(sh)
                pts = pr.p if end is None else small
                P[k] = o + pts[:, :1] * m + pts[:, 1:] * up
                N[k] = np.tile(end, (c, 1)) if end is not None else pr.n[:, :1] * sm + pr.n[:, 1:] * up
                S[k] = at
            T = np.tile(pr.t, (len(rows), 1))
            edges = ([e / 2] if first else []) + ([s[-1] - e / 2] if last else [])
            if sharp[run[0] % (n + 1)] or ring:
                edges += [0.0, s[-1]]
            ch = self.chart(s[-1], pr.length, edges, pr.convex)
            upright = abs(up[2]) > 0.7
            drop = np.tile(pr.drop, (len(rows), 1)) if upright else None
            self.grid(P, N, self.look(uv, S, T, pr.length), np.stack([S, T], -1), ch, col, kind, pr.quads, drop)
            for on, row, end in ((first, 0, -d[0]), (last, -1, d[-1])):
                if not on:
                    continue
                o, m = rows[row][0], rows[row][1]
                q = pr.inset(e) if e else pr.raw
                lo, sp = q.min(0), np.ptp(q, 0)
                st = q - lo
                ch = self.chart(sp[0], sp[1], (0, sp[0]), (sp[1],))
                self.put(o + q[:, :1] * m + q[:, 1:] * up, np.tile(end, (len(q), 1)), self.look(uv if isinstance(uv, (int, float)) else None, st[:, 0], st[:, 1], 1), st, ch, col, kind, ears(q),
                         (q[:, 1].max() - q[:, 1]) if upright and abs(end[2]) < 0.5 else None)

    def bar(self, a, b, w, h, kind, col, cut=0.004, up=(0, 0, 1), uv=None, caps=True):
        """Rectangular bar from a to b, w across and h along `up`, centred on the line."""
        self.sweep([a, b], rrect(w, h, cut, z0=-h / 2), kind, col, uv, closed=True, up=up, caps=caps, bevel=cut)

    def tube(self, pts, r, kind, col, n=10, uv=None, caps=(True, True), dome=0.35):
        pts = [vec(*q) for q in pts]
        t = [unit(b - a) for a, b in zip(pts[:-1], pts[1:])]
        tan = [t[0]] + [unit(a + b) for a, b in zip(t[:-1], t[1:])] + [t[-1]]
        x = np.cross(tan[0], [0, 0, 1.0] if abs(tan[0][2]) < 0.9 else [1.0, 0, 0])
        x = unit(x)
        s = np.concatenate([[0], np.cumsum([np.linalg.norm(b - a) for a, b in zip(pts[:-1], pts[1:])])])
        rings = []                                    # centre, axis, x, radius, along, lean of the normal
        for i, p in enumerate(pts):
            x = unit(x - tan[i] * (x @ tan[i]))
            k = 1.0
            rings.append((p, tan[i], x, r * k, s[i], 0.0))
        c = r * dome
        if caps[0]:
            p, a, q, rr, at, _ = rings[0]
            rings[0] = (p + a * c, a, q, rr, at + c, 0.0)
            rings = [(p, a, q, 0.0, at, -1.0), (p, a, q, rr * .8, at + .001, -.7)] + rings
        if caps[1]:
            p, a, q, rr, at, _ = rings[-1]
            rings[-1] = (p - a * c, a, q, rr, at - c, 0.0)
            rings += [(p, a, q, rr * .8, at - .001, .7), (p, a, q, 0.0, at, 1.0)]
        g = np.linspace(0, 2 * math.pi, n + 1)
        P, N, S, T = [], [], [], []
        for p, a, q, rr, at, lean in rings:
            y = np.cross(a, q)
            o = np.cos(g)[:, None] * q + np.sin(g)[:, None] * y
            P.append(p + o * rr); N.append(unit(o * math.sqrt(1 - lean * lean) + a * lean)); S.append(np.full(n + 1, at)); T.append(g * r)
        S, T = np.array(S), np.array(T)
        ch = self.chart(s[-1], 2 * math.pi * r)
        self.grid(np.array(P), np.array(N), self.look(uv, S, T, 2 * math.pi * r), np.stack([S, T], -1), ch, col, kind)

    def lathe(self, at, prof, kind, col, n=16, axis=(0, 0, 1), uv=None):
        """Outline (radius, along the axis), outside on the right of travel, turned about an axis through `at`."""
        pr = Profile(prof, False)
        a = unit(vec(*axis))
        x = unit(np.cross(a, [0, 0, 1.0] if abs(a[2]) < 0.9 else [1.0, 0, 0]))
        y = np.cross(a, x)
        g = np.linspace(0, 2 * math.pi, n + 1)
        o = np.cos(g)[:, None] * x + np.sin(g)[:, None] * y
        R = max(p[0] for p in prof)
        P = vec(*at) + o[:, None] * pr.p[None, :, :1] + a * pr.p[None, :, 1:]
        N = o[:, None] * pr.n[None, :, :1] + a * pr.n[None, :, 1:]
        S, T = np.tile((g * R)[:, None], (1, len(pr.p))), np.tile(pr.t, (n + 1, 1))
        ch = self.chart(2 * math.pi * R, pr.length, (), pr.convex)
        self.grid(P, N, self.look(uv, S, T, pr.length), np.stack([S, T], -1), ch, col, kind, pr.quads)

    def slab(self, quad, n, h, b, kind, col, uv=None, rect=None):
        """A thin plate with cut edges: the four corners of its outer face (any convex ring), its normal, thickness."""
        q, n = np.array(quad, float), unit(vec(*n))
        mid = q.mean(0)
        k = len(q)
        x = unit(q[1] - q[0])
        y = np.cross(n, x)
        if (np.cross(q[1] - q[0], q[2] - q[1]) @ n) < 0:
            q = q[::-1]
            x = unit(q[1] - q[0]); y = np.cross(n, x)
        inner = []
        for i in range(k):
            a, c = unit(q[i] - q[i - 1]), unit(q[(i + 1) % k] - q[i])
            inn = np.cross(n, a) + np.cross(n, c)
            inner.append(q[i] + inn * b / max(0.5, 1 + a @ c))
        inner = np.array(inner)
        outer = q - n * b
        low = q - n * h
        lo = np.array([(q @ x).min(), (q @ y).min()])
        st = lambda p: np.stack([p @ x, p @ y], 1) - lo
        w, d = np.ptp(q @ x), np.ptp(q @ y)
        ch = self.chart(w, d, (0, w), (0, d))
        P = np.concatenate([inner, outer])
        s2 = st(P)
        tri = [(0, i, i + 1) for i in range(1, k - 1)]
        for i in range(k):
            j = (i + 1) % k
            tri += [(i, k + i, k + j), (i, k + j, j)]
        N = np.concatenate([np.tile(n, (k, 1)), unit(outer - mid - n * ((outer - mid) @ n)[:, None] + 0.6 * np.linalg.norm(outer - mid, axis=1)[:, None] * n)])
        if rect:
            u0, v0, u1, v1 = rect
            tx = np.stack([u0 + (u1 - u0) * s2[:, 0] / w, v0 + (v1 - v0) * s2[:, 1] / d], 1)
        else:
            tx = self.look(uv, s2[:, 0], s2[:, 1], 1)
        self.put(P, N, tx, s2, ch, col, kind, tri)
        if h > b * 1.5:
            for i in range(k):
                j = (i + 1) % k
                o = np.cross(unit(q[j] - q[i]), n)
                L = np.linalg.norm(q[j] - q[i])
                ch = self.chart(L, h - b)
                self.put([outer[i], outer[j], low[j], low[i]], np.tile(o, (4, 1)), self.look(None, np.zeros(4), np.zeros(4), 1), [(0, 0), (L, 0), (L, h - b), (0, h - b)], ch, col, kind, [(0, 1, 2), (0, 2, 3)])

    def done(self):
        out = {}
        for name, m in self.parts.items():
            out[name] = {k: np.concatenate(v) for k, v in m.items() if k != "count"}
        return out
