"""Scene reset, collections and .blend saving."""
import os

import bpy


def reset(unit_scale=1.0):
    """Empty scene: no objects, meshes, materials, images, lights, cameras or worlds left over.

    The script may be started with --factory-startup (tools/blender.mjs does) or from any file;
    either way the result is the same empty, metric scene.
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for block in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.textures,
                  bpy.data.lights, bpy.data.cameras, bpy.data.curves, bpy.data.node_groups, bpy.data.worlds):
        for item in list(block):
            block.remove(item)
    sc = bpy.context.scene
    for coll in list(sc.collection.children):
        sc.collection.children.unlink(coll)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = unit_scale
    sc.unit_settings.length_unit = "METERS"
    return sc


def collection(name, parent=None):
    """Get or create a collection linked under `parent` (default: the scene root)."""
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(coll)
    return coll


def link(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)
    return obj


def select_only(objs):
    if not isinstance(objs, (list, tuple)):
        objs = [objs]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0] if objs else None


def save_blend(path):
    """Save compressed, with relative paths and nothing packed into the file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0  # no .blend1
    try:
        bpy.ops.file.unpack_all(method="USE_ORIGINAL")
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, relative_remap=True, check_existing=False)
    packed = [im.name for im in bpy.data.images if im.packed_file is not None]
    if packed:
        raise RuntimeError("images are packed in the .blend: %s" % packed)
    return os.path.getsize(path)


def stats(objs):
    """(triangles, vertices) of evaluated meshes."""
    dg = bpy.context.evaluated_depsgraph_get()
    tris = verts = 0
    for o in objs:
        if o.type != "MESH":
            continue
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        verts += len(me.vertices)
        o.evaluated_get(dg).to_mesh_clear()
    return tris, verts
