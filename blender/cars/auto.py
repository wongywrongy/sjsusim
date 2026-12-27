"""Any car from numbers: its surface, built round the approved side outline in spec.py. designs.py holds what makes each
type itself. The outline is cut into a lower body and a cabin; each becomes a smooth distance on a fine grid, is drawn
across the car with a sweep and a crown, and meets the sides in fillets. The coupe (coupe.py) has its own surface.
Same axes as surface.py: u back from the front bumper, y to the side, z up."""
import numpy as np

from curves import Body, beziers, points
from spec import CARS
from surface import Line, Skin, both, bump, either, less, ramp, smooth

HALF = 0.70                       # sweeps and crowns are given at this distance from the middle


class Profile:
    """Signed distance to a closed outline in the side view, smooth: kept on a grid, read with cubic splines."""

    def __init__(self, pts, step=0.008, calm=1.0):
        p = np.asarray(pts, float)
        p = p[np.concatenate([[True], np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-5])]
        lo, hi = p.min(0) - 0.40, p.max(0) + 0.40
        n = np.ceil((hi - lo) / step).astype(int) + 1
        self.lo, self.step, self.n = lo, step, n
        U, Z = np.meshgrid(lo[0] + step * np.arange(n[0]), lo[1] + step * np.arange(n[1]), indexing="ij")
        q = np.stack([U.ravel(), Z.ravel()], -1)
        a, b = p, np.roll(p, -1, 0)
        d = b - a
        dd = np.maximum((d * d).sum(-1), 1e-12)
        best, odd = np.full(len(q), 1e9), np.zeros(len(q), bool)
        for i in range(0, len(q), 6000):
            r = q[i:i + 6000, None] - a
            t = np.clip((r * d).sum(-1) / dd, 0, 1)
            best[i:i + 6000] = ((r - t[..., None] * d) ** 2).sum(-1).min(1)
            up = (a[:, 1] > q[i:i + 6000, None, 1]) != (b[:, 1] > q[i:i + 6000, None, 1])
            with np.errstate(divide="ignore", invalid="ignore"):
                x = d[:, 0] * (q[i:i + 6000, None, 1] - a[:, 1]) / d[:, 1] + a[:, 0]
            odd[i:i + 6000] = (up & (q[i:i + 6000, None, 0] < x)).sum(1) % 2 == 1
        v = np.where(odd, -1, 1) * np.sqrt(best)
        v = v.reshape(n)
        m = int(np.ceil(3 * calm))
        k = np.exp(-0.5 * (np.arange(-m, m + 1) / calm) ** 2)
        k /= k.sum()
        for ax in (0, 1):
            w = np.pad(v, [(m, m) if j == ax else (0, 0) for j in (0, 1)], mode="edge")
            v = sum(k[j] * np.take(w, np.arange(n[ax]) + j, ax) for j in range(2 * m + 1))
        self.v = v.ravel()

    def __call__(self, u, z):
        u, z = np.broadcast_arrays(u, z)
        x, y = (u - self.lo[0]) / self.step, (z - self.lo[1]) / self.step
        cx, cy = np.clip(x, 1, self.n[0] - 3 - 1e-6), np.clip(y, 1, self.n[1] - 3 - 1e-6)
        i, j = cx.astype(int), cy.astype(int)
        f, g = cx - i, cy - j

        def w(t):
            s = 1 - t
            return s * s * s / 6, (3 * t * t * t - 6 * t * t + 4) / 6, (3 * s * s * s - 6 * s * s + 4) / 6, t * t * t / 6
        a, b = w(f), w(g)
        at = (i - 1) * self.n[1] + (j - 1)
        out = 0
        for p in range(4):
            row = at + p * self.n[1]
            out = out + a[p] * (b[0] * self.v[row] + b[1] * self.v[row + 1] + b[2] * self.v[row + 2] + b[3] * self.v[row + 3])
        return out + self.step * np.hypot(x - cx, y - cy)


DEFAULT = dict(
    cowl=4, foot=7,                                                     # which nodes of the outline: foot of the windshield, foot of the rear glass
    nose=(0.06, 0.16), tail=(0.03, 0.13), nose_run=1.1, tail_run=0.9,   # how far the ends sweep back beside the middle, m at 0.7 and at the corner
    crown=(0.030, 0.030), r_top=(0.040, 0.045, 0.040), r_nose=0.075, r_tail=0.060, r_sill=0.040,
    glass=(0.20, 0.14), roof_crown=0.030, r_roof=0.085, r_pillar=0.060, r_join=(0.012, 0.030), belt_drop=0.012,
    crease=None, under=0.018, reach=0.075, lean_up=0.22, bend=0.8, sharp=0.006, sill_out=0.012,
    fender=((0.030, 0.36), (0.032, 0.40)), lip=0.005, shelf=0.045, lean=None, curve=0.25, calm_top=0.85, door_run=(0.22, 1.05, 1.15, 0.22), front_in=0.045, back_in=0.09,
    ledge=None, chin=None, middle=None, hood_line=None, plan_soft=0.10, tuck=None, clad=0.0,
)


class Shape:
    def __init__(self, key, **design):
        self.spec = next(c for c in CARS if c["key"] == key)
        d = self.d = {**DEFAULT, **design}
        B = self.B = Body(self.spec)
        self.key, self.L, self.W, self.H = key, B.L, B.W, B.H
        self.A, self.radii = B.axles, (B.tires[0] / 2, B.tires[1] / 2)
        self.R, self.A0, self.A1 = self.radii[0], *B.axles
        self.square = self.spec.get("arch") == "square"
        self.gap = d.get("arch_gap", min(self.spec.get("arch_gap", 0.035), 0.050))
        tw = self.spec["dims"]["tire_width"]
        self.tw = tw if isinstance(tw, tuple) else (tw, tw)
        N = self.N = [tuple(n) for n in B.upper_nodes]
        for at, node in d.get("insert", []):                               # a point on a straight stretch, where glass ends and body begins
            N.insert(at, tuple(node))
        i, j = d["cowl"], d["foot"]
        self.cowl, self.header, self.roof_end, self.foot = (np.array(N[k][:2]) for k in (i, i + 1, j - 1, j))
        self.belt_line = Line([tuple(p) for p in B.belt_pts[::3]], 0.03)
        # ---- the lower body: outline up to the cowl, the belt under the glass, outline from the foot of the rear glass on
        front, back = points(beziers([*N[:i], (*N[i][:2], 0, 0)])), points(beziers([(*N[j][:2], 0, N[j][3]), *N[j + 1:]]))
        a, b = self.cowl[0] + 0.16, self.foot[0] - d.get("belt_end", 0.16)
        under = B.under_pts                                                 # it starts at the tail and ends at the nose, half way up: the rest is not drawn twice
        front, back = front[np.argmin(((front - under[-1]) ** 2).sum(1)) + 1:], back[:np.argmin(((back - under[0]) ** 2).sum(1))]
        u = np.linspace(a, b, 60)
        self.body_line = np.concatenate([front, np.stack([u, self.belt_line(u) - d["belt_drop"]], -1), back, under])
        self.low = Profile(self.body_line, calm=d.get("calm", 1.0))
        # ---- a scoop or a lower hood: another outline in the middle than beside it, blended over y
        self.low2 = None
        if d["middle"]:
            f2 = points(beziers([*(d["middle"].get("inner") or d["middle"]["outer"]), (*N[i][:2], 0, 0)]))
            f2 = f2[np.argmin(((f2 - under[-1]) ** 2).sum(1)) + 1:]
            self.low2 = Profile(np.concatenate([f2, self.body_line[len(front):]]), calm=d.get("calm", 1.0))
        # ---- the cabin: windshield, roof, rear glass, both ends drawn on down into the body
        c = points(beziers([(*N[i][:2], 0, N[i][3]), *N[i + 1:j], (*N[j][:2], 0, 0)]), 40)
        self.cabin_line = c
        s0, s1 = c[0] - c[4], c[-1] - c[-5]
        deep = min(self.cowl[1], self.foot[1]) - 0.30
        k0, k1 = (c[0, 1] - deep) / max(-s0[1], 1e-6), (c[-1, 1] - deep) / max(-s1[1], 1e-6)
        k0, k1 = min(k0, 0.9 / abs(s0[0])), min(k1, 0.9 / max(abs(s1[0]), 1e-6), max(self.L - 0.12 - c[-1, 0], 0.03) / max(abs(s1[0]), 1e-6))     # not out through the tail
        self.high = Profile(np.concatenate([[c[0] + s0 * k0], c, [c[-1] + s1 * k1]]), calm=d.get("calm", 1.0))
        # ---- sides
        s = self.spec["section"]
        self.sec = s
        self.tuck = s["tuck"] if d["tuck"] is None else d["tuck"]
        self.lean = s["lean"] if d["lean"] is None else d["lean"]
        self.plan = Line([tuple(p) for p in B.plan_pts[::4]], d["plan_soft"])
        self.crease = Line(d["crease"] or [(0, s["zw"]), (self.L, s["zw"])], 0.13)
        self.offset = 0.0
        q = np.meshgrid(np.linspace(0.3, self.L - 0.3, 160), np.linspace(0.25, self.belt_line(self.L / 2), 60), indexing="ij")
        self.offset = self.W / 2 - float(self.side(*q).max())
        u = np.linspace(self.cowl[0] - 0.25, self.foot[0] + 0.10, 26)
        base = self.side(u, self.belt_line(u)) - d["shelf"] - d["front_in"] * (1 - smooth(self.cowl[0] - 0.2, self.cowl[0] + 0.75, u)) - d["back_in"] * smooth(self.header[0] + 0.5, self.foot[0] + 0.15, u)
        self.wall_line = Line(list(zip(u, base)), 0.12)
        self.SKIN = Skin(self.field, self.L, d.get("spine") or (self.A0 - 0.06, self.R + 0.12, self.L - self.A1 - 0.06, self.R + 0.18))

    # ------------------------------------------------------------ sides
    def away(self, u, z, x, r, k=0):
        """Distance from a wheel's middle, less the radius of its opening; square openings have a square distance."""
        a, b = np.abs(u - x), z - r
        if not self.square:
            return np.hypot(a, b) - (r + self.gap)
        o = r + self.gap
        return (((a / (o + 0.02)) ** 4 + (np.maximum(b, 0) / o) ** 4) ** 0.25 - 1) * o

    def side(self, u, z):
        """Half width of the body, before its ends, top and floor cut into it."""
        d, s = self.d, self.sec
        c = self.crease(u)
        v = z - c
        w = self.plan(u) + self.offset
        j = d["door_run"]
        door = smooth(self.A0 + j[0], self.A0 + j[1], u) * (1 - smooth(self.A1 - j[2], self.A1 - j[3], u))
        t = np.maximum(-v, 0)
        low = w - d["under"] * door * (1 - np.exp(-t / d["reach"])) + np.maximum(v, 0) * 0.40
        low = low - self.tuck * (np.maximum(c - 0.10 - z, 0) / max(s["zw"] - 0.16, 0.2)) ** 2 * (1 - 0.45 * door)
        low = low + d["sill_out"] * door * smooth(c - 0.18, self.spec["dims"]["clearance"] + 0.06, z)
        a = np.maximum(v, 0)
        up = w - d["lean_up"] * v - d["bend"] * a * a
        y = less(low, up, d["sharp"] + 0.05 * (1 - smooth(0.35, 0.95, u)) + 0.03 * smooth(self.L - 0.5, self.L - 0.1, u))
        for x, r, (f, wide) in zip(self.A, self.radii, d["fender"]):
            e = self.away(u, z, x, r)
            top = 1 - d["calm_top"] * smooth(-0.42, 0.06, v)                    # the bulge ends under the shoulder line, which runs straight through
            y = y + f * top * bump(np.maximum(e, 0) + np.maximum(-e - 0.2, 0), wide) + d["lip"] * bump(e - 0.012, 0.050)
        return y

    # ------------------------------------------------------------ across the car
    def ends(self, u, y, z):
        """How far the outline moves forward (front, minus) or back at a distance from the middle, and down."""
        d = self.d
        q, e = np.abs(y) / HALF, np.abs(y) / (self.W / 2)
        f, b = 1 - smooth(0.05, d["nose_run"], u), smooth(self.L - d["tail_run"], self.L - 0.05, u)
        sn, st = d["nose"][0] * q * q + d["nose"][1] * e ** 6, d["tail"][0] * q * q + d["tail"][1] * e ** 6
        if d["ledge"]:                                                     # above the bumper's shelf the tail is rounder: the shelf gets deeper outward
            h, more_ = d["ledge"]
            st = st + more_ * q * q * smooth(h - 0.010, h + 0.014, z)
        if d["chin"]:
            h, more_ = d["chin"]
            sn = sn + more_ * q * q * smooth(h - 0.012, h + 0.016, z)
        m = smooth(self.cowl[0], self.foot[0], u)
        c = (d["crown"][0] * (1 - m) + d["crown"][1] * m) * q * q
        if d["hood_line"]:                                                 # a crease from the nose to the windshield's corner, the middle stands proud
            y0, y1, step, soft_ = d["hood_line"]
            line = y0 + (y1 - y0) * smooth(0.0, self.cowl[0] + 0.3, u)
            on = smooth(0.12, 0.45, u) * (1 - smooth(self.cowl[0] + 0.05, self.cowl[0] + 0.5, u))
            c = c + on * step / soft_ * (ramp(np.abs(y) - line, 0.006) - ramp(np.abs(y) - line - soft_, 0.6 * soft_))
        return u - sn * f + st * b, z + c

    def body(self, u, y, z):
        d = self.d
        y = np.abs(y)
        U, Z = self.ends(u, y, z)
        p = self.low(U, Z)
        if self.low2 is not None:
            m = smooth(*d["middle"]["y"], y)
            m = 1 - m if "inner" in d["middle"] else m
            p = p * (1 - m) + self.low2(U, Z) * m
        front, back = 1 - smooth(0.10, 0.75, u), smooth(self.L - 0.60, self.L - 0.08, u)
        mid = smooth(self.cowl[0], self.cowl[0] + 0.5, u)
        rt = (d["r_top"][0] * (1 - mid) + d["r_top"][1] * mid) * (1 - back) + d["r_top"][2] * back
        belt = self.belt_line(np.clip(u, self.cowl[0], self.foot[0]))
        high = smooth(belt - 0.25, belt - 0.06, z)
        low = 1 - smooth(self.spec["dims"]["clearance"] + 0.08, self.spec["dims"]["clearance"] + 0.22, z)
        r = rt * high + (1 - high) * (0.05 + (d["r_nose"] - 0.05) * front + (d["r_tail"] - 0.05) * back)
        r = r * (1 - low) + d["r_sill"] * low
        return both(y - self.side(u, z), p, r)

    def sweep(self, u, y):
        """The same for windshield, roof and rear glass."""
        d = self.d
        q = np.abs(y) / HALF
        f, b = 1 - smooth(self.header[0] - 0.05, self.header[0] + 0.95, u), smooth(self.roof_end[0] - 0.75, self.roof_end[0] + 0.05, u)
        return q * q * (d["glass"][0] * f - d["glass"][1] * b), d["roof_crown"] * q * q

    def wall(self, u, z):
        v = z - self.belt_line(np.clip(u, self.cowl[0], self.foot[0]))
        over = 0.5 * (v + np.sqrt(v * v + 0.03 ** 2))
        return self.wall_line(u) - self.lean * over - self.d["curve"] * over * over + 0.9 * (v - over)

    def cabin(self, u, y, z):
        d = self.d
        y = np.abs(y)
        s, c = self.sweep(u, y)
        front = 1 - smooth(self.header[0] - 0.30, self.header[0] + 0.20, u)
        r = d["r_roof"] * (1 - front) + d["r_pillar"] * front
        f = both(0.94 * (y - self.wall(u, z)), self.high(u - s, z + c), r)
        belt = self.belt_line(np.clip(u, self.cowl[0], self.foot[0]))
        return np.maximum(f, belt - 0.10 - z)

    def field(self, u, y, z):
        j = self.d["r_join"]
        return either(self.body(u, y, z), self.cabin(u, y, z), j[0] + (j[1] - j[0]) * smooth(self.roof_end[0] - 0.4, self.foot[0], u))

    # ------------------------------------------------------------ what stands on it
    def track(self):
        """Middle of the wheels from the middle of the car, so tires sit flush with the fenders."""
        return tuple(float(self.side(np.array([x]), np.array([2 * r + self.gap + 0.01]))[0]) - w / 2 - 0.006 for x, r, w in zip(self.A, self.radii, self.tw))
