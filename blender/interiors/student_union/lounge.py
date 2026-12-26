"""The west side of the atrium's lower level after the 2024 tour video: benches under three paintings, the blue recess with the doors
to the bowling, the glass with the way there. Read off frames by eye; our ring is 2.2 m wide, the real one nearer 3.4 m, so tables are
slimmer and the recess is 1.3 m deep instead of about 2 m. Pictures, dots and lettering are our own."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, door_open, downlight, slot_light, wall
from . import facts as F
from .common import BASE, CONCRETE, NAVY, WHITE
from .letters import word

U0 = 27.00                                                  # the white wall, set back under the bulkhead
UB = 27.25                                                  # face of the bulkhead
STUB = (27.72, -19.50)                                      # how far the concrete stub stands out, its north face
REC = (31.72, 31.92)                                        # side wall of the recess
LOW = 3.45                                                  # height of the ceiling in the recess
BAND = 2.62
BLUE, GOLD = ("satin", "#1a58b4"), ("satin", "#e6a526")
BACKS = ((-19.44, -17.40), (-16.86, -14.80), (-14.26, -12.22))
STEEL = "chrome"
RED = ("satin", "#a8161c")


def build(B, W, S, h, top):
    """W, S: planes of the west and the south wall."""
    west(B, W, S, h, top)
    recess(B, W, S, h, top)
    for i, (a, b) in enumerate(BACKS):
        bench(B, i, a, b, h)
    pictures(B, h)
    small(B, W, S, h, top)


def west(B, W, S, h, top):
    m = B.m
    n0, zb = -12.20, h + BAND
    wall(B, (U0, STUB[1]), (U0, n0), h, zb, WHITE, base=BASE, floor=h)
    m.upright((W, n0), (U0, n0), h, zb, CONCRETE)           # the side of the column
    m.upright((UB, STUB[1]), (UB, n0), zb, top, NAVY)
    m.face([(U0, STUB[1], zb), (U0, n0, zb), (UB, n0, zb), (UB, STUB[1], zb)], ("satin", "#ded9ce"))
    m.upright((UB, n0), (W, n0), zb, top, NAVY)
    B.stop((UB, STUB[1]), (UB, n0), zb, top)
    slot_light(B, (UB - 0.05, STUB[1] + 0.1, zb), (UB - 0.05, n0 - 0.1, zb), w=0.06, lm=4200, k=3400)
    # concrete stub between the benches and the recess, with a pour joint
    u, v = STUB
    m.upright((u, v), (U0, v), h, top, CONCRETE)
    m.upright((u, S), (u, v), h, top, CONCRETE)
    m.box(u - 0.02, -20.16, h, u + 0.003, -20.14, h + LOW, ("cast", "#3b3831"), skip="TBW")
    B.block(rect(U0, S, u, v), h - 0.2, top)


def recess(B, W, S, h, top):
    m = B.m
    (r0, r1), v = REC, STUB[1]
    zc = h + LOW
    a, b = (r0, S), (STUB[0], S)
    g = (r0 - (W + 3.1), r0 - (W + 1.2))                    # the doors stay where they were
    wall(B, a, b, h, zc, BLUE, gaps=[Gap(*g, h, h + 2.14)], base=(("satin", "#d8d2c2"), 0.1, 0.008), floor=h)
    P = lambda s, o=0.0: (r0 - s, S - o)
    door_open(B, "sl.1", P(g[0]), P(g[1]), h, 2.14, "snack", "ring.l", "Bowling and billiards", surf=("satin", "#8d9491"), frame=("satin", "#d5d2c4"))
    for s0, s1, z0, z1 in ((g[0] - 0.05, g[0], 0, 2.19), (g[1], g[1] + 0.05, 0, 2.19), (g[0], g[1], 2.14, 2.19)):       # pale frame on the wall
        m.box(r0 - s1, S, h + z0, r0 - s0, S + 0.02, h + z1, ("satin", "#d5d2c4"), skip="SB")
    # side wall: gold towards the doors, white outside
    m.upright((r0, v), (r0, S), h, zc, GOLD)
    m.upright((r1, v), (r0, v), h, top, WHITE)
    m.upright((r1, S), (r1, v), h, top, WHITE)
    m.box(r0 - 0.008, S, h, r0, v, h + 0.1, ("satin", "#d8d2c2"), skip="EB")
    m.box(r1, S, h, r1 + 0.008, v, h + 0.1, BASE[0], skip="WB")
    B.block(rect(r0, S, r1, v), h - 0.2, top)
    # low ceiling
    m.flat(rect(STUB[0], S, r0, v), zc, ("gypsum", "#f0ede4"), up=False)
    m.upright((r0, v), (STUB[0], v), zc, top, WHITE)
    B.stop((r0, v), (STUB[0], v), zc, top)
    for u in (30.55, 28.75):
        downlight(B, u, S + 0.62, zc, 0.15, 2400, 3300, square=False)
    dots(m, a, b, h, g)
    c = r0 - (g[0] + g[1]) / 2
    for z, t in ((2.47, "BOWLING CENTER"), (2.29, "BILLIARDS ROOM")):
        word(m, (c + 1.2, S), (c - 1.2, S), h + z, 0.115, t, ("satin", "#e4e7ea"), "serif", gap=0.012, off=0.012, depth=0.0)
    # card reader, thermostat
    for z0, z1, w, col in ((1.18, 1.32, 0.10, "#d9d8d2"), (1.00, 1.10, 0.05, "#17181a")):
        x = r0 - g[0] + 0.17
        m.box(x - w / 2, S, h + z0, x + w / 2, S + 0.025, h + z1, ("satin", col), skip="S")


def dots(m, a, b, h, g):
    """The gold corner rolls away in balls, smaller the further they get; some of them hit pins."""
    from .lower import Paint
    p = Paint(m, a, b, h)
    gold, blue = GOLD[1], BLUE[1]
    k, x1, z0 = 0.17, 1.30, 1.75                             # grid, where the solid gold ends along the ceiling and down the corner
    f = lambda x, z: x / x1 + (LOW - z) / (LOW - z0)
    cols, rows = int(3.0 / k), int((LOW - 0.35) / k)
    for j in range(rows):                                   # solid part in rows, stepped like the grid
        z = LOW - k * (j + 1)
        n = 0
        while f((n + 1) * k, z) < 1.12: n += 1
        if n: p.box(0, z, n * k, z + k, gold)
    p.layer()
    pins = {(9, 4), (4, 10), (12, 2)}
    for j in range(rows):
        for i in range(cols):
            x, z = (i + 0.5) * k + (0.5 * k if j % 2 else 0), LOW - (j + 0.5) * k
            s = f(x + k / 2, z - k / 2)
            if s < 1.12 or s > 2.05: continue
            if g[0] - 0.12 < x < g[1] + 0.12 and z < 2.72: continue
            t = (2.05 - s) / 0.93
            if (i, j) in pins: continue
            if t < 0.45 and (i * 7 + j * 5) % 3 == 0: continue
            p.disc(x, z, k * (0.17 + 0.36 * t), gold, 14)
    p.layer()
    for x, z, w in ((2.32, 3.02, 12), (0.86, 1.62, -14), (0.32, 0.88, 9)):
        p.pin(x, z, 0.30, w, "#eef0ee", "#d99a20")


def bench(B, i, v0, v1, h):
    """Bench built against the wall: leaning patterned back, grey seat on a dark base, in front a grey table on chrome feet."""
    m = B.m
    u, back, seat, front = U0, h + 1.02, h + 0.46, U0 + 0.50
    pat, edge, dark = ("dots", "#ffffff"), ("fabric", "#4c4335"), ("satin", "#1c1b1a")
    m.box(u, v0 + 0.03, h, front - 0.06, v1 - 0.03, h + 0.33, dark, skip="WB")
    m.box(u, v0, h + 0.33, front, v1, seat, ("leather", "#8b8580"), skip="W")
    a, b = u + 0.15, u + 0.07
    m.face([(a, v0, seat), (a, v1, seat), (b, v1, back), (b, v0, back)], pat, grain=(0, 1, 0))
    m.face([(b, v0, back), (b, v1, back), (u, v1, back), (u, v0, back)], edge)
    m.face([(u, v0, seat), (a, v0, seat), (b, v0, back), (u, v0, back)], edge)
    m.face([(a, v1, seat), (u, v1, seat), (u, v1, back), (b, v1, back)], edge)
    B.block(rect(u, v0, front, v1), h - 0.2, back)
    for k in range(3):
        B.spot("lounge.%d.%d" % (i, k), "seat", front + 0.12, v0 + (v1 - v0) * (k + 0.5) / 3, 0, "ring.l", h, seat=0.46)
    c, long = (v0 + v1) / 2, i != 1
    t0, t1, w = u + 0.47, u + 1.00, 0.80 if long else 0.33
    m.box(t0, c - w, h + 0.715, t1, c + w, h + 0.745, ("laminate", "#83827e"))
    for v in ((c - w + 0.32, c + w - 0.32) if long else (c,)):
        q = (t0 + t1) / 2
        m.cyl((q, v, h + 0.02), (q, v, h + 0.715), 0.032, STEEL, 12)
        m.cyl((q, v, h), (q, v, h + 0.022), 0.20, STEEL, 20, r2=0.17, caps=True)
    B.block(rect(t0, c - w, t1, c + w), h - 0.2, h + 0.745)
    for k in range(3) if long else (1,):
        B.prop("chair_mesh", u + 1.10, c + (k - 1) * 0.53, h, 180 + (4, -5, 7)[(k + i) % 3])


# ---------------------------------------------------------------------------------------------------- pictures
class Canvas:
    """One painting in its frame. Coordinates 0..1 across and up; built from flat strokes that lie on each other."""

    def __init__(self, B, v, z, w, t, seed, ground):
        import numpy as np
        from .lower import Paint
        m, u = B.m, U0
        m.box(u, v - w / 2 - 0.03, z - 0.03, u + 0.035, v + w / 2 + 0.03, z + t + 0.03, ("mahogany", "#8a5a3a"), skip="W")
        self.p = Paint(m, (u + 0.036, v - w / 2), (u + 0.036, v + w / 2), z)
        self.w, self.t, self.r = w, t, np.random.default_rng(seed)
        self.p.box(0, 0, w, t, ground)
        self.p.layer()

    def poly(self, pts, c): self.p.poly([(x * self.w, y * self.t) for x, y in pts], c, "paint")

    def shape(self, pts, c, n=5):
        """A smooth closed outline through the points, wound the right way round."""
        k, out = len(pts), []
        for i in range(k):
            a, b, d, e = (pts[(i + j) % k] for j in (-1, 0, 1, 2))
            for s in range(n):
                t = s / n
                out.append(tuple(0.5 * (2 * b[q] + (d[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * d[q] - e[q]) * t * t + (3 * b[q] - a[q] - 3 * d[q] + e[q]) * t ** 3) for q in (0, 1)))
        out = [(min(1, max(0, x)), min(1, max(0, y))) for x, y in out]
        out = [q for i, q in enumerate(out) if math.dist(q, out[i - 1]) > 1e-4]
        from ..kit.mesh import area2
        self.poly(out if area2(out) > 0 else out[::-1], c)

    def oval(self, x, y, rx, ry, c, n=18, turn=0.0):
        r = math.radians(turn)
        q = [(math.cos(2 * math.pi * i / n) * rx, math.sin(2 * math.pi * i / n) * ry) for i in range(n)]
        self.poly([(x + a * math.cos(r) - b * math.sin(r), y + a * math.sin(r) + b * math.cos(r)) for a, b in q], c)

    def strokes(self, n, cols, x=(0, 1), y=(0, 1), size=(0.14, 0.05), lean=60):
        for _ in range(n):
            L, w = size[0] * self.r.uniform(0.6, 1.3), size[1] * self.r.uniform(0.6, 1.3)
            a = math.radians(lean + self.r.uniform(-28, 28))
            dx, dy = math.cos(a) * L / 2, math.sin(a) * L / 2
            px, py = -math.sin(a) * w / 2, math.cos(a) * w / 2
            ex, ey = abs(dx) + abs(px), abs(dy) + abs(py)
            f = min(1, 0.49 * (x[1] - x[0]) / ex, 0.49 * (y[1] - y[0]) / ey)       # short enough for its field
            dx, dy, px, py, ex, ey = (f * q for q in (dx, dy, px, py, ex, ey))
            cx, cy = self.r.uniform(x[0] + ex, x[1] - ex), self.r.uniform(y[0] + ey, y[1] - ey)
            c = cols[int(self.r.integers(len(cols)))]
            self.poly([(cx - dx - px * 0.5, cy - dy - py * 0.5), (cx + dx - px, cy + dy - py), (cx + dx + px * 0.6, cy + dy + py * 0.6), (cx - dx + px, cy - dy + py)], c)

    def layer(self): self.p.layer()


def pictures(B, h):
    heron(Canvas(B, -17.13, h + 1.10, 1.02, 1.18, 3, "#c4561d"))
    pin(Canvas(B, -15.60, h + 1.10, 1.02, 1.18, 5, "#1f1b18"))
    squirrel(Canvas(B, -13.86, h + 1.08, 1.16, 1.22, 9, "#d9a82c"))
    m = B.m
    for v in (-16.50, -14.96, -13.14):                      # little labels beside them
        m.box(U0, v - 0.04, h + 1.42, U0 + 0.004, v + 0.04, h + 1.47, ("satin", "#f3f1ea"), skip="W")
    m.box(U0, -13.06, h + 1.12, U0 + 0.03, -12.86, h + 1.30, ("satin", "#ecebe5"), skip="W")
    m.box(U0 + 0.03, -13.02, h + 1.16, U0 + 0.034, -12.90, h + 1.26, ("satin", "#cfd2cf"), skip="W")


def heron(c):
    """A heron in a green coat before a hot orange ground."""
    c.strokes(46, ["#d9702a", "#b8431a", "#e08a34", "#a63a1c", "#cf5f1f"], size=(0.30, 0.10))
    c.layer()
    c.shape([(0.08, 0.0), (0.16, 0.24), (0.36, 0.36), (0.62, 0.36), (0.84, 0.22), (0.92, 0.0)], "#5f6b3c")
    c.layer()
    c.strokes(26, ["#74804a", "#4a5530", "#8a9258"], (0.18, 0.84), (0.0, 0.28), (0.2, 0.05), 75)
    c.layer()
    c.shape([(0.40, 0.30), (0.37, 0.48), (0.46, 0.60), (0.44, 0.74), (0.52, 0.84), (0.63, 0.78), (0.61, 0.62), (0.56, 0.50), (0.60, 0.30)], "#cfd3cc")
    c.poly([(0.36, 0.38), (0.50, 0.24), (0.47, 0.18), (0.30, 0.32)], "#e8dfc4")
    c.poly([(0.64, 0.38), (0.72, 0.32), (0.55, 0.18), (0.50, 0.24)], "#d8cda9")
    c.layer()
    c.strokes(14, ["#aeb6b4", "#e4e5de", "#8f9b9e"], (0.41, 0.60), (0.34, 0.72), (0.14, 0.03), 85)
    c.shape([(0.44, 0.80), (0.50, 0.92), (0.62, 0.90), (0.66, 0.80), (0.58, 0.72), (0.48, 0.72)], "#dfe1da")
    c.layer()
    c.poly([(0.63, 0.86), (0.62, 0.77), (0.96, 0.75)], "#c98a22")
    c.poly([(0.62, 0.80), (0.62, 0.77), (0.96, 0.75)], "#7d4d16")
    c.shape([(0.44, 0.86), (0.54, 0.93), (0.61, 0.87), (0.50, 0.86), (0.30, 0.80), (0.20, 0.72), (0.32, 0.84)], "#27313c")
    c.oval(0.575, 0.835, 0.030, 0.026, "#f0c93c")
    c.layer()
    c.oval(0.58, 0.835, 0.014, 0.014, "#15130f")


def pin(c):
    """A very serious bowling pin in a ruff."""
    c.strokes(40, ["#2b2420", "#17130f", "#352b22", "#241f1f"], size=(0.34, 0.12))
    c.layer()
    c.shape([(0.05, 0.0), (0.14, 0.20), (0.34, 0.30), (0.66, 0.30), (0.86, 0.20), (0.95, 0.0)], "#4d3a22")
    c.layer()
    c.strokes(22, ["#644b2a", "#3a2b1a", "#7a5f36"], (0.14, 0.86), (0.0, 0.22), (0.2, 0.05), 80)
    c.shape([(0.42, 0.28), (0.35, 0.42), (0.36, 0.56), (0.42, 0.68), (0.405, 0.78), (0.44, 0.88), (0.50, 0.915), (0.56, 0.88), (0.595, 0.78), (0.58, 0.68), (0.64, 0.56), (0.65, 0.42), (0.58, 0.28)], "#e9e0c9")
    c.layer()
    c.shape([(0.56, 0.30), (0.60, 0.44), (0.585, 0.58), (0.545, 0.70), (0.56, 0.82), (0.53, 0.905), (0.59, 0.84), (0.595, 0.76), (0.58, 0.68), (0.64, 0.56), (0.65, 0.42), (0.60, 0.30)], "#b7a581")
    for y in (0.665, 0.700):
        c.poly([(0.415, y), (0.585, y), (0.588, y + 0.018), (0.412, y + 0.018)], "#a3282a")
    c.layer()
    for k in range(11):                                     # the ruff
        a = math.pi * (1.02 + 0.96 * k / 10)
        c.oval(0.50 + 0.20 * math.cos(a), 0.40 + 0.13 * math.sin(a), 0.058, 0.040, ["#e8ebe8", "#c9d2d6"][k % 2], 12, math.degrees(a))
    for x in (0.455, 0.545):
        c.oval(x, 0.565, 0.030, 0.018, "#f7f3e6", 12)
    c.shape([(0.425, 0.500), (0.46, 0.515), (0.50, 0.505), (0.54, 0.515), (0.575, 0.500), (0.54, 0.488), (0.50, 0.495), (0.46, 0.488)], "#5b3b22")
    c.layer()
    for x in (0.460, 0.550):
        c.oval(x, 0.563, 0.012, 0.014, "#1a1410", 10)
    c.poly([(0.415, 0.600), (0.480, 0.592), (0.480, 0.602), (0.420, 0.612)], "#5b3b22")
    c.poly([(0.520, 0.592), (0.585, 0.600), (0.580, 0.612), (0.520, 0.602)], "#5b3b22")


def squirrel(c):
    """A squirrel over its morning coffee."""
    c.strokes(60, ["#e8c544", "#c98d22", "#f0d873", "#b9781f", "#dcb038"], size=(0.30, 0.09), lean=80)
    c.layer()
    c.shape([(0.72, 0.10), (0.94, 0.30), (0.95, 0.58), (0.84, 0.82), (0.66, 0.86), (0.70, 0.70), (0.78, 0.54), (0.70, 0.34)], "#8f4a1e")
    c.layer()
    c.strokes(20, ["#b0622a", "#6f3714", "#c77a3a"], (0.72, 0.92), (0.26, 0.74), (0.18, 0.04), 80)
    c.shape([(0.24, 0.0), (0.26, 0.26), (0.38, 0.46), (0.60, 0.46), (0.74, 0.26), (0.78, 0.0)], "#a7bfd0")
    c.layer()
    c.strokes(24, ["#c8d9e2", "#7f9db4", "#e2d79a"], (0.30, 0.72), (0.0, 0.40), (0.18, 0.05), 70)
    c.poly([(0.36, 0.76), (0.44, 0.74), (0.37, 0.92)], "#8a4519")
    c.poly([(0.54, 0.76), (0.62, 0.74), (0.63, 0.91)], "#8a4519")
    c.shape([(0.30, 0.56), (0.32, 0.72), (0.46, 0.80), (0.62, 0.74), (0.66, 0.58), (0.56, 0.45), (0.40, 0.44)], "#b5652b")
    c.layer()
    c.shape([(0.33, 0.52), (0.40, 0.60), (0.50, 0.58), (0.54, 0.50), (0.48, 0.43), (0.38, 0.44)], "#edd9b4")
    c.strokes(10, ["#cf8242", "#96501f"], (0.40, 0.64), (0.62, 0.76), (0.09, 0.03), 40)
    c.layer()
    for x in (0.395, 0.555):                                # round glasses
        c.oval(x, 0.64, 0.066, 0.062, "#1d2a3a")
    c.poly([(0.44, 0.645), (0.51, 0.645), (0.51, 0.658), (0.44, 0.658)], "#1d2a3a")
    c.oval(0.425, 0.555, 0.024, 0.018, "#3a1f16", 12)
    c.layer()
    for x in (0.395, 0.555):
        c.oval(x, 0.64, 0.050, 0.047, "#dfe6dc")
    c.layer()
    for x in (0.385, 0.545):
        c.oval(x, 0.638, 0.022, 0.024, "#17120e", 12)
    c.poly([(0.26, 0.14), (0.46, 0.14), (0.48, 0.34), (0.24, 0.34)], "#a8332a")
    c.layer()
    c.oval(0.36, 0.34, 0.12, 0.024, "#3a2012")
    c.oval(0.27, 0.22, 0.055, 0.040, "#b5652b", 14, 20)
    c.oval(0.45, 0.22, 0.055, 0.040, "#b5652b", 14, -20)
    c.strokes(5, ["#f6edd0", "#fbf6e4"], (0.27, 0.45), (0.37, 0.50), (0.09, 0.012), 85)


# ---------------------------------------------------------------------------------------------------- small things
def small(B, W, S, h, top):
    m = B.m
    pale = ("powder", "#dcd8cc")
    z = top - 0.72
    # the thick white pipe along the bulkhead, ending in the recess
    m.tube([(UB + 0.42, -12.60, z + 0.62), (UB + 0.42, -12.60, z), (UB + 0.42, -18.4, z), (UB + 0.42, -19.2, z - 0.10)], 0.055, pale, 10, caps=True)
    for v in (-14.2, -16.4, -18.4):
        m.cyl((UB + 0.42, v - 0.05, z), (UB + 0.42, v + 0.05, z), 0.070, pale, 10, caps=True)
        m.cyl((UB + 0.42, v + 0.2, z), (UB + 0.42, v + 0.2, top), 0.008, "steel", 5)
    # conduit with the fire bells
    m.tube([(UB + 0.02, -12.35, zc := top - 0.52), (UB + 0.02, STUB[1] + 0.1, zc)], 0.013, ("satin", "#26343c"), 6)
    for v in (-13.0, -15.1, -17.2, -19.0):
        m.box(UB, v - 0.05, zc + 0.02, UB + 0.05, v + 0.05, zc + 0.15, RED, skip="W")
        m.box(UB + 0.05, v - 0.035, zc + 0.04, UB + 0.065, v + 0.035, zc + 0.10, ("satin", "#efeee8"), skip="W")
        m.cyl((UB, v, zc - 0.08), (UB + 0.06, v, zc - 0.08), 0.075, RED, 16, r2=0.055, caps=True)
    # the way to the bowling on the green glass north of the column
    ink = ("satin", "#dfe6e4")  # navy on the real glass, which shines; ours is darker
    v, zt = -9.42, h + 1.62
    word(m, (W, v), (W, v + 1.9), zt, 0.082, "BOWLING CENTER", ink, "serif", gap=0.008, off=0.006, align="l")
    a = lambda s, q: (W + 0.006, v + s, zt + 0.32 + q)
    m.face([a(0, 0), a(0.11, -0.10), a(0.155, -0.10), a(0.07, 0)], ink)
    m.face([a(0, 0), a(0.07, 0), a(0.155, 0.10), a(0.11, 0.10)], ink)
    m.face([a(0.05, -0.018), a(0.26, -0.018), a(0.26, 0.018), a(0.05, 0.018)], ink)
    B.prop("bin_grey", W + 0.36, -11.55, h, 0)
    B.prop("planter", REC[0] - 0.36, STUB[1] - 0.45, h, 30)
    B.prop("exit_sign", 29.9, STUB[1] + 0.35, h + 3.02, 90)
