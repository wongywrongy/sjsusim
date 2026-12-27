"""Smooth outlines from few numbers, and the car body as a set of cross-sections. Plain Python and numpy, no bpy:
the outline sheet and the Blender loft both use this file, so the approved outline is the one that gets built.

A path is a list of nodes (u, z, r, b). r: how far the corner at this node is rounded, in meters along both sides.
b: how much the stretch to the NEXT node bows outward at its middle. Both become cubic Bezier pieces with matching
tangents, so there is no wiggle between nodes and no visible corner.
Axes: u from the front bumper to the rear, z up from the ground, half widths to the side. Meters.
"""
import math

import numpy as np


def _cut(c, a, b):
    """The part of a cubic between parameters a and b."""
    def at(t0, t1, t2):
        l1 = [(1 - t0) * c[i] + t0 * c[i + 1] for i in range(3)]
        l2 = [(1 - t1) * l1[i] + t1 * l1[i + 1] for i in range(2)]
        return (1 - t2) * l2[0] + t2 * l2[1]
    return np.array([at(a, a, a), at(a, a, b), at(a, b, b), at(b, b, b)])


def _unit(v):
    return v / max(float(np.hypot(*v)), 1e-9)


def beziers(nodes, closed=False, hold=0.62):
    """Cubic pieces (n, 4, 2) of a path."""
    n = [tuple(p) + (0.0,) * (4 - len(p)) for p in nodes]
    k = len(n)
    segs = []
    for i in range(k if closed else k - 1):
        a, b = np.array(n[i][:2], float), np.array(n[(i + 1) % k][:2], float)
        d = b - a
        out = np.array([-d[1], d[0]]) / max(float(np.hypot(*d)), 1e-9) * (4 / 3 * n[i][3])
        segs.append(np.array([a, a + d / 3 + out, b - d / 3 + out, b]))
    size = [float(np.hypot(*(s[3] - s[0]))) for s in segs]
    span = []
    for i, s in enumerate(segs):
        r0 = n[i][2] if closed or i else 0
        r1 = n[(i + 1) % k][2] if closed or i < len(segs) - 1 else 0
        t0, t1 = r0 / size[i], r1 / size[i]
        if t0 + t1 > 0.98:
            t0, t1 = t0 * 0.98 / (t0 + t1), t1 * 0.98 / (t0 + t1)
        span.append((t0, 1 - t1))
    mid = [_cut(s, *t) for s, t in zip(segs, span)]
    out = []
    for i, m in enumerate(mid):
        out.append(m)
        if i == len(mid) - 1 and not closed:
            break
        q = mid[(i + 1) % len(mid)]
        a, b = m[3], q[0]
        if np.hypot(*(b - a)) < 1e-6:
            continue
        corner = np.array(n[(i + 1) % k][:2], float)
        da, db = _unit(m[3] - m[2]), _unit(q[1] - q[0])
        out.append(np.array([a, a + da * hold * np.hypot(*(corner - a)), b - db * hold * np.hypot(*(b - corner)), b]))
    return np.array(out)


def points(bz, per=24):
    t = np.linspace(0, 1, per, endpoint=False)[:, None]
    p = [((1 - t) ** 3) * c[0] + 3 * t * (1 - t) ** 2 * c[1] + 3 * t * t * (1 - t) * c[2] + t ** 3 * c[3] for c in bz]
    return np.concatenate(p + [bz[-1][3][None]])


def height_at(pts, u, top=True):
    """Highest (or lowest) z of a polyline at each u."""
    u = np.asarray(u, float)
    best = np.full(u.shape, -9.0 if top else 9.0)
    for a, b in zip(pts[:-1], pts[1:]):
        lo, hi = sorted((a[0], b[0]))
        m = (u >= lo - 1e-9) & (u <= hi + 1e-9)
        if not m.any():
            continue
        f = (u[m] - a[0]) / (b[0] - a[0]) if abs(b[0] - a[0]) > 1e-9 else np.zeros(m.sum())
        z = a[1] + np.clip(f, 0, 1) * (b[1] - a[1])
        best[m] = np.maximum(best[m], z) if top else np.minimum(best[m], z)
    return best


class Body:
    """One car: side curves fitted to its dimensions, and a cross-section at every station."""

    def __init__(self, c):
        self.c, d = c, c["dims"]
        self.L, self.W, self.H, self.wb, self.fo = d["length"], d["width"], d["height"], d["wheelbase"], d["front"]
        self.ro = round(self.L - self.wb - self.fo, 3)
        self.axles = (self.fo, self.fo + self.wb)
        self.tires = d["tire"] if isinstance(d["tire"], tuple) else (d["tire"], d["tire"])
        self.body_len = d.get("body", self.L)       # without a spare wheel on the back
        upper = [list(p) + [0] * (4 - len(p)) for p in c["upper"]]
        # The nodes sit a little outside the rounded curve. Two small stretches bring it to the exact length and height.
        roof = c.get("roof_z", self.H)
        for _ in range(4):
            p = points(beziers(upper))
            a, b, top = p[:, 0].min(), p[:, 0].max(), p[:, 1].max()
            cowl = c["cowl_z"]
            for q in upper:
                q[0] = (q[0] - a) * self.body_len / (b - a)
                if q[1] > cowl:
                    q[1] = cowl + (q[1] - cowl) * (roof - cowl) / (top - cowl)
        self.upper_nodes = [[round(v, 4) for v in q] for q in upper]
        first = self.upper_nodes[0]
        gc, ra, rb = d["clearance"], self.tires[0] / 2, self.tires[1] / 2
        u = [[self.axles[1] + rb + 0.10, c.get("rear_low", gc + 0.04), 0.10, 0], [self.axles[1] - rb - 0.05, gc, 0.10, 0], [self.axles[0] + ra + 0.05, gc, 0.10, 0], [self.axles[0] - ra - 0.02, min(c.get("front_low", gc + 0.03), first[1]), 0.08, 0]]
        self.loop = beziers(self.upper_nodes + u, closed=True)      # the whole side outline in one closed path
        self.loop_pts = points(self.loop)
        p = self.loop_pts[:-1]
        i, j = int(p[:, 0].argmin()), int(p[:, 0].argmax())
        self.upper_pts = p[i:j + 1] if i < j else np.concatenate([p[i:], p[:j + 1]])
        self.under_pts = p[j:i + 1] if j < i else np.concatenate([p[j:], p[:i + 1]])
        self.belt = beziers(c["belt"])
        self.belt_pts = points(self.belt)
        s = c["section"]
        w = self.W / 2 - max(s["flare"])
        nt, tt = s["taper"]
        self.plan = beziers([(0, w * nt, 0), (0.42, w * 0.985, 0.36, 0.0), (self.fo + 0.5, w, 0.3), (self.L - self.ro - 0.2, w, 0.3), (self.L - 0.40, w * 0.985, 0.34), (self.L, w * tt, 0)])
        self.plan_pts = points(self.plan)

    def arch(self, i):
        """The wheel opening, a closed path around axle i."""
        r, g, x = self.tires[i] / 2, self.c.get("arch_gap", 0.035), self.axles[i]
        o = r + g
        if self.c.get("arch") == "square":
            nodes = [(x - o - 0.03, -0.05), (x - o - 0.03, r * 1.1, 0.08), (x - o * 0.80, r + o, 0.13), (x + o * 0.80, r + o, 0.13), (x + o + 0.03, r * 1.1, 0.08), (x + o + 0.03, -0.05)]
            return beziers(nodes, closed=True)
        k = 0.5523 * o
        c = np.array
        return np.array([[c([x - o, r]), c([x - o, r + k]), c([x - k, r + o]), c([x, r + o])], [c([x, r + o]), c([x + k, r + o]), c([x + o, r + k]), c([x + o, r])],
                         [c([x + o, r]), c([x + o, r * 0.6]), c([x + o, 0.2]), c([x + o, -0.05])], [c([x + o, -0.05]), c([x + o / 3, -0.05]), c([x - o / 3, -0.05]), c([x - o, -0.05])],
                         [c([x - o, -0.05]), c([x - o, 0.2]), c([x - o, r * 0.6]), c([x - o, r])]])

    def flare(self, u):
        f, s = self.c["section"]["flare"], 0
        for i in (0, 1):
            t = np.clip(np.abs(u - self.axles[i]) / (self.tires[i] * 0.5 + (0.45 if i else 0.36)), 0, 1)
            s = s + f[i] * (1 - t * t) ** 2
        return s

    def section(self, u, z):
        """Half width of the car at station u and heights z, without mirrors and wheels; 0 where there is no body."""
        s = self.c["section"]
        z = np.asarray(z, float)
        top, low = float(height_at(self.upper_pts, [u])[0]), float(height_at(self.under_pts, [u], False)[0])
        inside = self.belt_pts[0, 0] < u < self.belt_pts[-1, 0]
        belt = float(height_at(self.belt_pts, [u])[0]) if inside else top
        cabin = inside and top > belt + 0.01
        side = belt if cabin else top
        w = float(np.interp(u, self.plan_pts[:, 0], self.plan_pts[:, 1]))
        zw = min(s["zw"], low + (side - low) * 0.75)
        near = float(self.flare(u)) / max(max(s["flare"]), 1e-6)
        fl = float(self.flare(u)) * np.exp(-((np.maximum(z - s["zf"], 0) / 0.24) ** 2))       # full width down to the tire, fading out above
        out = np.zeros_like(z)
        # below the widest height: tucked in toward the sill
        a = (z >= low) & (z <= zw)
        t = (zw - z[a]) / max(zw - low, 1e-6)
        out[a] = (w - s["tuck"] * (1 - 0.6 * min(near, 1)) * t ** 2) * np.clip(1 - t ** 9, 0, 1) ** (1 / 9)
        # up to the shoulder; where there is no cabin the hood or deck closes it with a crown
        b = (z > zw) & (z <= side)
        t = (z[b] - zw) / max(side - zw, 1e-6)
        out[b] = w - s["turn"] * t ** 2
        if not cabin:
            out[b] *= np.clip(1 - t ** s["hood_n"], 0, 1) ** (1 / s["hood_n"])
        out = np.where(out > 0, out + fl, 0)
        if cabin:
            g = z > side
            g &= z <= top
            t = (z[g] - side) / (top - side)
            lean = s["lean"] * (z[g] - side)
            n = s["roof_n"]
            out[g] = np.maximum((w - s["turn"] - s["shelf"] - lean) * np.clip(1 - t ** n, 0, 1) ** (1 / n), 0)
        return out

    def end(self, rear, dz=0.004):
        """The outline seen straight from one end, as (z, half width): that half of the body, with the cabin above it."""
        z = np.arange(0, self.H + 0.02, dz)
        half = self.axles[0] + self.wb / 2
        hw = np.zeros_like(z)
        for u in np.arange(0.01, self.body_len, 0.03):
            h = self.section(u, z)
            mine = (u >= half) == bool(rear)
            if not mine:
                b = float(height_at(self.belt_pts, [u])[0]) if self.belt_pts[0, 0] < u < self.belt_pts[-1, 0] else 9
                h = np.where(z > b + 0.02, h, 0)
            hw = np.maximum(hw, h)
        return z, hw

    def end_outline(self, rear):
        """The body in end(), smoothed over 2 cm so the steps between single stations disappear: heights, half widths."""
        z, hw = self.end(rear)
        z, hw = z[hw > 0], hw[hw > 0]
        ker = np.hanning(9)
        f = np.convolve(np.pad(hw, 4, mode="edge"), ker / ker.sum(), "valid")
        keep = (np.arange(len(z)) < 8) | (np.arange(len(z)) > len(z) - 14)
        return z, np.where(keep, hw, f)

    def end_parts(self, rear):
        """Everything besides the body in the front or rear view, for the +y side: closed Bezier paths in (y, z)."""
        d, s, i, out = self.c["dims"], self.c["section"], int(bool(rear)), {}
        r, tw = self.tires[i] / 2, d["tire_width"]
        tw = tw[i] if isinstance(tw, tuple) else tw
        face = self.W / 2 - max(s["flare"]) + s["flare"][i] - 0.012       # flush with the fender
        out["tire"] = beziers([(face - tw, 0.0, 0.03), (face - tw, 2 * r, 0.03), (face, 2 * r, 0.03), (face, 0.0, 0.03)], closed=True)
        big = d["mirror"]
        mz, h = self.belt_pts[0, 1] + 0.10, 0.065 * big
        inner = float(self.section(self.belt_pts[0, 0] + 0.35, np.array([mz]))[0])
        o = self.W / 2 + 0.085 * (1.2 if big > 1 else 1)
        out["mirror"] = beziers([(inner - 0.03, mz - h * 0.9), (inner - 0.03, mz - h * 0.3), (o - 0.17, mz - h * 0.2, 0.02), (o - 0.16, mz + h, 0.03), (o, mz + h * 0.8, 0.04),
                                 (o - 0.01, mz - h * 0.8, 0.04), (o - 0.15, mz - h, 0.03)], closed=True)
        if rear:
            low = float(self.end_outline(True)[0][0]) - 0.012
            for n, x in enumerate(self.c.get("exhaust", [])):
                k = 0.05 * 0.5523
                q = 0.05
                a = np.array
                out["exhaust%d" % n] = np.array([[a([x + q, low]), a([x + q, low + k]), a([x + k, low + q]), a([x, low + q])], [a([x, low + q]), a([x - k, low + q]), a([x - q, low + k]), a([x - q, low])],
                                                 [a([x - q, low]), a([x - q, low - k]), a([x - k, low - q]), a([x, low - q])], [a([x, low - q]), a([x + k, low - q]), a([x + q, low - k]), a([x + q, low])]])
        for e in self.c.get("extras", []):
            p = np.array([v[:2] for v in e["path"]])
            if e["what"] == "spoiler" and rear:
                lo, hi, h = p[:, 1].min() + 0.02, p[:, 1].max(), e["half"]
                out["spoiler"] = beziers([(0, lo), (0, hi), (h, hi - 0.015, 0.03), (h, lo, 0.02)], closed=True)
            if e["what"] == "rails":
                a, b, hi = e["half"][0] - 0.05, e["half"][1] - 0.05, p[:, 1].max()
                out["rail"] = beziers([(a, hi - 0.11, 0.01), (a + 0.01, hi - 0.002, 0.012), (b, hi - 0.002, 0.012), (b + 0.02, hi - 0.13, 0.01)], closed=True)
        return out
