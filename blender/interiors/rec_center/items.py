"""Furniture and equipment of this building only: rec_center_kit. Generic shapes, no maker's design, name or colours.
Item axes: x is where a thing faces (where its user looks), y its left, h up; origin on the floor, or at the ceiling for lamps and fans."""
import math
import random

from ..kit.mesh import Mesh, rect, unit

BLACK = ("powder", "#1d1f21")
GREY = ("powder", "#8f9497")
SILVER = ("alu", "#b9bdbf")
WHITE = ("satin", "#ececea")
PADB = ("leather", "#23262a")
PADC = ("leather", "#2f5fa8")
BELT = ("rubber", "#191a1b")
CHROME = "chrome"
SCREEN = ("lamp_soft", "#8fb7d8")
WOOD = ("oak", "#e2b580")
TURQ = ("satin", "#35a9b5")
NAVY = ("satin", "#1d2f5e")
ORANGE = ("satin", "#ee6a26")
HEX = ["#f2b41b", "#8b9094", "#35a9b5"]                             # colours of the six-sided seats


def slant(m, a, b, w, t, surf, up=(0, 0, 1)):
    m.bar(a, b, w, t, surf, up=up)


def wheel(m, c, r, w, surf, n=12):
    """A disc or plate that stands upright, its axle along y."""
    m.cyl((c[0], c[1] - w / 2, c[2]), (c[0], c[1] + w / 2, c[2]), r, surf, n, caps=True)


def treadmill():
    m = Mesh()
    m.box(-0.98, -0.40, 0.03, 0.80, 0.40, 0.19, BLACK, skip="B")
    m.box(-0.96, -0.27, 0.19, 0.52, 0.27, 0.196, BELT, skip="BSNE")
    for s in (-1, 1):
        m.box(-0.96, s * 0.335 - 0.045, 0.19, 0.62, s * 0.335 + 0.045, 0.215, SILVER, skip="B")
        slant(m, (0.66, s * 0.37, 0.18), (0.80, s * 0.37, 1.24), 0.06, 0.11, GREY, (1, 0, 0))
        slant(m, (0.80, s * 0.36, 0.98), (0.26, s * 0.36, 0.94), 0.045, 0.045, BLACK)
    m.box(0.42, -0.32, 0.19, 0.84, 0.32, 0.30, GREY, skip="B")
    m.face([(0.70, -0.42, 1.10), (0.86, -0.42, 1.46), (0.86, 0.42, 1.46), (0.70, 0.42, 1.10)][::-1], BLACK)
    m.face([(0.72, -0.24, 1.155), (0.83, -0.24, 1.42), (0.83, 0.24, 1.42), (0.72, 0.24, 1.155)][::-1], SCREEN, shift=(0, 0))
    m.face([(0.90, -0.42, 1.10), (0.90, 0.42, 1.10), (0.90, 0.42, 1.46), (0.90, -0.42, 1.46)], GREY)
    m.box(0.70, -0.42, 1.06, 0.90, 0.42, 1.10, BLACK)
    far = Mesh()
    far.box(-0.98, -0.40, 0.0, 0.84, 0.40, 0.21, BLACK, skip="B", top=BELT)
    far.box(0.72, -0.40, 0.98, 0.88, 0.40, 1.46, GREY)
    for s in (-1, 1):
        far.box(0.70, s * 0.37 - 0.03, 0.2, 0.82, s * 0.37 + 0.03, 1.0, GREY, skip="TB")
    return dict(mesh={"": m, "_lod1": far}, size=[1.9, 0.86, 1.46], lod=28, solid=[[-0.98, -0.42, 0.90, 0.42, 0, 1.46]], spots=[dict(kind="stand", p=[-1.35, 0], yawDeg=0)])


def elliptical():
    m = Mesh()
    m.box(-0.95, -0.05, 0.02, 0.85, 0.05, 0.12, GREY)
    for x in (-0.92, 0.80):
        m.box(x - 0.05, -0.32, 0.0, x + 0.05, 0.32, 0.07, BLACK, skip="B")
    wheel(m, (0.58, 0, 0.40), 0.33, 0.16, BLACK, 14)
    slant(m, (0.62, 0, 0.55), (0.42, 0, 1.45), 0.09, 0.12, GREY, (1, 0, 0))
    for s, x, z in ((-1, -0.15, 0.30), (1, 0.10, 0.46)):
        m.box(x - 0.20, s * 0.20 - 0.08, z, x + 0.20, s * 0.20 + 0.08, z + 0.045, BLACK)
        slant(m, (x + 0.55, s * 0.20, 0.42 - 0.1 * s), (-0.88, s * 0.20, 0.16), 0.05, 0.05, SILVER)
        slant(m, (x + 0.5, s * 0.26, z + 0.05), (0.42 - 0.12 * s, s * 0.30, 1.02), 0.04, 0.04, GREY, (1, 0, 0))
        slant(m, (0.42 - 0.12 * s, s * 0.30, 1.02), (0.18 - 0.16 * s, s * 0.27, 1.60), 0.04, 0.04, BLACK, (1, 0, 0))
    m.box(0.36, -0.20, 1.30, 0.46, 0.20, 1.62, BLACK)
    m.upright((0.355, 0.15), (0.355, -0.15), 1.36, 1.57, SCREEN)
    far = Mesh()
    far.box(-0.95, -0.22, 0.02, 0.35, 0.22, 0.30, GREY, skip="B")
    far.box(0.30, -0.10, 0.02, 0.88, 0.10, 0.72, BLACK, skip="B")
    far.box(0.36, -0.20, 0.70, 0.48, 0.20, 1.62, GREY, skip="B")
    return dict(mesh={"": m, "_lod1": far}, size=[1.85, 0.7, 1.65], lod=28, solid=[[-0.95, -0.33, 0.90, 0.33, 0, 1.6]], spots=[dict(kind="stand", p=[-0.9, 0.75], yawDeg=0)])


def stepper():
    m = Mesh()
    m.box(-0.62, -0.36, 0.0, 0.62, 0.36, 0.14, BLACK, skip="B")
    for s in (-1, 1):
        m.face([(-0.62, s * 0.36, 0.14), (0.62, s * 0.36, 0.14), (0.62, s * 0.36, 1.35), (0.30, s * 0.36, 1.35)][::-s], GREY)
        m.face([(-0.62, s * 0.31, 0.14), (0.62, s * 0.31, 0.14), (0.62, s * 0.31, 1.35), (0.30, s * 0.31, 1.35)][::s], GREY)
        m.face([(-0.62, s * 0.36, 0.14), (0.30, s * 0.36, 1.35), (0.30, s * 0.31, 1.35), (-0.62, s * 0.31, 0.14)][::s], SILVER)
        slant(m, (0.34, s * 0.33, 1.32), (-0.30, s * 0.33, 1.06), 0.04, 0.04, BLACK)
    for i in range(4):
        m.box(-0.50 + 0.24 * i, -0.31, 0.14, -0.26 + 0.24 * i, 0.31, 0.36 + 0.21 * i, BELT, skip="BSNE")
    m.box(0.44, -0.31, 1.2, 0.60, 0.31, 1.95, BLACK)
    m.upright((0.435, 0.20), (0.435, -0.20), 1.55, 1.85, SCREEN)
    far = Mesh()
    for s in (-1, 1):
        far.face([(-0.62, s * 0.36, 0.0), (0.62, s * 0.36, 0.0), (0.62, s * 0.36, 1.35), (0.30, s * 0.36, 1.35)][::-s], GREY)
    far.face([(-0.62, -0.36, 0.05), (0.30, -0.36, 1.2), (0.30, 0.36, 1.2), (-0.62, 0.36, 0.05)][::-1], BELT)
    far.box(0.40, -0.33, 0.0, 0.62, 0.33, 1.95, BLACK, skip="B")
    return dict(mesh={"": m, "_lod1": far}, size=[1.25, 0.74, 1.95], lod=28, solid=[[-0.62, -0.38, 0.62, 0.38, 0, 1.9]], spots=[dict(kind="stand", p=[-1.0, 0], yawDeg=0)])


def bike():
    m = Mesh()
    for x in (-0.42, 0.46):
        m.box(x - 0.04, -0.26, 0.0, x + 0.04, 0.26, 0.06, BLACK, skip="B")
    m.box(-0.42, -0.035, 0.03, 0.46, 0.035, 0.10, GREY)
    wheel(m, (0.34, 0, 0.36), 0.25, 0.05, SILVER, 14)
    slant(m, (-0.05, 0, 0.10), (-0.24, 0, 0.98), 0.05, 0.08, BLACK, (1, 0, 0))
    slant(m, (0.20, 0, 0.12), (0.38, 0, 1.06), 0.05, 0.08, BLACK, (1, 0, 0))
    slant(m, (-0.14, 0, 0.48), (0.28, 0, 0.62), 0.05, 0.07, GREY)
    m.box(-0.40, -0.09, 0.98, -0.12, 0.09, 1.05, PADB)
    for s in (-1, 1):
        slant(m, (0.36, s * 0.05, 1.08), (0.56, s * 0.19, 1.14), 0.035, 0.035, BLACK)
        m.box(0.02 + s * 0.13, s * 0.17 - 0.05, 0.30 + s * 0.10, 0.22 + s * 0.13, s * 0.17 + 0.05, 0.33 + s * 0.10, BLACK)
    m.box(0.44, -0.08, 1.12, 0.48, 0.08, 1.24, SCREEN)
    far = Mesh()
    far.box(-0.40, -0.05, 0.05, 0.52, 0.05, 0.55, GREY, skip="B")
    far.box(-0.38, -0.08, 0.55, -0.14, 0.08, 1.05, BLACK, skip="B")
    far.box(0.30, -0.16, 0.55, 0.48, 0.16, 1.18, BLACK, skip="B")
    return dict(mesh={"": m, "_lod1": far}, size=[1.1, 0.52, 1.24], lod=28, solid=[[-0.46, -0.26, 0.56, 0.26, 0, 1.2]], spots=[dict(kind="seat", p=[-0.2, 0.6], yawDeg=0, seat=1.0)])


def rower():
    m = Mesh()
    m.box(-1.25, -0.045, 0.30, 0.75, 0.045, 0.37, SILVER)
    m.box(-1.22, -0.28, 0.0, -1.14, 0.28, 0.05, BLACK, skip="B")
    m.box(-1.20, -0.03, 0.05, -1.14, 0.03, 0.31, BLACK, skip="TB")
    wheel(m, (0.88, 0, 0.42), 0.29, 0.20, BLACK, 14)
    m.box(0.55, -0.28, 0.0, 1.05, 0.28, 0.05, BLACK, skip="B")
    m.box(-0.62, -0.16, 0.38, -0.34, 0.16, 0.43, PADB)
    for s in (-1, 1):
        m.face([(0.36, s * 0.15 - 0.07, 0.28), (0.36, s * 0.15 + 0.07, 0.28), (0.52, s * 0.15 + 0.07, 0.52), (0.52, s * 0.15 - 0.07, 0.52)][::-1], GREY)
    slant(m, (0.88, 0, 0.66), (0.66, 0, 1.0), 0.03, 0.03, BLACK, (1, 0, 0))
    m.box(0.60, -0.11, 0.98, 0.64, 0.11, 1.14, SCREEN)
    m.box(0.55, -0.24, 0.55, 0.58, 0.24, 0.58, BLACK)
    far = Mesh()
    far.box(-1.25, -0.05, 0.28, 0.75, 0.05, 0.38, SILVER)
    far.box(0.60, -0.14, 0.0, 1.16, 0.14, 0.70, BLACK, skip="B")
    far.box(-0.62, -0.16, 0.0, -0.34, 0.16, 0.43, PADB, skip="B")
    return dict(mesh={"": m, "_lod1": far}, size=[2.4, 0.6, 1.14], lod=28, solid=[[-1.25, -0.28, 1.17, 0.28, 0, 1.0]], spots=[dict(kind="seat", p=[-0.48, 0.6], yawDeg=0, seat=0.43)])


def plates(m, c, y0, sg, sizes, n=12):
    y = y0
    for r, w, s in sizes:
        wheel(m, (c[0], y + sg * w / 2, c[1]), r, w, s, n)
        y += sg * (w + 0.004)


def rack():
    """Power rack with a platform, a loaded bar and plates on its horns [P 24]."""
    m = Mesh()
    m.box(-0.62, -1.22, 0.0, 1.75, 1.22, 0.035, ("rubber", "#2c2e30"), skip="B")
    for x in (-0.50, 0.70):
        for s in (-1, 1):
            m.box(x - 0.038, s * 0.56 - 0.038, 0.035, x + 0.038, s * 0.56 + 0.038, 2.42, BLACK, skip="B")
    for s in (-1, 1):
        for z in (0.07, 2.38):
            m.box(-0.46, s * 0.56 - 0.03, z - 0.035, 0.66, s * 0.56 + 0.03, z + 0.035, BLACK, skip="EW")
        m.box(-0.46, s * 0.56 - 0.025, 0.80, 0.66, s * 0.56 + 0.025, 0.86, SILVER, skip="EW")
    for x in (-0.50, 0.70):
        m.box(x - 0.03, -0.53, 2.35, x + 0.03, 0.53, 2.41, BLACK, skip="SN")
    m.cyl((0.78, -1.10, 1.24), (0.78, 1.10, 1.24), 0.016, CHROME, 6)
    for s in (-1, 1):
        plates(m, (0.78, 1.24), s * 0.70, s, ((0.225, 0.05, GREY), (0.225, 0.05, BLACK)))
        for z in (0.45, 1.0):
            plates(m, (-0.50, z), s * 0.62, s, ((0.225, 0.06, BLACK if z > 0.6 else GREY),), 10)
    m.box(-0.10, -0.15, 0.40, 1.10, 0.15, 0.47, PADC)
    m.box(-0.02, -0.04, 0.035, 0.05, 0.04, 0.40, BLACK, skip="TB")
    m.box(0.95, -0.22, 0.035, 1.02, 0.22, 0.40, BLACK, skip="TB")
    far = Mesh()
    far.box(-0.62, -1.22, 0.0, 1.75, 1.22, 0.035, ("rubber", "#2c2e30"), skip="B")
    for x in (-0.50, 0.70):
        for s in (-1, 1):
            far.box(x - 0.04, s * 0.56 - 0.04, 0.035, x + 0.04, s * 0.56 + 0.04, 2.42, BLACK, skip="BT")
    far.box(-0.52, -0.58, 2.34, 0.72, 0.58, 2.42, BLACK)
    far.box(0.75, -0.95, 1.22, 0.80, 0.95, 1.26, SILVER, skip="B")
    for s in (-1, 1):
        far.box(0.58, s * 0.76 - 0.05, 1.04, 0.98, s * 0.76 + 0.05, 1.44, GREY)
    far.box(-0.10, -0.15, 0.10, 1.10, 0.15, 0.47, PADC, skip="B")
    return dict(mesh={"": m, "_lod1": far}, size=[2.4, 2.44, 2.42], lod=28, solid=[[-0.60, -0.85, 1.10, 0.85, 0, 2.4]], spots=[dict(kind="stand", p=[1.5, 0], yawDeg=180)])


def bench():
    m = Mesh()
    m.box(-0.62, -0.14, 0.38, 0.28, 0.14, 0.45, PADC)
    m.face([(0.28, -0.14, 0.45), (0.62, -0.14, 0.60), (0.62, 0.14, 0.60), (0.28, 0.14, 0.45)], PADC)
    m.face([(0.28, 0.14, 0.38), (0.62, 0.14, 0.53), (0.62, -0.14, 0.53), (0.28, -0.14, 0.38)], PADC)
    m.face([(0.62, -0.14, 0.53), (0.62, 0.14, 0.53), (0.62, 0.14, 0.60), (0.62, -0.14, 0.60)], PADC)
    for s in (-1, 1):
        m.face([(0.28, s * 0.14, 0.38), (0.62, s * 0.14, 0.53), (0.62, s * 0.14, 0.60), (0.28, s * 0.14, 0.45)][::-s], PADC)
    m.box(-0.55, -0.03, 0.06, 0.45, 0.03, 0.12, BLACK)
    for x in (-0.55, 0.42):
        m.box(x - 0.03, -0.24, 0.0, x + 0.03, 0.24, 0.06, BLACK, skip="B")
        m.box(x - 0.03, -0.03, 0.06, x + 0.03, 0.03, 0.40, BLACK, skip="TB")
    return dict(mesh={"": m}, size=[1.25, 0.5, 0.6], solid=[[-0.62, -0.24, 0.62, 0.24, 0, 0.6]], spots=[dict(kind="seat", p=[-0.3, 0.6], yawDeg=0, seat=0.45)])


def dumbbells():
    """Three-tier rack with pairs of dumbbells [P 24]."""
    m = Mesh()
    for s in (-1, 1):
        m.box(-0.28, s * 1.08 - 0.03, 0.0, 0.26, s * 1.08 + 0.03, 0.07, BLACK, skip="B")
        slant(m, (-0.05, s * 1.08, 0.05), (-0.26, s * 1.08, 1.06), 0.05, 0.10, BLACK, (1, 0, 0))
    for k, (x, z) in enumerate(((0.10, 0.30), (0.0, 0.64), (-0.10, 0.98))):
        m.face([(x + 0.15, -1.06, z - 0.05), (x + 0.15, 1.06, z - 0.05), (x - 0.15, 1.06, z + 0.03), (x - 0.15, -1.06, z + 0.03)], GREY)
        m.upright((x + 0.15, -1.06), (x + 0.15, 1.06), z - 0.09, z - 0.05, SILVER)
        r = 0.085 - 0.014 * k
        for i in range(8):
            y = -0.93 + 0.265 * i
            for dx in (-0.09, 0.09):
                m.box(x + dx - 0.055, y - r, z + 0.0 - dx * 0.25, x + dx + 0.055, y + r, z + 0.02 + 2 * r - dx * 0.25, BLACK, skip="B")
            m.box(x - 0.04, y - 0.018, z + r, x + 0.04, y + 0.018, z + r + 0.035, CHROME, skip="EW")
    far = Mesh()
    for k, (x, z) in enumerate(((0.10, 0.28), (0.0, 0.62), (-0.10, 0.96))):
        far.box(x - 0.14, -1.06, z, x + 0.14, 1.06, z + 0.14, BLACK)
    for s in (-1, 1):
        far.box(-0.25, s * 1.08 - 0.03, 0.0, 0.15, s * 1.08 + 0.03, 1.0, BLACK, skip="B")
    return dict(mesh={"": m, "_lod1": far}, size=[0.56, 2.22, 1.15], lod=28, solid=[[-0.28, -1.11, 0.26, 1.11, 0, 1.15]], spots=[dict(kind="stand", p=[0.75, 0], yawDeg=180)])


def tower(m, x, y, h=1.95, w=0.34, d=0.2):
    """A weight stack in its frame."""
    for s in (-1, 1):
        m.box(x - 0.035, y + s * w / 2 - 0.03, 0.0, x + 0.035, y + s * w / 2 + 0.03, h, GREY, skip="B")
    m.box(x - 0.06, y - w / 2 - 0.03, h, x + 0.06, y + w / 2 + 0.03, h + 0.07, GREY)
    m.box(x - d / 2, y - w / 2 + 0.05, 0.10, x + d / 2, y + w / 2 - 0.05, 0.85, BLACK, skip="B")
    for z in (0.25, 0.40, 0.55, 0.70):
        for sx in (-1, 1):
            a, b = (x + sx * (d / 2 + 0.003), y - w / 2 + 0.05), (x + sx * (d / 2 + 0.003), y + w / 2 - 0.05)
            m.upright(a if sx > 0 else b, b if sx > 0 else a, z, z + 0.012, SILVER)
    for s in (-1, 1):
        m.box(x - 0.01, y + s * 0.06 - 0.008, 0.85, x + 0.01, y + s * 0.06 + 0.008, h, CHROME, skip="TB")


def select():
    """A machine with a seat and a weight stack."""
    m = Mesh()
    m.box(-0.60, -0.04, 0.0, 0.62, 0.04, 0.08, GREY, skip="B")
    m.box(-0.05, -0.34, 0.0, 0.05, 0.34, 0.08, GREY, skip="B")
    tower(m, -0.62, 0.0)
    m.box(-0.10, -0.20, 0.44, 0.34, 0.20, 0.52, PADB)
    m.box(0.08, -0.04, 0.08, 0.16, 0.04, 0.44, GREY, skip="TB")
    m.face([(-0.10, -0.17, 0.56), (-0.10, 0.17, 0.56), (-0.24, 0.17, 1.28), (-0.24, -0.17, 1.28)], PADB)
    m.face([(-0.18, 0.17, 0.56), (-0.18, -0.17, 0.56), (-0.32, -0.17, 1.28), (-0.32, 0.17, 1.28)], PADB)
    for s in (-1, 1):
        m.face([(-0.10, s * 0.17, 0.56), (-0.24, s * 0.17, 1.28), (-0.32, s * 0.17, 1.28), (-0.18, s * 0.17, 0.56)][::s], PADB)
        slant(m, (-0.58, s * 0.10, 1.70), (-0.10, s * 0.44, 1.55), 0.05, 0.06, GREY)
        slant(m, (-0.10, s * 0.44, 1.55), (0.12, s * 0.42, 1.02), 0.045, 0.045, GREY, (1, 0, 0))
        slant(m, (0.12, s * 0.42, 1.02), (0.30, s * 0.30, 1.02), 0.035, 0.035, BLACK)
    m.box(-0.70, -0.20, 1.30, -0.695, 0.20, 1.75, WHITE)
    far = Mesh()
    far.box(-0.74, -0.20, 0.0, -0.52, 0.20, 2.0, GREY, skip="B")
    far.box(-0.12, -0.20, 0.0, 0.34, 0.20, 0.52, PADB, skip="B")
    far.box(-0.30, -0.17, 0.52, -0.14, 0.17, 1.28, PADB, skip="B")
    for s in (-1, 1):
        far.box(-0.55, s * 0.40 - 0.03, 1.0, 0.12, s * 0.40 + 0.03, 1.62, GREY, skip="B")
    return dict(mesh={"": m, "_lod1": far}, size=[1.4, 1.0, 2.02], lod=28, solid=[[-0.76, -0.48, 0.42, 0.48, 0, 1.95]], spots=[dict(kind="seat", p=[0.75, 0], yawDeg=0, seat=0.52)])


def press():
    """A press loaded with plates: seat, two arms, plates on horns."""
    m = Mesh()
    for s in (-1, 1):
        m.box(-0.80, s * 0.42 - 0.035, 0.0, 0.70, s * 0.42 + 0.035, 0.07, BLACK, skip="B")
        slant(m, (-0.70, s * 0.42, 0.06), (-0.52, s * 0.42, 1.55), 0.06, 0.09, BLACK, (1, 0, 0))
        slant(m, (-0.52, s * 0.42, 1.48), (0.22, s * 0.46, 1.10), 0.06, 0.06, GREY)
        slant(m, (0.22, s * 0.46, 1.10), (0.26, s * 0.24, 1.10), 0.04, 0.04, CHROME)
        plates(m, (-0.40, 1.36), s * 0.48, s, ((0.225, 0.05, BLACK), (0.225, 0.05, GREY)))
        plates(m, (-0.66, 0.50), s * 0.47, s, ((0.225, 0.05, BLACK),), 10)
    m.box(-0.60, -0.42, 1.48, -0.52, 0.42, 1.56, BLACK, skip="SN")
    m.box(-0.18, -0.19, 0.42, 0.26, 0.19, 0.50, PADC)
    m.box(0.0, -0.05, 0.0, 0.10, 0.05, 0.42, BLACK, skip="TB")
    m.box(-0.70, -0.03, 0.0, 0.10, 0.03, 0.06, BLACK, skip="B")
    m.face([(-0.18, -0.16, 0.54), (-0.18, 0.16, 0.54), (-0.34, 0.16, 1.26), (-0.34, -0.16, 1.26)], PADC)
    m.face([(-0.26, 0.16, 0.54), (-0.26, -0.16, 0.54), (-0.42, -0.16, 1.26), (-0.42, 0.16, 1.26)], PADC)
    for s in (-1, 1):
        m.face([(-0.18, s * 0.16, 0.54), (-0.34, s * 0.16, 1.26), (-0.42, s * 0.16, 1.26), (-0.26, s * 0.16, 0.54)][::s], PADC)
    far = Mesh()
    for s in (-1, 1):
        far.box(-0.72, s * 0.42 - 0.04, 0.0, -0.50, s * 0.42 + 0.04, 1.55, BLACK, skip="B")
        far.box(-0.60, s * 0.52 - 0.05, 1.14, -0.20, s * 0.52 + 0.05, 1.58, GREY)
        far.box(-0.50, s * 0.44 - 0.03, 1.06, 0.24, s * 0.44 + 0.03, 1.14, GREY)
    far.box(-0.20, -0.19, 0.0, 0.26, 0.19, 0.50, PADC, skip="B")
    far.box(-0.40, -0.16, 0.50, -0.22, 0.16, 1.26, PADC, skip="B")
    return dict(mesh={"": m, "_lod1": far}, size=[1.5, 1.2, 1.6], lod=28, solid=[[-0.80, -0.58, 0.40, 0.58, 0, 1.6]], spots=[dict(kind="seat", p=[0.75, 0], yawDeg=0, seat=0.5)])


def cable():
    """Two cable towers and the bar that joins them."""
    m = Mesh()
    for s in (-1, 1):
        tower(m, -0.20, s * 1.25, 2.15, 0.30)
        m.box(0.05, s * 1.25 - 0.04, 0.0, 0.13, s * 1.25 + 0.04, 2.15, SILVER, skip="B")
        m.box(-0.45, s * 1.25 - 0.22, 0.0, 0.30, s * 1.25 + 0.22, 0.05, BLACK, skip="B")
        m.box(0.10, s * 1.25 - 0.06, 1.18, 0.24, s * 1.25 + 0.06, 1.32, BLACK)
        slant(m, (0.24, s * 1.22, 1.25), (0.34, s * 1.10, 1.0), 0.02, 0.02, BLACK, (1, 0, 0))
    m.box(-0.06, -1.40, 2.15, 0.10, 1.40, 2.25, GREY)
    m.cyl((0.30, -0.35, 2.12), (0.30, 0.35, 2.12), 0.018, CHROME, 6)
    for s in (-1, 1):
        slant(m, (0.02, s * 0.35, 2.18), (0.30, s * 0.35, 2.12), 0.03, 0.03, GREY)
    far = Mesh()
    for s in (-1, 1):
        far.box(-0.30, s * 1.25 - 0.18, 0.0, 0.12, s * 1.25 + 0.18, 2.15, GREY, skip="B")
    far.box(-0.06, -1.40, 2.13, 0.10, 1.40, 2.25, GREY)
    return dict(mesh={"": m, "_lod1": far}, size=[0.8, 2.9, 2.25], lod=28, solid=[[-0.45, 1.02, 0.32, 1.48, 0, 2.2], [-0.45, -1.48, 0.32, -1.02, 0, 2.2]],
                spots=[dict(kind="stand", p=[1.0, 0.6], yawDeg=180), dict(kind="stand", p=[1.0, -0.6], yawDeg=180)])


def hoop():
    """Glass backboard with its rim, hung from the roof on a white V frame [P 30, 35]. Heights are above the floor."""
    m = Mesh()
    white = ("powder", "#f0f1f1")
    b0, b1 = 2.90, 3.97
    m.quad((0, -0.91, b0), (0, 0.91, b0), (0, 0.91, b1), (0, -0.91, b1), "glass_sky")
    for y0, z0, y1, z1 in ((-0.91, b0, 0.91, b0 + 0.05), (-0.91, b1 - 0.05, 0.91, b1), (-0.91, b0, -0.86, b1), (0.86, b0, 0.91, b1)):
        m.box(-0.03, y0, z0, 0.01, y1, z1, white)
    for y0, z0, y1, z1 in ((-0.305, 3.05, 0.305, 3.10), (-0.305, 3.45, 0.305, 3.50), (-0.305, 3.05, -0.255, 3.50), (0.255, 3.05, 0.305, 3.50)):
        m.box(0.008, y0, z0, 0.014, y1, z1, ("satin", "#fafafa"), skip="WSNTB")
    ring = [(0.38 + 0.23 * math.cos(2 * math.pi * k / 12), 0.23 * math.sin(2 * math.pi * k / 12), 3.05) for k in range(12)]
    m.tube(ring, 0.010, ORANGE, 5, closed=True)
    m.box(0.0, -0.10, 3.0, 0.16, 0.10, 3.05, ORANGE)
    low = [(0.38 + (p[0] - 0.38) * 0.6, p[1] * 0.6, 2.62) for p in ring]
    for k in range(12):
        m.face([ring[k], low[k], low[(k + 1) % 12]], ("glass_frost", "#ffffff"))
    far = Mesh()
    for q in (m, far):
        for s in (-1, 1):
            q.bar((-0.06, s * 0.30, 3.95), (-0.30, s * 1.35, 10.5), 0.09, 0.09, white, caps=False)
            q.bar((-0.06, s * 0.30, 2.98), (-0.06, s * 0.30, 4.0), 0.08, 0.08, white, caps=False)
        q.bar((-0.06, 0, 3.4), (-3.4, 0, 10.5), 0.08, 0.08, white, caps=False)
        q.bar((-0.22, -1.0, 8.2), (-0.22, 1.0, 8.2), 0.07, 0.07, white, caps=False)
    far.quad((0, -0.91, b0), (0, 0.91, b0), (0, 0.91, b1), (0, -0.91, b1), "glass_frost")
    far.box(-0.02, -0.91, b0, 0.01, 0.91, b0 + 0.05, white)
    far.box(0.0, -0.23, 3.02, 0.6, 0.23, 3.06, ORANGE)
    return dict(mesh={"": m, "_lod1": far}, size=[1.0, 2.7, 10.5], lod=45)


def gate():
    """A cabinet of the access gates; the glass flaps stand open [P 22]."""
    m = Mesh()
    m.box(-0.70, -0.10, 0.0, 0.70, 0.10, 0.98, SILVER, skip="B", top=("satin", "#2a2d31"))
    m.box(-0.55, -0.102, 0.90, 0.55, 0.102, 0.93, ("lamp_soft", "#8f86ff"), skip="TBEW")
    m.box(0.30, -0.06, 0.98, 0.58, 0.06, 0.995, ("lamp_soft", "#7fb4ff"))
    m.box(-0.08, -0.13, 0.30, 0.08, 0.13, 0.90, ("glass_sky", "#cfe0e8"), skip="TB")
    return dict(mesh={"": m}, size=[1.4, 0.26, 1.0], solid=[[-0.70, -0.11, 0.70, 0.11, 0, 1.0]])


def desk():
    m = Mesh()
    m.box(0.10, -2.65, 0.0, 0.36, 2.65, 1.06, ("solidstone", "#f1f2f0"), skip="B")
    m.box(0.02, -2.70, 1.06, 0.42, 2.70, 1.10, WOOD)
    m.box(-0.42, -2.65, 0.0, 0.10, 2.65, 0.74, WHITE, skip="B")
    for y in (-1.5, 0.3, 1.7):
        m.box(-0.22, y - 0.27, 0.86, -0.18, y + 0.27, 1.18, BLACK)
        m.upright((-0.225, y + 0.24), (-0.225, y - 0.24), 0.89, 1.15, SCREEN)
        m.box(-0.23, y - 0.03, 0.74, -0.17, y + 0.03, 0.87, BLACK, skip="TB")
    for k in range(9):
        y = -2.5 + 0.6 * k
        m.upright((0.363, y), (0.363, y + 0.03), 0.06, 1.0, TURQ)
    return dict(mesh={"": m}, size=[0.9, 5.4, 1.2], solid=[[-0.42, -2.7, 0.42, 2.7, 0, 1.1]], spots=[dict(kind="serve", p=[-0.8, 1.2], yawDeg=0), dict(kind="serve", p=[-0.8, -0.9], yawDeg=0)])


def woodbench():
    m = Mesh()
    m.box(-0.21, -0.95, 0.39, 0.21, 0.95, 0.45, WOOD, grain=(0, 1, 0))
    for y in (-0.78, 0.78):
        m.box(-0.18, y - 0.03, 0.0, 0.18, y + 0.03, 0.39, GREY, skip="TB")
    return dict(mesh={"": m}, size=[0.42, 1.9, 0.45], solid=[[-0.21, -0.95, 0.21, 0.95, 0, 0.45]], spots=[dict(kind="seat", p=[0.45, y], yawDeg=0, seat=0.45) for y in (-0.5, 0.5)])


def cubby():
    """Wood bench over open boxes with turquoise fronts [P 32]."""
    m = Mesh()
    m.box(-0.28, -1.55, 0.42, 0.28, 1.55, 0.47, WOOD, grain=(0, 1, 0))
    m.box(-0.25, -1.52, 0.0, 0.25, 1.52, 0.42, TURQ, skip="TB")
    for sx in (-1, 1):
        for i in range(6):
            y0 = -1.46 + 0.49 * i
            a, b = (sx * 0.253, y0), (sx * 0.253, y0 + 0.44)
            m.upright(a if sx > 0 else b, b if sx > 0 else a, 0.06, 0.37, ("satin", "#12434a"))
    far = Mesh()
    far.box(-0.28, -1.55, 0.42, 0.28, 1.55, 0.47, WOOD, grain=(0, 1, 0))
    far.box(-0.25, -1.52, 0.0, 0.25, 1.52, 0.42, ("satin", "#24737c"), skip="TB")
    return dict(mesh={"": m, "_lod1": far}, size=[0.56, 3.1, 0.47], lod=30, solid=[[-0.28, -1.55, 0.28, 1.55, 0, 0.47]], spots=[dict(kind="seat", p=[0.55, y], yawDeg=0, seat=0.47) for y in (-1.0, 0.0, 1.0)])


def hexseat():
    """A low six-sided stool in the colour given with it."""
    m = Mesh()
    r = [(0.27 * math.cos(math.radians(60 * k)), 0.27 * math.sin(math.radians(60 * k))) for k in range(6)]
    q = [(x * 0.86, y * 0.86) for x, y in r]
    c = ("fabric", "#ffffff", True)
    for k in range(6):
        a, b, d, e = q[k], q[(k + 1) % 6], r[(k + 1) % 6], r[k]
        m.face([(*a, 0.02), (*b, 0.02), (*d, 0.44), (*e, 0.44)], c)
    m.flat(r, 0.44, c)
    return dict(mesh={"": m}, size=[0.54, 0.5, 0.44], solid=[[-0.24, -0.22, 0.24, 0.22, 0, 0.44]], spots=[dict(kind="seat", p=[0.5, 0], yawDeg=0, seat=0.44)], tints=HEX)


def tripendant():
    """A triangle of light on three wires [P 38]."""
    m = Mesh()
    r = 0.75
    p = [(r * math.cos(math.radians(90 + 120 * k)), r * math.sin(math.radians(90 + 120 * k)), -0.95) for k in range(3)]
    for k in range(3):
        a, b = p[k], p[(k + 1) % 3]
        m.bar(a, b, 0.05, 0.07, ("powder", "#dfe2e2"))
        m.bar((a[0], a[1], a[2] - 0.038), (b[0], b[1], b[2] - 0.038), 0.046, 0.012, "lamp")
        m.box(a[0] - 0.004, a[1] - 0.004, -0.92, a[0] + 0.004, a[1] + 0.004, 0.0, GREY, skip="TB")
    return dict(mesh={"": m}, size=[1.5, 1.3, 1.0], lights=[dict(kind="strip", p=[*p[k][:2], -1.02], q=[*p[(k + 1) % 3][:2], -1.02], lm=1500, k=4000) for k in range(3)])


def boulder():
    """Free-standing bouldering rock on blue mats [P 38]."""
    m = Mesh()
    m.box(-3.3, -2.5, 0.0, 3.3, 2.5, 0.28, ("leather", "#2c5fa6"), skip="B")
    for x in (-1.1, 1.1):
        m.box(x - 0.01, -2.5, 0.28, x + 0.01, 2.5, 0.283, ("leather", "#1d437b"), skip="BSNEW")
    rng = random.Random(9)
    n = 11
    rows = [(0.28, 0.86, 0.80), (1.1, 1.05, 1.0), (2.1, 1.12, 1.08), (3.0, 0.95, 0.9), (3.7, 0.55, 0.5)]
    pts = []
    for z, kx, ky in rows:
        a0 = rng.random() * 0.4
        pts.append([(1.75 * kx * math.cos(a0 + 2 * math.pi * i / n) * (0.86 + 0.28 * rng.random()), 1.2 * ky * math.sin(a0 + 2 * math.pi * i / n) * (0.86 + 0.28 * rng.random()), z + (0.25 * (rng.random() - 0.5) if z > 0.5 else 0))
                    for i in range(n)])
    greys = [("cast", c) for c in ("#8d9092", "#9b9e9f", "#7f8385", "#a7a9a8")]
    colours = ["#e2502c", "#f2b41b", "#2f8fce", "#4aa84f", "#d84f8f", "#f0f0ec"]
    for a, b in zip(pts, pts[1:]):
        for i in range(n):
            j = (i + 1) % n
            for t in ((a[i], a[j], b[j]), (a[i], b[j], b[i])):
                m.face(list(t), greys[rng.randrange(4)])
                e, f = [tuple(t[k][x] - t[0][x] for x in range(3)) for k in (1, 2)]
                nn = unit((e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]))
                for _ in range(2):
                    w = sorted((rng.random(), rng.random()))
                    c = tuple(t[0][x] * w[0] + t[1][x] * (w[1] - w[0]) + t[2][x] * (1 - w[1]) for x in range(3))
                    from .hall import hold
                    hold(m, c, nn, 0.05 + 0.05 * rng.random(), ("plastic", colours[rng.randrange(6)]), rng)
    top = (0.1, 0.0, 3.95)
    for i in range(n):
        m.face([pts[-1][i], pts[-1][(i + 1) % n], top], greys[i % 4])
    return dict(mesh={"": m}, size=[6.6, 5.0, 4.0], solid=[[-1.75, -1.15, 1.75, 1.15, 0, 3.6]], spots=[dict(kind="stand", p=[2.6, 0], yawDeg=180), dict(kind="stand", p=[0, -2.1], yawDeg=90)])


def fan():
    m = Mesh()
    m.cyl((0, 0, -0.9), (0, 0, 0), 0.02, WHITE, 6)
    m.cyl((0, 0, -1.02), (0, 0, -0.86), 0.14, WHITE, 12, caps=True)
    for k in range(6):
        a = math.radians(60 * k)
        c, s = math.cos(a), math.sin(a)
        q = [(0.12, -0.06), (1.5, -0.08), (1.5, 0.08), (0.12, 0.06)]
        ring = [(x * c - y * s, x * s + y * c, -0.93 + y * 0.25) for x, y in q]
        m.face(ring, SILVER)
        m.face(ring[::-1], SILVER)
    return dict(mesh={"": m}, size=[3.0, 3.0, 1.0])


def bags():
    """White steel frame with punch bags [P architect 04]."""
    m = Mesh()
    white = ("powder", "#eceeee")
    for x in (-0.9, 0.9):
        for y in (-1.9, 1.9):
            m.box(x - 0.05, y - 0.05, 0.0, x + 0.05, y + 0.05, 3.0, white, skip="B")
    for x in (-0.9, 0.9):
        m.box(x - 0.05, -1.85, 2.9, x + 0.05, 1.85, 3.0, white, skip="SN")
    for y in (-1.9, 0.0, 1.9):
        m.box(-0.85, y - 0.04, 2.9, 0.85, y + 0.04, 2.98, white, skip="EW")
    solid = [[x - 0.06, y - 0.06, x + 0.06, y + 0.06, 0, 3.0] for x in (-0.9, 0.9) for y in (-1.9, 1.9)]
    for x, y, c in ((-0.9, -0.95, "#1c1d1f"), (-0.9, 0.95, "#d9dbda"), (0.9, -0.95, "#d9dbda"), (0.9, 0.95, "#1c1d1f")):
        m.cyl((x, y, 0.75), (x, y, 2.15), 0.17, ("leather", c), 12, caps=True)
        m.cyl((x, y, 2.15), (x, y, 2.9), 0.012, CHROME, 4)
        solid.append([x - 0.17, y - 0.17, x + 0.17, y + 0.17, 0.75, 2.15])
    return dict(mesh={"": m}, size=[2.1, 3.9, 3.0], solid=solid, spots=[dict(kind="stand", p=[-1.7, -0.95], yawDeg=0), dict(kind="stand", p=[1.7, 0.95], yawDeg=180)])


ITEMS = dict(rc_treadmill=treadmill, rc_elliptical=elliptical, rc_stepper=stepper, rc_bike=bike, rc_rower=rower, rc_rack=rack, rc_bench=bench, rc_dumbbells=dumbbells,
             rc_select=select, rc_press=press, rc_cable=cable, rc_hoop=hoop, rc_gate=gate, rc_desk=desk, rc_woodbench=woodbench, rc_cubby=cubby, rc_hex=hexseat,
             rc_tripendant=tripendant, rc_boulder=boulder, rc_fan=fan, rc_bags=bags)
