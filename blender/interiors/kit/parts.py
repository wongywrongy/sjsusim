"""Building parts. Each call draws the part into the current zone and writes what stops a body, what it walks on and what
light it gives. `B` is the Interior. Points are (u, v); heights are metres of local Y."""
import math

import numpy as np

from .mesh import ccw, rect, unit


def along(a, b):
    """Unit direction a -> b, the left-hand normal, the length."""
    L = math.dist(a, b)
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    return d, (-d[1], d[0]), L


# ------------------------------------------------------------------------------------------------------------ walls
class Gap:
    """An opening in a wall: from s0 to s1 along it, between heights z0 and z1."""

    def __init__(self, s0, s1, z0, z1, jamb=None):
        self.s0, self.s1, self.z0, self.z1, self.jamb = s0, s1, z0, z1, jamb


def wall(B, a, b, lo, hi, surf, gaps=(), t=0.15, back=None, base=None, stop=True, grain=None, floor=None, shift=None, reveal=True, base_back=True):
    """A wall seen from the right-hand side of a -> b. `back`: surface of the other side (t metres behind), None when nobody
    sees it. `base`: surface of a skirting board. Gaps are cut out and get jambs; what fills them is drawn by others."""
    m = B.m
    d, n, L = along(a, b)
    P = lambda s, o=0.0: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
    floor = lo if floor is None else floor
    gaps = sorted(gaps, key=lambda g: g.s0)
    cuts = sorted({0.0, L, *[min(max(x, 0.0), L) for g in gaps for x in (g.s0, g.s1)]})
    for s0, s1 in zip(cuts, cuts[1:]):
        if s1 - s0 < 1e-6:
            continue
        mid = (s0 + s1) / 2
        spans = [(lo, hi)]
        for g in gaps:
            if g.s0 < mid < g.s1:
                spans = [q for x, y in spans for q in ((x, min(y, g.z0)), (max(x, g.z1), y)) if q[1] - q[0] > 1e-4]
        for z0, z1 in spans:
            m.upright(P(s0), P(s1), z0, z1, surf, grain, shift)
            if back:
                m.upright(P(s1, t), P(s0, t), z0, z1, back, grain, shift)
            if stop:
                B.stop(P(s0), P(s1), z0, z1)
                if back:
                    B.stop(P(s0, t), P(s1, t), z0, z1)
            if base and z0 <= floor + 0.02 and z1 > floor + 0.2:
                bs, bh, bt = base if isinstance(base, tuple) and len(base) == 3 else (base, 0.1, 0.012)
                _skirt(m, P, s0, s1, floor, bh, bt, bs)
                if back and base_back:
                    Q = lambda s, o=0.0: P(L - s, t - o)
                    _skirt(m, Q, L - s1, L - s0, floor, bh, bt, bs)
    if reveal:
        for g in gaps:
            j = g.jamb or surf
            p0, p1, q0, q1 = P(g.s0), P(g.s1), P(g.s0, t), P(g.s1, t)
            m.face([(*p0, g.z0), (*p0, g.z1), (*q0, g.z1), (*q0, g.z0)][::-1], j)
            m.face([(*p1, g.z0), (*q1, g.z0), (*q1, g.z1), (*p1, g.z1)][::-1], j)
            if g.z1 < hi - 1e-3:
                m.face([(*p0, g.z1), (*q0, g.z1), (*q1, g.z1), (*p1, g.z1)], j)
            if g.z0 > lo + 1e-3:
                m.face([(*p0, g.z0), (*p1, g.z0), (*q1, g.z0), (*q0, g.z0)], j)


def _skirt(m, P, s0, s1, floor, h, t, surf):
    m.upright(P(s0, -t), P(s1, -t), floor, floor + h, surf)
    m.face([(*P(s0, -t), floor + h), (*P(s1, -t), floor + h), (*P(s1), floor + h), (*P(s0), floor + h)], surf)
    m.upright(P(s0), P(s0, -t), floor, floor + h, surf)
    m.upright(P(s1, -t), P(s1), floor, floor + h, surf)


def frame_bar(m, P, s0, s1, z0, z1, o0, o1, surf):
    """A box in wall coordinates: s along, z up, o across (positive = behind the front face)."""
    c = [P(s0, o0), P(s1, o0), P(s1, o1), P(s0, o1)]
    for i in range(4):
        m.upright(c[i], c[(i + 1) % 4], z0, z1, surf)
    m.face([(*p, z1) for p in c], surf)
    m.face([(*p, z0) for p in reversed(c)], surf)


def glazing(B, a, b, z0, z1, step=1.2, transoms=(), frame=("alu", "#5d6466"), glass="glass", w=0.05, d=0.10, gaps=(), stop=True, sill=0.0, edge=True, doors=()):
    """A glass wall in a metal frame. gaps: [(s0, s1, head)] left open for doors. doors: indices of bays that get a door leaf look."""
    m = B.m
    dr, n, L = along(a, b)
    P = lambda s, o=0.0: (a[0] + dr[0] * s + n[0] * o, a[1] + dr[1] * s + n[1] * o)
    k = max(1, round(L / step)) if not isinstance(step, (list, tuple)) else None
    posts = [L * i / k for i in range(k + 1)] if k else list(step)
    for g in gaps:
        posts = [p for p in posts if not (g[0] + 0.02 < p < g[1] - 0.02)]
        posts += [q for q in (g[0], g[1]) if min(abs(q - p) for p in posts) > 0.02]
    posts.sort()
    rows = [z0] + [t for t in transoms if z0 < t < z1] + [z1]
    inside = lambda s, z: any(g[0] < s < g[1] and z < g[2] for g in gaps)
    for p in posts:
        s0, s1 = max(0.0, p - w / 2), min(L, p + w / 2)
        if p < 0.01: s0, s1 = 0.0, w
        if p > L - 0.01: s0, s1 = L - w, L
        frame_bar(m, P, s0, s1, z0, z1, -d / 2, d / 2, frame)
    for p, q in zip(posts, posts[1:]):
        mid = (p + q) / 2
        for i, z in enumerate(rows):
            if inside(mid, z - 0.01) and not any(g[0] < mid < g[1] and abs(z - g[2]) < 0.05 for g in gaps):
                continue
            za, zb = (z, z + w) if i == 0 else (z - w, z) if i == len(rows) - 1 else (z - w / 2, z + w / 2)
            frame_bar(m, P, p + w / 2, q - w / 2, za, zb, -d / 2 + 0.01, d / 2 - 0.01, frame)
        for g in gaps:
            if g[0] < mid < g[1] and all(abs(g[2] - z) > 0.05 for z in rows):
                frame_bar(m, P, p + w / 2, q - w / 2, g[2], g[2] + w, -d / 2 + 0.01, d / 2 - 0.01, frame)
        for za, zb in zip(rows, rows[1:]):
            z = za
            for g in gaps:
                if g[0] < mid < g[1] and za < g[2]:
                    z = g[2]
            if zb - z > 0.05:
                gl = glass(mid, (z + zb) / 2) if callable(glass) else glass
                if gl:
                    m.upright(P(p), P(q), z, zb, gl)
    if stop:
        cuts = sorted({0.0, L, *[x for g in gaps for x in g[:2]]})
        for s0, s1 in zip(cuts, cuts[1:]):
            g = next((g for g in gaps if g[0] < (s0 + s1) / 2 < g[1]), None)
            B.stop(P(s0), P(s1), g[2] if g else z0 - 0.1, z1, clear=True)
    return P


def leaf(m, P, s0, s1, h, height, surf="oak", o=0.02, kick="steel", vision=None, handle="steel", hinge=0, grain=None):
    """A shut door leaf in a wall's opening, set back by o. vision: (width, z0, z1) of a glass strip."""
    w = s1 - s0
    a, b = P(s0, o), P(s1, o)
    if vision:
        vw, v0, v1 = vision
        c0 = s0 + (0.14 if hinge else w - 0.14 - vw)
        c1 = c0 + vw
        for x0, x1, y0, y1 in ((s0, c0, h, h + height), (c1, s1, h, h + height), (c0, c1, h, h + v0), (c0, c1, h + v1, h + height)):
            m.upright(P(x0, o), P(x1, o), y0, y1, surf, grain)
        m.upright(P(c0, o + 0.012), P(c1, o + 0.012), h + v0, h + v1, ("satin", "#20282a"))
    else:
        m.upright(a, b, h, h + height, surf, grain)
    if kick:
        frame_bar(m, P, s0 + 0.02, s1 - 0.02, h + 0.01, h + 0.25, o - 0.004, o, kick)
    if handle:
        s = s1 - 0.07 if hinge == 0 else s0 + 0.07
        x = -1 if hinge == 0 else 1
        m.cyl((*P(s, o), h + 1.02), (*P(s, o - 0.055), h + 1.02), 0.011, handle, 8)
        m.cyl((*P(s, o - 0.055), h + 1.02), (*P(s + x * 0.12, o - 0.055), h + 1.02), 0.010, handle, 8, caps=True)
        frame_bar(m, P, s - 0.03, s + 0.03, h + 0.93, h + 1.12, o - 0.006, o, handle)


def door_shut(B, id, a, b, h, height, room, frm=None, name=None, surf="oak", frame=("satin", "#7d8283"), t=0.15, kick="steel", vision=None, sign=None, grain=None):
    """A closed door (one leaf up to 1.3 m, else two) with its frame, in an opening from a to b seen from the right-hand side."""
    m = B.m
    d, n, L = along(a, b)
    P = lambda s, o=0.0: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
    f = 0.05
    frame_bar(m, P, 0, f, h, h + height, -0.015, 0.08, frame)
    frame_bar(m, P, L - f, L, h, h + height, -0.015, 0.08, frame)
    frame_bar(m, P, f, L - f, h + height - f, h + height, -0.015, 0.08, frame)
    k = 1 if L < 1.35 else 2
    w = (L - 2 * f) / k
    for i in range(k):
        leaf(m, P, f + w * i + 0.003, f + w * (i + 1) - 0.003, h + 0.008, height - f - 0.012, surf, 0.045, kick, vision, "steel", hinge=1 if (k == 2 and i == 1) else 0, grain=grain)
    m.upright(P(f, 0.06), P(L - f, 0.06), h, h + height - f, ("satin", "#15181a"))
    B.door(id, "shut", a, b, h, height, (n[0], n[1]), room, frm, name=name)
    B.stop(P(0), P(L), h, h + height)


def door_open(B, id, a, b, h, height, room, frm=None, name=None, surf="oak", frame=("satin", "#7d8283"), t=0.15, kick="steel"):
    """A doorway inside the building that stays open: its frame, and the leaves standing in the room behind, at right angles."""
    m = B.m
    d, n, L = along(a, b)
    P = lambda s, o=0.0: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
    f = 0.05
    for s0, s1, z0, z1 in ((0, f, h, h + height), (L - f, L, h, h + height), (f, L - f, h + height - f, h + height)):
        frame_bar(m, P, s0, s1, z0, z1, -0.015, t + 0.015, frame)
    w = (L - 2 * f) / 2
    for s in (f, L - f - 0.045):
        o0, o1 = t + 0.02, t + 0.02 + w
        frame_bar(m, P, s, s + 0.045, h + 0.008, h + height - f - 0.004, o0, o1, surf)
        for q in ((s - 0.004, s), (s + 0.045, s + 0.049)):
            frame_bar(m, P, *q, h + 0.01, h + 0.25, o0 + 0.02, o1 - 0.02, kick)
            frame_bar(m, P, q[0] - 0.02, q[1] + 0.02, h + 1.0, h + 1.03, o1 - 0.75, o1 - 0.08, "steel")
        B.stop(P(s + 0.022, o0 - 0.02), P(s + 0.022, o1), h, h + height)
    B.door(id, "open", a, b, h, height, (n[0], n[1]), room, frm, name=name)


# --------------------------------------------------------------------------------------------------------- railings
def railing(B, path, top=1.07, step=1.25, glass=True, inner=None, r=0.024, foot=0.0, start=True, end=True, lo=None, stop=True, rail="steel", post_r=0.021, floor_gap=0.09, wood=None, skip_posts=()):
    """Steel posts, a round handrail and glass panels along a 3D base line [(u, v, h), ...]: level on landings, sloped on
    stairs. inner: height of a second, thinner rail on the walking side (left of the path when positive offset)."""
    m = B.m
    pts = [tuple(p) for p in path]
    up = lambda p, z: (p[0], p[1], p[2] + z)
    if wood:
        for a, b in zip(pts, pts[1:]):
            m.bar(up(a, top - 0.02), up(b, top - 0.02), 0.11, 0.04, wood)
    m.tube([up(p, top - (r if not wood else 0.09)) for p in pts], r, rail, 10, caps=True)
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        L = math.dist(a[:2], b[:2])
        if L < 0.05:
            continue
        k = max(1, math.ceil((L - 0.05) / step))
        at = lambda s: tuple(a[j] + (b[j] - a[j]) * s / L for j in range(3))
        for j in range(k + 1):
            s = min(max(L * j / k, 0.06), L - 0.06)
            if (i, j) in skip_posts or (j == 0 and i == 0 and not start) or (j == k and i == len(pts) - 2 and not end):
                continue
            p = at(s)
            m.cyl(up(p, foot), up(p, top - r), post_r, rail, 8)
            m.cyl(up(p, foot), up(p, foot + 0.012), 0.045, rail, 10, caps=True)
            if glass:                                       # clamps
                d = unit((b[0] - a[0], b[1] - a[1], b[2] - a[2]))
                for z in (floor_gap + 0.12, top - 0.24):
                    c = up(p, z)
                    m.bar(tuple(c[q] - d[q] * 0.05 for q in range(3)), tuple(c[q] + d[q] * 0.05 for q in range(3)), 0.03, 0.045, rail)
        if glass:
            for j in range(k):
                s0, s1 = L * j / k + 0.045, L * (j + 1) / k - 0.045
                p, q = at(s0), at(s1)
                c = [up(p, floor_gap), up(q, floor_gap), up(q, top - 0.13), up(p, top - 0.13)]
                m.face(c, "glass")
                for e0, e1 in ((c[3], c[2]), (c[0], c[3]), (c[1], c[2])):      # green cut edges
                    m.bar(e0, e1, 0.010, 0.010, "glass_edge", up=(d_perp(a, b)), caps=False)
        if inner:
            off, z = inner
            dr, n, _ = along(a[:2], b[:2])
            o = lambda p: (p[0] + n[0] * off, p[1] + n[1] * off, p[2] + z)
            m.cyl(o(a), o(b), 0.017, rail, 8, caps=True)
        if stop:                                            # sloped rails in short pieces, so nobody bumps into the far end
            rise = abs(b[2] - a[2])
            parts = max(1, math.ceil(rise / 0.7))
            for j in range(parts):
                p, q = at(L * j / parts), at(L * (j + 1) / parts)
                B.stop(p, q, (min(p[2], q[2]) - 0.25) if lo is None else lo, max(p[2], q[2]) + top, clear=True)


def d_perp(a, b):
    d, n, _ = along(a[:2], b[:2])
    return (n[0], n[1], 0.0)


# ----------------------------------------------------------------------------------------------------------- stairs
def flight(B, id, foot, dirv, width, h0, n, riser, tread, step="terrazzo_step", side="cast", stripes=("stripe", 3), waist=0.30, curb=0.13, walk=True, under=None, ends=(True, True), lip=0.05):
    """One straight flight. foot: middle of the first riser. n risers, n - 1 treads. Concrete sides, terrazzo steps.
    under: floor height below; the part too low to stand under becomes solid."""
    m = B.m
    d = unit((*dirv, 0))[:2]
    q = (-d[1], d[0])
    run, H = (n - 1) * tread, n * riser
    P = lambda s, o, h: (foot[0] + d[0] * s + q[0] * o, foot[1] + d[1] * s + q[1] * o, h)
    w = width / 2 - curb
    rng = np.random.default_rng(int(abs(foot[0] * 997 + foot[1] * 131 + h0 * 7)) + n)
    for i in range(n - 1):
        s0, s1 = i * tread, (i + 1) * tread
        z = h0 + (i + 1) * riser
        sh = (float(rng.uniform(0, 3)), float(rng.uniform(0, 3)))
        m.face([P(s0 - 0.02, -w, z), P(s1, -w, z), P(s1, w, z), P(s0 - 0.02, w, z)], step, shift=sh)
        m.face([P(s0 - 0.02, w, z - 0.045), P(s0 - 0.02, -w, z - 0.045), P(s0 - 0.02, -w, z), P(s0 - 0.02, w, z)], step, shift=sh)
        m.face([P(s0 - 0.02, -w, z - 0.045), P(s0 - 0.02, w, z - 0.045), P(s0, w, z - 0.045), P(s0, -w, z - 0.045)], step)
        m.face([P(s0, w, z - riser), P(s0, -w, z - riser), P(s0, -w, z - 0.045), P(s0, w, z - 0.045)], step, shift=sh)
        if stripes:
            for k in range(stripes[1]):
                x = s0 + 0.03 + k * 0.024
                m.face([P(x, -w + 0.04, z + 0.0012), P(x + 0.011, -w + 0.04, z + 0.0012), P(x + 0.011, w - 0.04, z + 0.0012), P(x, w - 0.04, z + 0.0012)], stripes[0])
    m.face([P(run, w, h0 + H - riser), P(run, -w, h0 + H - riser), P(run, -w, h0 + H), P(run, w, h0 + H)], step)
    # concrete sides and soffit: a band parallel to the slope
    k = riser / tread
    top = lambda s: h0 + riser + s * k + lip
    bot = lambda s: h0 + s * k - waist
    sa, sb = -tread * 0.5, run + tread * 0.1
    lo0 = max(bot(sa), h0 - (waist if ends[0] else 0.0)) if under is None else max(bot(sa), under)
    for sg in (1, -1):
        o0, o1 = sg * (width / 2), sg * w
        prof = [(sa, max(lo0, h0)), (sa, top(sa)), (sb, min(top(sb), h0 + H + lip)), (sb, bot(sb))]
        base = under if under is not None else None
        if base is not None and bot(sa) < base:
            sc = (base + waist - h0) / k
            prof = [(sa, base), (sa, top(sa)), (sb, top(sb)), (sb, bot(sb)), (sc, base)]
        elif base is None:
            prof = [(sa, bot(sa)), (sa, top(sa)), (sb, top(sb)), (sb, bot(sb))]
        for o, flip in ((o0, sg > 0), (o1, sg < 0)):
            ring = [P(s, o, z) for s, z in prof]
            m.face(ring if flip else ring[::-1], side, grain=(d[0], d[1], k))
        m.face([P(sa, o1, top(sa)), P(sb, o1, top(sb)), P(sb, o0, top(sb)), P(sa, o0, top(sa))][::-1 if sg > 0 else 1], side, grain=(d[0], d[1], k))
        m.face([P(sa, o0, prof[0][1]), P(sa, o1, prof[0][1]), P(sa, o1, top(sa)), P(sa, o0, top(sa))][::1 if sg < 0 else -1], side)
        m.face([P(sb, o0, bot(sb)), P(sb, o1, bot(sb)), P(sb, o1, top(sb)), P(sb, o0, top(sb))][::1 if sg > 0 else -1], side)
    s0 = sa
    if under is not None and bot(sa) < under:
        s0 = (under + waist - h0) / k
    m.face([P(s0, -width / 2, bot(s0)), P(s0, width / 2, bot(s0)), P(sb, width / 2, bot(sb)), P(sb, -width / 2, bot(sb))], side, grain=(d[0], d[1], k))
    if walk:
        a, b = P(-tread / 2, -width / 2, 0), P(run + tread / 2, width / 2, 0)
        ring = [P(-tread / 2, -width / 2, 0)[:2], P(run + tread / 2, -width / 2, 0)[:2], P(run + tread / 2, width / 2, 0)[:2], P(-tread / 2, width / 2, 0)[:2]]
        e0, e1 = P(-tread / 2, 0, 0), P(run + tread / 2, 0, 0)
        B.walk(id, ring, slope=(e0[0], e0[1], h0, e1[0], e1[1], h0 + H), riser=riser)
    if under is not None:                                   # solid where there is no headroom, always below the feet of somebody on the flight
        need = 2.0
        parts = 6
        s_max = min(run, (under + need + waist - h0) / k)
        for i in range(parts):
            x0, x1 = s_max * i / parts, s_max * (i + 1) / parts
            ring = [P(x0, -width / 2, 0)[:2], P(x1, -width / 2, 0)[:2], P(x1, width / 2, 0)[:2], P(x0, width / 2, 0)[:2]]
            top_h = h0 + x0 * k - 0.45
            if top_h > under + 0.05:
                B.block(ring, under - 0.3, top_h)
    # the line along which rails stand: top of the side beam
    line = lambda o: [P(0, o, top(0)), P(run, o, top(run))]
    return dict(P=P, run=run, top=top, bot=bot, line=line, end=run)


def plate(B, id, ring, h, t=0.25, top="terrazzo", side="cast", walk=True, feel="stone", bottom=None, holes=()):
    """A landing or floor plate you can see from the side and from below."""
    r = ccw(ring)
    B.m.flat(r, h, top, True, holes)
    B.m.flat(r, h - t, bottom or side, False, holes)
    for i in range(len(r)):
        B.m.upright(r[i], r[(i + 1) % len(r)], h - t, h, side, grain=(0, 0, 1))
    if walk:
        B.walk(id, r, h, holes=holes, feel=feel)


# --------------------------------------------------------------------------------------------------- ceilings, light
def joists(B, u0, v0, u1, v1, h, depth, spacing, width=0.30, surf="beam", deck="beam", across="u", first=None):
    """Exposed concrete ribs under a deck. across: direction the ribs run along."""
    m = B.m
    m.flat(rect(u0, v0, u1, v1), h, deck, up=False)
    a, b = (v0, v1) if across == "u" else (u0, u1)
    k = max(1, round((b - a) / spacing))
    sp = (b - a) / k
    for i in range(k + 1):
        c = a + sp * i
        c0, c1 = max(a, c - width / 2), min(b, c + width / 2)
        if across == "u":
            m.box(u0, c0, h - depth, u1, c1, h, surf, skip="T" + ("S" if c0 == a else "") + ("N" if c1 == b else ""), grain=(1, 0, 0))
        else:
            m.box(c0, v0, h - depth, c1, v1, h, surf, skip="T" + ("W" if c0 == a else "") + ("E" if c1 == b else ""), grain=(0, 1, 0))


def strip_light(B, a, b, r=0.075, lm=2600, k=3600, side=None, seg=1.2, surf="lamp", tubes=1, gap=0.17, light=True):
    """A continuous fluorescent line from a to b (3D): rounded diffusers in lengths, dark joints, a metal back.
    side: unit vector the light looks along (default down)."""
    m = B.m
    L = math.dist(a, b)
    d = unit(tuple(b[i] - a[i] for i in range(3)))
    k_ = max(1, round(L / seg))
    side = side or (0, 0, -1)
    q = (d[1] * side[2] - d[2] * side[1], d[2] * side[0] - d[0] * side[2], d[0] * side[1] - d[1] * side[0])
    for t in range(tubes):
        o = tuple(q[i] * gap * (t - (tubes - 1) / 2) for i in range(3))
        for i in range(k_):
            s0, s1 = L * i / k_ + 0.012, L * (i + 1) / k_ - 0.012
            p0 = tuple(a[j] + d[j] * s0 + o[j] for j in range(3))
            p1 = tuple(a[j] + d[j] * s1 + o[j] for j in range(3))
            m.cyl(p0, p1, r, surf, 10, caps=True)
        m.cyl(tuple(a[j] + o[j] for j in range(3)), tuple(b[j] + o[j] for j in range(3)), r * 0.8, ("powder", "#c9c9c4"), 8)
    if light:
        B.light("strip", tuple(a[i] + side[i] * 0.05 for i in range(3)), lm * L / 1.2, k, tuple(b[i] + side[i] * 0.05 for i in range(3)))


def slot_light(B, a, b, w=0.10, lm=1800, k=3700, surf="lamp"):
    """A thin glowing line set flush into a ceiling. a, b: 3D points on the ceiling."""
    m = B.m
    d, n, L = along(a[:2], b[:2])
    h = a[2] - 0.004
    c = [(a[0] + n[0] * w / 2, a[1] + n[1] * w / 2, h), (b[0] + n[0] * w / 2, b[1] + n[1] * w / 2, h), (b[0] - n[0] * w / 2, b[1] - n[1] * w / 2, h), (a[0] - n[0] * w / 2, a[1] - n[1] * w / 2, h)]
    m.face(c, surf)
    B.light("strip", (a[0], a[1], h - 0.05), lm * L / 1.2, k, (b[0], b[1], h - 0.05))


def downlight(B, u, v, h, size=0.16, lm=900, k=3300, square=True, light=True):
    m = B.m
    s = size / 2
    if square:
        m.box(u - s - 0.02, v - s - 0.02, h - 0.008, u + s + 0.02, v + s + 0.02, h, ("satin", "#f2f1ec"), skip="T")
        m.flat(rect(u - s, v - s, u + s, v + s), h - 0.010, "lamp_soft", up=False)
    else:
        m.cyl((u, v, h - 0.008), (u, v, h), s + 0.015, ("satin", "#f2f1ec"), 16, caps=True)
        m.cyl((u, v, h - 0.010), (u, v, h - 0.009), s, "lamp_soft", 16, caps=True)
    if light:
        B.light("down", (u, v, h - 0.06), lm, k)


def pipe_run(B, pts, r=0.02, surf=("powder", "#dcd8cc"), hangers=None):
    """A conduit under the ceiling, with straps."""
    B.m.tube(pts, r, surf, 6)


def cable_tray(B, a, b, w=0.3, surf=("powder", "#d5d2c6"), rung=0.3, h=0.08):
    m = B.m
    d, n, L = along(a[:2], b[:2])
    for sg in (-1, 1):
        o = (n[0] * w / 2 * sg, n[1] * w / 2 * sg)
        m.bar((a[0] + o[0], a[1] + o[1], a[2]), (b[0] + o[0], b[1] + o[1], b[2]), 0.02, h, surf)
    k = int(L / rung)
    for i in range(k + 1):
        s = L * i / k
        c = (a[0] + d[0] * s, a[1] + d[1] * s)
        m.bar((c[0] - n[0] * w / 2, c[1] - n[1] * w / 2, a[2] - h * 0.3), (c[0] + n[0] * w / 2, c[1] + n[1] * w / 2, a[2] - h * 0.3), 0.03, 0.02, surf, caps=False)


# ------------------------------------------------------------------------------------------------------------ floors
def floor(B, ring, h, surf, holes=(), grain=None):
    B.m.flat(ring, h, surf, True, holes, grain)


def bands(B, u0, v0, u1, v1, h, stripes, across="v", base=None):
    """A floor laid in bands. stripes: [(width, surface), ...] repeated from the low end; across: axis the widths run along."""
    m = B.m
    a, b = (v0, v1) if across == "v" else (u0, u1)
    x, i = a, 0
    while x < b - 1e-6:
        w, s = stripes[i % len(stripes)]
        y = min(b, x + w)
        m.flat(rect(u0, x, u1, y) if across == "v" else rect(x, v0, y, v1), h, s)
        x, i = y, i + 1
