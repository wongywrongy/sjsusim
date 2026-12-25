"""The tile mosaic: hand-cut glazed tiles laid on the surface of the figures, with grout between them.

Tiles are planted on the surface itself and relaxed there, so they stay evenly sized around arms and folds. Every tile has one
color, one gloss and one flat face; the grout is lower, dull and sandy. Areas of the suit (stripes, numbers, ribbons...) are cut
from each other with grout as well, the way the real mosaic is.
"""
import numpy as np

from bake import hexlin

F32 = np.float32

GROUT = hexlin("7a766d")


class Palette:
    """Weighted glaze colors. Each tile takes one and drifts a little in brightness and hue."""

    def __init__(self, *entries, drift=0.12):
        self.w = np.array([e[0] for e in entries], float); self.w /= self.w.sum()
        self.c = np.array([hexlin(e[1]) for e in entries])
        self.r = np.array([e[2] if len(e) > 2 else 0.0 for e in entries])
        self.drift = drift

    def draw(self, rng, n):
        i = rng.choice(len(self.w), n, p=self.w)
        c = self.c[i] * np.exp(rng.normal(0, self.drift, (n, 1))) * np.exp(rng.normal(0, self.drift * 0.35, (n, 3)))
        return c, self.r[i]


NAVY = Palette((0.36, "2a356c"), (0.24, "222a57"), (0.14, "374179"), (0.10, "1b2143"), (0.07, "4a5077", 0.05), (0.06, "5f6486", 0.08), (0.03, "7d809e", 0.10))
NAVY_PANTS = Palette((0.40, "263061"), (0.27, "1e264e"), (0.15, "323c73"), (0.10, "181d3b"), (0.06, "474d72", 0.06), (0.02, "646889", 0.08))
CREAM = Palette((0.6, "ece6d6"), (0.4, "e4dcc8"), drift=0.03)
WHITE = hexlin("efe6d2")
RED = hexlin("b8231a")
BLACK = hexlin("16171c")


class Zone:
    """Irregular tiles covering one area."""

    def __init__(self, name, spacing, palette, relax=6, rough=(0.10, 0.24), tilt=1.8, grout=0.0037, bevel=0.007, seed=1, layout=None):
        self.name, self.spacing, self.palette, self.relax = name, spacing, palette, relax
        self.rough, self.tilt, self.grout, self.bevel, self.seed = rough, tilt, grout, bevel, seed
        self.layout = layout  # function (V, T) -> tile centers and normals, for areas laid in courses
        self.S = None

    def plant(self, P, N, area, rng_seed=0, given=None):
        """Scatter tile centers over surface samples and relax them until they spread evenly (or take the given centers)."""
        rng = np.random.default_rng(self.seed * 7919 + rng_seed)
        if given is not None:
            self._settle(P.astype(np.float64), N, given[0] + rng.normal(0, 0.0022, given[0].shape), given[1], rng)
            return
        k = int(max(1, min(len(P), round(area / (0.866 * self.spacing ** 2)))))
        # farthest-ish start: random picks with a minimum gap
        order = rng.permutation(len(P))
        pick = []
        gap2 = (self.spacing * 0.62) ** 2
        Pn = P.astype(np.float64)
        for i in order[: 40 * k]:
            if len(pick) >= k:
                break
            if not pick or ((Pn[pick] - Pn[i]) ** 2).sum(1).min() > gap2:
                pick.append(i)
        while len(pick) < k:
            pick.append(order[rng.integers(len(order))])
        S, SN = Pn[pick].copy(), N[pick].astype(np.float64).copy()
        for it in range(self.relax):
            own = self._assign(Pn, N, S, SN)
            cnt = np.maximum(np.bincount(own, minlength=k), 1)[:, None]
            C = np.stack([np.bincount(own, Pn[:, j], k) for j in range(3)], 1) / cnt
            CN = np.stack([np.bincount(own, N[:, j], k) for j in range(3)], 1)
            ok = np.linalg.norm(CN, axis=1) > 1e-6
            S[ok] = C[ok]
            SN[ok] = CN[ok] / np.linalg.norm(CN[ok], axis=1, keepdims=True)
        self._settle(Pn, N, S, SN, rng)

    def _settle(self, Pn, N, S, SN, rng):
        """Face plane, color, gloss and small tilt of every tile."""
        k = len(S)
        own = self._assign(Pn, N, S, SN)
        cnt = np.bincount(own, minlength=k)
        CN = np.stack([np.bincount(own, N[:, j], k) for j in range(3)], 1)
        CP = np.stack([np.bincount(own, Pn[:, j], k) for j in range(3)], 1) / np.maximum(cnt, 1)[:, None]
        ok = (cnt > 0) & (np.linalg.norm(CN, axis=1) > 1e-6)
        self.S, self.SN, self.face = S[ok], SN[ok], CP[ok]
        fn = CN[ok] / np.linalg.norm(CN[ok], axis=1, keepdims=True)
        self.flat = fn
        n = len(self.S)
        self.color, dr = self.palette.draw(rng, n)
        self.gloss = rng.uniform(self.rough[0], self.rough[1], n) + dr
        # each tile was pressed in by hand: a degree or two off
        t = np.radians(self.tilt) * rng.normal(size=(n, 3))
        t -= (t * fn).sum(1, keepdims=True) * fn
        self.N = fn + t
        self.N /= np.linalg.norm(self.N, axis=1, keepdims=True)

    @staticmethod
    def _assign(P, N, S, SN, chunk=20000):
        out = np.empty(len(P), np.int64)
        s2 = (S * S).sum(1)
        for i in range(0, len(P), chunk):
            p = P[i:i + chunk]
            d = (p * p).sum(1)[:, None] + s2[None] - 2 * p @ S.T
            d += 1.0 * (N[i:i + chunk] @ SN.T < -0.1)
            out[i:i + chunk] = d.argmin(1)
        return out

    def candidates(self, C, CN, k=10, chunk=8000):
        """For every triangle, the nearest tiles; texels then only look at those."""
        k = min(k, len(self.S))
        out = np.empty((len(C), k), np.int32)
        s2 = (self.S * self.S).sum(1)
        for i in range(0, len(C), chunk):
            c = C[i:i + chunk]
            d = (c * c).sum(1)[:, None] + s2[None] - 2 * c @ self.S.T
            d += 1.0 * (CN[i:i + chunk] @ self.SN.T < -0.1)
            out[i:i + chunk] = np.argpartition(d, k - 1, axis=1)[:, :k] if k < len(self.S) else np.arange(k)[None]
        self.cand = out

    def lookup(self, P, N, cand):
        """Nearest tile, distance to the nearest joint and the direction toward it."""
        S = self.S[cand].astype(F32)
        D = P[:, None, :] - S
        d2 = np.einsum("ijk,ijk->ij", D, D)
        d2 = d2 + F32(1.0) * (np.einsum("ik,ijk->ij", N, self.SN[cand].astype(F32)) < -0.1)
        r = np.arange(len(P))
        i = d2.argmin(1)
        s1 = S[r, i]
        V = S - s1[:, None]
        l = np.linalg.norm(V, axis=2)
        with np.errstate(divide="ignore", invalid="ignore"):
            b = (d2 - d2[r, i][:, None]) / (2 * l)
        b[r, i] = 1e9
        b = np.where(l < 1e-6, 1e9, b)
        j = b.argmin(1)
        # soften the corners a little: hand-cut tiles have no needle points
        k = F32(0.0022)
        e = b[r, j]
        soft = -k * np.log(np.maximum(np.exp(-np.clip((b - e[:, None]) / k, 0, 40)).sum(1), 1)) + e
        dirv = V[r, j] / np.maximum(l[r, j], 1e-6)[:, None]
        return cand[r, i], soft, dirv, s1

    def shade(self, P, N, cand, edge):
        """edge: distance to the border of the area. Returns color, roughness, normal, and how much is tile (0 grout, 1 tile)."""
        i, e, dirv, s1 = self.lookup(P, N, cand)
        side = edge < e
        away = P - s1
        away /= np.maximum(np.linalg.norm(away, axis=1, keepdims=True), 1e-6)
        dirv = np.where(side[:, None], away, dirv)
        e = np.minimum(e, edge)
        return finish(self.color[i], self.gloss[i], self.N[i], N, P, e, dirv, self.grout, self.bevel, i)


def finish(color, gloss, tile_n, surf_n, P, e, dirv, grout, bevel, ident):
    """Common look of a glazed tile next to its joint: a rounded glossy edge, then dull grout."""
    e = e.astype(F32)
    t = np.clip((e - grout) / 0.0024 + 0.5, 0, 1)[:, None]  # tile coverage, softened over about the size of a texel
    lip = np.clip(1 - (e - grout) / bevel, 0, 1)
    dv = dirv - (dirv * tile_n).sum(1, keepdims=True) * tile_n
    n = tile_n + dv * (0.85 * lip ** 2)[:, None]
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    # glaze: thin and paler on the rounded edge, faint clouds inside
    cloud = 1 + 0.07 * wave(P, 0.055, 3) + 0.04 * wave(P, 0.021, 4)
    c = color * cloud[:, None]
    c = c * (1 + 0.55 * lip[:, None] ** 3) + 0.018 * lip[:, None] ** 3
    g = GROUT[None] * (0.86 + 0.16 * wave(P, 0.012, 5) + 0.12 * wave(P, 0.0045, 6))[:, None]
    gn = surf_n + 0.10 * np.stack([wave(P, 0.006, 7), wave(P, 0.006, 8), wave(P, 0.006, 9)], 1)
    n = n * t + gn * (1 - t)
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    r = (gloss + 0.05 * lip) * t[:, 0] + 0.88 * (1 - t[:, 0])
    return c * t + g * (1 - t), r, n, t[:, 0]


_WAVES = {}


def wave(P, scale, seed):
    """Cheap smooth noise, about -1..1."""
    if (scale, seed) not in _WAVES:
        rng = np.random.default_rng(500 + seed)
        k = rng.normal(size=(5, 3)); k *= (2 * np.pi / scale * rng.uniform(0.6, 1.5, 5) / np.linalg.norm(k, axis=1))[:, None]
        _WAVES[(scale, seed)] = (k.astype(F32), rng.uniform(0, 6.28, 5).astype(F32))
    k, ph = _WAVES[(scale, seed)]
    q = P.astype(F32) @ k.T
    return (np.sin(q + ph + 1.4 * np.sin(q[:, [1, 2, 3, 4, 0]] * F32(0.53)))).sum(1) / F32(3.0)


def rows(along, across, length, seed=0, jitter=0.18):
    """Cut a strip into pieces: piece number, distance to the nearest cross joint, center of the piece along the strip."""
    q = along / length
    i = np.floor(q).astype(np.int64)

    def cutpos(j):
        h = np.sin((j * 127.1 + seed * 311.7)) * 43758.5453
        return j + jitter * (2 * (h - np.floor(h)) - 1)

    lo, hi = cutpos(i), cutpos(i + 1)
    i = np.where(q < lo, i - 1, np.where(q >= hi, i + 1, i))
    lo, hi = cutpos(i), cutpos(i + 1)
    e = np.minimum(q - lo, hi - q) * length
    return i, e.astype(F32), ((lo + hi) / 2 * length).astype(F32)


def hash01(i, seed=0):
    h = np.sin(np.asarray(i, np.float64) * 12.9898 + seed * 78.233) * 43758.5453
    return (h - np.floor(h)).astype(F32)
