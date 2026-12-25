"""Over the bowl: trusses on the pylons, beams, the black deck that comes down over the long sides, lamps, loudspeakers, catwalk.
Drawn whole. The arrangement follows the published section and the photos; counts of lamps and small members are thinned out."""
from ..kit.mesh import rect
from . import facts as F
from .half import turn
from .look import *

N = lambda v: 2 * F.AXIS - v
VS, VN = F.S_BACK - 0.4, N(F.S_BACK - 0.4)


def deck(B, zone, u0, u1):
    m = B.zone(zone)
    s = F.SLOPE[1][0]
    m.flat(rect(u0, s, u1, N(s)), F.DECK, DECK, up=False)
    a = max(u0, F.S_U0)
    for f in (lambda v: v, N):
        turn(m, [(a, f(s), F.DECK), (u1, f(s), F.DECK), (u1, f(F.S_BACK), F.slope_h(F.S_BACK)), (a, f(F.S_BACK), F.slope_h(F.S_BACK))], (0, 0, -1), DECK)
    # purlins, the long beams at 15 m and their bracing
    v = s + 1.4
    while v < N(s):
        m.box(u0, v - 0.08, F.DECK - 0.26, u1, v + 0.08, F.DECK, STEEL_D, skip="TEW")
        v += 2.9
    for i in range(-3, 4):
        v = F.AXIS + i * 6.2
        a = u0 if abs(i) < 3 else max(u0, F.S_U0)
        m.box(a, v - 0.13, 14.85, u1, v + 0.13, 15.2, STEEL, skip="EW")


def truss(m, u):
    """A main truss across the bowl: chords, posts, diagonals."""
    lo, hi = F.CHORD + 0.2, F.DECK - 0.45
    m.bar((u, VS, lo), (u, VN, lo), 0.36, 0.40, STEEL, caps=False)
    s = F.SLOPE[1][0] + 0.2
    m.bar((u, s, hi), (u, N(s), hi), 0.36, 0.40, STEEL, caps=False)
    for f in (lambda v: v, N):
        m.bar((u, f(VS), F.slope_h(VS) - 0.5), (u, f(s), hi), 0.34, 0.36, STEEL, caps=False)
        m.bar((u, f(VS), lo), (u, f(VS), F.slope_h(VS) - 0.5), 0.34, 0.34, STEEL, caps=False)
    n = 10
    at = lambda i: s + (N(s) - s) * i / n
    for i in range(n + 1):
        m.bar((u, at(i), lo), (u, at(i), hi), 0.20, 0.22, STEEL, caps=False)
        if i < n:
            a, b = (lo, hi) if (i < n / 2) else (hi, lo)
            m.bar((u, at(i), a), (u, at(i + 1), b), 0.18, 0.20, STEEL, caps=False)


def batten(B, m, u, v0=-8.0, v1=10.5, h=9.93):
    """A silver lighting truss of triangular section, hung on cables, yellow brackets at its ends."""
    w, t = 0.28, 0.5
    c = [(u - w, h), (u + w, h), (u, h + t)]
    for x, z in c:
        m.cyl((x, v0, z), (x, v1, z), 0.026, SILVER, 5)
    n = 14
    for i in range(n):
        a, b = v0 + (v1 - v0) * i / n, v0 + (v1 - v0) * (i + 1) / n
        mid = (a + b) / 2
        for p, q in ((0, 2), (1, 2), (0, 1)):
            m.bar((c[p][0], a, c[p][1]), (c[q][0], mid, c[q][1]), 0.022, 0.022, SILVER, caps=False)
            m.bar((c[q][0], mid, c[q][1]), (c[p][0], b, c[p][1]), 0.022, 0.022, SILVER, caps=False)
    for v in (v0 + 0.15, v0 + 6.2, v1 - 6.2, v1 - 0.15):
        m.bar((u, v, h + t), (u, v, 14.9), 0.02, 0.02, BLACK, caps=False)
    for v in (v0, v1):
        m.box(u - 0.33, v - 0.04, h - 0.10, u + 0.33, v + 0.04, h + 0.02, YELLOW)
        m.box(u - 0.05, v - 0.05, h - 0.05, u + 0.05, v + 0.05, h + t + 0.12, YELLOW)
    for i, v in enumerate((v0 + 1.6, v0 + 4.6, v0 + 7.6, v1 - 7.6, v1 - 4.6, v1 - 1.6)):
        B.prop("ec_spot", u + (0.2 if i % 2 else -0.2), v, h, 90 if v < F.AXIS else -90)


def catwalk(m, u0, u1):
    """The narrow steel way along the middle."""
    z = 12.45
    m.box(u0, 0.3, z, u1, 3.3, z + 0.06, ("alu", "#50525a"), skip="EW")
    for v in (0.3, 3.3):
        for h in (0.55, 1.05):
            m.bar((u0, v, z + h), (u1, v, z + h), 0.04, 0.04, YELLOW, caps=False)
        n = int((u1 - u0) / 2.4)
        for i in range(n + 1):
            u = u0 + (u1 - u0) * i / n
            m.bar((u, v, z), (u, v, z + 1.05), 0.04, 0.04, YELLOW, up=(1, 0, 0), caps=False)


def build(B):
    B.on("ground")
    for zone, u0, u1 in (("bowl_w", F.W_BACK, F.CUT), ("bowl_e", F.CUT, F.S_U1)):
        deck(B, zone, u0, u1)
        m = B.m
        for u in F.TRUSSES:
            if u0 < u < u1:
                truss(m, u)
        for u in (1.6, 6.0, 12.4, 18.8, 23.0, 28.4, 32.6, 38.6, 44.0):
            if u0 < u < u1:
                batten(B, m, u)
        catwalk(m, max(u0, 0.0), min(u1, 48.8))
        for u in (-15.5, -5.2, 3.7, 12.5, 21.4, 30.2, 39.1, 46.4):          # high-bay lamps over floor and stands
            if not u0 < u < u1:
                continue
            for v in (-7.4, -1.9, 3.6, 9.1):
                B.prop("ec_bay_s" if u < -9 else "ec_bay", u, v, 13.4 if u < -9 else 11.4, 0)
            if u > -9:
                for v in (-20.4, -14.6):
                    B.prop("ec_bay_s", u, v, 13.6, 0)
                    B.prop("ec_bay_s", u, N(v), 13.6, 0)
        # bright rows of floodlights along both long sides
        for i in range(20):
            u = -1.5 + 2.5 * i
            if u0 < u < u1:
                B.prop("ec_flood", u, -23.3, 12.7, 90)
                B.prop("ec_flood", u, N(-23.3), 12.7, -90)
        for f in (lambda v: v, N):
            a, b = max(u0, -3.0), min(u1, 47.5)
            m.bar((a, f(-23.45), 12.75), (b, f(-23.45), 12.75), 0.06, 0.06, BLACK, caps=False)
        for u in (20.5, 29.0, 37.5, 46.5):
            if u0 < u < u1:
                B.prop("ec_speaker", u, -11.2, 12.3, 90)
                B.prop("ec_speaker", u, N(-11.2), 12.3, -90)
    # the outside model's roof towers reach down to 18.0: dark collars, or their pale feet show under the deck
    for v0, v1 in ((-22.13, -15.25), (16.92, 23.77)):
        B.zone("bowl_w").box(-14.98, v0 - 0.03, 17.96, -9.44, v1 + 0.03, F.DECK, DECK, skip="T")
    # what lamps, banks of floodlights and bright floors throw up under the roof and onto the end walls
    for u in (-17.0, -7.0, 3.0, 13.0, 23.0, 33.0, 43.0):
        for v, h in ((F.AXIS, 14.0), (-17.5, 12.6), (N(-17.5), 12.6)):
            if u > F.S_U0 or v == F.AXIS:
                B.zone("bowl_w" if u < F.CUT else "bowl_e")
                B.light("globe", (u, v, h), 24000, 4600)
    for zone, us in (("bowl_w", (-17.0,)), ("conc_%sw", (-8.0, 8.0)), ("conc_%se", (26.0, 42.0, 54.0))):
        for v, n in ((-8.5, "s"), (N(-8.5), "n")) if zone == "bowl_w" else ((-30.2, "s"), (N(-30.2), "n")):
            B.zone(zone % n if "%" in zone else zone)
            for u in us:
                B.light("globe", (u, v, 13.0 if zone == "bowl_w" else 9.2), 22000 if zone == "bowl_w" else 4000, 4600 if zone == "bowl_w" else 3700)
    # hangings without lettering
    B.zone("bowl_e")
    for i in range(5):
        for sg in (-1, 1):
            v = F.AXIS + sg * (10.6 + 0.0)
            u = 38.0 + 2.1 * i
            B.prop("ec_banner", u, v if sg < 0 else v, 12.2, 90 if sg < 0 else -90)
