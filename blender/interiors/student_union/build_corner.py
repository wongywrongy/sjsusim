"""Builds the Student Union with Union Square and the junction at final quality, beside the ordinary files:
  python blender/interiors/student_union/build_corner.py [--data | --kit] [--scene | --light]
    --data: JSON only   --kit: JSON and the furniture with its baked shade, the rooms keep their light   --scene: what the light bake reads   --light: with the baked light (corner/light.py has the steps)
Writes public/data/interiors/student_union_corner.json and student_union_corner_kit.json, public/models/interiors/student_union_corner_kit.glb
and the folder student_union_corner/ (square.glb, link.glb, pictures). All other zones keep pointing at the ordinary files."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from interiors.kit import mesh, surfaces  # noqa: E402
from interiors.kit.interior import PUBLIC, TMP, Interior, dump, pack  # noqa: E402
from interiors.kit.furniture import ITEMS as SHARED  # noqa: E402
from interiors.student_union import atrium, ballroom, bookstore, corridors, doors, facts as F, furniture as own, lower, market, square  # noqa: E402
from interiors.student_union.build import old_front  # noqa: E402
from interiors.student_union.corner import items, junction, light, surf  # noqa: E402
from interiors.student_union.corner import square as corner  # noqa: E402

SLUG = "student_union_corner"
OURS = ("square", "link")


def make():
    B = Interior(F.ID, "Diaz Compean Student Union", F.ANCHOR[0], F.ANCHOR[1], F.YAW, doors.outline(),
                 [("lower", "Lower level", F.LOWER), ("ground", "Ground level", F.GROUND), ("upper", "Upper level", F.UPPER)], "student_union",
                 hide=["SU_InteriorShell", "SU_Door_South", "SU_Door_North", "SU_Door_East", "SU_Door_West", "SU_Door_Terrace"], kit=True)
    junction.build(B)
    atrium.build(B)
    corridors.build(B)
    bookstore.build(B)
    corner.square(B)
    square.west(B)
    market.build(B, spots=False)
    lower.build(B)
    ballroom.build(B)
    doors.outside(B)
    old_front(B)
    lower.closed(B)
    fine = surfaces.INDEX["terrazzo_fine"]                   # smaller chips than the shared floor has
    for z in OURS:
        for t in B.zones[z].b["solid"].t:
            if t[0, 3] == surfaces.INDEX["terrazzo"]:
                t.setflags(write=True)
                t[:, 3] = fine
    return B


def lists(B):
    """What the life on campus needs besides `spots`: who sells what where, and the places that are neither seat nor line."""
    stalls = []
    lines = dict(B.corner["hall"].lines + B.nook.lines)
    from interiors.student_union.corner.shops import SHOPS
    for id, L in B.stalls.items():
        u, v = L.p(L.w / 2, 0)
        stalls.append(dict(id=id, name=SHOPS[id]["name"] if id != "coffee" else market.NAME, room="stall." + id, p=[u, v, L.h], yawDeg=(L.yaw - 90) % 360, width=L.w, order=id, line=lines[id],
                           pickup=[s["id"] for s in B.spots if s["id"].startswith(id + ".pickup.")], staff=[s["id"] for s in B.spots if s["id"].startswith(id + ".staff.")]))
    tables = [dict(id=t["id"], kind=t["kind"], p=[t["u"], t["v"], h.h], yawDeg=t["yaw"] % 360, top=t["z"], room=h.room) for h in (B.corner["hall"], B.nook, B.junction) for t in h.tables]
    return dict(stalls=stalls, tables=tables, services=B.corner["hall"].services + B.nook.services + B.junction.services)


def write(B, models=True, baked=None):
    out = os.path.join(PUBLIC, "models", "interiors", SLUG)
    raw = os.path.join(TMP, SLUG)
    os.makedirs(out, exist_ok=True)
    os.makedirs(raw, exist_ok=True)
    sizes = {}
    if models:
        for z in OURS:
            f = os.path.join(raw, z + ".glb")
            mesh.glb([(z, B.zones[z], True)], f)
            b = B.zones[z].b["solid"]
            if baked:
                light.put_uv1(f, light.uv1(b, light.charts(b, light.SIDE[z], B.h), light.SIDE[z]))
        pack(raw, out, [z + ".glb" for z in OURS])
    d = B.data()
    d["kit"] = "data/interiors/%s_kit.json" % SLUG
    old = json.load(open(os.path.join(PUBLIC, "data", "interiors", "student_union.json"), encoding="utf-8"))
    was = {z["id"]: z for z in old["zones"]}
    for z in d["zones"]:
        if z["id"] in OURS:
            z["path"] = "models/interiors/%s/%s.glb" % (SLUG, z["id"])
            z["bytes"] = os.path.getsize(os.path.join(PUBLIC, z["path"]))
        else:
            z["bytes"] = was[z["id"]]["bytes"]
    d.update(lists(B))
    file = os.path.join(PUBLIC, "data", "interiors", SLUG + ".json")
    if not models and os.path.exists(file):                  # JSON only: the models keep the light they have
        baked = json.load(open(file, encoding="utf-8")).get("light")
    if baked:
        d["light"] = baked
    dump(d, os.path.join(PUBLIC, "data", "interiors", SLUG + ".json"))
    return sizes


def pieces():
    """Items of this building's kit: ({name: info}, {name or name_lod1: Mesh})."""
    data, meshes = {}, {}
    every = {**own.ITEMS, **items.ITEMS}
    twice = set(every) & set(SHARED)
    if twice:
        raise ValueError("the shared kit already has %s" % twice)
    for name, make_ in every.items():
        info = make_()
        for suffix, m in info.pop("mesh").items():
            meshes[name + suffix] = m
        data[name] = info
    return data, meshes


def write_kit(data, meshes, models=True):
    dump(dict(version=1, model="models/interiors/%s_kit.glb" % SLUG, pictures="models/interiors/%s" % SLUG, surfaces=surfaces.table(), items=data), os.path.join(PUBLIC, "data", "interiors", SLUG + "_kit.json"))
    if models:
        os.makedirs(TMP, exist_ok=True)
        mesh.glb([(n, m, False) for n, m in meshes.items()], os.path.join(TMP, SLUG + "_kit.glb"))
        pack(TMP, os.path.join(PUBLIC, "models", "interiors"), [SLUG + "_kit.glb"])


if __name__ == "__main__":
    t = time.time()
    B = make()
    B.on("ground")
    print("built in %.1f s:" % (time.time() - t), {z: B.zones[z].tris() for z in OURS}, "surfaces", len(surfaces.table()["names"]))
    data, meshes = pieces()
    if "--scene" in sys.argv:
        shared = {k: f() for k, f in SHARED.items() if k in B.props}
        light.scene(B, {**data, **shared}, {**meshes, **{k: v["mesh"][""] for k, v in shared.items()}}, OURS)
    else:
        kit = "--kit" in sys.argv
        full = "--data" not in sys.argv and not kit
        baked = None
        if "--light" in sys.argv:
            baked = light.write(B, OURS, SLUG)
        if baked or kit:
            light.shade_kit({k: v for k, v in meshes.items() if k.split("_lod")[0] in items.ITEMS})
        write(B, full, baked)
        write_kit(data, meshes, full or kit)
    print("done in %.1f s" % (time.time() - t))
_ = surf
