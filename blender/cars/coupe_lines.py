"""Rear drive coupe: every line drawn on its surface. Openings, shut lines, glass, lamps, intakes. Straight views use
plain numbers: SIDE (u, z), FRONT and REAR (y, z), TOP (u, y). Lamps are drawn in slanted views from rough 3D points."""
import numpy as np

import coupe as C
from curves import height_at
from mesh import FRONT, REAR, SIDE, TOP, Cut, View, fine, grow, soft, strip

GAP = 0.0040
ARCH = C.R + 0.030

LAMP = View((0.62, -0.66, -0.42))
BACK = View((-0.90, -0.42, 0.0))
LID = View((-0.60, 0.0, -0.80))


def seen_from(view, pts):
    return view.to2(np.array(pts, float))


def ring(x, r, n=72):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([x + r * np.cos(a), C.R + r * np.sin(a)], -1)


# ---- glass, in the side view and from above
DLO = soft([(1.715, 0.910), (2.060, 1.112), (2.300, 1.196), (2.640, 1.226), (2.960, 1.192), (3.260, 1.098), (3.545, 0.982), (3.420, 0.951), (2.900, 0.935), (2.250, 0.922)],
           [0.02, 0.20, 0.14, 0.18, 0.18, 0.20, 0.012, 0.03, 0.3, 0.3], closed=True, k=8)
SHIELD = soft([(1.500, -0.60), (1.500, 0.0), (1.532, 0.34), (1.640, 0.606), (1.800, 0.586), (2.150, 0.462), (2.108, 0.24), (2.095, 0.0), (2.095, -0.60)], [0, 0.3, 0.2, 0.03, 0.2, 0.05, 0.1, 0.2, 0], closed=True, k=8)
BACKLIGHT = soft([(3.020, -0.6), (3.020, 0.0), (3.012, 0.26), (3.000, 0.400), (3.350, 0.418), (3.690, 0.404), (3.722, 0.25), (3.735, 0.0), (3.735, -0.6)], [0, 0.2, 0.1, 0.05, 0.2, 0.06, 0.1, 0.2, 0], closed=True, k=8)
PILLAR_B = np.array([(2.795, 0.80), (2.725, 1.30), (2.800, 1.30), (2.872, 0.80)])       # black, between door glass and rear side glass

# ---- shut lines
DOOR_FRONT = soft([(1.405, 0.10), (1.400, 0.30), (1.420, 0.60), (1.520, 0.80), (1.715, 0.915)], [0, 0.1, 0.15, 0.1, 0], k=6)
DOOR_REAR = soft([(2.845, 0.940), (2.900, 0.72), (2.905, 0.52), (2.830, 0.30), (2.770, 0.196)], [0, 0.12, 0.12, 0.10, 0], k=6)
DOOR = np.concatenate([DOOR_FRONT[DOOR_FRONT[:, 1] > 0.22][::-1], soft([(1.4005, 0.218), (1.402, 0.196), (1.43, 0.196)], [0, 0.012, 0]), DOOR_REAR[::-1]])
HOOD_SIDE = soft([(0.175, -0.3), (0.175, 0.0), (0.205, 0.26), (0.262, 0.420), (0.470, 0.560), (0.900, 0.590), (1.300, 0.606), (1.600, 0.612), (1.638, 0.602)], [0, 0.2, 0.15, 0.10, 0.12, 0.2, 0.1, 0.01, 0], k=7)
COWL = soft([(1.468, -0.60), (1.468, 0.0), (1.500, 0.34), (1.598, 0.590), (1.622, 0.612), (1.640, 0.606), (1.532, 0.34), (1.500, 0.0), (1.500, -0.60)], [0, 0.2, 0.2, 0.02, 0.01, 0.01, 0.2, 0.3, 0], closed=True, k=7)
# ---- wheel openings, sill
SILL = np.array([(1.10, 0.05), (1.10, 0.168), (3.20, 0.168), (3.20, 0.05)])

# ---- the front face
MOUTH = soft([(-0.2, 0.392), (0.360, 0.392), (0.420, 0.360), (0.500, 0.222), (-0.2, 0.222)], [0, 0.03, 0.03, 0.03, 0], closed=True)
SLOT = soft([(-0.2, 0.505), (0.270, 0.502), (0.285, 0.480), (-0.2, 0.476)], [0, 0.012, 0.012, 0], closed=True)
SIDE_IN = soft([(0.560, 0.415), (0.690, 0.445), (0.735, 0.300), (0.700, 0.225), (0.588, 0.222)], [0.03, 0.03, 0.05, 0.03, 0.03], closed=True)
LIP = np.array([(-0.2, 0.05), (-0.2, 0.182), (0.60, 0.182), (0.95, 0.196), (0.95, 0.05)])
HEAD = soft(seen_from(LAMP, [(0.235, 0.375, 0.600), (0.140, 0.470, 0.545), (0.235, 0.660, 0.555), (0.430, 0.800, 0.590), (0.660, 0.800, 0.712), (0.560, 0.745, 0.735), (0.390, 0.640, 0.690)]), [0.02, 0.05, 0.10, 0.07, 0.008, 0.10, 0.12], closed=True, k=8)
BUMPER_FRONT = soft([(0.50, 0.665), (0.560, 0.590), (0.600, 0.48)], [0, 0.03, 0], k=5)       # from the lamp down to the wheel opening

# ---- the back
def laid(view, back, side):
    """A lamp's outline from points that really lie on the car: (y, z) seen from the end, (u, z) seen from the side."""
    return lambda order: view.to2(np.array([{"e": back, "s": SIDE, "t": TOP}[k].on(C.SKIN, np.array([q]))[0] for k, q in order]))


TAIL = laid(BACK, REAR, SIDE)([("e", (-0.20, 0.925)), ("e", (0.0, 0.925)), ("e", (0.40, 0.925)), ("e", (0.60, 0.918)), ("s", (4.080, 0.898)), ("s", (3.945, 0.878)), ("s", (3.955, 0.852)), ("s", (4.110, 0.838)), ("e", (0.50, 0.834)), ("e", (0.0, 0.834)), ("e", (-0.20, 0.834))])
TAIL = soft(TAIL, [0, 0, 0.1, 0.1, 0.05, 0.012, 0.02, 0.1, 0.1, 0, 0], closed=True, k=7)
PLATE = soft([(-0.2, 0.822), (0.225, 0.822), (0.262, 0.664), (-0.2, 0.664)], [0, 0.03, 0.03, 0], closed=True)
# the lid: one line from the deck over the lip, through the lamps, down and along the foot of the trunk face, just above the bumper's shelf
LID_LINE = soft(laid(LID, REAR, SIDE)([("t", (3.800, -0.20)), ("t", (3.800, 0.0)), ("t", (3.802, 0.38)), ("t", (3.880, 0.525)), ("t", (4.000, 0.550)), ("t", (4.170, 0.550)), ("e", (0.550, 0.800)), ("e", (0.550, 0.674)), ("e", (0.470, 0.663)), ("e", (0.30, 0.653)), ("e", (0.0, 0.651)), ("e", (-0.20, 0.651))]),
                [0, 0, 0.1, 0.06, 0.05, 0.02, 0.02, 0.022, 0.05, 0.05, 0, 0], k=6)
# the bumper's upper edge: from the corner of the lid around the rear corner to the wheel opening
BUMPER_REAR = soft(laid(BACK, REAR, SIDE)([("e", (0.534, 0.6722)), ("e", (0.60, 0.683)), ("e", (0.65, 0.696)), ("e", (0.70, 0.706)), ("s", (4.09, 0.708)), ("s", (4.00, 0.697)), ("s", (3.80, 0.664)), ("s", (3.585, 0.632))]), [0, 0.03, 0.03, 0.03, 0.03, 0.05, 0.1, 0], k=5)
DIFFUSER = soft([(-0.2, 0.345), (0.500, 0.345), (0.600, 0.300), (0.660, 0.10), (-0.2, 0.10)], [0, 0.05, 0.05, 0, 0], closed=True)
REFLECT = soft([(0.640, 0.420), (0.780, 0.428), (0.770, 0.400), (0.645, 0.392)], 0.006, closed=True)
HANDLE = soft([(2.600, 0.788), (2.790, 0.806), (2.800, 0.776), (2.785, 0.764), (2.605, 0.746), (2.590, 0.760)], 0.012, closed=True)


def front_only(u, y, z):
    return u < 0.9


def rear_only(u, y, z):
    return u > 3.6


def tail_only(u, y, z):
    return (u > 3.92) & (z < 0.945)


def cuts():
    g = GAP
    s = []
    # shut lines first: whatever comes later sits on top of them
    s.append(Cut("gap", SIDE, strip(fine(DOOR, 0.01), g), lambda u, y, z: z < 0.945))
    s.append(Cut("gap", SIDE, strip(fine(np.array([(1.402, 0.10), (1.4015, 0.21)]), 0.01), g)))
    s.append(Cut("gap", TOP, strip(fine(HOOD_SIDE, 0.01), g), lambda u, y, z: z > 0.45))
    s.append(Cut("gap", SIDE, strip(fine(BUMPER_FRONT, 0.01), g), front_only))
    s.append(Cut("gap", LID, strip(fine(LID_LINE, 0.01), g), lambda u, y, z: (u > 3.6) & (z > 0.6)))
    s.append(Cut("gap", BACK, strip(fine(BUMPER_REAR, 0.01), g), rear_only))
    # black trim
    s.append(Cut("cowl", TOP, COWL, lambda u, y, z: z > 0.8))
    s.append(Cut("sill", SIDE, SILL))
    s.append(Cut("lip", FRONT, LIP, front_only))
    s.append(Cut("diffuser", REAR, DIFFUSER, rear_only))
    # wheel openings
    for x in (C.A0, C.A1):
        s.append(Cut("well", SIDE, ring(x, ARCH), lambda u, y, z: y > 0.3))
    # glass: a rubber line, a black printed border, then the pane
    for name, view, line, band in (("side", SIDE, DLO, 0.016), ("shield", TOP, SHIELD, 0.045), ("back", TOP, BACKLIGHT, 0.045)):
        mask = (lambda u, y, z: (z > 0.89) & (u > 1.6) & (u < 3.75)) if name == "side" else (lambda u, y, z: z > 0.86)
        s.append(Cut("seal", view, grow(line, 0.011), mask))
        s.append(Cut("frit_" + name, view, line, mask))
        s.append(Cut("glass_" + name, view, grow(line, -band), mask))
    s.append(Cut("pillar", SIDE, PILLAR_B, lambda u, y, z: z > 0.91, only=["glass_side", "frit_side"]))
    # the face
    s.append(Cut("mouth", FRONT, MOUTH, front_only))
    s.append(Cut("slot", FRONT, SLOT, front_only))
    s.append(Cut("intake", FRONT, SIDE_IN, front_only))
    s.append(Cut("head_seal", LAMP, grow(HEAD, 0.004), front_only, facing=-0.12))
    s.append(Cut("head", LAMP, HEAD, front_only, facing=-0.12))
    # the back
    s.append(Cut("tail_seal", BACK, grow(TAIL, 0.004), tail_only, facing=-0.05))
    s.append(Cut("tail", BACK, TAIL, tail_only, facing=-0.05))
    s.append(Cut("plate", REAR, PLATE, rear_only))
    s.append(Cut("reflector", REAR, REFLECT, rear_only))
    s.append(Cut("handle", SIDE, HANDLE))
    return s


def lines():
    """Edges the mesh must keep though nothing is cut there: the crease on the side, the two on the hood."""
    u = np.arange(1.32, 4.22, 0.02)
    v = np.arange(0.26, 1.42, 0.02)
    from surface import smooth
    z = np.arange(0.90, 1.26, 0.01)
    return [(SIDE, np.stack([2.83 - (z - 0.80) * 0.146, z], -1)), (SIDE, np.stack([u, C.CREASE(u)], -1)), (TOP, np.stack([v, 0.17 + 0.25 * smooth(0.10, 1.75, v)], -1))]


# a point inside each painted panel; what no line separates becomes one piece
PANELS = {"hood": (0.9, 0.2, 0.83), "fender": (0.86, 0.80, 0.76), "door": (2.1, 0.78, 0.55), "quarter": (3.4, 0.85, 0.80), "bumper_front": (0.15, 0.62, 0.48), "bumper_rear": (4.25, 0.4, 0.55),
          "trunk": (4.05, 0.2, 0.95), "trunk_low": (4.27, 0.40, 0.72), "roof": (2.7, 0.2, 1.28)}
_ = height_at
