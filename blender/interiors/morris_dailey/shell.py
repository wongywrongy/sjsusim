"""What closes the building: the outer walls the exterior model publishes, the entrance steps, the doors that stay shut."""
import math

from . import facts as F

LOW, HIGH = -3.0, 13.0
NAMES = {"door_naisle": "Auditorium exit", "door_saisle": "Auditorium exit", "door_stage": "Stage door", "door_swing": "Offices", "door_nrange": "Offices", "door_leanto": "Backstage"}


def outline():
    """The ground that this interior replaces: lobby, hall and stage house, along their outer wall faces."""
    s = F.S
    u0, w, v1, v0 = s["portal"][0], F.LOBBY_E, F.V1 + F.T, F.V0 - F.T
    n, q = F.L_V1 + F.T, F.L_V0 - F.T
    e, b, t = F.U1 + F.T, F.BACK_U + 0.6, F.T
    return [(u0, q), (w, q), (w, v0), (e, v0), (e, F.WINGS[0] - t), (b, F.WINGS[0] - t), (b, F.WINGS[1] + t), (e, F.WINGS[1] + t), (e, v1), (w, v1), (w, n), (u0, n)]


def build(B):
    rings = F.outside_rings()
    walls(B, rings[0])
    entrance(B, rings[1:])
    shut(B)


def walls(B, ring):
    """Complete, because it takes the place of the building's solid outline, with one gap at the portal."""
    u, c, w = F.S["portal"][0], F.AX, F.S["portal"][2] / 2
    cut = 0
    for p, q in zip(ring, ring[1:] + ring[:1]):
        lo, hi = sorted((p[1], q[1]))
        at = p[0]                                           # the portal's own wall may stand back a little from the street front
        if abs(p[0] - q[0]) < 0.05 and u - 0.05 < at < F.DOOR_U + 0.05 and lo < c < hi:
            for a, b in ((lo, c - w), (c + w, hi)):
                if b - a > 0.02:
                    B.stop((at, a), (at, b), LOW, HIGH)
            B.stop((at, c - w), (at, c + w), F.S["portal"][4], HIGH)
            cut += 1
        else:
            B.stop(p, q, LOW, HIGH)
    if cut != 1:
        raise ValueError("the portal must cut exactly one outer wall, not %d" % cut)
    for v in (c - w, c + w):                                # sides of the recess
        B.stop((u, v), (F.DOOR_U, v), LOW, HIGH)


def entrance(B, cheeks):
    """Landing and five steps with their low side walls and three handrails, as the exterior draws them."""
    u, c, half = F.S["portal"][0], F.AX, 3.20
    land, run, n = 2.20, 0.32, 5
    front = u - land - (n - 1) * run
    B.walk("out.landing", [(u - land, c - half), (F.DOOR_U, c - half), (F.DOOR_U, c + half), (u - land, c + half)], F.LOBBY)
    top, foot = u - land + run / 2, front - run / 2
    B.walk("out.steps", [(foot, c - half), (u - land, c - half), (u - land, c + half), (foot, c + half)], slope=(foot, c, F.FRONT, u - land, c, F.LOBBY), riser=(F.LOBBY - F.FRONT) / n)
    for r in cheeks:
        B.block(r, LOW, F.LOBBY + 0.34)
    for v in (c - half + 0.10, c, c + half - 0.10):
        B.stop((u - land + 0.15, v), (front - 0.05, v), F.FRONT - 0.5, F.LOBBY + 0.9, clear=True)
    return top


def shut(B):
    """Every other outside door is a wall: its leaves belong to the exterior, behind them nothing is built."""
    n = F.door_numbers()
    w, lo, hi = F.S["door"]
    out = {59.0: (1.0, 0.0), 149.0: (0.0, -1.0), 239.0: (-1.0, 0.0), 329.0: (0.0, 1.0)}
    rows = [("door_naisle_%d" % (i + 1), u, v, w, lo, hi, 329.0) for i, (u, v) in enumerate(F.S["north"])]
    rows += [("door_saisle_%d" % (i + 1), u, v, w, lo, hi, 149.0) for i, (u, v) in enumerate(F.S["south"])]
    rows += list(F.S["others"])
    for id, u, v, width, z0, z1, bearing in sorted(rows, key=lambda r: n[r[0]]):
        o = out[round(bearing)]
        d = (-o[1] * width / 2, o[0] * width / 2)
        hall = id.rstrip("1234_") in ("door_naisle", "door_saisle") and id[-1].isdigit()
        name = "Auditorium exit" if hall else NAMES.get(id.rsplit("_", 1)[0], "Offices") if not id.startswith(("door_naisle", "door_saisle")) else "Service"
        B.door("%s:%d" % (B.id, n[id]), "shut", (u - d[0], v - d[1]), (u + d[0], v + d[1]), z0, z1 - z0, o, "hall" if hall else "closed", outside=True, name=name, level="main", source="photo" if hall else "guess")
