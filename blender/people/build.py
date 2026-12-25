"""Builds the people: MakeHuman bodies (CC0) dressed in MakeHuman clothes (CC0) plus a few pieces made here.

    export BLENDER_USER_RESOURCES=<repo>/.tmp/people/blender_user BLENDER_USER_EXTENSIONS=$BLENDER_USER_RESOURCES/extensions
    node tools/blender.mjs --here blender/people/build.py -- alex maya [--preview]
    node tools/people/pack.mjs                             raw/<id> -> public/models/people/<id>.glb

Needs the MPFB add-on and its CC0 asset packs in the scratch folder named above (credits/people.md says where from). The
add-on is only a tool: nothing of its code ends up in the game. Writes .tmp/people/raw/<id>.{json,bin} and two pictures.
"""
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, ".tmp", "people", "raw")
sys.path.insert(0, HERE)
import extras  # noqa: E402
from looks import LOOKS  # noqa: E402

import addon_utils  # noqa: E402

addon_utils.enable("bl_ext.user_default.mpfb", default_set=True, persistent=False)
from bl_ext.user_default.mpfb.services.humanservice import HumanService  # noqa: E402
from bl_ext.user_default.mpfb.services.locationservice import LocationService  # noqa: E402
from bl_ext.user_default.mpfb.services.targetservice import TargetService  # noqa: E402

DATA = LocationService.get_user_data()
SKIN, TOP, BOTTOM, SHOES, HAIR, PLAIN, EYES, UNDER = range(8)
ATLAS = 2048


def asset(kind, name, end=".mhclo"):
    d = os.path.join(DATA, kind, name)
    return os.path.join(d, next(f for f in sorted(os.listdir(d)) if f.endswith(end)))


# ---------- pictures ----------

_pictures = {}


def picture(path):
    """RGBA as stored (sRGB values), first row at the bottom, float32."""
    if path not in _pictures:
        img = bpy.data.images.load(path)
        img.colorspace_settings.name = "Non-Color"
        w, h = img.size
        a = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(a)
        _pictures[path] = a.reshape(h, w, 4)
        bpy.data.images.remove(img)
    return _pictures[path]


def node_picture(obj, *names):
    for m in obj.data.materials:
        if not m or not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image and any(k in n.name.lower() for k in names):
                p = bpy.path.abspath(n.image.filepath)
                if os.path.exists(p):
                    return p
    return None


def plain(path, where):
    """The MakeHuman shirts have an emblem and orange piping. Every pixel that is not the shirt's blue gets the cloth
    around it instead, with the weave of a plain spot."""
    pic = picture(path).copy()
    r, g, b = pic[..., 0], pic[..., 1], pic[..., 2]
    cloth = (b > r * 1.6) & (b > g * 1.15) & (b > 0.25)
    H, W = cloth.shape
    x, y = (np.arange(W) + 0.5)[None] / W, 1 - (np.arange(H) + 0.5)[:, None] / H
    shirt = np.zeros((H, W), bool)
    for x0, y0, x1, y1 in where:
        shirt |= (x > x0) & (x < x1) & (y > y0) & (y < y1)
    k = 40

    def blur(a):
        for axis in (0, 1):
            c = np.cumsum(np.concatenate([np.take(a, range(-k, 0), axis), a, np.take(a, range(k), axis)], axis), axis, dtype=np.float64)
            a = np.take(c, range(2 * k, 2 * k + a.shape[axis]), axis) - np.take(c, range(0, a.shape[axis]), axis)
        return a

    grow = ~cloth
    for _ in range(3):
        grow = grow | np.roll(grow, 1, 0) | np.roll(grow, -1, 0) | np.roll(grow, 1, 1) | np.roll(grow, -1, 1)
    good = (~grow).astype(np.float32)
    n = blur(good)
    for c in range(3):
        soft = blur(pic[..., c] * good) / np.maximum(n, 1e-3)
        fine = pic[..., c] - soft
        weave = np.roll(np.where(grow, 0, fine), (H // 11, W // 17), (0, 1))
        pic[..., c] = np.where(grow & shirt & (n > 1), soft + weave, pic[..., c])
    _pictures[path] = pic


_her = [(0, 0, 1, 0.41), (0.745, 0.565, 1, 0.87)]
EMBLEM = {"female_casualsuit01": _her, "female_casualsuit02": _her, "female_sportsuit01": _her, "male_casualsuit02": [(0, 0, 1, 0.41), (0.785, 0, 1, 0.94)], "male_casualsuit04": [(0, 0, 1, 0.41)]}


def crop(pic, u0, v0, u1, v1, w, h):
    """The rectangle of a picture in w x h pixels, averaged, wrapping round where it goes past the edge."""
    H, W = pic.shape[:2]
    n = max(1, min(6, int(math.ceil(max((u1 - u0) * W / w, (v1 - v0) * H / h)))))
    x = (u0 + (np.arange(w * n) + 0.5) / (w * n) * (u1 - u0)) * W - 0.5
    y = (v0 + (np.arange(h * n) + 0.5) / (h * n) * (v1 - v0)) * H - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[None, :, None], (y - y0)[:, None, None]
    at = lambda yy, xx: pic[np.ix_(yy % H, xx % W)]
    a = (at(y0, x0) * (1 - fx) + at(y0, x0 + 1) * fx) * (1 - fy) + (at(y0 + 1, x0) * (1 - fx) + at(y0 + 1, x0 + 1) * fx) * fy
    return a.reshape(h, n, w, n, 4).mean(axis=(1, 3))


lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055)


# ---------- meshes as arrays ----------


class Piece:
    """One garment, the skin or the hair: triangles with their own vertices, ready to be merged."""

    def __init__(self, name, part, v, tri, uv, bones, weights, color=None, normal=None, ao=None, tint=False, density=1.0, flat=None):
        self.name, self.part = name, part
        self.v, self.tri, self.uv = v, tri, uv  # (n,3) (m,3) (m,3,2)
        self.bones, self.weights = bones, weights  # (n,4) (n,4)
        self.color, self.normal, self.ao = color, normal, ao  # file paths
        self.tint, self.density, self.flat = tint, density, flat
        self.normals = None

    def keep(self, faces):
        used, inv = np.unique(self.tri[faces], return_inverse=True)
        p = Piece(self.name, self.part, self.v[used], inv.reshape(-1, 3), self.uv[faces], self.bones[used], self.weights[used], self.color, self.normal, self.ao, self.tint, self.density, self.flat)
        p.normals = self.normals[used] if self.normals is not None else None
        return p


def four(rows, count):
    """Per vertex [(bone, weight)...] to the four strongest, adding up to one."""
    b = np.zeros((count, 4), np.int32)
    w = np.zeros((count, 4), np.float32)
    for i, r in enumerate(rows):
        r = sorted(r, key=lambda x: -x[1])[:4]
        t = sum(x[1] for x in r) or 1.0
        for k, (bone, weight) in enumerate(r):
            b[i, k], w[i, k] = bone, weight / t
        if not r:
            w[i, 0] = 1.0
    return b, w


def piece(obj, part, bones, **more):
    """The object as it stands, with its masks applied but not its skeleton."""
    for m in obj.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    M = np.array(obj.matrix_world)
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    n = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("normal", n)
    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tri)
    loops = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", loops)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    names = {g.index: bones[g.name] for g in obj.vertex_groups if g.name in bones}
    rows = [[(names[g.group], g.weight) for g in x.groups if g.group in names and g.weight > 1e-4] for x in me.vertices]
    b, w = four(rows, len(rows))
    p = Piece(obj.name, part, v.astype(np.float32), tri.reshape(-1, 3), uv.reshape(-1, 2)[loops].reshape(-1, 3, 2), b, w, **more)
    p.normals = n.reshape(-1, 3) @ np.linalg.inv(M[:3, :3])
    ev.to_mesh_clear()
    return p


def components(tri, count):
    """Which connected piece each triangle belongs to."""
    root = np.arange(count)
    while True:
        low = root[tri].min(axis=1)
        new = root.copy()
        np.minimum.at(new, tri.ravel(), np.repeat(low, 3))
        new = new[new]
        if (new == root).all():
            return root[tri[:, 0]]
        root = new


# ---------- hidden faces ----------


def seen(pieces):
    """Drop what cannot be seen from outside: the mouth, the body under clothes, the inside of shoes. Two rings stay."""
    v = np.concatenate([p.v for p in pieces])
    off = np.cumsum([0] + [len(p.v) for p in pieces])
    tri = np.concatenate([p.tri + o for p, o in zip(pieces, off)])
    solid = np.concatenate([np.full(len(p.tri), p.part != HAIR) for p in pieces])
    tree = BVHTree.FromPolygons(v.tolist(), tri[solid].tolist())
    rng = np.random.default_rng(1)
    dirs = rng.normal(size=(40, 3))
    dirs /= np.linalg.norm(dirs, axis=1)[:, None]
    out = []
    for p in pieces:
        if p.part in (HAIR, EYES):
            out.append(p)
            continue
        a, b, c = (p.v[p.tri[:, k]] for k in range(3))
        n = np.cross(b - a, c - a)
        n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
        mid = (a + b + c) / 3
        ok = np.zeros(len(p.tri), bool)
        for i in range(len(p.tri)):
            m = Vector(mid[i] + n[i] * 1e-3)
            for d in dirs:
                k = float(d @ n[i])
                if k < 0:
                    d = -d
                if tree.ray_cast(m, Vector(d), 0.6)[0] is None:
                    ok[i] = True
                    break
        for _ in range(2):
            near = np.zeros(len(p.v), bool)
            near[p.tri[ok]] = True
            ok = near[p.tri].any(axis=1)
        out.append(p.keep(ok))
        print(f"  {p.name}: {len(p.tri)} -> {ok.sum()} triangles", flush=True)
    return out


# ---------- atlas ----------


def islands(p):
    """Rectangles of the texture that are in use: [(faces, u0, v0, u1, v1)], overlapping ones joined."""
    key = np.round(p.uv.reshape(-1, 2) * 8192).astype(np.int64)
    _, idx = np.unique(key[:, 0] * 1_000_003 + key[:, 1], return_inverse=True)
    comp = components(idx.reshape(-1, 3), idx.max() + 1)
    boxes = []
    for c in np.unique(comp):
        f = np.flatnonzero(comp == c)
        q = p.uv[f].reshape(-1, 2)
        boxes.append([f, *q.min(axis=0), *q.max(axis=0)])
    merged = True
    while merged:
        merged = False
        out = []
        for b in sorted(boxes, key=lambda b: -(b[3] - b[1]) * (b[4] - b[2])):
            for o in out:
                w = min(b[3], o[3]) - max(b[1], o[1])
                h = min(b[4], o[4]) - max(b[2], o[2])
                if w > 0 and h > 0 and w * h > 0.35 * (b[3] - b[1]) * (b[4] - b[2]):
                    o[0] = np.concatenate([o[0], b[0]])
                    o[1:] = [min(o[1], b[1]), min(o[2], b[2]), max(o[3], b[3]), max(o[4], b[4])]
                    merged = True
                    break
            else:
                out.append(b)
        boxes = out
    return boxes


def pack(sizes, side):
    """Skyline packing. Returns positions, or None if it does not fit."""
    order = sorted(range(len(sizes)), key=lambda i: (-sizes[i][1], -sizes[i][0]))
    sky = np.zeros(side, int)
    at = [None] * len(sizes)
    for i in order:
        w, h = sizes[i]
        if w > side:
            return None
        best = None
        for x in range(0, side - w + 1, 4):
            y = int(sky[x:x + w].max())
            if y + h <= side and (best is None or y < best[1]):
                best = (x, y)
        if best is None:
            return None
        at[i] = best
        sky[best[0]:best[0] + w] = best[1] + h
    return at


def atlas(pieces):
    """One picture for everything somebody wears, sizes shared out by how large and how important a piece is."""
    jobs = []
    for p in pieces:
        for f, u0, v0, u1, v1 in islands(p):
            q = p.uv[f]
            e, g = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
            ta = np.abs(e[:, 0] * g[:, 1] - e[:, 1] * g[:, 0]).sum() / 2
            t = p.v[p.tri[f]]
            wa = (np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2).sum()
            per = math.sqrt(max(wa, 1e-9) / max(ta, 1e-9))  # meters per unit of the texture
            d = p.density
            if p.part == SKIN:
                head = (p.bones[p.tri[f], 0] == HEAD_BONE).mean()
                d *= 1.0 + 1.9 * (head > 0.4)
            jobs.append((p, f, (u0, v0, u1, v1), (u1 - u0) * per * d, (v1 - v0) * per * d))
    lo, hi = 50.0, 4000.0
    best = None
    for _ in range(18):
        k = math.sqrt(lo * hi)
        sizes = [(max(6, math.ceil(j[3] * k)) + 6, max(6, math.ceil(j[4] * k)) + 6) for j in jobs]
        at = pack(sizes, ATLAS)
        if at:
            best, lo = (k, sizes, at), k
        else:
            hi = k
    k, sizes, at = best
    color = np.zeros((ATLAS, ATLAS, 4), np.float32)
    color[..., :3] = 0.35
    normal = np.zeros((ATLAS, ATLAS, 4), np.float32)
    normal[:] = (0.5, 0.5, 1.0, 1.0)
    for (p, f, (u0, v0, u1, v1), _, _), (w, h), (x, y) in zip(jobs, sizes, at):
        iw, ih = w - 6, h - 6
        # three pixels of the real surroundings all round, so nothing foreign bleeds in
        px, py = (u1 - u0) / iw * 3, (v1 - v0) / ih * 3
        box = (u0 - px, v0 - py, u1 + px, v1 + py, w, h)
        a = crop(picture(p.color), *box) if p.color else np.ones((h, w, 4), np.float32) * np.array([*p.flat, 1.0], np.float32)
        if p.ao:
            a[..., :3] *= 0.45 + 0.55 * crop(picture(p.ao), *box)[..., :3]
        if p.tint:
            g = lin(a[..., :3]) @ np.array([0.2126, 0.7152, 0.0722], np.float32)
            m = a[..., 3] > 0.5
            mean = getattr(p, "mean", None) or 0.3
            a[..., :3] = srgb(np.clip(g / mean * 0.62, 0, 1))[..., None]
        if p.part != HAIR:
            a[..., 3] = 1.0
        color[y:y + h, x:x + w] = a
        if p.normal:
            normal[y:y + h, x:x + w] = crop(picture(p.normal), *box)
        s = np.array([(u1 - u0), (v1 - v0)], np.float32)
        s[s == 0] = 1
        p.uv[f] = ((p.uv[f] - [u0, v0]) / s * [iw, ih] + [x + 3, y + 3]) / ATLAS
    # Under hair cards the colour goes on past the strands, so mipmaps do not get dark edges.
    print(f"  atlas: {len(jobs)} islands, {k:.0f} px per meter for cloth, {1.0 * k * 2.9:.0f} for faces", flush=True)
    return color, normal


def tint_mean(p):
    """Average brightness (linear) of the part of the picture that is really used."""
    pic = picture(p.color)
    q = p.uv.mean(axis=1) % 1.0
    H, W = pic.shape[:2]
    s = pic[(q[:, 1] * H).astype(int) % H, (q[:, 0] * W).astype(int) % W]
    s = s[s[:, 3] > 0.5] if (s[:, 3] > 0.5).any() else s
    return max(0.02, float((lin(s[:, :3]) @ np.array([0.2126, 0.7152, 0.0722])).mean()))


# ---------- a person ----------

HEAD_BONE = 0
MOUTH = lambda u, v: ((u > 0.77) & (u < 0.965) & (v < 0.135)) | ((u < 0.125) & (v > 0.6) & (v < 0.73))


def save_png(a, path):
    h, w = a.shape[:2]
    img = bpy.data.images.new("out", w, h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(np.clip(a, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def stature(o):
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    ev.to_mesh_clear()
    return float(np.ptp(v.reshape(-1, 3)[:, 2]))


def person(name, s):
    global HEAD_BONE
    t0 = time.time()
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=False)
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True, persistent=False)
    m = TargetService.get_default_macro_info_dict()
    for k in ("gender", "age", "muscle", "weight", "proportions"):
        m[k] = float(s[k])
    m["height"] = 0.5
    m["race"] = dict(s["race"])
    if s["gender"] < 0.5:
        m["cupsize"], m["firmness"] = s.get("cupsize", 0.45), 0.6
    # The height slider means something else for every sex, age and origin: turn it until the person is as tall as asked.
    lo, hi = 0.0, 1.0
    for _ in range(7):
        body = HumanService.create_human(macro_detail_dict=m, feet_on_ground=True)
        tall = stature(body)
        if abs(tall - s["tall"]) < 0.008:
            break
        lo, hi = (m["height"], hi) if tall < s["tall"] else (lo, m["height"])
        m["height"] = (lo + hi) / 2
        bpy.data.objects.remove(body)
    else:
        body = HumanService.create_human(macro_detail_dict=m, feet_on_ground=True)
    print(f"  {name}: {stature(body):.3f} m", flush=True)
    rig = HumanService.add_builtin_rig(body, "game_engine")
    skin = asset("skins", s["skin"], ".mhmat")
    HumanService.set_character_skin(skin, body, skin_type="GAMEENGINE")

    joints = [b for b in rig.data.bones]
    bones = {b.name: i for i, b in enumerate(joints)}
    HEAD_BONE = bones["head"]
    worn = []
    for c in s["clothes"]:
        o = HumanService.add_mhclo_asset(asset("clothes", c), body, asset_type="Clothes", subdiv_levels=0, material_type="GAMEENGINE")
        worn.append((c, o, asset("clothes", c)))
    hair = [HumanService.add_mhclo_asset(asset("hair", h), body, asset_type="Hair", subdiv_levels=0, material_type="GAMEENGINE") for h in ([s["hair"]] if s.get("hair") else [])]
    eyes = HumanService.add_mhclo_asset(asset("eyes", "low-poly"), body, asset_type="Eyes", subdiv_levels=0, material_type="GAMEENGINE")
    brows = HumanService.add_mhclo_asset(asset("eyebrows", s["brows"]), body, asset_type="Eyebrows", subdiv_levels=0, material_type="GAMEENGINE")
    lashes = HumanService.add_mhclo_asset(asset("eyelashes", s.get("lashes", "eyelashes01")), body, asset_type="Eyelashes", subdiv_levels=0, material_type="GAMEENGINE")

    diffuse = ("diffuse",)
    p = piece(body, SKIN, bones, color=node_picture(body, *diffuse))
    # The inside of the mouth has its own two corners of the skin picture. Lips stay closed here.
    at = p.uv.mean(axis=1)
    pieces = [p.keep(np.flatnonzero(~MOUTH(at[:, 0], at[:, 1])))]
    hips = rig.data.bones["pelvis"].head_local.z
    for c, o, path in worn:
        d = os.path.dirname(path)
        ao = next((os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith("_ao.png")), None)
        if c in EMBLEM:
            plain(node_picture(o, *diffuse), EMBLEM[c])
        whole = piece(o, PLAIN, bones, color=node_picture(o, *diffuse), normal=node_picture(o, "normal"), ao=ao)
        if c.startswith(("shoes", "toigo_ankle", "toigo_mj", "toigo_ballet")):
            whole.part = SHOES
            pieces.append(whole)
            continue
        # A "suit" is several garments in one mesh: what hangs above the hips is a top, the rest a bottom.
        comp = components(whole.tri, len(whole.v))
        z = whole.v[whole.tri].mean(axis=1)[:, 2]
        label = np.zeros(len(comp), int)
        for k in np.unique(comp):
            f = comp == k
            label[f] = TOP if z[f].mean() > hips + 0.05 else BOTTOM
        for part in (TOP, BOTTOM):
            if (label == part).any():
                p = whole.keep(np.flatnonzero(label == part))
                p.part, p.tint, p.name = part, part == TOP, f"{c}:{'top' if part == TOP else 'bottom'}"
                pieces.append(p)
    for h in hair:
        p = piece(h, HAIR, bones, color=node_picture(h, *diffuse), tint=True, density=1.2)
        pieces.append(p)
    for o in (brows, lashes):
        p = piece(o, HAIR, bones, color=node_picture(o, *diffuse), density=2.6)
        pieces.append(p)
    p = piece(eyes, EYES, bones, color=os.path.join(DATA, "eyes", "materials", f"{s['eyes']}_eye.png"), density=3.5)
    pieces.append(p)
    pieces = extras.dress(name, s, pieces, rig, bones, Piece, dict(SKIN=SKIN, TOP=TOP, BOTTOM=BOTTOM, SHOES=SHOES, HAIR=HAIR, PLAIN=PLAIN, UNDER=UNDER))
    pieces = seen(pieces)
    for p in pieces:
        if p.tint and p.color:
            p.mean = tint_mean(p)
        elif p.tint:
            p.mean = float(lin(np.array(p.flat)).mean())
    color, normal = atlas(pieces)
    os.makedirs(OUT, exist_ok=True)
    save_png(color, os.path.join(OUT, f"{name}_color.png"))
    save_png(normal, os.path.join(OUT, f"{name}_normal.png"))

    # One vertex per place on the body and place in the picture. Blender's axes become the game's: x, z, -y.
    V, N, U, B, W, P, T = [], [], [], [], [], [], []
    base = 0
    turn = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], axis=1)
    for p in pieces:
        flat = np.concatenate([p.tri.reshape(-1, 1).astype(np.float64), np.round(p.uv.reshape(-1, 2).astype(np.float64) * 16384)], axis=1)
        _, first, inv = np.unique(flat, axis=0, return_index=True, return_inverse=True)
        i = p.tri.reshape(-1)[first]
        n = p.normals[i]
        n = n / (np.linalg.norm(n, axis=1)[:, None] + 1e-9)
        V.append(turn(p.v[i])), N.append(turn(n))
        uv = p.uv.reshape(-1, 2)[first]
        U.append(np.stack([uv[:, 0], 1 - uv[:, 1]], axis=1))
        B.append(p.bones[i]), W.append(p.weights[i]), P.append(np.full(len(i), p.part))
        T.append(inv.reshape(-1, 3) + base)
        base += len(i)
    arrays = dict(position=np.concatenate(V).astype("<f4"), normal=np.concatenate(N).astype("<f4"), uv=np.concatenate(U).astype("<f4"), bones=np.concatenate(B).astype("<u1"), weights=np.concatenate(W).astype("<f4"), part=np.concatenate(P).astype("<u1"), index=np.concatenate(T).astype("<u4"))
    info, blob = {}, b""
    for k, a in arrays.items():
        info[k] = dict(type=a.dtype.str[1:], width=a.shape[1] if a.ndim > 1 else 1, count=len(a), at=len(blob))
        blob += a.tobytes() + b"\0" * (-a.nbytes % 4)
    j3 = lambda v: [round(v.x, 5), round(v.z, 5), round(-v.y, 5)]
    info = dict(id=name, arrays=info, joints=[dict(name=b.name, parent=bones[b.parent.name] if b.parent else -1, head=j3(b.head_local), tail=j3(b.tail_local)) for b in joints], pieces=[dict(name=p.name, part=p.part, triangles=len(p.tri)) for p in pieces])
    open(os.path.join(OUT, f"{name}.bin"), "wb").write(blob)
    json.dump(info, open(os.path.join(OUT, f"{name}.json"), "w", encoding="utf-8"), indent=1)
    print(f"BUILT {name}: {base} vertices, {sum(len(p.tri) for p in pieces)} triangles, {arrays['position'][:, 1].max():.3f} m tall, {time.time() - t0:.1f} s", flush=True)
    return arrays, name


def preview(arrays, name):
    """A quick look on the processor: whole body from the front and the back, and the face."""
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=False)
    sc = bpy.context.scene
    me = bpy.data.meshes.new(name)
    v = arrays["position"]
    me.from_pydata(np.stack([v[:, 0], -v[:, 2], v[:, 1]], axis=1).tolist(), [], arrays["index"].tolist())
    uv = me.uv_layers.new(name="UV")
    u = arrays["uv"][arrays["index"].ravel()]
    uv.data.foreach_set("uv", np.stack([u[:, 0], 1 - u[:, 1]], axis=1).ravel())
    n = arrays["normal"]
    me.shade_smooth()
    me.normals_split_custom_set_from_vertices(np.stack([n[:, 0], -n[:, 2], n[:, 1]], axis=1).tolist())
    mats = []
    for part in range(8):
        mat = bpy.data.materials.new(str(part))
        mat.use_nodes = True
        nt = mat.node_tree
        bs = nt.nodes["Principled BSDF"]
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(os.path.join(OUT, f"{name}_color.png"), check_existing=True)
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        mul.inputs["Factor"].default_value = 1
        tint = {TOP: (0.10, 0.16, 0.30, 1), HAIR: (0.05, 0.03, 0.02, 1)}.get(part, (1, 1, 1, 1))
        mul.inputs[7].default_value = tint
        nt.links.new(tx.outputs["Color"], mul.inputs[6])
        nt.links.new(mul.outputs[2], bs.inputs["Base Color"])
        if part == HAIR:
            nt.links.new(tx.outputs["Alpha"], bs.inputs["Alpha"])
        bs.inputs["Roughness"].default_value = {SKIN: 0.5, EYES: 0.1, HAIR: 0.45}.get(part, 0.85)
        me.materials.append(mat)
    me.polygons.foreach_set("material_index", arrays["part"][arrays["index"][:, 0]].astype(np.int32))
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.65, 0.8, 1)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 3.0, 0.05, (math.radians(50), 0, math.radians(35))
    sc.collection.objects.link(sun)
    sc.render.engine = "CYCLES"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", 24, True
    sc.view_settings.view_transform = "AgX"
    tall = float(v[:, 1].max())
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    views = {"front": ((0.5, -3.4, 1.1), (0, 0, tall * 0.5), 58, (720, 900)), "back": ((-1.3, 3.1, 1.3), (0, 0, tall * 0.5), 58, (720, 900)), "face": ((0.32, -1.1, tall - 0.08), (0, 0, tall - 0.14), 75, (800, 800))}
    for k, (at, to, lens, size) in views.items():
        cam.location = at
        cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sc.render.resolution_x, sc.render.resolution_y = size
        sc.render.filepath = os.path.join(ROOT, ".tmp", "people", f"person-{name}-{k}.png")
        bpy.ops.render.render(write_still=True)


args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
who = [a for a in args if not a.startswith("--")] or list(LOOKS)
for one in who:
    _pictures.clear()
    got = person(one, LOOKS[one])
    if "--preview" in args:
        preview(*got)
print("DONE")
