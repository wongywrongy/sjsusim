"""Builds the King Library interior: python blender/interiors/king_library/build.py [--data] [--publish]
--data: JSON only. --publish: also write index_entry.json, from which the interiors kit puts together the game's index."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from interiors.kit import furniture, interior  # noqa: E402
from interiors.kit.mesh import Mesh, glb  # noqa: E402
from interiors.king_library import atrium, common as C, doors, facts as F, floors, furnish, ground, items  # noqa: E402

TMP = os.path.join(interior.ROOT, ".tmp", "interior_king_library", "build")
interior.TMP = furniture.TMP = TMP       # keep out of the other buildings' scratch folder


class Library(interior.Interior):
    """The kit's Interior, except that a zone is written as two to four meshes (it is longer than the 64 m one mesh may span)
    and that the shared index is left alone."""

    def halves(self, id):
        out = {}
        lo, hi = self.zones[id].bounds()
        wide = hi[1] - lo[1] > 62
        for part, b in self.zones[id].b.items():
            for (first, end, *size), p, n, uv, st, t, tri in zip(b.charts, b.p, b.n, b.uv, b.st, b.t, b.i):
                mid = (p.min(0) + p.max(0)) / 2
                k = ("a" if mid[0] < C.CUT else "b") + (("s" if mid[1] < C.CUT_V else "n") if wide else "")
                out.setdefault(k, Mesh()).b[part].add(p, n, uv, st, t[0], tri - first)
        return [("%s_%s" % (id, k), out[k], True) for k in sorted(out)]

    def save(self, public=interior.PUBLIC, models=True):
        sizes = {}
        out = os.path.join(public, "models", "interiors", self.slug)
        have = [z for z, m in self.zones.items() if m.tris()]
        if models:
            os.makedirs(TMP, exist_ok=True)
            os.makedirs(out, exist_ok=True)
            for z in have:
                glb(self.halves(z), os.path.join(TMP, z + ".glb"))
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
        # an index of our own for the lab page and the walk test
        interior.dump(dict(version=1, kit="data/interiors/kit.json", buildings=[self.index_entry()]), os.path.join(data, self.slug + "_index.json"))
        interior.dump(dict(about="Which parts of king_library.json follow a source and which are placed by guess.", floors=F.APPROXIMATE), os.path.join(data, self.slug + "_sources.json"))
        return sizes


def make():
    B = Library(F.ID, F.NAME, F.FRAME["x"], F.FRAME["z"], F.FRAME["yawDeg"], F.OUTLINE["1"], F.LEVELS, F.SLUG,
                hide=["interior_hint", "door_campus_", "door_city_", "door_cafe", "glass_entry_campus", "glass_entry_city", "glass_entry_cafe", "glass_entry_storefront"], kit=True)
    atrium.build(B)
    ground.build(B, None)
    for zone, f in (("west", furnish.west), ("atrium", furnish.middle), ("east", furnish.east)):
        B.zone(zone)
        B.on("1")
        f(B)
    for lv in "2345678":
        floors.build(B, lv)
    atrium.stairs(B)
    doors.outside(B)
    # parts of the exterior model that stand in the rooms: the sail's south wall runs down through floors 5 to 8, and the bars of the sloped skylight are drawn here too
    B.cuts += [[-37.3, -6.7, 19.0, -5.6, -6.4, 40.0], [4.3, -5.5, 23.6, 15.25, 2.95, 32.4]]
    return B


if __name__ == "__main__":
    t = time.time()
    models = "--data" not in sys.argv
    B = make()
    print("built in %.1f s:" % (time.time() - t), {z: m.tris() for z, m in B.zones.items()})
    furniture.save_own(F.SLUG, items.ITEMS, models=models)
    sizes = B.save(models=models)
    if "--publish" in sys.argv:
        interior.dump(B.index_entry(), os.path.join(F.HERE, "index_entry.json"))
    print("saved in %.1f s:" % (time.time() - t), {k: round(v / 1000) for k, v in sizes.items()}, "kB")
    print({k: len(v) for k, v in B.props.items()})
    print("lights", len(B.lights), "windows", len(B.windows), "walls", len(B.walls), "surfaces", len(B.surfaces))
