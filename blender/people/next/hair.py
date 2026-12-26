"""Hair as strands drawn onto cards. Here, no Blender: python blender/people/next/hair.py

The strands of one card are drawn once, four times too large, into the hair part of sheet 3 (color, cover, relief).
Then cards are planted on the head in layers: dense and flat below, loose and lifted above, short and tight at the sides.
Writes high/part_hair.npz and high/pic_hair.npz (color, cover, normal, shade), and the roots painted on the skin: high/roots.npz.
"""
import cv2

from flat import *

rng = np.random.default_rng(11)
X, Y, BW, BH = HAIR
COLS, ROWS = 7, 2           # 14 different cards
SS = 4
CW, CH = BW // COLS, BH // ROWS


def strands(seed, dense, wild, tips, thin=1.05):
    """One card: cover, shade, height. Roots at the top."""
    r = np.random.default_rng(seed)
    w, h = CW * SS, CH * SS
    cover = np.zeros((h, w), np.float32)
    shade = np.zeros((h, w), np.float32)
    high = np.zeros((h, w), np.float32)
    y = np.linspace(0, 1, 60)
    clumps = np.sort(r.uniform(.08, .92, 9))
    reach = r.normal(0, .15, 9)          # every little bundle has its own length
    order = []
    for k in range(dense):
        x0 = r.uniform(.07, .93)
        c = clumps[np.abs(clumps - x0).argmin()]
        pull = r.uniform(.1, .95)
        amp, ph, fr = r.normal(0, wild), r.uniform(0, 6.3), r.uniform(.6, 1.6)
        x = x0 + (c - x0) * pull * .75 * y ** 1.6 + amp * np.sin(ph + fr * 2 * np.pi * y) * y + r.normal(0, .05) * y * y
        end = np.clip(tips + reach[np.abs(clumps - x0).argmin()] + r.normal(0, .12), .22, .985)
        order.append((r.uniform(0, 1), x, end))
    order.sort(key=lambda a: a[0])
    for z, x, end in order:
        n = int(60 * end)
        pts = np.stack([np.clip(x[:n], .03, .97) * w, y[:n] * h], 1)
        lum = .60 + .40 * z + r.normal(0, .13)
        for a in range(n - 1):
            thick = max(1, int(round(SS * thin * (1 - .82 * (a / n) ** 1.6))))
            p, q = [tuple(int(v * 16) for v in pts[i]) for i in (a, a + 1)]
            cv2.line(cover, p, q, 1.0, thick, cv2.LINE_AA, 4)
            cv2.line(shade, p, q, float(lum), thick, cv2.LINE_AA, 4)
            cv2.line(high, p, q, float(z), thick, cv2.LINE_AA, 4)
    return cover, shade, high


def sheet():
    color = np.zeros((BH, BW, 4), np.float32)
    nrm = np.zeros((BH, BW, 4), np.float32)
    shrink = lambda a: a.reshape(CH, SS, CW, SS, -1).mean((1, 3))
    for k in range(COLS * ROWS):
        r, c = divmod(k, COLS)
        kind = ("full", "full", "full", "full", "loose", "loose", "wisp")[c]
        cover, shade, high = strands(100 + k, dict(full=125, loose=50, wisp=10)[kind], dict(full=.045, loose=.08, wisp=.13)[kind], dict(full=.72, loose=.72, wisp=.80)[kind], dict(full=.85, loose=.8, wisp=.7)[kind])
        solid = shrink(cover)[..., 0]
        s = shrink(shade * 1.0)[..., 0] / np.maximum(solid, 1e-3)
        s = np.where(solid > .03, s, .7)
        # relief across the strands
        g = ndi.gaussian_filter(high, SS * .55)
        gx = np.gradient(g, axis=1) * 11
        gx = shrink(gx)[..., 0]
        y = np.linspace(0, 1, CH)[:, None]
        sl = (slice(r * CH, (r + 1) * CH), slice(c * CW, (c + 1) * CW))
        # dark at the root, where the hair lies on the hair of the others
        color[sl][..., :3] = (s * (.62 + .38 * smooth(0, .45, y)))[..., None]
        color[sl][..., 3] = np.clip(solid * 1.25, 0, 1) * smooth(0, .015, y)
        n = norm(np.stack([-np.clip(gx, -1.2, 1.2), 0 * gx, np.ones_like(gx)], -1))
        nrm[sl][..., :2] = n[..., :2] * .5 + .5
        nrm[sl][..., 2] = .56 + .12 * (1 - s)
        nrm[sl][..., 3] = .45 + .55 * smooth(0, .6, y)
        # no black fringe: color runs on under the clear parts
        block = color[sl]
        m = block[..., 3] > .06
        if m.any():
            i = ndi.distance_transform_edt(~m, return_distances=False, return_indices=True)
            for q in range(3):
                block[..., q] = block[..., q][i[0], i[1]]
    save("pic_hair", color=color, nrm=nrm)
    cv2.imwrite(os.path.join(TMP, "hair_sheet.png"), np.uint8(np.concatenate([color[..., [2, 1, 0]] * color[..., 3:], np.repeat(color[..., 3:], 3, 2)], 1) * 255))


H = load("part_head")
V, T = H["v"].astype(float), H["tri"]
N = vertex_normals(V, T).astype(float)
TOP = V[:, 2].max()
C = np.array([0, -.045, TOP - .105])      # middle of the skull


def side_line(p):
    """How far a place on the head is inside the hair, meters: over 0 hair grows. Smooth but not straight."""
    x, y, z = np.abs(p[..., 0]), p[..., 1], p[..., 2]
    # forehead: higher at the temples
    front_z = TOP - .063 + .012 * np.cos(np.clip(x / .062, 0, 1.6) * np.pi) * -.35 + .016 * smooth(.035, .062, x)
    # temple corner to the sideburn in front of the ear, around the ear, down to the neck
    ear_y, ear_z = -.030, TOP - .125
    a = z - front_z                                    # over the forehead line
    f = np.interp(z, [TOP - .16, TOP - .145, TOP - .115, TOP - .085, TOP - .06, TOP - .03], [-.048, -.060, -.062, -.074, -.098, -.14])
    b = y - f                                          # behind the temple line
    sideburn = z - (TOP - .142)
    ear = np.hypot((y - ear_y) / 1.0, (z - (TOP - .150)) / 1.35) - .034   # outside the ear
    nape = z - (TOP - .205 + .010 * smooth(0, .05, x))
    d = np.minimum(np.maximum(b, 0 * b - 1), np.where(y < f + .02, np.maximum(a, b), 1))
    d = np.minimum(np.where(z > front_z, np.maximum(a, b), b), 1)
    low = np.where(y < ear_y, np.minimum(sideburn, .05), nape)
    d = np.minimum(d, low)
    d = np.where(z < TOP - .10, np.minimum(d, ear), d)
    # behind the ear the line runs back toward the nape
    d = np.where((z < TOP - .15) & (y > ear_y), np.minimum(d, y - (-.012 + .9 * (TOP - .15 - z))), d)
    return d


# directions: from the whorl at the back of the crown
WHORL = np.array([.012, .045, TOP - .012])


def flow(p, n):
    """Where hair at p lies toward (unit, along the skin)."""
    away = p - WHORL
    down = np.array([0, 0, -1.0])
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    top = smooth(TOP - .055, TOP - .02, z)[..., None]
    fwd = np.stack([.75 + 0 * x, -1.0 + 0 * x, 0 * x], -1)            # the top goes forward and to his left
    sidewise = np.stack([0 * x, np.where(y < .02, -.35, .25), -1 + 0 * x], -1)
    back = smooth(.0, .05, y)[..., None]
    g = top * (fwd * (1 - back) + norm(away) * back) + (1 - top) * (sidewise * .8 + norm(away) * .4 + down * .3)
    g = g - n * (g * n).sum(-1, keepdims=True)
    return norm(g)


kd = cKDTree(V)


def onto(p):
    """Closest place on the skin, roughly, with its normal."""
    d, i = kd.query(p, 4)
    w = 1 / np.maximum(d, 1e-4)
    w /= w.sum(-1, keepdims=True)
    q, n = (V[i] * w[..., None]).sum(-2), norm((N[i] * w[..., None]).sum(-2))
    return q, n


def sample(count, sel, gap):
    """Even places on the scalp."""
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    ar = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    k = rng.choice(len(T), count * 40, p=ar / ar.sum())
    r = np.sort(rng.random((count * 40, 2)), axis=1)
    p = a[k] * r[:, :1] + b[k] * (r[:, 1:] - r[:, :1]) + c[k] * (1 - r[:, 1:])
    p = p[sel(p)]
    out = []
    for q in p:
        if len(out) >= count:
            break
        if not out or np.min(((np.array(out) - q) ** 2).sum(1)) > gap * gap:
            out.append(q)
    return np.array(out)


verts, tris, uvs, nors, lens = [], [], [], [], []


EAR = V[(np.abs(V[:, 0]) > .0765) & (V[:, 2] > TOP - .165) & (V[:, 2] < TOP - .085) & (V[:, 1] > -.065) & (V[:, 1] < .005)]
ears = cKDTree(EAR)


def card(root, long, wide, lift, bend, twist, kind, segs, drift, again=False):
    """One strip that grows out of the skin, leans over and follows the flow, `lift` over the skin."""
    q, n = onto(root)
    # the fringe ends over the brows
    if not again:
        long *= .66 + .34 * smooth(-.115, -.035, q[1]) if q[2] > TOP - .08 else 1
        if q[1] < -.080 and q[2] > TOP - .08:
            long *= rng.uniform(.55, 1.22)
            wide *= .72
            if rng.random() < .5:
                kind = int(rng.choice([4, 5, 11, 12, 6, 13]))
            drift += rng.normal(.30, .30)
    if np.linalg.norm(q - WHORL) < .022:
        drift += rng.uniform(-1.6, 1.6)
    p = q - n * .002
    d = flow(q, n)
    c, s = np.cos(drift), np.sin(drift)
    d = norm(d * c + np.cross(n, d) * s)
    pts, side = [p], []
    step = long / segs
    dirn = norm(d + n * lift * 2.2)
    cur = p
    for k in range(segs):
        cur = cur + dirn * step
        s_, m = onto(cur)
        h = (cur - s_) @ m
        want = lift * long * np.sin(np.pi * min(1, (k + 1) / segs * .62)) + .0015 + .0006 * segs
        cur = cur + m * (max(want - h, 0) * .9 if h < want else (want - h) * .35)
        pts.append(cur)
        f = flow(s_, m)
        f = norm(f * c + np.cross(m, f) * s)
        dirn = norm(dirn * .45 + f * .55 + np.array([0, 0, -1]) * bend * (k + 1) / segs)
    pts = np.array(pts)
    # no hair over the ear
    if (ears.query(pts[1:])[0] < .007).any():
        return None if again else card(root, long * .45, wide * .8, lift * .4, bend, twist, kind, segs, drift, True)
    tan = norm(np.gradient(pts, axis=0))
    _, mm = onto(pts)
    b = norm(np.cross(tan, mm))
    b = norm(b * np.cos(twist) + np.cross(tan, b) * np.sin(twist))
    t = np.linspace(0, 1, segs + 1)
    w = wide * (1 - .45 * t ** 2) * np.minimum(1, .7 + t * 3)
    r, cc = divmod(kind, COLS)
    u0, v0 = X + cc * CW + 2, Y + r * CH + 1
    base = sum(len(a) for a in verts)
    L, R = pts - b * w[:, None] / 2, pts + b * w[:, None] / 2
    verts.append(np.stack([L, R], 1).reshape(-1, 3))
    flip = rng.random() < .5
    uu = np.array([u0, u0 + CW - 4])[::-1 if flip else 1]
    uv = np.stack([np.stack([np.full(segs + 1, uu[0]), v0 + t * (CH - 3)], 1), np.stack([np.full(segs + 1, uu[1]), v0 + t * (CH - 3)], 1)], 1).reshape(-1, 2) / S
    i = np.arange(segs) * 2
    tr = np.concatenate([np.stack([i, i + 1, i + 3], 1), np.stack([i, i + 3, i + 2], 1)])
    # shading as if on a round head of hair: outward, tipped a bit to the sides of the card
    out = norm(pts - C)
    nn = norm(mm * .45 + out * .55)
    nors.append(np.stack([norm(nn - b * .35), norm(nn + b * .35)], 1).reshape(-1, 3))
    tris.append(tr + base)
    uvs.append(uv[tr])
    lens.append(np.full(len(tr), 0))


def plant():
    inside = lambda lo, hi=9: (lambda p: (side_line(p) > lo) & (side_line(p) < hi))
    isTop = lambda p: p[:, 2] > TOP - .058
    full, loose, wisp = [0, 1, 2, 3, 7, 8, 9, 10], [4, 5, 11, 12], [6, 13]
    pick = lambda a: int(rng.choice(a))
    n = {}
    # sides and back: short, tight
    p = sample(250, lambda p: inside(.003)(p) & (p[:, 2] <= TOP - .045), .0084)
    n["short"] = len(p)
    for q in p:
        z = (TOP - q[2]) / .2
        long = np.interp(z, [.2, .45, .8, 1], [.036, .025, .020, .018]) * rng.uniform(.85, 1.2)
        card(q, long, rng.uniform(.015, .020), .05, .05, rng.normal(0, .1), pick(full), 3, rng.normal(0, .18))
    # top, lower layer
    p = sample(150, lambda p: inside(.002)(p) & isTop(p), .0100)
    n["under"] = len(p)
    for q in p:
        card(q, rng.uniform(.050, .068), rng.uniform(.020, .027), .10, .12, rng.normal(0, .12), pick(full), 5, rng.normal(0, .22))
    # top, upper layer: lifted, in different directions
    p = sample(95, lambda p: inside(.004)(p) & isTop(p), .0125)
    n["over"] = len(p)
    for q in p:
        card(q, rng.uniform(.055, .082), rng.uniform(.016, .024), rng.uniform(.16, .30), .22, rng.normal(0, .3), pick(full + loose), 6, rng.normal(.0, .32))
    # loose strands
    p = sample(52, lambda p: inside(.0)(p) & (p[:, 2] > TOP - .085), .014)
    n["loose"] = len(p)
    for q in p:
        card(q, rng.uniform(.045, .075), rng.uniform(.012, .018), rng.uniform(.22, .42), .15, rng.normal(0, .5), pick(loose + wisp), 5, rng.normal(0, .7))
    # the line at the forehead: fine, short, growing up and over so that no card shows an edge
    p = sample(120, lambda p: inside(-.004, .006)(p), .0042)
    n["line"] = len(p)
    for q in p:
        card(q, rng.uniform(.014, .030) * (1 if q[2] > TOP - .09 else .7), rng.uniform(.009, .013), .10, .02, rng.normal(0, .15), pick(wisp), 2, rng.normal(0, .5))
    print("cards", n)


def roots():
    """Hair that is only painted: short strokes on the skin under the cards, thinning out at the line."""
    D = load("bake_head")
    size = 1024 * 2
    uv = D["uv"] * size
    p, mask, _ = draw(uv, np.concatenate([D["v"][D["tri"]]], 2), (size, size), 4)
    d = side_line(p) * mask + (~mask) * -1
    d = np.where(p[..., 2] > .5, d, -1)
    fine = noise((size, size), 5, rng)
    grow = smooth(-.010, .012, d + .0030 * noise((size, size), 26, rng) + .0012 * fine)
    # strokes along the flow
    pic = np.zeros((size, size), np.float32)
    ys, xs = np.nonzero(d > -.009)
    k = rng.choice(len(ys), 60000)
    y0, x0 = ys[k], xs[k]
    P0 = p[y0, x0].astype(float)
    ok = rng.random(len(k)) < np.clip(grow[y0, x0] ** 1.5 * 1.1, .0, 1)
    _, nn = onto(P0)
    f = flow(P0, nn)
    # flow in the picture: by looking where the point a little further along lies
    gy, gx = np.gradient(p, axis=(0, 1))
    a, b = gx[y0, x0], gy[y0, x0]
    aa, bb, ab = (a * a).sum(1), (b * b).sum(1), (a * b).sum(1)
    fa, fb = (f * a).sum(1), (f * b).sum(1)
    det = np.maximum(aa * bb - ab * ab, 1e-16)
    du, dv = (fa * bb - fb * ab) / det, (fb * aa - fa * ab) / det
    ln = rng.uniform(.004, .010, len(k))
    for i in np.flatnonzero(ok):
        ex, ey = du[i] * ln[i], dv[i] * ln[i]
        if ex * ex + ey * ey > 60 ** 2:
            continue
        cv2.line(pic, (int(x0[i] * 16), int(y0[i] * 16)), (int((x0[i] + ex) * 16), int((y0[i] + ey) * 16)), 1.0, 1, cv2.LINE_AA, 4)
    pic = ndi.gaussian_filter(pic, .8).reshape(1024, 2, 1024, 2).mean((1, 3))
    g = grow.reshape(1024, 2, 1024, 2).mean((1, 3))
    deep = smooth(.002, .016, d).reshape(1024, 2, 1024, 2).mean((1, 3))
    save("roots", cover=np.clip(np.maximum(pic * .9 * smooth(0, .3, g), deep), 0, 1).astype(np.float32))
    cv2.imwrite(os.path.join(TMP, "hair_roots.png"), np.uint8(255 * np.clip(np.maximum(pic, deep * .88), 0, 1)))


if __name__ == "__main__":
    sheet()
    plant()
    roots()
    v, t, uv, n = np.concatenate(verts), np.concatenate(tris), np.concatenate(uvs), np.concatenate(nors)
    w = np.zeros((len(v), len(NAMES)), np.float32)
    w[:, ix("head")] = 1
    save("part_hair", v=v.astype(np.float32), n=n.astype(np.float32), tri=t.astype(np.int32), uv=uv.astype(np.float32), w=w, sheet=3, zone=np.zeros(len(t), int), v0=v)
    save("piece_hair", v=v.astype(np.float32), tri=t.astype(np.int32))
    print("hair", len(v), len(t))
