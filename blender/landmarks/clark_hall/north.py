"""The north front, along San Fernando Street: plain concrete spandrels with flared feet and ribbon windows between."""
import params as P
from kit import Face, cuts, hash01, lin, mullions

Z = P.Z
M = P.M


def build(part):
    part.comp = "north front"
    lod = part.lod
    F = Face(0, P.N_FACE_V, 1)
    u0, u1 = P.N_U0, P.N_U1
    lip, sill, gd = P.N_LIP_V - P.N_FACE_V, P.N_SILL_V - P.N_FACE_V, P.N_GLASS_V - P.N_FACE_V
    cols = [c for c in P.COLS if u0 + 1 < c < u1 - 1]
    S = cuts(u0, u1, cols, 2.0 if not lod else 9.0)
    bands = P.N_SPANDRELS
    for i, (h0, h1) in enumerate(bands):
        last = i == len(bands) - 1
        lifts = [16.2 + P.LIFT * j for j in range(-4, 2)]
        F.cstrip(part, S, (gd - 0.05, h0 + 0.02), (lip, h0), k=0.55)
        F.cstrip(part, S, (lip, h0), (lip, h0 + 0.06), "plain", k=0.95)
        top = h1 if last else h1 - 0.10
        # profile: the flare fades out 0.5 m above the lip
        knee = h0 + 0.55
        marks = sorted(set([h0 + 0.06, knee, top] + ([h1 - 1.0] if last else []) + [x for x in lifts if h0 + 0.1 < x < top - 0.1]))

        def d_at(h):
            return lip * max(0.0, 1.0 - (h - h0 - 0.06) / (knee - h0 - 0.06))

        for a, b in zip(marks, marks[1:]):
            if b - a < 1e-4:
                continue
            m = (a + b) / 2
            if last and m > h1 - 2.0:
                F.cstrip(part, S, (d_at(a), a), (d_at(b), b), "weather", top=h1)
            else:
                F.cstrip(part, S, (d_at(a), a), (d_at(b), b), "plain")
        if not last:
            F.cstrip(part, S, (0.0, top), (sill, h1), k=1.0)
            F.cstrip(part, S, (sill, h1), (gd - 0.05, h1), k=0.8)
    # ground-floor wall under the windows
    F.cstrip(part, S, (0.0, P.FOOT), (0.0, -0.2), "plain", k=0.86)
    F.cstrip(part, S, (0.0, -0.2), (0.0, P.N_BASE_SILL), "plain", k=0.86, kq=0.97)
    F.cstrip(part, S, (0.0, P.N_BASE_SILL), (gd - 0.05, P.N_BASE_SILL), k=0.8)
    # ribbons
    rib = [(P.N_BASE_SILL, bands[0][0])] + [(a[1], b[0]) for a, b in zip(bands, bands[1:])]
    for i, (h0, h1) in enumerate(rib):
        for c in cols:
            F.cbar(part, c - P.COL_W / 2, c + P.COL_W / 2, h0 if i == 0 else h0 - 0.10, h1 + 0.02, gd - 0.05, 0.0, hide="btd")
        e = [u0] + [x for c in cols for x in (c - P.COL_W / 2, c + P.COL_W / 2)] + [u1]
        for a, b in zip(e[0::2], e[1::2]):
            if lod:
                F.pane(part, a, b, h0, h1 + 0.02, gd, "darkglass")
                if i == 0:                                         # the drawn blinds of the ground floor
                    F.pane(part, a, b, h0 + 0.25, h1, gd + 0.02, "satin", col=lin("blind", 0.26))
                for x in mullions(P.COL0 - 3.99, a, b):
                    F.pane(part, x - 0.025, x + 0.025, h0, h1, gd + 0.04, "paint", col="frame")
                continue
            F.pane(part, a, b, h0 + 0.03, h1 + 0.01, gd, "glass", col="glass")
            ms = mullions(P.COL0 - 3.99, a, b)
            for x in [a + 0.025] + ms + [b - 0.025]:
                F.bar(part, x - 0.025, x + 0.025, h0, h1 + 0.02, gd - 0.03, gd + 0.05, hide="btd")
            F.bar(part, a, b, h0 - 0.01, h0 + 0.06, gd - 0.03, gd + 0.05, hide="blrd")
            F.bar(part, a, b, h1 - 0.05, h1 + 0.02, gd - 0.03, gd + 0.05, hide="blrt")
            q = [a] + ms + [b]
            for k, (x0, x1) in enumerate(zip(q, q[1:])):          # tan blinds, lowest on the ground floor
                r = hash01(k, i, round(a), 57)
                full = h1 - h0
                drop = full * (0.72 + 0.28 * r) if i == 0 else (full * [0.0, 0.25, 0.45, 0.8][int(r * 4)] if r < 0.75 else 0.0)
                if drop > 0.1:
                    F.pane(part, x0 + 0.03, x1 - 0.03, h1 - drop, h1 + 0.02, gd - 0.09, "matte", col=lin("blind", 0.50 if i == 0 else 0.36))
        if lod:
            continue
        # rooms behind the ribbons
        top, fl, bk = h1 + 0.12, h0 - 1.1, -5.0
        if i == 0:
            fl = P.BASE_Y
        F.pane(part, u0, u1, fl, top, bk, "matte", col=lin("#b3ab98", 0.22))
        for u, s in ((u0, 1), (u1, -1)):
            part.poly([F.P(u, fl, gd - 0.06), F.P(u, fl, bk), F.P(u, top, bk), F.P(u, top, gd - 0.06)], "matte", (s, 0, 0), col=lin("#b3ab98", 0.22))
        W = cuts(u0, u1, cols, 9.0)
        for a, b in zip(W, W[1:]):
            part.poly([F.P(a, top, gd - 0.06), F.P(b, top, gd - 0.06), F.P(b, top, bk), F.P(a, top, bk)], "matte", (0, 0, -1), col=lin("#cfd0c8", 0.28))
            part.poly([F.P(a, fl, gd - 0.06), F.P(b, fl, gd - 0.06), F.P(b, fl, bk), F.P(a, fl, bk)], "matte", (0, 0, 1), col=lin("#6d675c", 0.2))
        x = u0 + 1.4
        while x < u1 - 1.2:
            for d in (-1.6, -3.7):
                part.poly([F.P(x - 0.6, top - 0.012, d - 0.15), F.P(x + 0.6, top - 0.012, d - 0.15), F.P(x + 0.6, top - 0.012, d + 0.15), F.P(x - 0.6, top - 0.012, d + 0.15)],
                          "matte", (0, 0, -1), col=(0.95, 0.95, 0.88))
            x += 2.66
