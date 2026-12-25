"""What stands on the ground floor. Desks, bins, stanchions, plants and the directory follow the atrium photos; the rest is a guess."""
from . import facts as F, floors, ground as GR
from .floors import displays, inside_any, lounge, table, tables

G = GR.G


def put(B, item, u, v, yaw=0, tint=None):
    B.prop(item, u, v, G(u), yaw, tint)


def west(B):
    h = F.H["1"]
    cols = floors.col_boxes((F.ROW_SW, F.ROW_NE, F.ROW_NE2))
    # self-checkout and hold shelves on the south side of the spine
    for i in range(4):
        put(B, "kl_kiosk", -29.5 + 1.8 * i, -11.6, 90)
    for i in range(3):
        put(B, "kl_display", -21.4 + 2.6 * i, -10.6, 0, i)
    # new books and chairs on the north side
    displays(B, -35.5, 4.6, -23.6, 11.2, h, skip=cols)
    lounge(B, -22.6, 4.6, -14.6, 16.6, h, skip=cols)
    lounge(B, -35.8, 12.0, -24.8, 16.8, h, skip=cols)
    # cafe
    for i, u in enumerate((-34.3, -31.6, -28.9)):
        for j, v in enumerate((-18.6, -15.6)):
            if u < -30:
                continue
            table(B, u, v, h, 90, chairs=4, seed=i + j)
    for i in range(4):
        B.prop("kl_counter", -30.8 + 1.62 * i, -22.2, h, 90)
    # children
    core = [F.CORES["d"]]
    displays(B, -38.6, 20.2, -31.8, 25.4, h, skip=core)
    displays(B, -25.8, 19.6, -14.6, 23.0, h, skip=core)
    tables(B, -34.4, 26.2, -16.0, 30.6, h, du=3.7, skip=core)
    put(B, "kl_planter", -37.6, 15.8)
    put(B, "kl_planter", -37.5, -6.9)
    for v in (-4.6, 2.1):
        put(B, "kl_bin", -34.9, v)
    put(B, "kl_panel", -35.6, -1.3, 0)
    B.prop("kl_sign", -30.0, -1.3, GR.TOP, 0)


def middle(B):
    h = F.H["1"]
    cols = floors.col_boxes((F.ROW_SW, F.ROW_NE, F.ROW_NE2, F.ROW_SW2))
    # the round information desk [photo: near the south-west columns, west of the skylight]
    put(B, "kl_ring_desk", -0.4, -2.6, 0)
    # services counter with its queue
    n = 6
    for i in range(n):
        put(B, "kl_counter", 5.6 + 1.62 * i, -9.6, 90)
    for i in range(4):
        put(B, "kl_stanchion", 6.4 + 1.85 * i, -7.4, -90)
    # circulation: counters with screens beyond the escalators
    for i in range(5):
        put(B, "kl_counter", 21.2 + 1.62 * i, 10.4, -90)
    # by the foot of the escalators
    put(B, "kl_panel", 1.7, 3.2, -90)
    for i, t in enumerate((0, 1, 2)):
        put(B, "kl_club", 8.4 + 0.95 * i, 2.35, -90, t)
    for u in (16.3, 17.1):
        put(B, "kl_bin", u, 2.2)
    put(B, "kl_planter", 17.6, -1.2)
    put(B, "kl_stanchion", 18.6, -4.7, 0)
    B.prop("kl_sign", 12.4, -4.2, F.H["2"] - 0.98, 0)
    B.prop("kl_sign", 21.0, -4.2, GR.LOW, 0)
    B.prop("kl_sign", 22.0, 6.6, GR.TOP, 90)
    # stair hall and the reading area behind the services
    lounge(B, -4.6, 11.0, 3.0, 16.8, h, skip=cols)
    skip = cols + [GR.SERVICES, F.CORES["b"]]
    tables(B, -17.4, -25.2, 24.0, -17.6, h, du=4.1, skip=skip)
    tables(B, 1.0, -30.0, 24.6, -26.6, h, du=4.1, skip=[])
    tables(B, 13.0, -35.0, 22.2, -31.4, h, du=4.1, skip=[])
    displays(B, -13.6, -16.2, 1.4, -8.0, h, skip=skip)
    lounge(B, 19.6, -15.6, 24.6, -8.0, h, skip=skip)


def east(B):
    cols = floors.col_boxes((F.ROW_SW, F.ROW_NE, F.ROW_NE2, F.ROW_SW2))
    h = F.H["1"]
    # computer commons
    core = [F.CORES["a"]]
    i = 0
    for v in (-23.2, -19.4, -12.6, -9.0):
        for u in range(27, 53, 4):
            x = u + (0.8 if v < -15 else 0)
            if inside_any(x, v, cols + core, 1.4) or x > 57.5 + (v + 5.4) * 0.468 - 3.2:
                continue
            GRh = G(x)
            table(B, x, v, GRh, 0, "kl_pc_table", 4, i)
            i += 1
    # browsing library
    displays(B, 29.8, 14.8, 37.4, 22.4, h, skip=cols)
    displays(B, 27.4, 4.6, 36.0, 11.6, h, skip=cols)
    lounge(B, 36.6, 5.0, 41.0, 13.4, F.CAMPUS_H, skip=cols)
    # campus lobby
    put(B, "kl_planter", 37.2, 2.2)
    put(B, "kl_planter", 37.2, -4.7)
    put(B, "kl_bin", 40.9, 2.3)
    put(B, "kl_panel", 41.6, -4.5, 90)
