"""Rear drive coupe (type 11, Hyunday): its surfaces. The side outline is the approved one in spec.py."""
import numpy as np

from curves import Body, height_at
from spec import CARS
from surface import Line, Skin, both, bump, either, less, more, ramp, smooth

CAR = next(c for c in CARS if c["key"] == "rear_drive_coupe")
B = Body(CAR)
N = B.upper_nodes                 # lower lip, chin, nose, hood front, cowl, header, roof, deck start, tail edge, tail, bumper, lower rear
L, A0, A1, R = B.L, B.axles[0], B.axles[1], B.tires[0] / 2



def seen(u):
    """The approved height of hood and fender at u."""
    return float(height_at(B.upper_pts, [u])[0])


# ---- lines along the car (u, value) ----
HOOD = Line([(0.02, 0.500), (0.10, 0.560), (0.20, 0.610)] + [(u, seen(u) - 0.008) for u in (0.32, 0.45, 0.62, 0.78, 0.95, 1.12, 1.30, 1.42)] + [(1.60, 0.905), (2.2, 0.905), (3.2, 0.905), (3.70, 0.912), (3.92, 0.926), (4.10, 0.965), (4.22, 0.989), (4.40, 1.022)], 0.075)
FENDER = Line([(0.0, 0.46), (0.10, 0.552), (0.20, 0.608)] + [(u, seen(u) + 0.003) for u in (0.32, 0.45, 0.62, 0.78, 0.95, 1.12, 1.30, 1.42)] + [(1.60, 0.898), (2.0, 0.90), (4.4, 0.90)], 0.10)
CROWN = Line([(0.0, 0.70), (0.30, 1.30), (1.50, 0.45), (4.4, 0.45)], 0.10)
ROOF = Line([(1.00, 0.606), tuple(N[5][:2]) + (0.34, 0.035), tuple(N[6][:2]) + (0.42, 0.03), (4.15, 0.838)], 0.03)
CREASE = Line([(0.0, 0.640), (0.5, 0.690), (0.90, 0.700), (1.25, 0.676), (1.6, 0.680), (2.0, 0.700), (2.5, 0.732), (3.0, 0.768), (3.5, 0.804), (4.0, 0.846), (4.4, 0.880)], 0.13)
WIDE = Line([(0.0, 0.690), (0.30, 0.770), (0.60, 0.816), (0.90, 0.828), (1.25, 0.806), (1.6, 0.786), (2.0, 0.776), (2.45, 0.776), (2.8, 0.800), (3.1, 0.832), (3.43, 0.839), (3.8, 0.800), (4.05, 0.752), (4.35, 0.680)], 0.13)
CABIN = Line([(1.1, 0.630), (1.5, 0.676), (2.0, 0.692), (2.5, 0.686), (2.9, 0.658), (3.3, 0.605), (3.7, 0.525), (4.1, 0.435)], 0.16)
FLOOR = Line([(0.0, 0.155), (0.5, 0.140), (0.9, 0.128), (3.2, 0.128), (3.7, 0.150), (4.0, 0.195), (4.35, 0.250)], 0.10)
_p = np.roll(B.loop_pts[:-1], -int(np.argmin(B.loop_pts[:-1, 0])), 0)
_t = _p[(_p[:, 0] > 4.10) & (_p[:, 1] < 0.9865) & (np.arange(len(_p)) >= np.argmax(np.where(_p[:, 0] > 4.15, _p[:, 1], 0)))][::-1]
_t = _t[np.concatenate([[True], np.diff(_t[:, 1]) > 1e-4])]
_n = _p[(_p[:, 0] < 0.36) & (_p[:, 1] < 0.455)]
_n = _n[np.argsort(_n[:, 1])]
_n = np.concatenate([_n[np.concatenate([[True], np.diff(_n[:, 1]) > 1e-4])], [(0.062, 0.52), (0.105, 0.59), (0.17, 0.66), (0.26, 0.74)]])    # above, the hood takes over
NOSE = Line([tuple(p) for p in _n[:, ::-1]][::2], 0.014)                # z -> u, the approved line itself
TAIL = Line([tuple(p) for p in _t[:, ::-1]][::2], 0.014)                # z -> u, likewise
SHELF = 0.632                      # the bumper's upper edge


def side(u, z):
    """Half width of the body, before nose, tail and top cut into it."""
    v = z - CREASE(u)
    w = WIDE(u)
    door = smooth(1.15, 1.70, u) * (1 - smooth(2.45, 3.05, u))         # away from the wheels
    back = smooth(2.55, 3.35, u)
    # below the crease: a door tucks in right under it and runs out again to the sill; at the wheels it swells instead
    t = np.maximum(-v, 0)
    low = w - 0.036 * door * (1 - np.exp(-t / 0.075)) + (0.020 * (1 - door)) * (1 - np.exp(-t / 0.16))
    low += (0.018 + 0.030 * door) * smooth(0.40, 0.17, z)
    low += np.maximum(v, 0) * 0.40
    # above it: the shoulder leans in and catches the sky, most of all over the rear wheel
    a = np.maximum(v, 0)
    up = w - (0.24 + 0.16 * door + 0.50 * back) * v - (0.9 + 1.4 * back) * a * a
    r = 0.004 + 0.075 * (1 - smooth(0.95, 1.55, u))
    y = less(low, up, r)
    # fenders: a muscle around each wheel, and a lip that runs along the opening
    for x, f, wide in ((A0, 0.036, 0.36), (A1, 0.036, 0.42)):
        d = np.hypot(u - x, z - R)
        y = y + f * bump(d - 0.31, wide) + 0.006 * bump(d - (R + 0.045), 0.055)
    return y


def top(u, y):
    """Height of hood, fender crowns, cowl and rear deck."""
    line = 0.17 + 0.25 * smooth(0.10, 1.75, u)                         # the two creases, nose to windshield corners: a sharp
    edge = smooth(0.10, 0.40, u) * (1 - smooth(1.60, 2.3, u))          # edge, then a soft foot, so the middle stands 2 cm proud
    hood = HOOD(u) - 0.022 * (y / 0.7) ** 2 - edge * ((0.33 - 0.10 * smooth(0.3, 1.5, u)) * ramp(y - line, 0.006) - (0.27 - 0.10 * smooth(0.3, 1.5, u)) * ramp(y - line - 0.09, 0.07))
    crown = FENDER(u) - CROWN(u) * (y - 0.705) ** 2          # one long ridge over the front wheel into the side glass
    return more(hood, crown, 0.030)


def corner(y, a, b):
    """How far an end surface sweeps forward beside the middle."""
    return a * (y / 0.7) ** 2 + b * (y / 0.8) ** 6


def rear(u, y, z):
    """Trunk face, more curved, standing on a bumper that is flatter: between them a shelf that gets deeper outward."""
    c = 0.090 - 0.050 * smooth(0.80, 0.94, z)
    trunk = u - (TAIL(z) - 0.007) + corner(y, c, 0.13)
    bumper = both(u - TAIL(z) + corner(y, 0.018, 0.17), z - SHELF + 0.35 * (u - L), 0.012)
    return either(trunk, bumper, 0.012)


def body(u, y, z):
    y = np.abs(y)
    f = both(y - side(u, z), z - top(u, y), 0.036 + 0.014 * smooth(1.5, 2.2, u))
    f = both(f, 0.9 * (NOSE(z) + 0.055 * (y / 0.8) ** 2 + 0.17 * (y / 0.8) ** 5 - u), 0.075)
    f = both(f, 0.95 * rear(u, y, z), 0.012 + 0.055 * smooth(0.93, 0.78, z))
    return both(f, FLOOR(u) - z, 0.045)


def cabin(u, y, z):
    y = np.abs(y)
    q = y / 0.7
    front, back = 1 - smooth(1.7, 2.7, u), smooth(2.3, 3.5, u)
    roof = ROOF(u - 0.24 * q * q * front + 0.20 * q * q * back) - 0.030 * q * q
    v = z - 0.88
    over = 0.5 * (v + np.sqrt(v * v + 0.03 ** 2))
    wall = CABIN(u) - 0.50 * over - 0.60 * over * over + 0.9 * (v - over)       # below the glass it draws in, under the shoulder
    end = np.maximum(0.80 - z, u - 4.03)                  # stays inside the body: no roof line behind the tail
    return np.maximum(both(0.93 * (y - wall), 0.9 * (z - roof), 0.085), end)


def field(u, y, z):
    return either(body(u, y, z), cabin(u, y, z), 0.012 + 0.045 * smooth(2.95, 3.45, u))


SKIN = Skin(field, L, (0.80, 0.434, 0.62, 0.50))
