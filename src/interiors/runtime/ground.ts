/**
 * The ground outdoors runs on under every building. Where the inside is loaded it has to go: a lower floor lies below it.
 * Cuts the outline out of the ground meshes, and gives a function that puts everything back.
 */
import { BufferAttribute, BufferGeometry, Mesh, type Object3D, ShapeUtils, Sphere, Vector2, Vector3 } from 'three';
import type { XZ } from '../../../shared/types';
import type { CutBox } from '../types';

/** The ground of the nature track (chunks "ground:1,2") and the app shell's stand-in. */
export const isGround = (o: Object3D): o is Mesh => (o as Mesh).isMesh === true && (/^ground:/.test(o.name) || o.parent?.name === 'terrain-placeholder');

/** Null when this mesh has nothing under the building. */
export function cutGround(mesh: Mesh, outline: XZ[]): (() => void) | null {
  const index = mesh.geometry.index;
  if (!index || (mesh as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return null;
  const pieces = convex(outline);
  const all = box(outline);
  const xz = plan(mesh);
  // Ground triangles are up to 36 m long: one that crosses the outline is replaced by the part of it that lies outside.
  return take(mesh, pieces, (a, b, c) => {
    const tri = [corner(xz(a), 0), corner(xz(b), 1), corner(xz(c), 2)];
    if (apart(box(tri), all)) return STAYS;
    const left = subtract([tri], pieces);
    if (left.length === 1 && left[0] === tri) return STAYS;
    return left.length ? CROSSES : GOES;
  });
}

/** A corner of a piece of a triangle: x, z and how much of each of the triangle's own corners is in it. */
type Corner = [x: number, z: number, a: number, b: number, c: number];
type Ring = readonly (readonly number[])[];
type Box = [x0: number, z0: number, x1: number, z1: number];
interface Convex {
  ring: XZ[];
  box: Box;
}

const corner = ([x, z]: XZ, k: number): Corner => [x, z, k === 0 ? 1 : 0, k === 1 ? 1 : 0, k === 2 ? 1 : 0];
const apart = (a: Box, b: Box): boolean => a[0] >= b[2] || a[2] <= b[0] || a[1] >= b[3] || a[3] <= b[1];

function box(ring: Ring): Box {
  const b: Box = [Infinity, Infinity, -Infinity, -Infinity];
  for (const p of ring) {
    b[0] = Math.min(b[0], p[0]!);
    b[1] = Math.min(b[1], p[1]!);
    b[2] = Math.max(b[2], p[0]!);
    b[3] = Math.max(b[3], p[1]!);
  }
  return b;
}

/** World x and z of a corner of the mesh. */
function plan(mesh: Mesh): (i: number) => XZ {
  mesh.updateWorldMatrix(true, false);
  const m = mesh.matrixWorld.elements;
  const pos = mesh.geometry.getAttribute('position');
  return (i) => {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const z = pos.getZ(i);
    return [x * m[0]! + y * m[4]! + z * m[8]! + m[12]!, x * m[2]! + y * m[6]! + z * m[10]! + m[14]!];
  };
}

/** The outline as triangles that all turn the same way. */
function convex(outline: XZ[]): Convex[] {
  const at = outline.map(([x, z]) => new Vector2(x, z));
  if (at.length > 1 && at[0]!.equals(at[at.length - 1]!)) at.pop();
  const out: Convex[] = [];
  for (const t of ShapeUtils.triangulateShape(at, [])) {
    const ring = t.map((i): XZ => [at[i]!.x, at[i]!.y]);
    const [p, q, r] = ring as [XZ, XZ, XZ];
    const turn = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
    if (Math.abs(turn) < 1e-6) continue;
    if (turn < 0) ring.reverse();
    out.push({ ring, box: box(ring) });
  }
  return out;
}

/** What is left of convex pieces outside all of `holes`. A piece that no hole touches comes back as the same object. */
function subtract(from: Corner[][], holes: readonly Convex[]): Corner[][] {
  let left = from;
  for (const hole of holes) {
    const next: Corner[][] = [];
    for (const piece of left) {
      if (apart(box(piece), hole.box)) {
        next.push(piece);
        continue;
      }
      let rest = piece;
      const outside: Corner[][] = [];
      for (let i = 0; i < 3 && rest.length; i++) {
        const [out, inside] = split(rest, hole.ring[i]!, hole.ring[(i + 1) % 3]!);
        if (out.length) outside.push(out);
        rest = inside;
      }
      if (rest.length) next.push(...outside);
      else next.push(piece);
    }
    left = next;
  }
  return left;
}

/** Cuts a convex piece along the line p to q: [right of it, left of it]. Points within a tenth of a millimetre lie on the line. */
function split(piece: Corner[], p: XZ, q: XZ): [Corner[], Corner[]] {
  const n = Math.hypot(q[0] - p[0], q[1] - p[1]);
  const dx = (q[0] - p[0]) / n;
  const dz = (q[1] - p[1]) / n;
  const d = piece.map(([x, z]) => {
    const s = dx * (z - p[1]) - dz * (x - p[0]);
    return Math.abs(s) < 1e-4 ? 0 : s;
  });
  if (d.every((s) => s <= 0)) return [piece, []];
  if (d.every((s) => s >= 0)) return [[], piece];
  const right: Corner[] = [];
  const left: Corner[] = [];
  piece.forEach((c, i) => {
    const j = (i + 1) % piece.length;
    if (d[i]! <= 0) right.push(c);
    if (d[i]! >= 0) left.push(c);
    if (d[i]! * d[j]! < 0) {
      const t = d[i]! / (d[i]! - d[j]!);
      const cut = c.map((v, k) => v + (piece[j]![k]! - v) * t) as Corner;
      right.push(cut);
      left.push(cut);
    }
  });
  return [right, left];
}

/** The parts outside the outlines of the triangles that cross them, as a mesh of its own. Null when there are none. */
function edgeOf(mesh: Mesh, cut: Cut): Mesh | null {
  const g = mesh.geometry;
  const xz = plan(mesh);
  const names = Object.keys(g.attributes);
  const out = names.map((): number[] => []);
  const masks = [...cut.masks];
  for (let t = 0; t < cut.before.length / 3; t++) {
    if (!masks.some((m) => m.flags[t] === CROSSES) || masks.some((m) => m.flags[t] === GOES)) continue;
    const at = [0, 1, 2].map((k) => cut.before[t * 3 + k]!);
    const holes = masks.filter((m) => m.flags[t] === CROSSES).flatMap((m) => m.pieces);
    for (const piece of subtract([at.map((i, k) => corner(xz(i), k))], holes)) {
      for (let k = 2; k < piece.length; k++) {
        const fan = [piece[0]!, piece[k - 1]!, piece[k]!];
        // share of the whole triangle, which also holds for upright faces that have no area seen from above
        const [p, q, r] = fan as [Corner, Corner, Corner];
        if (Math.abs((q[3] - p[3]) * (r[4] - p[4]) - (q[4] - p[4]) * (r[3] - p[3])) < 1e-7) continue;
        for (const c of fan)
          names.forEach((name, n) => {
            const from = g.getAttribute(name);
            for (let e = 0; e < from.itemSize; e++) {
              const [i, j, l] = at.map((v) => from.getComponent(v, e)) as [number, number, number];
              out[n]!.push(i === j && j === l ? i : i * c[2] + j * c[3] + l * c[4]); // surface numbers have to stay exact
            }
          });
      }
    }
  }
  if (!out[names.indexOf('position')]?.length) return null;
  const to = new BufferGeometry();
  names.forEach((name, n) => to.setAttribute(name, new BufferAttribute(new Float32Array(out[n]!), g.getAttribute(name).itemSize)));
  const edge = new Mesh(to, mesh.material);
  edge.name = 'interior ground edge';
  edge.castShadow = mesh.castShadow;
  edge.receiveShadow = mesh.receiveShadow;
  edge.renderOrder = mesh.renderOrder;
  edge.layers.mask = mesh.layers.mask;
  return edge;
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
  return take(m, [], (a, b, c) => (bits[a]! & bits[b]! & bits[c]! ? GOES : STAYS));
}

const STAYS = 0;
const GOES = 1;
/** Partly under the building: gone from the mesh, and what lies outside is in the edge mesh. */
const CROSSES = 2;

/** What one interior takes away. Neighbours can be loaded at the same time, so a mesh can have several. */
interface Mask {
  /** STAYS, GOES or CROSSES for each triangle. */
  flags: Uint8Array;
  pieces: Convex[];
}

interface Cut {
  before: ArrayLike<number>;
  range: { start: number; count: number };
  masks: Set<Mask>;
  edge: Mesh | null;
}

const cuts = new WeakMap<BufferGeometry, Cut>();

/** Moves what stays to the front and draws only that much: no new buffer. The rest moves to the back. */
function take(mesh: Mesh, pieces: Convex[], sort: (a: number, b: number, c: number) => number): (() => void) | null {
  const g = mesh.geometry;
  const index = g.index!;
  let cut = cuts.get(g);
  if (!cut && (g.groups.length > 0 || g.drawRange.count < index.count)) return null; // somebody else's range
  const before = cut?.before ?? index.array.slice();
  const flags = new Uint8Array(before.length / 3);
  let some = false;
  for (let i = 0; i < flags.length; i++) if ((flags[i] = sort(before[i * 3]!, before[i * 3 + 1]!, before[i * 3 + 2]!))) some = true;
  if (!some) return null;
  if (!cut) cuts.set(g, (cut = { before, range: { ...g.drawRange }, masks: new Set(), edge: null }));
  const c = cut;
  const mask: Mask = { flags, pieces };
  c.masks.add(mask);
  apply(mesh, c);
  return () => {
    c.masks.delete(mask);
    apply(mesh, c);
    if (!c.masks.size) cuts.delete(g);
  };
}

function apply(mesh: Mesh, cut: Cut): void {
  const g = mesh.geometry;
  const index = g.index as BufferAttribute;
  const masks = [...cut.masks];
  const to = index.array;
  let n = 0;
  let end = to.length;
  for (let t = 0; t < to.length; t += 3) {
    const at = masks.some((m) => m.flags[t / 3]) ? (end -= 3) : (n += 3) - 3;
    for (let k = 0; k < 3; k++) to[at + k] = cut.before[t + k]!;
  }
  index.needsUpdate = true;
  if (masks.length) g.setDrawRange(0, n);
  else g.setDrawRange(cut.range.start, cut.range.count);
  cut.edge?.removeFromParent();
  cut.edge?.geometry.dispose();
  cut.edge = edgeOf(mesh, cut);
  if (cut.edge) mesh.add(cut.edge);
}
const S = new Sphere();
const P = new Vector3();
