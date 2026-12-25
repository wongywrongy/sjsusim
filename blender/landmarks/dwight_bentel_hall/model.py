"""Dwight Bentel Hall: all dimensions and all geometry.

Plan in the building's grid frame (u, v), origin at the manifest anchor: +u looks along compass 59 degrees, +v along 329
("north" below). Heights are meters above baseY (-0.12). Where a number comes from:
    LIDAR  the county survey of 2020 (raw points): plan about +-0.3 m, heights about +-0.1 m
    MAP    the OSM outline, which follows the roof edge on this building
    PHOTO  scaled from photographs against edges known from the lidar: about +-0.2 m
    GUESS  not visible in any reference; listed in GUESSED
"""
import math

from kit import Hole, Kit, h01, letters, offset_path, text_width
from lib.geo import WF, add, mul
import tex

NAME = "dwight_bentel_hall"
OSM_ID = 25774647
THETA = 30.918
BOTTOM = -0.95                       # the ground runs from -0.49 (east end) to +0.45 along the walls

# ---- eaves: height of the tile edge, soffit 0.22 below. LIDAR
Z_E, Z_W, Z_S1, Z_S2, Z_LINK = 8.10, 8.85, 8.30, 7.64, 7.60
DROP = 0.22
SL, SLH = 0.62, 0.70                 # roof slopes (rise over run), LIDAR
RUN_E, RUN_W, RUN_H = 4.10, 2.42, 3.20
DECK_E, DECK_W, DECK_H, WELL = 10.52, 10.30, 10.40, 9.60      # LIDAR
# ---- floors and base. PHOTO
FLOOR_N, TERRACE, FLOOR_S = 0.70, 0.55, 0.32
BASE_T, SILL_T = 1.30, 1.55          # top of the brick base, top of the stucco band over it

GUESSED = ["east end (59): window layout", "walls of the gap on the lawn side: window layout", "small walls at the north-west notch: window layout",
           "eave depth 1.0 m (the map shows the roof edge only)", "back walls and doors inside the porches", "size of the rooftop plant (lidar gives plan and height only)"]

# ---- the walls, counter-clockwise from above. Eaves 1.0 m inside the MAP outline (PHOTO, +-0.2)
P = [(34.7, 12.7), (5.6, 12.7), (5.6, 12.35), (-34.3, 12.35), (-34.3, 6.8), (-41.7, 6.8), (-41.7, -6.0), (-33.0, -6.0), (-33.0, -11.0),
     (-25.9, -11.0), (-25.9, -10.2), (-10.9, -10.2), (-10.9, -11.1), (-2.6, -11.1), (-2.6, -9.4), (-1.7, -9.4), (-1.7, 3.6), (5.6, 3.6),
     (5.6, -17.1), (12.4, -17.1), (12.4, -14.0), (27.9, -14.0), (27.9, -17.1), (34.7, -17.1)]
N_E, JOG, N_W, NW_W, WB_N, W_END, WB_S, ST_W, ST_S, ST_E, HALL1, HJOG, HALL2, H2E, H2J, GAP_W, LINK, GAP_E, WING1, W1E, MID, W2W, WING2, E_END = range(24)

C_E = 20.15                          # centre line of the east block
N_ARCH = {"r": 1.30, "spring": 2.90, "back": -2.35}
S_ARCH = {"u": -5.8, "r": 1.13, "spring": 2.30, "back": -2.3}
TER = {"u0": 11.7, "u1": 28.6, "v": -19.4, "steps": (19.8, 23.4), "top": 1.28, "t": 0.34}          # PHOTO
STEPS_N = {"half": 3.2, "land": 1.75, "n": 5, "run": 0.36}
RAMP = {"len": 8.0, "w": 1.35}
STAGE = {"u0": -33.3, "u1": -25.6, "v0": -11.0, "v1": 1.9, "ridge_u": -29.4, "ridge": 12.50, "eave": 11.42, "par": 0.30}         # LIDAR
WALK = {"v1": -15.6, "off": 2.45, "t": 0.30, "top": 0.92}
ELEV = (0.5, 3.4, -0.1, 3.6, 8.55)   # LIDAR: a small tower in the gap


class Model(Kit):
    swatches = tex.swatch_uvs()
    strips = tex.strips()
    pictures = tex.pictures()
    far = {"brick": "brickred", "concrete": "deck"}


def wall(i):
    return WF(P[i], P[(i + 1) % len(P)])


def spans(L0, L1, gaps):
    out, a = [], L0
    for g0, g1 in sorted(gaps):
        if g0 > a + 1e-6:
            out.append((a, g0))
        a = max(a, g1)
    if L1 > a + 1e-6:
        out.append((a, L1))
    return out


def base(m, i, kind="A", gaps=()):
    """Patterned brick base, plain brick below it down into the ground, stucco band on top."""
    m.tag = "base"
    wf = wall(i)
    o1, o2 = offset_path(P, 0.06), offset_path(P, 0.11)
    j = (i + 1) % len(P)
    for (a, b) in spans(wf.s_of(o1[i]), wf.s_of(o1[j]), gaps):
        m.strip(wf, a, b, BASE_T, kind, 0.06, phase=20.0)
        m.quad(wf, a, b, BOTTOM, 0.10, 0.06, "brick")
        for g in gaps:
            for s, sg in ((g[0], 1), (g[1], -1)):
                if (abs(s - b) < 1e-6 and sg == 1) or (abs(s - a) < 1e-6 and sg == -1):
                    m.cap_end(wf, s, 0.0, 0.06, BOTTOM, BASE_T, "brick", sg)
    for (a, b) in spans(wf.s_of(o2[i]), wf.s_of(o2[j]), gaps):
        m.poly([wf.P(a, BASE_T, 0.11), wf.P(b, BASE_T, 0.11), wf.P(b, SILL_T - 0.05, 0.11), wf.P(a, SILL_T - 0.05, 0.11)], "stucco", wf.n3())
        m.poly([wf.P(a, SILL_T - 0.05, 0.11), wf.P(b, SILL_T - 0.05, 0.11), wf.P(b, SILL_T + 0.03, 0.0), wf.P(a, SILL_T + 0.03, 0.0)], "stucco", add(wf.n3(), (0, 0, 2)))
        m.poly([wf.P(a, BASE_T, 0.05), wf.P(b, BASE_T, 0.05), wf.P(b, BASE_T, 0.11), wf.P(a, BASE_T, 0.11)], "stucco", (0, 0, -1))   # or the sun shines through the slit
        for g in gaps:
            for s, sg in ((g[0], 1), (g[1], -1)):
                if (abs(s - b) < 1e-6 and sg == 1) or (abs(s - a) < 1e-6 and sg == -1):
                    m.cap_end(wf, s, 0.0, 0.11, BASE_T, SILL_T - 0.05, "stucco", sg)


def panel(m, wf, s0, s1, z0, z1, out):
    """The double raised frame between lower and upper windows."""
    if m.lod:
        return
    for k, (g, t, d) in enumerate(((0.05, 0.05, 0.03), (0.16, 0.035, 0.02))):
        a, b, c, e = s0 + g, s1 - g, z0 + g, z1 - g
        for x0, x1, y0, y1 in ((a, b, c, c + t), (a, b, e - t, e), (a, a + t, c + t, e - t), (b - t, b, c + t, e - t)):
            m.wbox(wf, x0, x1, out, out + d, y0, y1, "stucco", skip="K")


def bay(m, wf, s, w, low, up, top, arch=False, rec=0.10, kind=(4, 2, 2, 3)):
    """One window bay of the east block: lower window, framed panel, upper window in a shallow recess. Returns the hole."""
    h = Hole(s - w / 2 - 0.09, s + w / 2 + 0.09, low[0] - 0.06, top)
    lo, hi = Hole(s - w / 2, s + w / 2, *low), Hole(s - w / 2, s + w / 2, *up, arch=arch)
    if m.lod:
        m.tag = "windows"
        m.window(wf, lo, 0.012, pic="win")
        m.window(wf, hi, 0.012, pic="win")
        return None
    m.tag = "walls"
    m.wallgrid(wf, h.z0, h.z1, "stucco", [lo, hi], h.s0, h.s1, out=-rec)
    m.reveal(wf, h, 0.0, -rec, "stucco")
    panel(m, wf, h.s0, h.s1, low[1] + 0.12, up[0] - 0.12, -rec)
    m.tag = "windows"
    tc, lv, c, r = kind
    for q, tr in ((lo, 0.27), (hi, None if arch else 0.27)):
        m.reveal(wf, q, -rec, -rec - 0.14, "brown", sill="stone")
        m.window(wf, q, -rec - 0.14, transom=tr, top_cols=tc, leaves=lv, cols=c, rows=r, fan=arch)
    return h


def group(m, wf, ss, w, z0, z1, rows=3, post="brown", depth=0.16, cols=2, transom=0.3, seed=0):
    """A row of windows in one wide opening with timber posts between them. Returns the hole."""
    h = Hole(min(ss) - w / 2 - 0.06, max(ss) + w / 2 + 0.06, z0, z1)
    m.tag = "windows"
    if m.lod:
        for s in ss:
            m.window(wf, Hole(s - w / 2, s + w / 2, z0, z1), 0.012, pic="win")
        return None
    m.reveal(wf, h, 0.0, -depth, "stucco" if post == "stucco" else "brown", sill="stone")
    ss = sorted(ss)
    edge = [h.s0] + [x for s in ss for x in (s - w / 2, s + w / 2)] + [h.s1]
    for k in range(0, len(edge), 2):
        a, b = edge[k], edge[k + 1]
        if b - a > 1e-4:
            m.wbox(wf, a, b, -depth, -0.05 if 0 < k < len(edge) - 2 else -depth + 0.06, z0, z1, post, skip="KTB")
    for s in ss:
        m.window(wf, Hole(s - w / 2, s + w / 2, z0, z1), -depth, transom=transom, top_cols=cols, leaves=1, cols=cols, rows=rows, fw=0.055, seed=seed)
    return h


def single(m, wf, s, w, z0, z1, depth=0.18, transom=0.28, leaves=1, cols=2, rows=3, top_cols=2):
    h = Hole(s - w / 2, s + w / 2, z0, z1)
    m.tag = "windows"
    if m.lod:
        m.window(wf, h, 0.012, pic="win")
        return None
    m.reveal(wf, h, 0.0, -depth, "brown", sill="stone")
    m.window(wf, h, -depth, transom=transom, leaves=leaves, cols=cols, rows=rows, top_cols=top_cols)
    return h


def flat_doors(m, wf, s0, s1, z0, zd, zt, out, mat="door", leaves=2, glazed=True, frame="brown"):
    """Doors in flat layers: frame, leaves with a gap between them, panes or panels, handles, the light above (zd..zt)."""
    f = 0.07
    m.quad(wf, s0, s1, z0, zt, out, frame)
    if zt > zd + 0.15:
        m.quad(wf, s0 + f, s1 - f, zd + f / 2, zt - f, out + 0.02, "glass")
    lw = (s1 - s0 - 2 * f) / leaves
    for k in range(leaves):
        a, b = s0 + f + lw * k + 0.008, s0 + f + lw * (k + 1) - 0.008
        m.quad(wf, a, b, z0 + 0.01, zd - f / 2, out + 0.02, mat)
        for c, d in ((0.09, 0.42), (0.50, 0.92)):
            y0, y1 = z0 + (zd - z0) * c, z0 + (zd - z0) * d
            if c > 0.4 and glazed:
                m.quad(wf, a + 0.12, b - 0.12, y0, y1, out + 0.04, "glass")
            else:                                                             # a panel: its shadow line, then the panel
                m.quad(wf, a + 0.12, b - 0.12, y0, y1, out + 0.035, "rail")
                m.quad(wf, a + 0.145, b - 0.145, y0 + 0.025, y1 - 0.025, out + 0.05, mat)
        x = b - 0.07 if k == 0 else a + 0.07
        m.quad(wf, x - 0.018, x + 0.018, z0 + 0.92, z0 + 1.2, out + 0.06, "bronze")


def door(m, wf, s, w, z0, z1, mat="door", depth=0.22, leaves=1, glazed=True, transom=None, frame="brown"):
    """A closed door in its frame, part of the main mesh. Returns the hole."""
    h = Hole(s - w / 2, s + w / 2, z0, z1)
    m.tag = "doors"
    if m.lod:
        flat_doors(m, wf, h.s0, h.s1, z0, z1 if transom is None else transom, z1, 0.012, mat, leaves, glazed, frame)
        m.quad(wf, h.s0, h.s1, BOTTOM, z0, 0.012, "stone")
        return None
    m.reveal(wf, h, 0.0, -depth, "stucco", sill="stone")
    zt = z1 if transom is None else transom
    f = 0.07
    for a, b, c, d in ((h.s0, h.s0 + f, z0, z1), (h.s1 - f, h.s1, z0, z1), (h.s0 + f, h.s1 - f, z1 - f, z1)):
        m.wbox(wf, a, b, -depth, -depth + 0.07, c, d, frame, skip="K")
    if transom is not None:
        m.wbox(wf, h.s0 + f, h.s1 - f, -depth, -depth + 0.07, zt - f / 2, zt + f / 2, frame, skip="K")
        m.quad(wf, h.s0, h.s1, zt, z1, -depth, "glass")
    m.quad(wf, h.s0, h.s1, z0, zt, -depth + 0.02, mat)
    lw = (w - 2 * f) / leaves
    for k in range(leaves):
        a, b = h.s0 + f + lw * k, h.s0 + f + lw * (k + 1)
        if k:
            m.wbox(wf, a - 0.008, a + 0.008, -depth + 0.02, -depth + 0.026, z0, zt - f, "dark", skip="K")
        for c, d in ((0.10, 0.42), (0.50, 0.92)):
            y0, y1 = z0 + (zt - z0) * c, z0 + (zt - z0) * d
            if glazed and c > 0.4:
                m.quad(wf, a + 0.12, b - 0.12, y0, y1, -depth + 0.03, "glass")
            else:
                m.wbox(wf, a + 0.12, b - 0.12, -depth + 0.02, -depth + 0.035, y0, y1, mat, skip="K")
        x = b - 0.07 if k == 0 else a + 0.07
        m.wbox(wf, x - 0.015, x + 0.015, -depth + 0.02, -depth + 0.075, z0 + 0.95, z0 + 1.2, "bronze", skip="K")
    return h


def keep(*hs):
    return [h for h in hs if h is not None]


# =================================================================================================== east block
LOW_S, UP_S = (1.20, 3.50), (5.45, 7.62)        # PHOTO
LOW_N, UP_N = (1.66, 3.88), (5.30, 7.58)


def east_north(m):
    wf = wall(N_E)
    c = 34.7 - C_E
    top = Z_E - DROP
    A = N_ARCH
    holes = []
    for sg in (-1, 1):
        for k in range(4):
            holes.append(bay(m, wf, c + sg * (6.45 + 1.85 * k), 1.0, LOW_N, UP_N, 7.68, arch=True, kind=(4, 2, 2, 3)))
        s = c + sg * 4.12
        slot = Hole(s - 0.17, s + 0.17, 2.65, 4.15)
        m.tag = "ornament"
        if m.lod:
            m.quad(wf, slot.s0, slot.s1, slot.z0, slot.z1, 0.012, "dark")
        else:
            holes.append(slot)
            m.reveal(wf, slot, 0.0, -0.32, "stucco")
            m.quad(wf, slot.s0, slot.s1, slot.z0, slot.z1, -0.32, "stuccoS")
        m.picture(wf, s - 0.92, s + 0.92, 6.52, 7.39, 0.025, "panel")
        for a, b, z in ((3.02, 5.52, 0), (13.05, 14.42, 1)):
            x0, x1 = sorted((c + sg * a, c + sg * b))
            m.frame_lines(wf, x0, x1, 1.88, 7.62, sides="LRTB")
        s = c + sg * 13.74
        m.picture(wf, s - 0.56, s + 0.56, 6.72, 7.25, 0.025, "panel")
    ss = [c + 1.06 * k for k in range(-2, 3)]
    if m.lod:
        for s in ss:
            m.window(wf, Hole(s - 0.38, s + 0.38, 5.95, 7.55), 0.012, pic="win")
    else:
        h = Hole(ss[0] - 0.46, ss[-1] + 0.46, 5.95, 7.62)
        holes.append(h)
        m.tag = "windows"
        m.reveal(wf, h, 0.0, -0.2, "stucco")
        ed = [h.s0] + [x for s in ss for x in (s - 0.38, s + 0.38)] + [h.s1]
        for k in range(0, len(ed), 2):
            m.wbox(wf, ed[k], ed[k + 1], -0.2, -0.04, h.z0, h.z1, "stucco", skip="KTB")
        for s in ss:
            m.window(wf, Hole(s - 0.38, s + 0.38, h.z0, h.z1), -0.2, transom=0.3, leaves=1, cols=2, rows=2, top_cols=2, fw=0.05)
    ar = Hole(c - A["r"], c + A["r"], FLOOR_N, A["spring"] + A["r"], arch=True)
    holes.append(ar)
    m.tag = "walls"
    m.wallgrid(wf, SILL_T, top, "stucco", [ar] + keep(*[h for h in holes if h is not ar]), out=0.0)
    m.wallgrid(wf, BOTTOM, SILL_T, "stucco", [ar], s0=c - 2.62, s1=c + 2.62)
    base(m, N_E, "B", gaps=[(c - 2.66, c + 2.66)])
    # ---- the arch: chevron field, reveal, porch
    m.tag = "north arch"
    out = 0.05
    seg = m.arc_seg
    zt = 5.14
    for sg in (-1, 1):
        def Q(pts):
            m.poly([wf.P(c + sg * x, z, out) for x, z in pts], "atlas", wf.n3(), uv=[tex.portal_uv(x, z) for x, z in pts])
        Q([(A["r"], FLOOR_N - 0.06), (2.66, FLOOR_N - 0.06), (2.66, A["spring"]), (A["r"], A["spring"])])
        Q([(A["r"], A["spring"]), (2.66, A["spring"]), (2.66, zt), (A["r"], zt)])
        n = seg // 2
        for k in range(n):
            t0, t1 = math.pi / 2 * k / n, math.pi / 2 * (k + 1) / n
            a, b = (A["r"] * math.cos(t0), A["spring"] + A["r"] * math.sin(t0)), (A["r"] * math.cos(t1), A["spring"] + A["r"] * math.sin(t1))
            Q([a, (a[0], zt), (b[0], zt), b])
        m.poly([wf.P(c + sg * 2.66, -0.4, 0), wf.P(c + sg * 2.66, -0.4, out), wf.P(c + sg * 2.66, zt, out), wf.P(c + sg * 2.66, zt, 0)], "brick", mul(wf.d3(), sg))
    m.reveal(wf, ar, out, -0.55, "stucco", skip="B")
    porch(m, wf, c, A["r"], 1.62, -0.55, A["back"], FLOOR_N, 4.45, "wallgrey", "paver", 1.9, 3.15, 3.85, "door_main")
    # ---- brick cornice and hood over the arch
    m.wbox(wf, c - 2.72, c + 2.72, 0, 0.12, zt, 5.24, "brick", skip="K")
    if not m.lod:
        k = 22
        for i in range(k):
            s = c - 2.66 + 5.32 * (i + 0.5) / k
            m.poly([wf.P(s - 0.11, 5.38, 0.24), wf.P(s, 5.24, 0.15), wf.P(s + 0.11, 5.38, 0.24)], "brick", wf.n3())
            m.poly([wf.P(s - 0.11, 5.38, 0.24), wf.P(s - 0.11, 5.38, 0.0), wf.P(s, 5.24, 0.0), wf.P(s, 5.24, 0.15)], "brick", add(mul(wf.d3(), -1), (0, 0, -1)))
            m.poly([wf.P(s + 0.11, 5.38, 0.24), wf.P(s + 0.11, 5.38, 0.0), wf.P(s, 5.24, 0.0), wf.P(s, 5.24, 0.15)], "brick", add(wf.d3(), (0, 0, -1)))
    m.wbox(wf, c - 2.80, c + 2.80, 0, 0.26, 5.38, 5.48, "brick", skip="K")
    m.wprofile(wf, [(0.0, 5.48), (0.38, 5.48), (0.38, 5.52), (0.0, 5.92)], c - 2.88, c + 2.88, "rail")
    if not m.lod:
        for i in range(11):
            s = c - 2.80 + 5.6 * i / 10
            m.poly([wf.P(s - 0.02, 5.535, 0.38), wf.P(s + 0.02, 5.535, 0.38), wf.P(s + 0.02, 5.945, 0.0), wf.P(s - 0.02, 5.945, 0.0)], "rail", add(wf.n3(), (0, 0, 1)))
    # ---- landing, steps, ramp
    S = STEPS_N
    m.tag = "steps"
    a, b = c - S["half"], c + S["half"]
    lw = WF(wf.P(0, 0, S["land"])[:2], wf.P(wf.L, 0, S["land"])[:2])
    m.wbox(wf, a, b, 0.0, S["land"], BOTTOM, FLOOR_N, "concrete", skip="KBTF")
    m.quad(lw, a, b, BOTTOM, FLOOR_N, 0.0, "concrete")
    m.poly([wf.P(a, FLOOR_N, -0.05), wf.P(b, FLOOR_N, -0.05), wf.P(b, FLOOR_N, S["land"] - 0.34), wf.P(a, FLOOR_N, S["land"] - 0.34)], "brick", (0, 0, 1))
    m.poly([wf.P(a, FLOOR_N, S["land"] - 0.34), wf.P(b, FLOOR_N, S["land"] - 0.34), wf.P(b, FLOOR_N, S["land"]), wf.P(a, FLOOR_N, S["land"])], "concrete", (0, 0, 1))
    m.stairs(lw, a, b, -0.10, FLOOR_N, S["n"], S["run"], "concrete", down_to=BOTTOM)
    foot = S["land"] + S["run"] * (S["n"] - 1)
    for s in (a + 0.12, c - 1.05, c + 1.05, b - 0.12):
        p = [wf.P(s, FLOOR_N + 0.92, S["land"] - 0.5), wf.P(s, FLOOR_N + 0.92, S["land"] - 0.05), wf.P(s, -0.10 + 0.98, foot + 0.1), wf.P(s, -0.10 + 0.98, foot + 0.4)]
        m.rail(p, posts=(0, 1, 2, 3), z0=[FLOOR_N, FLOOR_N, -0.3, -0.3])
    R = RAMP                                     # it comes up from the west along the wall
    r0, r1 = b, b + R["len"]
    o0, o1 = 0.35, 0.35 + R["w"]
    zl = 0.02
    m.poly([wf.P(r0, FLOOR_N, o0), wf.P(r0, FLOOR_N, o1), wf.P(r1, zl, o1), wf.P(r1, zl, o0)], "concrete", (0, 0, 1))
    m.poly([wf.P(r0, FLOOR_N, 0.05), wf.P(r0, FLOOR_N, o0), wf.P(r1, zl, o0), wf.P(r1, zl, 0.05)], "concrete", (0, 0, 1))
    m.poly([wf.P(r0, BOTTOM, o1), wf.P(r1, BOTTOM, o1), wf.P(r1, zl, o1), wf.P(r0, FLOOR_N, o1)], "concrete", wf.n3())
    m.poly([wf.P(r1, BOTTOM, 0.05), wf.P(r1, BOTTOM, o1), wf.P(r1, zl, o1), wf.P(r1, zl, 0.05)], "concrete", wf.d3())
    m.wbox(wf, b, b + 2.1, o1, o1 + 0.32, BOTTOM, FLOOR_N + 0.02, "concrete", skip="B")
    pts = [wf.P(r0 - 0.4, FLOOR_N + 0.92, o1 - 0.08)] + [wf.P(r0 + R["len"] * t / 5, FLOOR_N + 0.92 + (zl - FLOOR_N) * t / 5, o1 - 0.08) for t in range(6)]
    m.rail(pts, posts=range(7), z0=[FLOOR_N] + [FLOOR_N + (zl - FLOOR_N) * t / 5 - 0.05 for t in range(6)])
    m.rail([add(p, (0, 0, -0.42)) for p in pts])
    m.tag = "pipes"
    m.downpipe(wf, wf.L - 0.32, Z_E - 0.1, -0.3)
    m.downpipe(wf, 0.32, Z_E - 0.1, -0.6)


def porch(m, wf, c, r, half, o0, o1, zf, zc, mat, floor, dw, dz, ztop, name):
    """The room behind an arch: canted sides, flat ceiling, back wall with a pair of doors and a light over them."""
    path = [(c - r, o0), (c - half, o0 - 0.45), (c - half, o1), (c + half, o1), (c + half, o0 - 0.45), (c + r, o0)]
    m.poly([wf.P(s, zf, o) for s, o in path] + [wf.P(c + r, zf, 0.05), wf.P(c - r, zf, 0.05)], floor, (0, 0, 1))
    m.poly([wf.P(s, zc, o) for s, o in path], mat, (0, 0, -1))
    for k in range(5):
        (s0, a), (s1, b) = path[k], path[k + 1]
        if k == 2:
            continue
        hint = add(mul(wf.d3(), c - (s0 + s1) / 2), mul(wf.n3(), 0.2))
        m.poly([wf.P(s0, zf, a), wf.P(s1, zf, b), wf.P(s1, zc, b), wf.P(s0, zc, a)], mat, hint)
    m.wallgrid(wf, zf, zc, mat, [Hole(c - half, c + half, zf, zc)], c - half, c + half, out=o1)
    # a second skin behind the room: it only stops the sun, which otherwise leaks in as bright lines along the corners
    k = 0.35
    m.quad(wf, c - r - k, c + r + k, zf - k, zc + k, o1 - k, "dark")
    for sg in (-1, 1):
        m.poly([wf.P(c + sg * (r + k), z, o) for z, o in ((zf - k, o0), (zf - k, o1 - k), (zc + k, o1 - k), (zc + k, o0))], "dark", mul(wf.d3(), -sg))
    ol = (o0 + o1) / 2 - 0.2                                                # a lamp under the ceiling
    m.wbox(wf, c - 0.17, c + 0.17, ol - 0.17, ol + 0.17, zc - 0.16, zc, "lamp", skip="T")
    if m.lod:
        m.quad(wf, c - half, c + half, zf, zc, o1, mat)
        flat_doors(m, wf, c - dw / 2 - 0.08, c + dw / 2 + 0.08, zf, dz, ztop, o1 + 0.02)
        return
    # above the crown of the arch the front of the room is the back of the wall
    hole = Hole(c - dw / 2 - 0.08, c + dw / 2 + 0.08, zf, ztop)
    m.wallgrid(wf, zf, zc, mat, [hole], c - half, c + half, out=o1)
    m.reveal(wf, hole, o1, o1 - 0.12, "door")
    m.quad(wf, hole.s0, hole.s1, dz, ztop, o1 - 0.12, "glass")
    m.wbox(wf, hole.s0, hole.s1, o1 - 0.12, o1 - 0.03, dz - 0.05, dz + 0.05, "door", skip="KLR")
    for k in range(1, 4):
        s = hole.s0 + (hole.s1 - hole.s0) * k / 4
        m.wbox(wf, s - 0.025, s + 0.025, o1 - 0.12, o1 - 0.05, dz + 0.05, ztop, "door", skip="KTB")
    m.quad(wf, hole.s0, hole.s1, zf, dz, o1 - 0.16, "dark")
    for k, (a, b, hg) in enumerate(((c - dw / 2, c - 0.006, "L"), (c + 0.006, c + dw / 2, "R"))):
        leaf(m, wf, a, b, zf + 0.015, dz - 0.05, o1 - 0.06, hg, "%s_%s" % (name, "left" if k == 0 else "right"))


def leaf(m, wf, s0, s1, z0, z1, out, hinge, name):
    """One door leaf as its own object, hinged at its outer edge, all in the atlas material."""
    m.tag = "doors"
    t = 0.05
    hs = s0 if hinge == "L" else s1
    with m.part(name, wf.P(hs, z0, out - t / 2)):
        m.wbox(wf, s0, s1, out - t, out, z0, z1, "door")
        for f, k, sg in ((out + 0.006, 0, 1), (out - t - 0.006, 1, -1)):
            for a, b, c, d in ((s0 + 0.12, s1 - 0.12, z0 + 1.0, z1 - 0.14),):
                for q in range(2):
                    x0, x1 = a + (b - a) * q / 2 + 0.012, a + (b - a) * (q + 1) / 2 - 0.012
                    for j in range(3):
                        y0, y1 = c + (d - c) * j / 3 + 0.012, c + (d - c) * (j + 1) / 3 - 0.012
                        m.poly([wf.P(x0, y0, f), wf.P(x1, y0, f), wf.P(x1, y1, f), wf.P(x0, y1, f)], "glass", mul(wf.n3(), sg))
        m.wbox(wf, s0 + 0.12, s1 - 0.12, out, out + 0.012, z0 + 0.16, z0 + 0.86, "door", skip="K")
        x = s1 - 0.075 if hinge == "L" else s0 + 0.075
        m.wbox(wf, x - 0.03, x + 0.03, out, out + 0.01, z0 + 0.85, z0 + 1.2, "bronze", skip="K")
        m.wbox(wf, x - 0.012, x + 0.012, out + 0.01, out + 0.06, z0 + 0.92, z0 + 1.14, "bronze", skip="K")
    m.tag = "north arch"


def east_lawn(m):
    top = Z_E - DROP
    # ---- middle, set back behind the terrace
    wf = wall(MID)
    c = C_E - 12.4
    holes = [bay(m, wf, c + 2.06 * k, 1.3, LOW_S, UP_S, 7.70, kind=(4, 2, 2, 3)) for k in range(-2, 3)]
    for sg in (-1, 1):
        holes.append(door(m, wf, c + sg * 6.05, 1.05, TERRACE, 2.70, depth=0.24, glazed=False))
        a, b = sorted((c + sg * 5.12, c + sg * 7.42))
        m.tag = "ornament"
        m.frame_lines(wf, a, b, 1.55 if m.lod else 2.95, 7.25, sides="LRTB")
        if not m.lod:
            for x0, x1 in ((a, c + sg * 6.05 - 0.6), (c + sg * 6.05 + 0.6, b)) if a < c + sg * 6.05 < b else ():
                m.vstrip(wf, x0 if abs(x0 - a) < 1e-6 else x1 - m.strips["line"][3], 1.55, 2.95, "line", 0.02, rim="brickred")
                m.strip(wf, x0, x1, 1.55 + m.strips["line"][3], "line", 0.021, rim="brickred")
            s = c + sg * 5.38
            m.wbox(wf, s - 0.09, s + 0.09, 0.0, 0.16, 2.55, 2.80, "bronze", skip="K")
            m.wbox(wf, s - 0.07, s + 0.07, 0.02, 0.14, 2.50, 2.55, "lamp", skip="K")
    m.tag = "walls"
    m.wallgrid(wf, 0.30, top, "stucco", keep(*holes))
    if not m.lod:
        m.tag = "ornament"
        for k in range(-2, 2):
            m.strip(wf, c + 2.06 * k + 0.78, c + 2.06 * (k + 1) - 0.78, 1.66, "line", 0.02, rim="brickred")
    # ---- wings
    for i in (W1E, W2W):
        w = wall(i)
        m.tag = "walls"
        m.wallgrid(w, 0.30, top, "stucco")
    for i in (WING1, WING2):
        w = wall(i)
        s = w.L / 2
        hs = keep(single(m, w, s, 0.72, 1.85, 3.95), single(m, w, s, 0.72, 5.60, 7.58))
        m.tag = "ornament"
        m.frame_lines(w, 0.3, w.L - 0.3, 1.66, 7.62)
        m.tag = "walls"
        m.wallgrid(w, SILL_T, top, "stucco", hs)
        base(m, i, "B")
    w = wall(WING2)
    t = "DWIGHT BENTEL HALL"
    m.tag = "ornament"
    letters(m, w, w.L / 2 - text_width(t, 0.24) / 2, 4.55, t, 0.24, "sign")
    m.tag = "pipes"
    m.downpipe(wall(WING1), 0.35, Z_E - 0.1, -0.6)
    m.downpipe(wall(W1E), wall(W1E).L - 0.25, Z_E - 0.1, 0.4)
    m.downpipe(wall(W2W), 0.25, Z_E - 0.1, 0.4)
    terrace(m)


def east_ends(m):
    top = Z_E - DROP
    for i, groups, kind in ((E_END, (7.55, 22.25), "B"), (GAP_E, (10.6,), "B")):      # GUESS
        wf = wall(i)
        hs = [bay(m, wf, c + 2.06 * k, 1.3, LOW_N, (5.40, 7.58), 7.68) for c in groups for k in range(-2, 3)]
        m.tag = "ornament"
        x = [0.3] + [v for c in groups for v in (c - 5.15, c + 5.15)] + [wf.L - 0.3]
        for k in range(0, len(x), 2):
            if x[k + 1] - x[k] > 1.0:
                m.frame_lines(wf, x[k], x[k + 1], 1.88, 7.62)
        m.tag = "walls"
        m.wallgrid(wf, SILL_T, top, "stucco", keep(*hs))
        base(m, i, kind)
        m.tag = "pipes"
        m.downpipe(wf, wf.L / 2 + 0.0 if i == E_END else 1.6, Z_E - 0.1, -0.6)


def terrace(m):
    m.tag = "terrace"
    T = TER
    u0, u1, v, zt, t, (s0, s1) = T["u0"], T["u1"], T["v"], T["top"], T["t"], T["steps"]
    z = TERRACE
    m.poly([(u0, v, z), (u1, v, z), (u1, -17.05, z), (27.95, -17.05, z), (27.95, -13.9, z), (12.35, -13.9, z), (12.35, -17.05, z), (u0, -17.05, z)], "brick", (0, 0, 1))
    front = WF((u0, v), (u1, v))
    L = front.L
    for a, b in ((0.0, s0 - u0), (s1 - u0, L)):
        m.wbox(front, a, b, -t, 0.0, BOTTOM, zt - 0.10, "stucco", skip="KBT")
        m.quad(WF((u1, v + t), (u0, v + t)), L - b, L - a, z, zt - 0.10, 0.0, "stucco")
        m.wbox(front, a - (0.0 if a > 0 else 0.05), b + (0.05 if b == L else 0.0), -t - 0.05, 0.05, zt - 0.10, zt, "stucco", skip="")
        m.strip(front, a + 0.02, b - 0.02, zt - 0.20, "line", 0.012)
    for u, sg in ((u0, -1), (u1, 1)):
        w = WF((u, -17.05), (u, v)) if sg < 0 else WF((u, v), (u, -17.05))
        m.wbox(w, 0, w.L, -t, 0.0, BOTTOM, zt - 0.10, "stucco", skip="KBTLR")
        m.wbox(w, 0, w.L, -t, 0.0, z, zt - 0.10, "stucco", skip="FBTLR")
        m.wbox(w, 0, w.L, -t - 0.05, 0.05, zt - 0.10, zt + 0.002, "stucco", skip="LR")
        m.strip(w, 0.02, w.L - 0.02, zt - 0.20, "line", 0.012)
    m.stairs(front, s0 - u0, s1 - u0, -0.15, z, 4, 0.40, "concrete", down_to=BOTTOM)
    m.quad(front, s0 - u0, s1 - u0, BOTTOM, -0.15, 1.2, "concrete")
    for u in (s0 + 0.12, s1 - 0.12):
        m.rail([(u, v + 0.45, z + 0.9), (u, v - 0.02, z + 0.9), (u, v - 1.45, 0.78), (u, v - 1.8, 0.78)], posts=(0, 1, 2, 3), z0=[z, z, -0.4, -0.4])
    if not m.lod:
        for u in (s0 - 0.75, s1 + 0.75):
            m.lathe((u, v + 1.0), [(0.24, z), (0.34, z + 0.45), (0.40, z + 0.62), (0.42, z + 0.72), (0.36, z + 0.72), (0.34, z + 0.62)], "pot", n=14, cap1="dark")


# =================================================================================================== west part
def west_north(m):
    wf = wall(N_W)
    S = lambda u: 5.6 - u                                                    # noqa: E731
    top = Z_W - DROP
    hs = [group(m, wf, [S(1.91 - 1.46 * k) for k in range(6)], 1.12, 5.62, 8.32, seed=1),                       # PHOTO
          group(m, wf, [S(-12.95 - 1.28 * k) for k in range(4)], 0.98, 5.62, 8.32, seed=2),
          group(m, wf, [S(-19.2 - 1.22 * k) for k in range(4)], 0.96, 5.62, 8.32, seed=3),
          group(m, wf, [S(-27.3 - 1.28 * k) for k in range(5)], 0.98, 5.62, 8.32, seed=4),
          single(m, wf, S(-8.1), 0.55, 5.75, 7.75, cols=1, rows=3)]
    lows = [1.49, -0.07, -3.3, -4.85, -6.4, -13.5, -14.9, -16.3, -17.7, -20.2, -21.4, -22.6, -27.5, -28.9, -30.3, -31.7]
    for u in lows:
        hs.append(single(m, wf, S(u), 0.82, 1.66, 3.95, depth=0.26, cols=1, rows=2, top_cols=1, transom=0.3))
    d = door(m, wf, S(3.1), 1.0, 1.25, 4.1, mat="doorgrey", depth=0.26, glazed=False, transom=3.35, frame="cream")
    hs.append(d)
    m.tag = "ornament"
    m.picture(wf, S(-8.1) - 0.42, S(-8.1) + 0.42, 7.85, 8.25, 0.02, "panel")
    pc, pw = S(-9.8), 1.75
    m.tag = "walls"
    m.wallgrid(wf, SILL_T, top, "stucco", keep(*hs) + [Hole(pc - 0.72, pc + 0.72, SILL_T, 3.02)])
    cut = [(S(3.1) - 0.82, S(3.1) + 0.82), (pc - pw, pc + pw)]
    if d is not None:
        m.quad(wf, S(3.1) - 0.82, d.s0, 1.0, SILL_T, 0.0, "stucco")
        m.quad(wf, d.s1, S(3.1) + 0.82, 1.0, SILL_T, 0.0, "stucco")
    base(m, N_W, "A", gaps=cut)
    # ---- stoop at the grey door
    m.tag = "steps"
    a, b = S(3.1) - 0.62, S(3.1) + 0.62
    lw = wf.shifted(0.75)
    m.poly([wf.P(a, 1.25, -0.26), wf.P(b, 1.25, -0.26), wf.P(b, 1.25, 0.75), wf.P(a, 1.25, 0.75)], "concrete", (0, 0, 1))
    m.stairs(lw, a, b, 0.0, 1.25, 8, 0.28, "concrete", sides=False)
    for x0, x1 in ((a - 0.2, a), (b, b + 0.2)):
        prof = [(0.0, BOTTOM), (2.95, BOTTOM), (2.95, 0.25), (0.75, 1.42), (0.0, 1.42)]
        m.wprofile(wf, prof, x0, x1, "stucco")
    # ---- the brick portal
    m.tag = "brick portal"
    o = 0.45
    zt = 5.30
    r = 0.70
    f = wf.shifted(o)
    ah = Hole(pc - r, pc + r, 0.70, 3.0, arch=True)
    m.wallgrid(f, BOTTOM, zt, "brick", [ah], pc - pw, pc + pw)
    for s, sg in ((pc - pw, -1), (pc + pw, 1)):
        m.poly([wf.P(s, BOTTOM, 0), wf.P(s, BOTTOM, o), wf.P(s, zt, o), wf.P(s, zt, 0)], "brick", mul(wf.d3(), sg))
    m.wbox(wf, pc - pw - 0.06, pc + pw + 0.06, 0, o + 0.08, zt, zt + 0.14, "brick", skip="K")
    m.wbox(wf, pc - pw + 0.10, pc + pw - 0.10, 0, o + 0.02, zt + 0.14, zt + 0.30, "brick", skip="K")
    if not m.lod:
        for s, w in ((-1.60, 0.24), (-1.05, 0.16), (1.05, 0.16), (1.60, 0.24)):
            m.wbox(f, pc + s - w / 2, pc + s + w / 2, 0, 0.09, 0.6, zt, "brick", skip="KT")
        for k in range(5):
            s = pc - 0.60 + 0.30 * k
            for j in range(6):
                if (k + j) % 2 == 0:
                    m.wbox(f, s - 0.085, s + 0.085, 0, 0.05, 3.42 + 0.29 * j, 3.42 + 0.29 * j + 0.22, "brick", skip="K")
        m.arch_ring(f, pc, ah.spring, r, r + 0.22, "brick", out=0.05, legs_to=0.70, tex=(1.63, 1.6))
        for sg in (-1, 1):
            s = pc + sg * 1.30
            m.wbox(f, s - 0.10, s + 0.10, 0.09, 0.32, 1.95, 2.30, "lamp", skip="K")
            m.wbox(f, s - 0.12, s + 0.12, 0.0, 0.34, 2.30, 2.36, "bronze", skip="K")
            m.wbox(f, s - 0.12, s + 0.12, 0.0, 0.34, 1.90, 1.95, "bronze", skip="K")
    m.reveal(f, ah, 0.0, -1.35, "brick", sill="concrete")
    m.poly([f.P(x, y, -1.35) for x, y in ah.loop(m.arc_seg)], "glass", wf.n3())
    flat_doors(m, f, pc - r, pc + r, 0.70, 2.30, 2.37, -1.34)
    m.tag = "steps"
    g = f.shifted(0.55)
    m.wbox(f, pc - 1.0, pc + 1.0, 0.0, 0.55, BOTTOM, 0.70, "concrete", skip="KBF")
    m.stairs(g, pc - 1.0, pc + 1.0, 0.0, 0.70, 4, 0.32, "concrete", down_to=BOTTOM)
    m.quad(g, pc - 1.0, pc + 1.0, BOTTOM, 0.70, 0.0, "concrete")
    # ---- pipes, ivy
    m.tag = "pipes"
    for u in (-11.95, -25.2):
        m.downpipe(wf, S(u), Z_W - 0.1, 0.0)
    m.tag = "ivy"
    if m.lod == 0:
        m.wallgrid(wf, SILL_T + 0.04, 8.45, "ivy", keep(*hs), S(-23.5), S(-26.55), out=0.035)
        m.wallgrid(wf, SILL_T + 0.04, 5.50, "ivy", keep(*hs), S(-26.55), wf.L - 0.02, out=0.035)
        m.quad(wf, S(-24.2), wf.L - 0.1, 0.0, SILL_T - 0.05, 0.135, "ivy")


def corner_buttress(m, cu, cv, su, sv, wu, wv):
    """Battered corner pier of the west end. (cu, cv): the wall corner; su, sv: which way is out; wu, wv: how far it runs
    back along each wall."""
    m.tag = "buttresses"

    def ring(p, q, z):
        a = [(cu + su * p, cv + sv * q), (cu - su * wu, cv + sv * q), (cu - su * wu, cv - sv * wv), (cu + su * p, cv - sv * wv)]
        if su * sv < 0:
            a = a[::-1]
        return [(x, y, z) for x, y in a]                # counter-clockwise from above: the loft faces out
    lv = [(0.50, 0.42, SILL_T), (0.27, 0.25, 6.05), (0.02, 0.02, 7.15)]
    m.loft([ring(p, q, z) for p, q, z in lv], "stucco")
    b0, b1 = ring(0.60, 0.52, BOTTOM), ring(0.60, 0.52, BASE_T)
    m.loft([b0, b1], "brick")
    m.loft([ring(0.66, 0.58, BASE_T), ring(0.66, 0.58, SILL_T - 0.05), ring(0.50, 0.42, SILL_T + 0.05)], "stucco")
    m.poly(ring(0.66, 0.58, BASE_T)[::-1], "stucco", (0, 0, -1))
    wfw = WF((cu + su * 0.60, cv + sv * 0.52), (cu + su * 0.60, cv - sv * wv))
    if wfw.n[0] * su < 0:
        wfw = WF(wfw.p1, wfw.p0)
    c = wfw.L / 2
    m.picture(wfw, c - 0.45, c + 0.45, 0.22, 1.12, 0.015, "dia")


def west_block(m):
    top = Z_W - DROP
    # ---- west end: blank, framed, the frieze under the eaves
    wf = wall(W_END)
    L = wf.L
    m.tag = "walls"
    m.wallgrid(wf, SILL_T, top, "stucco")
    base(m, W_END, "A")
    m.tag = "ornament"
    m.strip(wf, 1.75, L - 1.75, 8.42, "frieze", 0.02, phase=0.3, rim="brickred")
    m.frame_lines(wf, 1.95, L - 1.95, 1.80, 7.50)
    corner_buttress(m, -41.7, -6.0, -1, -1, 0.30, 1.75)
    corner_buttress(m, -41.7, 6.8, -1, 1, 1.75, 1.75)
    # ---- lawn side of the west block: arched doorway in the corner, four windows a floor
    wf = wall(WB_S)
    ss = (3.05, 4.50, 5.95, 7.38)                                             # PHOTO
    hs = [single(m, wf, s, 0.98, 1.72, 4.05, leaves=2, cols=1, rows=2, top_cols=2) for s in ss]
    hs.append(group(m, wf, ss, 1.0, 5.62, 8.30, rows=2, seed=5))
    ar = Hole(0.42, 1.72, 0.12, 3.62, arch=True)
    m.tag = "walls"
    m.wallgrid(wf, SILL_T, top, "stucco", [ar] + keep(*hs))
    m.wallgrid(wf, BOTTOM, SILL_T, "stucco", [ar], 0.30, 1.76)
    base(m, WB_S, "A", gaps=[(-0.2, 1.76)])
    m.tag = "west porch"
    m.reveal(wf, ar, 0.0, -0.45, "stucco", skip="B")
    m.poly([wf.P(0.42, 0.12, 0.3), wf.P(1.72, 0.12, 0.3), wf.P(1.72, 0.12, -2.2), wf.P(0.42, 0.12, -2.2)], "concrete", (0, 0, 1))
    m.poly([wf.P(0.42, 0.12, 0.3), wf.P(1.72, 0.12, 0.3), wf.P(1.72, BOTTOM, 0.3), wf.P(0.42, BOTTOM, 0.3)], "concrete", wf.n3())
    m.poly([wf.P(0.42, 3.7, -0.45), wf.P(1.72, 3.7, -0.45), wf.P(1.72, 3.7, -2.2), wf.P(0.42, 3.7, -2.2)], "stuccoS", (0, 0, -1))
    for s, sg in ((0.42, 1), (1.72, -1)):
        m.poly([wf.P(s, 0.12, -0.45), wf.P(s, 0.12, -2.2), wf.P(s, 3.7, -2.2), wf.P(s, 3.7, -0.45)], "stucco", mul(wf.d3(), sg))
    m.quad(wf, 0.42, 1.72, 0.12, 3.7, -2.2, "stuccoS")
    flat_doors(m, wf, 0.55, 1.59, 0.12, 2.28, 2.35, -2.18, leaves=1)
    m.wbox(wf, 1.72, 2.04, 0.0, 0.13, BOTTOM, 2.25, "brick", skip="K")
    m.wbox(wf, 0.95, 1.19, 0.0, 0.05, 3.70, 4.35, "brick", skip="K")
    m.tag = "pipes"
    m.downpipe(wf, wf.L - 0.22, Z_W - 0.1, 0.0)
    # ---- notch on the north side (GUESS)
    for i, ss in ((WB_N, (1.55, 2.95, 4.35)), (NW_W, (1.7, 3.8))):
        w = wall(i)
        hs = [single(m, w, s, 0.98, 1.72, 4.05, leaves=2, cols=1, rows=2) for s in ss] + [group(m, w, ss, 1.0, 5.62, 8.30, rows=2, seed=6 + i, post="stucco")]
        m.tag = "walls"
        m.wallgrid(w, SILL_T, top, "stucco", keep(*hs))
        base(m, i, "A")


class Slope:
    """Top line of the stage gable."""
    breaks = [STAGE["ridge_u"] - (-33.0)]

    def __call__(self, s):
        u = -33.0 + s
        S = STAGE
        k = (S["ridge"] - S["eave"]) / (S["ridge_u"] - S["u0"])
        return S["ridge"] + S["par"] - k * abs(u - S["ridge_u"])


def stage(m):
    S = STAGE
    top = Slope()
    k = (S["ridge"] - S["eave"]) / (S["ridge_u"] - S["u0"])
    m.tag = "stage"
    # ---- west and east walls up to the verge
    wf = wall(ST_W)
    d = door(m, wf, 2.75, 1.55, 0.92, 3.20, leaves=2, glazed=False, depth=0.2)
    m.tag = "stage"
    m.wallgrid(wf, SILL_T, 11.30, "stucco", keep(d))
    if d is not None:
        for a, b in ((1.9, d.s0), (d.s1, 3.6)):
            m.quad(wf, a, b, 0.92, SILL_T, 0.0, "stucco")
        m.quad(wf, 1.9, 3.6, 0.0, 0.92, 0.0, "brick")
    base(m, ST_W, "A", gaps=[(1.9, 3.6)])
    m.tag = "stage"
    for w in (WF((-33.0, S["v1"]), (-33.0, -6.0)), WF((-25.9, -10.2), (-25.9, S["v1"]))):
        m.quad(w, 0, w.L, 8.2, 11.30, 0.0, "stucco")
    # ---- the coped gable on the lawn side
    wf = wall(ST_S)
    L = wf.L
    n = Hole(L / 2 - 0.28, L / 2 + 0.28, 9.65, 10.75, arch=True)
    m.wallgrid(wf, SILL_T, 11.2, "stucco", [n], top=top)
    m.reveal(wf, n, 0.0, -0.25, "stucco")
    m.poly([wf.P(x, y, -0.25 if not m.lod else 0.0) for x, y in n.loop(m.arc_seg)], "dark", wf.n3())
    base(m, ST_S, "A")
    m.tag = "stage"
    w = wall(ST_E)
    m.wallgrid(w, SILL_T, 11.3, "stucco")
    base(m, ST_E, "A")
    m.tag = "stage"
    if not m.lod:                                                              # barred openings in the brick base
        for s in (1.3, 2.7, 4.4, 5.8):
            m.quad(wf, s - 0.24, s + 0.24, 0.38, 0.66, 0.066, "dark")
            for j in range(4):
                x = s - 0.18 + 0.12 * j
                m.wbox(wf, x - 0.01, x + 0.01, 0.06, 0.075, 0.38, 0.66, "rail", skip="K")
    t = 0.75
    for a, b in ((0.0, top.breaks[0]), (top.breaks[0], L)):
        za, zb = top(a), top(b)
        a2, b2 = a - (0.07 if a == 0 else 0), b + (0.07 if b == L else 0)
        za2, zb2 = za - (0.07 * k if a == 0 else 0), zb - (0.07 * k if b == L else 0)
        up = (0, 0, 1)
        m.poly([wf.P(a2, za2 + 0.12, 0.07), wf.P(b2, zb2 + 0.12, 0.07), wf.P(b2, zb2 + 0.12, -t - 0.07), wf.P(a2, za2 + 0.12, -t - 0.07)], "stucco", up)
        for o, sg in ((0.07, 1), (-t - 0.07, -1)):
            m.poly([wf.P(a2, za2, o), wf.P(b2, zb2, o), wf.P(b2, zb2 + 0.12, o), wf.P(a2, za2 + 0.12, o)], "stucco", mul(wf.n3(), sg))
        m.poly([wf.P(a2, za2, 0.07), wf.P(b2, zb2, 0.07), wf.P(b2, zb2, 0.0), wf.P(a2, za2, 0.0)], "stucco", (0, 0, -1))
        m.poly([wf.P(a, 9.0, -t), wf.P(b, 9.0, -t), wf.P(b, zb, -t), wf.P(a, za, -t)], "stucco", mul(wf.n3(), -1))
    for s, sg, zz in ((-0.07, -1, top(0) - 0.07 * k), (L + 0.07, 1, top(L) - 0.07 * k)):
        m.poly([wf.P(s, zz, 0.07), wf.P(s, zz, -t - 0.07), wf.P(s, zz + 0.12, -t - 0.07), wf.P(s, zz + 0.12, 0.07)], "stucco", mul(wf.d3(), sg))
    for s, sg in ((0.0, -1), (L, 1)):
        m.poly([wf.P(s, 11.2, 0), wf.P(s, 11.2, -t), wf.P(s, top(s), -t), wf.P(s, top(s), 0)], "stucco", mul(wf.d3(), sg))
    # ---- roof: ridge along v
    m.tag = "roof"
    v0, v1 = S["v0"] + t, S["v1"] - 0.5
    run_w, run_e = S["ridge_u"] - S["u0"], S["u1"] - S["ridge_u"]
    m.slope((S["u0"], v1), (S["u0"], v0), S["eave"], k, run_w, "cut", "cut")
    m.slope((S["u1"], v0), (S["u1"], v1), S["ridge"] - k * run_e, k, run_e, "cut", "cut")
    m.ridge_tiles((S["ridge_u"], v0, S["ridge"] + 0.02), (S["ridge_u"], v1, S["ridge"] + 0.02), "tile", r=0.13)
    for u, sg in ((S["u0"], -1), (S["u1"], 1)):
        w = WF((u, v1), (u, v0)) if sg < 0 else WF((u, v0), (u, v1))
        m.wbox(w, 0, w.L, -0.32, 0.03, 11.18, 11.36, "soffit", skip="K")
    # ---- north gable with its chimney
    m.tag = "stage"
    g = WF((-25.9, S["v1"]), (-33.0, S["v1"]))
    m.poly([g.P(0, 10.0, 0), g.P(g.L, 10.0, 0), g.P(g.L, top(0), 0), g.P(g.L - top.breaks[0], top(top.breaks[0]), 0), g.P(0, top(L), 0)], "stucco", g.n3())
    m.poly([g.P(0, 10.0, -0.5), g.P(g.L, 10.0, -0.5), g.P(g.L, top(0), -0.5), g.P(g.L - top.breaks[0], top(top.breaks[0]), -0.5), g.P(0, top(L), -0.5)], "stucco", mul(g.n3(), -1))
    q = [(g.L, top(0)), (g.L - top.breaks[0], top(top.breaks[0])), (0, top(L))]
    for (a, za), (b, zb) in zip(q[:-1], q[1:]):
        m.poly([g.P(a, za, 0.04), g.P(b, zb, 0.04), g.P(b, zb, -0.54), g.P(a, za, -0.54)], "stone", (0, 0, 1))
    m.box(-29.0, -27.5, S["v1"], 3.3, 10.2, 13.1, "stucco", skip="B")
    m.box(-29.08, -27.42, S["v1"] - 0.58, 3.38, 13.1, 13.25, "stone", skip="")
    m.box(-29.0, -27.5, S["v1"] - 0.5, S["v1"], 12.0, 13.1, "stucco", skip="BN")


def bigwin(m, wf, s, w, z0, z1):
    """Assembly hall window: dark timber posts and rail, small cream panes."""
    h = Hole(s - w / 2, s + w / 2, z0, z1)
    m.tag = "windows"
    if m.lod:
        m.window(wf, h, 0.012, pic="big")
        return None
    o = -0.24
    m.reveal(wf, h, 0.0, o, "brown", sill="stone")
    m.quad(wf, h.s0, h.s1, z0, z1, o, "glass")
    m.quad(wf, h.s0 + 0.5, h.s1 - 0.5, z0 + 0.1, z0 + (z1 - z0) * 0.8, o + 0.004, "blind")
    zr = z0 + (z1 - z0) * 0.80
    p, side = 0.10, 0.46
    for a, b in ((h.s0, h.s0 + p), (h.s1 - p, h.s1), (h.s0 + side, h.s0 + side + p), (h.s1 - side - p, h.s1 - side)):
        m.wbox(wf, a, b, o, o + 0.11, z0, z1, "brown", skip="KTB")
    for a, b in ((z0, z0 + p), (zr - p / 2, zr + p / 2), (z1 - p, z1)):
        m.wbox(wf, h.s0, h.s1, o, o + 0.10, a, b, "brown", skip="KLR")
    cols = [h.s0 + p + (side - p) / 2] + [h.s0 + side + p + (w - 2 * side - 2 * p) * k / 5 for k in range(1, 5)] + [h.s1 - p - (side - p) / 2]
    for x in cols:
        m.wbox(wf, x - 0.014, x + 0.014, o, o + 0.035, z0 + p, z1 - p, "cream", skip="KTB")
    for j in range(1, 10):
        z = z0 + p + (zr - z0 - p) * j / 8 if j < 8 else zr + (z1 - zr) * (j - 7.5) / 2.2
        m.wbox(wf, h.s0 + p, h.s1 - p, o, o + 0.03, z - 0.014, z + 0.014, "cream", skip="KLR")
    return h


def hall(m):
    # ---- assembly hall, lawn side
    wf = wall(HALL1)
    top = Z_S1 - DROP
    hs = [bigwin(m, wf, s, 2.7, 1.66, 6.62) for s in (2.75, 7.05, 11.35)]      # PHOTO: the right one; GUESS: the other two
    m.tag = "walls"
    m.wallgrid(wf, SILL_T, top, "stucco", keep(*hs))
    base(m, HALL1, "A")
    if not m.lod:
        for s in (4.9, 9.2, 13.6):
            for dx in (-0.14, 0.14):
                m.quad(wf, s + dx - 0.07, s + dx + 0.07, 7.22, 7.36, 0.004, "dark")
    w = wall(HJOG)
    m.tag = "walls"
    m.wallgrid(w, SILL_T, top, "stucco")
    base(m, HJOG, "A")
    m.tag = "pipes"
    m.downpipe(wf, wf.L - 0.22, Z_S1 - 0.1, 0.0)
    brick_arch(m)
    # ---- the walls of the gap (GUESS)
    for i in (H2E, H2J):
        w = wall(i)
        m.tag = "walls"
        m.wallgrid(w, SILL_T, 7.3 if i == H2E else 8.7, "stucco")     # H2E: the piece above it follows the roof, see roofs()
        base(m, i, "A")
    w = wall(GAP_W)
    ss = (2.2, 4.5, 6.8, 9.1)
    hs = [single(m, w, s, 1.2, 1.72, 4.0, leaves=2, cols=2, rows=3, top_cols=4) for s in ss] + [single(m, w, s, 1.2, 5.7, 7.9, leaves=2, cols=2, rows=3, top_cols=4) for s in ss]
    m.tag = "walls"
    m.wallgrid(w, SILL_T, Z_W - DROP, "stucco", keep(*hs))
    base(m, GAP_W, "A")
    w = wall(LINK)
    m.tag = "walls"
    m.wallgrid(w, SILL_T, Z_LINK - DROP, "stucco")
    base(m, LINK, "A")
    m.tag = "walls"
    u0, u1, v0, v1, z = ELEV
    ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    m.prism(ring, BASE_T, z, "stucco", top=None, skip=(2,))
    m.prism(offset_path(ring, 0.04), BOTTOM, BASE_T, "brick", skip=(2,))
    m.poly([(*p, BASE_T) for p in offset_path(ring, 0.04)], "stone", (0, 0, 1))
    m.prism(offset_path(ring, 0.06), z - 0.02, z + 0.12, "stone", top="deck", bottom="stone")


def brick_arch(m):
    """The round arch in fanned brick on the lawn side of the assembly hall."""
    A = S_ARCH
    wf = wall(HALL2)
    c = A["u"] + 10.9
    r, sp = A["r"], A["spring"]
    top = Z_S2 - DROP
    ar = Hole(c - r, c + r, FLOOR_S, sp + r, arch=True)
    m.tag = "walls"
    m.wallgrid(wf, SILL_T, top, "stucco", [ar])
    m.wallgrid(wf, BOTTOM, SILL_T, "stucco", [ar], c - 2.45, c + 2.45)
    base(m, HALL2, "A", gaps=[(c - 2.42, c + 2.42)])
    m.tag = "brick arch"
    if m.lod:
        m.arch_ring(wf, c, sp, r, 2.52, "atlas", out=0.05, uv="box")
        for k in range(len(m.faces) - m.arc_seg, len(m.faces)):
            m.fuv[k] = [m.swatches["brickred"]] * len(m.faces[k])
        for sg in (-1, 1):
            a, b = sorted((c + sg * r, c + sg * 2.42))
            m.wbox(wf, a, b, 0, 0.08, BOTTOM, 1.80, "brickred", skip="KB")
            m.wbox(wf, a, b, 0, 0.14, 1.80, sp, "stone", skip="K")
        m.reveal(wf, ar, 0.05, A["back"], "brickred", sill="concrete")
        m.poly([wf.P(x, y, A["back"]) for x, y in ar.loop(m.arc_seg)], "glass", wf.n3())
        flat_doors(m, wf, c - r, c + r, FLOOR_S, 2.55, 2.67, A["back"] + 0.02)
    else:
        tx = (8 * 0.2035, 24 * 0.0665)
        m.arch_ring(wf, c, sp, r, r + 0.21, "brick", out=0.02, tex=tx, rim=False)
        m.arch_ring(wf, c, sp, r + 0.21, 2.36, "brick", out=0.055, tex=tx, rim=False)
        n = 40                                                                 # outer edge: every other pair of bricks stands proud
        for k in range(n):
            t0, t1 = math.pi * (k + 0.06) / n, math.pi * (k + 0.94) / n
            o = 0.15 if k % 2 == 0 else 0.12
            q = lambda rr, t, oo: wf.P(c + rr * math.cos(t), sp + rr * math.sin(t), oo)            # noqa: E731
            uv = [(0.0, k * 0.133), (0.0, k * 0.133 + 0.12), (0.11, k * 0.133 + 0.12), (0.11, k * 0.133)]
            m.poly([q(2.34, t0, o), q(2.34, t1, o), q(2.53, t1, o), q(2.53, t0, o)], "brick", wf.n3(), uv=uv)
            tm = (t0 + t1) / 2
            rad = add(mul(wf.d3(), math.cos(tm)), (0, 0, math.sin(tm)))
            tan = add(mul(wf.d3(), -math.sin(tm)), (0, 0, math.cos(tm)))
            m.poly([q(2.53, t0, o), q(2.53, t1, o), q(2.53, t1, 0), q(2.53, t0, 0)], "brick", rad, uv=uv)
            m.poly([q(2.34, t0, o), q(2.34, t1, o), q(2.34, t1, 0.05), q(2.34, t0, 0.05)], "brick", mul(rad, -1), uv=uv)
            for t, sg in ((t0, -1), (t1, 1)):
                m.poly([q(2.34, t, o), q(2.53, t, o), q(2.53, t, 0), q(2.34, t, 0)], "brick", mul(tan, sg), uv=uv)
        for sg in (-1, 1):                                                     # posts and their bowl-shaped capitals
            a, b = sorted((c + sg * r, c + sg * 2.40))
            m.wbox(wf, a, b, 0, 0.09, BOTTOM, 1.95, "brick", skip="KBT")
            mid, hw = c + sg * (r + 2.44) / 2, (2.52 - r + 0.10) / 2
            pts = [(mid + hw * math.cos(math.pi + math.pi * i / 16), sp - 0.12 + 0.50 * math.sin(math.pi + math.pi * i / 16)) for i in range(17)]
            pts = [(mid - hw, sp)] + pts + [(mid + hw, sp)]
            m.poly([wf.P(x, y, 0.20) for x, y in pts], "stone", wf.n3())
            for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
                back = -0.02 if abs((x0 + x1) / 2 - c) > r else -0.35
                m.poly([wf.P(x0, y0, 0.20), wf.P(x1, y1, 0.20), wf.P(x1, y1, back), wf.P(x0, y0, back)], "stone",
                       add(mul(wf.d3(), (x0 + x1) / 2 - mid), (0, 0, (y0 + y1) / 2 - sp - 0.05)))
            m.poly([wf.P(mid - hw, sp, 0.20), wf.P(mid + hw, sp, 0.20), wf.P(mid + hw, sp, -0.02), wf.P(mid - hw, sp, -0.02)], "stone", (0, 0, 1))
        m.reveal(wf, ar, 0.02, A["back"], "brick", sill="concrete")
        o1 = A["back"]
        m.poly([wf.P(x, y, o1) for x, y in ar.loop(m.arc_seg)], "glass", wf.n3())
        zd = 2.55
        for a, b, z0, z1 in ((c - r, c - 0.98, FLOOR_S, zd), (c + 0.98, c + r, FLOOR_S, zd), (c - r, c + r, zd, zd + 0.12)):
            m.wbox(wf, a, b, o1, o1 + 0.12, z0, z1, "door", skip="K")
        for k in range(1, 4):
            t = math.pi * k / 4
            m.wbox(wf, c - 0.03 + (r - 0.1) * math.cos(t) * 0.55, c + 0.03 + (r - 0.1) * math.cos(t) * 0.55, o1, o1 + 0.07, zd + 0.1, sp + math.sqrt(max(0.0, r * r - (0.6 * r * math.cos(t)) ** 2)) - 0.02, "door", skip="KTB")
        m.quad(wf, c - 0.98, c + 0.98, FLOOR_S, zd, o1 + 0.01, "dark")
        leaf(m, wf, c - 0.97, c - 0.006, FLOOR_S + 0.015, zd - 0.01, o1 + 0.09, "L", "door_lawn_left")
        leaf(m, wf, c + 0.006, c + 0.97, FLOOR_S + 0.015, zd - 0.01, o1 + 0.09, "R", "door_lawn_right")
        m.tag = "brick arch"
        # ---- lantern on its bracket
        z = sp + 2.30
        m.wbox(wf, c - 0.09, c + 0.09, 0.05, 0.16, z - 0.18, z + 0.18, "bronze", skip="K")
        m.wbox(wf, c - 0.03, c + 0.03, 0.10, 0.86, z + 0.06, z + 0.12, "bronze", skip="K")
        m.cyl(wf.P(c, z - 0.14, 0.12), wf.P(c, z + 0.07, 0.62), 0.018, "bronze", n=6)
        p = wf.P(c, 0, 0.78)
        m.cyl(wf.P(c, z - 0.42, 0.78), wf.P(c, z + 0.08, 0.78), 0.014, "bronze", n=6)
        zz = z - 0.42
        m.lathe(p[:2], [(0.20, zz - 0.16), (0.05, zz + 0.02), (0.02, zz + 0.05)], "bronze", n=6, smooth=False, cap0="bronze")
        m.lathe(p[:2], [(0.10, zz - 0.52), (0.165, zz - 0.17)], "lamp", n=6, smooth=False)
        m.lathe(p[:2], [(0.02, zz - 0.62), (0.11, zz - 0.55), (0.11, zz - 0.51)], "bronze", n=6, smooth=False, cap1="bronze")
        for j in range(6):
            t = 2 * math.pi * j / 6
            m.cyl((p[0] + 0.103 * math.cos(t), p[1] + 0.103 * math.sin(t), zz - 0.52), (p[0] + 0.17 * math.cos(t), p[1] + 0.17 * math.sin(t), zz - 0.16), 0.009, "bronze", n=4)
        m.quad(wf, c - 4.0 - 0.15, c - 4.0 - 0.01, 6.55, 6.69, 0.004, "dark")
        m.quad(wf, c - 4.0 + 0.09, c - 4.0 + 0.23, 6.55, 6.69, 0.004, "dark")
    # ---- walk with its low walls and brick piers
    W = WALK
    m.tag = "walk"
    v0, v1 = -11.1, W["v1"]
    a = A["u"]
    m.poly([(a - W["off"], v0, FLOOR_S), (a - W["off"], v1 - 0.9, 0.12), (a + W["off"], v1 - 0.9, 0.12), (a + W["off"], v0, FLOOR_S)], "concrete", (0, 0, 1))
    m.poly([(a - W["off"], v1 - 0.9, BOTTOM), (a + W["off"], v1 - 0.9, BOTTOM), (a + W["off"], v1 - 0.9, 0.12), (a - W["off"], v1 - 0.9, 0.12)], "concrete", (0, -1, 0))
    for sg in (-1, 1):
        u0, u1 = sorted((a + sg * W["off"], a + sg * (W["off"] + W["t"])))
        m.box(u0, u1, v1, v0 - 0.10, BOTTOM, W["top"], "stucco", skip="BTN")
        m.box(u0 - 0.03, u1 + 0.03, v1, v0 - 0.10, W["top"], W["top"] + 0.07, "brick", skip="BN" if m.lod else "N")
        m.box(a + sg * W["off"] - 0.02, a + sg * W["off"] + 0.02, v1 - 0.9, v1, BOTTOM, 0.12, "concrete", skip="BNS")
        pc = (a + sg * (W["off"] + 0.17), v1 - 0.42)
        oc = [(pc[0] + 0.50 * math.cos(math.pi / 8 + math.pi / 4 * k), pc[1] + 0.50 * math.sin(math.pi / 8 + math.pi / 4 * k)) for k in range(8)]
        m.prism(oc, BOTTOM, 0.86, "brick")
        oc = [(pc[0] + 0.55 * math.cos(math.pi / 8 + math.pi / 4 * k), pc[1] + 0.55 * math.sin(math.pi / 8 + math.pi / 4 * k)) for k in range(8)]
        m.prism(oc, 0.86, 1.06, "stone", top="stone", bottom="stone")
        u = a + sg * (W["off"] - 0.35)
        m.rail([(u, v0 - 0.5, FLOOR_S + 0.88), (u, (v0 + v1) / 2, 1.10), (u, v1 - 0.3, 1.00)], posts=(0, 1, 2), z0=0.05)
    if m.lod == 0:                                                             # creeper beside the arch and on the stage
        m.tag = "ivy"
        m.quad(wf, c + 2.56, wf.L - 0.02, SILL_T + 0.05, 5.1, 0.03, "ivy")
        m.quad(wf, c + 0.6, wf.L - 0.02, 5.1, Z_S2 - DROP, 0.03, "ivy")
        w = wall(ST_S)
        n = Hole(w.L / 2 - 0.36, w.L / 2 + 0.36, 9.55, 10.85)
        m.wallgrid(w, SILL_T + 0.05, 11.3, "ivy", [n], 0.02, w.L - 0.02, out=0.03)
        w = wall(ST_W)
        m.quad(w, 3.62, w.L - 0.02, SILL_T + 0.05, 11.1, 0.03, "ivy")
        m.quad(w, 0.35, 3.62, 3.4, 8.3, 0.03, "ivy")


# =================================================================================================== roofs
PE = [(35.85, 13.85), (4.45, 13.85), (4.45, -18.2), (13.5, -18.2), (13.5, -15.1), (26.8, -15.1), (26.8, -18.2), (35.85, -18.2)]       # MAP + 0.12


def roofs(m):
    m.tag = "roof"
    RE, RW, RH = RUN_E, RUN_W, RUN_H
    z = Z_E

    def edge(p0, p1, z, sl, run, a, b, wall_d, ca, cb, drop=DROP, eave=True, clip=(0.0, 0.0)):
        m.tag = "roof"
        m.slope(p0, p1, z, sl, run, a, b)
        if eave:
            m.tag = "eaves"
            w = WF(p0, p1)
            q0, q1 = w.P(clip[0], 0)[:2], w.P(w.L - clip[1], 0)[:2]
            m.eave(q0, q1, wall_d, z, c0=ca, c1=cb, drop=drop)

    e = 1.15
    edge(PE[0], PE[1], z, SL, RE, "hip", "cut", e, 1, 0)
    edge((4.45, 7.2), PE[2], z, SL, RE, "cut", "hip", e, 0, 1, clip=(3.8, 0))
    edge(PE[2], PE[3], z, SL, RE, "hip", "hip", 1.10, 1, 1)
    edge(PE[3], PE[4], z, SL, RE, "hip", "valley", 1.10, 1, -1)
    edge(PE[4], PE[5], z, SL, RE, "valley", "valley", 1.10, -1, -1)
    edge(PE[5], PE[6], z, SL, RE, "valley", "hip", 1.10, -1, 1)
    edge(PE[6], PE[7], z, SL, RE, "hip", "hip", 1.10, 1, 1)
    edge(PE[7], PE[0], z, SL, RE, "hip", "hip", e, 1, 1)
    # west part
    zw = Z_W
    edge((4.6, 13.5), (-35.45, 13.5), zw, SL, RW, "cut", "hip", 1.15, 0, 1)
    edge((-35.45, 13.5), (-35.45, 7.9), zw, SL, RW, "hip", "valley", 1.15, 1, -1)
    edge((-35.45, 7.9), (-42.85, 7.9), zw, SL, RW, "valley", "hip", 1.10, -1, 1)
    edge((-42.85, 7.9), (-42.85, -7.15), zw, SL, RW, "hip", "hip", 1.15, 1, 1)
    edge((-42.85, -7.15), (-33.0, -7.15), zw, SL, RW, "hip", "cut", 1.15, 1, 0)
    # hall and link
    edge((-25.9, -11.35), (-11.95, -11.35), Z_S1, SLH, RH, "cut", "cut", 1.15, 0, 0)
    edge((-12.05, -12.30), (-1.45, -12.30), Z_S2, SLH, RH + 0.95, "cut", "cut", 1.20, 0, 0)
    edge((-0.55, -8.9), (-0.55, 2.7), zw, SL, 2.5, "cut", 2.6, 1.15, 0, 0)
    edge((-0.55, 2.7), (4.45, 2.7), Z_LINK, 0.64, 4.2, 2.6, 4.2, 0.90, 0, 0)
    m.tag = "roof"
    # ends of planes that stop in the open, all in stucco or dark board
    def tri(pts, n, mat="stucco"):
        m.poly(pts, mat, n)
    ze = lambda v: Z_E + SL * (13.85 - v)                                      # noqa: E731
    tri([(4.6, 13.5, 8.0), (4.6, 13.5, zw), (4.6, 13.5 - RW, zw + SL * RW), (4.6, 13.5 - RW, 9.0)], (1, 0, 0))
    tri([(4.58, 13.5, 8.0), (4.58, 13.5, zw - DROP), (4.58, 12.35, zw - DROP), (4.58, 12.35, 8.47)], (-1, 0, 0))   # its back, seen below the soffit
    tri([(4.6, 13.5 - RW, 9.7), (4.6, 13.5 - RW, zw + SL * RW), (4.6, 10.2, DECK_W + 0.04), (4.6, 10.2, 10.1)], (1, 0, 0))
    k2 = RH + 0.95
    for u, sg in ((-12.05, -1), (-1.45, 1)):
        tri([(u, -12.30, Z_S2 - 0.17), (u, -12.30, Z_S2), (u, -12.30 + k2, Z_S2 + SLH * k2), (u, -12.30 + k2, Z_S2 + SLH * k2 - 0.35)], (sg, 0, 0), "soffit")
        tri([(u, -12.30, Z_S2 - DROP), (u, -12.30 + k2, Z_S2 + SLH * k2 - 0.35), (u - sg * 1.2, -12.30 + k2, Z_S2 + SLH * k2 - 0.35), (u - sg * 1.2, -12.30, Z_S2 - DROP)], (0, -0.5, -1), "soffit")
    tri([(-2.6, -11.1, 7.3), (-2.6, -11.1, 8.3), (-2.6, -12.30 + k2, 10.4), (-2.6, -12.30 + k2, 7.3)], (1, 0, 0))
    tri([(-2.4, -8.9, 8.6), (-0.55, -8.9, 8.6), (-0.55, -8.9, zw), (-2.4, -8.9, zw + SL * 1.85)], (0, -1, 0))   # stops under the hall roof
    # ---- hips and crests
    if True:
        cr = "tile"
        inE = offset_path(PE, -RE)
        zc = z + SL * RE - 0.08                             # the open lower edges sink into the tiles, or the sky shows below them
        h = lambda p, zz: (p[0], p[1], zz)                                     # noqa: E731
        for i in (0, 2, 3, 6, 7):
            m.ridge_tiles(h(PE[i], z - 0.03), h(inE[i], zc), cr, r=0.13)
        ring = [inE[0], (inE[1][0], inE[0][1]), (inE[1][0], 7.2)]
        ring = [(4.45, inE[0][1]), inE[0], inE[7], inE[6], inE[5], inE[4], inE[3], inE[2], (inE[2][0], 7.2)]
        for a, b in zip(ring[:-1], ring[1:]):
            m.ridge_tiles(h(a, zc), h(b, zc), cr, r=0.12)
        zt = zw + SL * RW - 0.08
        Wp = [(-35.45, 13.5), (-42.85, 7.9), (-42.85, -7.15)]
        Wi = [(-35.45 + RW, 13.5 - RW), (-42.85 + RW, 7.9 - RW), (-42.85 + RW, -7.15 + RW)]
        for a, b in zip(Wp, Wi):
            m.ridge_tiles(h(a, zw - 0.03), h(b, zt), cr, r=0.13)
        for a, b in (((4.6, 13.5 - RW), Wi[0]), (Wi[0], (Wi[0][0], 7.9 - RW)), ((Wi[0][0], 7.9 - RW), Wi[1]), (Wi[1], Wi[2]), (Wi[2], (-33.0, Wi[2][1]))):
            m.ridge_tiles(h(a, zt), h(b, zt), cr, r=0.12)
        zh = Z_S1 + SLH * RH - 0.09
        m.ridge_tiles((-25.9, -8.15, zh), (-1.45, -8.15, zh), cr, r=0.12)
        m.ridge_tiles((-3.05, -8.15, zw + SL * 2.5 - 0.08), (-3.05, 5.3, zw + SL * 2.5 - 0.08), cr, r=0.12)
        m.ridge_tiles((-3.05, 6.9, 10.21), (8.55, 6.9, 10.21), cr, r=0.12)
    # ---- decks behind the tile skirts. LIDAR
    m.tag = "decks"
    D = "deck"
    d = offset_path(PE, -(RE - 0.06))
    m.poly([(x, y, DECK_E) for x, y in d], D, (0, 0, 1))
    m.poly([(8.62, 10.28, DECK_W), (4.6, 10.28, DECK_W), (4.6, 13.5 - RW + 0.05, DECK_W), (-33.0, 13.5 - RW + 0.05, DECK_W), (-33.0, 1.9, DECK_W), (-3.1, 1.9, DECK_W), (-3.1, 6.85, DECK_W), (8.62, 6.85, DECK_W)], D, (0, 0, 1))
    m.poly([(8.6, 6.8, DECK_W - 0.1), (8.6, 9.8, DECK_W - 0.1), (8.6, 9.8, DECK_E), (8.6, 6.8, DECK_E)], D, (-1, 0, 0))
    m.poly([(-33.0, -7.15 + RW - 0.05, DECK_W), (-33.0, 11.0, DECK_W), (-33.05, 11.0, DECK_W), (-33.05, 7.9 - RW + 0.05, DECK_W), (-42.85 + RW - 0.05, 7.9 - RW + 0.05, DECK_W), (-42.85 + RW - 0.05, -7.15 + RW - 0.05, DECK_W)], D, (0, 0, 1))
    zh = Z_S1 + SLH * RH
    m.box(-25.9, -11.7, -8.2, -7.7, WELL - 0.3, zh - 0.04, D, skip="BSWE")
    m.poly([(-25.9, -7.7, WELL), (-11.7, -7.7, WELL), (-11.7, 1.6, WELL), (-25.9, 1.6, WELL)], D, (0, 0, 1))
    m.poly([(-11.7, -8.2, DECK_H), (-3.0, -8.2, DECK_H), (-3.0, 1.95, DECK_H), (-11.7, 1.95, DECK_H)], D, (0, 0, 1))
    m.poly([(-11.7, -7.7, WELL), (-11.7, 1.6, WELL), (-11.7, 1.6, DECK_H), (-11.7, -7.7, DECK_H)], "stucco", (-1, 0, 0))
    m.box(-25.9, -11.7, 1.6, 2.0, WELL - 0.1, 10.52, "stucco", skip="BWE", top="stone")
    m.poly([(-3.0, 1.95, DECK_W - 0.05), (-11.7, 1.95, DECK_W - 0.05), (-11.7, 1.95, DECK_H), (-3.0, 1.95, DECK_H)], D, (0, 1, 0))
    # ---- what stands on them
    m.tag = "plant"
    m.box(-19.2, -15.3, -3.2, 0.1, WELL - 0.05, 12.1, "wallgrey", skip="B")
    m.box(17.4, 25.4, -0.3, 3.4, DECK_E - 0.05, 11.58, "wallgrey", skip="B", top="deck")
    for u in (13.4, 25.5):
        m.box(u - 0.7, u + 0.7, 4.8, 6.1, DECK_E - 0.05, 11.75, "stucco", skip="B")
        m.box(u - 0.78, u + 0.78, 4.72, 6.18, 11.75, 11.92, "stone", skip="")


def light_stop(m):
    """A dark skin 0.4 m inside the walls. Nobody sees it; it keeps the sun, which comes in through the back of the far
    walls, from drawing bright lines on the ground along the walls on the shady side."""
    m.tag = "light stop"
    q = offset_path(P, -0.40)
    porches = {N_E: [(34.7 - C_E - 2.0, 34.7 - C_E + 2.0)], HALL2: [(S_ARCH["u"] + 10.9 - 1.5, S_ARCH["u"] + 10.9 + 1.5)], N_W: [(5.6 + 9.8 - 1.1, 5.6 + 9.8 + 1.1)], WB_S: [(-1.0, 2.1)]}
    for i in range(len(P)):
        wf = wall(i)
        key = m.island()
        for a, b in spans(wf.s_of(q[i]), wf.s_of(q[(i + 1) % len(P)]), porches.get(i, ())):
            z0, z1, k = BOTTOM, 7.7, 0.04
            m.poly([wf.P(a, z0, -0.40), wf.P(b, z0, -0.40), wf.P(b, z1, -0.40), wf.P(a, z1, -0.40)], "dark", wf.n3(),
                   isl=(key, [(a * k, z0 * k), (b * k, z0 * k), (b * k, z1 * k), (a * k, z1 * k)]))


def build(lod=0):
    m = Model(NAME if lod == 0 else NAME + "_lod1", lod)
    east_north(m)
    east_lawn(m)
    east_ends(m)
    w = wall(JOG)
    m.quad(w, 0, w.L, SILL_T, Z_E - DROP, 0.0, "stucco")
    base(m, JOG, "A")
    west_north(m)
    west_block(m)
    stage(m)
    hall(m)
    roofs(m)
    light_stop(m)
    return m


# =================================================================================================== data for the game
def solids():
    """[(name, outline, needs_floor)]: where a person can't walk (grid u, v). The first is the walls, with both arched
    porches open. needs_floor marks steps and raised ground that are solid only until the game has floors there."""
    c, A = C_E, N_ARCH
    a, S = S_ARCH["u"], S_ARCH
    main = [(34.76, 12.76), (c + 1.30, 12.76), (c + 1.30, 12.15), (c + 1.62, 11.70), (c + 1.62, 12.7 + A["back"]), (c - 1.62, 12.7 + A["back"]), (c - 1.62, 11.70), (c - 1.30, 12.15), (c - 1.30, 12.76), (5.6, 12.76), (5.6, 12.41),
            (-8.05, 12.41), (-8.05, 12.90), (-8.99, 12.90), (-8.99, 11.45), (-10.61, 11.45), (-10.61, 12.90), (-11.55, 12.90), (-11.55, 12.41),
            (-34.36, 12.41), (-34.36, 6.86), (-39.95, 6.86), (-39.95, 7.32), (-42.30, 7.32), (-42.30, 5.05), (-41.76, 5.05), (-41.76, -4.25), (-42.30, -4.25), (-42.30, -6.52), (-41.40, -6.52), (-41.28, -6.06),
            (-41.28, -3.8), (-39.98, -3.8), (-39.98, -6.06), (-33.06, -6.06), (-33.06, -11.06), (-25.84, -11.06), (-25.84, -10.26), (-10.96, -10.26), (-10.96, -11.2),
            (a - S["r"], -11.2), (a - S["r"], -11.1 - S["back"]), (a + S["r"], -11.1 - S["back"]), (a + S["r"], -11.2), (-2.54, -11.16), (-2.54, -9.46), (-1.64, -9.46), (-1.64, 3.54),
            (0.44, 3.54), (0.44, -0.16), (3.46, -0.16), (3.46, 3.54), (5.54, 3.54), (5.54, -17.16), (12.46, -17.16), (12.46, -14.06), (27.84, -14.06), (27.84, -17.16), (34.76, -17.16)]
    out = [("walls", main, False)]
    W = WALK
    for sg, n in ((-1, "west"), (1, "east")):
        u0, u1 = sorted((a + sg * W["off"], a + sg * (W["off"] + W["t"])))
        out.append(("walk wall " + n, [(u0, W["v1"]), (u1, W["v1"]), (u1, -11.1), (u0, -11.1)], False))
        p = (a + sg * (W["off"] + 0.17), W["v1"] - 0.42)
        out.append(("walk pier " + n, [(p[0] + 0.55 * math.cos(math.pi / 8 + math.pi / 4 * k), p[1] + 0.55 * math.sin(math.pi / 8 + math.pi / 4 * k)) for k in range(8)], False))
    h, foot = STEPS_N["half"], 12.7 + STEPS_N["land"] + STEPS_N["run"] * (STEPS_N["n"] - 1)
    b = c - h
    T = TER
    s0, s1 = T["steps"]
    out += [("north porch and steps", [(c + h, 12.7), (c + 1.30, 12.7), (c + 1.62, 11.70), (c + 1.62, 12.7 + A["back"]), (c - 1.62, 12.7 + A["back"]), (c - 1.62, 11.70), (c - 1.30, 12.7), (b, 12.7), (b, foot + 0.1), (c + h, foot + 0.1)], True),
            ("north ramp", [(b, 12.7), (b - RAMP["len"], 12.7), (b - RAMP["len"], 14.45), (b - 2.1, 14.45), (b - 2.1, 14.74), (b, 14.74)], True),
            ("grey door steps", [(4.0, 12.35), (2.2, 12.35), (2.2, 15.3), (4.0, 15.3)], True),
            ("brick portal steps", [(-8.79, 11.45), (-10.81, 11.45), (-10.81, 14.40), (-8.79, 14.40)], True),
            ("lawn terrace", [(T["u0"] - 0.05, -17.1), (T["u0"] - 0.05, T["v"] - 0.05), (s0, T["v"] - 0.05), (s0, T["v"] - 1.2), (s1, T["v"] - 1.2), (s1, T["v"] - 0.05), (T["u1"] + 0.05, T["v"] - 0.05), (T["u1"] + 0.05, -17.1), (27.9, -17.1), (27.9, -14.0), (12.4, -14.0), (12.4, -17.1)], True)]
    return out


def structure():
    """Outdoor floors, thin walls and solid blocks for structure.json, heights above baseY."""
    c, h, T, R = C_E, STEPS_N["half"], TER, RAMP
    lo, b = -1.1, C_E - STEPS_N["half"]
    A, S, W = N_ARCH, S_ARCH, WALK
    rect = lambda u0, v0, u1, v1: [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]          # noqa: E731
    fl, walls, blocks = [], [], []

    def flight(name, u0, u1, v, z0, z1, n, run, out):
        """n risers from z1 (landing edge at v) down to z0; out: +1 toward 329, -1 toward 149."""
        rise = (z1 - z0) / n
        for k in range(1, n):
            z = z1 - k * rise
            a, e = sorted((v + out * (k - 1) * run, v + out * k * run))
            fl.append({"id": "%s-%d" % (name, k), "ring": rect(u0, a, u1, e), "y": z, "riser": rise})
            for u in (u0, u1):
                walls.append((u, a, u, e, lo, z))

    def level(name, ring, z):
        fl.append({"id": name, "ring": ring, "y": z})
        blocks.append((ring, lo, z - 0.02))

    level("north-landing", [(c + h, 14.45), (c - h, 14.45), (c - h, 12.7), (c - 1.62, 12.7), (c - 1.62, 12.7 + A["back"]), (c + 1.62, 12.7 + A["back"]), (c + 1.62, 12.7), (c + h, 12.7)], FLOOR_N)
    flight("north-steps", c - h, c + h, 14.45, -0.10, FLOOR_N, STEPS_N["n"], STEPS_N["run"], 1)
    fl.append({"id": "north-ramp", "ring": rect(b - R["len"], 12.75, b, 14.40), "slope": ((b - R["len"], 13.5), 0.02, (b, 13.5), FLOOR_N)})
    walls.append((b - R["len"], 14.40, b, 14.40, lo, FLOOR_N + 0.92))                 # railing of the ramp
    blocks.append((rect(b - 2.1, 14.40, b, 14.74), lo, FLOOR_N + 0.02))
    terr = [(T["u0"], T["v"]), (T["u1"], T["v"]), (T["u1"], -17.1), (27.9, -17.1), (27.9, -14.0), (12.4, -14.0), (12.4, -17.1), (T["u0"], -17.1)]
    level("lawn-terrace", terr, TERRACE)
    s0, s1 = T["steps"]
    flight("terrace-steps", s0, s1, T["v"], -0.15, TERRACE, 4, 0.40, -1)
    for a, e in ((T["u0"], s0), (s1, T["u1"])):
        blocks.append((rect(a, T["v"], e, T["v"] + T["t"]), lo, T["top"]))
    for a in (T["u0"], T["u1"] - T["t"]):
        blocks.append((rect(a, T["v"], a + T["t"], -17.1), lo, T["top"]))
    level("grey-door-landing", rect(2.48, 12.35, 3.72, 13.10), 1.25)
    flight("grey-door-steps", 2.48, 3.72, 13.10, 0.0, 1.25, 8, 0.28, 1)
    for a in (2.28, 3.72):
        blocks.append((rect(a, 12.35, a + 0.2, 15.3), lo, 1.3))
    level("brick-portal-landing", rect(-10.8, 11.45, -8.8, 13.35), 0.70)
    flight("brick-portal-steps", -10.8, -8.8, 13.35, 0.0, 0.70, 4, 0.32, 1)
    fl.append({"id": "lawn-arch-floor", "ring": rect(S["u"] - S["r"], -11.3, S["u"] + S["r"], -11.1 - S["back"]), "y": FLOOR_S})
    v0, v1 = -11.1, W["v1"] - 0.9
    fl.append({"id": "lawn-arch-walk", "ring": rect(S["u"] - W["off"], v1, S["u"] + W["off"], v0), "slope": ((S["u"], v1), 0.12, (S["u"], v0), FLOOR_S)})
    blocks = [(ring, lo, 8.0 if name == "walls" else 1.05) for name, ring, needs in solids() if not needs] + blocks
    u, d = S["u"], 0.07                                  # the 1 m ground lies up to 0.2 m above the walk to the brick arch
    ground = [{"name": "walk to the brick arch", "ring": rect(u - W["off"] - 0.6, v1 - 0.5, u + W["off"] + 0.6, v0 + 0.5), "slope": ((u, v1), 0.12 - d, (u, v0), FLOOR_S - d)}]
    return {"floors": fl, "walls": walls, "blocks": blocks, "terrain": ground}


def collision():
    """Outline for the manifest. Steps, ramp and terrace are left open: they are floors in structure.json."""
    return [ring for _, ring, needs in solids() if not needs]


def doors():
    """name, u, v, bearing of the way out (grid du, dv), width, floor, top, nodes, source."""
    A = N_ARCH
    return [("main", C_E, 12.7 + A["back"], (0, 1), 1.9, FLOOR_N, 3.10, ["door_main_left", "door_main_right"], "photo", True, "north arch, 5 steps up, ramp from the west"),
            ("lawn", S_ARCH["u"], -11.1 - S_ARCH["back"], (0, -1), 1.94, FLOOR_S, 2.54, ["door_lawn_left", "door_lawn_right"], "photo", True, "brick arch, step-free entrance on the campus map"),
            ("north-stoop", 3.1, 12.35, (0, 1), 1.0, 1.25, 3.35, [], "photo", False, "grey door, 8 steps up"),
            ("brick-portal", -9.8, 11.45, (0, 1), 1.4, 0.70, 3.0, [], "photo", False, "4 steps up"),
            ("west-corner", -40.63, -3.8, (0, -1), 1.04, 0.12, 2.35, [], "photo", False, "round arch in the south-west corner"),
            ("terrace-west", C_E - 6.05, -14.0, (0, -1), 1.05, TERRACE, 2.70, [], "photo", False, "on the terrace, 4 steps up"),
            ("terrace-east", C_E + 6.05, -14.0, (0, -1), 1.05, TERRACE, 2.70, [], "photo", False, "on the terrace, 4 steps up")]


def floors():
    """Raised ground outdoors that is part of the model: outline (grid u, v) and height."""
    h, b = STEPS_N["half"], C_E - STEPS_N["half"]
    return [{"name": "north landing", "y": FLOOR_N, "outline": [(C_E + h, 12.7), (C_E - h, 12.7), (C_E - h, 14.45), (C_E + h, 14.45)]},
            {"name": "north steps", "y": [FLOOR_N, -0.10], "outline": [(C_E + h, 14.45), (C_E - h, 14.45), (C_E - h, 15.89), (C_E + h, 15.89)]},
            {"name": "ramp", "y": [FLOOR_N, 0.02], "outline": [(b, 12.75), (b - RAMP["len"], 12.75), (b - RAMP["len"], 14.40), (b, 14.40)]},
            {"name": "terrace", "y": TERRACE, "outline": [(TER["u0"], TER["v"]), (TER["u1"], TER["v"]), (TER["u1"], -17.1), (27.9, -17.1), (27.9, -14.0), (12.4, -14.0), (12.4, -17.1), (TER["u0"], -17.1)]},
            {"name": "terrace steps", "y": [TERRACE, -0.15], "outline": [(TER["steps"][0], TER["v"] - 1.6), (TER["steps"][1], TER["v"] - 1.6), (TER["steps"][1], TER["v"]), (TER["steps"][0], TER["v"])]}]


if __name__ == "__main__":
    for lod in (0, 1):
        q = build(lod)
        print("lod", lod, q.tri_count(), "triangles", "skipped", q.skipped, "materials", q.mats)
        for k in sorted(q.count, key=lambda k: -q.count[k]):
            print("   %7d %s" % (q.count[k], k))
