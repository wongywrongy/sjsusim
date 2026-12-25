"""The glazed bay in the middle of each end wall: three hanging glass boxes over dark sloping soffits, with railed
concrete ledges between them. Built for the west end; the east end is its mirror."""
import params as P
from kit import Face, Mirrored, cuts, hash01, lerp, lin, reflect

Z = P.Z
E = P.BAY_END


def bay(part, seed):
    part.comp = "end bays"
    b0, b1 = P.WW["bay0"], P.WW["bay1"]
    n = E["panes"]
    ms = [lerp(b0, b1, i / n) for i in range(n + 1)]
    F = Face(1, 0.0, -1)                       # d = distance west of the center line
    lod = part.lod
    box_d = -E["box_u"]
    si_u, drop = E["soffit_in"]
    in_d = -si_u
    win_d = -E["window_u"]
    led_d = -E["ledge_u"]
    par_d = -P.WW["bay_u"]
    S = cuts(b0, b1, [], 2.0 if not lod else 40)
    for i, (h0, h1) in enumerate(E["box"]):
        # the hanging glass box
        tint = lin(["#66707a", "#7d8b99", "#74818e"][i])
        if lod:
            F.pane(part, b0, b1, h0, h1, box_d, "satin", col=lin(["#393c3f", "#42474c", "#3e4246"][i]))
            for m in ms[1:-1]:
                F.pane(part, m - 0.03, m + 0.03, h0, h1, box_d + 0.03, "paint", col="frame")
        else:
            for k, (a, b) in enumerate(zip(ms, ms[1:])):
                t = 0.85 + 0.3 * hash01(k, i, seed)
                F.pane(part, a, b, h0 + 0.05, h1 - 0.04, box_d - 0.01, "glass", col=tuple(c * t for c in tint))
            for m in ms[1:-1]:
                F.bar(part, m - 0.028, m + 0.028, h0 + 0.05, h1 - 0.04, box_d - 0.06, box_d + 0.03, hide="btd")
            # bracing and the dark back of the box
            F.pane(part, b0, b1, h0 - 0.4, h1, par_d + 0.02, "matte", col=lin("#4a4c4b", 0.6))
            for k, (a, b) in enumerate(zip(ms, ms[1:])):
                c = lin("#c9cbc6", 0.55)
                y0, y1 = h0 + 0.12, h1 - 0.12
                if k % 2 == 0:
                    y0, y1 = y1, y0
                part.beam(F.P(a, y0, par_d + 0.45), F.P(b, y1, par_d + 0.45), 0.05, 0.05, "matte", col=c, caps=False)
            for y in (h0 + 0.10, h1 - 0.10):
                part.beam(F.P(b0, y, par_d + 0.45), F.P(b1, y, par_d + 0.45), 0.06, 0.06, "matte", col=lin("#c9cbc6", 0.55), caps=False)
        F.bar(part, b0, b1, h1 - 0.05, h1 + 0.03, par_d, box_d + 0.04, hide="blr")
        F.bar(part, b0, b1, h0 - 0.03, h0 + 0.06, box_d - 0.07, box_d + 0.04, hide="blr")
        # sloping glazed soffit rising back to the wall... it falls toward the wall: outer edge high, inner edge low
        q = [F.P(b0, h0, box_d), F.P(b1, h0, box_d), F.P(b1, h0 - abs(drop), in_d), F.P(b0, h0 - abs(drop), in_d)]
        part.poly(q, "darkglass" if lod else "glass", (-0.5, 0, -1), col=lin("#6f716c") if lod else lin("#191a17"))
        if not lod:
            for m in ms[1:-1]:
                part.beam(F.P(m, h0 - 0.01, box_d - 0.05), F.P(m, h0 - abs(drop) - 0.01, in_d), 0.045, 0.05, "paint", col="frame", caps=False)
            part.beam(F.P(b0, h0 - abs(drop) / 2 - 0.01, (box_d + in_d) / 2), F.P(b1, h0 - abs(drop) / 2 - 0.01, (box_d + in_d) / 2), 0.045, 0.04, "paint",
                      col="frame", caps=False)
        # recessed windows between the ledge and the soffit
        lt = E["ledge_top"][i]
        top = h0 - abs(drop) + 0.02
        if lod:
            F.pane(part, b0, b1, lt, top, win_d, "darkglass")
            for m in ms[1:-1]:
                F.pane(part, m - 0.03, m + 0.03, lt, E["rail_h"][i], led_d - 0.05, "satin", col=lin("cream", 0.88))
        else:
            tr = lt + 1.18
            for k, (a, b) in enumerate(zip(ms, ms[1:])):
                reflect(part, F, a, b, lt, tr, win_d, seed + k, 0.16, 0.1, paving=False)
                if i == 1 and hash01(k, i, seed + 5) > 0.35:        # some of the upper lights catch the sky
                    F.pane(part, a, b, tr, top, win_d, "paint", col=lin("#a9b8c6", 0.55 + 0.35 * hash01(k, i, seed + 3)))
                else:
                    reflect(part, F, a, b, tr, top, win_d, seed + k + 20, 0.16, 0.1, paving=False)
            for m in ms[1:-1]:
                F.bar(part, m - 0.03, m + 0.03, lt, top, win_d, win_d + 0.07, hide="btd")
            F.bar(part, b0, b1, tr - 0.03, tr + 0.03, win_d, win_d + 0.06, hide="blr")
        # the railed ledge
        t = E["ledge_t"]
        F.cstrip(part, S, (win_d, lt - t), (led_d, lt - t), "smooth", k=0.55)
        F.cstrip(part, S, (led_d, lt - t), (led_d, lt), "weather", top=lt, k=0.98)
        F.cstrip(part, S, (led_d, lt), (win_d, lt), "smooth", k=0.92, kq=0.6)
        r = E["rail_h"][i]
        F.bar(part, b0, b1, r, r + 0.12, led_d - 0.11, led_d - 0.02, "satin", col="cream", hide="lr")
        if not lod:
            for m in ms[1:-1]:
                F.bar(part, m - 0.03, m + 0.03, lt, r, led_d - 0.10, led_d - 0.04, "satin", col=lin("cream", 0.88), hide="td")
        # wall between the ledge and the glass box below
        if i < 2:
            F.pane(part, b0, b1, E["box"][i + 1][1], lt - t + 0.01, win_d + 0.01, "matte", col=lin("#55534d", 0.6))
    base(part, F, ms, seed)


def base(part, F, ms, seed):
    """Ground floor of the bay: a pale strip, sloping mirror glass, a sill rail and a dark glass wall."""
    b0, b1 = ms[0], ms[-1]
    (cu0, ch0), (cu1, ch1) = E["canopy"]
    d0, d1, bd = -cu0, -cu1, -E["base_u"]
    lod = part.lod
    F.bar(part, b0, b1, ch0 - 0.02, ch0 + 0.14, -E["window_u"], d0 + 0.05, "satin", col=lin("#b9b8b0"), hide="blr")
    F.pane(part, b0, b1, ch0 + 0.1, E["ledge_top"][2] - E["ledge_t"], -E["window_u"] + 0.01, "matte", col=lin("#4a4843", 0.6))
    nrm = (-(ch0 - ch1), 0, d1 - d0)
    cells = [(b0, b1)] if lod else list(zip(ms, ms[1:]))
    for k, (a, b) in enumerate(cells):
        x = 0.13 * k + 0.3 * hash01(k, seed, 7)
        part.poly([F.P(a, ch1, d1), F.P(b, ch1, d1), F.P(b, ch0, d0), F.P(a, ch0, d0)], "mirror0", nrm,
                  uv=[(x, 0.1), (x + 0.16 * (b - a) / 1.6, 0.1), (x + 0.16 * (b - a) / 1.6, 0.8), (x, 0.8)], col=lin("#b9bd9c"))
        if not lod and k:
            part.beam(F.P(a, ch1 + 0.02, d1), F.P(a, ch0 + 0.02, d0), 0.04, 0.05, "paint", col="frame", caps=False)
    F.bar(part, b0, b1, ch1 - 0.07, ch1 + 0.05, bd - 0.05, d1 + 0.05, "satin", col=lin("#a9a89f"), hide="blr")
    if lod:
        F.pane(part, b0, b1, P.FOOT, ch1, bd, "satin", col=lin("#2b2826"))
        for m in ms[1:-1]:
            F.pane(part, m - 0.03, m + 0.03, P.FOOT, ch1, bd + 0.03, "paint", col="frame")
        return
    F.pane(part, b0, b1, P.BASE_Y - 0.05, ch1 - 0.06, bd - 0.02, "glass", col=lin("#241f1a"))
    F.pane(part, b0, b1, P.FOOT, P.BASE_Y - 0.04, bd, "paint", col=lin("#4b4842"))
    for m in [b0 + 0.03] + ms[1:-1] + [b1 - 0.03]:
        F.bar(part, m - 0.03, m + 0.03, P.BASE_Y - 0.1, ch1 - 0.06, bd - 0.06, bd + 0.04, hide="btd")
    bm = E["base_mull"]
    F.bar(part, b0, b1, bm - 0.035, bm + 0.035, bd - 0.06, bd + 0.045, hide="blr")
    F.bar(part, b0, b1, P.BASE_Y - 0.3, P.BASE_Y + 0.08, bd - 0.06, bd + 0.045, hide="blrd")
    # room behind: floor, ceiling with lights, back wall, a run of tables
    bk = 37.2
    top = ch1 + 0.35
    fl = P.BASE_Y + 0.05
    for a, b in zip(ms[0::3], ms[3::3]):
        part.poly([F.P(a, fl, bd - 0.06), F.P(b, fl, bd - 0.06), F.P(b, fl, bk), F.P(a, fl, bk)], "matte", (0, 0, 1), col=lin("#7b7264", 0.30))
        part.poly([F.P(a, top, bd - 0.06), F.P(b, top, bd - 0.06), F.P(b, top, bk), F.P(a, top, bk)], "matte", (0, 0, -1), col=lin("#cfcec4", 0.28))
        c = (a + b) / 2
        for d in (41.8, 39.4):
            part.poly([F.P(c - 0.6, top - 0.012, d - 0.15), F.P(c + 0.6, top - 0.012, d - 0.15), F.P(c + 0.6, top - 0.012, d + 0.15), F.P(c - 0.6, top - 0.012, d + 0.15)],
                      "matte", (0, 0, -1), col=(0.95, 0.93, 0.84))
        q0, q1 = F.P(c - 1.0, fl + 0.70, 41.6), F.P(c + 1.0, fl + 0.74, 40.7)
        part.box(q0[0], q1[0], q0[1], q1[1], q0[2], q1[2], "matte", col=lin("#8a6a48", 0.5))
        for s in (-0.85, 0.85):                             # panel legs
            p0, p1 = F.P(c + s - 0.03, fl, 41.5), F.P(c + s + 0.03, fl + 0.70, 40.8)
            part.box(p0[0], p1[0], p0[1], p1[1], p0[2], p1[2], "matte", col=lin("#8a6a48", 0.32), skip="TB")
    F.pane(part, b0, b1, fl, top, bk, "matte", col=lin("#b5aa93", 0.20))
    for x, s in ((b0, 1), (b1, -1)):
        part.poly([F.P(x, fl, bd - 0.06), F.P(x, fl, bk), F.P(x, top, bk), F.P(x, top, bd - 0.06)], "matte", (0, s, 0), col=lin("#b5aa93", 0.20))
    F.pane(part, b0, b1, ch1, top, bd - 0.07, "matte", col=lin("#55534d", 0.5), flip=-1)


def build(part):
    bay(part, 41)
    bay(Mirrored(part, P.MIRROR_U), 43)
