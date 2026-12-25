"""GLB export in the game frame, and read-back checks.

Author in Blender with +X east, +Y north, +Z up. export_glb() writes glTF with +Y up, so a Blender point
(X, Y, Z) lands at glTF (X, Z, -Y): +X east, +Y up, -Z north. That is the project's GLB contract.
tests/axis_test.py proves the mapping with an asymmetric object; run it after a Blender upgrade.

Option names are read from the operator at run time (Blender 5.3 renamed and added several), so an
unknown option fails loudly instead of being ignored.
"""
import json
import os
import subprocess

import bpy

from . import paths, scene as scn

INSPECT = os.path.join(paths.LIB, "inspect_glb.mjs")


def _operator_props():
    return {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}


def export_glb(path, objs, compression="meshopt", image_format="WEBP", image_quality=85, tangents=False, extra=None):
    """Export `objs` (mesh objects) to a binary glTF.

    compression: "meshopt" (EXT_meshopt_compression), "draco" (KHR_draco_mesh_compression) or None.
    image_format: "WEBP", "JPEG", "AUTO" (PNG/JPEG as authored) or "NONE".
    Modifiers are applied, only the given objects are written, no cameras, lights or animation.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scn.select_only(list(objs))
    opts = dict(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_tangents=tangents,
        export_materials="EXPORT",
        export_image_format=image_format,
        export_image_quality=image_quality,
        export_jpeg_quality=image_quality,
        export_vertex_color="NONE",
        export_all_vertex_colors=False,
        export_active_vertex_color_when_no_material=False,
        export_attributes=False,
        export_cameras=False,
        export_lights=False,
        export_extras=False,
        export_animations=False,
        export_skins=False,
        export_morph=False,
        export_gpu_instances=False,
        export_shared_accessors=False,
        check_existing=False,
    )
    if compression == "draco":
        opts.update(export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                    export_draco_position_quantization=14, export_draco_normal_quantization=10,
                    export_draco_texcoord_quantization=12)
    elif compression == "meshopt":
        opts.update(export_meshopt_compression_enable=True, export_meshopt_extension="EXT_meshopt_compression")
    elif compression is not None:
        raise ValueError("compression must be 'meshopt', 'draco' or None")
    if extra:
        opts.update(extra)
    known = _operator_props()
    unknown = sorted(k for k in opts if k not in known)
    if unknown:
        raise RuntimeError("export_scene.gltf has no option(s) %s in Blender %s; read the operator's properties and fix lib/gltf.py"
                           % (unknown, bpy.app.version_string))
    res = bpy.ops.export_scene.gltf(**opts)
    if "FINISHED" not in res:
        raise RuntimeError("glTF export failed: %s" % (res,))
    size = os.path.getsize(path)
    print("[gltf] wrote %s  %.2f MB  compression=%s images=%s" % (paths.rel(path), size / 1048576, compression, image_format))
    return size


def inspect(path):
    """Read the GLB back with gltf-transform (node) and return the report dict of lib/inspect_glb.mjs."""
    r = subprocess.run(["node", INSPECT, path], capture_output=True, text=True, cwd=paths.REPO, encoding="utf-8")
    line = (r.stdout or "").strip().splitlines()[-1] if (r.stdout or "").strip() else ""
    try:
        rep = json.loads(line)
    except ValueError:
        raise RuntimeError("inspect_glb failed for %s:\n%s\n%s" % (path, r.stdout, r.stderr))
    if r.returncode != 0:
        raise RuntimeError("inspect_glb could not decode %s: %s" % (path, rep.get("error")))
    return rep


def expected_game_bbox(objs):
    """Bounding box the GLB must have, computed in Blender and mapped (X, Y, Z) -> (X, Z, -Y)."""
    dg = bpy.context.evaluated_depsgraph_get()
    lo = [1e30] * 3
    hi = [-1e30] * 3
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = o.matrix_world
        for v in me.vertices:
            p = mw @ v.co
            g = (p.x, p.z, -p.y)
            for k in range(3):
                lo[k] = min(lo[k], g[k])
                hi[k] = max(hi[k], g[k])
        ev.to_mesh_clear()
    return lo, hi


def check_bbox(report, expected, tol=0.02):
    """Compare the read-back bbox with expected_game_bbox(); returns the largest difference in meters."""
    lo, hi = expected
    worst = 0.0
    for k in range(3):
        worst = max(worst, abs(report["bbox"]["min"][k] - lo[k]), abs(report["bbox"]["max"][k] - hi[k]))
    if worst > tol:
        raise RuntimeError("GLB bbox differs from the Blender scene by %.3f m: glb %s..%s, expected %s..%s"
                           % (worst, report["bbox"]["min"], report["bbox"]["max"], [round(x, 3) for x in lo], [round(x, 3) for x in hi]))
    return worst


def summary(report):
    """One-paragraph text summary of an inspect() report."""
    lines = ["%s  %.2f MB  %d triangles  %d vertices  %d draw calls (primitives)  %d materials  %d textures (%.2f MB file, %.1f MB GPU RGBA8+mips)"
             % (report["file"], report["bytes"] / 1048576, report["triangles"], report["vertices"], report["primitives"],
                len(report["materials"]), len(report["textures"]), report["textureBytes"] / 1048576, report["textureMemoryMB"]),
             "  bbox min %s max %s size %s" % (report["bbox"]["min"], report["bbox"]["max"], report["bbox"]["size"]),
             "  extensions %s  attributes %s" % (report["extensionsUsed"], report["attributes"])]
    if report.get("uv0"):
        lines.append("  uv0 %s..%s" % (report["uv0"]["min"], report["uv0"]["max"]))
    if report.get("uv1"):
        u = report["uv1"]
        lines.append("  uv1 %s..%s  lightmap use %.0f%%  overlap %.3f%% of used texels (at %d px)"
                     % (u["min"], u["max"], u["coverage"] * 100, u["overlap"] * 100, u["raster"]))
    for m in report["materials"]:
        lines.append("  material %-22s %7d tris %8.1f m2  %s m/repeat  factor=%s rough=%s metal=%s  base=%s normal=%s orm=%s%s"
                     % (m["name"], m["triangles"], m.get("areaM2", 0.0), m.get("metersPerRepeat"), m["baseColorFactor"][:3],
                        m["roughness"], m["metallic"], m["baseColorTexture"], m["normalTexture"], m["ormTexture"],
                        "  DOUBLE-SIDED" if m["doubleSided"] else ""))
    for t in report["textures"]:
        lines.append("  texture  %-28s %s %s %d KB" % (t["name"], t["mime"], t["size"], t["bytes"] // 1024))
    return "\n".join(lines)


def check_uv(report, max_overlap=0.002):
    """Both UV sets survived the export: UV0 is there, UV1 lies inside 0..1 and (almost) no lightmap texel is used
    by two triangles. Returns the overlap share."""
    if not report.get("uv0") or not report.get("uv1"):
        raise RuntimeError("%s: expected TEXCOORD_0 and TEXCOORD_1, found attributes %s" % (report["file"], report["attributes"]))
    u = report["uv1"]
    if min(u["min"]) < -1e-4 or max(u["max"]) > 1.0001:
        raise RuntimeError("%s: lightmap UVs leave the unit square: %s..%s" % (report["file"], u["min"], u["max"]))
    if u["overlap"] > max_overlap:
        raise RuntimeError("%s: %.2f%% of the used lightmap texels are covered twice" % (report["file"], u["overlap"] * 100))
    return u["overlap"]
