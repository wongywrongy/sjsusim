"""Lower level beyond the atrium: the bowling lanes, the snack room, the billiards and the coffee shop. Rebuilt from a public
vlog (looked at only, never copied): fourteen lanes with the building's columns between 4 and 5, six small tables and a white
counter in the snack room, eight pool tables, a window and glass doors from the billiards into the coffee shop. Outlines come
from the floor plan, sizes from the columns and from people: docs/INTERIORS.md says what is real, estimated or invented.
All pictures on the walls and all lettering are our own."""
import math

import numpy as np

from ..kit.mesh import rect
from ..kit.parts import Gap, along, door_shut, downlight, frame_bar, glazing, strip_light, wall
from ..kit import signs
from . import facts as F
from .atrium import CEIL_L, E_L, S_L, W_L
from .common import *

LO, TOP, LOW = F.LOWER, CEIL_L, F.FOOT                       # floor, ceiling of the tall parts, ceiling of the low ones
W0, E0, S0, N0 = -1.90, 26.95, -31.90, 0.20                  # the lanes' room; N0 is the wall over the pins
S1, N1, E1 = -29.20, -20.95, 60.90                           # snack room and billiards: the strip south of the atrium
SN = 43.60                                                   # the half wall between those two
S2 = -30.50                                                  # back of the recess on the billiards' south side
PITCH = 3.30                                                 # a pair of lanes
GROUPS = ((-1.70, 2, 0), (7.17, 5, 4))                       # west edge, pairs, lanes before it
PAIRS = [(g, a + PITCH * k, n + 2 * k) for g, (a, c, n) in enumerate(GROUPS) for k in range(c)]
WEST, EAST = 6.62, 23.67                                     # edge of the low ceiling in the west, side of lane 14
FOUL, APPROACH, SETTEE = -17.80, -22.37, -26.35              # foul line, start of the approach, the half wall behind the seats
SOFFIT = -29.95
DOOR = (W_L + 1.2, W_L + 3.1)                                # the way in from the atrium
MAPLES = [("solidstone", c) for c in ("#ead4ab", "#e4cba0", "#efdcb8", "#dfc69a", "#e8d0a6")]
CREAM = ("paint", "#efe7d3")                                 # painted beams and slabs, clean
GUTTER = ("satin", "#8d9296")
BLACK_ = ("satin", "#121416")
CARPET = ("carpet", "#746c62")
GREY = ("cast", "#93a1af")                                   # blue-grey paint on concrete: columns, piers, walls
PALE = ("paint", "#8593a0")                                  # the same on plaster
SLAB = ("cast", "#9a9a97")
BLUE = ("paint", "#1f5fae")
SUN = ("paint", "#e9b417")
WHITE_TOP = ("solidstone", "#eeeeea")
COFFEE = (43.95, -20.65, 60.40, -0.20)
WINDOW = (49.90, 55.70)                                      # into the coffee shop
GLASS_DOORS = (56.60, 59.60)


def beams(B, u0, v0, u1, v1):
    joists(B, u0, v0, u1, v1, TOP, 0.55, 1.36, 0.30, CREAM, CREAM, "u")


def boards(m, u0, v0, u1, v1, h, w=0.13, seed=1):
    """Pale maple in strips along v, each a little different."""
    rng = np.random.default_rng(seed)
    n = max(1, round((u1 - u0) / w))
    last = -1
    for i in range(n):
        k = int(rng.integers(len(MAPLES)))
        last = k = (k + 1) % len(MAPLES) if k == last else k
        m.flat(rect(u0 + (u1 - u0) * i / n, v0, u0 + (u1 - u0) * (i + 1) / n, v1), h, MAPLES[k])


class Paint:
    """Flat drawing on a wall seen from the right-hand side of a -> b: x along it, z up from the floor. Later layers lie in front."""

    def __init__(self, m, a, b, lo):
        self.m, self.a, self.lo, self.k = m, a, lo, 1
        self.d, self.n, self.w = along(a, b)

    def layer(self):
        self.k += 1

    def poly(self, pts, c, surf="satin"):
        o = -0.0022 * self.k
        self.m.face([(self.a[0] + self.d[0] * x + self.n[0] * o, self.a[1] + self.d[1] * x + self.n[1] * o, self.lo + z) for x, z in pts], (surf, c))

    def box(self, x0, z0, x1, z1, c, surf="satin"):
        self.poly([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], c, surf)

    def disc(self, x, z, r, c, n=20, ry=None):
        ry = ry or r
        self.poly([(x + r * math.cos(2 * math.pi * i / n), z + ry * math.sin(2 * math.pi * i / n)) for i in range(n)], c)

    def ribbon(self, line, w, c):
        """A band through points, thin at both ends."""
        k = len(line)
        up = []
        for i, (x, z) in enumerate(line):
            p, q = line[max(0, i - 1)], line[min(k - 1, i + 1)]
            L = math.dist(p, q) or 1
            t = w / 2 * (0.15 + 0.85 * math.sin(math.pi * (i + 0.3) / (k - 0.4)))
            up.append((-(q[1] - p[1]) / L * t, (q[0] - p[0]) / L * t))
        for i in range(k - 1):
            (x0, z0), (x1, z1), (a0, b0), (a1, b1) = line[i], line[i + 1], up[i], up[i + 1]
            self.poly([(x0 - a0, z0 - b0), (x1 - a1, z1 - b1), (x1 + a1, z1 + b1), (x0 + a0, z0 + b0)], c)

    def pin(self, x, z, h, turn=0.0, c="#f3f1ea", band="#c0272d"):
        """A pin h high, its foot at (x, z), tipped by `turn` degrees."""
        s, r = h / 0.381, math.radians(turn)
        at = lambda px, pz: (x + (px * math.cos(r) + pz * math.sin(r)) * s, z + (-px * math.sin(r) + pz * math.cos(r)) * s)
        prof = [(0.026, 0.0), (0.045, 0.045), (0.0605, 0.115), (0.050, 0.19), (0.026, 0.250), (0.0245, 0.275), (0.0325, 0.335), (0.022, 0.368), (0.006, 0.381)]
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            self.poly([at(-r0, z0), at(r0, z0), at(r1, z1), at(-r1, z1)], c)
        self.layer()
        for (r0, z0), (r1, z1) in (((0.0262, 0.246), (0.0250, 0.258)), ((0.0246, 0.268), (0.0256, 0.281))):
            self.poly([at(-r0, z0), at(r0, z0), at(r1, z1), at(-r1, z1)], band)


def build(B):
    bowling(B)
    coffee(B)


# Nothing outdoors can be seen from these, so the game leaves the campus out of the picture there.
CLOSED = ["bowling", "snack", "billiards"]


def closed(B):
    """Adds the list to what the building writes."""
    data = B.data
    B.data = lambda *a, **k: dict(data(*a, **k), closed=CLOSED)


def bowling(B):
    B.zone("bowling", sees=["atrium", "coffee"])
    dark = len(B.lights)
    h = B.on("lower")
    m = B.m
    ring = [(W0, S0), (26.70, S0), (26.70, S1), (E0, S1), (E0, N0), (W0, N0)]
    B.walk("bowling", ring, h, feel="wood")
    B.walk("snack", rect(E0 - 0.05, S1, SN + 0.05, N1), h, feel="wood")
    B.walk("billiards", rect(SN, S2, E1, N1), h, feel="carpet")
    B.walk("bowling.door.s", rect(DOOR[0], N1 - 0.05, DOOR[1], S_L + 0.05), h)
    m.flat(rect(DOOR[0], N1, DOOR[1], S_L), h, T_GREY)
    B.room("bowling.way.s", "corridor", rect(DOOR[0], N1, DOOR[1], S_L), h, h + 2.14, level="lower")
    shell_(B)
    lanes(B)
    waiting(B)
    counter(B)
    snack(B)
    billiards(B)
    for i in range(dark, len(B.lights)):                     # these rooms are bright
        B.lights[i]["lm"] *= 2.7
    B.room("bowling", "bowling", ring, h, TOP, "Bowling lanes", level="lower", seats=40)
    B.room("snack", "dining", rect(E0, S1, SN, N1), h, LOW, "Snack room", level="lower", seats=34)
    B.room("billiards", "bowling", rect(SN, S2, E1, N1), h, TOP, "Billiards", level="lower", seats=12)


def shell_(B):
    """Floors, walls and ceilings of the lanes' room."""
    m, h = B.m, LO
    boards(m, W0, APPROACH, EAST, FOUL, h, 0.17, 7)
    m.flat(rect(EAST, APPROACH, E0, N0), h, SLAB)
    m.flat(rect(W0, SETTEE, E0, APPROACH), h, SLAB)
    m.flat(rect(W0, S0 - 0.2, 26.70, SETTEE), h, CARPET)
    m.flat(rect(26.70, S1, E0, SETTEE), h, CARPET)
    m.flat(rect(W0, APPROACH - 0.05, EAST, APPROACH), h + 0.002, ("alu", "#9a9d9f"))
    # ceilings: cream beams along the room, a low part in the west and along the south wall
    beams(B, WEST, SOFFIT, E0, N0)
    m.box(W0, S0, LOW, WEST, N0, TOP, CREAM, skip="SWNT", grain=(0, 1, 0))
    m.box(WEST, S0, LOW, 26.70, SOFFIT, TOP, CREAM, skip="SWET")
    m.box(24.88, SOFFIT, TOP - 1.0, 25.48, N0, TOP, CREAM, skip="SNT", grain=(0, 1, 0))
    for v in (-19.6, -14.0, -8.4):                           # pipes under the east beam
        m.tube([(25.60, v, TOP - 0.86), (25.60, v + 5.5, TOP - 0.86)], 0.045, ("powder", "#d9d4c4"), 6, caps=True)
        m.tube([(25.75, v, TOP - 0.74), (25.75, v + 5.5, TOP - 0.74)], 0.025, ("powder", "#d9d4c4"), 6, caps=True)
    # west wall: blue, yellow in the south
    wall(B, (W0, S0), (W0, N0), h, LOW, BLUE, base=BASE)
    L = N0 - S0
    w = Paint(m, (W0, S0), (W0, N0), h)
    w.box(0, 0.1, 6.6, LOW - h, "#e9b417", "paint")
    w.layer()
    rng = np.random.default_rng(4)
    for i in range(20):                                      # the yellow breaks up into dots
        for j in range(9):
            t = i / 19
            r = 0.135 * (1 - t) ** 0.8
            if r > 0.018:
                w.disc(6.62 + 0.23 * i, 0.24 + 0.255 * j + (0.127 if i % 2 else 0), r, "#e9b417", 10)
    w.layer()
    w.disc(15.4, 1.25, 0.72, "#e9b417", 32)
    w.layer()
    for x, z in ((15.62, 1.52), (15.78, 1.36), (15.55, 1.28)):
        w.disc(x, z, 0.065, "#1f5fae", 12)
    for x, a in ((17.0, 8), (17.75, 20), (18.7, 38)):
        w.pin(x, 0.45, 1.6, a)
        w.layer()
    # east wall: pennants, blue by the pins and yellow by the approach
    wall(B, (E0, N0), (E0, N1), h, TOP, ("paint", "#d5d3c8"), base=BASE)
    e = Paint(m, (E0, N0), (E0, N1), h)
    for i in range(26):
        x = 0.9 + 0.385 * i + (0.9 if i > 12 else 0) + (0.55 if i > 21 else 0)
        c, t = ("#1f5fae", "#e9b417") if i <= 12 else ("#e9b417", "#1f4f8f")
        e.k = 1
        e.poly([(x, 1.10), (x + 0.16, 0.98), (x + 0.32, 1.10), (x + 0.32, 2.25), (x, 2.25)], c)
        e.layer()
        e.box(x, 2.19, x + 0.32, 2.25, "#e8e6df")
        for j in range(6):                                   # a word nobody can read from here
            q = 1.32 + 0.12 * j
            e.box(x + 0.12, q, x + 0.20, q + (0.08 if j % 3 else 0.05), t)
    # over the pins: black round the picture, plaster above
    m.upright((WEST, N0), (E0, N0), LOW, TOP, WHITE)
    m.upright((EAST, N0), (E0, N0), h, LOW, PALE)
    m.upright((4.90, N0), (7.17, N0), h, LOW, BLACK_)
    m.upright((W0, N0), (GROUPS[0][0], N0), h, LOW, BLACK_)
    B.stop((W0, N0), (E0, N0), h - 0.3, TOP)
    # south: under the lowered part, and the corner by the snack room
    wall(B, (26.70, S0), (W0, S0), h, LOW, PALE, base=BASE, gaps=[Gap(26.70 - 15.9, 26.70 - 14.9, h, h + 2.14), Gap(26.70 - 13.4, 26.70 - 12.4, h, h + 2.14), Gap(26.70 - 8.2, 26.70 - 7.2, h, h + 2.14)])
    wall(B, (26.70, S1), (26.70, S0), h, TOP, GREY)
    m.upright((E0, S1), (26.70, S1), h, TOP, GREY)
    B.stop((E0, S1), (26.70, S1), h, TOP)
    m.upright((E0, N1), (E0, S1), LOW, TOP, GREY)            # over the opening to the snack room
    B.stop((E0, N1), (E0, S1), LOW, TOP)
    for u, id, sg, name in ((14.9, "wc1", "plate_wc", "Restroom"), (12.4, "wc2", "plate_wc", "Restroom"), (7.2, "shop", None, "Staff")):
        door_shut(B, "bowling." + id, (u + 1.0, S0), (u, S0), h, 2.14, "closed", "bowling", name, surf="oak" if sg is None else ("satin", "#77838e"))
        if sg:
            B.prop(sg, u - 0.35, S0 + 0.01, h + 1.6, 90)
    # columns
    for v in F.V[1:4]:
        column(B, F.U[0], v, h, LOW, 0.70, GREY)
        column(B, F.U[2], v, h, TOP - 0.55, 0.70, GREY)
    # long lines of light over the people, small black lamps over the lanes
    for v in (-19.9, -22.8, -25.6, -28.4):
        for u in (6.9, 13.0, 19.1):
            strip_light(B, (u, v, TOP - 0.60), (u + 5.6, v, TOP - 0.60), r=0.034, lm=1050, k=3700, tubes=2, gap=0.16, seg=1.4)
        strip_light(B, (-1.0, v, LOW - 0.05), (4.4, v, LOW - 0.05), r=0.03, lm=900, k=3700, seg=1.35)
    for j, v in enumerate((-16.6, -13.6, -10.6, -7.6, -4.6, -1.9)):
        for i in range(6):
            u = 8.2 + 2.9 * i + (0.8 if j % 2 else 0)
            m.box(u - 0.24, v - 0.06, TOP - 0.67, u + 0.24, v + 0.06, TOP - 0.55, BLACK_, skip="T")
            m.flat(rect(u - 0.19, v - 0.045, u + 0.19, v + 0.045), TOP - 0.674, "lamp_soft", up=False)
        for u in (9.6, 15.4, 21.2):
            B.light("down", (u, v, TOP - 0.75), 2300, 3700)
        strip_light(B, (0.2, v, LOW - 0.05), (3.0, v, LOW - 0.05), r=0.035, lm=650, k=3700)
    for u, v in ((9.6, -27.0), (16.2, -27.0), (12.9, -24.2), (20.4, -24.2)):
        B.prop("ceiling_fan", u, v, TOP - 0.55, 20 * u)
    exit_sign(B, 26.4, -23.4, LOW, 0)


def number(m, a, b, z, half, n):
    """A lane's number, cut from the sheet that has 1 to 12."""
    def cell(x0, x1, i, f0, f1):
        uv = signs.part("lanes", i, 12)
        u0, u1 = uv[0][0], uv[1][0]
        k0, k1 = u0 + (u1 - u0) * f0, u0 + (u1 - u0) * f1
        P = lambda t, q: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, q)
        m.face([P(x0, z - half), P(x1, z - half), P(x1, z + half), P(x0, z + half)], "sign", uv=[(k0, uv[0][1]), (k1, uv[1][1]), (k1, uv[2][1]), (k0, uv[3][1])])
    if n <= 12:
        cell(0, 1, n - 1, 0, 1)
    else:
        cell(0, 0.5, 9, 0, 0.5)
        cell(0.5, 1, n - 11, 0.25, 0.75)


def lanes(B):
    m, h = B.m, LO
    deck = 1.30
    for a, c, first in GROUPS:
        m.flat(rect(a, FOUL, a + PITCH * c, deck), h - 0.075, GUTTER)
    for u0, u1 in ((W0, GROUPS[0][0]), (4.90, 7.17)):        # ledges beside them
        m.flat(rect(u0, FOUL, u1, N0), h, SLAB)
    mask = h + 0.62
    for g, side, first in PAIRS:
        c = side + PITCH / 2
        for i, sg in enumerate((-1, 1)):
            a, b = c + sg * 0.80 - 0.527, c + sg * 0.80 + 0.527
            boards(m, a, FOUL, b, deck, h, 0.132, 10 * first + i)
            for x, q in ((a, 1), (b, -1)):
                p = [(x, deck), (x, FOUL)]
                m.upright(*(p[::-1] if q < 0 else p), h - 0.075, h, ("satin", "#6a5a48"))
            m.flat(rect(a, FOUL, b, FOUL + 0.03), h + 0.0015, BLACK_)
            for k in range(-3, 4):                           # arrows, then dots
                x, y = (a + b) / 2 + k * 0.134, FOUL + 4.75 - 0.14 * abs(k)
                m.face([(x - 0.022, y, h + 0.0015), (x + 0.022, y, h + 0.0015), (x, y + 0.13, h + 0.0015)], ("satin", "#4a2d1a"))
            for k in (-3.4, -2.6, -1.8, 1.8, 2.6, 3.4):
                m.cyl(((a + b) / 2 + k * 0.134, FOUL + 2.1, h), ((a + b) / 2 + k * 0.134, FOUL + 2.1, h + 0.0015), 0.011, ("satin", "#4a2d1a"), 6, caps=True)
            B.prop("pin_set", (a + b) / 2, FOUL + 18.29 - 0.36, h, 270)
            number(m, ((a + b) / 2 - 0.10, N0 - 0.027), ((a + b) / 2 + 0.10, N0 - 0.027), mask + 0.06, 0.08, first + 1 + i)
        # the divider: dark, with a pale blue line between two lanes of a pair
        m.box(c - 0.035, FOUL, h - 0.075, c + 0.035, deck, h + 0.014, BLACK_, skip="BT")
        m.flat(rect(c - 0.035, FOUL, c + 0.035, deck), h + 0.014, ("satin", "#a9c4de"))
        B.prop("ball_return", c, FOUL - 3.05, h, 270)
        strip_light(B, (c - 1.5, N0 + 0.30, mask + 0.30), (c + 1.5, N0 + 0.30, mask + 0.30), r=0.025, lm=1500, k=4300, side=(0, 0.45, -0.89))
        m.box(side - 0.03, N0 - 0.35, h, side + 0.03, deck, h + 0.62, BLACK_, skip="B")
        # screens: a pair hangs over every pair of lanes
        lo, hi, w = (LOW - 0.56, LOW - 0.05, 0.47) if g == 0 else (h + 2.78, h + 3.42, 0.59)
        v = FOUL - 1.25
        for i, s in enumerate(("score", "score2")):
            x = c + (w + 0.02) * (-1 if i == 0 else 1)
            m.box(x - w, v, lo, x + w, v + 0.06, hi, ("plastic", "#1c1d1e"))
            m.box(x - w + 0.02, v - 0.002, lo + 0.02, x + w - 0.02, v, hi - 0.02, ("satin", "#173f86" if (first // 2) % 3 else "#5a1c34"), skip="NEWTB")
            m.picture(s, (x - w + 0.03, v - 0.004), (x + w - 0.03, v - 0.004), lo + 0.08, hi - 0.10, surf="screen")
    for a, c, first in GROUPS:
        b = a + PITCH * c
        for i in range(c + 1):
            x = a + PITCH * i
            m.box(max(a, x - 0.085), FOUL, h - 0.075, min(b, x + 0.085), deck, h + 0.014, ("satin", "#3a3f44"), skip="B")
            m.box(max(a, x - 0.085), FOUL - 2.4, h, min(b, x + 0.085), FOUL, h + 0.012, ("satin", "#6d7275"), skip="B")
        # pits: black boxes with a light over the pins, the picture in front of the machines
        m.upright((a, deck), (b, deck), h - 0.08, h + 1.0, BLACK_)
        m.flat(rect(a, N0, b, deck), mask + 0.38, BLACK_, up=False)
        m.upright((a, N0), (a, deck), h - 0.08, h + 1.0, BLACK_)
        m.upright((b, deck), (b, N0), h - 0.08, h + 1.0, BLACK_)
        m.box(a, N0 - 0.02, mask, b, N0 + 0.05, LOW, BLACK_, skip="TEW")
        for x in (a - 0.27, b):
            if x > W0:
                m.box(x, N0 - 0.30, h, x + 0.27, N0, LOW, BLACK_, skip="BNT")
        mural(m, a, b, N0 - 0.022, mask + 0.16, LOW - 0.30, first)
    # the truss the screens hang on
    z, v = TOP - 0.62, FOUL - 1.10
    for q in (z, z - 0.26):
        m.tube([(WEST + 0.1, v, q), (24.8, v, q)], 0.022, BLACK_, 6, caps=True)
    n = 26
    for i in range(n):
        u0, u1 = WEST + 0.1 + (18.65 / n) * i, WEST + 0.1 + (18.65 / n) * (i + 1)
        m.cyl((u0, v, z - (0.26 if i % 2 else 0)), (u1, v, z - (0 if i % 2 else 0.26)), 0.011, BLACK_, 4)
    for g, side, first in PAIRS:
        if g:
            for du in (-0.9, 0.9):
                m.cyl((side + PITCH / 2 + du, v, z - 0.26), (side + PITCH / 2 + du, FOUL - 1.22, h + 3.40), 0.012, BLACK_, 5)
                m.cyl((side + PITCH / 2 + du, v, z), (side + PITCH / 2 + du, v, TOP - 0.02), 0.008, BLACK_, 4)
    B.prop("pin_big", 6.62, -4.1, h, 0)


def mural(m, u0, u1, v, lo, hi, seed):
    """The picture over the pins, our own: balls, tumbling pins and ribbons. One turn for every pair of lanes."""
    H = hi - lo
    n = round((u1 - u0) / PITCH)
    p = Paint(m, (u0, v), (u1, v), lo)
    W = u1 - u0
    for z0, z1, c in ((0.0, 0.18, "#143a63"), (0.18, 0.62, "#1b4f86"), (0.62, 0.84, "#5a3f74"), (0.84, 1.0, "#8a4a4e")):
        p.box(0, z0 * H, W, z1 * H, c)
    p.layer()
    wave = lambda x, f, q, s: q + s * math.sin(2 * math.pi * f * x / (PITCH * 2) + 1.3)
    for i in range(n):
        o = PITCH * i
        for f, q, s, w, c in ((1.3, 0.30, 0.20, 0.15, "#e2602e"), (1.7, 0.46, 0.24, 0.10, "#35c08a"), (1.1, 0.22, 0.14, 0.08, "#4fa3e0"), (2.1, 0.66, 0.16, 0.07, "#c23f7e")):
            a = o + 0.1 + (0.9 if c in ("#35c08a", "#c23f7e") else 0)
            line = [(a + 2.3 * k / 14, H * min(0.94, max(0.06, wave(a + 2.3 * k / 14, f, q, s)))) for k in range(15)]
            line = [(x, z) for x, z in line if x < W - 0.03]
            if len(line) > 3:
                p.ribbon(line, w, c)
        p.layer()
        x, z, r = o + 2.18, 0.50 * H, 0.42 * H
        p.disc(x + 0.05, z - 0.03, r * 1.04, "#123050", 28)
        p.layer()
        p.disc(x, z, r, "#a59a2a", 28)
        p.layer()
        p.disc(x - r * 0.12, z + r * 0.12, r * 0.80, "#c9bd3c", 24)
        p.layer()
        p.disc(x - r * 0.42, z + r * 0.46, r * 0.17, "#f0ebb0", 12)
        for dx, dz in ((0.26, 0.36), (0.44, 0.14), (0.14, 0.10)):
            p.disc(x + r * dx, z + r * dz, r * 0.10, "#1c1d1f", 10)
        for q, zz, s, t in ((0.50, 0.10, 0.80, -16), (0.98, 0.16, 0.70, 24), (1.42, 0.05, 0.58, 58)):
            p.pin(o + q, zz * H, s * H, t)
            p.layer()
        p.k = 2
    p.k = 12
    for i in range(1, n):
        p.box(PITCH * i - 0.012, 0, PITCH * i + 0.012, H, "#0e1012")
    for z in (0.0, 0.5):
        p.box(0, z * H - 0.006, W, z * H + 0.006, "#0e1012")


def half_wall(B, a, b, h, top=1.18, t=0.16, surf=GREY, over=0.10, side=0.0):
    """A low wall with a white top along a -> b (its middle line). over: how far the top sticks out, `side` moves it across."""
    m = B.m
    d, n, L = along(a, b)
    P = lambda s, o=0.0: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
    frame_bar(m, P, 0, L, h, h + top - 0.05, -t / 2, t / 2, surf)
    frame_bar(m, P, -0.02, L + 0.02, h + top - 0.05, h + top, -t / 2 - over + side, t / 2 + over + side, WHITE_TOP)
    B.block([P(0, -t / 2), P(L, -t / 2), P(L, t / 2), P(0, t / 2)], h - 0.2, h + top)


def waiting(B):
    """Behind the approach: seats that turn, round tables with the terminals, the half wall; tables on the carpet behind it."""
    m, h = B.m, LO
    for g, side, first in PAIRS:
        c = side + PITCH / 2
        B.prop("lane_table", c, APPROACH - 1.15, h, 90)
        for i in range(4):
            B.prop("lane_seat", c - 1.05 + 0.70 * i, SETTEE + 0.52, h, 90)
        for du, y in ((-1.02, 30), (1.02, 150)):
            B.prop("lane_seat", c + du, APPROACH - 1.55, h, y)
    half_wall(B, (W0, SETTEE), (4.70, SETTEE), h)
    half_wall(B, (6.50, SETTEE), (21.90, SETTEE), h)
    # its east end: a white counter with the house balls towards the door
    m.box(21.9, SETTEE - 0.62, h, 23.0, SETTEE + 0.75, h + 1.12, GREY, skip="B", top=None)
    m.box(21.82, SETTEE - 0.70, h + 1.12, 23.45, SETTEE + 0.83, h + 1.18, WHITE_TOP)
    B.block(rect(21.9, SETTEE - 0.62, 23.0, SETTEE + 0.75), h - 0.2, h + 1.18)
    B.prop("ball_rack", 23.22, SETTEE + 0.06, h, 0)
    B.prop("bin_steel", 23.35, SETTEE - 1.15, h, 0)
    for i, u in enumerate((1.6, 9.2, 12.3, 15.4)):
        B.prop("table_small", u, -28.1, h, 0)
        for k in range(4):
            a = math.radians(90 * k + 4 * i)
            B.prop("chair_sled", u + 0.72 * math.cos(a), -28.1 + 0.72 * math.sin(a), h, 90 * k + 4 * i + 180, 1)
    # south wall: boards, a screen, a window with shirts and balls, lockers in the corner
    for u in (10.1, 9.0):
        m.box(u - 0.50, S0, h + 1.05, u + 0.50, S0 + 0.03, h + 2.0, ("oak", "#e8c48c"), skip="S")
        q = Paint(m, (u + 0.45, S0 + 0.03), (u - 0.45, S0 + 0.03), h)
        q.box(0, 1.10, 0.90, 1.95, "#1f4f8f", "fabric")
        q.layer()
        for i in range(6):
            x, z = 0.06 + 0.28 * (i % 3), 1.16 + 0.40 * (i // 2 % 2)
            q.box(x, z, x + 0.22, z + 0.29, ["#f1eee4", "#e9b417", "#dfe7ec", "#f1eee4", "#d98a7a", "#f1eee4"][i])
    B.prop("screen_strike", 11.50, S0 + 0.05, h + 1.98, 90)
    q = Paint(m, (6.7, S0), (1.7, S0), h)
    q.box(0, 0.86, 5.0, 2.12, "#e4e6e4")
    q.layer()
    q.box(0.06, 0.92, 4.94, 2.06, "#2b3a48")
    q.layer()
    for i in range(9):
        q.disc(0.36 + 0.53 * i, 1.12, 0.10, ["#8f3f58", "#1f5fae", "#e9b417", "#2f8a52", "#c8452a"][i % 5], 14)
    q.box(0.06, 1.0, 4.94, 1.03, "#b9bcbd")
    for i in range(6):                                       # shirts on hangers
        x, c = 0.55 + 0.78 * i, ["#1f5fae", "#e9b417", "#e8e6df"][i % 3]
        q.poly([(x - 0.17, 1.36), (x + 0.17, 1.36), (x + 0.17, 1.72), (x + 0.29, 1.62), (x + 0.34, 1.74), (x + 0.12, 1.92), (x - 0.12, 1.92), (x - 0.34, 1.74), (x - 0.29, 1.62), (x - 0.17, 1.72)], c)
    m.box(1.7, S0, h + 0.80, 6.7, S0 + 0.14, h + 0.86, WHITE_TOP, skip="S")
    lockers(B, (W0 + 0.01, -30.9), (W0 + 0.01, -27.5), h)
    B.prop("bin_steel", 7.0 - 0.1, S0 + 0.35, h, 0)


def lockers(B, a, b, h, z=1.86):
    """Dark blue lockers, two high, standing against the wall behind a -> b."""
    m = B.m
    d, n, L = along(a, b)
    P = lambda s, o=0.0: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
    c, t = ("satin", "#1f3558"), 0.46
    frame_bar(m, P, 0, L, h, h + z, -t, 0.0, c)
    k = round(L / 0.38)
    for i in range(k):
        for z0, z1 in ((0.10, 0.95), (0.98, z - 0.03)):
            s0, s1 = L * i / k + 0.012, L * (i + 1) / k - 0.012
            m.upright(P(s0, -t - 0.004), P(s1, -t - 0.004), h + z0, h + z1, ("satin", "#2a4875"))
            frame_bar(m, P, s1 - 0.05, s1 - 0.03, h + z0 + 0.38, h + z0 + 0.48, -t - 0.02, -t - 0.004, "steel")
    B.block([P(0, -t), P(L, -t), P(L, 0), P(0, 0)], h - 0.2, h + z)


def counter(B):
    """Shoes and lanes: one long counter on the south side with pigeonholes behind."""
    m, h = B.m, LO
    u0, n = 17.0, 5
    tills = len(B.props.get("counter_plain", []))
    for i in range(n):
        B.prop("counter_plain", u0 + 0.75 + 1.5 * i, -29.70, h, 90, 0)
    a, b = u0, u0 + 1.5 * n
    for u, sg in ((a, 1), (b, -1)):                          # returns to the wall, a flap on the east side
        m.box(u - 0.06, S0, h, u + 0.06, -30.05, h + 1.04, ("laminate", "#e6e9ea"), skip="BS", top=("solidstone", "#e9ebec"))
        B.stop((u, S0), (u, -30.0), h - 0.2, h + 1.04)
    # pigeonholes with rental shoes
    x0, x1, z0, dz = a + 0.4, b - 0.4, h + 0.45, 0.24
    k = int((x1 - x0) / 0.32)
    w = (x1 - x0) / k
    front = S0 + 0.36
    m.box(x0 - 0.03, S0, h, x1 + 0.03, front, z0, ("laminate", "#d9b57c"), skip="BS")
    m.upright((x1, S0 + 0.02), (x0, S0 + 0.02), z0, z0 + 7 * dz, ("satin", "#3a332b"))
    for i in range(k + 1):
        m.box(x0 + w * i - 0.009, S0, z0, x0 + w * i + 0.009, front, z0 + 7 * dz, ("laminate", "#d9b57c"), skip="BST")
    for j in range(1, 8):
        m.box(x0, S0, z0 + dz * j - 0.009, x1, front, z0 + dz * j + 0.009, ("laminate", "#d9b57c"), skip="SEW")
    for i in range(k):
        for j in range(7):
            if (i * 5 + j * 3) % 7 == 2:
                continue
            c = ("#8b9096", "#b9bdc0", "#6d7278")[(i + j) % 3]
            for q in (0.09, 0.19):
                x = x0 + w * i + q
                m.box(x - 0.04, S0 + 0.08, z0 + dz * j + 0.01, x + 0.04, front - 0.05, z0 + dz * j + 0.09, ("leather", c), skip="BS")
    B.block(rect(x0 - 0.03, S0, x1 + 0.03, front), h, z0 + 7 * dz)
    for i in range(1, 6):
        B.spot("line.shoes.%d" % i, "queue", a + 3.75 + 0.04 * i, -28.75 + 0.8 * i, 270, "bowling", h, of="counter_plain.%d.0" % (tills + 2), n=i)
    # by the entrance: a pier with the prices on an upright screen, cues to take along
    m.box(25.30, S0, h, 26.70, S0 + 1.0, LOW, GREY, skip="BSET")
    B.block(rect(25.30, S0, 26.70, S0 + 1.0), h - 0.2, LOW)
    q = Paint(m, (26.36, S0 + 1.0), (25.64, S0 + 1.0), h)
    q.box(0, 0.95, 0.72, 2.23, "#15181b", "plastic")
    q.layer()
    prices(q)
    B.prop("cue_rack", 25.29, S0 + 0.52, h, 180)
    B.prop("poster_stand", 24.9, -27.6, h, 60)


def prices(q):
    """An upright price list without words: lines of what and how much, in two groups."""
    q.box(0.03, 0.98, 0.69, 2.20, "#1a5aa8")
    q.layer()
    q.box(0.03, 1.94, 0.69, 2.20, "#123f7c")
    q.layer()
    q.pin(0.16, 1.98, 0.18, 0)
    q.box(0.28, 2.09, 0.62, 2.13, "#f1f4f6")
    q.box(0.28, 2.02, 0.52, 2.05, "#e9b417")
    for g, z in enumerate((1.84, 1.44)):
        q.box(0.08, z, 0.34, z + 0.035, "#f1f4f6")
        for i in range(3):
            y = z - 0.10 - 0.09 * i
            q.box(0.06, y - 0.02, 0.66, y + 0.045, ["#2a86d8", "#1f6fc0", "#2a86d8"][i])
            q.k += 1
            q.box(0.09, y, 0.30 + 0.05 * (i % 2), y + 0.022, "#f1f4f6")
            q.box(0.54, y, 0.63, y + 0.022, "#e9e24a")
            q.k -= 1


def snack(B):
    """Between the lanes and the billiards: low black ceiling, small tables along the wall, a white counter with red stools in
    front of the kitchen, a corner all in yellow."""
    m, h = B.m, LO
    top, wood = LOW, ("plank", "#76807c")
    KW, KE, KN = 31.8, 38.6, -26.3                           # the kitchen
    black, frame = ("acoustic", "#54585d"), ("alu", "#8f9498")
    m.flat(rect(E0, S1, SN, N1), h, wood, grain=(0, 1, 0))
    m.flat(rect(E0, S1, KW, N1), top, black, up=False)
    m.flat(rect(KW, KN, SN, N1), top, black, up=False)
    m.flat(rect(KE, S1, SN, KN), top, black, up=False)
    m.flat(rect(KW, S1, KE, KN), top, ("acoustic", "#eceae4"), up=False)
    for i in range(1, 28):                                   # the bars that hold the tiles
        u = E0 + 0.61 * i
        m.flat(rect(u - 0.012, KN if KW < u < KE else S1, u + 0.012, N1), top - 0.003, ("satin", "#8b9094"), up=False)
    for i in range(1, 7):
        v = N1 - 1.22 * i
        for u0, u1 in ((E0, SN),) if v > KN else ((E0, KW), (KE, SN)):
            m.flat(rect(u0, v - 0.012, u1, v + 0.012), top - 0.003, ("satin", "#8b9094"), up=False)
    # walls
    wall(B, (E0, N1), (SN, N1), h, top, PALE, gaps=[Gap(DOOR[0] - E0, DOOR[1] - E0, h, h + 2.14)], base=BASE, reveal=False)
    m.upright((41.9, N1 - 0.004), (SN, N1 - 0.004), h, top, ("paint", "#2c2f33"))
    wall(B, (KW, S1), (E0, S1), h, top, ("paint", "#4c545b"), base=BASE)
    wall(B, (KW, KN), (KW, S1), h, top, ("paint", "#4c545b"), base=BASE, t=0.12, back=("tile", "#e6e6e0"))
    m.upright((KW + 0.12, KN), (KW, KN), h, top, ("paint", "#4c545b"))
    q = Paint(m, (KW, KN), (KW, S1), h)                      # on it: our own blackboard for scores
    q.box(0.55, 0.95, 2.35, 1.95, "#22282b")
    q.layer()
    for i in range(6):
        q.box(0.75, 1.10 + 0.13 * i, 1.35 + 0.1 * (i % 3), 1.125 + 0.13 * i, "#c9cfcf")
        q.box(1.85, 1.10 + 0.13 * i, 2.1, 1.125 + 0.13 * i, "#e9b417")
    # kitchen: seen over the counter, nobody walks in
    wall(B, (KE, S1), (KW + 0.12, S1), h, top, ("tile", "#e6e6e0"))
    m.flat(rect(KW + 0.12, S1, KE, KN), h + 0.002, ("tile", "#8a8c8a"))
    m.box(KW + 0.4, S1, h, KE - 1.6, S1 + 0.70, h + 0.92, "steel", skip="BS")
    for u, w, z, c in ((32.7, 0.8, 0.45, "#b9bcbd"), (34.1, 0.6, 0.62, "#8f9294"), (35.2, 0.9, 0.35, "#c3c6c7")):
        m.box(u, S1 + 0.1, h + 0.92, u + w, S1 + 0.6, h + 0.92 + z, ("steel", c), skip="BS")
    m.box(KW + 0.6, S1, h + 1.62, 36.4, S1 + 0.30, h + 1.66, "steel", skip="S")
    for u in (37.05, 37.85):                                 # tall fridges
        m.box(u, S1, h, u + 0.76, S1 + 0.74, h + 2.05, "steel", skip="BS")
        m.box(u + 0.08, S1 + 0.74, h + 0.9, u + 0.11, S1 + 0.77, h + 1.5, "chrome")
    # the counter: work top inside, the bar with the stools outside
    m.box(KW + 0.12, KN - 0.10, h, KE, KN + 0.02, h + 1.02, ("satin", "#1d1f21"), skip="BWE")
    m.box(KW - 0.02, KN - 0.36, h + 1.02, KE, KN + 0.36, h + 1.09, WHITE_TOP)
    m.box(KW + 0.12, KN - 0.85, h, KE, KN - 0.36, h + 0.90, ("satin", "#d9dad6"), skip="BWE", top="steel")
    m.box(KE - 1.35, KN - 0.30, h + 1.09, KE - 0.75, KN + 0.20, h + 1.36, ("satin", "#23262a"), skip="B")      # napkins, straws
    B.stop((KW, KN + 0.30), (KE, KN + 0.30), h - 0.2, h + 1.09)
    for i in range(6):                                       # a metre apart: people get off sideways
        B.prop("bar_stool", 32.35 + 1.0 * i, KN + 0.78, h, 270)
    B.spot("snack.order", "order", KE - 0.35, KN + 0.75, 270, "snack", h)
    for i in range(1, 6):
        B.spot("line.snack.%d" % i, "queue", KE - 0.35, KN + 0.75 + 0.7 * i, 270, "snack", h, of="snack.order", n=i)
    # the pier with two framed pictures
    pe = 40.0
    m.box(KE, S1, h, pe, KN + 0.38, top, ("satin", "#e9eae7"), skip="BSET")
    m.upright((pe, S1), (pe, KN + 0.38), h, top, SUN)
    B.block(rect(KE, S1, pe, KN + 0.38), h - 0.2, top)
    q = Paint(m, (pe, KN + 0.38), (KE, KN + 0.38), h)
    for i, c in enumerate(("#8d9092", "#f1efe8")):
        x = 0.12 + 0.62 * i
        q.k = 1
        q.box(x, 1.25, x + 0.54, 1.98, "#17191b")
        q.layer()
        q.box(x + 0.03, 1.28, x + 0.51, 1.95, c)
        q.layer()
        if i == 0:                                           # a tray of pizza and a ball
            q.disc(x + 0.36, 1.72, 0.13, "#d8d24a", 20)
            q.poly([(x + 0.08, 1.36), (x + 0.40, 1.34), (x + 0.34, 1.62), (x + 0.10, 1.60)], "#c0522d")
            q.layer()
            for a, z in ((0.15, 1.42), (0.27, 1.45), (0.20, 1.53), (0.30, 1.55)):
                q.disc(x + a, z, 0.028, "#7d1f1a", 10)
        else:
            for j in range(7):
                q.box(x + 0.08, 1.36 + 0.075 * j, x + 0.28 + 0.05 * (j % 2), 1.385 + 0.075 * j, "#33383c")
                q.box(x + 0.40, 1.36 + 0.075 * j, x + 0.46, 1.385 + 0.075 * j, "#a63d2a")
    # the yellow corner: walls, and planks that run out into the dark wood
    wall(B, (SN, S1), (pe, S1), h, top, SUN, base=BASE)
    rng = np.random.default_rng(11)
    w = 0.185
    for i in range(37):
        u = 36.75 + w * i
        lo = S1 if u >= pe - 0.01 else KN + 0.40
        reach = -23.2 + 0.9 * math.sin(i * 0.55) + float(rng.uniform(-0.9, 0.7)) - max(0.0, (39.2 - u)) * 0.75
        if i % 4 == 2:
            lo, reach = lo + float(rng.uniform(1.6, 2.6)), reach + 0.35
        if reach > lo + 0.2:
            m.flat(rect(u, lo, u + w - 0.004, reach), h + 0.0016, ("laminate", "#e3b21c"))
    # towards the billiards: half wall, four panes, a doorway north of it
    d0, d1 = -24.30, -22.50
    sill, head = 1.0, 2.05
    P = lambda v: (SN, v)
    m.upright(P(d0), P(S1), h, h + sill, SUN)
    m.upright((SN + 0.16, S1), (SN + 0.16, d0), h, h + sill, GREY)
    m.box(SN - 0.03, S1, h + sill, SN + 0.19, d0, h + sill + 0.04, frame, skip="SB")
    m.upright((SN + 0.16, d0), (SN, d0), h, h + sill, SUN)
    B.stop(P(S1), P(d0), h - 0.2, h + sill)
    glazing(B, (SN + 0.08, d0), (SN + 0.08, S1), h + sill + 0.04, h + head, step=1.2, frame=frame, w=0.06, d=0.10)
    m.box(SN, S1, h + head, SN + 0.45, N1, TOP, PALE, skip="SNT")
    B.stop(P(S1), P(N1), h + head, TOP)
    m.box(SN, d1, h, SN + 0.16, N1, h + head, ("paint", "#4c545b"), skip="NTB")
    B.stop(P(d1), P(N1), h - 0.2, h + head)
    exit_sign(B, SN - 0.35, (d0 + d1) / 2, top, 0)
    # furniture
    for i in range(6):
        u, v = 32.3 + 1.72 * i, N1 - 1.08                    # off the wall, so that a person fits behind the chairs
        B.prop("table_small", u, v, h, 0)
        B.prop("chair_sled", u - 0.62, v, h, 4 - 3 * (i % 3), 1)
        B.prop("chair_sled", u + 0.62, v, h, 178 + 4 * (i % 2), 1)
    for u, v in ((41.9, -24.45), (39.3, -24.1)):
        B.prop("table_bar", u, v, h, 0)
        for a in (40, 130, 220, 310):
            B.prop("bar_stool", u + 0.74 * math.cos(math.radians(a)), v + 0.74 * math.sin(math.radians(a)), h, a + 180 + (8 if a > 200 else -6))
    for u in (40.85, 43.05):                                 # one at either side, the way to the coolers between them
        B.prop("table_small", u, -26.95, h, 90)
        for sg in (-1, 1):
            B.prop("chair_sled", u, -26.95 + 0.60 * sg, h, 180 + 90 * sg, 1)
    B.prop("drink_cooler", 41.85, S1 + 0.36, h, 90)
    B.prop("drink_cooler", 42.62, S1 + 0.36, h, 90)
    B.prop("bin_steel", 37.75, KN + 1.75, h, 0)
    B.prop("bin_steel", 31.35, -25.9, h, 0)
    B.prop("bin_grey", 27.6, S1 + 0.3, h, 90)
    # two long lines of light, one more in the corner
    for v in (-22.35, -25.0):
        for u in (31.2, 34.9, 38.6):
            strip_light(B, (u, v, top - 0.13), (u + 3.6, v, top - 0.13), r=0.03, lm=900, k=3900)
        for u in (32.4, 36.6, 41.4):
            m.cyl((u, v, top - 0.13), (u, v, top), 0.01, frame, 5)
    strip_light(B, (40.4, -28.5, top - 0.13), (43.2, -28.5, top - 0.13), r=0.03, lm=1000, k=3900)
    for u in (33.4, 36.8):
        strip_light(B, (u - 0.9, -27.8, top - 0.06), (u + 0.9, -27.8, top - 0.06), r=0.06, lm=1900, k=4100)
    for u, v in ((28.8, -23.2), (28.8, -26.6)):
        downlight(B, u, v, top, 0.16, 900, 3500, square=False)


def billiards(B):
    """Eight tables in two rows under the cream beams."""
    m, h = B.m, LO
    carpet(m, SN, S2, E1, N1, h)
    m.flat(rect(SN, S1, SN + 0.16, -24.30), h + 0.001, ("rubber", "#3a3c3c"))
    beams(B, SN + 0.45, S1, E1, N1)
    # south: a recess under a low beam, a pier standing out of it with two panels
    m.box(SN, S2, LOW, E1, S1, TOP, PALE, skip="SWET")
    p0, p1, pn = 50.75, 52.45, -28.75
    wall(B, (E1, S2), (SN, S2), h, LOW, PALE, base=BASE)
    wall(B, (SN + 0.16, S2), (SN + 0.16, S1), h, LOW, PALE, base=BASE)
    m.box(p0, S2, h, p1, pn, LOW, GREY, skip="BST")
    m.box(p0, S1, LOW, p1, pn, TOP, GREY, skip="ST")
    B.block(rect(p0, S2, p1, pn), h - 0.2, TOP)
    q = Paint(m, (p1, pn), (p0, pn), h)
    for x0, x1, z0 in ((0.22, 0.88, 1.0), (1.02, 1.38, 1.0)):
        q.k = 2
        q.box(x0, z0, x1, 2.0, "#cf8a2e")
        q.layer()
        q.box(x0, 1.84, x1, 2.0, "#39506b")
        for j in range(9):
            q.box(x0 + 0.05, 1.20 + 0.065 * j, x1 - 0.05 - 0.04 * (j % 3), 1.215 + 0.065 * j, "#5a3a14")
        q.box(x0 + 0.05, 1.04, x0 + 0.05 + (x1 - x0) * 0.5, 1.15, "#3f3a34")
    for a, b in ((SN + 0.5, p0 - 0.1), (p1 + 0.1, E1 - 0.05)):      # a shelf to sit at, along the recess
        m.box(a, S2, h + 1.0, b, S2 + 0.36, h + 1.05, WHITE_TOP, skip="S")
        n = int((b - a) / 1.5)
        for i in range(n):
            B.prop("stool_high", a + (b - a) * (i + 0.5) / n, S2 + 0.66, h, 270, 2)
        B.stop((a, S2 + 0.34), (b, S2 + 0.34), h + 0.2, h + 1.05)
    for u, s in ((47.3, 1), (56.8, 2)):
        B.prop("screen_rack" if s == 1 else "screen_game", u, S2 + 0.04, h + 1.75, 90)
        strip_light(B, (u - 2.2, -29.8, LOW - 0.05), (u + 2.2, -29.8, LOW - 0.05), r=0.035, lm=700, k=3800)
    # west: the box in the corner, the half wall in front of it
    bx, bv = 48.10, -22.40
    m.box(SN + 0.16, bv, h, bx, N1, h + 2.5, PALE, skip="BWN", top=("paint", "#5b666f"))
    B.block(rect(SN + 0.16, bv, bx, N1), h - 0.2, h + 2.5)
    q = Paint(m, (SN + 0.16, bv), (bx, bv), h)
    q.box(1.55, 0.0, 2.55, 2.10, "#6a757f")
    q.layer()
    q.box(1.60, 0.0, 2.50, 2.05, "#77838e")
    q.layer()
    q.box(2.36, 0.98, 2.42, 1.10, "#c4c6c8")
    half_wall(B, (48.65, N1), (48.65, -24.05), h, surf=PALE, over=0.13)
    half_wall(B, (48.65, -24.05), (46.60, -24.05), h, surf=PALE, over=0.13)
    B.prop("cue_rack", 47.3, bv - 0.01, h, 270)
    # north: window with its shelf, a column with a screen, glass doors into the coffee shop
    a, b, d0, d1 = *WINDOW, *GLASS_DOORS
    sill, head = 0.86, 2.15
    frame = ("alu", "#9ba1a4")
    wall(B, (SN + 0.16, N1), (E1, N1), h, TOP, PALE, base=BASE, t=-N1 + COFFEE[1], back=("paint", "#a9b3ba"), floor=h,
         gaps=[Gap(a - SN - 0.16, b - SN - 0.16, h + sill, h + head), Gap(d0 - SN - 0.16, d1 - SN - 0.16, h, h + head)])
    mid = (N1 + COFFEE[1]) / 2
    glazing(B, (a, mid), (b, mid), h + sill, h + head, step=1.45, frame=frame, w=0.06, d=0.10)
    m.box(a - 0.1, N1 - 0.34, h + sill - 0.05, b + 0.05, N1 + 0.02, h + sill, WHITE_TOP, skip="N")
    B.stop((a, N1 - 0.30), (b, N1 - 0.30), h, h + sill)
    for i in range(3):
        B.prop("stool_high", a + 1.0 + 1.85 * i, N1 - 0.68, h, 90, 2)
    m.box(55.85, N1 - 0.10, h, 56.50, N1, TOP - 0.55, GREY, skip="BNT")
    B.prop("screen_news", 56.17, N1 - 0.16, h + 2.62, 270)
    c0, c1 = 57.15, 59.05                                    # the doors stand open, a pane at either side
    m.flat(rect(d0, N1, d1, COFFEE[1]), h + 0.001, T_GREY)
    B.walk("coffee.billiards", rect(d0, N1 - 0.05, d1, COFFEE[1] + 0.05), h)
    glazing(B, (d0, mid), (d1, mid), h, h + head, step=(0.0, c0 - d0, c1 - d0, d1 - d0), transoms=(), frame=frame, w=0.06, d=0.10, gaps=[(c0 - d0, c1 - d0, 2.10 + h)])
    B.door("coffee.billiards", "open", (c0, mid), (c1, mid), h, 2.10, (0, -1), "coffee", "billiards", name="Coffee shop")
    for u, sg in ((c0 + 0.03, 1), (c1 - 0.03, -1)):          # the leaves, turned into the coffee shop
        v0, v1 = COFFEE[1] + 0.04, COFFEE[1] + 0.94
        for x0, x1, z0, z1 in ((v0, v0 + 0.07, 0.01, 2.08), (v1 - 0.07, v1, 0.01, 2.08), (v0, v1, 0.01, 0.24), (v0, v1, 1.98, 2.08), (v0, v1, 0.98, 1.05)):
            m.box(u - 0.022, x0, h + z0, u + 0.022, x1, h + z1, frame)
        m.upright((u, v0), (u, v1), h + 0.24, h + 1.98, "glass")
        B.stop((u, v0), (u, v1), h, h + 2.1, clear=True)
    exit_sign(B, 58.1, N1 - 0.10, h + 2.62, 90)
    # east: our own paintings
    wall(B, (E1, N1), (E1, S2), h, TOP, PALE, base=BASE)
    e = Paint(m, (E1, N1), (E1, S2), h)
    for i, x in enumerate((1.5, 3.55, 5.6, 7.6)):
        painting(e, x, 1.12, 1.18, 1.18, i)
    # tables: one row along the room, one across it
    n = 1
    for u in (50.72, 53.46, 56.20, 58.94):
        table(B, u, -23.75, 90, n)
        n += 1
    for u in (58.28, 54.30, 50.32, 46.34):
        table(B, u, -26.95, 0, n)
        n += 1
    for v in (-22.2, -24.9, -27.7):
        for u in (45.2, 50.6, 55.9):
            strip_light(B, (u, v, TOP - 0.62), (u + 4.4, v, TOP - 0.62), r=0.034, lm=950, k=3800, tubes=2, gap=0.16, seg=1.45)


def carpet(m, u0, v0, u1, v1, h):
    """The maze pattern: rows of ochre and taupe blocks, dark lines in them that turn from block to block. Read off the video by eye
    (blocks about 0.3 m, lines about 2 cm); which way each block turns is our own throw of the dice."""
    rng = np.random.default_rng(29)
    k = 0.32
    dark = ("carpet", "#5b524a")
    tones = [("carpet", c) for c in ("#877a66", "#7b736a", "#8d7d63", "#746e69", "#817462", "#706961")]
    nu, nv = math.ceil((u1 - u0) / k), math.ceil((v1 - v0) / k)
    for j in range(nv):
        a, b = v0 + k * j, min(v1, v0 + k * (j + 1))
        i, last = 0, -1
        while i < nu:                                       # a run of one colour, two to five blocks long
            n, c = int(rng.integers(2, 6)), int(rng.integers(len(tones)))
            c = (c + 1) % len(tones) if c == last else c
            m.flat(rect(u0 + k * i, a, min(u1, u0 + k * (i + n)), b), h, tones[c])
            i, last = i + n, c
        for i in range(nu):
            x0, x1 = u0 + k * i, min(u1, u0 + k * (i + 1))
            if x1 - x0 < 0.2 or b - a < 0.2:
                continue
            w, z, how = 0.011, h + 0.0022, int(rng.integers(5))
            for s in (0.17, 0.39, 0.61, 0.83):
                if how < 2:                                 # along the row
                    m.flat(rect(x0 + 0.02, a + (b - a) * s - w, x1 - 0.02 * (how + 1), a + (b - a) * s + w), z, dark)
                elif how < 4:                               # across it
                    m.flat(rect(x0 + (x1 - x0) * s - w, a + 0.02, x0 + (x1 - x0) * s + w, b - 0.02 * (how - 1)), z, dark)
                elif s < 0.7:                               # nested corners
                    x, y = x0 + (x1 - x0) * s, a + (b - a) * s
                    m.flat(rect(x - w, y - w, x + w, b - 0.02), z, dark)
                    m.flat(rect(x + w, y - w, x1 - 0.02, y + w), z, dark)


def table(B, u, v, yaw, n):
    B.prop("pool_table", u, v, LO, yaw)
    B.prop("pool_lamp", u, v, TOP - 0.55, yaw)
    r = math.radians(yaw)
    for sg in (-1, 1):                                       # its number on both long sides
        at = lambda x: (u + math.cos(r) * x * sg + math.sin(r) * 0.752 * sg, v + math.sin(r) * x * sg - math.cos(r) * 0.752 * sg)
        number(B.m, at(0.92), at(1.03), LO + 0.665, 0.045, n)


def painting(p, x, z, w, t, seed):
    """An abstract picture: fields of colour, arcs and a few lines. Nobody's portrait."""
    rng = np.random.default_rng(100 + seed)
    pal = [["#e6c33a", "#27343f", "#d9512c", "#f0ead8", "#3f7f8c"], ["#1f5fa0", "#f0ead8", "#e07a2c", "#14233a", "#8fb8c9"], ["#3b2a4a", "#d2558a", "#f1c65a", "#f0ead8", "#2f8a7a"], ["#ece6d6", "#b23a2e", "#2b3a48", "#d99a2b", "#7f9f6a"]][seed]
    p.k = 1
    p.box(x - 0.03, z - 0.03, x + w + 0.03, z + t + 0.03, "#5a4632")
    p.layer()
    p.box(x, z, x + w, z + t, pal[0])
    for k in range(4):
        p.layer()
        a, b = sorted(rng.uniform(0.04, 0.96, 2) * w)
        c, d = sorted(rng.uniform(0.04, 0.96, 2) * t)
        p.poly([(x + a, z + c), (x + max(b, a + 0.2 if a < w - 0.24 else b), z + c + 0.02), (x + max(b, a + 0.1), z + max(d, c + 0.1)), (x + a + 0.03, z + max(d, c + 0.12) - 0.02)], pal[1 + k % 4])
    p.layer()
    for k in range(3):
        r = float(rng.uniform(0.10, 0.20))
        cx, cz = x + float(rng.uniform(r + 0.03, w - r - 0.03)), z + float(rng.uniform(r + 0.03, t - r - 0.03))
        p.k += 1
        p.disc(cx, cz, r, pal[(k + 2) % 5], 22)
        p.k += 1
        p.disc(cx + r * 0.2, cz - r * 0.1, r * 0.55, pal[(k + 4) % 5], 18)
    for k in range(3):
        p.k += 1
        z0 = float(rng.uniform(0.15, 0.85)) * t
        line = [(x + 0.05 + (w - 0.1) * i / 12, z + min(t - 0.05, max(0.05, z0 + 0.14 * math.sin(i * (0.6 + 0.3 * k) + seed)))) for i in range(13)]
        p.ribbon(line, 0.045, pal[(k + 1) % 5])


ALU_ = ("alu", "#aeb3b5")


def coffee(B):
    """Behind the shop window on the east side of the atrium: the counter along the west wall, tables east of it, armchairs in the
    north half, a window and glass doors into the billiards on the south side (drawn there)."""
    B.zone("coffee", sees=["atrium", "bowling"])
    dark = len(B.lights)
    h = B.on("lower")
    m = B.m
    u0, v0, u1, v1 = COFFEE
    top = CEIL_L
    r = rect(u0, v0, u1, v1)
    line = 48.6                                              # tiles where people order, planks where they sit
    m.flat(rect(line, v0, u1, v1), h, ("plank", "#b9cbc6"), grain=(0, 1, 0))
    m.flat(rect(u0, v0, line, v1), h, ("tile", "#8f8a80"))
    m.flat(rect(line - 0.03, v0, line + 0.03, v1), h + 0.0015, "steel")
    B.walk("coffee", r, h, feel="wood")
    d0, d1 = S_L + 13.3, S_L + 16.2                          # the way in, see `el` in atrium.py
    B.walk("coffee.door", rect(E_L - 0.05, d0, u0 + 0.05, d1), h)
    m.flat(rect(E_L, d0, u0, d1), h, T_GREY)
    B.room("coffee.way", "corridor", rect(E_L, d0, u0, d1), h, h + 2.75, level="lower")
    for v, sg in ((d0, 1), (d1, -1)):
        q = [(E_L, v), (u0, v)]
        m.upright(*(q[::-1] if sg > 0 else q), h, h + 2.75, FRAME)
    m.face([(E_L, d0, h + 2.75), (E_L, d1, h + 2.75), (u0, d1, h + 2.75), (u0, d0, h + 2.75)], FRAME)
    joists(B, u0, v0, u1, v1, top, 0.55, 1.22, 0.24, CREAM, CREAM, "u")
    warm = ("paint", "#a9b3ba")
    # west wall: solid at both ends, the shop window between (drawn by the atrium zone, seen through from here)
    g0, g1 = S_L + 10.9 - v0, S_L + 17.4 - v0
    wall(B, (u0, v0), (u0, v1), h, top, warm, gaps=[Gap(g0, g1, h, h + 2.75)], base=BASE, reveal=False)
    wall(B, (u0, v1), (u1, v1), h, top, PALE, base=BASE)
    wall(B, (u1, v1), (u1, v0), h, top, warm, gaps=[Gap(3.0, 4.9, h, h + 2.14), Gap(17.6, 19.5, h, h + 2.14)], base=BASE)
    door_shut(B, "coffee.stairs", (u1, v1 - 3.0), (u1, v1 - 4.9), h, 2.14, "stair.el", "coffee", "Stairs", vision=(0.14, 0.9, 1.9))
    door_shut(B, "coffee.theater", (u1, v1 - 17.6), (u1, v1 - 19.5), h, 2.14, "theater", "coffee", "Theater", surf="mahogany")
    m.picture("theater", (u1 - 0.02, v1 - 16.9), (u1 - 0.02, v1 - 20.1), h + 2.35, h + 2.9)
    B.prop("plate_stairs", u1 - 0.01, v1 - 5.4, h + 1.6, 180)
    exit_sign(B, u1 - 0.4, v1 - 3.95, h + 2.8, 180)
    # counter along the west wall: till, pastry case, pick-up; machines and boards behind
    back, front = u0 + 0.65, u0 + 2.75
    lo, hi = v0 + 0.55, -11.35
    n0 = len(B.props.get("counter_plain", []))
    B.prop("counter_plain", front, hi - 0.85, h, 0, 3)
    B.prop("counter_plain", front, hi - 2.35, h, 0, 3)
    for i in range(2):
        B.prop("counter_food", front, hi - 3.85 - 1.5 * i, h, 0, 1)
    B.prop("counter_plain", front, hi - 6.85, h, 0, 3)
    wood = ("laminate", "#5a3a28")
    for v in (hi, lo):                                       # returns to the wall at both ends
        m.box(u0, v - 0.05, h, front + 0.3, v + 0.05, h + 1.04, wood, skip="BW", top=("solidstone", "#d9d6cc"))
        B.stop((u0, v), (front + 0.3, v), h - 0.2, h + 1.04)
    m.box(u0, lo, h, back, hi, h + 0.92, wood, skip="BW", top=("solidstone", "#d9d6cc"))
    B.block(rect(u0, lo, back, hi), h, h + 1.3)
    for v, w, z, c in ((-12.6, 0.75, 0.52, "#c3c6c7"), (-13.7, 0.75, 0.52, "#c3c6c7"), (-15.0, 0.3, 0.6, "#2b2e31"), (-15.5, 0.3, 0.6, "#2b2e31"), (-17.9, 0.9, 0.38, "#b9bcbd")):
        m.box(u0 + 0.12, v - w, h + 0.92, u0 + 0.56, v, h + 0.92 + z, ("steel", c), skip="BW")
    m.box(u0, lo + 0.1, h + 1.72, u0 + 0.28, hi - 0.1, h + 1.76, MAHOG, grain=(0, 1, 0))
    for i in range(19):                                      # cups and bags on the shelf
        v = hi - 0.35 - 0.44 * i
        if i % 5 != 3 and v > lo + 0.2:
            m.cyl((u0 + 0.15, v, h + 1.76), (u0 + 0.15, v, h + 1.76 + (0.13 if i % 2 else 0.2)), 0.045, ("satin", ["#f2efe6", "#6b3a28", "#2f5a4c"][i % 3]), 8, r2=0.05, caps=True)
    for i in range(3):
        B.prop("menu_%d" % (i + 1), u0 + 0.34, -13.0 - 2.0 * i, h + 2.5, 0)
    # the dark front over the counter, with the name and the rolled-up grille
    m.box(front - 0.10, lo, h + 2.55, front + 0.32, hi + 0.05, h + 3.40, ("satin", "#3b3f43"))
    m.picture("coffee", (front + 0.325, -17.4), (front + 0.325, -14.0), h + 2.68, h + 3.28)
    m.box(front - 0.02, lo, h + 2.44, front + 0.24, hi, h + 2.55, ("alu", "#8f9498"), skip="T")
    for v in (lo, hi):
        m.box(front + 0.02, v - 0.07, h, front + 0.20, v + 0.07, h + 2.55, ("satin", "#3b3f43"), skip="BT")
        B.block(rect(front + 0.02, v - 0.07, front + 0.20, v + 0.07), h, h + 2.55)
    for i in range(1, 7):
        B.spot("line.cafe.%d" % i, "queue", front + 0.95 + 0.8 * i, hi - 0.85 + 0.03 * i, 180, "coffee", h, of="counter_plain.%d.0" % n0, n=i)
    for i in range(5):
        B.prop("globe_pendant", front + 0.75, hi - 0.85 - 1.5 * i, top - 0.9, 0)
    B.prop("shelf_goods", 48.9, -19.4, h, 0)
    B.prop("bin_grey", 47.6, -10.3, h, 0)
    # tables in rows, armchairs by the north wall under three screens
    for i, (u, v) in enumerate([(u, v) for v in (-17.6, -14.9, -9.6, -7.0) for u in (51.2, 54.0, 56.8)]):
        if v == -14.9 and u < 52:
            continue
        B.prop("table_small", u, v, h, 0)
        for sg in (-1, 1):
            B.prop("chair_sled", u + 0.66 * sg, v, h, 90 + 90 * sg + 5 * ((i * 7) % 3 - 1), 1)
    for u in (49.4, 55.2):
        for du, dv, y in ((-1.25, 0.25, 0), (1.25, 0.25, 180), (0.0, 1.25, 270)):
            B.prop("lounge_round", u + du, -2.9 + dv, h, y, 3 if dv > 1 else 2)
        B.prop("table_low", u, -2.7, h, 0)
        B.prop("globe_pendant", u, -2.7, top - 0.55, 0)
    B.prop("sofa_low", 45.2, -2.0, h, 0, 0)
    for i in range(3):
        B.prop("shelf_low", 58.9 - 1.0 * i + 0.5, v1 - 0.17, h, 270)
    B.prop("planter", 44.5, -0.8, h, 0)
    B.prop("planter", 52.3, -0.7, h, 0)
    for u, s in ((47.6, "screen_weather"), (51.6, "screen_news"), (55.6, "screen_game")):
        B.prop(s, u, v1 - 0.04, h + 2.35, 270)
    for u in (47.0, 51.4, 55.8):
        for v in (-18.2, -14.2, -9.6, -4.6):
            downlight(B, u, v, top - 0.55, 0.14, 1700, 2900, square=False)
    for i in range(dark, len(B.lights)):
        B.lights[i]["lm"] *= 2.3
    B.room("coffee", "dining", r, h, top, "Coffee shop", level="lower", seats=30)
