"""Duncan Hall (w25774763): two egg-crate concrete bars on an open arcade, joined by a core.

    node tools/blender.mjs blender/landmarks/duncan_hall/build.py [-- --lod1 | --views a,b | --no-preview]

Writes duncan_hall.blend, override.json, structure.json, budgets.json and public/models/landmarks/duncan_hall{,_lod1}.glb.
Grid frame: u = toward 7th Street (59 deg), v = toward Paseo de San Carlos (329 deg), z above baseY 2.07 = arcade floor.
Measured (outline + lidar): both bars, core, east block, all roof levels, podium edges and steps on the south and west.
From photos: 12 columns 7.04 m apart, 3 fins per bay (cells 1.4, 2.1, 2.1, 1.4), 5 upper floors, slab edges, end walls.
Guessed: ground floor behind the arcade, the east block's walls, the core's slits, where exactly the paseo steps start.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402

import kit  # noqa: E402
from lib import footprint, geo, paths, scene, texgen as T  # noqa: E402
from lib.geo import WF  # noqa: E402

BID = "w25774763"
W, E = -45.47, 38.88                            # ends of the bars
N0, N1 = 11.92, 36.91                           # north bar, court face and paseo face
S0, S1 = -37.36, -13.75                         # south bar, street face and court face
COL = [W + 3.49 + 7.04 * k for k in range(12)]  # columns
FIN = (1.42, 3.52, 5.62)                        # fins after each column
SOF, PITCH, SLAB = 4.5, 4.08, 0.45              # arcade ceiling, floor height, slab edge
TOP, DECK = 26.4, 26.22                         # roof lip and roof deck
C0, C1 = 0.42, 14.18                            # the core between two column lines
EB = (14.18, 32.5)                              # the low east block
FL = 0.05                                       # arcade floor, just over the measured ground
PW, PE, PS, PN = -49.5, 38.9, -40.6, 40.9       # podium edges (steps, plaza, court and roofs from the 2026 city aerial)
BS = (-8.4, 16.0, -43.2)                        # landing in front of the south lobby, steps on three sides
NST = (0.4, 13.9)                               # paseo steps
COURT = (-45.0, -6.8, 6.0)                      # west edge of the court floor and its steps
BED = (-39.8, -4.8, -9.0, 8.3)                  # lawn in the court
PLAZA = (-14.6, 21.6, -52.3, -43.9)             # paved forecourt on San Salvador Street
PLANTERS = (-7.05, 0.0, 7.05, 14.1)             # square planters with a lamp cluster each, at v = -48.7
STREET, PASEO = -0.5, -0.95                     # ground at the foot of the steps
PASS = (-20.6, -6.6)                            # open passage through both bars
LOBBY = (-6.6, 14.4)
ROOM = (-38.4, 31.8)                            # closed ground floor, west and east end
VARIANTS = 8


# ------------------------------------------------------------------------------------------------ materials
def glass_atlas():
    """8 window panes side by side: dark glass, some with blinds part way down."""
    w, h = 1024, 256
    img = np.zeros((h, w, 3))
    rng = np.random.default_rng(7)
    k = w // VARIANTS
    for i, blind in enumerate((0, 0, 0.42, 0, 1.0, 0, 0.7, 0.2)):
        tone = np.array(T.rgb(("#1a2027", "#20272e", "#1c2229", "#171c22")[i % 4]))
        pane = np.repeat(np.repeat(tone[None, None, :], h, 0), k, 1) * (1.0 + 0.10 * np.linspace(1, -1, h)[:, None, None])
        n = int(h * blind)
        if n:
            y = np.arange(n)
            slat = (0.86 + 0.14 * ((y % 6) > 1))[:, None, None]
            pane[:n] = np.array(T.rgb("#77756b"))[None, None, :] * slat * rng.uniform(0.75, 1.0)
        img[:, i * k:(i + 1) * k] = pane
    return T.TexSet(img, np.zeros((h, w)), 0.1, (1.0, 1.0))


def ribbed(size, meters, lines, light, dark):
    U, V = T.grid(size)
    x = (U * lines) % 1.0
    m = T.smoothstep(0.0, 0.1, x) * (1.0 - T.smoothstep(0.72, 0.82, x))
    img = np.array(T.rgb(dark))[None, None, :] * (1 - m[..., None]) + np.array(T.rgb(light))[None, None, :] * m[..., None]
    return T.TexSet(img * (0.95 + 0.1 * T.value_noise(size, (6, 3), 5))[..., None], np.zeros(U.shape), 0.5, meters)


def specs():
    white = T.concrete(1024, 4.0, "#dfddd5", 4, mottle=0.05, pits=0.25)
    panel = T.concrete(1024, (6.0, 4.08), "#d6d3c9", 11, mottle=0.05, pits=0.2, joints=(1.5, 0.68), joint_width=0.012)
    pave = T.tiles(512, 10, 20, (0.295, 0.145), 0.005, ("#867b70", "#8d8072", "#7f756b", "#938878"), "#7a7168", 5, offset=0.5, tone=0.05)
    step = T.concrete(512, 3.0, "#a9a59a", 9, mottle=0.09, pits=0.4, joints=(1.5, 3.0), joint_width=0.012)
    inner = T.concrete(512, 4.0, "#978f80", 14, mottle=0.05, pits=0.1, joints=(1.33, 2.0), joint_width=0.012)
    return {
        "white": dict(tex=white, rough=0.86, normal=1.0),
        "panel": dict(tex=panel, rough=0.86, normal=1.0),
        "glass": dict(tex=glass_atlas(), rough=0.1, metal=0.55),
        "frame": dict(color="#8d9291", rough=0.45, metal=0.6),
        "navy": dict(color="#232a35", rough=0.55, far="glass"),
        "paving": dict(tex=pave, rough=0.85, normal=0.7, far="step"),
        "step": dict(tex=step, rough=0.9, normal=0.8),
        "inner": dict(tex=inner, rough=0.9, far="step"),
        "roof": dict(tex=T.gravel(512, 4.0, "#bfbdb4", 8), rough=0.95, far="step"),
        "louver": dict(tex=ribbed(512, (2.4, 2.4), 12, "#c3c4be", "#7f837f"), rough=0.55, metal=0.2, far="panel"),
        "rail": dict(color="#23272a", rough=0.5, metal=0.4),
        "steel": dict(color="#c4c8c7", rough=0.45, metal=0.5, far="panel"),
    }


# ------------------------------------------------------------------------------------------------- facades
class Face:
    """A long facade: along u at v = vf, looking toward sgn (+1 north, -1 south). d is depth, 0 at the outer face."""

    def __init__(self, m, vf, sgn):
        self.m, self.vf, self.sgn = m, vf, sgn
        self.n = (0, sgn, 0)

    def box(self, u0, u1, d0, d1, z0, z1, mat, skip=""):
        """d0 = front, d1 = back. The back is never drawn. skip W E T B F."""
        a, b = self.vf - self.sgn * d0, self.vf - self.sgn * d1
        s = "".join(c for c in skip if c in "WETB") + ("S" if self.sgn > 0 else "N")
        if "F" in skip:
            s += "N" if self.sgn > 0 else "S"
        self.m.box(u0, u1, min(a, b), max(a, b), z0, z1, mat, skip=s)

    def quad(self, u0, u1, d, z0, z1, mat, uv=None):
        v = self.vf - self.sgn * d
        pts = [(u0, v, z0), (u1, v, z0), (u1, v, z1), (u0, v, z1)]
        if self.sgn > 0:                               # seen from the north u runs right to left
            pts = [pts[1], pts[0], pts[3], pts[2]]
        self.m.poly(pts, mat, self.n, uv=uv)


def pane(rng):
    i = int(rng.integers(0, VARIANTS)) if rng.random() < 0.35 else int(rng.choice([0, 1, 3, 5]))
    e = 0.004
    return [(i / VARIANTS + e, 0.004), ((i + 1) / VARIANTS - e, 0.004), ((i + 1) / VARIANTS - e, 0.996), (i / VARIANTS + e, 0.996)]


def eggcrate(m, vf, sgn, u0, u1, seed, end0=True, end1=True):
    """Columns, fins, slab edges and glass of the five upper floors between u0 and u1."""
    f = Face(m, vf, sgn)
    rng = np.random.default_rng(seed)
    cols = [c for c in COL if u0 - 0.3 < c < u1 + 0.3]
    fins = [c + d for c in [COL[0] - 7.04] + COL for d in FIN if u0 + 0.5 < c + d < u1 - 0.5]
    top5 = SOF + 5 * PITCH
    for k in range(6):                                   # slab edges; the last one carries the parapet band
        z = SOF + k * PITCH
        f.box(u0, u1, 0.03, 1.06, z, TOP if k == 5 else z + SLAB, "white", skip="WE" + ("T" if k == 5 else ""))
        if k and not m.lod:                              # the ceiling steps down behind the slab edge
            f.box(u0, u1, 0.42, 1.0, z - 0.17, z + 0.02, "white", skip="WET")
    for c in cols:
        f.box(c - 0.21, c + 0.21, 0.0, 1.03, SOF + 0.01, TOP - 0.01, "white", skip="TB")
    for c in fins:
        f.box(c - 0.075, c + 0.075, 0.10, 1.03, SOF + 0.2, top5 + 0.1, "white", skip="TB")
    lines = sorted([(c, 0.21) for c in cols] + [(c, 0.075) for c in fins] + [(u0, 0.35 if end0 else 0.0), (u1, 0.35 if end1 else 0.0)])
    for (a, ha), (b, hb) in zip(lines, lines[1:]):
        a, b = a + ha, b - hb
        if b - a < 0.3:
            continue
        for k in range(5):
            z0, z1 = SOF + SLAB + k * PITCH, SOF + (k + 1) * PITCH
            f.quad(a - 0.02, b + 0.02, 1.0, z0 - 0.02, z1 + 0.02, "glass", uv=pane(rng))
            if m.lod:
                continue
            zt = z1 - 0.17
            for x in (a + 0.03, b - 0.03) + ((a + (b - a) * 0.3,) if b - a > 1.8 else ()):
                f.box(x - 0.03, x + 0.03, 0.94, 0.99, z0, zt, "frame", skip="TB")
            zr = z0 + 1.45
            f.box(a, b, 0.935, 0.99, zr - 0.035, zr + 0.035, "frame", skip="WE")
            f.box(a, b, 0.935, 0.99, z0, z0 + 0.06, "frame", skip="WEB")


def end_wall(m, u, sgn, v0, v1):
    """Blank panels with one stack of dark windows in the middle."""
    wf = WF((u, v0), (u, v1)) if sgn > 0 else WF((u, v1), (u, v0))
    mid, w = wf.L / 2, 1.9
    if m.lod:
        m.poly([wf.P(0, SOF), wf.P(wf.L, SOF), wf.P(wf.L, TOP), wf.P(0, TOP)], "panel", wf.n3())
        for k in range(5):
            z = SOF + SLAB + k * PITCH + 0.05
            m.poly([wf.P(mid - w / 2, z, 0.05), wf.P(mid + w / 2, z, 0.05), wf.P(mid + w / 2, z + 3.5, 0.05), wf.P(mid - w / 2, z + 3.5, 0.05)], "glass", wf.n3(), uv=pane(np.random.default_rng(k)))
        return
    z = SOF
    for k in range(5):
        z0 = SOF + SLAB + k * PITCH + 0.05
        m.wall(wf, z, z0 + 3.5 + (TOP - z0 - 3.5 if k == 4 else 0.0), "panel",
               [geo.Op(mid, w, z0, z0 + 3.5, depth=0.35, fill="none", reveal="white")])
        z = z0 + 3.5
        m.poly([wf.P(mid - w / 2, z0, -0.35), wf.P(mid + w / 2, z0, -0.35), wf.P(mid + w / 2, z0 + 3.5, -0.35), wf.P(mid - w / 2, z0 + 3.5, -0.35)],
               "glass", wf.n3(), uv=pane(np.random.default_rng(k + 40)))
        for s0, s1, a, b in ((mid - w / 2, mid - w / 2 + 0.06, z0, z0 + 3.5), (mid + w / 2 - 0.06, mid + w / 2, z0, z0 + 3.5),
                             (mid - 0.03, mid + 0.03, z0, z0 + 3.5), (mid - w / 2, mid + w / 2, z0 + 1.42, z0 + 1.49)):
            m.wbox(wf, s0, s1, -0.34, -0.28, a, b, "frame", skip="K")


def bar(m, v0, v1, seed):
    """One of the two long blocks from the arcade ceiling up."""
    south, north = (v0, -1), (v1, 1)
    court = north if v0 < 0 else south
    street = south if v0 < 0 else north
    eggcrate(m, street[0], street[1], W, E, seed)
    eggcrate(m, court[0], court[1], W, C0 - 0.1, seed + 1, end1=False)
    eggcrate(m, court[0], court[1], C1 + 0.1, E, seed + 2, end0=False)
    end_wall(m, W, -1, v0, v1)
    end_wall(m, E, 1, v0, v1)
    for u, s in ((W, 1), (E, -1)):                      # inner side of the end walls, seen past the first fin
        for vf, sg in (street, court):
            m.box(min(u, u + s * 0.35), max(u, u + s * 0.35), min(vf, vf - sg * 1.05), max(vf, vf - sg * 1.05), SOF, TOP - 0.01, "white",
                  skip="TB" + ("W" if s > 0 else "E") + ("S" if sg > 0 else "N"))
    m.poly([(W + .01, v0 + .05, SOF + 0.004), (W + .01, v1 - .05, SOF + 0.004), (E - .01, v1 - .05, SOF + 0.004), (E - .01, v0 + .05, SOF + 0.004)], "inner", (0, 0, -1))
    lip = 0.35
    m.poly([(W + lip, v0 + lip, DECK), (E - lip, v0 + lip, DECK), (E - lip, v1 - lip, DECK), (W + lip, v1 - lip, DECK)], "roof", (0, 0, 1))
    for a in ((W, E, v0, v0 + lip), (W, E, v1 - lip, v1), (W, W + lip, v0 + lip, v1 - lip), (E - lip, E, v0 + lip, v1 - lip)):
        m.poly([(a[0], a[2], TOP), (a[1], a[2], TOP), (a[1], a[3], TOP), (a[0], a[3], TOP)], "white", (0, 0, 1))
    if not m.lod:
        for wf in (WF((E - lip, v0 + lip), (W + lip, v0 + lip)), WF((W + lip, v1 - lip), (E - lip, v1 - lip)),
                   WF((W + lip, v0 + lip), (W + lip, v1 - lip)), WF((E - lip, v1 - lip), (E - lip, v0 + lip))):
            m.poly([wf.P(0, DECK), wf.P(wf.L, DECK), wf.P(wf.L, TOP), wf.P(0, TOP)], "white", wf.n3())


# ------------------------------------------------------------------------------------------ the open ground floor
def glazing(m, p, q, z0, z1, doors=()):
    """Lobby glass in aluminium with double doors centered at the given distances from p."""
    wf = WF(p, q)
    rng = np.random.default_rng(int(abs(p[0] * 7 + p[1] * 3)))
    n = max(1, round(wf.L / 1.75))
    for i in range(n):
        s0, s1 = wf.L * i / n, wf.L * (i + 1) / n
        m.poly([wf.P(s0, z0), wf.P(s1, z0), wf.P(s1, z1), wf.P(s0, z1)], "glass", wf.n3(), uv=[(c[0] * 0.98 % 1 / VARIANTS + (0 if rng.random() < .5 else 1) / VARIANTS + .002, c[1]) for c in ((0, 0), (.95, 0), (.95, 1), (0, 1))])
    if m.lod:
        return
    for i in range(n + 1):
        s = min(max(wf.L * i / n, 0.04), wf.L - 0.04)
        if any(abs(s - d) < 0.95 for d in doors):
            continue
        m.wbox(wf, s - 0.04, s + 0.04, 0.0, 0.10, z0, z1, "frame", skip="KTB")
    m.wbox(wf, 0, wf.L, 0.0, 0.11, 2.42 + z0, 2.52 + z0, "frame", skip="K")
    m.wbox(wf, 0, wf.L, 0.0, 0.11, z0, z0 + 0.14, "frame", skip="KB")
    for d in doors:
        for a, b in ((d - 1.0, d - 0.93), (d - 0.05, d + 0.05), (d + 0.93, d + 1.0)):
            m.wbox(wf, a, b, 0.0, 0.14, z0, z0 + 2.5, "frame", skip="KTB")
        m.wbox(wf, d - 1.0, d + 1.0, 0.0, 0.13, z0, z0 + 0.28, "frame", skip="KB")
        for s in (d - 0.13, d + 0.13):
            m.wbox(wf, s - 0.015, s + 0.015, 0.13, 0.18, z0 + 0.85, z0 + 1.35, "steel")


def ground_floor(m, v0, v1):
    street = -1 if v0 < 0 else 1
    a, b = v0 + 5.5, v1 - 5.5                           # the closed rooms stand back 5.5 m on both sides
    for vf, sg in ((v0, 1), (v1, -1)):                  # face columns: white front, navy flanks
        for c in COL:
            x = vf + sg * 0.02
            lo, hi = min(x, x + sg * 0.12), max(x, x + sg * 0.12)
            m.box(c - 0.21, c + 0.21, lo, hi, FL - 0.1, SOF + 0.1, "white", skip="TB")
            lo, hi = min(x + sg * 0.12, x + sg * 1.15), max(x + sg * 0.12, x + sg * 1.15)
            m.box(c - 0.2, c + 0.2, lo, hi, FL - 0.1, SOF + 0.1, "navy", skip="TB" + ("S" if sg > 0 else "N"))
    for c in COL[3:7]:                                  # inner columns of the passage and lobby
        for v in (a + 2.3, b - 2.3):
            if PASS[0] < c < PASS[1] - 0.5:
                m.box(c - 0.25, c + 0.25, v - 0.45, v + 0.45, FL - 0.1, SOF + 0.1, "navy", skip="TB")
    z1 = SOF + 0.02
    # rooms west of the passage, lobby, rooms east of it
    m.prism([(ROOM[0], a), (PASS[0], a), (PASS[0], b), (ROOM[0], b)], FL - 0.1, z1, "inner", skip=(1,))
    m.prism([(LOBBY[1], a), (ROOM[1], a), (ROOM[1], b), (LOBBY[1], b)], FL - 0.1, z1, "inner", skip=(3,))
    glazing(m, (LOBBY[0], a), (LOBBY[1], a), FL, z1, doors=(3.5,))
    glazing(m, (LOBBY[1], b), (LOBBY[0], b), FL, z1, doors=(LOBBY[1] - LOBBY[0] - 3.5,))
    glazing(m, (LOBBY[0], b), (LOBBY[0], a), FL, z1, doors=((b - a) / 2,))
    glazing(m, (PASS[0], a), (PASS[0], b), FL, z1, doors=((b - a) / 2,))
    if m.lod:
        return
    for vf, n in ((a, -1), (b, 1)):                     # service doors in the plain walls
        for u in (-32.0, 25.0):
            wf = WF((u - 1, vf), (u + 1, vf)) if n < 0 else WF((u + 1, vf), (u - 1, vf))
            m.wbox(wf, 0.0, 2.0, -0.02, 0.05, FL, FL + 2.25, "navy", skip="KB")
            m.wbox(wf, 0.98, 1.02, 0.05, 0.06, FL, FL + 2.2, "frame", skip="KB")
    for c in COL[:-1]:                                  # square lamps in the arcade ceiling
        for v in (v0 + 3.2, v1 - 3.2):
            m.box(c + 3.0, c + 4.0, v - 0.3, v + 0.3, SOF - 0.03, SOF + 0.03, "steel", skip="T")


# ----------------------------------------------------------------------------------------------- core and roofs
def core(m):
    for u, wf in ((C0, WF((C0, N0 + .5), (C0, S1 - .5))), (C1, WF((C1, S1 - .5), (C1, N0 + .5)))):
        east = u == C1
        L, zt = wf.L, 31.6
        ops = []
        for s in ((L * 0.28, L * 0.5, L * 0.72)):
            for k in range(5):
                z0 = SOF + SLAB + k * PITCH + 0.3
                if east and z0 < 9:
                    continue
                ops.append((s, z0))
        m.poly([wf.P(0, SOF), wf.P(L, SOF), wf.P(L, zt), wf.P(0, zt)], "panel", wf.n3())
        for s, z0 in ops:                                # dark slits with a concrete frame
            m.poly([wf.P(s - .55, z0, .03), wf.P(s + .55, z0, .03), wf.P(s + .55, z0 + 3.0, .03), wf.P(s - .55, z0 + 3.0, .03)], "glass", wf.n3(), uv=pane(np.random.default_rng(3)))
            if not m.lod:
                for a, b in ((s - .7, s - .55), (s + .55, s + .7)):
                    m.wbox(wf, a, b, 0.0, 0.28, z0 - .15, z0 + 3.15, "white", skip="K")
                m.wbox(wf, s - .55, s + .55, 0.0, 0.26, z0 + 3.0, z0 + 3.13, "white", skip="KLR")
                m.wbox(wf, s - .55, s + .55, 0.0, 0.26, z0 - .13, z0, "white", skip="KLR")
                m.wbox(wf, s - .55, s + .55, 0.03, 0.08, z0 + 1.2, z0 + 1.27, "frame", skip="KLR")
    # ground floor of the core: glass toward the court
    glazing(m, (C0 + 0.02, N0 + 5.4), (C0 + 0.02, S1 - 5.4), FL, SOF + 0.02, doors=((N0 - S1) / 2 + 5.4,))
    for z0, z1, r, mat in ((TOP - 0.3, 30.5, (C0, C1, N0 - .5, 20.4), "panel"), (TOP - 0.3, 31.3, (C0, C1, -21.8, S1 + .5), "panel"),
                           (31.5, 34.2, (1.25, 12.9, S1 + .3, N0 - .1), "louver")):
        m.box(r[0], r[1], r[2], r[3], z0, z1, mat, skip="B", top="roof")
    m.box(C0, C1, S1 - .5, N0 + .5, 31.0, 31.6, "panel", skip="B", top="roof")


def roofs(m):
    # south bar: screened plant rooms (levels from lidar)
    for u0, u1, v0, v1, z, mat in ((-42.1, C0, -27.6, -17.0, 29.75, "louver"), (C1, 36.2, -27.6, -17.0, 30.0, "louver"), (C0, C1, -27.6, -21.9, 29.6, "louver"),
                                   (15.0, 35.3, -34.9, -27.62, 30.1, "louver"), (-4.0, 11.6, -34.7, -27.62, 30.6, "steel"), (-42.1, -31.2, -34.3, -27.62, 29.0, "panel"),
                                   (31.6, 35.5, -23.9, -21.2, 32.1, "panel"), (-34.0, -28.0, -25.5, -20.0, 30.9, "panel"), (-20.0, -15.6, -24.5, -17.6, 31.6, "panel"),
                                   (18.0, 26.0, -26.5, -22.5, 31.7, "panel")):
        m.box(u0, u1, v0, v1, DECK - 0.02, z, mat, skip="B", top="roof")
    m.box(-31.1, -3.1, -34.4, -34.25, DECK - 0.02, 29.0, "louver", skip="B")
    for u in (-24.5, -12.0):
        m.box(u - 2.5, u + 2.5, -32.8, -29.0, DECK - 0.02, 27.9, "panel", skip="B")
    m.box(30.2, 35.7, 19.5, 22.5, DECK - 0.02, 29.6, "panel", skip="B", top="roof")   # stair head, north bar
    m.box(-40.2, 32.7, 20.6, 30.0, DECK - 0.02, DECK + 0.6, "panel", skip="B", top="inner")          # raised plant deck, north bar
    if m.lod:
        return
    for u0, v0, n, du in [(15.2, -34.7, 10, 2.0), (15.2, -33.05, 10, 2.0), (29.2, -31.4, 3, 2.0)]:   # dark roof panels, south-east corner
        for k in range(n):
            a, b = u0 + du * k, u0 + du * (k + 1) - 0.14
            m.poly([(a, v0, 30.13), (b, v0, 30.13), (b, v0 + 1.5, 30.13), (a, v0 + 1.5, 30.13)], "glass", (0, 0, 1), uv=[(.005, .01), (.12, .01), (.12, .99), (.005, .99)])
    for k in range(9):                                  # greenhouse ribs
        m.box(-4.0 + 1.94 * k - .04, -4.0 + 1.94 * k + .04, -34.72, -27.6, DECK, 30.68, "frame", skip="B")
    rng = np.random.default_rng(31)
    for u0, v0, n in ((-22.0, 26.4, 11), (2.0, 24.6, 14)):                                           # rows of skylights
        for k in range(n):
            m.box(u0 + 1.02 * k, u0 + 1.02 * k + 0.85, v0, v0 + 0.8, DECK + 0.55, DECK + 0.78, "navy", skip="B")
    for u0, u1, v0, v1, n in ((-39.5, -23.5, 21.3, 29.0, 22), (-22.5, -1.0, 21.3, 25.6, 18), (-10.5, -1.0, 27.6, 29.4, 6), (16.0, 31.5, 25.0, 29.2, 14)):    # air handlers and ducts
        for _ in range(n):
            u, v, a, b = rng.uniform(u0, u1), rng.uniform(v0, v1), rng.uniform(.3, 1.3), rng.uniform(.25, .7)
            a, b = (a, b) if rng.random() < .6 else (b, a)
            m.box(max(u0, u - a), min(u1, u + a), max(v0, v - b), min(v1, v + b), DECK + 0.55, DECK + rng.uniform(1.0, 2.1), ("steel", "louver", "panel")[int(rng.integers(0, 3))], skip="B")
    # north bar: the steel fence of the research deck
    u0, u1, v0, v1 = -40.1, 32.6, 20.7, 29.9
    runs = [((u0, v1), (u1, v1)), ((u0, v0), (C0 - 0.4, v0)), ((C1 + 0.4, v0), (30.1, v0)), ((u0, v0), (u0, v1)), ((u1, 22.6), (u1, v1))]
    runs += [((u, v0), (u, v1)) for u in (-32.0, -24.7, -17.5, -10.2, -3.0, 18.0, 26.5)]
    for p, q in runs:
        wf = WF(p, q)
        n = max(1, round(wf.L / 2.4))
        for i in range(n + 1):
            s = wf.L * i / n
            m.wbox(wf, max(0, s - 0.04), min(wf.L, s + 0.04), -0.04, 0.04, DECK - 0.05, 28.75, "steel", skip="TB")
        for z in (27.2, 28.0, 28.72):
            m.wbox(wf, 0, wf.L, -0.03, 0.03, z - 0.03, z + 0.03, "steel", skip="LR")


def east_block(m):
    """Lecture halls: a blank two-storey box between the bars."""
    u0, u1, v0, v1, z = EB[0], EB[1], S1 + 0.02, N0 - 0.02, 8.45
    wf = WF((u1, v0), (u1, v1))
    if m.lod:
        m.box(u0, u1, v0, v1, FL - 0.1, z, "panel", skip="WB", top="roof")
        return
    m.wall(wf, FL - 0.1, z, "panel", [geo.Op(s, 2.0, FL, FL + 2.3, depth=0.25, fill="none", reveal="white") for s in (4.5, wf.L - 4.5)])
    for s in (4.5, wf.L - 4.5):
        m.poly([wf.P(s - 1, FL, -.25), wf.P(s + 1, FL, -.25), wf.P(s + 1, FL + 2.3, -.25), wf.P(s - 1, FL + 2.3, -.25)], "navy", wf.n3())
        for x in (s - 0.12, s + 0.12):
            m.wbox(wf, x - .015, x + .015, -.25, -.18, FL + .8, FL + 1.3, "steel")
        m.wbox(wf, s - 1.6, s + 1.6, 0.0, 1.5, FL + 2.55, FL + 2.75, "white", skip="K")
    m.box(u0, u1, v0, v1, 1.0, z, "panel", skip="WEBT")
    m.box(u0, u1, v0, v1, FL - 0.1, 1.0, "panel", skip="WEBT")
    m.poly([(u0, v0, z - .2), (u1, v0, z - .2), (u1, v1, z - .2), (u0, v1, z - .2)], "roof", (0, 0, 1))
    m.box(u1 - 0.3, u1 + 0.04, v0, v1, z - 0.55, z + 0.06, "white", skip="NS")
    m.box(u1, 35.2, 4.2, N0 + 0.1, FL - 0.1, FL + 0.45, "step", skip="WB")                            # light well with a glass top
    for i in range(2):
        for k in range(5):
            a, b = u1 + .1 + 1.25 * i, 4.4 + 1.48 * k
            m.poly([(a, b, FL + .47), (a + 1.13, b, FL + .47), (a + 1.13, b + 1.36, FL + .47), (a, b + 1.36, FL + .47)], "glass", (0, 0, 1), uv=[(.005, .01), (.12, .01), (.12, .99), (.005, .99)])


# ------------------------------------------------------------------------------------------------------ podium
def steps(m, st, name, p, q, out, z0, z1, n, tread=0.36, rails=0):
    """n risers from z0 (top) down to z1, top edge p -> q (outside on the right), reaching `out` = n-1 treads."""
    wf = WF(p, q)
    h = (z0 - z1) / n
    for i in range(1, n):
        m.wbox(wf, 0, wf.L, tread * (i - 1), tread * i, z1 - 0.5, z0 - h * i, "step", skip="KB")
    m.poly([wf.P(0, z1 - .5), wf.P(wf.L, z1 - .5), wf.P(wf.L, z0), wf.P(0, z0)], "step", wf.n3())
    run = tread * (n - 1)
    a, b = wf.P(0, 0), wf.P(wf.L, 0)
    c, d = wf.P(wf.L, 0, run), wf.P(0, 0, run)
    st.floor(name, [a[:2], b[:2], c[:2], d[:2]], slope=(a[:2], z0, d[:2], z1), riser=round(h, 3))
    k = rails or max(1, round(wf.L / 5.5))
    for i in range(k + 1):                               # handrails
        s = 0.12 + (wf.L - 0.24) * i / k
        P, Q = wf.P(s, 0, -0.35), wf.P(s, 0, run + 0.25)
        kit.railing(m, P[:2], Q[:2], z0, "rail", h=0.9, rails=(0.92,), picket=0, post=9, t=0.05, z1=z1)
        st.wall(P[:2], Q[:2], z1 - 0.1, z0 + 0.9)
    return run


def tiles(m, us, vs, z, mat):
    """Flat floor in cells, mat(u, v) -> material or None; equal neighbours along u are joined."""
    for v0, v1 in zip(vs, vs[1:]):
        run = None
        for u0, u1 in list(zip(us, us[1:])) + [(us[-1], None)]:
            k = mat((u0 + u1) / 2, (v0 + v1) / 2) if u1 is not None else None
            if run and run[2] != k:
                m.poly([(run[0], v0, z), (run[1], v0, z), (run[1], v1, z), (run[0], v1, z)], run[2], (0, 0, 1))
                run = None
            if k:
                run = (run[0] if run else u0, u1, k)


def podium(m, st):
    """Floor of the arcade and the court, retaining edge, steps, railings."""
    nw = PW
    cw, cs, cn = COURT
    bu0, bu1, bv0, bv1 = BED
    ring = [(nw, PS), (BS[0], PS), (BS[0], BS[2]), (BS[1], BS[2]), (BS[1], PS), (PE, PS), (PE, PN), (nw, PN), (nw, cn), (cw, cn), (cw, cs), (nw, cs)]
    # pavers between light concrete bands on the column lines, a band around the lawn
    band = 0.0 if m.lod else 0.55
    cuts = sorted({nw, PE, cw, bu0, bu1, bu0 - .9, bu1 + .9, BS[0], BS[1]} | {c + d for c in COL + [COL[0] - 7.04] for d in (-band, band) if nw < c + d < PE})

    def floor(u, v):
        if (u < cw and cs < v < cn) or (bu0 < u < bu1 and bv0 < v < bv1):
            return None
        if bu0 - .9 < u < bu1 + .9 and bv0 - .9 < v < bv1 + .9:
            return "step"
        return "step" if any(abs(u - c) < band for c in COL + [COL[0] - 7.04]) else "paving"
    tiles(m, cuts, [PS, bv0 - .9, bv0, cs, cn, bv1, bv1 + .9, PN], FL, floor)
    m.poly([(BS[0], BS[2], FL), (BS[1], BS[2], FL), (BS[1], PS, FL), (BS[0], PS, FL)], "step", (0, 0, 1))
    for i, a in enumerate(ring):                         # edges with a light coping
        b = ring[(i + 1) % len(ring)]
        wf = WF(a, b)
        m.poly([wf.P(0, -1.7), wf.P(wf.L, -1.7), wf.P(wf.L, FL), wf.P(0, FL)], "step", wf.n3())
        if not m.lod and i not in (1, 2, 3):
            m.wbox(wf, -0.03, wf.L + 0.03, -0.35, 0.03, FL - 0.14, FL + 0.012, "step", skip="KB")
    # paseo: seven low risers with deep treads; court: toward the garage
    rn = steps(m, st, "paseo steps", (NST[1], PN), (NST[0], PN), 0, FL, PASEO, 7, tread=0.55, rails=8)
    steps(m, st, "court steps", (cw, cn), (cw, cs), 0, FL, -0.92, 6)
    # San Salvador Street: three risers around the landing
    t, h = 0.35, (FL - STREET) / 3
    for i in (1, 2):
        m.box(BS[0] - t * i, BS[1] + t * i, BS[2] - t * i, PS, STREET - 0.5, FL - h * i, "step", skip="NB")
    r = 2 * t
    st.floor("south steps", (BS[0], BS[1], BS[2] - r, BS[2]), slope=((0, BS[2]), FL, (0, BS[2] - r), STREET), riser=round(h, 3))
    st.floor("south steps, west side", (BS[0] - r, BS[0], BS[2] - r, PS), slope=((BS[0], 0), FL, (BS[0] - r, 0), STREET), riser=round(h, 3))
    st.floor("south steps, east side", (BS[1], BS[1] + r, BS[2] - r, PS), slope=((BS[1], 0), FL, (BS[1] + r, 0), STREET), riser=round(h, 3))
    for k in range(10):
        u = -7.4 + 2.24 * k
        kit.railing(m, (u, BS[2] + 0.35), (u, BS[2] - r - 0.3), FL, "rail", h=0.9, rails=(0.92,), picket=0, post=9, t=0.05, z1=STREET)
        st.wall((u, BS[2] + 0.35), (u, BS[2] - r - 0.3), STREET - 0.1, FL + 0.9)
    # forecourt: dark pavers in a light grid, four planters
    x0, x1, y0, y1 = PLAZA
    us, vs = [x0, x1], [y0, -49.45, -48.15, -45.4, y1]
    for c in PLANTERS + (PLANTERS[-1] + 7.05,):
        us += [c - 6.4, c - 0.65]
    us, dark = sorted(set(us)), [(c - 6.4, c - 0.65) for c in PLANTERS + (PLANTERS[-1] + 7.05,)]
    tiles(m, us, vs, STREET, lambda u, v: "paving" if any(a < u < b for a, b in dark) and (v < -49.45 or -48.15 < v < -45.4) else "step")
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x0, y1), (x0, y0))):
        wf = WF(a, b)
        m.poly([wf.P(0, STREET - .4), wf.P(wf.L, STREET - .4), wf.P(wf.L, STREET), wf.P(0, STREET)], "step", wf.n3())
    for c in PLANTERS:
        a, b, g, w = 2.3, 1.7, -48.7, 0.28
        m.box(c - a, c + a, g - a, g + a, STREET - .1, STREET + 0.02, "step", skip="B")
        for q in ((c - b, c + b, g - b, g - b + w), (c - b, c + b, g + b - w, g + b), (c - b, c - b + w, g - b + w, g + b - w), (c + b - w, c + b, g - b + w, g + b - w)):
            m.box(*q, STREET, STREET + 0.5, "step", skip="B")
        i = b - w
        m.poly([(c - i, g - i, STREET + .4), (c + i, g - i, STREET + .4), (c + i, g + i, STREET + .4), (c - i, g + i, STREET + .4)], "inner", (0, 0, 1))
        st.block((c - b, c + b, g - b, g + b), STREET - .3, STREET + 0.5)
    st.floor("forecourt", (x0, x1, y0, y1), STREET)
    # railings on the open edges
    rail = [((NST[0], PN), (nw, PN)), ((PE, PN), (NST[1], PN)), ((nw, PN), (nw, cn)), ((nw, cs), (nw, PS)), ((nw, PS), (BS[0], PS)),
            ((BS[1], PS), (PE, PS)), ((PE, PS), (PE, PN)), ((nw, cn), (cw, cn)), ((cw, cs), (nw, cs))]
    for p, q in rail:
        wf = WF(p, q)
        a, b = wf.P(0.08, 0, -0.15)[:2], wf.P(wf.L - 0.08, 0, -0.15)[:2]
        kit.railing(m, a, b, FL, "rail", picket=0.2)
        st.wall(a, b, FL - 0.1, FL + 1.07)
    st.floor("podium", ring, FL)
    # ground: the survey ramps up to the podium over 2 m and shows the building pit of 2020 on the paseo side
    # nodes under the floor take the level outside, so the ground meets the podium wall in a straight line
    st.ground("under the podium", (nw - 0.6, PE + 1.6, -30.0, PN), -0.93)
    st.ground("under the podium, street side", (nw - 0.6, PE + 1.6, BS[2], -30.0), slope=((0, -34.0), -0.55, (0, -28.0), -0.85))
    st.ground("court lawn", (bu0 - 1.0, bu1 + 1.0, bv0 - 1.0, bv1 + 1.0), FL - 0.03)
    st.ground("paseo strip", (nw - 0.6, PE + 1.6, PN - 1.0, 45.4), PASEO)
    st.ground("forecourt", (x0 - 0.5, x1 + 0.5, y0 - 0.5, BS[2] + 1.0), STREET - 0.05)


def globes(m):
    """Clusters of white globe lamps in the planters of the forecourt."""
    if m.lod:
        return
    for u, v, z in [(c, -48.7, STREET + 0.4) for c in PLANTERS]:
        m.cyl((u, v, z - 0.1), (u, v, 3.6), 0.07, "steel", n=10)
        for a, r, h in [(k * math.tau / 4, 0.72, 3.15) for k in range(4)] + [(0, 0.0, 3.75)]:
            x, y = u + r * math.cos(a), v + r * math.sin(a)
            if r:
                m.cyl((u, v, 2.85), (x, y, 2.85), 0.025, "steel", n=5)
                m.cyl((x, y, 2.83), (x, y, h - 0.15), 0.03, "steel", n=5)
            m.lathe((x, y), [(0.001, h - 0.2), (0.12, h - 0.16), (0.19, h - 0.06), (0.2, h), (0.19, h + 0.06), (0.12, h + 0.16), (0.001, h + 0.2)], "steel", n=10)


def model(lod, st):
    m = geo.Mesh("duncan_hall" + ("_lod1" if lod else ""), lod=lod)
    bar(m, N0, N1, 10)
    bar(m, S0, S1, 20)
    ground_floor(m, N0, N1)
    ground_floor(m, S0, S1)
    core(m)
    roofs(m)
    east_block(m)
    podium(m, st)
    globes(m)
    return m


def views(fr):
    g = fr.grid_to_game

    def v(eu, ev, h, tu, tv, th, lens, az=225, el=40):
        return (*g(eu, ev), h, *g(tu, tv), th, lens, az, el)
    return {
        "postcard_SW": v(-60, -80, 3, -14, -24, 9, 26),
        "north_from_NW_high": v(-75, 92, 20, -2, 30, 11, 32, 300, 25),
        "paseo_steps_eye": v(-9, 57, 0.7, 9, 38, 3.6, 22, 300, 45),
        "lawn_San_Salvador": v(62, -52, 1.1, -10, -34, 9, 30, 200, 45),
        "arcade_passage_eye": v(-13.6, 40, 1.7, -12, 0, 2.0, 24, 225, 45),
        "east_side": v(66, 14, 0.8, 22, -2, 10, 20, 120, 40),
        "court_steps_eye": v(-52, -3, 0.8, 0, 1, 9, 19, 260, 45),
        "south_doors_eye": v(4, -56, 1.2, 2, -30, 3.5, 24, 180, 45),
        "above": v(-60, -110, 95, 0, 0, 5, 38, 225, 50),
        "plan": v(-0.5, -4.5, 190, 0, 0, 0, 38, 225, 50),
    }


def main():
    args = paths.script_args()
    scene.reset()
    entry = footprint.manifest_entry(BID)
    fr = kit.frame_of(entry)
    base = 2.07
    sp = specs()
    objs, budgets = {}, {}
    for lod in (0, 1):
        st = kit.Structure(BID, fr, base)
        m = model(lod, st)
        if lod:
            kit.merge_far(m, sp)
        lib, size = kit.library("duncan", sp, os.path.join(HERE, "textures"), far=lod == 1)
        size.pop("glass", None)
        file = "duncan_hall" + ("_lod1" if lod else "")
        m.to_object(fr, lib, scene.collection(file), tex_scale=size)
        objs[lod] = m.objects
        budgets[file] = kit.export("duncan_hall/build.py", file, m.objects)
    for lod, oo in objs.items():
        for o in oo:
            o.hide_render = lod == 1
    scene.save_blend(paths.landmark("duncan_hall", "duncan_hall.blend"))

    # what stops a body: closed rooms, columns and everything above the arcade
    outline = [tuple(fr.game_to_grid(*p)) for p in entry["footprint"][0]["outer"]]
    blocks = [((u0, u1, v0 + 5.5, v1 - 5.5), -3.0, SOF) for v0, v1 in ((N0, N1), (S0, S1)) for u0, u1 in ((ROOM[0], PASS[0]), (LOBBY[0], ROOM[1]))]
    blocks += [((C0, EB[1], S1 - 5.5, N0 + 5.5), -3.0, SOF)]
    for v0, v1 in ((N0, N1), (S0, S1)):
        for c in COL:
            blocks += [((c - 0.21, c + 0.21, v0, v0 + 1.17), -0.3, SOF), ((c - 0.21, c + 0.21, v1 - 1.17, v1), -0.3, SOF)]
            if PASS[0] < c < PASS[1] - 0.5:
                blocks += [((c - 0.25, c + 0.25, v - 0.45, v + 0.45), -0.3, SOF) for v in (v0 + 7.8, v1 - 7.8)]
    blocks += [((EB[1], 35.2, 4.2, N0 + 0.1), FL - 0.1, FL + 0.45)]
    for r, lo, hi in blocks:
        st.block(r, lo, hi)
    st.block(outline, SOF, 26.4)
    rings = [kit.game(fr, [(r[0], r[2]), (r[1], r[2]), (r[1], r[3]), (r[0], r[3])]) for r, lo, hi in blocks if hi > 1]
    kit.write_json(HERE, "override.json", {BID: kit.override(base, "duncan_hall", rings)})
    with open(os.path.join(HERE, "structure.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(st.d, separators=(",", ":")).replace('"walls"', '\n"walls"').replace('"blocks"', '\n"blocks"').replace('"terrain"', '\n"terrain"') + "\n")
    kit.write_json(HERE, "budgets.json", budgets)
    doors = {"paseo lobby": (LOBBY[0] + 3.5, N1 - 5.5), "south lobby": (LOBBY[0] + 3.5, S0 + 5.5), "north passage": (LOBBY[0], (N0 + N1) / 2),
             "south passage": (LOBBY[0], (S0 + S1) / 2), "core, court side": (C0, (N0 + S1) / 2)}
    print("[doors]", {k: [round(c, 1) for c in fr.grid_to_game(*p)] for k, p in doors.items()})
    if "--no-preview" in args:
        return
    far = "--lod1" in args
    for lod, oo in objs.items():
        for o in oo:
            o.hide_render = lod != (1 if far else 0)
    vv = views(fr)
    pick = args[args.index("--views") + 1].split(",") if "--views" in args else list(vv)
    kit.shoot("duncan_hall", entry["anchor"][0], entry["anchor"][2], base, {k: v for k, v in vv.items() if any(k.startswith(p) for p in pick)},
              {BID, "w1078071070"}, tag="_far" if far else "", samples=14, patches=st.d["terrain"])


if __name__ == "__main__":
    main()
