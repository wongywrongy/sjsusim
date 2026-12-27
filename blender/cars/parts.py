"""The parts of any car that comes from numbers: Parts(car, lines, dense mesh).assemble() for the near model, far(level)
for the closed shells. The coupe has its own (coupe_parts.py). What a type looks like is in designs.py."""
import numpy as np

import kit
from hood import Hood, found
from mesh import FRONT, REAR, SIDE, TOP, Part, box, fine, grid, grow, join, lathe, outward, panel, pick, rot, soft, tube, unit
from pieces import corners, faces, far_strips, mesh_uv, mirror_shape, push, ribbon, sink, tipped
from surface import smooth

IN_FRONT, IN_BACK, IN_SIDE, DOWN = np.array([1.0, 0, 0]), np.array([-1.0, 0, 0]), np.array([0, -1.0, 0]), np.array([0, 0, -1.0])
PAINT = ["hood", "fender", "quarter", "rdoor", "bumper_front", "bumper_rear", "trunk", "trunk_low", "roof", "cab", "scrap"]
TAGS = {"hood": 1, "door": 2, "bumper_front": 3, "bumper_rear": 4, "trunk": 5, "trunk_low": 5, "fender": 6}
FLUSH = {"clad": "trim", "sill": "trim", "lip": "trim", "diffuser": "trim", "black": "gloss", "skid": "rim", "chrome": "chrome", "cowl": "under"}
MIRROR_AT = np.array([1.872, 0.700, 0.888])            # where the coupe's mirror stands on its door
STICKER = 8                                            # on every sticker, in place of a panel's number (src/cars/material.ts)
SEAT0, STEER0 = np.array([2.400, 0.355, 0.420]), np.array([2.020, 0.355, 0.790])


def facing(p, way):
    """Turns a sheet so that most of it looks along `way`."""
    A, B, C = (p.P[p.F[:, j]] for j in range(3))
    if (np.cross(B - A, C - A) @ np.asarray(way, float)).sum() < 0:
        p.F, p.N = p.F[:, ::-1], -p.N
    return p


def away_from(p, axis):
    """Turns each face away from a line of points (for bars and rings)."""
    A, B, C = (p.P[p.F[:, j]] for j in range(3))
    m, n = (A + B + C) / 3, np.cross(B - A, C - A)
    k = ((m[:, None] - axis[None]) ** 2).sum(-1).argmin(1)
    bad = (n * (m - axis[k])).sum(1) < 0
    p.F[bad] = p.F[bad][:, ::-1]
    p.N = Part(p.P, None, p.F).N
    return p


class Parts:
    def __init__(self, car, K, d):
        self.car, self.K, self.d, self.D, self.SK = car, K, d, car.d, car.SKIN
        D = self.D
        self.IN_LAMP, self.IN_TAIL = unit(D.get("in_lamp", (0.86, -0.42, -0.10))), unit(D.get("in_tail", (-0.95, -0.30, 0.0)))
        self.handles = ["handle%d" % i for i in range(len(D["handles"]))]
        self.flush = D.get("handle_style") == "flush"
        self.hip = np.array([D["hip"][0], D.get("hip_y", 0.355 * car.W / 1.82), D["hip"][1]])
        self.steer = self.hip + (STEER0 - SEAT0) * [1, 0, 1]
        self.floor = self.hip[2] - 0.300
        self.deep_lamp, self.deep_tail = D.get("deep_lamp", 0.075), D.get("deep_tail", 0.050)

        self.lid = None
        if D.get("opens"):                                              # "front": the hood; "middle": the cover over the engine behind the seats
            self.opens = found(d, D["opens"])
            self.lid = Hood(d, self.opens, self.on, self.inner(0 if D["opens"] == "front" else 1), D["opens"], 1 if D["opens"] == "front" else 5)

    # ------------------------------------------------------------ how a panel ends, by what lies beyond
    def edge(self, o):
        if o == "gap":
            return (0.0018, 0.015, None, None)
        if o == "well":
            return (0.005, 0.040, IN_SIDE, None)
        if o == "plate":
            return (0.008, 0.042, IN_BACK, None)
        if o in self.K.open:
            q = self.K.open[o]
            return (q.get("lip", 0.010), q.get("deep", 0.060) + 0.012, IN_FRONT, q.get("wall", "under"))
        if o in self.handles:
            return (0.0015, 0.007, None, None) if self.flush else (0.004, 0.020, IN_SIDE, None)
        if o in ("head_seal", "tail_seal"):
            return (0.0018, 0.016, None, None)
        if o == "slit":
            return (0.006, 0.090, None, "under")
        if o == "bed":
            return (0.010, self.D["bed_deep"], DOWN, "trim")
        if o in FLUSH or o in ("seal", "reflector"):
            return (0.0015, 0.007, None, None)
        return None

    def trim_edge(self, o):
        if o == "well":
            return (0.004, 0.040, IN_SIDE, None)
        if o == "gap" or o in PAINT or o == "door" or o in FLUSH:
            return (0.0016, 0.007, None, None)
        if o in self.K.open or o == "plate":
            return self.edge(o)
        return None

    def on(self, view, pts, out=0.0):
        p = view.on(self.SK, np.asarray(pts, float))
        if not out:
            return p
        q = p.copy()
        q[:, 1] = np.abs(q[:, 1])
        n = self.SK.normal(q)
        n[:, 1] *= np.where(p[:, 1] < 0, -1, 1)
        return p + n * out

    def tuck(self, p, gap=0.012):
        """Whatever lies inside the car stays under its skin."""
        q = p.P
        m = self.SK.field(q[:, 0], np.abs(q[:, 1]), q[:, 2]) > -gap
        if m.any():
            side = np.where(q[m][:, 1:2] < 0, -1, 1)
            a = q[m] * np.concatenate([np.ones_like(side), side, np.ones_like(side)], 1)
            s = self.SK.snap(a, reach=0.35)
            s = s - self.SK.normal(s) * gap
            s[:, 1:2] *= side
            p.P[m] = np.where(np.isnan(s), q[m], s)
        return p

    # ------------------------------------------------------------ outside
    def in_door(self, c):
        return (c[:, 0] < self.K.pillar_at(c[:, 2])) & (c[:, 1] > 0.3) & (c[:, 2] > self.car.belt_line(c[:, 0]) - 0.05)

    def door_seal(self, p):
        """The rubber along the foot of the front door's glass."""
        c = p.P[p.F].mean(1)
        a = self.K.shuts[0]
        return self.in_door(c) & (c[:, 2] < self.car.belt_line(c[:, 0]) + 0.0135) & (c[:, 0] > a[a[:, 1].argmax(), 0] - 0.002)

    def split_side(self, front):
        q = pick(self.d, ["glass_side"], "glass", sink(0.004), normals=False)
        f = pick(self.d, ["frit_side", "pillar"], "gloss", sink(0.0036), normals=False)
        if "pillar" in self.D:                                          # painted, not black
            f = pick(self.d, ["frit_side"], "gloss", sink(0.0036), normals=False) + pick(self.d, ["pillar"], self.D["pillar"], sink(0.0036), normals=False)
        r = []
        for p in (q, f):
            m = self.in_door(p.P[p.F].mean(1))
            r.append(faces(p, m if front else ~m))
        return r

    def shell(self):
        d = self.d
        has = lambda k: (d.label == k).any()
        lid = None if self.lid is None else "hood" if self.lid.kind == "front" else "trunk"
        body = join([panel(d, k, "paint", self.edge).set(tag=TAGS.get(k, 0)) for k in PAINT if has(k) and k != lid])
        trim = join([panel(d, k, s, self.trim_edge) for k, s in FLUSH.items() if has(k)])
        if lid:
            self.lid_skin = panel(d, lid, "paint", self.edge).set(tag=TAGS[lid])
            if lid == "trunk":                                          # the dark slats on the cover open with it
                c, v = trim.P[trim.F].mean(1), d.P[np.unique(d.F[d.label == "trunk"])]
                on = (trim.slot[trim.F[:, 0]] == FLUSH["black"]) & (c[:, 2] > 0.84) & (c[:, 0] > v[:, 0].min()) & (c[:, 0] < v[:, 0].max())
                self.lid_skin, trim = self.lid_skin + faces(trim, on), faces(trim, ~on)
        seal = panel(d, "seal", self.D.get("seal", "gloss"), lambda o: (0.0010, 0.009, None, None) if o.startswith(("glass", "frit", "pillar")) else None)
        seal = faces(seal, ~self.door_seal(seal))
        rg, rf = self.split_side(False)
        frit = pick(d, ["frit_shield", "frit_back"], "gloss", sink(0.004), normals=False) + rf
        gap = pick(d, "gap", "gap", sink(0.0105)) + pick(d, ["head_seal", "tail_seal"], "gap", sink(0.011))
        if has("slit"):
            gap = gap + pick(d, "slit", "gap", sink(0.088), normals=False)
        if has("bed"):
            gap = gap + pick(d, "bed", "trim", push(DOWN, self.D["bed_deep"] - 0.002), normals=False)
        return body, trim + seal + gap, frit, pick(d, ["glass_shield", "glass_back"], "glass", sink(0.004), normals=False) + rg

    def bead(self, poly, view, w, h, slot):
        """A raised frame round an opening."""
        p = self.on(view, fine(poly, 0.012, True))
        n = self.SK.normal(p * [1, 0, 1] + np.abs(p) * [0, 1, 0])
        n[:, 1] *= np.where(p[:, 1] < 0, -1, 1)
        t = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0))
        m = np.cross(t, n)
        c = p.mean(0)
        m *= np.sign((m * (p - c)).sum())
        ring = np.stack([p - m * 0.004 - n * 0.014, p - m * 0.003 + n * h * 0.7, p + m * w * 0.3 + n * h, p + m * w * 0.8 + n * h * 0.7, p + m * w - n * 0.002], 1)
        ring = np.concatenate([ring, ring[:1]])
        ok = (ring[:, :, 1] > -0.004).all(1)
        ring[:, :, 1] = np.maximum(ring[:, :, 1], 0)
        i = np.flatnonzero(ok[:-1] & ok[1:])
        g = grid(ring, slot)
        a = 5
        keep = np.isin(g.F.min(1) // a, i)
        return away_from(faces(g, keep), p - n * 0.004 + m * w * 0.4)

    def bar(self, a, b, h, slot, back=0.009, deep=0.05, n=14):
        """One bar across an opening, from (y, z) to (y, z)."""
        t = np.linspace(0, 1, n)[:, None]
        l = self.on(FRONT, np.array(a) * (1 - t) + np.array(b) * t)
        P = np.stack([l + [deep, 0, h], l + [back + 0.005, 0, h * 0.9], l + [back, 0, h * 0.2], l + [back + 0.005, 0, -h * 0.8], l + [deep, 0, -h]], 1)
        return facing(grid(P, slot), (-1, 0, 0))

    def slat(self, a, b, thick, slot, back=0.010, deep=0.055):
        """One upright slat, from top (y, z) to bottom."""
        l = self.on(FRONT, fine(np.array([a, b], float), 0.05))
        l[:, 0] += back
        P = np.stack([l + [deep, thick / 2, 0], l + [0.004, thick / 2, 0], l, l + [0.004, -thick / 2, 0], l + [deep, -thick / 2, 0]], 1)
        return facing(grid(P, slot), (-1, 0, 0))

    def face(self):
        """The openings in the nose, each with what stands in it."""
        out = Part()
        for o in self.D["openings"]:
            deep = o.get("deep", 0.060)
            kind = o.get("fill", "mesh")
            p = pick(self.d, o["label"], {"mesh": "trim"}.get(kind, kind), push(IN_FRONT, deep), normals=False)
            out = out + (mesh_uv(p, o.get("size", 0.055)) if kind == "mesh" else p)
            for q in o.get("bars", []):
                out = out + self.bar(*q)
            for q in o.get("slats", []):
                out = out + self.slat(*q)
            if o.get("frame"):
                out = out + self.bead(o["poly"], FRONT, *o["frame"])
        return out

    # ------------------------------------------------------------ lamps
    def band_line(self, view, poly, item, band, way):
        """Where a band of light lies: along the lamp's border between two of its points, or through points of its own."""
        if "edge" in band:
            i, j = band["edge"]
            g = fine(grow(poly, -band.get("inset", 0.017)), 0.004, True)
            q = view.to2(self.K.lay([item["pts"][i], item["pts"][j]]))
            a, b = (int(((g - k) ** 2).sum(1).argmin()) for k in q)
            l = g[np.arange(a, b + (len(g) if b <= a else 0)) % len(g)]
            l = l[int(band.get("skip", (0, 0))[0] / 0.004):len(l) - int(band.get("skip", (0, 0))[1] / 0.004)]
            l = soft(l[::4], 0.008, k=2)
        else:
            l = soft(fine(view.to2(self.K.lay(band["pts"])), 0.02), 0.012, k=3)
        l = l[np.concatenate([[True], np.linalg.norm(np.diff(l, axis=0), axis=1) > 0.002])]
        p = view.on(self.SK, l)
        return p[~np.isnan(p).any(1)] + way * band.get("back", 0.016)

    def head(self):
        D, way, deep = self.D, self.IN_LAMP, self.deep_lamp
        out = pick(self.d, "head", "bucket", push(way, deep), normals=False) + panel(self.d, "head", "bucket", lambda o: (0.0008, deep, way, None), base_too=False).flipped() + panel(self.d, "head", "gap", lambda o: (0.0010, 0.016, way, None), base_too=False)
        look = -way
        side = unit(np.cross((0, 0, 1), look))
        M = np.stack([side, look, np.cross(side, look)], 1)
        for h, poly in zip(D["head"], self.K.head):
            for at, r in h.get("proj", []):
                c = self.K.lay([at])[0] + way * h.get("proj_back", 0.060)
                eye = lathe([(0.0, 0.021), (r * 0.36, 0.0195), (r * 0.66, 0.0135), (r * 0.82, 0.006)], 24, "mirror", sharp=80)
                ring = lathe([(r * 0.82, 0.004), (r * 0.86, 0.013), (r * 0.97, 0.013), (r, 0.008), (r * 1.02, -0.024)], 28, "chrome", sharp=50)
                out = out + (eye + ring).moved(turn=M, by=c)
            for b in h.get("bands", []):
                out = out + ribbon(self.band_line(self.K.lamp, poly, h, b, way), b.get("half", 0.0062), b.get("deep", 0.030), b.get("slot", "led_white"), "bucket", way, None)
        return out, pick(self.d, "head", "cover", sink(0.0006))

    def tail(self):
        D, way, deep = self.D, self.IN_TAIL, self.deep_tail
        floor = pick(self.d, "tail", "bucket", push(way, deep), normals=False)
        floor.uv = np.stack([floor.P[:, 1] * 9 + floor.P[:, 0] * 9, floor.P[:, 2] * 9], -1)
        floor.layer[:] = kit.LAYERS.index("facets")
        out = floor + panel(self.d, "tail", "bucket", lambda o: (0.0008, deep, way, None), base_too=False).flipped() + panel(self.d, "tail", "gap", lambda o: (0.0010, 0.016, way, None), base_too=False)
        for h, poly in zip(D["tail_lamp"], self.K.tail):
            for b in h.get("bands", []):
                out = out + ribbon(self.band_line(self.K.back, poly, h, {"back": 0.013, **b}, way), b.get("half", 0.0062), b.get("deep", 0.022), b.get("slot", "led_red"), "bucket", way, None)
        return out, pick(self.d, "tail", "red", sink(0.0008))

    def reflector(self):
        p = pick(self.d, "reflector", "red", sink(0.002))
        q = pick(self.d, "reflector", "bucket", sink(0.006))
        q.uv = q.P[:, [1, 2]] * 22
        q.layer[:] = kit.LAYERS.index("facets")
        return q, p

    # ------------------------------------------------------------ small things
    def plate(self):
        z = float(np.mean([p[1] for p in self.D["plate"]["pts"]])) - 0.002
        floor = pick(self.d, "plate", self.D["plate"].get("slot", "paint"), push(IN_BACK, 0.032), normals=False).set(tag=5)
        c = self.on(REAR, [(0, z)])[0] + IN_BACK * 0.026
        n = self.SK.normal(self.on(REAR, [(0.02, z)]))[0]
        n = unit(n * [1, 0, 1])
        up = unit(np.array([0, 0, 1]) - n * n[2])
        w, h = 0.140, 0.070
        q = lambda y, zz, o=0.0: c + np.array([0, y, 0]) + up * zz + n * o
        p = kit.sign("plate", [q(w, h, 0.004), q(-w, h, 0.004), q(-w, -h, 0.004), q(w, -h, 0.004)]).set(tag=7)
        fw, fh = w + 0.0057, h + 0.0057
        fr = join([tube([q(a[0], a[1], 0.004), q(b[0], b[1], 0.004)], 0.0055, "gloss", 5) for a, b in (((-fw, fh), (fw, fh)), ((fw, fh), (fw, -fh)), ((fw, -fh), (-fw, -fh)), ((-fw, -fh), (-fw, fh)))])
        light = join([box(q(s * 0.075, h + 0.0085, 0.004), (0.014, 0.045, 0.005), 0.004, "cover", 0) for s in (-1, 1)])
        return floor, p + fr + light

    def badges(self):
        out = Part()
        for view, key in ((FRONT, "front"), (REAR, "rear")):
            if key not in self.D["badge"]:
                continue
            z, size = self.D["badge"][key][:2]
            base = self.D["badge"][key][2] if len(self.D["badge"][key]) > 2 else 0.0005
            p = self.on(view, [(0.012, z)])[0]
            n = unit(self.SK.normal(np.array([[p[0], 0.012, p[2]]]))[0] * [1, 0, 1])
            side = np.array([0, 1.0, 0]) * np.sign(n[0])
            up = np.cross(n, side)
            if up[2] < 0:
                up, side = -up, -side
            q = kit.emblem(size, deep=0.004, make=self.car.spec["make"]).moved(turn=np.stack([n, side, up], 1), by=np.array([p[0], 0, p[2]]) + n * base)
            out = out + facing(q, n)
        return out

    def mirror(self):
        u = self.K.belt_front + self.D.get("mirror_at", 0.160)
        z = float(self.car.belt_line(u)) + 0.006
        at = self.on(SIDE, [(u, z - 0.012)])[0]
        k = {1.35: 1.24, 0.85: 0.90}.get(self.car.spec["dims"]["mirror"], 1.0)
        p = mirror_shape()
        p.P = np.array([u, at[1], z]) + (p.P - MIRROR_AT) * k
        return p

    def handle(self, i):
        """A grip over a pocket, or a flap flush with the door."""
        u0, u1, z, rise = self.D["handles"][i]
        k = "handle%d" % i
        if self.flush:
            return panel(self.d, k, self.D.get("handle_slot", "paint"), lambda o: (0.0015, 0.007, None, None)) + pick(self.d, k, "gap", sink(0.009))
        pocket = pick(self.d, k, "paint", push(IN_SIDE, 0.018), normals=False)
        x = np.linspace(u0 + 0.002, u1 - 0.002, 12)
        line = self.on(SIDE, np.stack([x, z + rise * (x - u0) / (u1 - u0)], -1))
        t = np.linspace(-1, 1, 12)
        line[:, 1] += 0.004 - 0.012 * np.abs(t) ** 5
        return pocket + tube(line, 0.0125 * (1 - 0.25 * np.abs(t) ** 6), self.D.get("handle_slot", "paint"), 10, flat=0.62, up=(0, 1, 0))

    def wipers(self):
        K, s = self.K, self.car.W / 1.82
        n = -K.shield_view.d
        base = self.car.cowl[1] + {"low": 0.035, **self.D.get("shield", {})}["low"]
        out = Part()
        for ys, zs, arm in (((-0.56, -0.30, 0.02), (0.050, 0.035, 0.060), (0.06, -0.025)), ((-0.02, 0.24, 0.50), (0.030, 0.032, 0.062), (0.54, -0.020))):
            l = np.array([K.on_glass(True, base + b, np.array(a * s)) for a, b in zip(ys, zs)])
            t = np.linspace(0, 1, 9)[:, None]
            l = (1 - t) ** 2 * l[0] + 2 * t * (1 - t) * l[1] + t * t * l[2]
            out = out + tube(l + n * 0.010, 0.0055, "trim", 5, flat=1.6)
            a = K.on_glass(True, base + arm[1], np.array(arm[0] * s))
            out = out + tube(np.linspace(a, l[4], 4) + n * 0.019, 0.0075, "trim", 5)
        return out

    def fin(self):
        u = self.car.roof_end[0] - self.D.get("fin", 0.30)
        p = self.on(TOP, [(u, 0.0)])[0]
        g = np.linspace(0, 2 * np.pi, 14, endpoint=False)
        P = np.array([[(p[0] + 0.052 * t + (0.080 - 0.050 * t) * np.cos(a), (0.021 - 0.017 * t) * np.sin(a), p[2] - 0.022 + 0.068 * t - 0.012 * t * np.cos(a)) for a in g] for t in (0, 0.35, 0.7, 0.92, 1.0)])
        cap = Part(np.concatenate([P[-1], P[-1].mean(0)[None]]), None, np.stack([np.arange(14), (np.arange(14) + 1) % 14, np.full(14, 14)], -1), "gloss")
        return outward(grid(P, "gloss", wrap=True) + cap)

    def inner(self, i):
        """How far in the wheel housing ends."""
        return self.car.track()[i] - self.car.tw[i] / 2 - 0.070

    def wells(self):
        """Black liners in the wheel openings."""
        out = Part()
        for i in (0, 1):
            x, r = self.car.A[i], self.car.radii[i]
            a = np.radians(np.linspace(-24, 204, 15))                            # light as it is: thinning it out would drop it
            on, wide, less = (self.K.arch_at(i, a, m) for m in (0.0, 0.010, -0.010))
            y = SIDE.on(self.SK, on)[:, 1]
            y = np.where(np.isnan(y), np.nanmedian(y), y) - 0.034
            yi = self.inner(i)
            put = lambda q, v: np.stack([q[:, 0], np.broadcast_to(v, len(q)), q[:, 1]], -1)
            s = grid(np.stack([put(wide, yi), put(wide, y)], 0), "under")
            A, B, C = (s.P[s.F[:, j]] for j in range(3))
            if (np.cross(B - A, C - A) * ((A + B + C) / 3 - [x, 0, r]))[:, [0, 2]].sum() > 0:
                s.F, s.N = s.F[:, ::-1], -s.N
            w = Part(np.concatenate([put(wide, yi), [[x, yi, r]]]), None, np.stack([np.arange(14), np.arange(1, 15), np.full(14, 15)], -1), "under")
            out = out + s + facing(grid(np.stack([put(wide, y), put(less, y)], 0), "under"), (0, 1, 0)) + facing(w, (0, 1, 0))
        return out

    def exhaust(self, tips):
        out = Part()
        for y, z, r, back, flat in tips:
            end = float(self.on(REAR, [(y, z + r + 0.030)])[0, 0]) + back
            o = lathe([(r - 0.002, 0.26), (r, 0.02), (r, 0.003), (r - 0.002, 0.0), (r - 0.0045, 0.002), (r - 0.0055, 0.02)], 26, "exhaust", sharp=70)
            i = lathe([(r - 0.0055, 0.02), (r - 0.0065, 0.15), (0.0, 0.15)], 22, "gap", sharp=40)
            q = (o + i).moved(turn=[[0, -1, 0], [1, 0, 0], [0, 0, 1]])
            q.P = q.P * [1, 1 / flat, flat]
            out = out + q.moved(by=(end, y, z))
        return out

    def splitter(self, kind):
        """Front lip. 0: a small black edge. 1: a flat blade that stands out, with an upturned end."""
        c = self.car.spec["dims"]["clearance"]
        l = self.on(FRONT, np.stack([np.linspace(0, self.car.W / 2 - 0.13, 30), np.full(30, c + 0.080)], -1))
        l = l[~np.isnan(l).any(1) & (l[:, 0] < self.car.A0 - self.car.radii[0] - 0.05)]
        n = unit(self.SK.normal(l) * [1, 1, 0])
        out_, z, th = (0.010, c + 0.025, 0.016) if kind == 0 else (0.055, c + 0.003, 0.010)
        k = np.linspace(0, 1, len(l))
        lift = 0 * k if kind == 0 else 0.05 * smooth(0.86, 1.0, k)
        p, o = l * [1, 1, 0], 0 * k
        up = lambda v: np.stack([o, o, z + v], -1)
        g = grid(np.stack([p - n * 0.09 + up(th + lift), p + n * (out_ - 0.006) + up(th * 0.9 + lift), p + n * out_ + up(th * 0.55 + lift), p + n * (out_ - 0.004) + up(lift * 0.9), p - n * 0.09 + up(o)], 1), "trim" if kind == 0 else "gloss")
        return facing(g, (-1, 0, 0))

    # ------------------------------------------------------------ what stands on the body in every level
    def extruded(self, path, half, slot, sweep=0.0, drop=0.0, n=12):
        """A closed shape of the side outline drawn across the car, half of it; its end is closed."""
        c = soft([p[:2] for p in path], [p[2] if len(p) > 2 else 0 for p in path], closed=True, k=3)
        y = np.linspace(0, half, n)
        P = np.array([[(a - sweep * (v / half) ** 2, v, b - drop * (v / half) ** 3) for a, b in c] for v in y])
        m = len(c)
        g = grid(P, slot, wrap=True)
        axis = P.mean(1)
        g = away_from(g, np.concatenate([axis + (c[k] - c.mean(0))[None, [0, 0, 1]] * [0.7, 0, 0.0] for k in (c[:, 0].argmin(), c[:, 0].argmax())] + [axis]))
        end = Part(np.concatenate([P[-1], P[-1].mean(0)[None]]), None, np.stack([np.arange(m), (np.arange(m) + 1) % m, np.full(m, m)], -1), slot)
        return g + facing(end, (0, 1, 0))

    def rails(self, k=8):
        """Two bars along the roof, on feet."""
        r = self.D["rails"]
        (u0, u1), foot = r["u"], r.get("foot", 0.11)
        u = np.concatenate([u0 + foot * np.array([0, 0.3, 0.6, 1.0]), np.linspace(u0 + foot, u1 - foot, 7)[1:-1], u1 - foot * np.array([1.0, 0.6, 0.3, 0])])
        l = self.on(TOP, np.stack([u, r["y"] + r.get("bow", 0.02) * np.sin(np.pi * (u - u0) / (u1 - u0))], -1))
        l[:, 2] += (r.get("up", 0.036) + 0.012) * smooth(0, foot, np.minimum(u - u0, u1 - u)) - 0.012        # the bar keeps its height over the roof
        return tube(l, r.get("r", 0.015), r.get("slot", "rim"), k, flat=1.25, up=(0, 1, 0))

    def spare(self, n=40, plain=False):
        """The spare wheel on the tail, in a hard cover."""
        u0, u1, z, r = self.D["spare"]
        w = u1 - u0
        a = lathe([(0.0, w - 0.012), (r * 0.80, w - 0.018), (r, w - 0.065), (r, 0.02)], n, "trim", sharp=30) if plain else lathe([(0.0, w), (r * 0.55, w - 0.004), (r * 0.80, w - 0.020), (r * 0.86, w - 0.034), (r * 0.93, w - 0.030), (r - 0.012, w - 0.045), (r, w - 0.075), (r, 0.03), (r - 0.03, 0.0), (0.0, 0.0)], n, "trim", sharp=40)
        a.slot[np.hypot(a.P[:, 0], a.P[:, 2]) < r * 0.80 + 1e-4] = "paint"
        a = a.moved(turn=[[0, 1, 0], [-1, 0, 0], [0, 0, 1]], by=(u0, 0, z))
        return a if plain else a + box((u0 - 0.05, 0, z), (0.16, 0.24, 0.24), 0.02, "trim", 0)

    def extra(self, level):
        """(half of the car's extra shapes, shapes in the middle)."""
        D, h, m = self.D, Part(), Part()
        if D.get("rails"):
            h = h + self.rails((8, 6, 4, 4)[level])
        if D.get("spoiler"):
            s = D["spoiler"]
            h = h + self.extruded(s["path"], s["half"], s.get("slot", "gloss"), s.get("sweep", 0.05), s.get("drop", 0.01), (14, 8, 4, 3)[level])
        if D.get("spare"):
            m = m + self.spare((30, 26, 18, 12)[level], level > 0)
        return h, m

    def wing(self):
        """An after-market blade on two legs over the deck, matt: a shining one mirrors the road and is gone from a few meters on."""
        w = self.D["wing"]
        u, z, half = w["at"][0], w["at"][1], w["half"]
        y = np.linspace(0, half, 18)
        sec = [(-0.105, 0.004), (-0.090, 0.013), (-0.030, 0.017), (0.045, 0.012), (0.095, 0.022), (0.098, 0.018), (0.045, 0.002), (-0.040, -0.004), (-0.095, -0.003)]
        c = np.stack([u - 0.10 * (y / half) ** 2.2, y, z - 0.028 * (y / half) ** 3], -1)
        g = away_from(grid(np.array([[(p[0] + a, p[1], p[2] + b) for a, b in sec] for p in c]), "trim", wrap=True), np.concatenate([c + [k, 0, 0.006 + 0.004 * (k > 0.05)] for k in np.linspace(-0.09, 0.085, 8)]))
        end = box((c[-1][0], half + 0.004, c[-1][2] - 0.010), (0.235, 0.008, 0.090), 0.003, "trim", 0)
        yl = w.get("leg", 0.42)
        foot = float(self.on(TOP, [(u - 0.025, yl)])[0, 2])
        leg = box((u - 0.010, yl, (foot + z - 0.005) / 2), (0.085, 0.010, z - 0.005 - foot + 0.01), 0.004, "trim", 0).moved(fn=lambda p: p + np.stack([(z - 0.005 - p[:, 2]) * -0.35, 0 * p[:, 0], 0 * p[:, 0]], -1))
        return (g + end + leg + box((u - 0.055, yl, foot + 0.004), (0.120, 0.035, 0.010), 0.004, "trim", 0)).moved(fn=tipped(u, z, half))

    def tape(self):
        """Silver tape over a cracked bumper corner."""
        c, out = np.array(self.D["tape"]), Part()
        for a, b in (((-0.075, -0.030), (0.060, 0.055)), ((-0.020, 0.020), (-0.060, -0.060)), ((0.010, -0.030), (0.085, 0.0))):
            a, b = c + a, c + b
            t = unit(b - a)
            m = np.array([-t[1], t[0]]) * 0.024
            k = np.linspace(0, 1, 9)[:, None]
            l = a * (1 - k) + b * k
            P = np.stack([self.on(FRONT, l - m, 0.0012), self.on(FRONT, l, 0.0014), self.on(FRONT, l + m, 0.0012)], 1)
            uv = np.stack([np.repeat(k * 0.6, 3, 1), np.tile([0.505, 0.53, 0.56], (9, 1))], -1)
            out = out + facing(grid(P, "decal", uv=uv, layer=kit.LAYERS.index("signs")), (-1, 0, 0))
        return out

    def stickers(self, most=3):
        """Two on the last side glass and one on the tail, left side only."""
        out, L = Part(), kit.LAYERS.index("signs")
        (u, z), (y, zt) = self.D["stickers"]
        for view, c, w, h, b, a in ((SIDE, (u, z), 0.16, 0.080, (0.5, 0.25, 0.75, 0.375), 4), (SIDE, (u + 0.14, z - 0.005), 0.070, 0.070, (0.75, 0.25, 0.875, 0.375), 8), (REAR, (y, zt), 0.20, 0.050, (0.5, 0.375, 0.75, 0.4375), 0))[:most]:
            x, q = np.meshgrid(np.linspace(-w / 2, w / 2, 7), np.linspace(-h / 2, h / 2, 4), indexing="ij")
            r = np.radians(a)
            p = np.stack([c[0] + x * np.cos(r) - q * np.sin(r), c[1] + x * np.sin(r) + q * np.cos(r)], -1)
            P = self.on(view, p.reshape(-1, 2), 0.0008 if view is REAR else -0.0028).reshape(7, 4, 3)
            s = np.linspace(0, 1, 7)
            uv = np.stack(np.broadcast_arrays((b[0] + (b[2] - b[0]) * (s if view is SIDE else 1 - s))[:, None], (b[3] - (b[3] - b[1]) * np.linspace(0, 1, 4))[None]), -1)
            out = out + facing(grid(P, "decal", uv=uv, layer=L), self.SK.normal(P[3, 1][None])[0])
        return out.set(tag=STICKER)

    def duck(self):
        """A lip that turns up at the end of the lid, in body color, low toward its ends."""
        d = self.d
        v = np.unique(d.F[d.label == "trunk"])
        v = v[d.N[v][:, 2] > 0.55]
        P = d.P[v]
        half = P[:, 1].max() - 0.015
        y = np.linspace(0, half, 15)
        end = np.array([P[abs(P[:, 1] - b) < 0.03, 0].max() for b in y]) - 0.012
        end = soft(np.stack([y, end], -1), 0.05)
        end = np.interp(y, end[:, 0], end[:, 1])
        k = 1 - 0.92 * smooth(0.55, 1.0, y / half)
        rows = []
        for a, h in ((-0.150, 0.0008), (-0.105, 0.006), (-0.060, 0.021), (-0.022, 0.044), (0.004, 0.058), (0.010, 0.055), (0.006, 0.030), (-0.010, -0.004)):
            p = self.on(TOP, np.stack([end + min(a, -0.004), y], -1))
            rows.append(np.stack([end + a, y, p[:, 2] + h * (k if h > 0.001 else 1)], -1))
        return facing(grid(np.array(rows), "paint"), (0, 0, 1))

    # ------------------------------------------------------------ inside
    def cabin(self):
        d, car, D = self.d, self.car, self.D
        c = d.P[d.F].mean(1)
        belt = car.belt_line(np.clip(c[:, 0], car.cowl[0], car.foot[0]))
        end = D.get("cabin_end", car.foot[0] + 0.02)
        b0 = D["pillars"][0][0] + 0.05

        def lifted(m, fn):
            F = d.F[m]
            use, inv = np.unique(F, return_inverse=True)
            return fn(d.P[use], d.N[use]), d.N[use], inv.reshape(-1, 3)
        P, N, F = lifted(np.isin(d.label, PAINT + ["seal", "frit_side", "frit_shield", "frit_back", "pillar", "black"]) & (c[:, 2] > belt + 0.030) & (c[:, 0] < end) & (c[:, 0] > car.cowl[0]), lambda p, n: p - n * 0.030)
        lin = Part(P, N, F, "liner").flipped()
        yi = float(self.on(SIDE, [(b0 + 0.3, float(car.belt_line(b0 + 0.3)) - 0.02)])[0, 1]) - 0.090
        self.yi = yi
        P, N, F = lifted(np.isin(d.label, PAINT) & (c[:, 0] > b0) & (c[:, 0] < end) & (c[:, 2] > self.floor + 0.10) & (c[:, 2] <= belt - 0.02) & (d.face_n[:, 1] > 0.3), lambda p, n: p * [1, 0, 1] + [0, yi, 0])
        half = lin + Part(P, None, F[:, ::-1], "plastic")
        T, S = self.steer - STEER0, self.hip - SEAT0
        w = yi / 0.690
        yy = np.linspace(-0.665, 0.665, 21) * w
        prof = kit.spline([(1.500, 0.882), (1.660, 0.898), (1.800, 0.900), (1.880, 0.886), (1.912, 0.850), (1.900, 0.790), (1.862, 0.735), (1.835, 0.660), (1.800, 0.520), (1.620, 0.470)], 26)
        a0 = car.cowl[0] - 0.02
        prof[:, 0] = a0 + (prof[:, 0] - 1.500) * (1.912 + T[0] - a0) / 0.412
        prof[:, 1] += T[2]
        yd = self.steer[1]
        hump = lambda v: np.exp(-((v - yd) / 0.17) ** 4)
        P = np.array([[(a + 0.035 * hump(v) * smooth(0.80, 0.87, b - T[2]) - 0.05 * (abs(v) / yy[-1]) ** 4, v, b + 0.030 * hump(v) * smooth(0.84, 0.90, b - T[2]) * smooth(a0 + 0.15, a0 + 0.4, a)) for v in yy] for a, b in prof])
        dash = grid(P, "plastic")
        if dash.N[len(yy) * 8, 2] < 0:
            dash = dash.flipped()
        tilt, rt = unit([0.30, 0, 1.0]), np.array([0, -1.0, 0])
        four = lambda c0, hw, hh: [c0 + rt * a * hw + tilt * b * hh for a, b in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        big = D.get("screen", (0.118, 0.058))
        cluster = kit.sign("cluster", four(np.array([1.934, 0, 0.866]) + T + [0, yd, 0], 0.150, 0.052))
        hood = tube([(1.955 + T[0], yd + 0.178 * np.cos(a), 0.855 + T[2] + 0.068 * np.sin(a)) for a in np.linspace(0.05, np.pi - 0.05, 13)], 0.012, "plastic", 6, flat=2.2, up=(1, 0, 0))
        screen = kit.sign("screen", four(np.array([1.926, 0, 0.858 + big[1] - 0.058]) + T, *big)) + box(np.array([1.912, 0, 0.858 + big[1] - 0.058]) + T * [1, 0, 1], (0.022, 2 * big[0] + 0.016, 2 * big[1] + 0.016), 0.008, "gloss", 1)
        vents = join([kit.sign("vent", four(np.array([1.918, s * w, 0.800]) + T, 0.060, 0.024)) for s in (0.0, 0.565, -0.565)])
        Q = S * [1, 0, 1]
        console = box((2.24, 0, 0.36), (1.10, 0.215, 0.30), 0.045, "plastic", 2).moved(fn=lambda p: p + np.stack([0 * p[:, 0], 0 * p[:, 0], np.where(p[:, 2] > 0.4, 0.10 * smooth(2.05, 1.80, p[:, 0]) + 0.045 * smooth(2.45, 2.52, p[:, 0]), 0)], -1)).moved(by=Q)
        lever = tube([(2.13, 0.0, 0.50), (2.118, 0.0, 0.585)], 0.009, "chrome", 6).moved(by=Q) + box(np.array((2.116, 0, 0.605)) + Q, (0.046, 0.046, 0.052), 0.021, "plastic", 2)
        f = self.floor
        ws = yi + 0.01
        y5 = np.linspace(-ws, ws, 5)
        back = D["rows"][-1] + 0.35 if D["rows"] else self.hip[0] + 0.42
        front = car.cowl[0] + 0.02
        floor = facing(grid(np.array([[(a, v, f + e) for v in y5] for a, e in ((front, 0.14), (front + 0.28, 0.0), (self.hip[0], 0.0), (back, 0.0))]), "carpet"), (0, 0, 1))
        wall = facing(grid(np.array([[(front + 0.02, v, b) for v in y5[::2]] for b in (f - 0.02, car.cowl[1] - 0.12)]), "carpet"), (1, 0, 0))
        rear = Part()
        for u in D["rows"]:
            for s in (-1, 1):
                a = kit.loft(kit.spline([(2.86, 0.40), (3.02, 0.420), (3.20, 0.395)], 7), 0.235, 0.12, "cloth", side=0.03)
                b = kit.loft(kit.spline([(3.17, 0.42), (3.28, 0.62), (3.36, 0.815), (3.375, 0.86)], 8), [0.24] * 6 + [0.21, 0.16], 0.11, "cloth", side=0.03)
                h = box((3.40, 0, 0.925), (0.075, 0.23, 0.13), 0.035, "cloth", 1) if D.get("doors", 4) == 4 else Part()
                rear = rear + (a + b + h).moved(by=(u - 3.02, s * 0.285 * w, self.hip[2] + D.get("rear_up", 0.02) - 0.42))
        # behind the last seats: a shelf under the rear glass, or the cover over the trunk
        z = float(car.belt_line(back))
        if D.get("trunk"):
            shelf = [(back - 0.02, z - 0.055), (back + 0.08, z - 0.030), (car.foot[0], car.foot[1] - 0.045)]
        else:
            shelf = [(back - 0.01, f), (back, z - 0.10), (back + 0.02, z - 0.085), (D.get("cover_to", car.foot[0] + 0.02), z - 0.080)]
        shelf = facing(grid(np.array([[(a, v, b) for v in np.linspace(-yi, yi, 7)] for a, b in shelf]), "carpet"), (0, 0, 1))
        m = np.array([*car.header]) + [0.13, -0.115]
        look = box((m[0], 0, m[1]), (0.018, 0.215, 0.062), 0.009, "plastic", 1) + tube([(m[0], 0, m[1] + 0.02), (m[0] + 0.01, 0, m[1] + 0.09)], 0.006, "plastic", 5)
        glass = Part(np.array([(m[0] + 0.0095, a, m[1] + b) for a, b in ((-0.098, -0.027), (0.098, -0.027), (0.098, 0.027), (-0.098, 0.027))]), None, [[0, 1, 2], [0, 2, 3]], "mirror")
        return kit.layered(self.tuck(half.both() + dash + cluster + hood + screen + vents + console + lever + floor + wall + rear + shelf + look + glass))

    def door(self):
        """The left front door, closed: outer skin with its edges, glass, mirror, handle and the card inside."""
        d, car = self.d, self.car
        skin = panel(d, "door", "paint", self.edge).set(tag=2)
        glass, frit = self.split_side(True)
        seal = panel(d, "seal", self.D.get("seal", "gloss"), lambda o: (0.0010, 0.009, None, None) if o.startswith(("glass", "frit", "pillar")) else None)
        frit = frit + faces(seal, self.door_seal(seal))
        c = d.P[d.F].mean(1)
        a, b = self.K.shuts[0], self.K.shuts[1]
        u0, u1 = float(a[-1, 0]), float(b[-1, 0])
        m = (d.label == "door") & (c[:, 2] > self.floor + 0.02)
        F = d.F[m]
        use, inv = np.unique(F, return_inverse=True)
        P = d.P[use].copy()
        belt = float(car.belt_line((u0 + u1) / 2))
        P[:, 1] = self.yi - 0.012 * smooth(belt - 0.30, belt - 0.02, P[:, 2]) + 0.022 * smooth(self.floor + 0.28, self.floor + 0.08, P[:, 2])
        card = Part(P, None, inv.reshape(-1, 3)[:, ::-1], "plastic")
        S, y = self.hip - SEAT0, self.yi - 0.690
        rest = box(np.array((2.30, 0.655 + y, 0.600)) + S * [1, 0, 1], (0.56, 0.075, 0.050), 0.022, "cloth", 2)
        pull = tube(np.array([(2.06, 0.668, 0.665), (2.10, 0.640, 0.690), (2.22, 0.640, 0.705), (2.27, 0.668, 0.700)]) + S * [1, 0, 1] + [0, y, 0], 0.010, "chrome", 6)
        t = np.linspace(u0 + 0.01, u1 - 0.02, 14)
        cap = self.on(SIDE, np.stack([t, car.belt_line(t) - 0.004], -1), -0.012)
        sill = facing(grid(np.stack([cap, cap * [1, 0, 1] + [0, self.yi - 0.018, -0.012]], 1), "plastic"), (0, 0, 1))
        foot = max(self.floor, self.K.z0) + 0.02
        z = np.linspace(foot, float(car.belt_line(u1)) - 0.012, 10)
        # the ends of the door between its skin and the card: seen as soon as it is open
        for w, way in ((np.stack([np.interp(z, *b[np.argsort(b[:, 1])].T[::-1]) - 0.010, z], -1), (1, 0, 0)), (np.stack([np.linspace(u0 + 0.02, u1 - 0.02, 8), np.full(8, foot + 0.01)], -1), (0, 0, -1))):
            q = self.on(SIDE, w, -0.004)
            skin = skin + facing(grid(np.stack([q, q * [1, 0, 1] + [0, self.yi - 0.010, 0]], 1), "paint").set(tag=2), way)
        speaker = lathe([(0.0, 0.006), (0.075, 0.004), (0.082, 0.0)], 24, "trim", sharp=60).moved(turn=[[1, 0, 0], [0, -1, 0], [0, 0, 1]], by=(self.hip[0] - 0.68, self.yi + 0.018, self.floor + 0.145))
        return skin + frit, self.mirror(), self.handle(0).set(tag=2) + kit.layered(self.tuck(card + rest + pull + sill + speaker)), glass

    # ------------------------------------------------------------ the whole car
    def assemble(self):
        """{node: {"solid": [(Part, triangles)], "pane": (Part, triangles), "at": pivot}}; below 0: half the car, mirrored after it is thinned out."""
        D, L = self.D, kit.layered
        body, trim, frit, glass = self.shell()
        hl, hc = self.head()
        tl, tc = self.tail()
        rs, rc = self.reflector()
        pf, pl = self.plate()
        cab = self.cabin()
        ds, dm, dc, dp = self.door()
        half, mid = self.extra(0)
        rest = join([self.handle(i) for i in range(1, len(D["handles"]))])
        g = {"skin": 2950, "trim": 2120, "lamps": 950, "small": 650, "one": 700, "extra": 200, "cabin": 1600, "door": 1200, "mirror": 480, "card": 440, **D.get("goals", {})}
        badges, own = self.badges(), None
        if self.lid is not None and self.lid.kind == "front":            # a badge that sits on the hood goes up with it
            c = badges.P[badges.F].mean(1)
            at = self.d.P[self.d.F].mean(1)
            near = np.array([self.opens[((at - q) ** 2).sum(1).argmin()] for q in np.abs(c)]) & (c[:, 0] < self.car.L / 2)
            on = near if near.mean() > 0.3 else np.zeros(len(c), bool)
            own, badges = faces(badges, on), faces(badges, ~on)
        if self.lid is not None:
            g["skin"] -= 330
        solid = [(L(body), -g["skin"]), (L(trim + frit + pf + pick(self.d, "under", "under")), -g["trim"]), (L(hl + tl + rs), -g["lamps"]), (L(self.face() + rest), -g["small"]), (L(pl + badges + self.wipers()), g["one"]), (self.wells(), -150)]
        if D.get("fin", 0.30):
            solid.append((self.fin(), 126))
        if len(half.F):
            solid.append((L(half), -g["extra"]))
        if len(mid.F):
            solid.append((L(mid), 700))
        nodes = {"body": dict(solid=solid, pane=(glass + hc + tc + rc, -640)), "cabin": dict(solid=[(cab, g["cabin"])]),
                 "door_L": dict(solid=[(L(ds), g["door"]), (L(dm), g["mirror"]), (L(dc), g["card"])], pane=(dp, 160), at=np.array([self.K.shuts[0][:, 0].min() + 0.06, self.car.W / 2 - 0.15, self.car.belt_line(self.K.shuts[0][-1, 0]) - 0.4])),
                 "steering": dict(solid=[(L(kit.steering(self.car.spec["make"])).moved(turn=rot("y", 22), by=self.steer), 620)], at=self.steer)}
        for k, s in (("seat_L", 1), ("seat_R", -1)):
            nodes[k] = dict(solid=[(L(kit.seat()).moved(by=self.hip * [1, s, 1]), 620)], at=self.hip * [1, s, 1])
        if D.get("tips"):
            nodes["exhaust_stock"] = dict(solid=[(self.exhaust(D["tips"]).both(), 130 * 2 * len(D["tips"]))])
        if D.get("tips_quad"):
            nodes["exhaust_quad"] = dict(solid=[(self.exhaust(D["tips_quad"]).both(), 520)])
        if D.get("lip_stock"):
            nodes["lip_stock"] = dict(solid=[(L(self.splitter(0).both()), 200)])
        if D.get("lip_blade"):
            nodes["lip_blade"] = dict(solid=[(L(self.splitter(1).both()), 360)])
        if D.get("wing"):
            nodes["spoiler_wing"] = dict(solid=[(self.wing().both(), 420)])
        if D.get("duck"):
            nodes["spoiler_duck"] = dict(solid=[(self.duck().both(), 220)])
        if self.lid is not None:
            nodes.update(self.lid.nodes(self.lid_skin, own))
        if D.get("tape"):
            nodes["tape"] = dict(solid=[(self.tape(), 80)])
        if D.get("stickers"):
            nodes["stickers"] = dict(solid=[(self.stickers(), 80)])
            nodes["sticker_one"] = dict(solid=[(self.stickers(1), 24)])
        return nodes

    STOCK = ["body", "cabin", "door_L", "door_R", "seat_L", "seat_R", "steering", "exhaust_stock", "lip_stock"]

    def far(self, level):
        """The closed car for a few meters and more: no turned edges, gaps as dark lines, then not even those."""
        d = self.far_skin(level)[0]
        slot = {"gap": "gap", "under": "under", "seal": "gloss", "head_seal": "gap", "tail_seal": "gap", "frit_side": "gloss", "frit_shield": "gloss", "frit_back": "gloss", "pillar": self.D.get("pillar", "gloss"), "plate": self.D["plate"].get("slot", "paint"), "reflector": "led_red",
                "head": "gloss", "tail": "gloss", "glass_side": "glass", "glass_shield": "glass", "glass_back": "glass", "slit": "gap", **FLUSH, "cowl": "trim"}
        slot.update({k: o.get("far%d" % level, o.get("far", "under" if o.get("fill", "mesh") == "mesh" else o["fill"])) for k, o in self.K.open.items()})
        if level == 3:                                                  # the black border costs more than it shows, the pillar stays
            slot.update(frit_side="glass", frit_shield="glass", frit_back="glass")
        out = Part()
        for k in sorted(set(d.label)):
            if k == "well" or k == "bed" or (k == "slit" and level < 3):
                q = pick(d, k, "trim" if k == "bed" else "under")                              # a black wall behind the wheel, the floor of the bed
                use = np.unique(d.F[d.label == k])
                rim = np.isin(use, np.unique(d.F[d.label != k]))
                if k == "well":
                    yi = np.where(q.P[:, 0] < self.car.L / 2, self.inner(0), self.inner(1)) + 0.04
                    q.P[:, 1] = np.where(rim, q.P[:, 1], np.minimum(q.P[:, 1], yi))
                elif k == "bed":
                    q.P[:, 2] = np.where(rim, q.P[:, 2], q.P[:, 2] - self.D["bed_deep"])
                    q.N = Part(q.P, None, q.F).N
                else:
                    q.P = np.where(rim[:, None], q.P, q.P - q.N * 0.08)
                out = out + q
                continue
            s = "paint" if k in self.handles or (level >= 2 and k == "gap") else slot.get(k, "paint")
            p = pick(d, k, s)
            p.tag[:] = TAGS.get(k, 0)
            out = out + p
        out.layer[out.slot == "paint"] = 1                              # the baked correction belongs to the near model
        return out

    def far_skin(self, level):
        """The skin of a lighter level, and the narrow strips that lie on it."""
        return (self.d, Part()) if level == 1 else far_strips(self.d, level, self.D.get("pillar", "gloss"), {**{k: FLUSH[k] for k in ("clad", "black", "chrome")}, **({"slit": "under", "sill": "trim"} if level == 3 else {})})

    def far_lights(self, level):
        """The bands of light lie on the dark lamps as flat strips, so a car is known by its lamps far away."""
        n, w, out_ = ((14, 0.008, 0.020), (7, 0.011, 0.030), (3, 0.016, 0.040))[level - 1]
        out = Part()
        for items, polys, view, slot, way in ((self.D["head"], self.K.head, self.K.lamp, "led_white", self.IN_LAMP), (self.D["tail_lamp"], self.K.tail, self.K.back, "led_red", self.IN_TAIL)):
            for h, poly in zip(items, polys):
                for b in h.get("bands", []):
                    if b.get("slot", slot) != slot or (level == 3 and b.get("minor")):
                        continue
                    line = self.band_line(view, poly, h, b, way)
                    l = line[corners(line, n)] - way * out_
                    m = unit(np.cross(unit(np.gradient(l, axis=0)), way)) * max(w, b.get("half", 0) * (1, 1.2, 1.5)[level - 1])
                    g = grid(np.stack([l - m, l + m], 1), slot)
                    A, B, C = (g.P[g.F[:, j]] for j in range(3))
                    bad = np.cross(B - A, C - A) @ way > 0
                    g.F[bad] = g.F[bad][:, ::-1]
                    g.N[:] = -way
                    out = out + g
        return out

    def far_small(self, level):
        """[(Part, triangles, half of the car?)]: mirrors, fin, exhaust and whatever else the outline needs."""
        half, mid = self.extra(level)
        out = [(self.mirror(), (110, 40, 16)[level - 1], True)]
        flat = self.far_skin(level)[1]
        if len(flat.F):
            out.append((flat, len(flat.F), True))
        if level < 3:
            z = float(np.mean([p[1] for p in self.D["plate"]["pts"]])) - 0.002
            out.append((kit.flat_plate(self.on(REAR, [(0, z)])[0], self.SK.normal(self.on(REAR, [(0.02, z)]))[0], 0.003 * level), (8, 2)[level - 1], False))
        if level == 1:
            out.append((self.badges(), 220, False))
            bars = [self.bar(*q[:4], -0.003, 0.004, 5) for o in self.D["openings"] for q in o.get("bars", [])]       # the grille stays a grille
            if bars:
                out.append((join(bars), 16 * len(bars), True))
        if level > 1:                                                      # one flat black shape instead of teeth of the body's few triangles
            for o in self.D["openings"]:
                if o.get("flat") or (level == 3 and o["label"] in self.D.get("far_grille", ())):
                    p = np.array([(max(y, 0.0), z) for y, z in o["pts"]], float)
                    if o.get("flat"):                                      # it bends round the corner: three strips
                        k = np.linspace(0.04, 0.96, 4)[:, None]
                        q = self.on(FRONT, np.concatenate([p[0] * (1 - k) + p[1] * k, p[3] * (1 - k) + p[2] * k]), 0.010 + 0.022 * (level - 1)).reshape(2, 4, 3)
                        out.append((facing(grid(q, "gloss"), (-1, 0, 0)), 6, True))
                        continue
                    P = self.on(FRONT, p) - [0.012, 0, 0]
                    n = len(P)
                    out.append((facing(Part(P, None, np.array([(0, i, i + 1) for i in range(1, n - 1)]), "gloss"), (-1, 0, 0)), n, True))
        if self.lid is not None:
            out += self.lid.far_small(level)
        if len(half.F):
            out.append((half, {1: 120, 3: min(len(half.F), 72)}.get(level, len(half.F)), True))
        if len(mid.F):
            out.append((mid, len(mid.F), False))
        if level == 1:
            if self.D.get("fin", 0.30):
                out.append((self.fin(), 50, False))
            if self.D.get("tips"):
                out.append((self.exhaust(self.D["tips"]).both(), 110, False))
            if self.D.get("lip_stock"):
                out.append((self.splitter(0).both(), 110, False))
        return [(p if hasattr(p, "light") else kit.layered(p), n, h) for p, n, h in out]
