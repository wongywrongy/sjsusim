"""The surfaces the corner adds to the shared table (kit/surfaces.py), appended while this build runs: numbers that stand in the
shared GLB files stay right. The whole table goes into student_union_corner_kit.json, with the folder of its pictures."""
from ...kit import mesh as K
from ...kit import surfaces as S

SHARED_LAYERS = tuple(S.LAYERS)
MENUS = ["menu%d" % i for i in range(1, 6)]
LAYERS = ["ceiltile", "quarry", "subway", "corrugated", *MENUS, "notes1", "notes2", "marks"]

# name: layer, repeat (m; divides 12), roughness, metalness, relief, glow, opacity, tone drift, default colour.  opacity -1: a decal, its picture's alpha covers.
T = {
    "ceil_tile": ("ceiltile", 1.2, 0.95, 0, 0.5, 0, 1, 0.02, "#eceae3"),
    "quarry": ("quarry", 1.2, 0.55, 0, 0.7, 0, 1, 0.05, "#8a4a36"),
    "subway": ("subway", 1.2, 0.13, 0, 0.5, 0, 1, 0.02, "#f3f1ea"),
    "terrazzo_fine": ("terrazzo", 0.5, 0.16, 0, 0.0, 0, 1, 0.05, "#cfcdc2"),
    "corrugated": ("corrugated", 1.2, 0.45, 0.55, 1.0, 0, 1, 0.05, "#a9aeae"),
    "note1": ("notes1", 8, 0.6, 0, 0.0, 0, 1, 0.0, "#ffffff"),
    "note2": ("notes2", 8, 0.6, 0, 0.0, 0, 1, 0.0, "#ffffff"),
    "screen1": ("notes1", 8, 0.12, 0, 0.0, 1.2, 1, 0.0, "#ffffff"),
    "screen2": ("notes2", 8, 0.12, 0, 0.0, 1.2, 1, 0.0, "#ffffff"),
    "mark": ("marks", 8, 0.75, 0, 0.0, 0, -1, 0.0, "#ffffff"),
    "wet": ("marks", 8, 0.05, 0, 0.0, 0, -1, 0.0, "#ffffff"),
    "neon": ("plain", 1, 0.5, 0, 0.0, 3.2, 1, 0.0, "#ffffff"),
    "heat": ("plain", 1, 0.5, 0, 0.0, 2.4, 1, 0.0, "#ff8a3c"),
    "food": ("cast", 0.5, 0.42, 0, 0.8, 0, 1, 0.08, "#ffffff"),
    "paper": ("plain", 1, 0.85, 0, 0.3, 0, 1, 0.0, "#f4f1ea"),
    "kraft": ("fabric", 0.5, 0.9, 0, 0.12, 0, 1, 0.02, "#b98f5e"),
    "liquid": ("plain", 1, 0.08, 0, 0.0, 0, 1, 0.0, "#6b3f22"),
    "cup_clear": ("plain", 3, 0.08, 0, 0.0, 0, 0.32, 0.0, "#eef2f0"),
}
for i, l in enumerate(MENUS):
    T["board%d" % (i + 1)] = (l, 8, 0.25, 0, 0.0, 0.62, 1, 0.0, "#ffffff")          # lit from behind
    T["sign%d" % (i + 1)] = (l, 8, 0.45, 0, 0.0, 0.62, 1, 0.0, "#ffffff")
GLASS = {"cup_clear"}
DECAL = {"mark", "wet"}


def install():
    if "ceil_tile" in S.T:
        return
    S.LAYERS.extend(LAYERS)
    for n, v in T.items():
        S.T[n] = v
        S.INDEX[n] = len(S.NAMES)
        S.NAMES.append(n)
        S.TINT[n], S.REPEAT[n] = v[8], v[1]
        S.BUCKET[n] = "glass" if n in GLASS or n in DECAL else "solid"
    if len(S.NAMES) > 127:
        raise ValueError("the surface number has seven bits")


def bar(self, a, b, w, t, surf, up=(0, 0, 1), caps=True, grain=None):
    """Mesh.bar of the shared kit turns its faces inwards: you see the far side of the bar, and baked light finds it dark. This one
    is the same beam the right way round, for everything build_corner.py makes. The ordinary files stay as they are."""
    d = K.unit(K.sub(b, a))
    s = K.cross(d, up)
    if K.dot(s, s) < 1e-9:
        s = K.cross(d, (0, 1, 0))
    s = K.unit(s)
    n = K.cross(s, d)
    at = lambda p, x, y: tuple(p[i] + s[i] * x * w / 2 + n[i] * y * t / 2 for i in range(3))
    c = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for i in range(4):
        p, q = c[i], c[(i + 1) % 4]
        self.face([at(a, *p), at(b, *p), at(b, *q), at(a, *q)], surf, grain or d)
    if caps:
        self.face([at(a, *p) for p in c], surf, None)
        self.face([at(b, *p) for p in c][::-1], surf, None)


install()
K.Mesh.bar = bar
