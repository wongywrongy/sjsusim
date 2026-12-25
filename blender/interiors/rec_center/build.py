"""Builds the Recreation Center's interior: python -X utf8 blender/interiors/rec_center/build.py [--data] [--publish]
--data: JSON only. --publish: also write index_entry.json, from which the interiors kit puts together the game's index."""
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from interiors.kit import furniture, interior  # noqa: E402
from interiors.kit.mesh import glb  # noqa: E402
from interiors.rec_center import cardio, court, facts as F, gym, hall, items, shell, south  # noqa: E402

TMP = os.path.join(interior.ROOT, ".tmp", "interior_rec_center", "build")
interior.TMP = furniture.TMP = TMP       # keep out of the other buildings' scratch folder


class Center(interior.Interior):
    """The kit's Interior, except that the shared index is left alone and the lab gets an index of its own."""

    def prop(self, item, u, v, h=None, yaw=0.0, tint=None):
        """A colour may be given as such; the file holds its number in the item's list."""
        super().prop(item, u, v, h, yaw, items.HEX.index(tint) if isinstance(tint, str) else tint)

    def save(self, public=interior.PUBLIC, models=True):
        sizes = {}
        out = os.path.join(public, "models", "interiors", self.slug)
        have = [z for z, m in self.zones.items() if m.tris()]
        if models:
            os.makedirs(TMP, exist_ok=True)
            os.makedirs(out, exist_ok=True)
            for z in have:
                lo, hi = self.zones[z].bounds()
                if max(hi - lo) > 63.9:
                    raise ValueError("zone %s spans %.1f m, one mesh holds 64" % (z, max(hi - lo)))
                glb([(z, self.zones[z], True)], os.path.join(TMP, z + ".glb"))
            jobs = [z + ".glb" for z in have]
            for old in os.listdir(out):
                if old.endswith(".glb") and old not in jobs:
                    os.remove(os.path.join(out, old))
            interior.pack(TMP, out, jobs)
        for z in have:
            p = os.path.join(out, z + ".glb")
            if os.path.exists(p):
                sizes[z] = os.path.getsize(p)
        data = os.path.join(public, "data", "interiors")
        interior.dump(self.data(sizes), os.path.join(data, self.slug + ".json"))
        interior.dump(dict(version=1, kit="data/interiors/kit.json", buildings=[self.index_entry()]), os.path.join(data, self.slug + "_index.json"))
        interior.dump(dict(about="Which parts of rec_center.json are placed by guess.", approximate=F.APPROXIMATE), os.path.join(data, self.slug + "_sources.json"))
        return sizes


def make():
    B = Center(F.ID, F.NAME, F.FRAME["x"], F.FRAME["z"], F.FRAME["yawDeg"], F.OUTLINE, F.LEVELS, F.SLUG, hide=F.HIDE, kit=True)
    hall.build(B)
    gym.build(B)
    court.build(B)
    south.build(B)
    cardio.build(B)
    shell.build(B)
    return B


if __name__ == "__main__":
    t = time.time()
    models = "--data" not in sys.argv
    B = make()
    print("built in %.1f s:" % (time.time() - t), {z: m.tris() for z, m in B.zones.items()}, sum(m.tris() for m in B.zones.values()))
    count = furniture.save_own(F.SLUG, items.ITEMS, models=models)
    sizes = B.save(models=models)
    if "--publish" in sys.argv:
        interior.dump(B.index_entry(), os.path.join(F.HERE, "index_entry.json"))
    print("saved in %.1f s:" % (time.time() - t), {k: round(v / 1000) for k, v in sizes.items()}, "kB")
    own = {k: (len(B.props.get(k, [])), n) for k, n in count.items()}
    print("items (pieces, triangles near and far):", own)
    print("own furniture, all pieces near / far:", sum(c * n[0] for c, n in own.values()), sum(c * n[-1] for c, n in own.values()))
    print("lights", len(B.lights), "windows", len(B.windows), "walls", len(B.walls), "blocks", len(B.blocks), "surfaces", len(B.surfaces), "rooms", len(B.rooms), "doors", len(B.doors))
