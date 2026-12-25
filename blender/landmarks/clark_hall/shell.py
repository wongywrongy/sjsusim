"""The concrete masses: four stair towers, the two end wings, parapets and flat roofs, with their small openings."""
import params as P
from kit import Hole, concrete_ring, cpoly, lerp, lin

Z = P.Z
CH = P.CHAMFER
RIM = 0.28          # width of the parapet tops


def rim(part, path, t, h_in, h_top, k=0.95):
    """Parapet along an open polyline (outside on the right): the top and the inner face. The outer face is the wall."""
    n = len(path)
    nor = []
    for a, b in zip(path, path[1:]):
        L = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        nor.append(((b[1] - a[1]) / L, -(b[0] - a[0]) / L))
    inner = []
    for i, p in enumerate(path):
        n1, n2 = nor[max(0, i - 1)], nor[min(n - 2, i)]
        q = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        inner.append((p[0] - (n1[0] + n2[0]) * t / q, p[1] - (n1[1] + n2[1]) * t / q))
    for i in range(n - 1):
        a, b, c, d = path[i], path[i + 1], inner[i + 1], inner[i]
        cpoly(part, [(a[0], a[1], Z(h_top)), (b[0], b[1], Z(h_top)), (c[0], c[1], Z(h_top)), (d[0], d[1], Z(h_top))], (0, 0, 1), k)
        cpoly(part, [(d[0], d[1], Z(h_in)), (c[0], c[1], Z(h_in)), (c[0], c[1], Z(h_top)), (d[0], d[1], Z(h_top))],
              (-nor[i][0], -nor[i][1], 0), k * 0.86)


def flat(part, u0, u1, v0, v1, h, k=1.0):
    """Pale membrane roof."""
    n = 1 if part.lod else 3
    for i in range(n):
        for j in range(n):
            a, b = lerp(u0, u1, i / n), lerp(u0, u1, (i + 1) / n)
            c, d = lerp(v0, v1, j / n), lerp(v0, v1, (j + 1) / n)
            part.poly([(a, c, Z(h)), (b, c, Z(h)), (b, d, Z(h)), (a, d, Z(h))], "matte", (0, 0, 1), col="roof")


def hole(axis, plane, a0, a1, h0, h1, depth, **kw):
    o = Hole(a0, a1, h0, h1, depth, **kw)
    o.axis, o.plane = axis, plane
    return o


def orient(ring, east):
    """Rings are written for the west side; the mirrored one has to run the other way round."""
    return ring[::-1] if east else ring


def south_tower(part, T, east):
    part.comp = "towers"
    s = -1.0 if east else 1.0
    uo, ui = (T["u1"], T["u0"]) if east else (T["u0"], T["u1"])
    v0, v1, rv = T["v0"], T["v1"], T["roof_v1"]
    body = [(uo, v1), (uo, v0 + CH), (uo + s * CH, v0), (ui, v0), (ui, rv)]
    cap = [(uo, v1), (uo, v0), (ui, v0), (ui, rv)]
    hs = [hole(1, uo, P.SLIT_V[0], P.SLIT_V[1], h0, h1, 0.30) for h0, h1 in P.SLITS]
    concrete_ring(part, orient(body, east), P.FOOT, P.TOWER_CAP, holes=hs, weather=P.TOWER_TOP)
    concrete_ring(part, orient(cap, east), P.TOWER_CAP, P.TOWER_TOP, weather=P.TOWER_TOP)
    # underside of the square cap over the cut corner
    cpoly(part, [(uo, v0 + CH, Z(P.TOWER_CAP)), (uo, v0, Z(P.TOWER_CAP)), (uo + s * CH, v0, Z(P.TOWER_CAP))], (0, 0, -1), 0.62)
    # the back of the tower above the roof, and the free parapet that closes the end of the tile slope
    t = s * P.PARAPET_T
    ret = T["ret_u"]
    back = [(ui, rv), (uo + t, rv), (uo + t, v1 - P.PARAPET_T), (ret, v1 - P.PARAPET_T), (ret, v1)]
    concrete_ring(part, orient(back, east), P.MAIN_ROOF - 0.1, P.TOWER_TOP, weather=P.TOWER_TOP)
    concrete_ring(part, orient([(ret, v1), (uo, v1)], east), P.WING_ROOF - 0.2, P.TOWER_TOP, weather=P.TOWER_TOP)
    for q in ([(uo, rv), (uo + t, rv), (uo + t, v1), (uo, v1)], [(uo + t, v1 - P.PARAPET_T), (ret, v1 - P.PARAPET_T), (ret, v1), (uo + t, v1)]):
        cpoly(part, [(a, b, Z(P.TOWER_TOP)) for a, b in q], (0, 0, 1), 0.95)
    r = [(uo, rv), (uo, v0), (ui, v0), (ui, rv), (uo, rv)]
    rim(part, orient(r, east), RIM, T["roof"], P.TOWER_TOP)
    flat(part, min(uo, ui) + 0.1, max(uo, ui) - 0.1, v0 + 0.1, rv - 0.1, T["roof"])
    if not part.lod:
        for h0, h1 in P.SLITS:          # dark slot windows with a bronze frame
            slot_window(part, uo + s * 0.30, P.SLIT_V[0], P.SLIT_V[1], h0, h1, -s)
        scupper(part, uo, P.SCUPPER["v"], P.SCUPPER["h"], -s)


def slot_window(part, u, v0, v1, h0, h1, out):
    """Window in a wall along v: a frame with glass; out = -1 (faces west) or +1."""
    n = (out, 0, 0)
    f = 0.045
    for a0, a1, b0, b1 in ((v0, v1, h0, h0 + f), (v0, v1, h1 - f, h1), (v0, v0 + f, h0 + f, h1 - f), (v1 - f, v1, h0 + f, h1 - f)):
        part.poly([(u, a0, Z(b0)), (u, a1, Z(b0)), (u, a1, Z(b1)), (u, a0, Z(b1))], "paint", n, col="bronze")
    g = u - out * 0.02
    part.poly([(g, v0 + f, Z(h0 + f)), (g, v1 - f, Z(h0 + f)), (g, v1 - f, Z(h1 - f)), (g, v0 + f, Z(h1 - f))], "darkglass", n)


def scupper(part, u, v, h, out):
    """Round overflow hole in the parapet: a dark disc with a thin lip."""
    r = P.SCUPPER["r"]
    import math
    c = [(u + out * 0.004, v + r * math.cos(t * math.pi / 5), Z(h) + r * math.sin(t * math.pi / 5)) for t in range(10)]
    part.poly(c, "paint", (out, 0, 0), col=(0.012, 0.012, 0.012))


def north_towers(part):
    part.comp = "towers"
    T = P.NW
    uo, ui, v0, v1 = T["u0"], T["u1"], T["v0"], T["v1"]
    body = [(ui, P.N_GLASS_V - 0.3), (ui, v1), (uo + CH, v1), (uo, v1 - CH), (uo, v0)]
    cap = [(ui, v0), (ui, v1), (uo, v1), (uo, v0)]
    concrete_ring(part, body, P.FOOT, P.MAIN_ROOF, weather=P.TOWER_TOP)
    up = [(ui, v0), (ui, v1), (uo + CH, v1), (uo, v1 - CH), (uo, v0)]
    concrete_ring(part, up, P.MAIN_ROOF, P.TOWER_CAP, weather=P.TOWER_TOP)
    concrete_ring(part, cap, P.TOWER_CAP, P.TOWER_TOP, weather=P.TOWER_TOP)
    concrete_ring(part, [(uo, v0), (ui, v0)], P.WING_ROOF - 0.2, P.TOWER_TOP, weather=P.TOWER_TOP)
    cpoly(part, [(uo, v1 - CH, Z(P.TOWER_CAP)), (uo, v1, Z(P.TOWER_CAP)), (uo + CH, v1, Z(P.TOWER_CAP))], (0, 0, -1), 0.62)
    rim(part, [(ui, v0), (ui, v1), (uo, v1), (uo, v0), (ui, v0)], RIM, T["roof"], P.TOWER_TOP)
    flat(part, uo + 0.1, ui - 0.1, v0 + 0.1, v1 - 0.1, T["roof"])

    T = P.NE                        # open: free walls around the roof
    ui, uo, v0, v1 = T["u0"], T["u1"], T["v0"], T["v1"]
    t = P.PARAPET_T
    concrete_ring(part, [(uo, v0), (uo, v1 - CH), (uo - CH, v1), (ui, v1), (ui, P.N_GLASS_V - 0.3)], P.FOOT, P.MAIN_ROOF, weather=P.TOWER_TOP)
    concrete_ring(part, [(uo, v0), (uo, v1 - CH), (uo - CH, v1), (ui, v1), (ui, T["west_v0"])], P.MAIN_ROOF, P.TOWER_CAP, weather=P.TOWER_TOP)
    concrete_ring(part, [(uo, v0), (uo, v1), (ui, v1), (ui, T["west_v0"])], P.TOWER_CAP, P.TOWER_TOP, weather=P.TOWER_TOP)
    cpoly(part, [(uo, v1 - CH, Z(P.TOWER_CAP)), (uo, v1, Z(P.TOWER_CAP)), (uo - CH, v1, Z(P.TOWER_CAP))], (0, 0, -1), 0.62)
    concrete_ring(part, [(T["south_u0"], v0), (uo, v0)], P.WING_ROOF - 0.2, P.TOWER_TOP, weather=P.TOWER_TOP)
    inner = [(ui, T["west_v0"]), (ui + t, T["west_v0"]), (ui + t, v1 - t), (uo - t, v1 - t), (uo - t, v0 + t), (T["south_u0"], v0 + t),
             (T["south_u0"], v0)]
    concrete_ring(part, inner, P.MAIN_ROOF - 0.05, P.TOWER_TOP, weather=P.TOWER_TOP)
    for q in ([(ui, T["west_v0"]), (ui + t, T["west_v0"]), (ui + t, v1), (ui, v1)], [(ui + t, v1 - t), (uo, v1 - t), (uo, v1), (ui + t, v1)],
              [(uo - t, v0), (uo, v0), (uo, v1 - t), (uo - t, v1 - t)], [(T["south_u0"], v0), (uo - t, v0), (uo - t, v0 + t), (T["south_u0"], v0 + t)]):
        cpoly(part, [(a, b, Z(P.TOWER_TOP)) for a, b in q], (0, 0, 1), 0.95)


def wing(part, W, east):
    """End wing: two masses with a glazed bay between them. The bay itself is in ends.py."""
    part.comp = "wings"
    s = -1.0 if east else 1.0
    uo, ui, bu = (W["u0"], W["u1"], W["bay_u"])
    v0, v1, b0, b1 = W["v0"], W["v1"], W["bay0"], W["bay1"]
    tower = (P.SE["u1"] if east else P.SW["u0"]) + s * 0.3      # run into the tower, so no light leaks at the corner
    ntower = (P.NE["u1"] if east else P.NW["u0"]) + s * 0.3
    bw = bu + s * 0.30                                      # wall line behind the bay's glass
    wu, wh = P.WING_WINDOW["u"], P.WING_WINDOW["h"]
    du, dh = P.WING_DOOR["u"], P.WING_DOOR["h"]
    mir = (lambda q: (2 * P.MIRROR_U - q[1], 2 * P.MIRROR_U - q[0])) if east else (lambda q: q)
    wu, du = mir(wu), mir(du)
    hs = [hole(0, v0, wu[0], wu[1], wh[0], wh[1], 0.24), hole(0, v1, wu[0], wu[1], wh[0], wh[1], 0.24),
          hole(0, v0, du[0], du[1], dh[0], dh[1], P.WING_DOOR["recess"])]
    south = [(bw, b0), (uo, b0), (uo, v0 + CH), (uo + s * CH, v0), (tower, v0)]
    north = [(ntower, v1), (uo + s * CH, v1), (uo, v1 - CH), (uo, b1), (bw, b1)]
    for body in (south, north):
        concrete_ring(part, orient(body, east), P.FOOT, P.WING_CAP, holes=hs, weather=P.WING_TOP)
    top = [(ntower, v1), (uo, v1), (uo, b1), (bu, b1), (bu, b0), (uo, b0), (uo, v0), (tower, v0)]
    concrete_ring(part, orient(top, east), P.WING_CAP, P.WING_TOP, weather=P.WING_TOP)
    for v, c in ((v0, 1.0), (v1, -1.0)):
        cpoly(part, [(uo, v + c * CH, Z(P.WING_CAP)), (uo, v, Z(P.WING_CAP)), (uo + s * CH, v, Z(P.WING_CAP))], (0, 0, -1), 0.62)
    rim(part, orient(top, east), RIM, P.WING_ROOF, P.WING_TOP)
    flat(part, min(uo + s * 0.1, ui), max(uo + s * 0.1, ui), v0 + 0.1, v1 - 0.1, P.WING_ROOF)
    # square windows in the end walls
    for v, out in ((v0, -1.0), (v1, 1.0)):
        wall_window(part, wu[0], wu[1], v - out * 0.24, wh[0], wh[1], out, blind=True)


def wall_window(part, u0, u1, v, h0, h1, out, f=0.07, col="bronze", glass="darkglass", blind=False):
    """Fixed window in a wall along u; out = -1 faces south, +1 north. blind: a closed tan blind behind the glass."""
    n = (0, out, 0)
    if part.lod:
        part.poly([(u0, v, Z(h0)), (u1, v, Z(h0)), (u1, v, Z(h1)), (u0, v, Z(h1))], "satin" if blind else glass, n, col=lin("#a59d86", 0.62) if blind else None)
        return
    for a0, a1, b0, b1 in ((u0, u1, h0, h0 + f), (u0, u1, h1 - f, h1), (u0, u0 + f, h0 + f, h1 - f), (u1 - f, u1, h0 + f, h1 - f)):
        part.poly([(a0, v, Z(b0)), (a1, v, Z(b0)), (a1, v, Z(b1)), (a0, v, Z(b1))], "paint", n, col=col)
    g = v - out * 0.03
    q = [(u0 + f, g, Z(h0 + f)), (u1 - f, g, Z(h0 + f)), (u1 - f, g, Z(h1 - f)), (u0 + f, g, Z(h1 - f))]
    part.poly(q, "glass" if blind else glass, n, col=lin("#8a9398", 0.8) if blind else None)
    if blind:
        part.poly([(a, b - out * 0.07, c) for a, b, c in q], "matte", n, col=lin("#c3b896", 0.95))


def shadow_walls(part):
    """Unseen walls 0.7 m inside the towers. The game's sun shadows are drawn from the faces that look away from the sun
    and are biased a little, which let a jagged line of light through where a tower wall meets a wing or the front."""
    part.comp = "shadow walls"
    cap, under = Z(P.TOWER_CAP), Z(P.MAIN_ROOF - 0.1)       # where a tower is open to the sky they stop below its roof
    spans = [(T, T["v0"] + 1.0, T["roof_v1"] - 0.3, cap) for T in (P.SW, P.SE)] + [(T, T["roof_v1"] - 0.3, T["v1"] - 1.0, under) for T in (P.SW, P.SE)]
    spans += [(P.NW, P.NW["v0"] + 1.0, P.NW["v1"] - 1.0, cap), (P.NE, P.NE["v0"] + 1.0, P.NE["v1"] - 1.0, under)]
    for T, c, d, top in spans:
        for u in (T["u0"] + 0.7, T["u1"] - 0.7):
            for n in (-1, 1):
                x = u + n * 0.01
                part.poly([(x, c, Z(P.FOOT)), (x, d, Z(P.FOOT)), (x, d, top), (x, c, top)], "matte", (n, 0, 0), col=(0.05, 0.05, 0.05))


def main_roof(part):
    part.comp = "roofs"
    w, e, n, t = P.WEST_ROOF["ridge"][0] + 0.02, P.EAST_ROOF["ridge"][0] - 0.02, P.NORTH_V - 0.35, P.PARAPET_T
    flat(part, w, e, P.SOUTH_ROOF["ridge"][0] + 0.02, n, P.MAIN_ROOF)
    # it runs on into the niches behind the free parapets of the towers [L]
    flat(part, P.SW["u0"] + t, w, P.SW["roof_v1"], P.SW["v1"] - t, P.MAIN_ROOF)
    flat(part, e, P.SE["u1"] - t, P.SE["roof_v1"], P.SE["v1"] - t, P.MAIN_ROOF)
    flat(part, e, P.NE["u1"] - t, P.NE["v0"] + t, n, P.MAIN_ROOF)
    flat(part, P.NE["u0"] + t, P.NE["u1"] - t, n, P.NE["v1"] - t, P.MAIN_ROOF)


def build(part):
    south_tower(part, P.SW, False)
    south_tower(part, P.SE, True)
    north_towers(part)
    wing(part, P.WW, False)
    wing(part, P.EW, True)
    main_roof(part)
    shadow_walls(part)
