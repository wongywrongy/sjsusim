"""One tree model: from a species entry to the vertex arrays of its three detail levels: close, near, middle."""
import numpy as np

from . import broadleaf, conifer, light, palm
from .core import rng
from .mesh import Mesh, add_cards, bend_normals
from .species import BARK_TILE, BROADLEAF, CONIFER, PALM

ALL = {**BROADLEAF, **CONIFER, **PALM}

# Triangles allowed per model (tools/assets/budgets.json: 40,000 and 3,000 middle) and the share of it for bark.
# close: strong graphics cards up to about 45 m. near: the same further out, and laptops close by. middle: laptops.
LIMIT, WOOD = (39_000, 14_500, 2_950), (9_500, 4_200, 760)
LEVELS = ("hi", "near", "mid")


def variants():
    return [(kind, i) for kind, s in ALL.items() for i in range(len(s["variants"]))]


def spec_of(kind, i):
    base = {k: v for k, v in ALL[kind].items() if k != "variants"}
    s = {**base, **base.pop("_", {}), **ALL[kind]["variants"][i]}
    s["bark_tile"] = BARK_TILE[s["bark"]]
    s["name"] = f"{kind}_{i}"
    if "second" in s:
        s["second_tile"] = BARK_TILE[s["second"]]
    return s


def leaf_cloud(a, cover):
    """Leaf area as points, taken from the leaf triangles of a finished mesh (palms have no card list)."""
    leaf = a["data"][a["tri"][:, 0], 0] > 0.5
    T = a["pos"][a["tri"][leaf]]
    area = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2 * cover
    return light.Leafiness(T.mean(1), area)


def natural(spec, near):
    """Measured size of the finished model: what the game scales from."""
    P = near["pos"]
    leaf = near["data"][:, 0] > 0.5
    rad = np.hypot(P[leaf, 0], P[leaf, 1])
    top = float(np.percentile(P[leaf, 2], 99.7))
    return {"height": top, "radius": float(np.percentile(rad, 97)), "base": float(np.percentile(P[leaf, 2], 1.0))}


def fitted_wood(lines, spec, kind, i, level):
    """Bark mesh within its share: leave out thin twigs, which the leaves hide, until it fits."""
    cut = 1.0
    while True:
        m = Mesh()
        broadleaf.wood_mesh(m, lines, {**spec, "cut": cut}, rng("wood", kind, i), level)
        n = sum(len(t) for t in m.tri)
        if n <= WOOD[level]:
            return m, n
        cut *= 1.12


def thinned(cards, most, r):
    """At most this many cards, each a little larger so that the leaf area stays the same."""
    if len(cards) <= most:
        return cards
    grow = np.sqrt(len(cards) / most)
    cards = cards.take(np.sort(r.permutation(len(cards))[:most]))
    cards.scale *= grow
    return cards


def build(kind, i, info, rays=96):
    """Returns (spec, arrays per level, size). info: the sprite measurements of the species' leaf sheet."""
    spec = spec_of(kind, i)
    lods = []
    if kind in PALM:
        fn = {"fan": palm.build_fan, "date": palm.build_date, "clump": palm.build_clump}[spec["make"]]
        for level in range(3):
            m = Mesh()
            fn(m, spec, rng("tree", kind, i), info, level)
            lods.append(m.arrays())
        vol = leaf_cloud(lods[0], 0.5)
        amount = 0.25
    else:
        r = rng("tree", kind, i)
        grow = broadleaf.build if kind in BROADLEAF else conifer.build_column if spec.get("column") else conifer.build
        lines, cards = grow(spec, r, info)
        if kind in BROADLEAF:  # no twigs on the bare trunk
            cards = cards.take(np.nonzero(cards.foot[:, 2] > 0.7 * spec["base"])[0])
        vol = light.from_cards(cards, info)
        for level in range(3):
            m, used = fitted_wood(lines, spec, kind, i, level)
            most = int((LIMIT[level] - used) / (3.16 if level < 2 else 3.4))
            if level < 2:
                c = thinned(cards, most, rng("thin", kind, i))
            else:
                c = broadleaf.merge_cards(cards, info, {**spec, "mid_cards": min(spec.get("mid_cards", 600), most)}, rng("mid", kind, i))
            # twigs deep inside the crown are flat: two triangles instead of four, and nobody can tell
            light_in = vol.visibility_at(c.center(info), dirs=48)[:, 3]
            deep = light_in < np.quantile(light_in, 0.42 if level < 2 else 0.30)
            add_cards(m, c.take(np.nonzero(~deep)[0]), info, fold=0.38 if level < 2 else 0.42)
            add_cards(m, c.take(np.nonzero(deep)[0]), info, fold=0)
            lods.append(m.arrays())
        amount = 0.55
    for a in lods:
        a["vis"] = vol.visibility_at(a["pos"], dirs=rays)
        bend_normals(a, None, amount)
    return spec, lods, natural(spec, lods[0])
