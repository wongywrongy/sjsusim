"""Builds the interior of Morris Dailey Auditorium: python -X utf8 blender/interiors/morris_dailey/build.py [--data]   (--data: JSON only)"""
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from interiors.kit import furniture  # noqa: E402
from interiors.kit.interior import Interior  # noqa: E402
from interiors.morris_dailey import balcony, facts as F, hall, items, lobby, shell, stage  # noqa: E402

SLUG = "morris_dailey"


def overlap(B, by=0.03):
    """Every floor reaches a little under its neighbour, so that nobody falls through where two of them only touch."""
    for s in B.surfaces:
        if len(s["ring"]) != 4:
            raise ValueError("%s is not a rectangle" % s["id"])
        us, vs = [p[0] for p in s["ring"]], [p[1] for p in s["ring"]]
        s["ring"] = [(u + (by if u > sum(us) / 4 else -by), v + (by if v > sum(vs) / 4 else -by)) for u, v in s["ring"]]


def make():
    B = Interior(F.ID, F.NAME, F.ANCHOR[0], F.ANCHOR[1], F.YAW, shell.outline(), [("main", "Main floor", F.LOBBY), ("upper", "Balcony", F.UPPER)], SLUG,
                 hide=["door_main_", "recess_entry_main", "glass_entry_main_"], kit=True)
    lobby.build(B)
    hall.build(B)
    upstairs = balcony.build(B)
    stage.build(B)
    shell.build(B)
    overlap(B)
    seats = len(B.props["md_seat"])
    if seats != F.TOTAL:
        raise ValueError("%d seats, there must be %d" % (seats, F.TOTAL))
    print("seats: %d below, %d in the balcony" % (seats - upstairs, upstairs))
    return B


if __name__ == "__main__":
    t = time.time()
    models = "--data" not in sys.argv
    B = make()
    print("built in %.1f s:" % (time.time() - t), {z: m.tris() for z, m in B.zones.items()}, "walls", len(B.walls), "surfaces", len(B.surfaces), "lights", len(B.lights))
    furniture.save_own(SLUG, items.ITEMS, models)
    print("saved in %.1f s:" % (time.time() - t), B.save(models=models))
