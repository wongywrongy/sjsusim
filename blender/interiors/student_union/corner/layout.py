"""What stands on the floor of Union Square: tables, seats, lines, clutter. Everything by seed, on a 10 cm grid that knows what is
taken and what has to stay clear. Every seat gets an id made of its block, row, table and place, so it stays when others change."""
import math
import zlib

import numpy as np

from .. import facts as F

CELL = 0.1
U0, V0, U1, V1 = -73.0, -20.0, -19.0, 25.0


# Places without a chair (or a table): with it there nobody could walk between the tables (labs/interiors/corner.test.ts).
GONE = {"sq.b.r22"}


class Hall:
    def __init__(self, B, h, room="square", seed=404, area=(U0, V0, U1, V1)):
        self.B, self.h, self.room = B, h, room
        U0, V0, U1, V1 = self.area = area
        self.rng = np.random.default_rng(seed)
        n = (int((U1 - U0) / CELL), int((V1 - V0) / CELL))
        self.keep = np.zeros(n, bool)                        # nothing may stand here
        self.taken = np.zeros(n, bool)                       # something does, chairs included
        self.solid = np.zeros(n, bool)                       # what stops a body
        u, v = U0 + (np.arange(n[0]) + 0.5) * CELL, V0 + (np.arange(n[1]) + 0.5) * CELL
        self.uu, self.vv = np.meshgrid(u, v, indexing="ij")
        self.seats, self.tables, self.lines, self.services = 0, [], [], []
        self.marks = []

    # ---- the grid
    def box(self, u, v, w, d, yaw=0.0):
        a = math.radians(yaw)
        x, y = self.uu - u, self.vv - v
        p, q = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
        return (abs(p) <= w / 2) & (abs(q) <= d / 2)

    def clear(self, u0, v0, u1, v1):
        self.keep |= (self.uu >= u0) & (self.uu <= u1) & (self.vv >= v0) & (self.vv <= v1)

    def path(self, pts, r):
        for (a, b), (c, d) in zip(pts, pts[1:]):
            L2 = (c - a) ** 2 + (d - b) ** 2
            t = np.clip(((self.uu - a) * (c - a) + (self.vv - b) * (d - b)) / max(L2, 1e-9), 0, 1)
            self.keep |= np.hypot(self.uu - a - t * (c - a), self.vv - b - t * (d - b)) < r

    def fits(self, m):
        return m.any() and not (m & (self.keep | self.taken)).any()

    def stand(self, u, v, w, d, yaw=0.0):
        """Marks something as standing there without asking."""
        m = self.box(u, v, w, d, yaw)
        self.taken |= m
        self.solid |= m

    def put(self, item, u, v, w, d, yaw=0.0, tint=None, h=None, force=False):
        m = self.box(u, v, w, d, yaw)
        if not force and not self.fits(m):
            return False
        self.taken |= m
        self.solid |= m
        self.B.prop(item, u, v, self.h if h is None else h, yaw, tint)
        return True

    # ---- seats
    def seat(self, id, u, v, yaw, feet, height, of):
        a = math.radians(yaw)
        s = dict(id=id, kind="seat", p=[u + feet[0] * math.cos(a) - feet[1] * math.sin(a), v + feet[0] * math.sin(a) + feet[1] * math.cos(a), self.h], yawDeg=yaw % 360, room=self.room, seat=height, of=of,
                 at=[u, v])
        self.B.spots.append(s)
        self.seats += 1

    def table(self, id, kind, u, v, yaw=0.0, chair="ply", tint=0, seats=None, top=None, calm=False, mix=0.0, ends=False):
        """One table with its chairs. kind: rect, sq, round, comm. False when there is no room for it."""
        g = np.random.default_rng(zlib.crc32(id.encode()))    # its own dice, so that a table stays as it is when others change
        dims = dict(rect=(1.2, 0.72, 0.742), sq=(0.72, 0.72, 0.742), round=(1.07, 1.07, 0.742), comm=(2.4, 0.8, 1.05))[kind]
        w, d, z = dims
        reach = 0.26 if kind != "comm" else 0.24
        if kind == "round":
            n = seats or 4
            places = [(math.cos(2 * math.pi * i / n) * (0.535 + reach), math.sin(2 * math.pi * i / n) * (0.535 + reach), 360 * i / n + 180) for i in range(n)]
            foot = np.hypot(self.uu - u, self.vv - v) < 1.0
        elif kind == "sq":
            places = [(-(w / 2 + reach), 0, 0), (w / 2 + reach, 0, 180)] + ([(0, d / 2 + reach, 270), (0, -d / 2 - reach, 90)] if seats == 4 else [])
            foot = self.box(u, v, 1.62, 0.76 if seats != 4 else 1.62, yaw)
        else:
            per = 4 if kind == "comm" else 2
            xs = [(-w / 2 + w * (i + 0.5) / per) for i in range(per)]
            places = [(x, d / 2 + reach, 270) for x in xs] + [(x, -d / 2 - reach, 90) for x in xs]
            if ends:
                places += [(w / 2 + reach + 0.02, 0, 180)]
            foot = self.box(u, v, w + (0.7 if ends else 0.02), d + 2 * (reach + 0.24), yaw)
        if id in GONE or not self.fits(foot):
            return False
        self.taken |= foot
        self.solid |= self.box(u, v, w - 0.04, d - 0.04, yaw)
        self.B.prop("fc_table_" + kind, u, v, self.h, yaw, None if kind == "comm" else (top if top is not None else int(g.integers(2)) * 2))
        a = math.radians(yaw)
        P = lambda x, y: (u + x * math.cos(a) - y * math.sin(a), v + x * math.sin(a) + y * math.cos(a))
        T = dict(id=id, kind=kind, u=u, v=v, yaw=yaw, z=z, w=w, d=d, P=P, chairs=[])
        for i, (x, y, face) in enumerate(places):
            c, t = chair, tint
            if g.random() < mix:                             # somebody carried another one over
                c, t = [("ply", 1), ("poly", int(g.integers(6))), ("metal", int(g.integers(5)))][int(g.integers(3))] if chair != "stool" else (chair, tint)
            r = g.random()
            back = 0.0 if calm else float(g.normal(0.03, 0.03)) + (0.13 if r < 0.10 else -0.06 if r > 0.72 else 0.0)
            turn = 0.0 if calm else float(g.normal(0, 5)) + (float(g.choice([-28, 24, 35])) if r < 0.10 else 0)
            f = math.radians(face)
            slide = 0.0 if calm else float(g.normal(0, 0.02))
            q = P(x - math.cos(f) * back - math.sin(f) * slide, y - math.sin(f) * back + math.cos(f) * slide)
            cy = yaw + face + turn
            if "%s.s%d" % (id, i + 1) in GONE:
                continue
            self.B.prop("fc_stool" if c == "stool" else "fc_chair_" + c, *q, self.h, cy, t)
            self.solid |= self.box(*q, 0.42, 0.40, cy)
            self.seat("%s.s%d" % (id, i + 1), *q, cy, (-0.46, 0.0) if kind != "sq" else (-0.42, 0.0), 0.76 if c == "stool" else 0.45, id)
            T["chairs"].append((*q, cy, c))
            if r < 0.10:
                self.marks.append(("m.arc%d" % (1 + i % 2), *q, 0.55, 0.55, cy))
        self.tables.append(T)
        return T

    def booth(self, id, u, v, yaw=0.0, tint=0, top=1, first=True, last=True):
        """Two benches facing each other over a table; the benches run along x, the wall side is -x."""
        a = math.radians(yaw)
        P = lambda x, y: (u + x * math.cos(a) - y * math.sin(a), v + x * math.sin(a) + y * math.cos(a))
        foot = self.box(u, v, 1.26, 1.98, yaw)
        if not self.fits(foot):
            return False
        self.taken |= foot
        self.solid |= foot
        self.B.prop("fc_table_booth", u, v, self.h, yaw, top)
        T = dict(id=id, kind="booth", u=u, v=v, yaw=yaw, z=0.745, w=1.2, d=0.68, P=P, chairs=[])
        for k, (y, f) in enumerate(((-0.70, 90), (0.70, -90))):
            q = P(0, y)
            self.B.prop("fc_booth", *q, self.h, yaw + f, tint)
            for j, x in enumerate((0.3, -0.3)):
                s = P(x, y)
                e = P(0.98, y * 0.55)
                self.B.spots.append(dict(id="%s.s%d" % (id, 1 + 2 * k + j), kind="seat", p=[*e, self.h], yawDeg=(yaw + f) % 360, room=self.room, seat=0.47, of=id, at=list(s)))
                self.seats += 1
        self.tables.append(T)
        return T

    # ---- what lies on them
    def things(self, T, what):
        """Puts clutter on a table. what: fresh, left, study, date, bare, set"""
        g, B, P, z, yaw = self.rng, self.B, T["P"], self.h + T["z"], T["yaw"]
        w, d = T["w"], T["d"]
        put = lambda item, x, y, r=0.0, t=None: B.prop(item, *P(x, y), z, yaw + r, t)
        j = lambda s=0.03: float(g.normal(0, s))
        long = T["kind"] in ("rect", "comm", "booth")
        side = lambda i: ((-0.30 if i % 2 else 0.30) * (w / 1.2) if long else 0.0, (0.17 if i // 2 % 2 else -0.17), (90 if i // 2 % 2 == 0 else 270)) if long else (0.20 * math.cos(math.pi / 2 * i), 0.20 * math.sin(math.pi / 2 * i), 180 + 90 * i)
        if T["kind"] != "comm":
            c = (0.0, 0.0) if not long else (0.0 + j(), 0.05 + j(0.02))
            if g.random() < 0.72:
                put("fc_napkins", c[0] + (0.02 if long else 0.0), c[1], float(g.integers(0, 360)))
            if g.random() < 0.45:
                put("fc_sauces", c[0] - 0.13, c[1] + 0.02, float(g.integers(0, 360)))
        if what == "bare":
            return
        cups = ("fc_cup_soda", "fc_cup_coffee", "fc_cup_boba")
        if what in ("left", "fresh", "date"):
            for i in ([0] if what == "left" else [0, 2] if what == "date" else [0, 3]):
                x, y, r = side(i)
                t = "fc_tray_done" if what == "left" else ("fc_tray_burger", "fc_tray_bowl")[int(g.integers(2))]
                put(t, x + j(), y + j(0.01), r + j(6) , int(g.integers(4)))
                if what != "left" or g.random() < 0.5:
                    put(cups[int(g.integers(3))], x + 0.22 * (1 if g.random() < 0.5 else -1), y * 0.5)
            if g.random() < 0.4:
                x, y, r = side(1)
                put("fc_clam", x + j(), y, r + j(12))
        else:                                               # studying, or not
            x, y, r = side(0)
            put("fc_laptop_" + "abc"[int(g.integers(3))], x + j(), y + j(0.01), r + 180 + j(5), int(g.integers(3)))
            put(cups[int(g.integers(1, 3))], x + 0.24, y * 0.3)
            if g.random() < 0.6:
                put("fc_phone", x - 0.22, y, float(g.integers(0, 90)))
            if g.random() < 0.6:
                x, y, r = side(1)
                put("fc_books" if g.random() < 0.5 else "fc_notebook", x + j(), y, r + j(12))
            if g.random() < 0.35:
                put("fc_bottle", 0.05, 0.12, 0, int(g.integers(5)))
        if g.random() < 0.18:
            put("fc_number", 0.12 + j(), -0.02, float(g.integers(360)), int(g.integers(3)))
        if T["chairs"] and what in ("study", "date", "fresh"):
            c = T["chairs"][0]
            if c[3] != "stool" and g.random() < 0.6:
                self.jacket(c)
            if len(T["chairs"]) > 1 and g.random() < 0.6:
                c = T["chairs"][1]
                a = math.radians(c[2])
                if g.random() < 0.5 and c[3] != "stool":      # bag on the seat
                    B.prop("fc_backpack", c[0] + 0.02 * math.cos(a), c[1] + 0.02 * math.sin(a), self.h + 0.455, c[2] + float(g.normal(0, 12)), int(g.integers(6)))
                else:
                    B.prop("fc_backpack" if g.random() < 0.6 else "fc_tote", c[0] + 0.05 * math.cos(a) - 0.33 * math.sin(a), c[1] + 0.05 * math.sin(a) + 0.33 * math.cos(a), self.h, float(g.integers(360)), int(g.integers(3)))

    def jacket(self, c):
        self.B.prop("fc_jacket", c[0], c[1], self.h, c[2], int(self.rng.integers(7)))

    # ---- lines
    def line(self, id, order, pts, n, room=None, gap=0.75, width=0.45, stand=None):
        """The order point and the people behind it along a path, 0.75 m apart, each looking at the back in front."""
        B, h = self.B, self.h
        room = room or self.room
        u, v, yaw = order
        B.spot(id, "order", u, v, yaw, room, h)
        self.path([(u, v)] + list(pts), width)
        pts = [(u, v)] + [tuple(p) for p in pts]
        L = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
        def at(s):
            for a, b, l in zip(pts, pts[1:], L):
                if s <= l or (a, b) == (pts[-2], pts[-1]):
                    t = min(1, s / l)
                    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                s -= l
        n = min(n, int(sum(L) / gap))
        last = (u, v)
        for i in range(1, n + 1):
            p = at(gap * i)
            B.spot("%s.%d" % (id, i), "queue", *p, math.degrees(math.atan2(last[1] - p[1], last[0] - p[0])), room, h, of=id, n=i)
            last = p
        self.lines.append((id, n))
        return n

    def belts(self, u, v0, v1, tint=0):
        """Posts 1.2 m apart with belts between them."""
        n = max(1, round(abs(v1 - v0) / 1.2))
        for i in range(n + 1):
            v = v0 + 1.2 * i
            self.B.prop("fc_post", u, v, self.h, 0)
            self.stand(u, v, 0.14, 0.14)
            if i < n:
                self.B.prop("fc_belt", u, v, self.h, 90, tint)
                self.stand(u, v + 0.6, 0.06, 1.2)

    # ---- marks on the floor
    def mark(self, name, u, v, w, d, yaw=0.0, h=None):
        from ...kit import signs
        a = math.radians(yaw)
        z = (self.h if h is None else h) + 0.002
        q = [(u + x * math.cos(a) - y * math.sin(a), v + x * math.sin(a) + y * math.cos(a), z) for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
        self.B.m.face(q, signs.surface(name), uv=signs.uv(name))

    def lost(self, start, radius=0.36):
        """Seats and places a body of this radius can't get near, walking from start."""
        from scipy import ndimage as nd
        free = nd.distance_transform_edt(~(self.solid | self.walls)) * CELL > radius
        lab, _ = nd.label(free)
        U0, V0, U1, V1 = self.area
        i, j = int((start[0] - U0) / CELL), int((start[1] - V0) / CELL)
        me = lab == lab[i, j]
        near = nd.distance_transform_edt(~me) * CELL
        out = []
        for s in self.B.spots:
            u, v = s["p"][:2]
            if s["room"] in (self.room, "market") and U0 < u < U1 and V0 < v < V1:
                r = near[int((u - U0) / CELL), int((v - V0) / CELL)]
                if r > (0.6 if s["kind"] == "seat" else 0.3):
                    out.append((s["id"], round(float(r), 2)))
        return out


def glass(u):
    return F.arc_w(u)


AISLES = [(-66.05, -62.75), (-56.25, -53.05), (-46.50, -43.30), (-36.75, -33.55)]
COLS = [(-64.4, -1.5), (-54.65, -2.4), (-44.9, -3.6), (-35.15, -5.4), (-64.4, 8.2), (-54.65, 8.2), (-44.9, 8.2), (-35.15, 8.2), (-25.4, 2.6)]
SPLIT = -72.0


def clearances(H, stalls):
    """What stays open: the ways in from the terrace, two walks across, the front of the stalls, the steps, the ramp."""
    H.keep |= H.vv < F.arc_w(-60) - 50                       # (nothing)
    arc = F.W_C[1] + np.sqrt(F.W_R ** 2 - (H.uu - F.W_C[0]) ** 2)
    H.keep |= H.vv < arc + 0.55
    H.walls = (H.vv < arc + 0.25) | ((H.uu < -71.8) & (H.vv > -2.1) & (H.vv < 12.45)) | ((H.vv > 12.3) & (H.vv < 12.45) & (H.uu < -65.7)) | ((H.uu > -30.5) & (H.vv > 10.55)) | (H.vv > 24.6)
    H.keep |= H.walls
    for a, b in AISLES:
        H.clear(a, -20, b, 12.4)
    H.clear(-73, 0.25, -26.8, 1.55)
    H.clear(-73, 9.75, -30.5, 12.35)
    H.clear(-73, 12.35, -30.5, 20.3)
    H.clear(-73, -6.6, -66, -2.7)                            # the way from the west lobby
    H.clear(-26.8, -8.0, -19, 4.6)                           # foot of the steps
    H.clear(-24.8, -20, -19, -12.0)                          # foot of the ramp
    H.clear(-31.0, 7.0, -26.6, 8.2)
    H.clear(-26.6, 4.6, -19, 10.6)                           # the door to the stairs
    for u, v in COLS:
        H.stand(u, v, 0.62, 0.62)
    for L in stalls.values():
        c = L.p(L.w / 2, L.d / 2)
        H.stand(*c, L.w + 0.2, L.d, L.yaw)
        H.walls |= H.box(*c, L.w, L.d, L.yaw)


def lines(H, S):
    """Where people line up. Paths in the hall's grid, from the counter back."""
    B = H.B
    P = lambda s, x, y: S[s].p(x, y)
    u = {s: P(s, S[s].order, 0)[0] for s in S}
    f = 19.72
    H.line("taco", (u["taco"], f, 90), [(u["taco"], 13.3), (u["taco"] - 1.2, 13.3), (u["taco"] - 1.2, 17.3), (u["taco"] - 2.4, 17.3), (u["taco"] - 2.4, 12.9)], 22)
    H.line("wok", (u["wok"], f, 90), [(u["wok"], 13.3), (u["wok"] - 1.2, 13.3), (u["wok"] - 1.2, 17.3), (u["wok"] - 2.4, 17.3), (u["wok"] - 2.4, 12.9)], 22)
    x = u["halal"]                                          # the maze, then out along the aisle: forty people on a bad day
    H.line("halal", (x, f, 90), [(x, 13.0), (x - 1.2, 13.0), (x - 1.2, 17.5), (x - 2.4, 17.5), (x - 2.4, 12.4), (x - 13.4, 12.4)], 40)
    for o, v0 in ((0.6, 13.6), (-0.6, 13.9), (-1.8, 13.3), (-3.0, 13.6)):
        H.belts(x + o, v0, v0 + 3.6, 2)
    x = u["chicken"]
    H.line("chicken", (x, f, 90), [(x, 13.3), (x + 1.2, 13.3), (x + 1.2, 17.3), (x + 2.4, 17.3), (x + 2.4, 12.9)], 22)
    H.belts(x + 0.6, 13.9, 17.5, 0)
    x = u["burger"]
    H.line("burger", (x, f, 90), [(x, 13.3), (x + 1.2, 13.3), (x + 1.2, 17.3), (x + 2.4, 17.3), (x + 2.4, 12.9)], 22)
    H.belts(x + 0.6, 13.9, 17.5, 1)
    H.belts(x + 1.8, 13.3, 16.9, 1)
    x = u["bento"]
    H.line("bento", (x, f, 90), [(x, 18.6), (x - 0.75, 17.8), (x - 0.75, 12.45)], 10)
    v = P("subs", S["subs"].order, 0)[1]
    H.line("subs", (-33.45, v, 0), [(-33.45, 17.4), (-34.6, 17.4), (-34.6, 12.9)], 14)
    v = P("boba", S["boba"].order, 0)[1]
    H.line("boba", (-68.85, v, 180), [(-67.35, v), (-67.35, -2.2)], 11)
    x = u["poke"]
    H.line("poke", (x, 7.55, 90), [(x, 0.0)], 10)
    for s, L in S.items():
        if s == "coffee":
            continue
        n = 2 if L.w > 4 else 1
        at = [P(s, L.pickup + 0.7 * (i - (n - 1) / 2), -0.62) for i in range(n)]
        for i, q in enumerate(at):
            B.spot("%s.pickup.%d" % (s, i + 1), "stand", *q, L.yaw + 90, "square", H.h, of=s)
    for s, L in S.items():
        for i, (x, y) in enumerate(L.staff):
            B.spot("%s.staff.%d" % (s, i + 1), "serve", *L.p(x, y), L.yaw - 90, "stall." + s, H.h, of=s)


def seating(H):
    B, g = H.B, H.rng
    n0 = lambda u: glass(u) + 1.45
    T = []
    add = lambda t: T.append(t) if t else None
    # by the blue wall: booths
    for i, v in enumerate((-0.98, 2.62)):
        add(H.booth("sq.w.b%d" % (i + 1), -71.14, v if i else v, 0, 1, 1))
    # A, west: rows of beech tables by the glass, booths round a low planted wall behind
    def rows(tag, u0, v0, v1, chair, tint, pitch=2.5, n=4, step=1.72, mix=0.05, top=None, yaw=0):
        k, v = 0, v0
        while v <= v1:
            for i in range(n):
                skip = (k * 3 + i * 5 + len(tag)) % 17 == 7
                if not skip:
                    add(H.table("sq.%s.r%d.t%d" % (tag, k + 1, i + 1), "rect", u0 + step * i + float(g.normal(0, 0.03)), v + float(g.normal(0, 0.03)), yaw + float(g.normal(0, 1.2)), chair, tint, top=top, mix=mix))
            v += pitch
            k += 1
    rows("a", -62.10, n0(-60) + 0.65, -0.5, "ply", 0, step=1.74, pitch=2.75)
    for j, side in enumerate((-1, 1)):
        for i in range(4):
            add(H.booth("sq.a.b%d%d" % (j + 1, i + 1), -59.7 + side * 0.86, 2.72 + 2.02 * i, 0 if side > 0 else 180, (0, 2, 0, 3)[i], 1 + i % 2))
    for i in range(5):
        B.prop("fc_planter_wall", -59.7, 2.55 + 1.64 * i, H.h, 0)
        H.stand(-59.7, 2.55 + 1.64 * i, 0.38, 1.64)
    for i in range(4):                                      # twos along the walk
        add(H.table("sq.a.s%d" % (i + 1), "sq", -56.66 if i % 2 else -62.36, 2.6 + 1.9 * i, 90, "metal", 1, top=2))
    # B: round tables by the glass, the long high tables behind
    for i in range(3):
        for j in range(5):
            u, v = -52.02 + 2.27 * i, n0(-50) + 0.35 + 2.75 * j + (1.37 if i == 1 else 0) - 0.18 * i
            if v < -0.8:
                add(H.table("sq.b.r%d%d" % (i + 1, j + 1), "round", u + float(g.normal(0, 0.03)), v + float(g.normal(0, 0.03)), float(g.integers(0, 90)), "poly", int((i * 2 + j) % 3) if (i + j) % 4 else 4, top=1, mix=0.05))
    for i in range(2):
        for j in range(3):
            add(H.table("sq.b.h%d%d" % (i + 1, j + 1), "comm", -51.7 + 3.5 * i, 2.75 + 2.55 * j, 0, "stool", (0, 1)[i]))
    # C: tables in pairs, metal chairs; beech again at the back
    for i in range(2):
        for j in range(4):
            v = n0(-41) + 0.75 + 2.62 * j
            if v < -1.0:
                for q in (0, 1):
                    add(H.table("sq.c.p%d%d%s" % (i + 1, j + 1, "ab"[q]), "rect", -42.42 + 3.0 * i, v - 0.605 + 1.21 * q, 90, "metal", (0, 3)[i], top=0, mix=0.04))
    six(H)
    rows("c", -42.62, 2.45, 5.6, "ply", 1, top=2, step=1.74, pitch=2.9)
    # D, east: rounds and twos
    for i in range(3):
        for j in range(6):
            u, v = -32.45 + 2.42 * i, n0(-31) + 0.75 + 2.8 * j + (1.4 if i == 1 else 0) - 0.3 * i
            if v < -0.8:
                add(H.table("sq.d.r%d%d" % (i + 1, j + 1), "round", u + float(g.normal(0, 0.03)), v + float(g.normal(0, 0.03)), float(g.integers(0, 90)), "ply" if (i + j) % 2 else "poly", 0 if (i + j) % 2 else 2, top=3, mix=0.05))
    for j in range(3):
        add(H.table("sq.d.q%d" % (j + 1), "rect", -32.75, 2.5 + 2.35 * j, 0, "poly", 5 if j % 2 else 0, top=1))
        add(H.table("sq.d.s%d" % (j + 1), "sq", -30.2, 2.4 + 1.5 * j, 0, "metal", 4, top=2))
    for j in range(2):
        add(H.table("sq.e.r%d" % (j + 1), "round", -25.6 + 2.2 * j, -9.6 - 0.4 * j, 20 + 40 * j, "poly", 1, top=1))
    # twos along the glass
    k = 0
    for i in range(30):
        u = -68.54 + 1.66 * i
        if u < -25:
            k += 1
            add(H.table("sq.g.t%d" % k, "sq", u, glass(u) + 1.0, 0, "metal" if i % 3 else "ply", 2 if i % 3 else 0, top=2))
    return T


def six(H):
    """Three small tables pushed together, not quite straight, for a group of six with chairs from everywhere."""
    B, g = H.B, H.rng
    u, v, id = -40.7, 8.12, "sq.c.six"
    foot = H.box(u, v, 2.7, 1.75)
    H.taken |= foot
    mid = dict(id=id, kind="rect", u=u, v=v, yaw=0, z=0.742, w=2.1, d=0.72, P=lambda x, y: (u + x, v + y), chairs=[])
    for i, (x, y, r) in enumerate(((-0.74, 0.02, 1.5), (0.0, -0.03, -2.0), (0.75, 0.07, 4.0))):
        B.prop("fc_table_sq", u + x, v + y, H.h, r, (2, 0, 2)[i])
        H.solid |= H.box(u + x, v + y, 0.68, 0.68, r)
        for s in (1, -1):
            c, t = [("ply", 0), ("poly", 1), ("metal", 2), ("poly", 5), ("ply", 1), ("ply", 0)][i * 2 + (s < 0)]
            q = (u + x + float(g.normal(0, 0.05)), v + y + s * (0.64 + float(g.uniform(-0.03, 0.14))))
            yaw = -90 * s + float(g.normal(0, 13))
            B.prop("fc_chair_" + c, *q, H.h, yaw, t)
            H.solid |= H.box(*q, 0.42, 0.40, yaw)
            H.seat("%s.s%d" % (id, i * 2 + (1 if s > 0 else 2)), *q, yaw, (-0.46, 0), 0.45, id)
            mid["chairs"].append((*q, yaw, c))
    z = H.h + 0.742
    for item, x, y, r, t in (("fc_tray_done", -0.75, 0.16, 95, 0), ("fc_tray_done", 0.06, -0.18, 268, 2), ("fc_books", 0.75, 0.2, 80, None), ("fc_laptop_a", 0.72, -0.12, 85, 1), ("fc_cup_boba", 0.25, 0.1, 0, None),
                             ("fc_cup_soda", -0.45, -0.05, 0, None), ("fc_cup_soda", -0.95, -0.12, 0, None), ("fc_phone", 0.35, -0.2, 30, None), ("fc_clam", -0.2, 0.2, 100, None), ("fc_napkins", 0.42, 0.12, 40, None), ("fc_number", -0.38, 0.14, 0, 1)):
        B.prop(item, u + x, v + y, z, r, t)
    H.jacket(mid["chairs"][0])
    H.jacket(mid["chairs"][3])
    c = mid["chairs"][5]
    B.prop("fc_backpack", c[0] + 0.45, c[1] - 0.05, H.h, 200, 3)
    H.tables.append(mid)


def clutter(H, T):
    g, B = H.rng, H.B
    kinds = ["bare", "left", "study", "fresh", "date"]
    for t in T:
        p = [0.52, 0.20, 0.16, 0.06, 0.06] if t["kind"] != "comm" else [0.35, 0.15, 0.45, 0.05, 0.0]
        what = kinds[int(g.choice(5, p=p))]
        H.things(t, what)
        if what == "left" and g.random() < 0.6:
            u, v = t["P"](0.3, -0.62)
            H.marks.append(("m.crumbs", u, v, 0.5, 0.5, float(g.integers(360))))
        if t["kind"] == "comm":
            for x, y, r in ((0.75, -0.17, 90), (-0.35, 0.18, 270)):
                if g.random() < 0.6:
                    B.prop("fc_laptop_" + "abc"[int(g.integers(3))], *t["P"](x, y), H.h + t["z"], t["yaw"] + r + 180, int(g.integers(3)))
                    B.prop("fc_cup_coffee", *t["P"](x + 0.25, y * 0.4), H.h + t["z"], 0)
    # the table that rocks
    t = next(x for x in T if x["id"].startswith("sq.c.r1"))
    B.prop("fc_wobble", *t["P"](0.40, -0.29), H.h, t["yaw"] + 8)


def floor_marks(H):
    """Wear where people walk: scuffs down the aisles, a dull track to the counters, gum, stains by the stations."""
    g = H.rng
    for name, u, v, w, d, yaw in H.marks:
        H.mark(name, u, v, w, d, yaw)
    for a, b in AISLES:
        for i in range(9):
            H.mark("m.scuff%d" % (1 + i % 3), float(g.uniform(a + 0.4, b - 0.4)), float(g.uniform(-9, 12)), 1.0, 1.0, float(g.integers(360)))
    for i in range(44):
        u, v = float(g.uniform(-64, -32)), float(g.uniform(10, 19.6))
        H.mark("m.scuff%d" % (1 + i % 3), u, v, float(g.uniform(0.7, 1.3)), 1.0, float(g.integers(360)))
    for i in range(60):
        u, v = float(g.uniform(-70, -24)), float(g.uniform(-9, 19.6))
        if v > glass(u) + 0.6:
            H.mark("m.gum", u, v, 0.10, 0.10, float(g.integers(360)))
    for i in range(16):
        u, v = float(g.uniform(-62, -28)), float(g.uniform(-8, 9))
        H.mark(("m.ring", "m.crumbs", "m.crumbs")[i % 3], u, v, 0.32, 0.32, float(g.integers(360)))
