"""Which part wears what: ties the shapes of both men to their mosaics, bronze and drawn details."""
import math

import numpy as np

import carlos
import decor as dc
import limbs as lb
import mosaic as mo
import paint
import sdf as S
import smith
from bake import hexlin
from mosaic import F32, wave
from paint import S_unit

SIX = [(0, 0, 1), (0, 0, -1), tuple(smith.BOX_B[0]), tuple(-smith.BOX_B[0]), tuple(smith.BOX_B[1]), tuple(-smith.BOX_B[1])]  # faces of the box
BUDGET = 106000       # triangles for both figures
BUDGET_LOD1 = 6800


class Part:
    def __init__(self, name, field, lo, hi, h, budget, painter, density=1.0, dirs=None, sharp=None, weight=None, seed=0):
        self.name, self.field, self.lo, self.hi, self.h, self.budget, self.paint = name, field, lo, hi, h, budget, painter
        self.density, self.dirs, self.sharp, self.weight, self.seed = density, dirs, sharp, weight, seed


# ---------------------------------------------------------------------------------------------- clothes
STRIPES = {
    "s_trousers": [paint.SideStripe(-1, [(1.76, 0.372), (1.9, 0.383), (2.1, 0.40), (2.3, 0.424), (2.5, 0.44), (2.7, 0.458), (2.9, 0.472), (3.1, 0.485), (3.5, 0.49)], 1.70, 3.6, cuff=1.90, seed=1),
                   paint.SideStripe(1, [(1.76, 0.335), (1.9, 0.350), (2.1, 0.372), (2.3, 0.392), (2.5, 0.410), (2.7, 0.432), (3.0, 0.462), (3.5, 0.485)], 1.70, 3.6, cuff=1.90, seed=2)],
    "c_trousers": [paint.SideStripe(-1, [(1.07, -1.93), (1.3, -1.90), (1.6, -1.885), (1.9, -1.862), (2.2, -1.845), (2.7, -1.825), (3.0, -1.82)], 1.0, 3.0, cuff=1.235, seed=3),
                   paint.SideStripe(1, [(1.05, -1.90), (1.3, -1.885), (1.6, -1.862), (2.0, -1.83), (2.4, -1.80), (3.0, -1.78)], 1.0, 3.0, cuff=1.235, seed=4)],
}
HEM = [(0.0, 0.047, "navy"), (0.047, 0.076, "stripe"), (0.076, 0.096, "navy"), (0.096, 0.125, "stripe"), (0.125, 0.152, "navy")]
CUFF = [(0.0, 0.050, "navy"), (0.050, 0.079, "stripe"), (0.079, 0.105, "navy"), (0.105, 0.134, "stripe")]
HEM_C = [(0.0, 0.048, "navy"), (0.048, 0.076, "stripe"), (0.076, 0.124, "navy"), (0.124, 0.152, "stripe")]


def cuff(sleeve, end, at, seed):
    """Striped knitted cuff at the end of a sleeve."""
    def where(P):
        s, th = sleeve.coords(P)[:2]
        return F32(end) - s, th

    def only(P, N):
        return np.abs(sleeve(P, caps=False) + F32(0.012)) < F32(0.026)

    at = np.array(at)
    return dc.Rows(where, sleeve, end - 0.06, CUFF, piece=0.074, lo=at - 0.24, hi=at + 0.24, only=only, seed=seed)


def smith_band(P):
    q = smith.settle(P)
    return q[:, 2] - F32(smith.BAND[0]), smith._torso.coords(q)[1]


def carlos_hem(P):
    return P[:, 2] - carlos.hem_height(P), carlos._coat.coords(P)[1]


def comb(name, hems, top, solid):
    """Six-sided tiles for a pair of trousers: two courses in the turned-up cuff, level courses above it."""
    low, cuff_top = hems
    rows = [low + 0.040, low + 0.040 + (cuff_top - low) / 2]
    z = cuff_top + 0.036
    while z < top:
        rows.append(z)
        z += 0.0715
    return paint.Honeycomb(rows, 0.080, STRIPES[name], solid)


def suit(name, i):
    if name == "s_trousers":
        z = mo.Zone(name, 0.08, mo.NAVY_PANTS, seed=i + 1, layout=comb(name, (smith.HEM_R, smith.CUFF_TOP_R), 3.62, smith.trousers_solid))
        return paint.Suit(z, [dc.Inside(smith.trousers_solid), dc.Joint(1.8985)] + STRIPES[name])
    if name == "c_trousers":
        z = mo.Zone(name, 0.08, mo.NAVY_PANTS, seed=i + 1, layout=comb(name, (carlos.HEM_R, carlos.CUFF_TOP_R), 2.97, carlos.trousers_solid))
        return paint.Suit(z, [dc.Inside(carlos.trousers_solid), dc.Joint(1.251)] + STRIPES[name] + dc.carlos_front("trousers"))
    if name == "s_jacket":
        z = mo.Zone(name, 0.112, mo.NAVY, relax=5, seed=i + 1)
        return paint.Suit(z, [dc.Inside(smith.jacket_solid)] + dc.smith_jacket() + [
            dc.Rows(smith_band, smith._torso, 3.55, HEM, lo=(-0.45, 0.10, 3.30), hi=(0.52, 0.90, 3.76), plain=(-0.32, 0.32), only=lambda P, N: smith._torso(smith.settle(P), caps=False) < 0.03, seed=1),
            cuff(smith._sleeveR, smith.SLEEVE_R_END, smith.CUFF_R, 2), cuff(smith._sleeveL, smith.SLEEVE_L_END, smith.CUFF_L, 3)])
    if name == "c_jacket":
        z = mo.Zone(name, 0.112, mo.NAVY, relax=5, seed=i + 1)
        return paint.Suit(z, [dc.Inside(carlos.jacket_solid)] + dc.carlos_front("jacket") + [
            dc.Rows(carlos_hem, carlos._coat, 2.78, HEM_C, lo=(-0.60, -2.20, 2.40), hi=(0.60, -1.25, 2.98), seed=4),
            cuff(carlos._sleeveL, carlos.SLEEVE_L_END, carlos.CUFF_L, 5), cuff(carlos._sleeveR, 0.600, carlos.ELBOW_R, 6)])
    if name == "c_shirt":
        z = mo.Zone(name, 0.104, mo.NAVY_PANTS, relax=5, seed=i + 1)
        return paint.Suit(z, dc.carlos_front("shirt"))
    raise KeyError(name)


# ---------------------------------------------------------------------------------------------- bronze
def washed(P, N, col, r, me, n, amount=1.0, dark=1.0):
    """Rain and sun have dulled what faces the sky to a pale gray; streaks run down from there."""
    q = P * np.array([1.0, 1.0, 0.22], F32)
    streak = 0.5 + 0.5 * wave(q, 0.030, 71) * (0.6 + 0.4 * wave(q, 0.013, 72))
    k = np.clip(0.10 + 0.75 * np.clip(n[:, 2], 0, 1) + 0.35 * (streak - 0.5), 0, 1) * F32(amount)
    k = k * np.clip(0.55 + 0.6 * wave(P, 0.11, 73), 0.1, 1)
    c = dc.mix(col * F32(dark), hexlin("979089")[None], np.clip(k, 0, 0.75))
    return c, r + 0.14 * k, me * (1 - 0.75 * k), n


def skin(amount, dark=1.0):
    return lambda P, N, col, r, me, n: washed(P, N, col, r, me, n, amount, dark)


def carved(field):
    """Heads: dark patina stays in the recesses between the curls and in the pupils, raised parts are rubbed lighter."""
    def detail(P, N, col, r, me, n):
        h = S.chunks(lambda p: field(p, fine=True) - field(p, fine=False), P)
        deep, high = S.smoothstep(0.0006, 0.0046, h), S.smoothstep(0.0, 0.0034, -h)
        col = col * (0.95 * (1 - 0.62 * deep) * (1 + 0.22 * high))[:, None]
        return washed(P, N, col, r, me, n, 0.50)
    return detail


def frame_of(heel, toe, floor, length, outside):
    """The same placement as limbs.standing, as (origin, axes, scale)."""
    h, t = S.vec((heel[0], heel[1], floor)), S.vec((toe[0], toe[1], floor))
    k = np.linalg.norm(t - h) / length
    f = S.unit(t - h)
    o = np.cross(f, (0, 0, 1.0))
    if np.dot(o, outside) < 0:
        o = -o
    return h.astype(F32), np.stack([o, f, S.vec((0, 0, 1))]).astype(F32), F32(k)


def socks(places):
    """Knitted ribs on the shin that end above the ankle."""
    fr = [frame_of(*p) for p in places]

    def detail(P, N, col, r, me, n):
        d = np.stack([np.linalg.norm(((P - h) @ B.T)[:, :2] / k - np.array([0, 0.055], F32), axis=1) for h, B, k in fr], 1)
        own = d.argmin(1)
        for j, (h, B, k) in enumerate(fr):
            m = np.nonzero(own == j)[0]
            if not len(m):
                continue
            q = (P[m] - h) @ B.T / k
            a = np.arctan2(q[:, 0], q[:, 1] - F32(0.052))
            on = S.smoothstep(0.108, 0.150, q[:, 2] + 0.006 * np.sin(5 * a))
            ph = 21 * a + 0.25 * np.sin(q[:, 2] * 60)
            t = (np.cos(a)[:, None] * B[0] - np.sin(a)[:, None] * B[1])
            n[m] = S_unit(n[m] + (0.42 * on * np.sin(ph))[:, None] * t)
            col[m] = col[m] * (1 - 0.42 * on * np.clip(-np.cos(ph), 0, 1) ** 2)[:, None]
        return washed(P, N, col, r, me, n, 0.8)
    return detail


LACES = [[(0.0100, 0.1120, 0.0980), (0.0280, 0.1300, 0.0930), (0.0400, 0.1500, 0.0760), (0.0400, 0.1720, 0.0640)], [(-0.0100, 0.1140, 0.0980), (-0.0300, 0.1250, 0.0880), (-0.0400, 0.1420, 0.0700)]]
for _i in range(5):
    _y = 0.1150 + 0.0155 * _i
    _z = float(np.interp(_y, [0.100, 0.135, 0.175, 0.215], [0.0975, 0.0895, 0.0715, 0.0560]))
    LACES.append([(-0.0170, _y, _z - 0.0035), (0.0170, _y + 0.0060, _z - 0.0045)])


def sneaker(place):
    """Dark uppers, a pale worn sole and laces. The side carries one plain pale band, not a maker's mark."""
    h, B, k = frame_of(*place)

    def detail(P, N, col, r, me, n):
        q = (P - h) @ B.T / k
        cream = hexlin("bdb39c")[None] * (1 + 0.10 * wave(P, 0.05, 81))[:, None]
        worn = np.clip(0.5 + 0.9 * wave(P * np.array([1, 1, 0.6], F32), 0.035, 82), 0, 1)
        sole = dc.smooth(q[:, 2] - F32(0.0285), 0.0006)
        line = np.interp(q[:, 1], [0.012, 0.165], [0.0640, 0.0440]).astype(F32)
        band = dc.smooth(np.maximum(np.abs(q[:, 2] - line) - F32(0.0062), np.maximum(F32(0.012) - q[:, 1], q[:, 1] - F32(0.165))), 0.0006) * (np.abs(N @ B[0]) > 0.35)
        d = np.min([S.segdist(q, l)[0] for l in LACES], 0)
        lace = dc.smooth(d - F32(0.0031), 0.0004)
        c = dc.mix(col * 0.75, hexlin("272c3b")[None], np.full(len(P), 0.55, F32))
        c = dc.mix(c, cream * (0.75 + 0.25 * worn)[:, None], np.maximum(band * 0.92, lace))
        c = dc.mix(c, dc.mix(cream, hexlin("4a463f")[None], 0.55 * (worn < 0.28)), sole)
        pale = np.maximum(np.maximum(sole, band), lace)
        return c, 0.50 + 0.28 * pale, me * (1 - 0.95 * pale) * 0.6, n
    return detail


def wood(P, N, col, r, me, n):
    """The box: weathered timber color with a little grain along its length."""
    q = S.local(P, smith.BOX_C, smith.BOX_B)
    g = wave(q * np.array([0.12, 1, 1], F32), 0.020, 91) * 0.5 + wave(q * np.array([0.10, 1, 1], F32), 0.007, 92) * 0.5
    c = hexlin("7a6956")[None] * (1 + 0.20 * g + 0.12 * wave(P, 0.12, 93))[:, None]
    return c, 0.74 + 0.06 * g, 0 * me, S_unit(n + 0.05 * g[:, None] * smith.BOX_B[2].astype(F32))


def medal_face(c, normal, r0, seed):
    """Rim and a low relief of a seated figure with a raised arm, drawn as soft shapes."""
    B = S.basis(az=normal, ay=(0, 0, 1))

    def height(x, y):
        def cap(ax, ay, bx, by, r):
            t = np.clip(((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), 0, 1)
            return np.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)) - r
        d = np.min([cap(0.02, 0.10, 0.06, -0.18, 0.14), cap(0.02, 0.36, 0.021, 0.38, 0.11), cap(0.06, 0.16, 0.36, 0.42, 0.055), cap(0.36, 0.42, 0.42, 0.60, 0.045), cap(-0.04, 0.12, -0.30, -0.10, 0.055), cap(0.04, -0.20, -0.26, -0.34, 0.10),
                    cap(-0.26, -0.34, -0.22, -0.62, 0.07), cap(0.10, -0.24, 0.30, -0.62, 0.10), cap(-0.52, -0.66, 0.52, -0.66, 0.025)], 0)
        a = np.arctan2(y, x)
        rho = np.hypot(x, y)
        letters = np.where((np.abs(rho - 0.80) < 0.055) & (np.abs(a + 1.57) > 0.75), 0.35 * (np.sin(a * 46) > -0.2), 0)
        return 0.030 * np.clip(0.5 - d / 0.10, 0, 1) + 0.020 * np.clip(0.5 - (0.90 - rho) / 0.04, 0, 1) * (rho < 1) + 0.012 * letters

    def detail(P, N, col, r, me, n):
        q = S.local(P, c, B) / F32(r0)
        e = 0.012
        gx = (height(q[:, 0] + e, q[:, 1]) - height(q[:, 0] - e, q[:, 1])) / (2 * e)
        gy = (height(q[:, 0], q[:, 1] + e) - height(q[:, 0], q[:, 1] - e)) / (2 * e)
        face = np.abs(N @ B[2].astype(F32)) > 0.7
        n = S_unit(n - (np.where(face, gx, 0) * 1.6)[:, None] * B[0].astype(F32) - (np.where(face, gy, 0) * 1.6)[:, None] * B[1].astype(F32))
        h = np.where(face, height(q[:, 0], q[:, 1]), 0)
        c2 = hexlin("a98a5c")[None] * (0.80 + 9.0 * h + 0.07 * wave(P, 0.02, 95))[:, None]
        return c2.astype(F32), (0.40 + 0 * r).astype(F32), (0.70 + 0 * me).astype(F32), n.astype(F32)
    return detail


def leather(P, N, col, r, me, n):
    c = dc.mix(col, hexlin("2b2b2f")[None], np.full(len(P), 0.70, F32))
    c, r, me, n = washed(P, N, c, r, me, n, 0.32)
    return c, r + 0.02, me * 0.75, n


SMITH_FEET = [((0.135, 0.243), (0.352, 0.780), smith.STEP, 0.28, (1, 0, 0)), ((-0.098, 0.246), (-0.245, 0.832), smith.STEP, 0.28, (-1, 0, 0))]
CARLOS_FEET = [((0.150, -2.030), (0.258, -1.450), carlos.STEP, 0.28, (1, 0, 0)), ((-0.205, -2.035), (-0.318, -1.462), carlos.STEP, 0.28, (-1, 0, 0))]
SMITH_SHOE = ((0.060, -0.575), (-0.560, -0.600), smith.STEP, 0.30, (0, -1, 0))
CARLOS_SHOE = ((-0.455, -1.745), (-0.470, -2.375), carlos.STEP, 0.30, (-1, 0, 0))


def bronze(name, field):
    kw = dict(tint="59514c", rough=0.46, metal=0.25)   # weathered patina: mostly a plain dark surface, little bare metal
    k = name[2:]
    if k == "head":
        fine = smith.head if name[0] == "s" else carlos.head
        return paint.Bronze(lambda p: fine(p, fine=True), eps=0.0016, marks=0.45, detail=carved(fine), **kw)
    if k == "glove":
        return paint.Bronze(field, eps=0.0016, marks=0.8, detail=leather, **kw)
    if k == "feet":
        return paint.Bronze(field, marks=0.8, detail=socks(SMITH_FEET if name[0] == "s" else CARLOS_FEET), **kw)
    if k == "shoe":
        return paint.Bronze(field, eps=0.0014, marks=0.5, detail=sneaker(SMITH_SHOE if name[0] == "s" else CARLOS_SHOE), **kw)
    if k == "box":
        b = paint.Bronze(field, eps=0.0014, marks=0.3, detail=wood, **kw)
        return Framed(b, dc.OlivePanel(smith.BOX_C, smith.BOX_B, smith.BOX_HALF, (smith.BOX_HALF[0] - 0.034, smith.BOX_HALF[2] - 0.028)))
    if k == "medal":
        m = smith.MEDAL if name[0] == "s" else carlos.MEDAL
        return paint.Bronze(field, eps=0.0010, marks=0.15, detail=medal_face(m["c"], m["n"], m["r"], 1), **kw)
    return paint.Bronze(field, marks=1.1, detail=skin(1.0), **kw)


class Framed:
    """Bronze (or wood) with one tiled area set into it."""

    def __init__(self, base, area):
        self.base, self.area = base, area

    def plant(self, V, T, seed=0):
        pass

    def bind(self, V, T, first):
        pass

    def shade(self, tri, P, N):
        col, r, me, n = self.base.shade(tri, P, N)
        d = self.area.sd(P, N)
        m = np.nonzero(d < 0)[0]
        if len(m):
            c, q, k, _ = self.area.shade(P[m], N[m], -d[m])
            col[m], r[m], n[m], me[m] = c, q, k, 0
        return col, r, me, n


DENSITY = dict(jacket=1.10, trousers=0.90, shirt=1.05, head=1.70, glove=1.15, armR=1.0, armL=1.0, feet=0.92, shoe=1.10, box=0.80, medal=1.90)
SOLID = dict(s_jacket=smith.jacket_solid, c_jacket=carlos.jacket_solid, s_trousers=smith.trousers_solid, c_trousers=carlos.trousers_solid)


def density(name):
    """Texels per meter relative to the rest, for triangle centers C with normals N. Numbers and faces need them, linings don't."""
    base = DENSITY[name[2:]]

    def f(C, N):
        k = np.full(len(C), base)
        if name.endswith("jacket"):
            k *= np.where((np.abs(C[:, 0]) < 0.46) & (C[:, 2] < (4.50 if name[0] == "s" else 3.95)), 1.18, 0.90)
        if name.endswith("box"):
            k = np.where(N @ smith.BOX_B[1] > 0.7, 1.6, k)
        if name in SOLID:
            k = np.where(SOLID[name](C.astype(F32)) < -0.013, 0.30, k)
        return k
    return f


def parts():
    out = []
    for i, (name, field, lo, hi, h, budget, fam) in enumerate(smith.parts() + carlos.parts()):
        if fam == "suit":
            pt = suit(name, i)
        else:
            pt = bronze(name, field)
            if name.endswith("head"):
                full = smith.head if name[0] == "s" else carlos.head
                field = (lambda g: lambda p: g(p, fine=False))(full)
        out.append(Part(name, field, lo, hi, h, budget, pt, density=density(name), dirs=SIX if name.endswith("box") else None, seed=i))
    return out
