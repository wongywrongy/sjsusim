/**
 * The ground outdoors runs on under every building. Where the inside is loaded it has to go: a lower floor lies below it.
 * The outside model has to make way too, where a door opens and where parts of it stand in a room. Cuts them out of the
 * meshes, and gives a function that puts everything back.
 */
import { BufferAttribute, BufferGeometry, Mesh, type Object3D, ShapeUtils, Sphere, Vector2, Vector3 } from 'three';
import type { XZ } from '../../../shared/types';
import type { CutBox } from '../types';

/** The ground of the nature track (chunks "ground:1,2") and the app shell's stand-in. */
export const isGround = (o: Object3D): o is Mesh => (o as Mesh).isMesh === true && (/^ground:/.test(o.name) || o.parent?.name === 'terrain-placeholder');

type Grid = (x: number, z: number) => readonly [number, number];

/** Null when this mesh has nothing under the building. */
export function cutGround(mesh: Mesh, ...outlines: XZ[][]): (() => void) | null {
  if (!mesh.geometry.index || (mesh as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return null;
  // Ground triangles are up to 36 m long: one that crosses the outline is replaced by the part of it that lies outside.
  const pieces = outlines.flatMap(columns);
  return take(mesh, pieces, sorter(corners(mesh), pieces));
}

/**
 * Makes room in the outside model, with boxes [u0, v0, h0, u1, v1, h1]. `whole`: triangles that lie wholly inside one are not
 * drawn, others stay as they are. `exact`: everything inside is cut away along the sides of the box, for a doorway in a wall
 * that is one large surface. Null when there is nothing to take.
 */
export function cutBoxes(mesh: Mesh, whole: readonly CutBox[], grid: Grid, exact: readonly CutBox[] = []): (() => void) | null {
  const m = mesh as Mesh & { isInstancedMesh?: boolean; isBatchedMesh?: boolean };
  // Instanced things (trees are a plain Mesh with an instanced geometry) share one shape that lies near the origin.
  if (!m.geometry.index || m.isInstancedMesh || m.isBatchedMesh || (m.geometry as { isInstancedBufferGeometry?: boolean }).isInstancedBufferGeometry) return null;
  if (!m.geometry.boundingSphere) m.geometry.computeBoundingSphere();
  m.updateWorldMatrix(true, false);
  S.copy(m.geometry.boundingSphere!).applyMatrix4(m.matrixWorld);
  const [su, sv] = grid(S.center.x, S.center.z);
  const near = (b: CutBox) => su > b[0] - S.radius && su < b[3] + S.radius && sv > b[1] - S.radius && sv < b[4] + S.radius && S.center.y > b[2] - S.radius && S.center.y < b[5] + S.radius;
  const boxes = whole.filter(near);
  const pieces = exact.filter(near).map((b) => solid(b, grid));
  if (!boxes.length && !pieces.length) return null;
  const at = corners(m);
  const bits = new Uint32Array(at.length / 3); // which boxes each corner is in
  if (boxes.length)
    for (let i = 0; i < bits.length; i++) {
      const [u, v] = grid(at[i * 3]!, at[i * 3 + 2]!);
      const y = at[i * 3 + 1]!;
      boxes.forEach((b, k) => {
        if (u > b[0] && u < b[3] && v > b[1] && v < b[4] && y > b[2] && y < b[5]) bits[i]! |= 1 << k;
      });
    }
  const cut = sorter(at, pieces);
  return take(m, pieces, (a, b, c) => (bits[a]! & bits[b]! & bits[c]! ? GOES : cut(a, b, c)));
}

/** A corner of a piece of a triangle: x, y, z and how much of each of the triangle's own corners is in it. */
type Corner = readonly [x: number, y: number, z: number, a: number, b: number, c: number];
/** Inside is where x * nx + y * ny + z * nz > d. */
type Plane = readonly [nx: number, ny: number, nz: number, d: number];
type Bounds = [x0: number, y0: number, z0: number, x1: number, y1: number, z1: number];
interface Convex {
  planes: Plane[];
  bounds: Bounds;
}

const apart = (a: Bounds, b: Bounds): boolean => a[0] >= b[3] || a[3] <= b[0] || a[1] >= b[4] || a[4] <= b[1] || a[2] >= b[5] || a[5] <= b[2];

function bounds(points: readonly (readonly number[])[]): Bounds {
  const b: Bounds = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
  for (const p of points)
    for (let k = 0; k < 3; k++) {
      if (p[k]! < b[k]!) b[k] = p[k]!;
      if (p[k]! > b[k + 3]!) b[k + 3] = p[k]!;
    }
  return b;
}

/** World position of every corner of the mesh. */
function corners(mesh: Mesh): Float64Array {
  mesh.updateWorldMatrix(true, false);
  const pos = mesh.geometry.getAttribute('position');
  const out = new Float64Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) P.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld).toArray(out, i * 3);
  return out;
}

const triangle = (at: Float64Array, a: number, b: number, c: number): Corner[] =>
  [a, b, c].map((i, k): Corner => [at[i * 3]!, at[i * 3 + 1]!, at[i * 3 + 2]!, k === 0 ? 1 : 0, k === 1 ? 1 : 0, k === 2 ? 1 : 0]);

function sorter(at: Float64Array, pieces: readonly Convex[]): (a: number, b: number, c: number) => number {
  const all = bounds(pieces.flatMap((p) => [p.bounds.slice(0, 3), p.bounds.slice(3)]));
  const past = (a: number, b: number, c: number, k: number) => {
    const p = at[a * 3 + k]!;
    const q = at[b * 3 + k]!;
    const r = at[c * 3 + k]!;
    return (p <= all[k]! && q <= all[k]! && r <= all[k]!) || (p >= all[k + 3]! && q >= all[k + 3]! && r >= all[k + 3]!);
  };
  return (a, b, c) => {
    if (!pieces.length || past(a, b, c, 0) || past(a, b, c, 2) || past(a, b, c, 1)) return STAYS;
    const tri = triangle(at, a, b, c);
    const left = subtract([tri], pieces);
    if (left.length === 1 && left[0] === tri) return STAYS;
    return left.length ? CROSSES : GOES;
  };
}

/** The outline as three-sided columns without top or bottom. */
function columns(outline: XZ[]): Convex[] {
  const at = outline.map(([x, z]) => new Vector2(x, z));
  if (at.length > 1 && at[0]!.equals(at[at.length - 1]!)) at.pop();
  const out: Convex[] = [];
  for (const t of ShapeUtils.triangulateShape(at, [])) {
    const ring = t.map((i) => at[i]!);
    const [p, q, r] = ring as [Vector2, Vector2, Vector2];
    const turn = (q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x);
    if (Math.abs(turn) < 1e-6) continue;
    if (turn < 0) ring.reverse();
    const planes = ring.map((c, i): Plane => {
      const e = ring[(i + 1) % 3]!;
      const n = c.distanceTo(e);
      const nx = -(e.y - c.y) / n;
      const nz = (e.x - c.x) / n;
      return [nx, 0, nz, nx * c.x + nz * c.y];
    });
    const b = bounds(ring.map((c) => [c.x, 0, c.y]));
    out.push({ planes, bounds: [b[0], -Infinity, b[2], b[3], Infinity, b[5]] });
  }
  return out;
}

/** A box in the building's grid. */
function solid(b: CutBox, grid: Grid): Convex {
  const [ou, ov] = grid(0, 0);
  const [xu, xv] = grid(1, 0);
  const [zu, zv] = grid(0, 1);
  const u = [xu - ou, zu - ou] as const; // u = ou + x * u[0] + z * u[1]
  const v = [xv - ov, zv - ov] as const;
  const world = (p: number, q: number) => [(p - ou) * u[0] + (q - ov) * v[0], (p - ou) * u[1] + (q - ov) * v[1]] as const;
  const at = [world(b[0], b[1]), world(b[3], b[1]), world(b[3], b[4]), world(b[0], b[4])];
  return {
    planes: [
      [u[0], 0, u[1], b[0] - ou],
      [-u[0], 0, -u[1], ou - b[3]],
      [v[0], 0, v[1], b[1] - ov],
      [-v[0], 0, -v[1], ov - b[4]],
      [0, 1, 0, b[2]],
      [0, -1, 0, -b[5]],
    ],
    bounds: bounds(at.flatMap(([x, z]) => [[x, b[2], z], [x, b[5], z]])),
  };
}

/** What is left of flat convex pieces outside all of `holes`. A piece that no hole touches comes back as the same object. */
function subtract(from: Corner[][], holes: readonly Convex[]): Corner[][] {
  let left = from;
  for (const hole of holes) {
    const next: Corner[][] = [];
    for (const piece of left) {
      if (apart(bounds(piece), hole.bounds)) {
        next.push(piece);
        continue;
      }
      let rest = piece;
      const outside: Corner[][] = [];
      for (const plane of hole.planes) {
        const [out, inside] = split(rest, plane);
        if (out.length) outside.push(out);
        rest = inside;
        if (!rest.length) break;
      }
      if (rest.length) next.push(...outside);
      else next.push(piece);
    }
    left = next;
  }
  return left;
}

/** Cuts a convex piece along a plane: [outside, inside]. Points within a tenth of a millimetre lie on the plane. */
function split(piece: Corner[], [nx, ny, nz, off]: Plane): [Corner[], Corner[]] {
  const d = piece.map(([x, y, z]) => {
    const s = x * nx + y * ny + z * nz - off;
    return Math.abs(s) < 1e-4 ? 0 : s;
  });
  if (d.every((s) => s <= 0)) return [piece, []];
  if (d.every((s) => s >= 0)) return [[], piece];
  const out: Corner[] = [];
  const inside: Corner[] = [];
  piece.forEach((c, i) => {
    const j = (i + 1) % piece.length;
    if (d[i]! <= 0) out.push(c);
    if (d[i]! >= 0) inside.push(c);
    if (d[i]! * d[j]! < 0) {
      const t = d[i]! / (d[i]! - d[j]!);
      const cut = c.map((v, k) => v + (piece[j]![k]! - v) * t) as unknown as Corner;
      out.push(cut);
      inside.push(cut);
    }
  });
  return [out, inside];
}

/** What is left of the triangles that are cut through, as a mesh of its own. Null when there are none. */
function edgeOf(mesh: Mesh, cut: Cut): Mesh | null {
  const g = mesh.geometry;
  const masks = [...cut.masks];
  if (!masks.some((m) => m.pieces.length)) return null;
  const world = corners(mesh);
  const names = Object.keys(g.attributes);
  const out = names.map((): number[] => []);
  for (let t = 0; t < cut.before.length / 3; t++) {
    if (!masks.some((m) => m.flags[t] === CROSSES) || masks.some((m) => m.flags[t] === GOES)) continue;
    const at = [0, 1, 2].map((k) => cut.before[t * 3 + k]!) as [number, number, number];
    const holes = masks.filter((m) => m.flags[t] === CROSSES).flatMap((m) => m.pieces);
    for (const piece of subtract([triangle(world, ...at)], holes)) {
      for (let k = 2; k < piece.length; k++) {
        const fan = [piece[0]!, piece[k - 1]!, piece[k]!];
        const [p, q, r] = fan as [Corner, Corner, Corner];
        if (Math.abs((q[4] - p[4]) * (r[5] - p[5]) - (q[5] - p[5]) * (r[4] - p[4])) < 1e-7) continue; // share of the whole triangle
        for (const c of fan)
          names.forEach((name, n) => {
            const from = g.getAttribute(name);
            for (let e = 0; e < from.itemSize; e++) {
              const [i, j, l] = at.map((v) => from.getComponent(v, e)) as [number, number, number];
              out[n]!.push(i === j && j === l ? i : i * c[3] + j * c[4] + l * c[5]); // surface numbers have to stay exact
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

const STAYS = 0;
const GOES = 1;
/** Cut through: gone from the mesh, and what is left of it is in the edge mesh. */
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
