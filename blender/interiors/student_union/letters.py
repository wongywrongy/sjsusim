"""Lettering as geometry: raised letters on a wall, flat words on signs. The outlines are baked into letters.json, so the build
needs no font. To add characters: python blender/interiors/student_union/letters.py (reads STIX and DejaVu, both free fonts that
come with matplotlib, the same two the shared kit draws its signs with)."""
import json
import math
import os

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "letters.json")
FONTS = dict(serif=("STIXGeneralBol.ttf", 3), sans=("DejaVuSans-Bold.ttf", 2))
CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789&.,:%$'-!"
_data = None


def glyphs():
    global _data
    if _data is None:
        with open(FILE, encoding="utf-8") as f:
            _data = json.load(f)
    return _data


def layout(text, size, font="serif", gap=0.0):
    """[(outer ring, holes)] with x from 0, z from the base line, capitals `size` high; and the width."""
    g = glyphs()[font]
    k = size / g["cap"]
    x, out = 0.0, []
    for c in text:
        if c == " ":
            x += g["space"] * k + gap
            continue
        adv, parts = g["chars"][c]
        for ring, holes in parts:
            out.append(([(x + p[0] * k, p[1] * k) for p in ring], [[(x + p[0] * k, p[1] * k) for p in h] for h in holes]))
        x += adv * k + gap
    return out, x - gap


def word(m, a, b, z, size, text, color, font="serif", gap=0.0, off=0.002, depth=0.0, edge=None, align="c", arc=0.0, surf="satin", uv=None):
    """A word on a wall seen from the right-hand side of a -> b, capitals `size` high, base line at z. depth > 0: raised that far, with
    sides of `edge`. off: how far its face (its foot, when raised) stands before the wall. arc: how much higher the middle stands.
    uv: one spot of the picture for all of it, as in Mesh.face (letters that glow on a screen)."""
    from ..kit.mesh import REPEAT, area2, tint_of, triangulate
    L = math.dist(a[:2], b[:2])
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    r = (d[1], -d[0])                                        # towards the viewer
    parts, w = layout(text, size, font, gap)
    s0 = (L - w) / 2 if align == "c" else 0.0 if align == "l" else L - w
    lift = lambda x: z + arc * (1 - (2 * x / w - 1) ** 2) if arc else z
    P = lambda p, o: (a[0] + d[0] * (s0 + p[0]) + r[0] * o, a[1] + d[1] * (s0 + p[0]) + r[1] * o, lift(p[0]) + p[1])
    c = color if isinstance(color, tuple) else (surf, color)
    e = c if edge is None else edge if isinstance(edge, tuple) else (surf, edge)
    for ring, holes in parts:
        q, tri = triangulate(ring, holes)
        m._bucket(c).add([P(p, off + depth) for p in q], (r[0], r[1], 0), q if uv is None else [(uv[0] * REPEAT[c[0]], uv[1] * REPEAT[c[0]])] * len(q), q, tint_of(c), tri)
        if depth:
            for loop, out in [(ring, 1)] + [(h, -1) for h in holes]:
                loop = loop if area2(loop) * out > 0 else loop[::-1]
                for p, t in zip(loop, loop[1:] + loop[:1]):
                    m.face([P(p, off), P(t, off), P(t, off + depth), P(p, off + depth)], e)
    return w


def bake():
    import matplotlib
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    out = {}
    for key, (file, seg) in FONTS.items():
        fp = FontProperties(fname=os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf", file))
        size = 100

        def rings(c):
            loops, cur = [], []
            for v, code in TextPath((0, 0), c, size=size, prop=fp).iter_segments(simplify=False, curves=True):
                if code == 1:
                    cur = [tuple(v)]
                elif code == 2:
                    cur.append(tuple(v))
                elif code in (3, 4):
                    p = [cur[-1]] + [tuple(v[i:i + 2]) for i in range(0, len(v), 2)]
                    for i in range(1, seg + 1):
                        t = i / seg
                        q = p
                        while len(q) > 1:
                            q = [((1 - t) * x[0] + t * y[0], (1 - t) * x[1] + t * y[1]) for x, y in zip(q, q[1:])]
                        cur.append(q[0])
                elif code == 79 and len(cur) > 2:
                    loops.append(cur)
                    cur = []
            clean = []
            for l in loops:
                l = [(round(x / size, 4), round(y / size, 4)) for x, y in l]
                l = [p for i, p in enumerate(l) if math.dist(p, l[i - 1]) > 0.004]
                clean.append(l)
            area = lambda l: sum(l[i - 1][0] * l[i][1] - l[i][0] * l[i - 1][1] for i in range(len(l))) / 2

            def inside(p, l):
                n = False
                for i in range(len(l)):
                    a, b = l[i - 1], l[i]
                    if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
                        n = not n
                return n
            clean.sort(key=lambda l: -abs(area(l)))
            parts = []
            for l in clean:
                home = next((q for q in parts if inside(l[0], q[0])), None)
                if home:
                    home[1].append(l)
                else:
                    parts.append((l, []))
            return parts
        width = lambda t: TextPath((0, 0), t, size=size, prop=fp).get_extents().width / size
        adv = lambda c: (width("H" + c + "H") - width("HH")) if c != " " else width("H H") - width("HH")
        cap = TextPath((0, 0), "H", size=size, prop=fp).get_extents().height / size
        out[key] = dict(cap=round(cap, 4), space=round(adv(" "), 4), chars={c: [round(adv(c), 4), rings(c)] for c in CHARS})
    with open(FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(out, separators=(",", ":"), sort_keys=True) + "\n")


if __name__ == "__main__":
    bake()
    print(os.path.getsize(FILE))
