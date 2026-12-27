"""A hood that opens: the lid with its inner side, the opening with a tray in body color, the engine (engine.py) fitted into
it, the prop, and the flat version of all that for the lighter levels. Used by both builders (parts.py, coupe_parts.py)."""
import numpy as np

import engine
import kit
from mesh import TOP, Part, grid, tube
from pieces import faces

ANGLE = {"front": 0.95, "middle": -0.90}
# added to the panel number, see src/cars/model.ts: what turns with the hood, what is only there while it is open
HOOD, OPEN_ONLY = 64, 128


def facing(p, way):
    A, B, C = (p.P[p.F[:, j]] for j in range(3))
    if (np.cross(B - A, C - A) @ np.asarray(way, float)).sum() < 0:
        p.F, p.N = p.F[:, ::-1], -p.N
    return p


class Hood:
    """`mine`: which faces of the dense mesh are the lid. inner: how far from the middle the wheel housings begin."""

    def __init__(self, d, mine, on, inner, kind, tag, low=0.30):
        self.d, self.mine, self.on, self.inner, self.kind, self.tag, self.low = d, mine, on, inner, kind, tag, low
        P = d.P[np.unique(d.F[mine])]
        self.u0, self.u1 = P[:, 0].min(), P[:, 0].max()
        u = np.linspace(self.u0, self.u1, 41)
        w = np.array([P[abs(P[:, 0] - a) < 0.03, 1].max() for a in u])
        y = np.linspace(0, P[:, 1].max(), 31)
        near = [P[abs(P[:, 1] - b) < 0.03, 0] for b in y]
        self.side = lambda a: np.interp(a, u, w)
        self.first = lambda b: np.interp(b, y, [q.min() for q in near])
        self.last = lambda b: np.interp(b, y, [q.max() for q in near])
        # hinged where it ends at the windshield; a cover over an engine in the middle at its front
        self.hinge_u = self.u1 - 0.015 if kind == "front" else self.u0 + 0.015
        self.hinge = np.array([self.hinge_u, 0.0, self.top([(self.hinge_u, min(0.30, 0.8 * self.side(self.hinge_u)))])[0] - 0.045])
        self.angle = ANGLE[kind]

    def top(self, uy):
        """Height of the shut lid there; a point beside the car takes the height of the next one on it."""
        q = np.array(uy, float)
        z = self.on(TOP, q)[:, 2]
        mid = np.array([0.5 * (self.u0 + self.u1), 0.0])
        for _ in range(12):
            m = np.isnan(z)
            if not m.any():
                break
            q[m] += 0.03 * (mid - q[m])
            z[m] = self.on(TOP, q[m])[:, 2]
        return z

    def facts(self):
        """What the game has to know, in its own words: height and place of the hinge from the ground and the car's front."""
        h = self.turned(np.array([[self.u0 if self.kind == "front" else self.u1, 0, self.top([(self.u0 + 0.05 if self.kind == "front" else self.u1 - 0.05, 0.0)])[0]]]))[0][2]
        return {"hinge": [round(float(self.hinge[0]), 4), round(float(self.hinge[2]), 4)], "angle": self.angle, "edge": round(float(h), 3)}

    def turned(self, P):
        """Points of the lid as they stand when it is open."""
        f, h = self.hinge[0] - P[:, 0], P[:, 2] - self.hinge[2]
        c, s = np.cos(self.angle), np.sin(self.angle)
        return np.stack([self.hinge[0] - (c * f - s * h), P[:, 1], self.hinge[2] + c * h + s * f], -1)

    # ------------------------------------------------------------ up close
    def under(self):
        """The inner side of the lid: painted along its edge, a pad in the middle. Half of it."""
        d = self.d
        F = d.F[self.mine]
        use, inv = np.unique(F, return_inverse=True)
        P = d.P[use] - d.N[use] * 0.022
        c = d.P[F].mean(1)
        rim = np.minimum(np.minimum(self.side(c[:, 0]) - c[:, 1], c[:, 0] - self.first(c[:, 1])), self.last(c[:, 1]) - c[:, 0])
        ribs = (np.abs(c[:, 1] - 0.30 * self.side(c[:, 0]) - 0.02) < 0.018) & (rim > 0.05)
        p = Part(P, None, inv.reshape(-1, 3)[:, ::-1], "paint").set(tag=self.tag)
        pad = (rim > 0.085) & ~ribs
        q = faces(p, pad)
        q.slot[:] = "plastic"
        q.P = q.P + q.N * 0.006
        return faces(p, ~pad) + q

    def tray(self):
        """The opening: a painted gutter round it, the inner fenders, black walls and floor. Half of it."""
        s, t = np.linspace(0, 1, 7), np.linspace(0, 1, 11)

        def ring(i, z=None, sink=0.0, narrow=False):
            u = np.linspace(self.u0 + 0.02, self.u1 - 0.02, 11)
            w = self.side(u) - i
            if narrow:
                w = np.minimum(w, self.inner - 0.015)
            b = s * w[0]
            front = np.stack([self.first(b) + i, b], -1)
            side = np.stack([u * 0 + self.u0 + i + 0.02 + t * (self.u1 - self.u0 - 2 * i - 0.04), w], -1)
            b = s[::-1] * w[-1]
            back = np.stack([self.last(b) - i, b], -1)
            q = np.concatenate([front, side, back])
            return np.stack([q[:, 0], q[:, 1], self.top(q) - sink if z is None else np.full(len(q), z)], -1)
        a, b, c, e, f = ring(0.004, sink=0.014), ring(0.036, sink=0.020), ring(0.042, sink=0.075), ring(0.042, sink=0.095, narrow=True), ring(0.042, self.low, narrow=True)
        mid = np.array([0.5 * (self.u0 + self.u1), 0, 0.5])
        out = Part()
        for x, y, slot in ((a, b, "paint"), (b, c, "paint"), (c, e, "paint"), (e, f, "trim")):
            g = grid(np.stack([x, y]), slot)
            A, B, C = (g.P[g.F[:, j]] for j in range(3))
            bad = (np.cross(B - A, C - A) * (mid + [0, 0, 0.6 if slot == "paint" else 0.0] - (A + B + C) / 3)).sum(1) < 0
            g.F[bad] = g.F[bad][:, ::-1]
            g.N = Part(g.P, None, g.F).N
            out = out + g
        n = len(f)
        return out + facing(Part(np.concatenate([f, [[mid[0], 0, self.low]]]), None, np.stack([np.arange(n - 1), np.arange(1, n), np.full(n - 1, n)], -1), "under"), (0, 0, 1))

    def fit(self, P):
        """From the axes of engine.py into this car."""
        l, x, h = P[:, 0] / engine.LONG, P[:, 1] / (engine.WIDE / 2), P[:, 2] / engine.HIGH
        a, b = self.u0 + 0.05, self.u1 - 0.06
        u, y = (a + l * (b - a), x * (self.inner - 0.01)) if self.kind == "front" else (b - l * (b - a), -x * (self.inner - 0.01))
        ay = np.minimum(abs(y), self.side(u) - 0.02)
        over = self.top(np.stack([np.clip(u, self.first(ay) + 0.01, self.last(ay) - 0.01), ay], -1)) - 0.055
        return np.stack([u, y, self.low + h * (over - self.low)], -1)

    def engine(self):
        return engine.coarse(self.kind).moved(fn=self.fit)

    def prop(self):
        """A thin rod that holds the lid up."""
        way = 1 if self.kind == "front" else -1
        u = self.hinge[0] - way * 0.62 * (self.u1 - self.u0)
        y = 0.80 * self.side(u)
        top_ = self.turned(np.array([[u, y, self.top([(u, y)])[0] - 0.03]]))[0]
        u = (self.u0 + 0.10) if way > 0 else self.u1 - 0.10
        foot = np.array([u, 0.86 * self.side(u), 0.0])
        foot[2] = self.top([foot[:2]])[0] - 0.05
        return tube([foot, top_], 0.006, "chrome", 5).set(tag=OPEN_ONLY)

    def nodes(self, lid, extra=None):
        """`lid`: the outer panel with its rolled edges, half of it; extra: what is mounted on it, the whole."""
        at = self.hinge
        under = kit.layered(self.under())
        under.light = np.full(len(under.P), 0.6)                        # as it is once open
        solid = [(kit.layered(lid), -430), (under, -130)]
        if extra is not None and len(extra.F):
            solid.append((kit.layered(extra), 120))
        e = self.engine()
        return {"hood": dict(solid=solid, at=at), "bay": dict(solid=[(kit.layered(self.tray()), -170), (e, len(e.F)), (self.prop(), 20)])}

    # ------------------------------------------------------------ from a few meters on
    def flat(self, level):
        """Half of the lid with its inner side, and the engine as a picture over the shut one. Nobody sees them until it opens."""
        lift = (0.012, 0.034)[level - 1]
        even = np.linspace(0, 1, 6), np.linspace(0, 1, 4)
        rows = {"lid": (even, (np.linspace(0, 1, 4), np.linspace(0, 1, 3))), "pad": ((even[0][[0, 2, 5]], even[1][[0, 1, 3]]), ((0, 1), (0, 1))),
                "hole": (((0, 0.10, 0.36, 0.64, 0.90, 1), (0, 0.45, 0.86, 1)), ((0, 0.13, 0.5, 0.87, 1), (0, 0.45, 0.82, 1)))}

        def sheet(kind, i, up, slot):
            S, T = (np.asarray(q, float) for q in rows[kind][level - 1])
            u, P = self.u0 + i + S * (self.u1 - self.u0 - 2 * i), []
            for a in u:
                b = T * (self.side(a) - i)
                q = np.stack([np.clip(a, self.first(b) + i, self.last(b) - i), b], -1)
                P.append(np.stack([q[:, 0], q[:, 1], self.top(q) + up], -1))
            return facing(grid(np.array(P), slot, uv=np.stack(np.meshgrid(S, T, indexing="ij"), -1)), (0, 0, 1))
        lid = sheet("lid", 0.004, lift + 0.014, "paint").set(tag=self.tag + HOOD + OPEN_ONLY)
        back = sheet("lid", 0.006, lift + 0.009, "paint").flipped().set(tag=self.tag + HOOD + OPEN_ONLY)
        for p in (lid, back):
            p.uv[:] = 0
            p.layer[:] = 1
        pad = sheet("pad", 0.075, lift + 0.002, "decal").flipped().set(tag=HOOD + OPEN_ONLY)
        pad.uv = np.stack([0.375 + 0.12 * pad.uv[:, 1], 0.57 + 0.17 * pad.uv[:, 0]], -1)          # the page of signs holds a pad with two ribs
        pad.layer[:] = kit.LAYERS.index("signs")
        hole = sheet("hole", 0.022, lift, "decal").set(tag=OPEN_ONLY)
        # how light it is: measured shut they would all be black. The engine lies in a hole, so it goes dark toward the rim
        rim = (np.minimum(hole.uv[:, 0], 1 - hole.uv[:, 0]) < 0.01) | (hole.uv[:, 1] > 0.99)
        lid.light, back.light, pad.light, hole.light = np.ones(len(lid.P)), np.full(len(back.P), 0.55), np.full(len(pad.P), 0.6), np.where(rim, 0.02, np.where((hole.uv[:, 0] < 0.2) | (hole.uv[:, 0] > 0.8) | (hole.uv[:, 1] > 0.7), 0.17, 0.42))
        return [lid, back, pad], hole

    def hole_uv(self, p):
        """Both halves show their own side of the picture, so the hole is laid out whole."""
        a, b = self.u0 + 0.05, self.u1 - 0.06
        l = np.clip((p.P[:, 0] - a) / (b - a), 0.02, 0.98) if self.kind == "front" else np.clip((b - p.P[:, 0]) / (b - a), 0.02, 0.98)
        x = p.P[:, 1] / (self.inner + 0.10) * (1 if self.kind == "front" else -1)
        p.uv = engine.uv(np.stack([l * engine.LONG, x * engine.WIDE / 2, np.full(len(l), 0.8 * engine.HIGH)], -1), self.kind)
        p.layer[:] = kit.LAYERS.index("engine")
        return p

    def far_small(self, level):
        """[(Part, triangles, half?)] for a lighter level."""
        if level > 2:
            return []
        lid, hole = self.flat(level)
        whole = self.hole_uv(hole.both())
        whole.light = np.tile(hole.light, 2)
        return [(p, len(p.F), True) for p in lid] + [(whole, len(whole.F), False)]


def found(d, kind):
    """The faces of the lid, and the dark patches that lie on it."""
    if kind == "front":
        return d.label == "hood"
    c = d.P[d.F].mean(1)
    lid = d.label == "trunk"
    v = d.P[np.unique(d.F[lid])]
    return lid | ((d.label == "black") & (c[:, 2] > 0.84) & (c[:, 0] > v[:, 0].min()) & (c[:, 0] < v[:, 0].max()))

