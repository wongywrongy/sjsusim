"""Stage 6, here, no Blender: paints and bakes the four sheets and the small repeating weave.

    python blender/people/next/bake.py [skin top legs small weave]
Reads high/part_*, bake_*, lod_*, ao, roots, pic_hair. Writes high/sheet<k>_color.png, sheet<k>_nra.png, weave<k>.png.
Color: rgb as seen, alpha = how much the outfit's color goes in (cloth), how much light comes through (skin), cover (hair, lashes).
NRA: slope x, slope y (against the frame the shader finds from its own derivatives), roughness, open sky.
"""
import sys

import cv2

from thin import *

SS = 2
Z = S * SS
rng = np.random.default_rng(3)
ss = smooth


def mixc(a, b, k):
    k = np.asarray(k)
    k = k[..., None] if k.ndim == a.ndim - 1 else k
    return a * (1 - k) + np.asarray(b, np.float32) * k


class Sheet:
    def __init__(s, k):
        s.k = k
        s.color = np.full((Z, Z, 3), .5, np.float32)
        s.a = np.zeros((Z, Z), np.float32)
        s.h = np.zeros((Z, Z), np.float32)          # relief in meters
        s.px = np.full((Z, Z), 1000., np.float32)     # fine pixels per meter
        s.hn = np.zeros((Z, Z, 3), np.float32)
        s.n = np.zeros((Z, Z, 3), np.float32)
        s.ids = np.full((Z, Z), -1, np.int32)
        s.e = []
        s.rough = np.full((Z, Z), .8, np.float32)
        s.ao = np.ones((Z, Z), np.float32)
        s.mask = np.zeros((Z, Z), bool)
        s.free = np.ones((Z, Z), bool)                # written without geometry
        s.count = 0

    def fine(s, v, n, tri, uv, extra, scale):
        """The fine mesh: its normals, and `extra` (per vertex values) as pictures."""
        s.last = (tri, uv)
        val = np.concatenate([n[tri], extra[tri]], 2).astype(np.float32)
        out, m, ids = draw(uv * Z, val, (Z, Z), 0)
        s.hn[m] = out[m][:, :3]
        if scale is None:           # stretched flat picture: each triangle has its own size
            a2 = np.abs(signed((uv * Z).reshape(-1, 2), np.arange(len(uv) * 3).reshape(-1, 3)))
            a3 = np.linalg.norm(np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]]), axis=1) / 2
            s.px[m] = np.clip(np.sqrt(a2 / np.maximum(a3, 1e-14)), 800, 9000)[ids[m]]
            print("pixels per mm", (np.percentile(s.px[m], [5, 50, 95]) / SS / 1000).round(2))
        else:
            s.px[m] = scale * SS
        s.mask |= m
        return out[..., 3:], m, ids

    def coarse(s, name, only=None):
        """The game mesh of the same piece: its smooth normals and per triangle the edges in space and in the picture."""
        d = load("lod_" + name)
        t = d["tri0"]
        uv = d["uv"][t].astype(float)
        if only is not None:
            k = only(d, t)
            t, uv = t[k], uv[k]
        out, m, ids = draw(uv * Z, d["n"][t].astype(np.float32), (Z, Z), 5)
        dist, (iy, ix_) = ndi.distance_transform_edt(ids < 0, return_indices=True)
        near_ = (dist <= 6) & (s.ids < 0)
        s.n[near_] = out[near_]
        s.ids[near_] = ids[iy, ix_][near_] + s.count
        p = d["v"][t].astype(float)
        s.e.append(np.concatenate([p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]], 1))
        s.count += len(t)

    def finish(s, cavity=0., bleed=.2):
        e = np.concatenate(s.e)
        ok = s.mask & (s.ids >= 0)
        q = e[s.ids[ok]]
        N = norm(s.n[ok].astype(float))
        e1, e2, d1, d2 = q[:, :3], q[:, 3:6], q[:, 6:8], q[:, 8:10]
        det = (np.cross(e1, e2) * N).sum(1)
        sg = np.sign(np.where(det == 0, 1, det))[:, None]
        c2, c1 = np.cross(e2, N) * sg, np.cross(N, e1) * sg
        T = c2 * d1[:, :1] + c1 * d2[:, :1]
        B = c2 * d1[:, 1:] + c1 * d2[:, 1:]
        k = 1 / np.sqrt(np.maximum(np.maximum((T * T).sum(1), (B * B).sum(1)), 1e-30))[:, None]
        T, B = T * k, B * k
        H = norm(s.hn[ok].astype(float))
        # T, B lie in the plane of N: solve the 2 by 2
        ht, hb = (H * T).sum(1), (H * B).sum(1)
        tt, bb, tb = (T * T).sum(1), (B * B).sum(1), (T * B).sum(1)
        D = np.maximum(tt * bb - tb * tb, 1e-6)
        x, y, z = (ht * bb - hb * tb) / D, (hb * tt - ht * tb) / D, np.maximum((H * N).sum(1), .12)
        sx, sy = np.zeros((Z, Z), np.float32), np.zeros((Z, Z), np.float32)
        sx[ok], sy[ok] = np.clip(x / z, -4, 4), np.clip(y / z, -4, 4)
        if s.k == 0:        # skin has no cliffs: thin triangles in the stretched map leave wild lines
            for a in (sx, sy):
                calm = ndi.median_filter(a, 9)
                a[:] = np.where(np.abs(a - calm) > .35, calm, np.clip(a, -1.5, 1.5))
        fill = ndi.distance_transform_edt(~ok, return_distances=False, return_indices=True)
        put = s.mask | (ndi.distance_transform_edt(~s.mask) < 9)
        for a in (sx, sy, s.h, s.a, s.rough, s.ao, s.color):
            a[:] = np.where((put & ~s.mask).reshape(Z, Z, *[1] * (a.ndim - 2)), a[fill[0], fill[1]], a)
        if cavity:
            g = lambda a, r: ndi.gaussian_filter(a, r)
            cur = g(np.gradient(g(sx, 2), axis=1) + np.gradient(g(sy, 2), axis=0), 1.5) * s.mask
            s.curve = cur / max(1e-6, np.percentile(np.abs(cur[s.mask]), 95))
            s.color *= (1 + cavity * np.clip(s.curve, -1.5, 1.5))[..., None]
        s.color *= (1 - bleed * (1 - np.clip(s.ao, 0, 1)))[..., None]
        gy, gx = np.gradient(s.h)
        lx, ly = gx * s.px, gy * s.px
        if s.k == 0:
            lx, ly = np.clip(lx, -.45, .45), np.clip(ly, -.45, .45)
        nx, ny = sx - lx, sy - ly
        n = norm(np.stack([nx, ny, np.ones_like(nx)], -1))
        half = lambda a: a.reshape(S, SS, S, SS, -1).mean((1, 3))
        n = half(n)
        ln = np.linalg.norm(n, axis=-1)
        n = n / ln[..., None]
        rough = np.sqrt(np.clip(half(s.rough)[..., 0] ** 2 + np.minimum((1 - ln) * .6, .12), .02, 1))
        a = half(s.a)[..., 0]
        c = half(np.clip(s.color, 0, 1))
        color = np.concatenate([c, a[..., None]], 2)
        nra = np.stack([n[..., 0] * .5 + .5, n[..., 1] * .5 + .5, rough, half(s.ao)[..., 0]], -1)
        return color, nra

    def write(s, color, nra):
        for q, a in (("color", color), ("nra", nra)):
            a = np.uint8(np.clip(a, 0, 1) * 255 + .5)
            cv2.imwrite(os.path.join(HIGH, f"sheet{s.k}_{q}.png"), a[..., [2, 1, 0, 3]])
        cv2.imwrite(os.path.join(TMP, f"sheet{s.k}.png"), np.uint8(np.clip(np.concatenate([color[..., [2, 1, 0]], nra[..., [2, 1, 0]]], 1), 0, 1) * 255)[::1, ::1])
        print("sheet", s.k, "written")


def border(m):
    """Distance to the edge of a pattern piece in fine pixels, where along the edge, and which edge pixel."""
    d, idx = ndi.distance_transform_edt(m, return_indices=True)
    cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    al = np.zeros(m.shape, np.float32)
    hit = np.zeros(m.shape, bool)
    for c in cs:
        c = c[:, 0]
        l = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
        al[c[:, 1], c[:, 0]] = l
        hit[c[:, 1], c[:, 0]] = True
    j = ndi.distance_transform_edt(~hit, return_distances=False, return_indices=True)
    e = j[:, idx[0], idx[1]]
    return d, al[e[0], e[1]], e


def dash(d, along, at, long=3.4, gap=1.3, wide=1.2):
    """A row of stitches `at` mm from an edge; everything in mm."""
    p = np.mod(along, long + gap)
    return ss(wide * .5 + .45, wide * .5 - .25, np.abs(d - at)) * ss(0, .5, p) * ss(long + .4, long - .1, p)


bump = lambda d, at, wide: np.exp(-((d - at) / wide) ** 2)


# ------------------------------------------------------------------ hoodie
def noise3(p, cell, seed, octaves=1):
    """The same in space: p in meters, any place."""
    out = np.zeros(p.shape[:-1], np.float32)
    amp = 1.0
    r = np.random.default_rng(seed)
    for _ in range(octaves):
        g = r.standard_normal((64, 64, 64)).astype(np.float32)
        out += amp * ndi.map_coordinates(g, [np.mod(p[..., i] / cell, 64) for i in range(3)], order=1, mode="grid-wrap")
        amp *= .5
        cell /= 2
    return out * 1.5


def cloth_noise(p, cell, seed, oct_=3):
    return noise((Z, Z), cell, np.random.default_rng(seed), oct_)


def seg_dist(p, poly):
    """Distance of (..., 2) to the sides of a polygon, and whether inside."""
    poly = np.array(poly, float)
    best = np.full(p.shape[:-1], 9., np.float32)
    al = np.zeros(p.shape[:-1], np.float32)
    inside = np.zeros(p.shape[:-1], bool)
    run = 0
    which = np.zeros(p.shape[:-1], np.int8)
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        ab = b - a
        t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
        d = np.linalg.norm(p - a - t[..., None] * ab, axis=-1)
        m = d < best
        best[m], al[m], which[m] = d[m], (run + t * np.linalg.norm(ab))[m], i
        run += np.linalg.norm(ab)
        inside ^= ((a[1] > p[..., 1]) != (b[1] > p[..., 1])) & (p[..., 0] < (b[0] - a[0]) * (p[..., 1] - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
    return best, al, inside, which


def top():
    s = Sheet(1)
    d, ao = load("part_hoodie"), load("ao")
    sc = float(d["scale"])
    ext = np.concatenate([d["v0"], ao["hoodie"][:, None]], 1)
    f, m, ids = s.fine(d["v"], d["n"], d["tri"], d["uv"], ext, sc)
    zone = np.where(m, d["zone"][ids], -1)
    p = f[..., :3]
    s.ao[m] = f[..., 3][m]
    mm = 1000 / (sc * SS)                       # mm per fine pixel
    s.color[:] = (.93, .925, .91)
    s.a[:] = 1
    s.rough[:] = .86
    # fleece: soft clouds, some fuzz
    s.color *= (1 + .020 * cloth_noise(0, 60, 1) + .020 * cloth_noise(0, 7, 2, 2) + .018 * cloth_noise(0, 1.6, 3, 1))[..., None]
    s.h += .00016 * cloth_noise(0, 5, 4, 2) + .00018 * cloth_noise(0, 40, 5, 2)
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    axis = np.interp(z, [.90, .916, 1.165, 1.417, 1.5], [.294, .294, .259, .192, .16])
    yy, xx = np.mgrid[0:Z, 0:Z].astype(np.float32)
    lower = np.array([.294 - .259, -.104 + .022, .916 - 1.165])
    along_arm = ((np.abs(x) - .259) * lower[0] + (y + .022) * lower[1] + (z - 1.165) * lower[2]) / (lower @ lower)
    for q in range(6):
        zm = zone == q
        dist, al, e = border(zm)
        dm, am = dist * mm, al * mm
        ez, ex = z[e[0], e[1]], np.abs(x[e[0], e[1]])
        eax = axis[e[0], e[1]]
        body_ = q < 2
        if body_:
            hem_edge = ez < .872
            seam = ~hem_edge
        else:
            # only the under side of a sleeve and the armhole are sewn
            seam = ((ex < eax + .004) & (ez < 1.36)) | (np.abs(ex - .178 + (ez - 1.40) * .42) < .010)
            hem_edge = along_arm[e[0], e[1]] > .985
            seam &= ~hem_edge
        k = seam & zm
        s.h[k] += (-.0010 * bump(dm, 0, 1.3) + .0007 * ss(8.5, 6.5, dm))[k]
        st = np.maximum(dash(dm, am, 2.2), dash(dm, am, 6.4)) * k
        s.h -= .0006 * st
        s.color *= (1 - .16 * st - .22 * bump(dm, 0, 1.0) * k)[..., None]
        s.ao *= 1 - .35 * bump(dm, 0, 1.6) * k
        # ribbed bands
        if body_:
            band = (z - .865) / .055
            phase = xx
        else:
            band = (1 - along_arm) / .17
            gy, gx = [np.gradient(ndi.gaussian_filter(np.where(zm, along_arm, 0), 3), axis=i) for i in (0, 1)]
            c = zm & (dist > 12) & (band < 1.2)
            g = np.array([gx[c].mean(), gy[c].mean()])
            g /= np.linalg.norm(g)
            phase = xx * -g[1] + yy * g[0]
        inb = ss(1.03, .97, band) * zm
        rib = np.cos(phase * mm / 4.6 * 2 * np.pi)
        s.h += (.0011 * rib * inb - .0016 * bump(band, 1.0, .05) * zm).astype(np.float32)
        s.color *= (1 - (.10 * (rib < -.2) + .02) * inb - .22 * bump(band, 1.0, .035) * zm)[..., None]
        s.ao *= 1 - .25 * (rib * -.5 + .5) * inb
        s.rough += .03 * inb
        st = np.maximum(dash(np.abs(band - 1.09) * 55, am, 0), 0) * zm
        s.h -= .0005 * st
        s.color *= (1 - .14 * st)[..., None]
    # one big pocket across the belly
    b, al, inside, side = seg_dist(p[..., [0, 2]], [(-.142, .922), (.142, .922), (.142, .985), (.088, 1.112), (-.088, 1.112), (-.142, .985)])
    fr = zone == 0
    bm, am = b * 1000, al * 1000
    opening = np.isin(side, [2, 4])
    inn = inside & fr
    s.h += fr * (.0022 * np.where(inside, ss(0, 2.0, bm), 0))
    st = np.maximum(dash(bm, am, 3), dash(bm, am, np.where(opening, 16, 9))) * inn
    s.h -= .0006 * st
    s.color *= (1 - .16 * st)[..., None]
    line = bump(np.where(inside, -bm, bm), 0, 1.6) * fr
    deep = ss(9, 0, np.where(inside, 99, bm)) * opening * fr
    s.color *= (1 - .25 * line - .30 * deep)[..., None]
    s.ao *= 1 - .35 * line - .5 * deep
    s.h += .0010 * np.where(opening, bump(bm, 8, 5), 0) * inn
    # ---- hood
    h = load("part_hood")
    f, m2, _ = s.fine(h["v"], h["n"], h["tri"], h["uv"], np.concatenate([h["v0"], h["v"], ao["hood"][:, None]], 1), float(h["scale"]))
    ang, sec = np.where(m2, f[..., 0], 9), np.where(m2, f[..., 1], 9)
    s.ao[m2] = np.clip(f[..., 6][m2] * 1.12, 0, 1)
    # hem of the opening: two rows; the seam over the crown lies in the middle at the back
    lo, hi = 0.54, 0.63
    along = (ang + np.pi) * .13 * 1000
    st = np.maximum(dash((sec - lo) * 300, along, 0), 0) * m2
    st = np.maximum(st, dash((sec - .72) * 300, along, 0) * m2)
    s.h += m2 * (.0012 * ss(lo - .035, lo - .02, sec) * ss(.755, .74, sec)) - .0006 * st
    s.color *= (1 - .16 * st)[..., None]
    for c0 in (.16, .55):
        back = (np.pi - np.abs(ang) - 0) * .09 * 1000 if c0 == .16 else None
        if back is None:
            continue
        s.h += m2 * (-.0011 * bump(back, 0, 1.4) + .0005 * ss(9, 6, back))
        st = np.maximum(dash(back, sec * 300, 3), dash(back, sec * 300, 7)) * m2
        s.h -= .0005 * st
        s.color *= (1 - .15 * st - .2 * bump(back, 0, 1.2) * m2)[..., None]
    # where the two edges cross under the chin
    cross = np.abs(ang) * .085 * 1000
    s.h += m2 * (.0016 * ss(-1.5, 1.5, ang * 85) * ss(26, 4, cross))
    s.color *= (1 - .35 * bump(ang * 85, 0, 1.3) * m2)[..., None]
    s.ao *= 1 - .4 * bump(ang * 85, 0, 2) * m2
    # ---- cord: braid, dark tip
    x0, y0, w, hh = [c * SS for c in CORD]
    u, vv = (xx - x0) / w, (yy - y0) / hh
    cm = (u >= 0) & (u < 1) & (vv >= 0) & (vv < 1)
    br = np.sin((u * 62 + vv * 3) * 2 * np.pi) * np.sin((u * 62 - vv * 3) * 2 * np.pi)
    tip = u > .93
    s.color[cm] = np.where(tip[..., None], (.10, .10, .10), (.80, .79, .76) * (1 + .12 * br[..., None]))[cm]
    s.a[cm] = np.where(tip, 0, .75)[cm]
    s.rough[cm] = np.where(tip, .35, .8)[cm]
    s.ao[cm] = .9
    s.coarse("hoodie", lambda d_, t: ~((d_["uv"][t][..., 0].min(1) >= CORD[0] / S) & (d_["uv"][t][..., 1].min(1) >= CORD[1] / S)))
    s.coarse("hood")
    color, nra = s.finish(cavity=.055, bleed=.30)
    cx, cy = slice(CORD[1], CORD[1] + CORD[3]), slice(CORD[0], CORD[0] + CORD[2])
    n = np.clip(np.gradient(br[::SS, ::SS], axis=1), -.5, .5)
    nra[cx, cy, 0] = .5 + .25 * n[cx, cy]
    nra[cx, cy, 1] = .5
    s.write(color, nra)


# ------------------------------------------------------------------ jeans
def legs():
    s = Sheet(2)
    d, ao = load("part_jeans"), load("ao")
    sc = float(d["scale"])
    f, m, ids = s.fine(d["v"], d["n"], d["tri"], d["uv"], np.concatenate([d["v0"], ao["jeans"][:, None], d["v"]], 1), sc)
    zone = np.where(m, d["zone"][ids], -1)
    p = f[..., :3]
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    s.ao[m] = f[..., 3][m]
    mm = 1000 / (sc * SS)
    yy, xx = np.mgrid[0:Z, 0:Z].astype(np.float32)
    # denim: threads up and down with slubs, uneven dye; `fade` = how much white weft and washed blue shows
    slub = ndi.gaussian_filter(rng.standard_normal((Z, Z)).astype(np.float32), (14, .7))
    slub /= slub.std()
    cloud = cloth_noise(0, 90, 11, 3)
    fade = .30 + .030 * slub + .035 * cloud + .025 * cloth_noise(0, 3, 12, 2)
    ax = np.abs(x)
    leg = np.interp(z, [.1, .45, .8], [.114, .105, .090])       # middle of the leg
    front = np.isin(zone, [0, 1])
    c = np.exp(-((ax - leg) / .052) ** 2)
    knee = np.exp(-((z - .475) / .085) ** 2)
    fade += np.where(front, .17 * c * ss(.88, .74, z) * ss(.50, .66, z) + .13 * c * knee, .14 * c * np.exp(-((z - .84) / .08) ** 2) + .07 * c * knee)
    fade += .10 * ss(.16, .10, z) * (.6 + .4 * cloth_noise(0, 12, 13))
    thread = np.zeros((Z, Z), np.float32)
    relief = np.zeros((Z, Z), np.float32)
    worn = np.zeros((Z, Z), np.float32)
    puck = cloth_noise(0, 16, 14, 1)
    for q in range(4):
        zm = zone == q
        dist, al, e = border(zm)
        dm, am = dist * mm, al * mm
        ez, ex = z[e[0], e[1]], np.abs(x[e[0], e[1]])
        hem_e, top_e = ez < .106, ez > .972
        mid = (ex < .012) & (ez > .70)                      # rise, front and back
        inner = ~hem_e & ~top_e & ~mid & (ex < np.interp(ez, [.1, .45, .8], [.114, .105, .090]))
        outer = ~hem_e & ~top_e & ~mid & ~inner
        for k, two, tan_ in ((outer & zm, z > .80, z > .80), (inner & zm, np.ones_like(zm), np.ones_like(zm)), (mid & zm, np.ones_like(zm), np.ones_like(zm))):
            back_side = q > 1
            relief += k * (-.0012 * bump(dm, 0, 1.2) + (.0009 * ss(11, 9, dm) if back_side or two is not None else 0))
            relief += k * .0010 * puck * ss(14, 2, dm)
            st = np.maximum(dash(dm, am, 2.4), dash(dm, am, 8.6)) * (k & tan_ & back_side)
            thread = np.maximum(thread, st)
            worn += k * (.13 * bump(dm, 9.8, 1.5) * (.6 + .4 * puck) + .10 * bump(dm, 2.0, 2.5) - .22 * bump(dm, 0, 1.2))
        # hem: turned twice, one row
        hh = (z - .100) * 1000 * 1.0
        k = zm
        thread = np.maximum(thread, dash(hh, am, 14, 3.6, 1.2) * k)
        relief += k * (.0016 * ss(17, 15, hh) + .0011 * puck * ss(20, 6, hh))
        worn += k * (.35 * bump(hh, 1.0, 2.0) + .25 * bump(hh, 16.5, 1.6) * (.6 + .5 * puck) - .2 * bump(hh, 14, 1.5))
        # waistband
        top_z = np.where(q > 1, .955, .943)
        w = (z - top_z) * 1000
        relief += k * (.0018 * ss(-1, 1.5, w))
        thread = np.maximum(thread, dash(w, xx * mm, 3) * k)
        worn += k * (-.2 * bump(w, -.5, 1.5) + .25 * bump(w, 2, 1.5))
    # back pockets, and the curved front ones
    for sx in (1, -1):
        c0 = .085 * sx
        q = np.stack([(x - c0), z], -1)
        b, al, ins, _ = seg_dist(q, [(-.062, .912), (.062, .918), (.060, .815), (0, .785), (-.058, .812)])
        k = (zone >= 2) & (np.sign(x) == sx)
        bm, am = b * 1000, al * 1000
        relief += k * np.where(ins, .0018 * ss(0, 1.5, bm), 0)
        thread = np.maximum(thread, np.maximum(dash(bm, am, 2.4), dash(bm, am, 8.0)) * (k & ins))
        worn += k * (np.where(ins, .32 * bump(bm, 1, 1.8), 0) - np.where(ins, 0, .35 * bump(bm, 0, 1.6)))
        r = np.hypot((ax - .165) / .080, (z - .955) / .085)
        k = (zone < 2) & (np.sign(x) == sx)
        bm = (r - 1) * 80
        relief += k * .0014 * ss(0, 1.5, bm)
        thread = np.maximum(thread, np.maximum(dash(bm, np.arctan2(z - .955, ax - .165) * 80, 2.5), dash(bm, np.arctan2(z - .955, ax - .165) * 80, 8.0)) * k)
        worn += k * (.28 * bump(bm, 1, 1.8) - .35 * bump(bm, -1, 1.4))
    s.h += relief + .00007 * slub
    fade = np.clip(fade + worn, .02, .95)
    dark, light_ = np.array([.62, .64, .68]), np.array([1.0, 1.0, .99])
    # rgb times tint: dark parts multiply down, washed parts come toward pale blue on their own
    s.color[:] = mixc(np.broadcast_to(dark, (Z, Z, 3)).astype(np.float32), light_, fade)
    s.a[:] = 1 - .62 * ss(.22, .95, fade) * .9
    s.color[:] = np.where((fade > 0)[..., None], s.color, s.color) * mixc(np.ones((Z, Z, 3), np.float32), (.72, .80, .93), ss(.25, .9, fade) * .55)
    th = np.array([.60, .40, .20]) * (1 + .1 * puck[..., None])
    k = np.clip(thread * .95, 0, 1)
    s.color[:] = mixc(s.color, th, k)
    s.a *= 1 - k
    s.h += .0005 * thread
    s.rough[:] = .82 - .06 * fade
    s.ao *= 1 - .3 * np.clip(-worn, 0, 1)
    # street dust at the hem
    dust = ss(.17, .10, z) * (.12 + .10 * cloth_noise(0, 20, 15))
    s.color[:] = mixc(s.color, (.42, .38, .33), np.clip(dust, 0, .4))
    s.coarse("jeans")
    color, nra = s.finish(cavity=.13, bleed=.30)
    # everything outside the patterns: the inside of the cloth is never far
    s.write(color, nra)


# ------------------------------------------------------------------ shoes, bag, hair
def patch(rect, inner):
    """Pixel slice of a patch and its own 0..1 coordinates."""
    x0, y0, w, h = rect
    a, b, c, d = inner
    X0, X1, Y0, Y1 = [int(round(v * SS)) for v in (x0 + a * w, x0 + c * w, y0 + b * h, y0 + d * h)]
    sl = (slice(Y0, Y1), slice(X0, X1))
    v, u = np.mgrid[0:Y1 - Y0, 0:X1 - X0].astype(np.float32)
    return sl, (u + .5) / (X1 - X0), (v + .5) / (Y1 - Y0)


def edge(mask, sy, sx):
    """Signed distance in mm to the edge of a region, inside over 0."""
    return ndi.distance_transform_edt(mask, sampling=(sy, sx)) - ndi.distance_transform_edt(~mask, sampling=(sy, sx))


def small():
    s = Sheet(3)
    ao = load("ao")
    d = load("part_shoes")
    f1 = int(d["first"])
    f, m, _ = s.fine(d["v"], d["n"], d["tri"][:f1], d["uv"][:f1], np.concatenate([d["v0"], ao["shoes"][:, None]], 1), 1400.)
    s.ao[m] = np.clip(f[..., 3][m] * 1.15 + .05, 0, 1)
    white, suede, rubber = np.array([.80, .79, .76]), np.array([.47, .47, .47]), np.array([.83, .81, .76])
    grime = lambda sl, seed: cloth_noise(0, 30, seed, 4)[sl]
    # upper: around from the heel over the outside, the toes in the middle
    sl, u, v = patch(SHOES, shoe.UPPER)
    ux, uy = 700 / u.shape[1], 72 / u.shape[0]
    t = np.abs(u - .5)
    col = np.broadcast_to(white, (*u.shape, 3)).astype(np.float32).copy()
    h = np.zeros(u.shape, np.float32)
    rough = np.full(u.shape, .46, np.float32)
    guard = v > .50 + .42 * ss(.03, .17, t) - .10 * ss(.0, .05, .05 - t)
    counter = (t > .405 - .035 * np.sin(v * 3)) & (v > .16)
    stay = (v < .24 + .08 * ss(.16, .30, t)) & (t > .055) & (t < .30)
    collar = (v < .11) & (t > .29)
    for k, (reg, c, r_, lift) in enumerate(((guard, suede, .92, .0011), (counter, suede, .92, .0011), (stay, white * 1.02, .45, .0012), (collar, suede * .8, .9, .0008))):
        dm = edge(reg, uy, ux)
        k_ = ss(-.4, .4, dm)
        nap = 1 + (.05 * cloth_noise(0, 5, 30 + k, 3)[sl] if r_ > .8 else .012 * cloth_noise(0, 9, 30 + k, 3)[sl])
        col = mixc(col, c, k_)
        col *= (1 + (nap - 1) * k_)[..., None]
        rough = rough * (1 - k_) + r_ * k_
        h += lift * k_
        al = u * 700
        st = np.maximum(dash(dm, al, 2.0, 2.6, 1.1, 1.0), dash(dm, al, 4.4, 2.6, 1.1, 1.0) if k in (0, 2) else 0)
        col *= (1 - .22 * st - .42 * bump(dm, -.4, .7))[..., None]
        h -= .0004 * st
        s.ao[sl] *= 1 - .3 * bump(dm, -.5, .9)
    # small holes over the toes, eyelets
    for a in np.linspace(-.034, .034, 7):
        for b in np.linspace(.10, .28, 5):
            q = np.hypot((u - .5 - a * (1 - .25 * (b - .2))) * 700, (v - b) * 72)
            col *= (1 - .65 * ss(1.1, .6, q))[..., None]
            h -= .0006 * ss(1.2, .5, q)
    for a in np.linspace(.115, .262, 5):
        for sg in (1, -1):
            q = np.hypot((u - .5 - sg * a) * 700, (v - .125) * 72)
            col = mixc(col, (.16, .16, .16), ss(2.6, 2.1, q))
            h += .0006 * bump(q, 3, .8)
    # creases where the toes bend, dirt low down
    cr = np.zeros(u.shape, np.float32)
    for a in (.135, .152, .172):
        cr += bump((t - a - .012 * np.sin(v * 5 + a * 90)) * 700, 0, 2.0) * ss(.15, .4, v) * ss(.95, .6, v)
    h -= .0009 * cr
    col *= (1 - .10 * cr)[..., None]
    g = np.clip(.5 + .5 * grime(sl, 41), 0, 1)
    col = mixc(col, (.34, .30, .25), np.clip(.30 * ss(.72, 1.0, v) * g + .10 * ss(.3, .9, g) * ss(.2, .9, v), 0, .6))
    s.color[sl], s.h[sl], s.rough[sl] = col, h, rough
    # rubber sole
    sl, u, v = patch(SHOES, shoe.WALL)
    wy = 34 / u.shape[0]
    col = np.broadcast_to(rubber, (*u.shape, 3)).astype(np.float32).copy()
    vm = v * 34
    h = -.0007 * bump(vm, 9, .8) + .0004 * np.cos(u * 740 / 2.2 * 2 * np.pi) * ss(.13, .10, np.abs(u - .5)) * ss(12, 13, vm) * ss(24, 23, vm)
    st = dash(vm, u * 740, 5.5, 4, 1.5, 1.2)
    col *= (1 - .3 * st - .3 * bump(vm, 9, .8))[..., None]
    g = np.clip(.5 + .5 * grime(sl, 42), 0, 1)
    col = mixc(col, (.30, .27, .23), np.clip(.34 * ss(.45, .98, v) * (.6 + .4 * g) + .08 * g, 0, .6))
    s.color[sl], s.h[sl], s.rough[sl] = col, h, .62
    for rect, c, r_, seed in ((shoe.TONGUE, white * .93, .7, 43), (shoe.LINING, np.array([.36, .36, .37]), .95, 44), (shoe.BOTTOM, np.array([.35, .32, .28]), .85, 45), ((.32, .84, .66, 1), np.array([.80, .80, .78]), .9, 47)):
        sl, u, v = patch(SHOES, rect)
        s.color[sl] = c * (1 + .05 * grime(sl, seed))[..., None]
        s.rough[sl] = r_
        if rect is shoe.TONGUE:
            q = np.minimum(np.minimum(v, 1 - v) * 50, (1 - u) * 70)
            st = dash(q, np.where(np.minimum(v, 1 - v) * 50 < (1 - u) * 70, u * 70, v * 50), 3, 2.6, 1.1, 1)
            s.color[sl] *= (1 - .25 * st)[..., None]
            s.h[sl] = .003 * ss(0, 8, q)
        if rect[0] == .32 and rect[2] == .66:            # sock rib
            s.h[sl] = .0008 * np.cos(u * 110 * 2 * np.pi)
            s.color[sl] *= (.93 + .07 * np.cos(u * 110 * 2 * np.pi))[..., None]
    # lining gets its own color back over the sock patch where they touch
    sl, u, v = patch(SHOES, shoe.LACE)
    b = np.sin((u * 40 + v * 4) * 2 * np.pi) * np.sin((u * 40 - v * 4) * 2 * np.pi)
    s.color[sl] = np.array([.86, .855, .83]) * (1 + .10 * b)[..., None]
    s.h[sl], s.rough[sl] = .0003 * b, .85
    # ---- bag
    d = load("part_bag")
    uvb = d["uv"]
    f, m, _ = s.fine(d["v"], d["n"], d["tri"], uvb, np.concatenate([d["v0"], ao["bag"][:, None]], 1), 700.)
    s.ao[m] = np.clip(f[..., 3][m] * .8 + .24, 0, 1)
    R = dict(SIDE=(0, 0, 1, .115), FRONT=(0, .125, .36, .62), REAR=(.37, .125, .73, .62), PSIDE=(0, .635, .70, .685), PFRONT=(0, .695, .34, .985), STRAP=(.75, .125, .87, .98), WEB=(.89, .125, .93, .98), HANDLE=(.95, .125, .99, .40), BUCKLE=(.95, .45, .99, .52))
    real = dict(SIDE=(1080, 135), FRONT=(300, 420), REAR=(300, 420), PSIDE=(700, 36), PFRONT=(244, 205), STRAP=(75, 390), WEB=(26, 330), HANDLE=(26, 110), BUCKLE=(40, 34))
    for name, rect in R.items():
        sl, u, v = patch(BAG, rect)
        W_, H_ = real[name]
        um, vm = u * W_, v * H_
        col = np.full((*u.shape, 3), .95, np.float32) * (1 + .035 * cloth_noise(0, 20, 60, 3)[sl] + .03 * cloth_noise(0, 2, 61, 1)[sl])[..., None]
        a = np.ones(u.shape, np.float32)
        h = np.zeros(u.shape, np.float32)
        r_ = np.full(u.shape, .72, np.float32)
        if name in ("SIDE", "PSIDE"):
            at_, half_ = (H_ * .52, 13.) if name == "SIDE" else (H_ * .45, 10.)
            on = ss(.13, .16, u) * ss(.87, .84, u)
            q = np.abs(vm - at_)
            tape = ss(half_ + .5, half_ - .5, q) * on
            col = mixc(col, (.55, .55, .55), tape)
            h -= .0012 * tape
            st = dash(q, um, half_ + 2.5, 3.2, 1.2, 1.0) * on
            col *= (1 - .3 * st - .35 * bump(q, half_, 1) * on)[..., None]
            h -= .0004 * st
            teeth = ss(3.2, 2.6, q) * on
            tt = (np.mod(um, 2.8) < 1.7)
            col = mixc(col, (.13, .13, .135), teeth)
            col *= (1 - .5 * teeth * ~tt)[..., None]
            a *= 1 - teeth
            h += teeth * (.0014 * tt + .0004)
            r_ = r_ * (1 - teeth) + .4 * teeth
            # puller
            for c0 in ((.60, .64) if name == "SIDE" else (.30,)):
                pu = (np.abs(um - c0 * W_) < 6) & (q < 5)
                tag = (np.abs(um - c0 * W_ - 16) < 13) & (np.abs(vm - at_ - 3) < 2.6)
                col[pu | tag] = (.22, .22, .225) if name == "SIDE" else (.22, .22, .225)
                a[pu | tag] = 0
                r_[pu] = .35
                h[pu | tag] += .003
            pipe = np.minimum(vm, H_ - vm)
        elif name in ("FRONT", "REAR", "PFRONT"):
            pipe = None
        else:
            q = np.minimum(um, W_ - um)
            if name == "STRAP":
                h += .0016 * ss(0, 9, q)
                bind = ss(7.5, 7, q)
                col *= (1 - .22 * bind)[..., None]
                h += .0008 * bind
                st = np.maximum(dash(q, vm, 5.5, 3.2, 1.2, 1), dash(np.abs(um - W_ / 2), vm, 11, 3.2, 1.2, 1))
                web = ss(13.5, 13, np.abs(um - W_ / 2))
                h += .0012 * web + .0003 * web * np.cos(vm / 2.0 * 2 * np.pi)
                col *= (1 - .10 * web - .35 * st - .3 * bump(np.abs(um - W_ / 2), 13.5, .8))[..., None]
            elif name in ("WEB", "HANDLE"):
                h += .0005 * np.cos(um / 3.0 * 2 * np.pi) + .0003 * np.cos(vm / 1.8 * 2 * np.pi)
                col *= (.86 + .06 * np.cos(um / 3.0 * 2 * np.pi))[..., None]
            else:
                col[:] = (.045, .045, .048)
                a[:] = 0
                r_[:] = .38
                h += .0015 * ss(0, 3, np.minimum(q, np.minimum(vm, H_ - vm))) - .001 * (np.abs(vm - H_ / 2) < 2)
            pipe = None
        if pipe is not None:
            h += .0022 * np.sqrt(np.clip(1 - ((pipe - 2.5) / 2.5) ** 2, 0, 1))
            col *= (1 - .3 * bump(pipe, 5.4, .9))[..., None]
        s.color[sl], s.a[sl], s.h[sl], s.rough[sl] = col, a, h, r_
    s.mask |= m
    # panels of the bag have a round top: seam along the real edge
    xx = np.mgrid[0:Z, 0:Z][1]
    for name in ("FRONT", "PFRONT"):
        x0, y0, w, h_ = BAG
        a_, b_, c_, d_ = R[name]
        box = np.zeros((Z, Z), bool)
        box[int((y0 + b_ * h_) * SS):int((y0 + d_ * h_) * SS), int((x0 + a_ * w) * SS):int((x0 + c_ * w) * SS)] = True
        sy, sx = real[name][1] / ((d_ - b_) * h_ * SS), real[name][0] / ((c_ - a_) * w * SS)
        dm = ndi.distance_transform_edt(np.pad(m & box, 1), sampling=(sy, sx))[1:-1, 1:-1]
        k = m & box
        s.h += k * (.0022 * np.sqrt(np.clip(1 - ((dm - 2.5) / 2.5) ** 2, 0, 1)))
        s.color *= (1 - .3 * bump(dm, 5.6, 1) * k)[..., None]
        if name == "FRONT":
            # a small plain loop patch where others have a brand
            u, v = (xx / SS - x0 - a_ * w) / ((c_ - a_) * w), None
    # the filled bag was made of rays that meet in the middle: no star there
    for name, r1 in (("FRONT", 26), ("REAR", 26), ("PFRONT", 20), ("PSIDE", 9), ("SIDE", 5)):
        x0, y0, w, h_ = BAG
        a_, b_, c_, d_ = R[name]
        sl = (slice(int((y0 + b_ * h_) * SS), int((y0 + d_ * h_) * SS)), slice(int((x0 + a_ * w) * SS), int((x0 + c_ * w) * SS)))
        k = m[sl].astype(np.float32)
        q = s.hn[sl] * k[..., None]
        soft = np.stack([ndi.gaussian_filter(q[..., i], r1) for i in range(3)], -1) / np.maximum(ndi.gaussian_filter(k, r1), .05)[..., None]
        u, v = np.meshgrid(np.linspace(-1, 1, k.shape[1]), np.linspace(-1, 1, k.shape[0]))
        g = np.exp(-(np.hypot(u, v) / .62) ** 4)[..., None] if name[-1] != "E" else .8
        s.hn[sl] = np.where(k[..., None] > 0, q * (1 - g) + soft * g, s.hn[sl])
        so = ndi.gaussian_filter(s.ao[sl] * k, r1) / np.maximum(ndi.gaussian_filter(k, r1), .05)
        g = np.squeeze(g)
        s.ao[sl] = np.where(k > 0, s.ao[sl] * (1 - g) + so * g, s.ao[sl])
    s.coarse("shoes", lambda d_, t: d_["v"][t][..., 0].mean(1) > 0)
    s.coarse("bag")
    color, nra = s.finish(cavity=.05, bleed=.30)
    # ---- hair comes as it was drawn
    p = load("pic_hair")
    x0, y0, w, h = HAIR
    color[y0:y0 + p["color"].shape[0], x0:x0 + p["color"].shape[1]] = p["color"]
    nra[y0:y0 + p["nrm"].shape[0], x0:x0 + p["nrm"].shape[1]] = p["nrm"]
    s.write(color, nra)


# ------------------------------------------------------------------ skin, eyes, lashes
def skin():
    s = Sheet(0)
    # inside of lids and lips lies over the outside in the flat picture: the open side is drawn last
    def by_light(d):
        o = np.argsort(d["ao"][d["tri"]].mean(1), kind="stable")
        for k in ("tri", "uv", "old"):
            d[k] = d[k][o]
        return d
    base = cv2.imread(os.path.join(HIGH, "skin_student.png"))[..., ::-1].astype(np.float32) / 255
    bh, bw = base.shape[:2]
    take = lambda o: np.stack([ndi.map_coordinates(base[..., c], [(1 - o[..., 1]) * bh - .5, o[..., 0] * bw - .5], order=1, mode="nearest") for c in range(3)], -1)
    d = by_light(load("bake_head"))
    old = d["old"]
    ext = np.concatenate([d["v"], d["ao"][:, None], d["thick"][:, None]], 1)
    f, m, _ = s.fine(d["v"], d["n"], d["tri"], d["uv"], ext, None)
    o, _, _ = draw(d["uv"] * Z, old, (Z, Z), 0)
    p = f[..., :3]
    s.color[m] = take(o)[m]
    s.ao[m] = f[..., 3][m]
    thin_ = lambda t: np.clip(np.exp(-np.maximum(t - .0015, 0) / .0045), 0, 1)
    s.a[m] = thin_(f[..., 4][m])
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    ax = np.abs(x)
    ey, ez = EYE_C[1], EYE_C[2]
    blob = lambda cx, cy, cz, r: np.exp(-(((ax - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2) / r ** 2)) * m
    # the texture was a photo mean: calm it, warm it, then put life back in
    face = ss(.02, -.03, y) * ss(1.555, 1.585, z) * m
    s.color[m] = (s.color * np.array([.96, .925, .90]))[m]
    # unevenness in space, not in the flat picture: there it would be pulled long
    solid = lambda q, cell, seed, oct_: noise3(q, cell, seed, oct_) * (np.abs(q).sum(-1) > 0)
    n1, n2, n3 = solid(p, .016, 71, 3), solid(p, .0042, 72, 2), solid(p, .0011, 73, 2)
    # even out the darker ring the old picture has around the eyes and the mouth: broad shades go, small ones stay
    fm = (m & (y < -.03) & (z > 1.555) & (z < 1.735)).astype(np.float32)
    broad = np.stack([ndi.gaussian_filter(s.color[..., i] * fm, 26) for i in range(3)], -1) / np.maximum(ndi.gaussian_filter(fm, 26), .02)[..., None]
    k = np.maximum(np.maximum(blob(.0303, -.138, 1.664, .026), .9 * blob(0, -.150, 1.60, .034)), .8 * blob(0, -.160, 1.635, .026))
    k = np.maximum(k, .9 * np.exp(-(((ax - .030) / .030) ** 2 + ((z - 1.668) / .018) ** 2)) * fm) * fm * (1 - LIPS(p, m))
    even = np.median(broad[fm > 0], 0)
    s.color[:] = mixc(s.color, s.color * even / np.maximum(broad, .05), np.clip(k, 0, 1) * .85)
    # the old picture is only a few streaks on the bridge of the nose and beside it
    ridge = np.exp(-(ax / .015) ** 4 - ((z - 1.655) / .026) ** 4) * (y < -.10) * m
    w_ = ndi.gaussian_filter(fm, (6, 22))
    plain = np.stack([ndi.gaussian_filter(s.color[..., i] * fm, (6, 22)) for i in range(3)], -1) / np.maximum(w_, .02)[..., None]
    s.color[:] = mixc(s.color, plain, np.clip(ridge, 0, 1) * .92)
    s.color *= (1 + .018 * n1 + .016 * n2 + .016 * n3)[..., None]
    red = .13 * blob(.040, -.128, 1.625, .024) + .14 * blob(0, -.170, 1.628, .013) + .04 * blob(0, -.15, 1.585, .02) + .26 * ss(.076, .088, ax) * ss(-.06, -.035, y) * m + .05 * blob(.030, -.142, 1.648, .012)
    red *= 1 + .25 * n2
    s.color[:] = s.color * mixc(np.ones((Z, Z, 3), np.float32), (1.02, .74, .70), np.clip(red, 0, .8))
    # darker, cooler skin around the eyes
    lid = blob(.0303, -.138, 1.6615, .019)
    s.color[:] = s.color * mixc(np.ones((Z, Z, 3), np.float32), (.86, .80, .79), .16 * lid)
    # beard shadow of somebody who shaved this morning
    beard = (ss(1.612, 1.596, z + .10 * ss(.03, .07, ax) * -.25) * ss(1.548, 1.566, z) * ss(-.045, -.075, y) + .8 * np.exp(-((z - 1.6085) / .0055) ** 2 - (ax / .021) ** 2) * (y < -.14)) * m
    lips = LIPS(p, m)
    beard = np.clip(beard, 0, 1) * (1 - lips)
    dots = cloth_noise(0, 1.5, 74, 1)
    s.color[:] = s.color * mixc(np.ones((Z, Z, 3), np.float32), (.80, .83, .86), beard * np.clip(.30 + .35 * (dots > .9) + .06 * n2, 0, 1))
    s.h += .00006 * beard * dots
    # lips
    s.color[:] = s.color * mixc(np.ones((Z, Z, 3), np.float32), (.95, .80, .79), lips * .55)
    line = noise((Z, Z), 1, np.random.default_rng(75))
    line = ndi.gaussian_filter(line, (7, .9))
    line /= line.std()
    s.h += lips * .00010 * line
    s.color *= (1 + .035 * lips * line)[..., None]
    # moles and freckles
    yy, xx = np.mgrid[0:Z, 0:Z].astype(np.float32)
    ys, xs = np.nonzero(face > .6)
    k = rng.choice(len(ys), 60)
    for i, (a, b) in enumerate(zip(ys[k], xs[k])):
        r = 1.5 + rng.random() * 1.1 if i > 2 else 3.4
        w = (slice(max(a - 12, 0), a + 12), slice(max(b - 12, 0), b + 12))
        q = ss(r + .9, r - .9, np.hypot(yy[w] - a, xx[w] - b))
        s.color[w] = s.color[w] * (1 - q[..., None] * (np.array([.12, .17, .2]) if i > 2 else np.array([.38, .48, .52])))
    # roughness by place: forehead, nose and lips shine a little
    s.rough[m] = .56
    s.rough -= .13 * blob(0, -.165, 1.635, .022) + .10 * blob(0, -.145, 1.705, .035) + .06 * blob(.045, -.12, 1.63, .025) + .17 * lips + .05 * lid
    s.rough += .02 * n2 * m
    # fine relief between pores and folds
    s.h += m * (.00005 * n3 + .00008 * n2)
    # creases of the lid and lines under the eyes
    # hair roots
    cover = cv2.resize(load("roots")["cover"], (Z, Z), interpolation=cv2.INTER_LINEAR)
    s.color[:] = mixc(s.color, HAIR_DARK * (1 - .82 * ss(.45, .85, cover))[..., None], cover * .97)
    s.rough += .30 * cover
    s.rough += .1 * cover
    s.a *= 1 - cover
    brows(s, p, m)
    # ---- hand (one picture for both)
    d = load("bake_hands")
    f, mh, _ = s.fine(d["v"], d["n"], d["tri"], d["uv"], np.concatenate([d["v"], d["ao"][:, None], d["thick"][:, None]], 1), None)
    o, _, _ = draw(d["uv"] * Z, d["old"], (Z, Z), 0)
    s.color[mh] = (take(o) * np.array([.97, .915, .885]))[mh]
    n1, n2, n3 = solid(f[..., :3], .016, 76, 3), solid(f[..., :3], .0042, 77, 2), solid(f[..., :3], .0011, 78, 2)
    s.color[mh] *= (1 + .02 * n1 + .025 * n2 + .02 * n3)[mh][:, None]
    s.ao[mh] = f[..., 3][mh]
    s.a[mh] = thin_(f[..., 4] - .002)[mh]
    s.rough[mh] = (.58 + .02 * n2)[mh]
    g = {j["name"]: np.array(j["head"]) for j in J}
    tail = {j["name"]: np.array(j["tail"]) for j in J}
    q = f[..., :3]
    red = np.zeros((Z, Z), np.float32)
    fold = np.zeros((Z, Z), np.float32)
    for fi in ("index", "middle", "ring", "pinky", "thumb"):
        for k_ in (1, 2, 3):
            c = g[f"{fi}_0{k_}_l"]
            e = tail[f"{fi}_0{k_}_l"]
            w = np.exp(-((q - c) ** 2).sum(-1) / .009 ** 2)
            red += .55 * w
            if k_ > 1 or fi == "thumb":
                a = norm(e - c)
                t = ((q - c) @ a) * 1000
                near_ = np.exp(-((q - c) ** 2).sum(-1) / .011 ** 2)
                for off_ in (-2.2, 0, 1.9):
                    fold += near_ * bump(t + .5 * n2, off_, .55)
        red += .5 * np.exp(-((q - tail[f"{fi}_03_l"]) ** 2).sum(-1) / .011 ** 2)
    red, fold = red * mh, fold * mh
    s.color[:] = s.color * mixc(np.ones((Z, Z, 3), np.float32), (1.0, .80, .76), np.clip(red * .5, 0, .7))
    s.color *= (1 - .10 * np.clip(fold, 0, 1))[..., None]
    s.h -= .00022 * fold
    s.h += mh * (.00006 * n3 + .00006 * n2)
    s.coarse("head")
    s.coarse("hands", lambda d_, t: d_["v"][t][..., 0].mean(1) > 0)
    color, nra = s.finish(cavity=.035, bleed=.18)
    eye(color, nra, d_head=load("bake_head"))
    # ---- lashes
    l = cv2.imread(os.path.join(HIGH, "lashes.png"), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255
    x0, y0, w, h = LASH
    al = cv2.resize(l[..., 3], (w, h), interpolation=cv2.INTER_AREA)
    color[y0:y0 + h, x0:x0 + w, :3] = (.035, .025, .022)
    color[y0:y0 + h, x0:x0 + w, 3] = np.clip(al * 1.05, 0, 1) * np.where((np.arange(h)[:, None] / h > LOWER[0]) & (np.arange(h)[:, None] / h < LOWER[1]), .5, 1)
    nra[y0:y0 + h, x0:x0 + w] = (.5, .5, .6, 1)
    s.write(color, nra)


LOWER = (.58, 1)
HAIR_DARK = np.array([.105, .078, .066])


def LIPS(p, m):
    """Red of the lips, from the picture the skin came with: its redness near the mouth."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    zc = MOUTH[2]
    w = np.clip(1 - (np.abs(x) / MOUTH[0]) ** 2, 0, 1)
    up = MOUTH[3] * np.sqrt(w) * (1 - .22 * np.exp(-(x / .0035) ** 2))
    lo = MOUTH[4] * w ** .6
    t = z - zc
    return ss(.0009, -.0009, t - up) * ss(-.0009, .0009, t + lo) * (np.abs(x) < MOUTH[0]) * (y < -.12) * m


MOUTH = (.0275, 0, 1.5925, .0085, .0105)


def brows(s, p, m):
    """Single hairs on the ridge over the eye."""
    r = np.random.default_rng(8)
    ys, xs = np.nonzero(m & (p[..., 1] < -.09) & (np.abs(p[..., 2] - (EYE_C[2] + .021)) < .02))
    tree_ = cKDTree(p[ys, xs][:, [0, 2]])
    pic = np.zeros((Z, Z), np.float32)
    for sg in (1, -1):
        for k in range(430):
            t = r.beta(1.15, 1.25)
            # thicker inside, a tail that drops outside
            cx = .0125 + .0405 * t
            cz = EYE_C[2] + .0168 + .0066 * np.sin(np.pi * min(1, t * .62 + .06)) - .0030 * ss(.70, 1, t)
            half_ = .0036 * ss(-.40, .30, t) * (1 - .74 * ss(.5, 1, t))
            e = np.clip(r.normal(0, .55), -1.05, 1.05)
            a = np.interp(t, [0, .18, .5, 1], [1.25, .85, .38, -.35]) + r.normal(0, .16) - e * .45 * (t > .2)
            ln = r.uniform(.0040, .0075) * (1 - .3 * t)
            q0 = np.array([cx, cz + e * half_])
            q1 = q0 + ln * .5 * np.array([np.cos(a), np.sin(a)])
            a2 = a - .35
            q2 = q1 + ln * .5 * np.array([np.cos(a2), np.sin(a2)])
            _, i = tree_.query(np.stack([q0, q1, q2]) * [sg, 1])
            pts = np.stack([xs[i], ys[i]], 1).astype(int)
            one = np.zeros((1, 1))
            cv2.polylines(pic, [pts.reshape(-1, 1, 2) * 16], False, float(r.uniform(.4, .85)), 1, cv2.LINE_AA, 4)
    pic = ndi.gaussian_filter(pic, .7)
    under = ndi.gaussian_filter(pic, 5) * .55
    s.color[:] = mixc(s.color, HAIR_DARK * .62, np.clip(np.maximum(pic * .92, under * 1.15), 0, .93))
    s.h += .0002 * pic
    s.rough += .08 * np.clip(pic, 0, 1)


def eye(color, nra, d_head):
    x0, y0, w, h = EYE
    q = 4
    yy, xx = (np.mgrid[0:h * q, 0:w * q] + .5) / (w * q) * 2 - 1
    rr = np.hypot(xx, yy)
    a = np.minimum(rr, 1.05) * EYE_MAX
    n = np.stack([np.sin(a) * xx / np.maximum(rr, 1e-6), -np.cos(a), -np.sin(a) * yy / np.maximum(rr, 1e-6)], -1)
    P_ = EYE_C + n * EYE_R
    mmr = np.sin(a) * EYE_R * 1000             # from the middle, mm
    th = np.arctan2(yy, xx)
    r = np.random.default_rng(9)
    # white with a hint of vessels to the corners
    c = np.broadcast_to(np.array([.80, .765, .735]), (*rr.shape, 3)).astype(np.float32).copy()
    vein = np.zeros(rr.shape, np.float32)
    for k in range(46):
        t = r.normal(0, .35) + (np.pi if k % 2 else 0)
        rad = np.linspace(r.uniform(.52, .7), 1, 24)
        tt = t + np.cumsum(r.normal(0, .035, 24))
        pts = np.stack([(np.cos(tt) * rad * .5 + .5) * w * q, (np.sin(tt) * rad * .5 + .5) * h * q], 1)
        cv2.polylines(vein, [(pts * 16).astype(int).reshape(-1, 1, 2)], False, float(r.uniform(.25, .7)), 1, cv2.LINE_AA, 4)
    vein = ndi.gaussian_filter(vein, 1.2)
    c = mixc(c, (.72, .36, .32), np.clip(vein * .55, 0, .5))
    c = mixc(c, (.74, .55, .50), .45 * ss(9, 16, mmr) * np.abs(np.cos(th)))
    # iris: fibres, darker rim, dark pupil
    IR = 5.9
    fib = np.zeros(4096)
    for f_, g_ in ((90, 1.0), (170, .8), (37, .6)):
        fib += g_ * np.interp(np.arange(4096), np.linspace(0, 4096, f_ + 1), np.r_[(v := r.standard_normal(f_)), v[0]])
    fibre = np.interp((th + np.pi) / (2 * np.pi) * 4096 + 40 * np.sin(mmr * 2), np.arange(4096), fib, period=4096)
    t = np.clip((mmr - 1.9) / (IR - 1.9), 0, 1)
    ir = mixc(np.broadcast_to(np.array([.30, .165, .080]), (*rr.shape, 3)).astype(np.float32), (.155, .080, .042), ss(.25, .95, t))
    ir *= (1 + .17 * fibre * ss(0, .3, t))[..., None]
    ir *= (1 - .60 * ss(.80, 1.0, t))[..., None]
    ir = mixc(ir, (.012, .010, .010), ss(2.05, 1.75, mmr))
    c = mixc(c, ir, ss(IR + .45, IR - .35, mmr))
    # shade and wet line from the lids
    hv = d_head["v"]
    side = hv[:, 0] > 0
    k = np.linalg.norm(hv - EYE_C, axis=1) < .03
    pts = hv[side & k]
    dist, i = cKDTree(pts).query(P_.reshape(-1, 3))
    dist = dist.reshape(rr.shape) * 1000
    above = (pts[i][:, 2].reshape(rr.shape) > P_[..., 2] + .0002)
    shade = 1 - .62 * np.exp(-(dist / np.where(above, 3.6, 1.7)))
    c *= (1 - .55 * (1 - shade))[..., None]
    c = mixc(c, (.62, .36, .32), .35 * ss(1.0, .2, dist))
    # the front of the eye bulges: slope toward the rim; tear film lifts at the lower lid
    slope = np.where(mmr < IR + .3, mmr / 7.9 - mmr / 16.2, 0)
    slope = ndi.gaussian_filter(slope, 3)
    nx, ny = np.cos(th) * slope, np.sin(th) * slope
    wet = bump(dist, .35, .45) * ~above
    ny -= .9 * wet
    nn = norm(np.stack([nx, ny, np.ones_like(nx)], -1))
    half = lambda a_: a_.reshape(h, q, w, q, -1).mean((1, 3))
    sl = (slice(y0, y0 + h), slice(x0, x0 + w))
    color[sl][..., :3] = np.clip(half(c), 0, 1)
    color[sl][..., 3] = 0
    nn = half(nn)
    nra[sl][..., 0], nra[sl][..., 1] = nn[..., 0] * .5 + .5, nn[..., 1] * .5 + .5
    nra[sl][..., 2] = .10
    nra[sl][..., 3] = half(shade)[..., 0]


# ------------------------------------------------------------------ small repeating weave
def weave():
    """256 pictures that repeat: slope x, slope y, light and dark, roughness (all around .5)."""
    n = 256
    q = 2
    yy, xx = np.mgrid[0:n * q, 0:n * q].astype(np.float32) / q
    r = np.random.default_rng(21)
    blurw = lambda a, k: ndi.gaussian_filter(a, k, mode="wrap")
    def out(k, h, lum, rough, strong):
        gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5 * strong
        gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5 * strong
        v = norm(np.stack([-gx, -gy, np.ones_like(gx)], -1))
        a = np.stack([v[..., 0] * .5 + .5, v[..., 1] * .5 + .5, np.clip(lum, 0, 1), np.clip(rough, 0, 1)], -1)
        a = a.reshape(n, q, n, q, 4).mean((1, 3))
        cv2.imwrite(os.path.join(HIGH, f"weave{k}.png"), np.uint8(a[..., [2, 1, 0, 3]] * 255 + .5))
        print("weave", k, a.reshape(-1, 4).mean(0).round(3), a.reshape(-1, 4).std(0).round(3))
    # skin: cells with creases between them and pores where they meet
    g = 34
    pts = (np.stack(np.meshgrid(np.arange(g), np.arange(g)), -1).reshape(-1, 2) + r.uniform(0, .9, (g * g, 2))) * n / g
    big = np.concatenate([pts + [a, b] for a in (-n, 0, n) for b in (-n, 0, n)])
    d, _ = cKDTree(big).query(np.stack([xx, yy], -1).reshape(-1, 2), 3)
    d = d.reshape(n * q, n * q, 3)
    crease = ss(0, 1.6, d[..., 1] - d[..., 0])
    pore = np.zeros_like(xx)
    pk = pts[r.permutation(len(pts))[:300]]
    pb = np.concatenate([pk + [a, b] for a in (-n, 0, n) for b in (-n, 0, n)])
    dp, _ = cKDTree(pb).query(np.stack([xx, yy], -1).reshape(-1, 2))
    pore = np.exp(-(dp.reshape(xx.shape) / 1.7) ** 2)
    h = blurw(crease, 1.4) * 1.0 - pore * 1.5
    out(0, h, .5 + .06 * (crease - .8) - .16 * pore, .5 + .10 * (1 - crease) + .1 * pore, .85)
    # knit: columns of little v
    w = 16.
    cx = np.mod(xx, w) / w
    arm = np.abs(cx - .5) * 2
    ph = np.mod(yy / 12 + arm * .55, 1)
    h = np.sin(np.pi * np.clip(cx * 2 % 1, 0, 1)) ** .6 * (.45 + .55 * np.sin(np.pi * ph) ** .7)
    fuzz = blurw(r.standard_normal(xx.shape), 1.1)
    fuzz /= fuzz.std()
    out(1, blurw(h, .8) * 3 + fuzz * .30, .30 + .27 * h + .03 * fuzz, .5 + 0 * h, .75)
    # denim: ridges that climb to the right, pale specks of the weft between them
    c = 8.
    k = np.mod(xx + yy, c * 2) / (c * 2)
    ridge = np.sin(np.pi * k) ** .7
    cell = np.sin(np.pi * np.mod(yy, c) / c) ** .5
    v = r.uniform(.7, 1.3, (32, 32))
    v = v[(yy // c).astype(int) % 32, (xx // c).astype(int) % 32]
    out(2, blurw(ridge * (.55 + .45 * cell) * v, .8) * 3.4, .62 - .26 * ridge * cell * v + .30 * (k < .18) * cell, .5 + .05 * ridge, .75)
    # bag: thick plain weave
    c = 12.8
    ix_, iy_ = np.floor(xx / c).astype(int), np.floor(yy / c).astype(int)
    over = (ix_ + iy_) % 2 == 0
    a, b = np.mod(xx, c) / c, np.mod(yy, c) / c
    h = np.where(over, np.sin(np.pi * b) ** .6 * (.6 + .4 * np.sin(np.pi * a)), np.sin(np.pi * a) ** .6 * (.6 + .4 * np.sin(np.pi * b)))
    out(3, blurw(h, .8) * 3.6, .32 + .27 * h, .60 - .16 * h, .75)


if __name__ == "__main__":
    for f in sys.argv[1:] or ["skin", "top", "legs", "small", "weave"]:
        globals()[f]()
