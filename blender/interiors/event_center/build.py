"""Builds the inside of the Event Center: python -X utf8 blender/interiors/event_center/build.py [--data]   (--data: JSON only)
Writes index_entry.json for the shared list with --publish."""
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from interiors.kit import furniture, interior  # noqa: E402
from interiors.kit.mesh import glb  # noqa: E402
from interiors.event_center import bowl, concourse, facts as F, items, lower, roof  # noqa: E402
from interiors.event_center.half import Half  # noqa: E402

TMP = os.path.join(interior.ROOT, ".tmp", "interior_event_center", "build")
interior.TMP = furniture.TMP = TMP          # out of the other buildings' scratch folder


class Arena(interior.Interior):
    """The kit's Interior with an index of its own beside the shared one, for the lab page and the walk test."""

    def save(self, public=interior.PUBLIC, models=True):
        out = os.path.join(public, "models", "interiors", self.slug)
        have = [z for z, m in self.zones.items() if m.tris()]
        if models:
            os.makedirs(TMP, exist_ok=True)
            os.makedirs(out, exist_ok=True)
            for z in have:
                glb([(z, self.zones[z], True)], os.path.join(TMP, z + ".glb"))
            jobs = [z + ".glb" for z in have]
            for old in os.listdir(out):
                if old.endswith(".glb") and old not in jobs:
                    os.remove(os.path.join(out, old))
            interior.pack(TMP, out, jobs)
        path = lambda z: os.path.join(out, z + ".glb")
        sizes = {z: os.path.getsize(path(z)) for z in have if os.path.exists(path(z))}
        data = os.path.join(public, "data", "interiors")
        interior.dump(self.data(sizes), os.path.join(data, self.slug + ".json"))
        interior.dump(dict(version=1, kit="data/interiors/kit.json", buildings=[self.index_entry()]), os.path.join(data, self.slug + "_index.json"))
        return sizes


def make():
    # the other rooms behind the concourse windows and the Sport Club are not built: their stand-ins stay
    B = Arena(F.ID, F.NAME, F.FRAME["x"], F.FRAME["z"], F.FRAME["yawDeg"], F.OUTLINE, F.LEVELS, F.SLUG, hide=["door_lobby", "door_concourse_"], kit=True)
    zones = ["bowl_w", "bowl_e", "conc_sw", "conc_nw", "conc_se", "conc_ne", "lower"]
    for z in zones:
        B.zone(z, sees=zones if z != "lower" else ["lower", "bowl_w", "bowl_e", "conc_ne", "conc_se"], first=z in ("conc_sw", "conc_nw", "bowl_w", "lower"))
    count = 0
    for north in (False, True):
        H = Half(B, north)
        count += bowl.build(H)
        concourse.build(H)
        lower.hall(H)
    if count != sum(F.SEATS.values()):
        raise ValueError("%d seats, the published plan has %d" % (count, sum(F.SEATS.values())))
    bowl.west_walk(B)
    for zone in ("bowl_w", "bowl_e"):
        bowl.court(B.zone(zone), zone)
    bowl.furnish(B)
    lower.lobby(B)
    concourse.shell(B)
    roof.build(B)
    # the sill behind the louvres over the cut corners sticks 3 cm through the wall (kit/intrude.mjs; the other pieces it
    # lists lie above a ceiling, are reveals of open doors, or face away)
    B.cuts += [[-22.9, -33.1, 7.70, -18.0, -28.25, 7.80], [-22.9, 29.95, 7.70, -18.0, 34.8, 7.80]]
    print("seats:", count)
    return B


if __name__ == "__main__":
    t = time.time()
    models = "--data" not in sys.argv
    B = make()
    print("built in %.1f s:" % (time.time() - t), {z: m.tris() for z, m in B.zones.items()})
    print("kit:", furniture.save_own(F.SLUG, items.ITEMS, models))
    print("saved in %.1f s:" % (time.time() - t), {k: round(v / 1000) for k, v in B.save(models=models).items()}, "kB")
    if "--publish" in sys.argv:
        interior.dump(B.index_entry(), os.path.join(F.HERE, "index_entry.json"))
    print({k: len(v) for k, v in B.props.items()})
    print("lights", len(B.lights), "walls", len(B.walls), "surfaces", len(B.surfaces), "rooms", len(B.rooms))
