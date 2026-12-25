"""The hall's own look: colours, and the parts that the shared kit does not have: panelling, arched windows, drapes, frieze,
cornice, panelled doors. Everything is drawn in wall coordinates (class W)."""
import math

import numpy as np

from ..kit.mesh import cross, dot, linear, normal, sub, tint_of, unit
from ..kit.parts import along
from . import facts as F

# ---------------------------------------------------------------------------------------------------------- colours
MEAN = {"mahogany": "#7a3f28", "oak": "#c39b70", "plank": "#8a4f34"}        # average colour of the kit's wood pictures


def over(layer, target):
    """Tint that makes a picture with a colour of its own come out as `target` on average."""
    c = [min(1.0, a / b) for a, b in zip(linear(target), linear(MEAN[layer]))]
    enc = lambda x: 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
    return (layer, "#" + "".join("%02x" % round(255 * enc(x)) for x in c))


# read off the three photos by eye, in daylight
WALL = ("paint", "#e6dcc0")
PLASTER = ("paint", "#ece6d2")
CEILING = ("gypsum", "#eee8d6")
RELIEF = ("gypsum", "#e9e4d4")
WOOD = over("mahogany", "#6b3b26")
WOOD_D = over("mahogany", "#552a18")
WOOD_L = over("oak", "#7c4527")
FRAME = ("satin", "#4b5249")                # window frames: dark grey green
DRAPE = ("fabric", "#6a5342")
PELMET = ("fabric", "#75604d")
PELMET_D = ("fabric", "#4a3a2e")
VELVET = ("fabric", "#8e1420")
BLACK = ("fabric", "#121214")
CARPET = ("fabric", "#6b6256")                # the kit's carpet picture is a striped entrance mat; plain weave comes closer to the photos
CARPET_D = ("fabric", "#37332f")
CONCRETE = ("paint", "#6f6d66")
STAGE_FLOOR = over("plank", "#3a2a20")
BRASS = ("chrome", "#b88a3e")
BRASS_M = ("alu", "#a57c3c")
TILE = ("terrazzo", "#c8b99a")
TILE_D = ("terrazzo", "#7a4a38")
SOFFIT = ("paint", "#6a645d")               # underside of the balcony
GLOW = ("lamp_soft", "#19d25a")
DOOR = over("oak", "#8a5a2e")               # the entrance leaves, as outside


# -------------------------------------------------------------------------------------------------- wall coordinates
class W:
    """A wall seen from the room: s runs to the right from a to b, h is the height, o the depth: negative stands out into
    the room, positive lies behind the face. The room is on the right-hand side of a -> b."""

    def __init__(self, m, a, b):
        self.m, self.a = m, a
        self.d, self.n, self.L = along(a, b)

    def p(self, s, o=0.0):
        return (self.a[0] + self.d[0] * s + self.n[0] * o, self.a[1] + self.d[1] * s + self.n[1] * o)

    def at(self, s, h, o=0.0):
        return (*self.p(s, o), h)

    def dir(self, s, h, o):
        """A direction given in wall coordinates."""
        return (self.d[0] * s + self.n[0] * o, self.d[1] * s + self.n[1] * o, h)

    def poly(self, pts, surf, o=0.0, **k):
        """Flat polygon in the wall's plane: [(s, h), ...] counter-clockwise."""
        self.m.face([self.at(s, h, o) for s, h in pts], surf, **k)

    def quad(self, s0, s1, lo, hi, surf, o=0.0, **k):
        """lo and hi may be functions of s: floors that slope."""
        f = lambda x, s: x(s) if callable(x) else x
        if s1 - s0 > 1e-4:
            self.poly([(s0, f(lo, s0)), (s1, f(lo, s1)), (s1, f(hi, s1)), (s0, f(hi, s0))], surf, o, **k)

    def turn(self, pts, to, surf, **k):
        """A face through points in wall coordinates [(s, h, o), ...], seen from the direction `to` = (s, h, o)."""
        towards(self.m, [self.at(*q) for q in pts], self.dir(*to), surf, **k)

    def bar(self, s0, s1, lo, hi, o0, o1, surf, skip="", front=None, **k):
        """A box from depth o0 (front) to o1. skip: F L R T B."""
        f = lambda x, s: x(s) if callable(x) else x
        l0, l1, h0, h1 = f(lo, s0), f(lo, s1), f(hi, s0), f(hi, s1)
        if "F" not in skip: self.poly([(s0, l0), (s1, l1), (s1, h1), (s0, h0)], front or surf, o0, **k)
        if "L" not in skip: self.turn([(s0, l0, o0), (s0, h0, o0), (s0, h0, o1), (s0, l0, o1)], (-1, 0, 0), surf, **k)
        if "R" not in skip: self.turn([(s1, l1, o0), (s1, h1, o0), (s1, h1, o1), (s1, l1, o1)], (1, 0, 0), surf, **k)
        if "T" not in skip: self.turn([(s0, h0, o0), (s1, h1, o0), (s1, h1, o1), (s0, h0, o1)], (0, 1, 0), surf, grain=self.dir(1, 0, 0))
        if "B" not in skip: self.turn([(s0, l0, o0), (s1, l1, o0), (s1, l1, o1), (s0, l0, o1)], (0, -1, 0), surf, grain=self.dir(1, 0, 0))

    def arc(self, c, h, r0, r1, a0, a1, n, o0, o1, surf, rims="io"):
        """A flat curved band between two radii, front at o0. rims: i, o = its inner and outer edge back to o1."""
        q = lambda r, a: (c + r * math.cos(a), h + r * math.sin(a))
        for i in range(n):
            t0, t1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
            self.poly([q(r0, t0), q(r1, t0), q(r1, t1), q(r0, t1)], surf, o0)
            t = (t0 + t1) / 2
            for k, r, sg in (("i", r0, -1), ("o", r1, 1)):
                if k in rims and r > 0:
                    self.turn([(*q(r, t0), o0), (*q(r, t1), o0), (*q(r, t1), o1), (*q(r, t0), o1)], (sg * math.cos(t), sg * math.sin(t), 0), surf)


def towards(m, pts, to, surf, **k):
    """A face turned so that it is seen from the direction `to`."""
    if dot(normal(pts), to) < 0:
        pts = pts[::-1]
    m.face(pts, surf, **k)


def sheet(m, P, surf, to, both=False, grain_i=True):
    """A bent surface through a grid of points P[i][j], smooth shaded, seen from the side `to` points at. The pattern runs along i."""
    P = np.asarray(P, float)
    ni, nj = P.shape[:2]
    n = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    flip = (n @ np.asarray(to, float)).sum() < 0
    if flip:
        n = -n
    u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[ni // 2], axis=0), axis=1))])
    v = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, nj // 2], axis=0), axis=1))])
    uv = np.stack([np.broadcast_to(u, (ni, nj)), np.broadcast_to(v[:, None], (ni, nj))], 2).reshape(-1, 2)
    if not grain_i:
        uv = uv[:, ::-1]
    tri = []
    for i in range(ni - 1):
        for j in range(nj - 1):
            a, b, c, d = i * nj + j, i * nj + j + 1, (i + 1) * nj + j + 1, (i + 1) * nj + j
            tri += [(a, b, c), (a, c, d)]
    p = P.reshape(-1, 3)
    a, b, c = (p[[t[k] for t in tri]] for k in range(3))
    w = np.cross(b - a, c - a)
    keep = np.linalg.norm(w, axis=1) > 1e-9
    good = np.einsum("ij,ij->i", w, n.reshape(-1, 3)[[t[0] for t in tri]] + n.reshape(-1, 3)[[t[2] for t in tri]]) >= 0
    tri = [t if g else t[::-1] for t, g, k in zip(tri, good, keep) if k]
    b = m._bucket(surf)
    b.add(p, n.reshape(-1, 3), uv, uv, tint_of(surf), tri)
    if both:
        b.add(p, -n.reshape(-1, 3), uv, uv, tint_of(surf), [t[::-1] for t in tri])


# --------------------------------------------------------------------------------------------------------- panelling
def panel(w, s0, s1, lo, hi, surf, o=0.0, inset=0.045, raise_=0.022):
    """One raised panel: a sloped border and a level field, standing out from the plane at depth o. lo, hi: heights or functions."""
    f = lambda x, s: x(s) if callable(x) else x
    A = [(s0, f(lo, s0)), (s1, f(lo, s1)), (s1, f(hi, s1)), (s0, f(hi, s0))]
    i = inset
    I = [(s0 + i, f(lo, s0 + i) + i), (s1 - i, f(lo, s1 - i) + i), (s1 - i, f(hi, s1 - i) - i), (s0 + i, f(hi, s0 + i) - i)]
    if I[1][0] <= I[0][0] or min(I[2][1] - I[1][1], I[3][1] - I[0][1]) <= 0:
        return
    for k in range(4):
        j = (k + 1) % 4
        w.m.face([w.at(*A[k], o), w.at(*A[j], o), w.at(*I[j], o - raise_), w.at(*I[k], o - raise_)], surf)
    w.poly(I, surf, o - raise_)


def panelling(w, s0, s1, lo, top, surf=WOOD, pitch=0.62, small=0.40, cap=True, o=-0.02, base=0.20, ends="", tall=True):
    """The wainscot: a skirting that follows the floor, tall panels, a row of small ones, a cap rail. lo: floor height, may slope.
    ends: L, R close the side towards an opening."""
    if s1 - s0 < 0.05:
        return
    f = lo if callable(lo) else (lambda s: lo)
    w.quad(s0, s1, f, top, surf, o)
    for k, s, sg in (("L", s0, -1), ("R", s1, 1)):
        if k in ends:
            w.turn([(s, f(s), o - 0.03), (s, top, o - 0.03), (s, top, 0), (s, f(s), 0)], (sg, 0, 0), surf)
    b = lambda s: f(s) + base
    w.quad(s0, s1, f, b, surf, o - 0.022)
    w.turn([(s0, b(s0), o - 0.022), (s1, b(s1), o - 0.022), (s1, b(s1) + 0.02, o), (s0, b(s0) + 0.02, o)], (0, 0.5, -1), surf, grain=w.dir(1, 0, 0))
    if cap:
        w.turn([(s0, top - 0.10, o), (s1, top - 0.10, o), (s1, top - 0.05, o - 0.045), (s0, top - 0.05, o - 0.045)], (0, -0.5, -1), surf, grain=w.dir(1, 0, 0))
        w.bar(s0, s1, top - 0.05, top, o - 0.045, 0.0, surf, skip="B" + ("" if "L" in ends else "L") + ("" if "R" in ends else "R"), grain=w.dir(1, 0, 0))
    n = max(1, round((s1 - s0) / pitch))
    t = top - 0.14
    for i in range(n):
        x0, x1 = s0 + (s1 - s0) * i / n + 0.04, s0 + (s1 - s0) * (i + 1) / n - 0.04
        if small and t - small - 0.07 - max(b(x0), b(x1)) > 0.3:
            panel(w, x0, x1, t - small, t, surf, o)
            if tall:
                panel(w, x0, x1, lambda s: b(s) + 0.07, t - small - 0.07, surf, o)
        else:
            panel(w, x0, x1, lambda s: b(s) + 0.07, t, surf, o)


def low_wall(m, a, b, lo, h, surf=WOOD, t=0.09, small=0, pitch=0.62):
    """A panelled screen that stands free, seen from both sides and from above. lo: floor height at a and at b."""
    L = math.dist(a, b)
    f = lambda s: lo[0] + (lo[1] - lo[0]) * s / L
    top = max(lo) + h
    d, n, _ = along(a, b)
    o = lambda p, k: (p[0] + n[0] * k, p[1] + n[1] * k)
    w = W(m, o(a, -t / 2 + 0.02), o(b, -t / 2 + 0.02))
    v = W(m, o(b, t / 2 - 0.02), o(a, t / 2 - 0.02))
    panelling(w, 0, L, f, top, surf, small=small, cap=False, pitch=pitch)
    panelling(v, 0, L, lambda s: f(L - s), top, surf, small=small, cap=False, pitch=pitch)
    for s, sg in ((0.0, -1), (L, 1)):
        w.turn([(s, f(s), -0.042), (s, top, -0.042), (s, top, t + 0.002), (s, f(s), t + 0.002)], (sg, 0, 0), surf)
    c = W(m, a, b)
    c.bar(-0.02, L + 0.02, top, top + 0.045, -t / 2 - 0.035, t / 2 + 0.035, surf, grain=c.dir(1, 0, 0))
    c.turn([(-0.02, top, t / 2 + 0.035), (L + 0.02, top, t / 2 + 0.035), (L + 0.02, top + 0.045, t / 2 + 0.035), (-0.02, top + 0.045, t / 2 + 0.035)], (0, 0, 1), surf, grain=c.dir(1, 0, 0))
    return top + 0.045


# ------------------------------------------------------------------------------------------------------ walls, trim
def arched_wall(w, s0, s1, lo, hi, c, r, sill, spring, surf, n=16):
    """Wall from s0 to s1 with a round-headed opening of half width r around c."""
    w.quad(s0, c - r, lo, hi, surf)
    w.quad(c + r, s1, lo, hi, surf)
    if sill > (lo(c) if callable(lo) else lo):
        w.quad(c - r, c + r, lo, sill, surf)
    q = lambda a: (c + r * math.cos(a), spring + r * math.sin(a))
    for i in range(n):
        p0, p1 = q(math.pi * i / n), q(math.pi * (i + 1) / n)
        w.poly([p1, p0, (p0[0], hi), (p1[0], hi)], surf)


def arched_reveal(w, c, r, sill, spring, depth, surf, n=16, o0=0.0, floor=True):
    """The four sides of that opening, from the face back to `depth`."""
    for sg in (-1, 1):
        w.turn([(c + sg * r, sill, o0), (c + sg * r, spring, o0), (c + sg * r, spring, depth), (c + sg * r, sill, depth)], (-sg, 0, 0), surf)
    if floor:
        w.turn([(c - r, sill, o0), (c + r, sill, o0), (c + r, sill, depth), (c - r, sill, depth)], (0, 1, 0), surf)
    for i in range(n):
        t0, t1 = math.pi * i / n, math.pi * (i + 1) / n
        t = (t0 + t1) / 2
        q = lambda a, o: (c + r * math.cos(a), spring + r * math.sin(a), o)
        w.turn([q(t0, o0), q(t1, o0), q(t1, depth), q(t0, depth)], (-math.cos(t), -math.sin(t), 0), surf)


def cornice(m, box, profile, surf):
    """A moulding round a rectangular room. box: u0, v0, u1, v1 of the walls; profile: [(distance from the wall, height), ...] going up."""
    u0, v0, u1, v1 = box
    R = lambda o: [(u0 + o, v0 + o), (u1 - o, v0 + o), (u1 - o, v1 - o), (u0 + o, v1 - o)]
    for (o0, h0), (o1, h1) in zip(profile, profile[1:]):
        a, b = R(o0), R(o1)
        for i, to in enumerate(((0, 1, -1), (-1, 0, -1), (0, -1, -1), (1, 0, -1))):
            j = (i + 1) % 4
            towards(m, [(*a[i], h0), (*a[j], h0), (*b[j], h1), (*b[i], h1)], to, surf, grain=sub((*a[j], 0), (*a[i], 0)))


def casing(w, s0, s1, lo, hi, surf=WOOD, width=0.13, out=0.045, top=None):
    """A frame around a door opening from s0 to s1."""
    w.bar(s0 - width, s0, lo, hi, -out, 0.0, surf, skip="B")
    w.bar(s1, s1 + width, lo, hi, -out, 0.0, surf, skip="B")
    w.bar(s0 - width - 0.02, s1 + width + 0.02, hi, hi + (top or width), -out - 0.015, 0.0, surf, grain=w.dir(1, 0, 0))


# --------------------------------------------------------------------------------------------------- windows, drapes
def hall_window(w, c, sill, spring, r, glass_o):
    """One of the tall windows: two broad lights under a cross bar, small panes at the sides, a fan with two rings."""
    fr, o0, o1 = FRAME, glass_o - 0.05, glass_o
    a = 0.062
    w.bar(c - r, c - r + a, sill, spring, o0, o1, fr, skip="LTB")
    w.bar(c + r - a, c + r, sill, spring, o0, o1, fr, skip="RTB")
    w.bar(c - r + a, c + r - a, sill, sill + 0.09, o0, o1, fr, skip="LRB")
    w.arc(c, spring, r - a, r, 0, math.pi, 16, o0, o1, fr, rims="i")
    k = 0.60 * r                                            # the inner frame
    for s, t, z in ((-k, 0.07, 0.02), (0.0, 0.055, 0.02), (k, 0.07, 0.02), (-(k + r - a) / 2, 0.026, 0), ((k + r - a) / 2, 0.026, 0), (-k / 2, 0.024, 0), (k / 2, 0.024, 0)):
        w.bar(c + s - t / 2, c + s + t / 2, sill + 0.09, spring, o0 - z + 0.012, o1, fr, skip="TB")
    rows = 7
    for i in range(1, rows + 1):
        h = sill + 0.09 + (spring - sill - 0.09) * i / rows
        big = i in (2, 4, rows)
        t = 0.075 if big else 0.024
        w.bar(c - r + a, c + r - a, h - t / 2, h + t / 2, o0 + (0 if big else 0.016), o1, fr, skip="LR", grain=None)
    w.arc(c, spring, k - 0.035, k + 0.035, 0, math.pi, 14, o0 - 0.008, o1, fr)
    w.arc(c, spring, k * 0.52, k * 0.52 + 0.028, 0, math.pi, 10, o0 + 0.012, o1, fr)
    for i in range(1, 10):
        t = math.pi * i / 10
        ray(w, c, spring, t, k + 0.035, r - a, 0.026, o0 + 0.014, fr)
    for i in range(1, 6):
        ray(w, c, spring, math.pi * i / 6, 0.0 if i == 3 else k * 0.52, k - 0.03, 0.024, o0 + 0.014, fr)
    round_pane(w, c, sill, spring, r, "glass_sky", glass_o)


def round_pane(w, c, sill, spring, r, surf, o, n=16):
    """A flat pane with a round head."""
    w.poly([(c - r, sill), (c + r, sill), (c + r, spring), (c - r, spring)], surf, o)
    q = lambda i: (c + r * math.cos(math.pi * i / n), spring + r * math.sin(math.pi * i / n))
    for i in range(n // 2):
        pts = [q(n - i), q(i), q(i + 1)] + ([q(n - i - 1)] if n - i - 1 > i + 1 else [])
        w.poly(pts, surf, o)


def ray(w, c, h, t, r0, r1, width, o, surf):
    e, q = (math.cos(t), math.sin(t)), (-math.sin(t) * width / 2, math.cos(t) * width / 2)
    P = lambda r, sg: (c + e[0] * r + q[0] * sg, h + e[1] * r + q[1] * sg)
    w.poly([P(r0, -1), P(r1, -1), P(r1, 1), P(r0, 1)], surf, o)


def drape(w, s0, s1, lo, hi, o, surf, fold=0.15, depth=0.06, seed=1, flare=0.0, both=False, per=4, rows=2):
    """Hanging cloth in folds of about `fold` metres; hangs in front of depth o. flare: how much wider it is at the bottom."""
    rng = np.random.default_rng(seed)
    n = max(2, round((s1 - s0) / fold))
    k = np.arange(n * per + 1)
    x = s0 + (s1 - s0) * k / (n * per)
    amp = np.repeat(0.7 + 0.5 * rng.random(n + 1), per)[:len(k)]
    ph = 2 * np.pi * k / per
    d = depth * amp * (0.5 - 0.5 * np.cos(ph)) if per > 2 else depth * (k % 2)
    x = x + np.interp(k, np.arange(n + 1) * per, (rng.random(n + 1) - 0.5) * fold * 0.35)
    x[0], x[-1] = s0, s1
    f = lambda q, s: q(s) if callable(q) else q
    P = []
    for r in range(rows):
        t = r / (rows - 1)
        mid = (s0 + s1) / 2
        P.append([w.at(mid + (sx - mid) * (1 + flare * (1 - t)), f(lo, sx) * (1 - t) + f(hi, sx) * t, o - dx * (1.25 - 0.5 * t)) for sx, dx in zip(x, d)])
    sheet(w.m, P, surf, w.dir(0, 0, -1), both)


def pelmet(w, c, half, top, low, r, spring, out=0.20):
    """The stiff brown board over a window, cut out along the arch, with short sides."""
    o = -out
    q = lambda a: (c + r * math.cos(a), spring + r * math.sin(a))
    n = 16
    for sg in (-1, 1):
        a, b = sorted((c + sg * half, c + sg * r))
        w.quad(a, b, low, top, PELMET, o)
        w.quad(a, b, low, low + 0.05, PELMET_D, o - 0.006)
        w.turn([(c + sg * half, low, o), (c + sg * half, top, o), (c + sg * half, top, 0), (c + sg * half, low, 0)], (sg, 0, 0), PELMET)
        w.turn([(a, low, o), (b, low, o), (b, low, 0), (a, low, 0)], (0, -1, 0), PELMET_D)
        w.turn([(c + sg * r, low, o), (c + sg * r, spring, o), (c + sg * r, spring, o + 0.03), (c + sg * r, low, o + 0.03)], (-sg, 0, 0), PELMET_D)
    for i in range(n):
        p0, p1 = q(math.pi * i / n), q(math.pi * (i + 1) / n)
        w.poly([p1, p0, (p0[0], top), (p1[0], top)], PELMET, o)
    w.arc(c, spring, r, r + 0.045, 0, math.pi, n, o - 0.006, o + 0.03, PELMET_D, rims="i")
    w.turn([(c - half, top, o), (c + half, top, o), (c + half, top, 0), (c - half, top, 0)], (0, 1, 0), PELMET)


# ----------------------------------------------------------------------------------------------------------- frieze
def figure(w, s, h, tall, rng, o):
    """A draped figure in low relief, made up here: no likeness of the ones in the hall, only their rhythm."""
    lean, turn_, folds = (rng.random() - 0.5) * 0.16, rng.random() * 6, rng.integers(3, 5)
    prof = [(0.0, 0.15, 0.030), (0.10, 0.145, 0.046), (0.34, 0.118, 0.052), (0.55, 0.088, 0.046), (0.70, 0.118, 0.052), (0.795, 0.105, 0.040), (0.83, 0.032, 0.026)]
    A = 7
    P = []
    for t, hw, dp in prof:
        cx = s + lean * tall * math.sin(t * 2.2)
        row = []
        for j in range(A):
            a = math.pi * j / (A - 1)
            k = 1 + 0.16 * math.cos(folds * 2 * a + turn_) * (1 - t)
            row.append(w.at(cx - hw * tall * math.cos(a), h + t * tall, o - dp * k * math.sin(a)))
        P.append(row)
    sheet(w.m, P, RELIEF, w.dir(0, 0, -1))
    cx = s + lean * tall * math.sin(0.9 * 2.2)
    P = [[w.at(cx - 0.062 * tall * math.sin(b) * math.cos(a), h + tall * (0.905 - 0.085 * math.cos(b)), o - 0.05 * math.sin(b) * math.sin(a)) for a in np.linspace(0, math.pi, 5)]
         for b in np.linspace(0.25, math.pi, 4)]
    sheet(w.m, P, RELIEF, w.dir(0, 0, -1))
    sx = s + lean * tall * math.sin(0.72 * 2.2)
    for sg in (-1, 1):                                      # arms: mostly hanging, some stretched out or raised
        a = rng.choice([-1.35, -1.1, -0.8, -0.3, 0.6])
        e = (sx + sg * (0.10 + 0.15 * math.cos(a)) * tall, h + (0.74 + 0.17 * math.sin(a)) * tall)
        b = a + rng.choice([0.0, 0.5, 1.0])
        f = (e[0] + sg * 0.15 * math.cos(b) * tall, min(h + tall * 0.99, e[1] + 0.17 * math.sin(b) * tall))
        for p, q in (((sx + sg * 0.09 * tall, h + 0.75 * tall), e), (e, f)):
            limb(w, p, q, 0.028 * tall, o)


def limb(w, p, q, r, o):
    L = math.dist(p, q) or 1.0
    e = (-(q[1] - p[1]) / L * r, (q[0] - p[0]) / L * r)
    P = [[w.at(a[0] + e[0] * k, a[1] + e[1] * k, o - d) for k, d in ((-1, 0.004), (0, 0.030), (1, 0.004))] for a in (p, q)]
    sheet(w.m, P, RELIEF, w.dir(0, 0, -1))


def frieze(w, s0, s1, lo, hi, seed):
    """White relief between two dark rails."""
    if s1 - s0 < 0.1:
        return
    w.quad(s0, s1, lo, hi, RELIEF, -0.012)
    for z0, z1 in ((lo - 0.075, lo), (hi, hi + 0.075)):
        w.bar(s0, s1, z0, z1, -0.055, 0.0, WOOD_D, grain=w.dir(1, 0, 0))
    rng = np.random.default_rng(seed)
    for gap, o, size in ((0.52, -0.004, 0.86), (0.37, -0.014, 0.93)):     # a flat row behind, a fuller one in front of it
        n = max(1, int((s1 - s0) / gap))
        for i in range(n):
            s = s0 + (s1 - s0) * (i + 0.5) / n + (rng.random() - 0.5) * 0.16
            figure(w, min(max(s, s0 + 0.2), s1 - 0.2), lo + 0.02, (hi - lo) * (size - 0.12 * rng.random()), rng, o)


# ------------------------------------------------------------------------------------------------------------ doors
LETTERS = {"E": [(0, 0, .26, 1), (.26, .8, 1, 1), (.26, .4, .85, .6), (.26, 0, 1, .2)], "I": [(.37, 0, .63, 1)], "T": [(0, .8, 1, 1), (.37, 0, .63, .8)]}


def exit_sign(w, c, h, o):
    """A small lit sign, letters 11 cm high. h: middle."""
    w.bar(c - 0.20, c + 0.20, h - 0.095, h + 0.095, o - 0.03, o, ("satin", "#10201a"))
    x = c - 0.155
    for ch in "EXIT":
        b, y, t = 0.062, h - 0.055, 0.11
        if ch == "X":
            for sg in (0, 1):
                q = [(0, 0), (.26, 0), (1, 1), (.74, 1)] if not sg else [(.74, 0), (1, 0), (.26, 1), (0, 1)]
                w.poly([(x + p[0] * b, y + p[1] * t) for p in q], GLOW, o - 0.032 - sg * 0.0006)
        else:
            for x0, y0, x1, y1 in LETTERS[ch]:
                w.quad(x + x0 * b, x + x1 * b, y + y0 * t, y + y1 * t, GLOW, o - 0.032)
        x += 0.082


def shut_leaf(w, s0, s1, lo, hi, surf, o, handle=1):
    """A closed panelled leaf with a push bar."""
    w.quad(s0, s1, lo, hi, surf, o)
    a, b = s0 + 0.10, s1 - 0.10
    panel(w, a, b, lo + 0.20, lo + 0.86, surf, o, 0.05, 0.018)
    panel(w, a, b, lo + 1.12, hi - 0.12, surf, o, 0.05, 0.018)
    w.quad(s0 + 0.03, s1 - 0.03, lo + 0.02, lo + 0.16, BRASS_M, o - 0.004)
    w.bar(s0 + 0.08, s1 - 0.08, lo + 0.955, lo + 1.015, o - 0.085, o - 0.055, BRASS_M)
    for s in (s0 + 0.08, s1 - 0.14):
        w.bar(s, s + 0.06, lo + 0.935, lo + 1.035, o - 0.09, o, BRASS_M, skip="")


def exit_doors(w, c, width, lo, head):
    """The double doors under the windows: panelled leaves in a wood frame, a low gable above with the EXIT sign."""
    h = width / 2
    w.quad(c - h, c + h, lo, head, ("satin", "#15110e"), 0.075)
    for a, b in ((c - h, c - 0.003), (c + 0.003, c + h)):
        shut_leaf(w, a, b, lo + 0.01, head, WOOD, 0.05)
    for sg in (-1, 1):
        w.turn([(c + sg * h, lo, 0.05), (c + sg * h, head, 0.05), (c + sg * h, head, -0.05), (c + sg * h, lo, -0.05)], (-sg, 0, 0), WOOD)
        a, b = sorted((c + sg * h, c + sg * (h + 0.16)))
        w.bar(a, b, lo, head, -0.07, 0.0, WOOD, skip="BT")
    w.turn([(c - h, head, 0.05), (c + h, head, 0.05), (c + h, head, -0.07), (c - h, head, -0.07)], (0, -1, 0), WOOD)
    e = h + 0.20
    t = head + 0.27
    w.bar(c - e, c + e, head, t, -0.12, 0.0, WOOD, grain=w.dir(1, 0, 0))
    g = h + 0.27
    w.bar(c - g, c + g, t, t + 0.05, -0.17, 0.0, WOOD_D, grain=w.dir(1, 0, 0))
    ap = t + 0.05 + 0.24
    w.poly([(c - g + 0.05, t + 0.05), (c + g - 0.05, t + 0.05), (c, ap - 0.03)], WOOD, -0.12)
    for sg in (-1, 1):                                      # raking cornice
        q = [(c + sg * g, t + 0.05), (c + sg * g, t + 0.10), (c, ap + 0.05), (c, ap)]
        w.turn([(*x, -0.17) for x in q], (0, 0, -1), WOOD_D)
        w.turn([(*q[1], -0.17), (*q[2], -0.17), (*q[2], 0), (*q[1], 0)], (sg * 0.2, 1, 0), WOOD_D)
        w.turn([(*q[0], -0.17), (*q[3], -0.17), (*q[3], -0.12), (*q[0], -0.12)], (-sg * 0.2, -1, 0), WOOD_D)
    exit_sign(w, c, head + 0.135, -0.12)


def handrail(m, pts, posts, foot, r=0.021, surf="steel"):
    """A round rail through 3D points on posts at the given fractions of its length; foot: height of the rail above the floor."""
    m.tube(pts, r, surf, 8, caps=True)
    seg = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    for t in posts:
        x = t * sum(seg)
        for (a, b), L in zip(zip(pts, pts[1:]), seg):
            if x <= L + 1e-9:
                p = tuple(a[i] + (b[i] - a[i]) * x / L for i in range(3))
                m.cyl((p[0], p[1], p[2] - foot), p, r * 0.85, surf, 6)
                break
            x -= L
