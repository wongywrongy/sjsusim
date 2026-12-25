"""Shared Blender helpers for landmark scripts (Blender 5.3, headless). Owned by the Tower Hall track: use it, don't
edit it; put missing helpers in your own folder and say what you needed in your report.

Function names and arguments here are stable. New keyword arguments may appear at the end of a signature.

START HERE: blender/lib/tests/smoke.py is a complete small building made with every helper (textures, materials,
both LODs, doors as separate objects, .blend, GLBs, read-back checks, preview stills). Copy its structure.

    import os, sys
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))   # <repo>/blender
    from lib import footprint, geo, gltf, lidar, mats, paths, render, scene, texgen, uv

    scene.reset()
    b = footprint.building(25774628)             # OSM way -> ring, parts, anchor, grid angle, Frame, manifest entry
    lib = mats.Library()
    lib.add_set("stucco", texgen.save_set(texgen.stucco(1024), paths.landmark("my_name", "textures"), "stucco"))
    lib.glass("glass"); lib.flat("frame", "#e6e2d6")
    m = geo.Mesh("my_name", lod=0)               # author in the building's grid frame: u along the walls, v, z up
    m.wall(geo.WF((0, 0), (10, 0)), 0.0, 4.0, "stucco", [geo.Op(5.0, 1.2, 1.0, 2.4)], name="south")
    obj = m.to_object(b["frame"], lib.materials, scene.collection("model"), tex_scale=lib.tex_scale)
    scene.save_blend(paths.landmark("my_name", "my_name.blend"))
    gltf.export_glb(os.path.join(paths.MODELS_LANDMARKS, "my_name.glb"), m.objects)
    rep = gltf.inspect(...); gltf.check_bbox(rep, gltf.expected_game_bbox(m.objects)); gltf.check_uv(rep)

Run:  node tools/blender.mjs blender/landmarks/<name>/build.py [-- your args]        CPU slot (builds, previews)
      node tools/blender.mjs --gpu blender/landmarks/<name>/build.py -- <your args>   GPU lock (final looks only)
      (tools/blender.mjs removes every "--gpu" from the command line, so name your own switch differently.)

Modules
    paths      REPO, MODELS_LANDMARKS, landmark(name, ...), scratch(track, ...) = .tmp/<track>/..., script_args(),
               rel(); imports shared/coords.py (the only lat/lon conversion).
    scene      reset() empty metric scene; collection(); link(); select_only(); save_blend(path) compressed, nothing
               packed; stats(objs) -> (triangles, vertices).
    footprint  building(way_id) -> dict(ring, parts, anchor, theta, frame, ring_grid, manifest...); class Frame with
               game/blender/grid conversions; area, centroid, point_in_ring, dist_point_ring. No bpy.
    lidar      Raster("dsm_height" | "ground" | "dsm_class"): nearest(x, z), window(); sample_grid(frame, u0, u1, v0, v1,
               step) heights on a lattice in the building's grid frame. Meters above ground, 0.5 m cells. No bpy.
    geo        class Mesh: build one mesh per LOD from walls with openings, roofs, boxes, lofts...; makes UV0 and UV1
               itself. WF = wall frame, Op = opening. part()/door_leaf()/glass_pane() make separately named objects.
               openings_report(mesh, frame) lists every opening in game coordinates (for a dims.json).
    uv         the same two UV sets for any other Blender mesh: world_box(obj, tex_scale, angle), lightmap(obj,
               method="planar" | "smart"), ensure_layers(obj), uv_range(). Layer names: "UVMap", "Lightmap".
    texgen     numpy texture generators at real-world scale (stucco, brick, barrel_tile, concrete, tiles, wood, metal,
               gravel, plain) + noise and shape tools; save_set() writes PNGs next to your script. No bpy, no photos.
    mats       Library (materials + texture sizes): add_set(), flat(), glass(); or pbr(), from_set(). Opaque glass.
    gltf       export_glb(path, objs, compression="meshopt", image_format="WEBP"); inspect(path) reads the file back
               (triangles, draw calls, textures, both UV sets, lightmap overlap); check_bbox(), check_uv(), summary().
    gpu        enable_optix(): Cycles on the OptiX device "NVIDIA GeForce RTX 4090" only, and only under the GPU lock.
    render     sky(), ground(), camera(), orbit(), standard_views(), still(path, cam, mode="cpu" | "gpu"), stills(),
               sheet() contact sheet. cpu = 960x540, 24 samples, denoised: about 2 s a picture.

Frames and conventions
    * Blender world: +X east, +Y north, +Z up, meters, origin at the manifest anchor (footprint centroid) on the
      ground. gltf.export_glb() writes +Y up, so (X, Y, Z) lands at glTF (X, Z, -Y): the GLB contract. No node
      rotation: geo.Mesh.to_object() bakes the building's angle into the vertices.
    * Compass bearings (render, openings_report): degrees, 0 = north, 90 = east.
    * The ground is y = 0 at the anchor; real grade differs by a few decimeters, so run walls 0.5 m below 0.
    * Coplanar overlapping faces render black in Cycles and flicker in the game: offset layers by 1 cm or more
      (the compressed GLB quantizes positions to a few millimeters).
    * GLBs use EXT_meshopt_compression and EXT_texture_webp: three.js needs GLTFLoader.setMeshoptDecoder().
    * Budgets: full model under about 200k triangles and 6 MB, LOD 1 under about 15k triangles. Textures 1K.
    * Nothing here bakes lighting. UV1 "Lightmap" is left clean for a later occlusion and sky-visibility bake.
"""
