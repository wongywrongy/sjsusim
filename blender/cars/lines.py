"""Every line drawn on a car's surface, from few numbers: glass, doors, hood, tailgate or trunk, lamps, openings, black
trim. Works on a Shape (auto.py). A point is ("f", (y, z)) seen from the front, ("e", (y, z)) from the rear, ("s", (u, z))
from the side or ("t", (u, y)) from above; it is laid on the surface, so a lamp can run round a corner."""
import numpy as np

from curves import height_at
from mesh import FRONT, REAR, SIDE, TOP, Cut, View, fine, grow, soft, strip, unit
from surface import smooth

GAP = 0.0040
VIEW = {"f": FRONT, "e": REAR, "s": SIDE, "t": TOP}


def loop(chains, radii):
    """A closed outline from open chains; radii[i] rounds the corner where chain i meets the next."""
    ch = [fine(np.asarray(c, float), 0.006) for c in chains]
    n = len(ch)

    def cut(c, r, end):
        c = c[::-1] if end else c
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        r = min(r, 0.45 * d[-1])
        k = int(np.searchsorted(d, r))
        c = c[max(k, 0):] if r > 0 else c
        return c[::-1] if end else c
    corner = [(0.5 * (ch[i][-1] + ch[(i + 1) % n][0])) for i in range(n)]
    ch = [cut(cut(c, radii[i], True), radii[i - 1], False) for i, c in enumerate(ch)]
    out = []
    for i in range(n):
        out.append(ch[i])
        a, b, c = ch[i][-1], corner[i], ch[(i + 1) % n][0]
        if radii[i] > 0:
            t = np.linspace(0, 1, 9)[1:-1, None]
            out.append((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c)
    p = np.concatenate(out)
    return p[np.concatenate([[True], np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-4])]


class Lines:
    def __init__(self, car):
        self.car, d = car, car.d
        self.d, self.SK = d, car.SKIN
        self.lamp = View(d.get("lamp_view", (0.62, -0.66, -0.36)))
        self.back = View(d.get("back_view", (-0.80, -0.58, -0.05)))
        self.lid = View((-0.60, 0.0, -0.80))
        self.arch = [r + car.gap for r in car.radii]
        self.glass_lines()
        self.door_lines()
        self.face_lines()

    # ------------------------------------------------------------ helpers
    def lay(self, pts):
        """Marked points -> 3D on the surface."""
        return np.array([VIEW[k].on(self.SK, np.array([q], float))[0] for k, q in pts])

    def outline(self, view, pts, r=0.03, closed=True, k=6):
        p = self.lay(pts)
        if np.isnan(p).any():
            raise SystemExit("[lines] a point misses the car: %s" % [q for q, bad in zip(pts, np.isnan(p).any(1)) if bad])
        return soft(view.to2(p), r, closed=closed, k=k)

    def arch_at(self, i, a, more=0.0):
        """Points of a wheel opening in the side view, at angles."""
        car = self.car
        x, r = car.A[i], car.radii[i]
        o = r + car.gap + more
        c, s = np.cos(a), np.sin(a)
        if car.square:                                                      # the same curve as Shape.away: |u|^4 + |z|^4, straight down below
            k = np.where(s > 0, (np.abs(c) ** 4 + np.abs(s) ** 4) ** -0.25, 1 / np.maximum(np.abs(c), 0.35))
            return np.stack([x + (o + 0.02) * c * k, r + o * s * k], -1)
        return np.stack([x + o * c, r + o * s], -1)

    def ring(self, i, more=0.0, n=80):
        """The wheel opening in the side view."""
        return self.arch_at(i, np.linspace(0, 2 * np.pi, n, endpoint=False), more)

    # ------------------------------------------------------------ glass
    def on_glass(self, front, z, y):
        """A point of windshield or rear glass at a height of the middle line and a distance from the middle."""
        c = self.car.cabin_line
        i = int(np.argmax(c[:, 1]))
        half = c[:i + 1] if front else c[i:][::-1]
        z = np.broadcast_to(np.asarray(z, float), np.shape(y))
        u = np.interp(z, np.maximum.accumulate(half[:, 1]), half[:, 0])
        s, k = self.car.sweep(u, np.asarray(y, float))
        return np.stack([u + s, np.asarray(y, float), z - k], -1)

    def screen(self, front, z0, z1, pillar, corners):
        car = self.car
        zz = np.linspace(z0, z1, 24)
        y = np.full(24, 0.6)
        for _ in range(12):
            p = self.on_glass(front, zz, y)
            y = 0.5 * y + 0.5 * (car.wall(p[:, 0], p[:, 2]) - np.linspace(pillar[0], pillar[1], 24))
        low = self.on_glass(front, z0, np.linspace(-0.3, y[0], 30))
        side = self.on_glass(front, zz, y)
        top = self.on_glass(front, z1, np.linspace(y[-1], -0.3, 30))
        m = self.on_glass(front, np.array([z0, z1]), np.zeros(2))
        t = unit(m[1] - m[0])
        n = np.array([-t[2], 0, t[0]]) if front else np.array([t[2], 0, -t[0]])
        view = View(-n if n[2] > 0 or (n[0] < 0) == front else n)
        return view, loop([view.to2(low), view.to2(side), view.to2(top)], [corners[0], corners[1], 0]), (low, side, top)

    def glass_lines(self):
        car, d = self.car, self.d
        g = {"low": 0.035, "high": 0.030, "pillar": (0.040, 0.075), "corners": (0.05, 0.05), **d.get("shield", {})}
        b = {"low": 0.065, "high": 0.045, "pillar": (0.075, 0.095), "corners": (0.05, 0.05), **d.get("backlight", {})}
        self.shield_view, self.shield, self.shield3 = self.screen(True, car.cowl[1] + g["low"], car.header[1] - g["high"], g["pillar"], g["corners"])
        self.rear_view, self.backlight, self.back3 = self.screen(False, car.foot[1] + b["low"], car.roof_end[1] - b["high"], b["pillar"], b["corners"])
        # side glass: under the roof line as it is seen at the wall, above the belt
        s = {"front": 0.070, "top": 0.090, "rear": None, "belt": 0.012, "corners": (0.03, 0.05, 0.03, 0.02), **d.get("dlo", {})}
        c = car.cabin_line
        y = np.interp(c[:, 1], [car.belt_line(car.L / 2), car.H], [car.wall_line(car.L / 2), car.wall_line(car.L / 2) - 0.20])
        w, k = car.sweep(c[:, 0], y)
        c = np.stack([c[:, 0] + w, c[:, 1] - k], -1)
        t = unit(np.gradient(c, axis=0))
        m = smooth(car.header[0] - 0.05, car.header[0] + 0.35, c[:, 0])
        c = c + np.stack([t[:, 1], -t[:, 0]], -1) * (s["front"] * (1 - m) + s["top"] * m)[:, None]
        us = np.arange(car.cowl[0] - 0.1, car.foot[0] + 0.3, 0.012)
        top, belt = height_at(c, us), car.belt_line(us) + s["belt"]
        ok = (top > belt + 0.004) & (top < 8)
        a = int(np.argmax(ok))
        self.belt_front = float(us[a])
        if s["rear"]:
            (r0, r1) = s["rear"]
            use = ok & (us <= r1)
            q = us[use]
            self.dlo = loop([np.stack([q, top[use]], -1), [(r1, height_at(c, [r1])[0]), (r0, float(car.belt_line(r0) + s["belt"]))], np.stack([us[(us <= r0) & ok], belt[(us <= r0) & ok]], -1)[::-1]], [s["corners"][1], s["corners"][2], s["corners"][0]])
        else:
            q = us[ok]
            self.dlo = loop([np.stack([q, top[ok]], -1), np.stack([q, belt[ok]], -1)[::-1]], [s["corners"][3], s["corners"][0]])
        self.pillars = [np.array([(a_ - w_ / 2, 0.5), (a_ - w_ / 2 - 0.0, float(car.belt_line(a_))), (b_ - w_ / 2, car.H), (b_ + w_ / 2, car.H), (a_ + w_ / 2, float(car.belt_line(a_))), (a_ + w_ / 2, 0.5)]) for a_, b_, w_ in d["pillars"]]
        a_, b_, _ = d["pillars"][0]
        z_ = float(car.belt_line(a_))
        self.pillar_at = lambda z: a_ + (b_ - a_) * (z - z_) / (car.H - z_)                   # what ends the front door's glass

    # ------------------------------------------------------------ doors, hood, lid
    def door_lines(self):
        car, d = self.car, self.d
        z0 = d.get("door_low", car.spec["dims"]["clearance"] + 0.10)
        belt = lambda u: float(car.belt_line(u)) + 0.016
        f = d.get("door_at", car.A0 + self.arch[0] + 0.115)
        a = d.get("door_front") or [(f + 0.01, z0), (f, z0 + 0.22), (f + 0.02, float(car.crease(f)) - 0.05), (self.belt_front + 0.02, belt(self.belt_front + 0.02))]
        b_ = d["pillars"][0][0]
        two = d.get("doors", 4) == 2
        r0 = car.A1 - self.arch[1]
        rear = d.get("door_rear") or [(r0 - 0.10, z0), (r0 - 0.065, car.radii[1] + 0.02), (r0 + 0.10, car.radii[1] + 0.75 * self.arch[1]), (r0 + 0.24, belt(r0 + 0.25))]
        mid = d.get("door_mid") or [(b_ - 0.02, z0), (b_ - 0.02, z0 + 0.3), (b_, belt(b_))]
        self.z0, self.two = z0, two
        ends = [a, rear] if two else [a, mid, rear]
        self.shuts = [soft(e, [0] + [0.12] * (len(e) - 2) + [0], k=6) for e in ends]
        self.bottom = np.array([(self.shuts[0][0][0], z0), (self.shuts[-1][0][0], z0)])
        self.door_span = (self.shuts[0], self.shuts[1])
        # hood: along the nose, then back beside the fender to the windshield's corner
        h = {"front": 0.10, "inset": (0.16, 0.10), "r": 0.08, "z": 0.45, **d.get("hood", {})}
        sn = lambda y: d["nose"][0] * (y / 0.7) ** 2 + d["nose"][1] * (y / (car.W / 2)) ** 6
        corner = self.shield3[0][-1]                                             # it ends at the corner of the windshield
        u = np.linspace(h["front"] + 0.02, corner[0] + 0.03, 40)
        zz = height_at(car.B.upper_pts, np.minimum(u, car.cowl[0] - 0.02)) - 0.05
        y = car.side(u, zz) - h["inset"][0]
        y = y + (corner[1] + 0.060 - y[-1]) * smooth(0.35, 1.0, (u - u[0]) / (u[-1] - u[0]))
        for _ in range(3):
            u0 = h["front"] + sn(y[0]) * 0.9
            y[0] = float(np.interp(u0, u, y))
        across = np.linspace(-0.3, y[0], 30)
        keep = u > h["front"] + sn(y[0]) * 0.9
        side = np.stack([u[keep], y[keep]], -1)
        first = np.stack([h["front"] + sn(across) * 0.9, across], -1)
        poly = loop([first, side, [side[-1], (side[-1][0], -0.3)]], [h["r"], 0, 0])
        k = int(np.argmin(np.linalg.norm(poly - side[-1], axis=1)))
        self.hood, self.hood_poly, self.hood_z = poly[:k + 1], poly, h["z"]
        # the black strip between hood and windshield
        low = self.shield3[0]
        w = d.get("cowl_strip", 0.055)
        i = low[:, 1] > -0.29
        y_end = low[-1, 1] + 0.05
        lo = np.concatenate([low[i][:, :2], [[low[-1, 0] + 0.045, y_end]]])
        self.cowl = np.concatenate([lo + [0.02, 0], (lo - [w, 0])[::-1]])
        # and its end, seen from the side: down the pillar's foot to the hood's last point, back to the door
        c, e = self.shield3[0][-1], self.shuts[0][-1]
        s0 = self.shuts[0]
        u = np.array([c[0] - w - 0.02, c[0], e[0] + 0.02])
        z = TOP.on(self.SK, np.stack([u, np.full(3, c[1] + 0.075)], -1))[:, 2] + 0.004      # the fender's top beside it
        self.shelf = lambda v: np.interp(v, u, z)
        up = s0[(s0[:, 1] > self.shelf(s0[:, 0])) & (s0[:, 0] > s0[-1, 0] - 0.12)]
        up = up if len(up) else e[None]
        self.foot_line = np.array([(c[0] + 0.02, c[2] - 0.02), (0.5 * (c[0] + e[0]), 0.5 * (c[2] + e[1]) - 0.012), (e[0], e[1] - 0.004)])
        self.foot = np.concatenate([[(u[0], z[0]), (c[0] - w, c[2])], self.foot_line, up[::-1] - [0.002, 0], [(up[0][0] - 0.002, self.shelf(up[0][0])), (u[1], z[1])]])

    # ------------------------------------------------------------ both ends
    def face_lines(self):
        d = self.d
        self.head = [self.outline(self.lamp, h["pts"], h.get("r", 0.03)) for h in d["head"]]
        self.tail = [self.outline(self.back, h["pts"], h.get("r", 0.03)) for h in d["tail_lamp"]]
        self.open = {o["label"]: o for o in d["openings"]}
        for o in d["openings"]:
            o["poly"] = soft(o["pts"], o.get("r", 0.02), closed=True)
        self.plate = soft(d["plate"]["pts"], 0.025, closed=True)
        self.gate = self.outline(self.lid if d.get("trunk") else REAR, d["gate"]["pts"], d["gate"].get("r", 0.05), closed=False)
        self.joints = [self.outline(self.lamp if q["at"] == "front" else self.back, q["pts"], q.get("r", 0.03), closed=False) for q in d["joints"]]
        if not d.get("lamp_free"):                                             # a short seam from the lamp up to the hood: ends the bumper there
            a, b = self.lay(d["head"][0]["pts"][:2])
            a = 0.85 * a + 0.15 * b
            h = TOP.on(self.SK, fine(self.hood, 0.01))
            h = h[~np.isnan(h).any(1)]
            self.joints.append(self.lamp.to2(np.array([a, h[((h - a) ** 2).sum(1).argmin()]])))
        self.patches = [dict(p, poly=soft(p["pts"], p.get("r", 0.02), closed=True)) for p in d.get("patches", [])]

    def cuts(self):
        car, d, g, s = self.car, self.d, GAP, []
        L = car.L
        front, rear = (lambda u, y, z: u < 1.1), (lambda u, y, z: u > max(L - 1.3, car.A1))
        belt = lambda u, z, m=0.030: z < car.belt_line(u) + m
        roof = lambda u, y, z: z > car.belt_line(np.clip(u, car.cowl[0], car.foot[0])) - 0.02
        for line in self.shuts:
            s.append(Cut("gap", SIDE, strip(fine(line, 0.01), g), lambda u, y, z: belt(u, z) & (y > 0.3)))
        s.append(Cut("gap", SIDE, strip(fine(self.bottom, 0.01), g), lambda u, y, z: y > 0.3))
        s.append(Cut("gap", TOP, strip(fine(self.hood, 0.01), g), lambda u, y, z: z > self.hood_z))
        s.append(Cut("gap", TOP, strip(fine(np.array([self.hood[-1], self.hood[-1] - [0.004, self.d.get("hood", {}).get("in", 0.060)]]), 0.005), g), lambda u, y, z: (z > self.hood_z) & (z < self.shield3[0][-1, 2] - (0.0 if "in" in d.get("hood", {}) else 0.03))))      # in under the black corner
        s.append(Cut("cowl", SIDE, self.foot, lambda u, y, z: y > 0.4, facing=0.5))
        s.append(Cut("gap", SIDE, strip(fine(self.foot_line, 0.01), g), lambda u, y, z: y > 0.4))       # from the windshield's corner to the door
        for q in d.get("seams", []):                                       # straight seams across an end: a bumper's top, the rim of a tailgate
            (u0, u1), (z0, z1) = q.get("u", (-1, 9)), q.get("z", (-1, 9))
            s.append(Cut("gap", VIEW[q["view"]], strip(fine(np.array(q["pts"], float), 0.01), g), lambda u, y, z, a=u0, b=u1, c=z0, e=z1: (u > a) & (u < b) & (z > c) & (z < e) & (y > -1), facing=q.get("facing", 0.0)))
        for at, line in zip([q["at"] for q in d["joints"]] + ["front"], self.joints):
            s.append(Cut("gap", self.lamp if at == "front" else self.back, strip(fine(line, 0.01), g), front if at == "front" else rear, facing=0.0))
        s.append(Cut("gap", self.lid if d.get("trunk") else REAR, strip(fine(self.gate, 0.01), g), (lambda u, y, z: u > car.roof_end[0] - 0.25), facing=-0.02))
        if d["clad"]:
            for i in (0, 1):
                s.append(Cut("clad", SIDE, self.ring(i, d["clad"]), lambda u, y, z: y > 0.3))
        if d.get("sill"):
            h = d["sill"]
            s.append(Cut("sill", SIDE, np.array([(car.A0 + 0.2, 0.02), (car.A0 + 0.2, h), (car.A1 - 0.2, h), (car.A1 - 0.2, 0.02)]), lambda u, y, z: y > 0.3))
        if d.get("lip_line"):
            s.append(Cut("lip", FRONT, np.array(d["lip_line"], float), front))
        if d.get("low_line"):
            s.append(Cut("diffuser", REAR, soft(d["low_line"], 0.03, closed=True), rear))
        for p in self.patches:                                             # black panels, cladding, painted-in lines
            at = {"front": front, "rear": rear}.get(p.get("at"), lambda u, y, z: y > -1)
            s.append(Cut(p["label"], VIEW[p["view"]], p["poly"], at, facing=p.get("facing", 0.10)))
        s.append(Cut("cowl", TOP, self.cowl, lambda u, y, z: (z > car.cowl[1] - 0.16) & ((y < self.shield3[0][-1, 1] - 0.03) | (z > self.shelf(u)))))
        if d.get("slit"):                                                  # the gap between a pickup's cab and its bed
            s.append(Cut("slit", SIDE, np.array(d["slit"], float), lambda u, y, z: y > -1))
        if d.get("bed"):
            s.append(Cut("bed", TOP, soft(d["bed"], 0.05, closed=True), lambda u, y, z: z > 1.0, facing=-0.6))
        for i in (0, 1):
            s.append(Cut("well", SIDE, self.ring(i), lambda u, y, z: y > 0.3))
        for name, view, line, band, mask in (("side", SIDE, self.dlo, d.get("side_band", 0.012), lambda u, y, z: roof(u, y, z) & (y > 0.3)),
                                             ("shield", self.shield_view, self.shield, 0.040, lambda u, y, z: (z > car.cowl[1] - 0.05) & (u < car.header[0] + 0.5)),
                                             ("back", self.rear_view, self.backlight, 0.040, lambda u, y, z: (z > car.foot[1] - 0.06) & (u > car.roof_end[0] - 0.4))):
            s.append(Cut("seal", view, grow(line, 0.010), mask))
            s.append(Cut("frit_" + name, view, line, mask))
            s.append(Cut("glass_" + name, view, grow(line, -band), mask))
        for p in self.pillars:
            s.append(Cut("pillar", SIDE, p, roof, only=["glass_side", "frit_side"]))
        for o in d["openings"]:
            s.append(Cut(o["label"], FRONT, o["poly"], front))
        for poly in self.head:
            s.append(Cut("head_seal", self.lamp, grow(poly, 0.004), front, facing=-0.05))
            s.append(Cut("head", self.lamp, poly, front, facing=-0.05))
        for poly, h in zip(self.tail, d["tail_lamp"]):
            p3 = self.lay(h["pts"])
            z0, z1 = p3[:, 2].min() - 0.05, p3[:, 2].max() + 0.010
            at = lambda u, y, z, z0=z0, z1=z1, u0=p3[:, 0].min() - 0.05: (u > u0) & (z > z0) & (z < z1)
            s.append(Cut("tail_seal", self.back, grow(poly, 0.004), at, facing=-0.22))
            s.append(Cut("tail", self.back, poly, at, facing=-0.22))
        s.append(Cut("plate", REAR, self.plate, rear))
        if d.get("reflect"):
            s.append(Cut("reflector", REAR, soft(d["reflect"], 0.006, closed=True), rear))
        for k, h in enumerate(d["handles"]):
            s.append(Cut("handle%d" % k, SIDE, self.handle_poly(h), lambda u, y, z: y > 0.3))
        return s

    def handle_poly(self, h):
        u0, u1, z, rise = h
        t = 0.017 if self.d.get("handle_style") == "flush" else 0.023
        e = 0.0 if self.d.get("handle_style") == "flush" else 0.01
        return soft([(u0 + e, z + t), (u1 - e, z + t + rise), (u1, z + rise), (u1 - e, z - t + rise), (u0 + e, z - t), (u0, z)], 0.012, closed=True)

    def lines(self):
        """Edges the mesh must keep though nothing is cut there."""
        car, d = self.car, self.d
        u = np.arange(car.A0 + 0.40, car.L - 0.12, 0.02)
        out = [(SIDE, np.stack([u, car.crease(u)], -1))]
        z = np.arange(car.belt_line(car.L / 2) + 0.0, car.H - 0.06, 0.01)
        out.append((SIDE, np.stack([self.pillar_at(z), z], -1)))
        if d["hood_line"]:
            v = np.arange(0.40, car.cowl[0] - 0.02, 0.02)
            y0, y1 = d["hood_line"][:2]
            out.append((TOP, np.stack([v, y0 + (y1 - y0) * smooth(0.0, car.cowl[0] + 0.3, v)], -1)))
        return out + [(VIEW[k], np.array(p, float)) for k, p in d.get("edges", [])]

    def seeds(self):
        """A point inside each painted panel."""
        car, d = self.car, self.d
        side = lambda u, z: (u, float(car.side(np.array([u]), np.array([z]))[0]), z)
        a, b = self.shuts[0], self.shuts[1]
        z = self.z0 + 0.25
        s = {"hood": tuple(self.lay([("t", (0.55 * car.cowl[0], 0.15))])[0]), "fender": side(car.A0, car.R + self.arch[0] + d["clad"] + 0.05),
             "door": side(0.5 * (np.interp(z, *a[np.argsort(a[:, 1])].T[::-1]) + np.interp(z, *b[np.argsort(b[:, 1])].T[::-1])), z)}
        if not self.two:
            c = self.shuts[2]
            s["rdoor"] = side(0.5 * (np.interp(z, *b[np.argsort(b[:, 1])].T[::-1]) + np.interp(z, *c[np.argsort(c[:, 1])].T[::-1])), z)
        s["quarter"] = side(car.A1, car.radii[1] + self.arch[1] + d["clad"] + 0.05)
        for k, p in d["seeds"].items():
            s[k] = tuple(self.lay([p])[0])
        return s
