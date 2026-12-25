"""Puts the parts together: one mesh for the building, plus every door leaf as its own object."""
import ends
import north
import pavilion
import roofs
import shell
import south
import stairs
from kit import Part


def build(lod, frame, materials, collection):
    """Returns (objects, {component: triangles})."""
    body = Part("clark_hall" if lod == 0 else "clark_hall_lod1", lod)
    shell.build(body)
    roofs.build(body)
    south.build(body)
    pavilion.build(body)
    stairs.build(body)
    ends.build(body)
    north.build(body)
    tris = dict(body.tris)
    leaves = pavilion.doors()
    objs = []
    if lod:                                         # the far model carries its doors in the one mesh
        for p, _ in leaves:
            merge(body, p)
    objs.append(body.to_object(frame, materials, collection))
    print("[model] lod%d %d triangles, lightmap %s" % (lod, body.tri_count(), body.lightmap))
    if not lod:
        for p, hinge in leaves:
            objs.append(p.to_object(frame, materials, collection, origin=hinge))
            tris["doors"] = tris.get("doors", 0) + p.tri_count()
    else:
        tris = dict(body.tris)
    return objs, tris


def merge(dst, src):
    """Only the large faces of a door leaf, for the far model."""
    from kit import dot, newell
    dst.comp = "doors"
    for f, uv, col in zip(src.faces, src.fuv, src.fcol):
        pts = [src.verts[i] for i in f]
        n = newell(pts)
        if dot(n, n) > 1.2:
            m = dst.slot("trim")
            idx = tuple(dst.vert(p) for p in pts)
            dst.faces.append(idx)
            dst.fmat.append(m)
            dst.fsmooth.append(False)
            dst.fuv.append(uv)
            dst.fcol.append(col)
            dst.fisl.append(None)
            dst.tris[dst.comp] = dst.tris.get(dst.comp, 0) + len(idx) - 2
