"""What is on the wall screens of the lower level: five pictures of our own, drawn as flat glowing shapes, so no two screens in a row are
the same. The same case as the shared kit's screen_70. Fronts look along +x, the wall is at x = -0.05."""
import math

from ..kit import signs
from ..kit.furniture import BLACK
from ..kit.mesh import Mesh
from .letters import word

W, H = 0.778, 0.4305                                         # half the picture's width and height
_a, _b, _c, _d = signs.uv("laptop")                          # a spot of plain near-white on the shared sheet: colour comes from the tint
WHITE_UV = (_a[0] + (_b[0] - _a[0]) * 0.90, _a[1] + (_c[1] - _a[1]) * 0.30)


class Glow:
    """Drawing on the screen: x to the right and z up, both from its middle, in metres."""

    def __init__(self, m):
        self.m, self.k = m, 0

    def poly(self, pts, c):
        x = 0.0008 + 0.0009 * self.k
        self.m.face([(x, a, z) for a, z in pts], ("screen", c), uv=[WHITE_UV] * len(pts))

    def layer(self):
        self.k += 1

    def box(self, x0, z0, x1, z1, c):
        self.poly([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], c)

    def disc(self, x, z, r, c, n=16):
        self.poly([(x + r * math.cos(2 * math.pi * i / n), z + r * math.sin(2 * math.pi * i / n)) for i in range(n)], c)

    def text(self, x0, x1, z, size, t, c, align="c", font="sans"):
        word(self.m, (0.0, x0), (0.0, x1), z, size, t, ("screen", c), font, off=0.0012 + 0.0009 * self.k, align=align, uv=WHITE_UV)


def _screen(draw, sky):
    m, f = Mesh(), Mesh()
    w, h = 0.79, 0.455
    for mm in (m, f):
        mm.box(-0.05, -w, -h, 0.0, w, h, BLACK, skip="E")
        for a, b, lo, hi in (((0, -w), (0, w), h - 0.012, h), ((0, -w), (0, w), -h, -h + 0.022), ((0, -w), (0, -w + 0.012), -h, h), ((0, w - 0.012), (0, w), -h, h)):
            mm.upright(a, b, lo, hi, BLACK)
        g = Glow(mm)
        g.box(-W, -H + 0.005, W, H + 0.005, sky)
        g.layer()
        draw(g, mm is m)
    return dict(mesh={"": m, "_lod1": f}, size=[0.05, 1.58, 0.91], lod=9)


def screen_strike():
    """Pins flying, in the lanes' own colours."""
    def draw(g, near):
        g.poly([(-W, -H + 0.005), (W, -H + 0.005), (0.30, 0.02), (-0.30, 0.02)], "#c98a3c")
        g.layer()
        for x in (-0.36, 0.0, 0.36):
            g.poly([(x - 0.012, -H + 0.005), (x + 0.012, -H + 0.005), (x * 0.45 + 0.005, 0.02), (x * 0.45 - 0.005, 0.02)], "#8a5a22")
        g.layer()
        for x, z, turn in ((-0.42, 0.10, 38), (-0.20, 0.02, 12), (0.02, 0.09, -8), (0.24, 0.00, -26), (0.46, 0.12, -52)):
            r = math.radians(turn)
            at = lambda a, b: (x + (a * math.cos(r) + b * math.sin(r)), z + (-a * math.sin(r) + b * math.cos(r)))
            prof = [(0.020, -0.10), (0.042, -0.03), (0.034, 0.03), (0.016, 0.07), (0.022, 0.115), (0.008, 0.14)]
            left = [at(-a, b) for a, b in prof]
            g.poly([at(a, b) for a, b in prof] + left[::-1], "#f4f1e8")
            if near:
                g.layer()
                g.poly([at(-0.018, 0.062), at(0.018, 0.062), at(0.018, 0.074), at(-0.018, 0.074)], "#d0342c")
                g.k -= 1
        g.layer()
        g.disc(0.05, -0.20, 0.10, "#7b3fb0", 20 if near else 10)
        if near:
            g.layer()
            for x, z in ((0.03, -0.15), (0.07, -0.145), (0.055, -0.185)):
                g.disc(x, z, 0.012, "#2a1240", 8)
            g.text(-W, W, 0.27, 0.105, "STRIKE!", "#ffd23c")
    return _screen(draw, "#12245e")


def screen_rack():
    """A pool table from above, somebody's next shot and the club evening."""
    def draw(g, near):
        g.box(-0.62, -0.32, 0.34, 0.20, "#5a2f1c")
        g.layer()
        g.box(-0.57, -0.27, 0.29, 0.15, "#0f9a5a")
        g.layer()
        for x in (-0.57, -0.14, 0.29):
            for z in (-0.27, 0.15):
                g.disc(x, z, 0.030, "#101312", 10)
        g.layer()
        for i, (x, z, c) in enumerate(((0.05, -0.06, "#f0c02c"), (0.10, -0.03, "#2458c0"), (0.10, -0.09, "#d23028"), (0.15, 0.0, "#6a3a9a"), (0.15, -0.06, "#101214"), (0.15, -0.12, "#e8782a"), (-0.38, 0.02, "#f6f4ee"))):
            g.disc(x, z, 0.024, c, 12 if near else 6)
        if near:
            for i in range(9):
                x = -0.34 + 0.042 * i
                g.box(x, 0.012 - 0.008 * i, x + 0.02, 0.018 - 0.008 * i, "#dff2e6")
            for i, t in enumerate(("POOL", "CLUB", "THU", "8 PM")):
                g.text(0.37, W - 0.03, 0.10 - 0.115 * i, 0.062, t, "#f4e7c4" if i < 2 else "#ffb43c")
            g.text(-W, W, 0.28, 0.075, "BRING YOUR OWN LUCK", "#f4e7c4")
    return _screen(draw, "#1d2b2a")


def screen_news():
    """The house notices."""
    def draw(g, near):
        g.box(-W, 0.24, W, H + 0.005, "#e9a227")
        for i in range(4):
            z = 0.10 - 0.135 * i
            g.box(-0.70, z - 0.03, -0.42, z + 0.075, ("#2f7f9a", "#b8443a", "#4a8f4f", "#7a4fa0")[i])
            if not near:
                g.box(-0.36, z, 0.30 + 0.1 * (i % 3), z + 0.04, "#cfd8e4")
        g.layer()
        if near:
            g.text(-0.70, W, 0.295, 0.075, "TODAY IN THE UNION", "#1d2230", "l")
            for i, (a, b) in enumerate((("5 PM", "CHESS CLUB, UPSTAIRS"), ("6 PM", "KNITTING FOR ROBOTS"), ("7 PM", "OPEN MIC, NO PUNS"), ("LOST", "ONE SOCK, LANE 9"))):
                z = 0.10 - 0.135 * i
                g.text(-0.70, -0.42, z + 0.002, 0.045, a, "#f6f7f9")
                g.text(-0.36, W, z + 0.002, 0.048, b, "#e8edf4", "l")
    return _screen(draw, "#1a2a48")


def screen_game():
    """An old arcade game that never existed: a duck jumps for doughnuts."""
    def draw(g, near):
        g.disc(0.50, 0.24, 0.10, "#fff0a8", 14)
        for x, w, z, c in ((-0.55, 0.42, -0.02, "#4fae9a"), (0.10, 0.55, 0.05, "#3f9a88"), (0.62, 0.155, -0.04, "#4fae9a")):
            g.poly([(max(-W, x - w), -0.26), (min(W, x + w), -0.26), (x + w * 0.35, z), (x - w * 0.35, z)], c)
        g.layer()
        g.box(-W, -H + 0.005, W, -0.24, "#b5682f")
        g.box(-W, -0.27, W, -0.23, "#5fc24a")
        g.layer()
        for x, z, w in ((-0.30, -0.02, 0.17), (0.22, 0.08, 0.17)):
            g.box(x - w, z, x + w, z + 0.05, "#c9743a")
        for x, z in ((-0.42, 0.10), (-0.30, 0.10), (-0.18, 0.10), (0.14, 0.20), (0.30, 0.20)):
            g.disc(x, z, 0.034, "#f08bb4", 10 if near else 6)
        for x, z, w, h, c in ((-0.04, -0.12, 0.15, 0.09, "#ffd23c"), (0.05, -0.05, 0.08, 0.08, "#ffd23c"), (0.13, -0.03, 0.05, 0.025, "#f07f1e"), (-0.02, -0.16, 0.025, 0.04, "#f07f1e"), (0.05, -0.16, 0.025, 0.04, "#f07f1e")):
            g.box(x, z, x + w, z + h, c)
        g.layer()
        if near:
            for x, z in ((-0.42, 0.10), (-0.30, 0.10), (-0.18, 0.10), (0.14, 0.20), (0.30, 0.20)):
                g.disc(x, z, 0.012, "#7fd0f0", 8)
            g.box(0.09, -0.005, 0.105, 0.01, "#1a1a1a")
            g.box(-0.02, -0.09, 0.05, -0.055, "#e0a81c")
            g.text(-0.72, 0.0, 0.33, 0.050, "DUCK 004200", "#1c2c50", "l")
            g.text(-W, W, -0.375, 0.050, "PRESS START, NOBODY ELSE WILL", "#fff4d8")
    return _screen(draw, "#7fd0f0")


def screen_weather():
    """The weather, as always."""
    def draw(g, near):
        g.poly([(-W, -H + 0.005), (W, -H + 0.005), (W, -0.20), (0.35, -0.08), (-0.10, -0.22), (-0.45, -0.12), (-W, -0.24)], "#d9b45a")
        for i in range(12):
            a = 2 * math.pi * i / 12
            g.poly([(-0.42 + math.cos(a + q) * r, 0.14 + math.sin(a + q) * r) for q, r in ((-0.09, 0.185), (0.0, 0.25), (0.09, 0.185))], "#ffcf3a")
        g.layer()
        g.disc(-0.42, 0.14, 0.155, "#ffd84a", 22 if near else 12)
        g.poly([(-W, -H + 0.005), (W, -H + 0.005), (W, -0.34), (0.10, -0.25), (-W, -0.33)], "#9c8f3c")
        g.layer()
        if near:
            g.text(-0.10, W - 0.06, 0.10, 0.17, "72", "#ffffff", "l")
            g.text(0.24, W, 0.19, 0.055, "SUNNY", "#ffffff", "l")
            g.text(0.24, W, 0.10, 0.055, "AGAIN", "#ffffff", "l")
            for i, t in enumerate(("MON", "TUE", "WED", "THU")):
                x = -0.05 + 0.20 * i
                g.text(x, x + 0.16, 0.0, 0.034, t, "#eaf6ff")
                g.disc(x + 0.08, -0.05, 0.025, "#ffd84a", 10)
        else:
            g.box(-0.10, 0.10, 0.20, 0.26, "#ffffff")
    return _screen(draw, "#3f8fd0")


ITEMS = dict(screen_strike=screen_strike, screen_rack=screen_rack, screen_news=screen_news, screen_game=screen_game, screen_weather=screen_weather)
