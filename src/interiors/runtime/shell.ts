import { type Mesh, type Object3D, Vector3 } from 'three';

/**
 * The large faces of a zone (walls, floors, ceilings) as plain triangles in the building's grid, for the shadow pass.
 * They face into their room, so three draws them from behind: a wall blocks the sun without shading its own front.
 */
export function shell(root: Object3D, smallest = 0.1): Float32Array {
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
      if (a.subVectors(p[1], p[0]).cross(b.subVectors(p[2], p[0])).length() < smallest * 2) continue;
      for (const v of p) out.push(v.x, v.y, v.z);
    }
  });
  return new Float32Array(out);
}
