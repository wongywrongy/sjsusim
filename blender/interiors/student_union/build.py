"""Builds the Student Union interior: python blender/interiors/student_union/build.py [--data]   (--data: JSON only)"""
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
import interiors.student_union as pkg  # noqa: E402
from interiors.kit.interior import Interior  # noqa: E402
from interiors.kit import furniture  # noqa: E402
from interiors.kit.mesh import rect  # noqa: E402
from interiors.student_union import atrium, ballroom, bookstore, corridors, doors, facts as F, furniture as own, link, lower, market, square  # noqa: E402


def make():
    B = Interior(F.ID, "Diaz Compean Student Union", F.ANCHOR[0], F.ANCHOR[1], F.YAW, doors.outline(),
                 [("lower", "Lower level", F.LOWER), ("ground", "Ground level", F.GROUND), ("upper", "Upper level", F.UPPER)], "student_union",
                 hide=["SU_InteriorShell", "SU_Door_South", "SU_Door_North", "SU_Door_East", "SU_Door_West", "SU_Door_Terrace"], kit=True)
    link.build(B)
    atrium.build(B)
    corridors.build(B)
    bookstore.build(B)
    square.build(B)
    market.build(B)
    lower.build(B)
    ballroom.build(B)
    doors.outside(B)
    old_front(B)
    lower.closed(B)
    return B


def old_front(B):
    """The outside model keeps the building's old fronts where they now stand indoors (kit/intrude.mjs lists them). Its pairs of
    concrete columns are really there: nobody walks through them. The window that closed the east corridor is gone."""
    for u0, v0, u1, v1, hi in ((4.30, -22.33, 6.57, -20.37, 8.60), (4.30, -12.57, 6.57, -10.61, 8.60), (63.29, -22.33, 65.56, -20.37, 4.40)):
        B.block(rect(u0, v0, u1, v1), F.GROUND - 0.2, hi)
    B.cuts.append([63.4, -20.1, 0.25, 63.7, -16.95, 3.80])


if __name__ == "__main__":
    t = time.time()
    B = make()
    print("built in %.1f s:" % (time.time() - t), {z: m.tris() for z, m in B.zones.items()})
    sizes = B.save(models="--data" not in sys.argv)
    kit = furniture.save(models="--data" not in sys.argv)
    kit.update(furniture.save_own("student_union", own.ITEMS, models="--data" not in sys.argv))
    print("saved in %.1f s:" % (time.time() - t), sizes, "furniture", {k: v for k, v in kit.items() if v[0] > 700})
