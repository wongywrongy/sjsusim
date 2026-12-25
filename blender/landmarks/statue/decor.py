"""The drawn parts of the mosaic: ribbons, race numbers, letters, buttons, beads, stripes, and the olive branch on the box.

Everything is laid out in flat coordinates and thrown onto the surface, either from one point (the eye the layout was measured
from) or straight along a direction. Shapes and letters are our own; places and sizes were read off calibrated photographs.
"""
import math

import numpy as np

import glyphs as gl
import mosaic as mo
import paint
import sdf as S
from bake import hexlin
from mosaic import F32, wave
from paint import BIG, S_unit, tilt

CREAM = hexlin("e9e3d2")
INK = hexlin("191a1f")
NAVY = hexlin("262f60")


def smooth(d, w=0.0017):
    """1 inside (d < 0), 0 outside, about w meters wide."""
    return np.clip(0.5 - d / F32(2 * w), 0, 1)


def mix(a, b, k):
    k = k[:, None]
    return a * (1 - k) + b * k


class View:
    """Flat coordinates (a, b) in meters around o. eye: thrown from this point; None: straight along the plane's normal."""

    def __init__(self, o, ax, ay, eye=None, out=None):
        self.o, self.ax = np.asarray(o, F32), np.asarray(ax, F32) / F32(np.linalg.norm(ax))
        ay = np.asarray(ay, float) - np.dot(ay, self.ax) * self.ax
        self.ay = (ay / np.linalg.norm(ay)).astype(F32)
        n = np.cross(self.ax, self.ay)
        if out is not None and np.dot(n, out) < 0:
            n = -n
        self.n = n.astype(F32)
        self.eye = None if eye is None else np.asarray(eye, F32)

    def __call__(self, P, N):
        if self.eye is None:
            D = P - self.o
            return D @ self.ax, D @ self.ay, N @ self.n
        d = P - self.eye
        t = ((self.o - self.eye) @ self.n) / (d @ self.n)
        H = self.eye + d * t[:, None] - self.o
        return H @ self.ax, H @ self.ay, -(N * d).sum(1) / np.linalg.norm(d, axis=1)


def front(y, eye):
    """Coordinates (x, z) on the upright plane y = const."""
    return View((0, y, 0), (1, 0, 0), (0, 0, 1), eye=eye)


def on_quad(TL, TR, BR, BL, out):
    """View straight onto a tilted quad, with the corners in its coordinates."""
    p = np.array([TL, TR, BR, BL], float)
    c = p.mean(0)
    v = View(c, (p[1] - p[0]) + (p[2] - p[3]), (p[0] - p[3]) + (p[1] - p[2]), out=out)
    q = p - c
    return v, [(float(r @ v.ax), float(r @ v.ay)) for r in q]


def homography(quad):
    """(a, b) -> (u, v): the four corners TL TR BR BL go to (0,0) (1,0) (1,1) (0,1)."""
    A, r = [], []
    for (a, b), (u, v) in zip(quad, ((0, 0), (1, 0), (1, 1), (0, 1))):
        A += [[a, b, 1, 0, 0, 0, -u * a, -u * b], [0, 0, 0, a, b, 1, -v * a, -v * b]]
        r += [u, v]
    return np.r_[np.linalg.solve(np.array(A), np.array(r)), 1.0].reshape(3, 3)


def polygon(a, b, pts):
    """Signed distance to a convex polygon."""
    p = np.array(pts, float)
    s = np.sign(sum(p[i, 0] * p[(i + 1) % len(p), 1] - p[(i + 1) % len(p), 0] * p[i, 1] for i in range(len(p))))
    d = np.full(len(a), -1e3, F32)
    for i in range(len(p)):
        q, r = p[i], p[(i + 1) % len(p)]
        e = r - q
        n = np.array([e[1], -e[0]]) * s / np.linalg.norm(e)
        d = np.maximum(d, (a - F32(q[0])) * F32(n[0]) + (b - F32(q[1])) * F32(n[1]))
    return d


class Decal(paint.Area):
    """Something drawn in a view. Subclasses give flat(a, b) and look(a, b) -> color, gloss, piece number, distance to a joint."""
    grout, bevel, wobble, gloss = 0.0022, 0.005, 1.0, 0.14

    def __init__(self, view, lo, hi):
        self.view, self.lo, self.hi = view, lo, hi

    def sd(self, P, N):
        a, b, f = self.view(P, N)
        return np.where(f > 0.03, self.flat(a, b), BIG)

    def shade(self, P, N, edge):
        a, b, _ = self.view(P, N)
        col, gloss, i, e = self.look(a, b)
        h = F32(0.0015)
        ga = self._e(a + h, b, edge) - self._e(a - h, b, edge)
        gb = self._e(a, b + h, edge) - self._e(a, b - h, edge)
        dirv = -(ga[:, None] * self.view.ax + gb[:, None] * self.view.ay)
        return mo.finish(col, gloss, tilt(N, i, self.wobble), N, P, np.minimum(e, edge), S_unit(dirv + 1e-9), self.grout, self.bevel, i)

    def _e(self, a, b, edge):
        return np.minimum(self.look(a, b)[3], -self.flat(a, b))


def along(a, b, pts):
    """Distance from a polyline (its ends run on straight), arc length, and which side."""
    p = np.array(pts, F32)
    best, at, side = np.full(len(a), 1e9, F32), np.zeros(len(a), F32), np.zeros(len(a), F32)
    s0 = 0.0
    n = len(p) - 1
    for i in range(n):
        e = p[i + 1] - p[i]
        l = float(np.linalg.norm(e))
        e = e / F32(l)
        x, y = a - p[i, 0], b - p[i, 1]
        t = x * e[0] + y * e[1]
        tc = np.clip(t, -1e3 if i == 0 else 0, 1e3 if i == n - 1 else l)
        d = np.hypot(x - tc * e[0], y - tc * e[1])
        m = d < best
        best = np.where(m, d, best); at = np.where(m, F32(s0) + tc, at)
        side = np.where(m, np.sign(e[0] * y - e[1] * x), side)
        s0 += l
    return best, at, side, s0


class Strip(Decal):
    """A band along a line, cut into pieces. cuts: arc lengths of the joints, or one number for even pieces."""

    def __init__(self, view, lo, hi, pts, width, colors, cuts=0.08, slant=0.0, gloss=0.14, seed=0, clip=None):
        super().__init__(view, lo, hi)
        self.pts, self.w = pts, np.broadcast_to(np.asarray(width, float), (len(pts),)) / 2
        p = np.array(pts, float)
        self.s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        L = self.s[-1]
        if np.isscalar(cuts):
            n = max(1, int(round(L / cuts)))
            cuts = [L * (i + 0.16 * (float(mo.hash01(np.array([i]), seed + 40)[0]) - 0.5)) / n for i in range(1, n)]
        self.cuts = np.array([-1.0] + sorted(cuts) + [L + 1.0], F32)
        self.colors = np.array([hexlin(c) for c in colors])
        self.slant, self.gloss, self.seed, self.clip = slant, gloss, seed, clip

    def flat(self, a, b):
        d, s, side, L = along(a, b, self.pts)
        w = np.interp(s, self.s, self.w).astype(F32)
        d = np.maximum(d - w, np.maximum(-s, s - F32(L)))
        if self.clip is not None:  # the two strands of a ribbon meet at an upright line
            x0, sg = self.clip
            d = np.maximum(d, (a - F32(x0)) * F32(sg))
        return d

    def look(self, a, b):
        d, s, side, L = along(a, b, self.pts)
        s = s + F32(self.slant) * d * side
        i = np.clip(np.searchsorted(self.cuts, s) - 1, 0, len(self.cuts) - 2)
        e = np.minimum(s - self.cuts[i], self.cuts[i + 1] - s)
        c = self.colors[i % len(self.colors)] * (0.90 + 0.2 * mo.hash01(i, 7 + self.seed))[:, None]
        return c.astype(F32), self.gloss + 0.06 * mo.hash01(i, 9 + self.seed), i + 100 * self.seed, e.astype(F32)


class Bib(Decal):
    """A race number: cream tiles in a grid with some cut across, black numerals, one small line of letters."""

    def __init__(self, view, lo, hi, quad, digits, text=None, cell=0.104, seed=0, text_row=0.84, diag=0.3):
        super().__init__(view, lo, hi)
        self.quad, self.H, self.digits, self.text, self.seed, self.diag = quad, homography(quad), digits, text, seed, diag
        q = np.array(quad, float)
        self.W = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
        self.T = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
        nu = max(1, int(round(self.W / cell)))
        nv = max(1, int(round(self.T * text_row / cell)))
        j = lambda i, k: 0.22 * (float(mo.hash01(np.array([i]), seed * 5 + k)[0]) - 0.5)
        self.cu = np.array([-9.0] + [(i + j(i, 1)) / nu for i in range(1, nu)] + [9.0], F32)
        self.cv = np.array([-9.0] + [(i + 0.5 * j(i, 2)) / nv * text_row for i in range(1, nv)] + [text_row, 9.0], F32)

    def flat(self, a, b):
        return polygon(a, b, self.quad)

    def uv(self, a, b):
        H = self.H.astype(F32)
        w = H[2, 0] * a + H[2, 1] * b + H[2, 2]
        return (H[0, 0] * a + H[0, 1] * b + H[0, 2]) / w, (H[1, 0] * a + H[1, 1] * b + H[1, 2]) / w

    def look(self, a, b):
        u, v = self.uv(a, b)
        W, T = F32(self.W), F32(self.T)
        i = np.clip(np.searchsorted(self.cu, u) - 1, 0, len(self.cu) - 2)
        k = np.clip(np.searchsorted(self.cv, v) - 1, 0, len(self.cv) - 2)
        e = np.minimum(np.minimum(u - self.cu[i], self.cu[i + 1] - u) * W, np.minimum(v - self.cv[k], self.cv[k + 1] - v) * T)
        ident = i * 7 + k + 31 * self.seed
        # some tiles are cut corner to corner
        x0, x1 = np.clip(self.cu[i], 0, 1), np.clip(self.cu[i + 1], 0, 1)
        y0, y1 = np.clip(self.cv[k], 0, 1), np.clip(self.cv[k + 1], 0, 1)
        h = mo.hash01(ident, 21)
        cut = (h < self.diag) & (k < len(self.cv) - 2)
        flip = np.where(mo.hash01(ident, 22) < 0.5, -1.0, 1.0).astype(F32)
        ex, ey = (x1 - x0) * W, (y1 - y0) * T * flip
        dd = ((u - (x0 + x1) / 2) * W * ey - (v - (y0 + y1) / 2) * T * ex) / np.hypot(ex, ey)
        e = np.where(cut, np.minimum(e, np.abs(dd)), e)
        ident = np.where(cut & (dd > 0), ident + 500, ident)
        col = CREAM[None] * (0.90 + 0.16 * mo.hash01(ident, 23))[:, None]
        col = col * np.array([1.0, 1.0, 1.0])[None] + (mo.hash01(ident, 24) - 0.5)[:, None] * np.array([0.02, 0.0, -0.05])[None]
        g = 0.16 + 0.08 * mo.hash01(ident, 25)
        for ch, u0, u1, v0, v1 in self.digits:
            w = gl.NUM[ch][0]
            m = np.nonzero((u > u0 - 0.03) & (u < u1 + 0.03) & (v > v0 - 0.03) & (v < v1 + 0.03))[0]
            if not len(m):
                continue
            x = (u[m] - F32(u0)) / F32(u1 - u0) * F32(w)
            y = 1 - (v[m] - F32(v0)) / F32(v1 - v0)
            d = gl.numeral(ch, x, y) * F32((v1 - v0) * self.T)
            col[m] = mix(col[m], INK[None], smooth(d))
        if self.text:
            s, u0, u1, v0, v1 = self.text
            m = np.nonzero((u > u0 - 0.02) & (u < u1 + 0.02) & (v > v0 - 0.02) & (v < v1 + 0.02))[0]
            if len(m):
                x = (u[m] - F32(u0)) / F32(u1 - u0) * F32(gl.word_width(s))
                y = 1 - (v[m] - F32(v0)) / F32(v1 - v0)
                d = gl.word(s, x, y, 0.105) * F32((v1 - v0) * self.T)
                col[m] = mix(col[m], hexlin("5c6470")[None], smooth(d, 0.0014))
        return col.astype(F32), g, ident, e.astype(F32)


class Letter(Decal):
    """One red block letter with a pale outline, standing on its own piece of the mosaic. o: lower left corner."""
    grout = 0.0016

    def __init__(self, view, lo, hi, ch, o, ex, ey, line=0.0085, seed=0):
        super().__init__(view, lo, hi)
        self.ch, self.o, self.line, self.seed = ch, np.array(o, F32), line, seed
        ex, ey = np.array(ex, float) / gl.BLOCK[ch][0], np.array(ey, float)
        self.inv = np.linalg.inv(np.stack([ex, ey], 1)).astype(F32)
        self.k = math.sqrt(abs(ex[0] * ey[1] - ex[1] * ey[0]))

    def letter(self, a, b):
        x, y = a - self.o[0], b - self.o[1]
        return gl.block(self.ch, self.inv[0, 0] * x + self.inv[0, 1] * y, self.inv[1, 0] * x + self.inv[1, 1] * y) * F32(self.k)

    def flat(self, a, b):
        return self.letter(a, b) - F32(self.line)

    def look(self, a, b):
        d = self.letter(a, b)
        x, y = a - self.o[0], b - self.o[1]
        v = self.inv[1, 0] * x + self.inv[1, 1] * y
        i = (v > 0.52).astype(np.int64) + 10 * self.seed
        e = np.abs(v - F32(0.52)) * F32(self.k)
        col = mix(np.repeat(CREAM[None], len(a), 0), hexlin("a81f1c")[None] * (0.92 + 0.16 * mo.hash01(i, 3))[:, None], smooth(d))
        return col.astype(F32), np.full(len(a), 0.16, F32), i, np.maximum(e, 0.001 + 0 * e).astype(F32)


class Button(Decal):
    """The round "Olympic Project for Human Rights" button: words around a laurel wreath."""

    def __init__(self, view, lo, hi, c, ra, rb, turn=0.0, field="93a3a2", ink="39424a", rim="e9e3d2"):
        super().__init__(view, lo, hi)
        self.c, self.ra, self.rb, self.t = c, ra, rb, math.radians(turn)
        self.field, self.ink, self.rim = hexlin(field), hexlin(ink), hexlin(rim)

    def polar(self, a, b):
        """Unit disc, x to the right for someone who reads it (that is toward -x of the statue)."""
        x, y = -(a - F32(self.c[0])), b - F32(self.c[1])
        ct, st = F32(math.cos(self.t)), F32(math.sin(self.t))
        return (x * ct + y * st) / F32(self.ra), (-x * st + y * ct) / F32(self.rb)

    def flat(self, a, b):
        x, y = self.polar(a, b)
        return (np.hypot(x, y) - 1) * F32(min(self.ra, self.rb))

    def look(self, a, b):
        x, y = self.polar(a, b)
        r = np.hypot(x, y)
        s = F32(min(self.ra, self.rb))
        col = np.repeat(self.rim[None], len(a), 0)
        d = np.minimum(gl.ring_word("OLYMPIC PROJECT FOR", x, y, 0.71, 0.165, 189, 0.12), gl.ring_word("HUMAN RIGHTS", x, y, 0.71, 0.165, 209, 0.12, inside=True))
        col = mix(col, self.ink[None], smooth(d * s, 0.0010))
        col = mix(col, self.field[None], smooth((r - F32(0.62)) * s, 0.0010))
        col = mix(col, self.rim[None], smooth(self.wreath(x, y) * s, 0.0010))
        return col.astype(F32), np.full(len(a), 0.15, F32), np.zeros(len(a), np.int64), np.full(len(a), 1.0, F32)

    @staticmethod
    def wreath(x, y):
        """Two branches that meet at the bottom, leaves on both sides."""
        d = np.full(len(x), 9.0, F32)
        ax = np.abs(x)
        t = np.arctan2(ax, -y)  # 0 at the bottom
        d = np.minimum(d, np.maximum(np.abs(np.hypot(x, y) - F32(0.36)) - F32(0.022), t - F32(2.55)))
        for k in range(8):
            a0 = 0.26 + 0.30 * k
            for rr, lean in ((0.47, 0.55), (0.255, -0.55)):
                cx, cy = rr * math.sin(a0 + 0.10), -rr * math.cos(a0 + 0.10)
                tx, ty = math.cos(a0 - lean), math.sin(a0 - lean)
                u, v = (ax - F32(cx)) * F32(tx) + (y - F32(cy)) * F32(ty), -(ax - F32(cx)) * F32(ty) + (y - F32(cy)) * F32(tx)
                d = np.minimum(d, (np.sqrt((u / F32(0.105)) ** 2 + (v / F32(0.040)) ** 2) - 1) * F32(0.040))
        return d


class Patch(Decal):
    """One plain tile: a polygon or an ellipse (c, ra, rb)."""

    def __init__(self, view, lo, hi, color, poly=None, disc=None, gloss=0.15):
        super().__init__(view, lo, hi)
        self.color, self.poly, self.disc, self.g = hexlin(color), poly, disc, gloss

    def flat(self, a, b):
        if self.poly is not None:
            return polygon(a, b, self.poly)
        (ca, cb), ra, rb = self.disc
        return (np.hypot((a - F32(ca)) / F32(ra), (b - F32(cb)) / F32(rb)) - 1) * F32(min(ra, rb))

    def look(self, a, b):
        n = len(a)
        return np.repeat(self.color[None], n, 0).astype(F32), np.full(n, self.g, F32), np.zeros(n, np.int64), np.full(n, 1.0, F32)


# ---------------------------------------------------------------------------------------------- knitted bands
def ring_table(loft, s):
    """Arc length around a section of a loft as a function of the angle, for even pieces all the way round."""
    t = loft.T(np.array([s], F32))[0].astype(float)
    th = np.linspace(-math.pi, math.pi, 721)
    r = (np.abs(np.cos(th) / t[2]) ** t[4] + np.abs(np.sin(th) / t[3]) ** t[4]) ** (-1 / t[4])
    x, y = r * np.cos(th), r * np.sin(th)
    L = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
    return th.astype(F32), L.astype(F32)


class Rows(paint.Area):
    """Courses of narrow tiles around a hem or cuff. rows: (from, to, 'navy' or 'stripe') measured up from the edge.
    where(P) -> (height above the edge, angle around the loft). plain: angles (from, to) where the stripes are left out."""

    def __init__(self, where, loft, s, rows, piece=0.07, lo=None, hi=None, plain=None, only=None, seed=0):
        self.where, self.rows, self.lo, self.hi, self.plain, self.only, self.seed = where, rows, lo, hi, plain, only, seed
        self.th, self.L = ring_table(loft, s)
        n = max(3, int(round(self.L[-1] / piece)))
        self.piece, self.n = float(self.L[-1]) / n, n

    def sd(self, P, N):
        w, th = self.where(P)
        d = np.maximum(F32(self.rows[0][0]) - w, w - F32(self.rows[-1][1]))
        if self.only is not None:
            d = np.where(self.only(P, N), d, BIG)
        return d

    def shade(self, P, N, edge):
        w, th = self.where(P)
        u = np.interp(th, self.th, self.L).astype(F32)
        q = u / F32(self.piece)
        i = np.floor(q).astype(np.int64)
        e = np.minimum(q - i, 1 + i - q) * F32(self.piece)
        ident = i % self.n
        piece = ident.copy()
        col = np.repeat(NAVY[None], len(P), 0)
        gl_ = np.full(len(P), 0.16, F32)
        for k, (a, b, kind) in enumerate(self.rows):
            m = (w >= a) & (w < b) if k else w < b
            e = np.where(m, np.minimum(e, np.minimum(w - F32(a) if k else 1.0, F32(b) - w)), e)
            j = ident * 13 + k
            if kind == "stripe":
                t = np.abs(w - F32((a + b) / 2)) / F32(b - a)
                c = mix(np.repeat(hexlin("b01c1a")[None], len(P), 0), CREAM[None], np.clip((t - F32(0.20)) / F32(0.10) + 0.5, 0, 1))
                if self.plain is not None:
                    off = (th > self.plain[0]) & (th < self.plain[1])
                    c = np.where(off[:, None], NAVY[None], c)
            else:
                c = NAVY[None] * (0.75 + 0.75 * mo.hash01(j, 31))[:, None]
            col = np.where(m[:, None], c, col)
            piece = np.where(m, j, piece)
        up = np.array([[0, 0, 1.0]], F32)
        return mo.finish(col.astype(F32), gl_ + 0.06 * mo.hash01(piece, 32), tilt(N, piece + 170 * self.seed, 1.6), N, P, np.minimum(e, edge), S_unit(np.cross(N, np.repeat(up, len(P), 0)) + 1e-9), 0.0026, 0.005, piece)


class Inside(paint.Area):
    """Everything more than a finger deep inside the clothes: bare dark mortar, no tiles."""

    def __init__(self, solid, depth=0.013, lo=None, hi=None):
        self.solid, self.depth, self.lo, self.hi = solid, depth, lo, hi

    def sd(self, P, N):
        return self.solid(P) + F32(self.depth)

    def shade(self, P, N, edge):
        c = hexlin("34363c")[None] * (1 + 0.15 * wave(P, 0.05, 61))[:, None]
        return c.astype(F32), np.full(len(P), 0.92, F32), N, np.zeros(len(P), F32)


class Joint(paint.Area):
    """A line of grout at one height, where a turned-up cuff meets the leg."""

    def __init__(self, z, half=0.0045, lo=None, hi=None):
        self.z, self.half, self.lo, self.hi = z, half, lo, hi

    def sd(self, P, N):
        return np.abs(P[:, 2] - F32(self.z)) - F32(self.half)

    def shade(self, P, N, edge):
        n = len(P)
        z = np.zeros(n, F32)
        return mo.finish(np.repeat(mo.GROUT[None], n, 0), np.full(n, 0.9, F32), N, N, P, z, N, 0.004, 0.006, z.astype(np.int64))


# ---------------------------------------------------------------------------------------------- the olive branch
BRANCH = dict(
    # (y, z) read on the outer face of the box; y runs toward the front of the statue
    stem=[(0.450, 3.145), (0.352, 3.203), (0.280, 3.222), (0.200, 3.250), (0.160, 3.312)],
    twig=[[(0.660, 3.172), (0.550, 3.168), (0.470, 3.160)], [(0.590, 3.172), (0.575, 3.140), (0.560, 3.115)]],
    leaf=[((0.328, 3.212), (0.302, 3.290)), ((0.300, 3.222), (0.318, 3.308)), ((0.272, 3.228), (0.290, 3.318)), ((0.246, 3.236), (0.222, 3.318)), ((0.212, 3.246), (0.156, 3.312)),
          ((0.206, 3.240), (0.150, 3.268)), ((0.262, 3.222), (0.190, 3.206)), ((0.300, 3.214), (0.228, 3.190)), ((0.276, 3.206), (0.242, 3.136)), ((0.345, 3.196), (0.272, 3.182)), ((0.350, 3.184), (0.305, 3.160)),
          ((0.588, 3.200), (0.618, 3.250)), ((0.525, 3.206), (0.578, 3.232)), ((0.520, 3.200), (0.572, 3.214)), ((0.470, 3.190), (0.522, 3.226))],
    olive=[((0.566, 3.186), 0.013, 0.010), ((0.540, 3.184), 0.013, 0.010), ((0.588, 3.110), 0.017, 0.011)],
)


class OlivePanel(paint.Area):
    """Cream tiles in the sunk face of the box with the branch drawn on them."""

    def __init__(self, box_c, box_b, half, well):
        self.c, self.B, self.half, self.well = np.asarray(box_c, F32), np.asarray(box_b, F32), half, well

    def local(self, P):
        return (P - self.c) @ self.B.T

    def sd(self, P, N):
        q = self.local(P)
        d = np.maximum(np.abs(q[:, 0]) - F32(self.well[0]), np.abs(q[:, 2]) - F32(self.well[1]))
        ok = (q[:, 1] > self.half[1] - 0.030) & (N @ self.B[1] > 0.5)
        return np.where(ok, d, BIG)

    def shade(self, P, N, edge):
        q = self.local(P)
        y, z = P[:, 1], P[:, 2]
        cy, cz = np.array([-9.0, 0.200, 0.330, 0.460, 0.585, 9.0], F32), np.array([-9.0, 3.200, 9.0], F32)
        i, k = np.searchsorted(cy, y) - 1, np.searchsorted(cz, z) - 1
        e = np.minimum(np.minimum(y - cy[i], cy[i + 1] - y), np.minimum(z - cz[k], cz[k + 1] - z)).astype(F32)
        ident = i * 3 + k
        col = CREAM[None] * (0.94 + 0.10 * mo.hash01(ident, 51))[:, None]
        d = np.full(len(P), 9.0, F32)
        for line, w in [(BRANCH["stem"], 0.0034)] + [(t, 0.0030) for t in BRANCH["twig"]]:
            d = np.minimum(d, along(y, z, line)[0] * 1.0 - F32(w) + 9 * (np.abs(along(y, z, line)[1] - along(y, z, line)[3] / 2) > along(y, z, line)[3] / 2))
        ink = smooth(d, 0.0012)
        vein = np.zeros(len(P), F32)
        for (y0, z0), (y1, z1) in BRANCH["leaf"]:
            L = math.hypot(y1 - y0, z1 - z0)
            ey, ez = (y1 - y0) / L, (z1 - z0) / L
            s, t = (y - F32(y0)) * F32(ey) + (z - F32(z0)) * F32(ez), -(y - F32(y0)) * F32(ez) + (z - F32(z0)) * F32(ey)
            u = np.clip(s / F32(L), 0, 1)
            w = F32(0.0105) * np.clip(np.sin(math.pi * u ** F32(0.8)), 0, 1) ** F32(0.8)
            t = t + F32(0.10 * L) * (u - u * u)  # leaves bend a little
            dl = np.where((s > 0) & (s < L), np.abs(t) - w, 9.0)
            ink = np.maximum(ink, smooth(dl, 0.0012))
            vein = np.maximum(vein, np.where((s > 0.1 * L) & (s < 0.85 * L), smooth(np.abs(t) - F32(0.0006), 0.0008), 0))
        dark = hexlin("23291f")
        col = mix(col, dark[None], ink)
        col = mix(col, hexlin("6d7258")[None], 0.55 * vein)
        for (oy, oz), ra, rb in BRANCH["olive"]:
            dd = (np.hypot((y - F32(oy)) / F32(ra), (z - F32(oz)) / F32(rb)) - 1) * F32(rb)
            col = mix(col, hexlin("16181a")[None], smooth(dd))
        n = np.repeat(self.B[1][None], len(P), 0)
        return mo.finish(col.astype(F32), np.full(len(P), 0.22, F32), tilt(n, ident, 0.6), n, P, np.minimum(e, edge), S_unit(np.stack([0 * y, np.sign(y - (cy[i] + cy[i + 1]) / 2), np.sign(z - (cz[k] + cz[k + 1]) / 2)], 1) + 1e-9), 0.0018, 0.004, ident)


# ---------------------------------------------------------------------------------------------- the two men
EYE_SF = (-2.21, 9.5, 1.48)   # where the layout of Smith's front was measured from
EYE_CF = (-4.65, 4.52, 1.54)  # Carlos's front
EYE_B = (-5.11, -6.52, 2.01)  # both backs
LINE = "JUEGOS DE LA XIX OLIMPIADA MEXICO 68"
GREEN = ["55a47c", "4d9973", "4a936d", "539f78"]


def _px(q, x0, z0, k, px0=57.0, py0=57.0, sx=-1):
    return (x0 + sx * (q[0] - px0) / k, z0 - (q[1] - py0) / k)


def smith_jacket():
    f, b = front(0.72, EYE_SF), front(0.25, EYE_B)
    lo, hi = (-0.42, 0.45, 3.40), (0.45, 1.00, 4.80)
    p = lambda x, y: _px((x, y), 0.4, 4.7, 1157.0)
    d = lambda x, y: (-x / 1157.0, -y / 1157.0)
    out = [
        Strip(f, lo, hi, [(0.170, 4.800), (0.147, 4.697), (0.104, 4.594), (0.060, 4.455), (0.026, 4.334), (0.0205, 4.230), (0.014, 4.130)], [0.070, 0.066, 0.064, 0.062, 0.056, 0.040, 0.026], GREEN, cuts=[0.245, 0.372, 0.545], seed=1, clip=(0.0035, -1)),
        Strip(f, lo, hi, [(-0.400, 4.680), (-0.285, 4.589), (-0.190, 4.498), (-0.104, 4.412), (-0.035, 4.326), (-0.009, 4.230), (-0.004, 4.130)], [0.066, 0.066, 0.064, 0.062, 0.056, 0.040, 0.026], GREEN[::-1], cuts=[0.290, 0.432, 0.555], seed=2, clip=(0.0035, 1)),
        Button(f, lo, hi, (-0.210, 4.369), 0.076, 0.054, turn=-4, field="8f9a98", ink="3b4348"),
        Letter(f, lo, hi, "U", p(765, 580), d(112, 12), d(2, -76), seed=1),
        Letter(f, lo, hi, "S", p(765, 690), d(104, 40), d(28, -100), seed=2),
        Letter(f, lo, hi, "A", p(768, 800), d(104, 88), d(48, -122), seed=3),
        Strip(f, lo, hi, [(0.047, 4.020), (0.036, 3.850), (0.022, 3.690), (0.020, 3.672)], 0.040, ["1e2650", "2a3468", "1a2146"], cuts=0.085, seed=3),
        Bib(f, lo, hi, [(0.365, 4.095), (-0.200, 4.062), (-0.167, 3.700), (0.347, 3.722)], [("3", 0.05, 0.257, 0.06, 0.755), ("0", 0.299, 0.533, 0.06, 0.755), ("7", 0.651, 0.929, 0.06, 0.765)], (LINE, 0.07, 0.885, 0.862, 0.955), seed=1),
        Bib(b, (-0.42, 0.0, 3.80), (0.42, 0.50, 4.50), [(-0.195, 4.364), (0.290, 4.355), (0.247, 4.003), (-0.254, 3.992)], [("3", 0.080, 0.385, 0.06, 0.80), ("0", 0.420, 0.720, 0.06, 0.80), ("7", 0.730, 0.970, 0.06, 0.80)], (LINE, 0.05, 0.95, 0.865, 0.965), seed=2),
    ]
    return out


def carlos_front(which):
    """Everything on his chest. The jacket, the shirt and the trousers each ask for the same drawing and keep what lands on them."""
    f = front(-1.42, EYE_CF)
    lo, hi = (-0.85, -1.95, 2.60), (0.50, -1.15, 4.15)
    p = lambda x, y: _px((x, y), 0.1, 4.0, 1157.0, px0=1392.0)
    d = lambda x, y: (-x / 1157.0, -y / 1157.0)
    ribbon = [
        Strip(f, lo, hi, [(0.022, 4.000), (0.029, 3.902), (0.044, 3.800), (0.046, 3.695), (0.024, 3.617), (0.0095, 3.470)], [0.056, 0.058, 0.066, 0.062, 0.050, 0.024], GREEN, cuts=[0.336, 0.440], seed=4, clip=(-0.0010, -1)),
        Strip(f, lo, hi, [(-0.420, 4.150), (-0.287, 4.010), (-0.192, 3.894), (-0.123, 3.790), (-0.080, 3.703), (-0.036, 3.617), (-0.0095, 3.470)], [0.040, 0.042, 0.050, 0.060, 0.060, 0.050, 0.024], GREEN[::-1], cuts=[0.343, 0.560, 0.690], seed=5, clip=(-0.0010, 1)),
    ]
    beads = ["d9a441", "7a1a22", "3f7d4c", "e0b050", "9c1f38", "4a8a55", "e2b24d", "b3262f", "57a99a", "dca640", "9b1a33", "4d8a4a",
             "d9a441", "b3262f", "5aa997", "d39a2f", "7f1420", "4a8a55", "e0b050", "c04a74", "8fc3a4"]
    line = [p(x, y) for x, y in ((1390, 340), (1375, 470), (1352, 570), (1350, 700), (1345, 800), (1355, 960), (1380, 1100), (1395, 1200), (1470, 1320), (1560, 1365), (1625, 1350), (1632, 1250), (1640, 1100), (1650, 950), (1655, 800), (1660, 680), (1665, 570), (1655, 450))]
    line = [tuple(r) for r in S.spline(line, 60)]
    waist = [
        Strip(f, lo, hi, [p(*q) for q in ((1240, 1320), (1310, 1318), (1480, 1315), (1660, 1305), (1995, 1280), (2060, 1274))], 0.016, ["d9a441", "cf9a38"], cuts=0.09, slant=0.5, seed=7),
        Strip(f, lo, hi, [p(1240, 1430), p(1310, 1425), p(2032, 1380), p(2100, 1375)], 0.039, ["ece6d6", "e2dbc8"], cuts=0.090, slant=0.9, seed=8),
    ]
    if which == "shirt":
        curve = lambda q: [tuple(r) for r in S.spline([p(*k) for k in q], 30)]
        neck = [Strip(f, lo, hi, curve(((1440, 170), (1505, 205), (1580, 225), (1650, 210), (1715, 180), (1760, 150))), 0.012, ["ece6d6"], cuts=0.09, seed=9),
                Strip(f, lo, hi, curve(((1440, 225), (1505, 255), (1580, 262), (1640, 245), (1690, 222), (1750, 185))), 0.012, ["ece6d6"], cuts=0.09, seed=10)]
        return ribbon + neck + [Strip(f, lo, hi, line, 0.032, beads, cuts=0.085, seed=6, gloss=0.12)] + waist
    if which == "trousers":
        return waist
    bib9 = [(-0.252, 3.320), (-0.475, 3.351), (-0.602, 3.012), (-0.404, 2.969)]
    v25, q25 = on_quad((0.408, -1.530, 3.186), (0.176, -1.390, 3.131), (0.232, -1.420, 2.776), (0.464, -1.600, 2.848), (0.5, 1, 0))
    b = front(-2.05, EYE_B)
    return ribbon + [
        Button(f, lo, hi, (-0.389, 3.672), 0.091, 0.071, turn=8, field="4c757c", ink="33474e"),
        Letter(f, lo, hi, "U", p(1725, 550), d(137, -15), d(-33, -122), seed=4),
        Letter(f, lo, hi, "S", p(1855, 675), d(125, -25), d(-38, -122), seed=5),
        Letter(f, lo, hi, "A", p(1958, 778), d(150, -30), d(-48, -118), seed=6),
        Patch(f, lo, hi, "c48a22", poly=[p(1828, 722), p(1882, 716), p(1893, 770), p(1843, 778)]),
        Patch(f, lo, hi, "b9c2c2", disc=((-0.330, 3.351), 0.030, 0.027)),
        Bib(f, lo, hi, bib9, [("9", 0.06, 0.71, 0.09, 0.72)], ("EXICO 68", 0.03, 0.92, 0.875, 0.965), seed=3, cell=0.085, diag=0.15),
        Bib(v25, (0.10, -1.95, 2.70), (0.60, -1.20, 3.30), q25, [("2", 0.08, 0.46, 0.09, 0.72), ("5", 0.55, 0.93, 0.09, 0.72)], ("JUEGOS DE LA XIX OLI", 0.05, 0.97, 0.875, 0.965), seed=4, diag=0.15),
        Bib(b, (-0.45, -2.30, 3.30), (0.45, -1.80, 3.95), [(-0.179, 3.820), (0.273, 3.752), (0.226, 3.396), (-0.257, 3.454)], [("2", 0.075, 0.400, 0.06, 0.80), ("5", 0.440, 0.640, 0.06, 0.80), ("9", 0.690, 0.965, 0.06, 0.80)], (LINE, 0.04, 0.96, 0.865, 0.965), seed=5),
    ]
