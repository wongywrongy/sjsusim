/**
 * The ground outdoors runs on under every building. Where the inside is loaded it has to go: a lower floor lies below it.
 * Takes the triangles inside the outline out of the ground meshes, and gives a function that puts them back.
 */
import { type BufferAttribute, type BufferGeometry, type Mesh, type Object3D, Sphere, Vector3 } from 'three';
import type { XZ } from '../../../shared/types';
import { inRing } from '../floors';
import type { CutBox } from '../types';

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
  return take(mesh, (a, b, c) => {
    const x = (wx(a) + wx(b) + wx(c)) / 3;
    if (x <= x0 || x >= x1) return false;
    const z = (wz(a) + wz(b) + wz(c)) / 3;
    return z > z0 && z < z1 && inRing(outline, x, z);
  });
}

/**
 * Takes the triangles that lie wholly inside one of the boxes [u0, v0, h0, u1, v1, h1] out of a mesh of the outside model:
 * things that stand in the way indoors and are part of a larger object. Null when there are none.
 */
export function cutBoxes(mesh: Mesh, boxes: readonly CutBox[], grid: (x: number, z: number) => readonly [number, number]): (() => void) | null {
  const m = mesh as Mesh & { isInstancedMesh?: boolean; isBatchedMesh?: boolean };
  // Instanced things (trees are a plain Mesh with an instanced geometry) share one shape that lies near the origin.
  if (!m.geometry.index || m.isInstancedMesh || m.isBatchedMesh || (m.geometry as { isInstancedBufferGeometry?: boolean }).isInstancedBufferGeometry) return null;
  if (!m.geometry.boundingSphere) m.geometry.computeBoundingSphere();
  m.updateWorldMatrix(true, false);
  S.copy(m.geometry.boundingSphere!).applyMatrix4(m.matrixWorld);
  const [su, sv] = grid(S.center.x, S.center.z);
  const near = boxes.filter((b) => su > b[0] - S.radius && su < b[3] + S.radius && sv > b[1] - S.radius && sv < b[4] + S.radius && S.center.y > b[2] - S.radius && S.center.y < b[5] + S.radius);
  if (!near.length) return null;
  const pos = m.geometry.getAttribute('position');
  const bits = new Uint32Array(pos.count); // which boxes each corner is in
  for (let i = 0; i < pos.count; i++) {
    P.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
    const [u, v] = grid(P.x, P.z);
    near.forEach((b, k) => {
      if (u > b[0] && u < b[3] && v > b[1] && v < b[4] && P.y > b[2] && P.y < b[5]) bits[i]! |= 1 << k;
    });
  }
  return take(m, (a, b, c) => (bits[a]! & bits[b]! & bits[c]!) !== 0);
}

interface Cut {
  before: ArrayLike<number>;
  range: { start: number; count: number };
  /** One flag per triangle, for each interior that takes some away: neighbours can be loaded at the same time. */
  masks: Set<Uint8Array>;
}

const cuts = new WeakMap<BufferGeometry, Cut>();

/** Moves what stays to the front and draws only that much: no new buffer. What `goes` moves to the back. */
function take(mesh: Mesh, goes: (a: number, b: number, c: number) => boolean): (() => void) | null {
  const g = mesh.geometry;
  const index = g.index!;
  let cut = cuts.get(g);
  if (!cut && (g.groups.length > 0 || g.drawRange.count < index.count)) return null; // somebody else's range
  const before = cut?.before ?? index.array.slice();
  const mask = new Uint8Array(before.length / 3);
  let some = false;
  for (let i = 0; i < mask.length; i++) if (goes(before[i * 3]!, before[i * 3 + 1]!, before[i * 3 + 2]!)) some = !!(mask[i] = 1);
  if (!some) return null;
  if (!cut) cuts.set(g, (cut = { before, range: { ...g.drawRange }, masks: new Set() }));
  const c = cut;
  c.masks.add(mask);
  apply(g, c);
  return () => {
    c.masks.delete(mask);
    apply(g, c);
    if (!c.masks.size) cuts.delete(g);
  };
}

function apply(g: BufferGeometry, cut: Cut): void {
  const index = g.index as BufferAttribute;
  const masks = [...cut.masks];
  const to = index.array;
  let n = 0;
  let end = to.length;
  for (let t = 0; t < to.length; t += 3) {
    const at = masks.some((m) => m[t / 3]) ? (end -= 3) : (n += 3) - 3;
    for (let k = 0; k < 3; k++) to[at + k] = cut.before[t + k]!;
  }
  index.needsUpdate = true;
  if (masks.length) g.setDrawRange(0, n);
  else g.setDrawRange(cut.range.start, cut.range.count);
}

const S = new Sphere();
const P = new Vector3();
