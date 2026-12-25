import { type Mesh, type Object3D, Vector3 } from 'three';

/**
 * The larger faces of a zone (walls, floors, ceilings, frames) as plain triangles in the building's grid, for the shadow pass.
 * They face into their room, so three draws them from behind: a wall blocks the sun without shading its own front.
 */
export function shell(root: Object3D, area = 0.03, width = 0.05): Float32Array {
  const out: number[] = [];
  const p = [new Vector3(), new Vector3(), new Vector3()] as const;
  const a = new Vector3();
  const b = new Vector3();
  root.traverse((o) => {
    const mesh = o as Mesh;
    if (!mesh.isMesh || mesh.renderOrder > 0) return; // glass lets it in
    const at = mesh.geometry.getAttribute('position');
    const index = mesh.geometry.index;
    const n = index?.count ?? at.count;
    for (let i = 0; i < n; i += 3) {
      for (let k = 0; k < 3; k++) p[k]!.fromBufferAttribute(at, index ? index.getX(i + k) : i + k).applyMatrix4(mesh.matrixWorld);
      const long = Math.max(p[0].distanceTo(p[1]), p[1].distanceTo(p[2]), p[2].distanceTo(p[0]));
      const twice = a.subVectors(p[1], p[0]).cross(b.subVectors(p[2], p[0])).length();
      if (twice < area * 2 || twice < width * long) continue; // small things and thin bars
      for (const v of p) out.push(v.x, v.y, v.z);
    }
  });
  return new Float32Array(out);
}
