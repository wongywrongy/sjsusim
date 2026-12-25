/**
 * The ground outdoors runs on under every building. Where the inside is loaded it has to go: a lower floor lies below it.
 * Takes the triangles inside the outline out of the ground meshes, and gives a function that puts them back.
 */
import type { BufferAttribute, Mesh, Object3D } from 'three';
import type { XZ } from '../../../shared/types';
import { inRing } from '../floors';

/** The ground of the nature track (chunks "ground:1,2") and the app shell's stand-in. */
export const isGround = (o: Object3D): o is Mesh => (o as Mesh).isMesh === true && (/^ground:/.test(o.name) || o.parent?.name === 'terrain-placeholder');

/** Null when this mesh has nothing under the building. */
export function cutGround(mesh: Mesh, outline: XZ[]): (() => void) | null {
  const index = mesh.geometry.index;
  if (!index || (mesh as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return null;
  let x0 = Infinity;
  let x1 = -Infinity;
  let z0 = Infinity;
  let z1 = -Infinity;
  for (const [x, z] of outline) {
    x0 = Math.min(x0, x);
    x1 = Math.max(x1, x);
    z0 = Math.min(z0, z);
    z1 = Math.max(z1, z);
  }
  mesh.updateMatrixWorld(true);
  const m = mesh.matrixWorld.elements;
  const pos = mesh.geometry.getAttribute('position');
  const wx = (i: number) => pos.getX(i) * m[0]! + pos.getZ(i) * m[8]! + m[12]!;
  const wz = (i: number) => pos.getX(i) * m[2]! + pos.getZ(i) * m[10]! + m[14]!;
  // Move what stays to the front and draw only that much: no new buffer. The triangles under the building go to the back.
  const from = index.array;
  const range = { start: mesh.geometry.drawRange.start, count: mesh.geometry.drawRange.count };
  const before = from.slice();
  const out: number[] = [];
  let n = 0;
  for (let t = 0; t < index.count; t += 3) {
    const a = before[t]!;
    const b = before[t + 1]!;
    const c = before[t + 2]!;
    const x = (wx(a) + wx(b) + wx(c)) / 3;
    const z = x > x0 && x < x1 ? (wz(a) + wz(b) + wz(c)) / 3 : Infinity;
    if (z > z0 && z < z1 && inRing(outline, x, z)) {
      out.push(a, b, c);
      continue;
    }
    from[n++] = a;
    from[n++] = b;
    from[n++] = c;
  }
  if (!out.length || mesh.geometry.groups.length > 0 || range.count < index.count) {
    from.set(before);
    return null;
  }
  from.set(out, n);
  const attribute = index as BufferAttribute;
  attribute.needsUpdate = true;
  mesh.geometry.setDrawRange(0, n);
  return () => {
    from.set(before);
    attribute.needsUpdate = true;
    mesh.geometry.setDrawRange(range.start, range.count);
  };
}
