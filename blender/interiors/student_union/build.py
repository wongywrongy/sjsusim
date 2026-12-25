"""Builds the Student Union interior: python blender/interiors/student_union/build.py [--data]   (--data: JSON only)"""
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
import interiors.student_union as pkg  # noqa: E402
from interiors.kit.interior import Interior  # noqa: E402
from interiors.kit import furniture  # noqa: E402
from interiors.student_union import atrium, doors, facts as F  # noqa: E402


def make():
    B = Interior(F.ID, "Diaz Compean Student Union", F.ANCHOR[0], F.ANCHOR[1], F.YAW, doors.outline(),
                 [("lower", "Lower level", F.LOWER), ("ground", "Ground level", F.GROUND), ("upper", "Upper level", F.UPPER)], "student_union",
                 hide=["SU_InteriorShell"])
    atrium.build(B)
    doors.outside(B)
    return B


if __name__ == "__main__":
    t = time.time()
    B = make()
    print("built in %.1f s:" % (time.time() - t), {z: m.tris() for z, m in B.zones.items()})
    sizes = B.save(models="--data" not in sys.argv)
    kit = furniture.save(models="--data" not in sys.argv)
    print("saved in %.1f s:" % (time.time() - t), sizes, "furniture", {k: v for k, v in kit.items() if v[0] > 700})
