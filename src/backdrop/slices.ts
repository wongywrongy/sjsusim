/**
 * One draw call for just the part of the surroundings that is in view.
 *
 * Triangles are sorted by their direction from the middle of the campus terrain, like slices of a cake. What a camera
 * on campus sees is an arc of neighbouring slices, and an arc is one stretch of the index list, which `setDrawRange`
 * can pick. The list is stored twice in a row, so that an arc may run on past the last slice.
 */
import { BufferAttribute, type BufferGeometry, type Frustum, Vector3 } from 'three';
import type { Rect } from './data';

export const SLICES = 48;
/**
 * How far a slice reaches is measured in these directions, in radians from the one it points in. Square to its two long
 * sides is among them, so the outline made of them fits a slice closely.
 */
const SQUARE = Math.PI / 2 - Math.PI / SLICES;
const AROUND = [0, 0.5, 1, SQUARE, 2.1, 2.6, Math.PI, -2.6, -2.1, -SQUARE, -1, -0.5];
/** Meters a slice may lie outside the view and still be drawn. */
const SLACK = 2;

/** Which slice a place lies in. */
export function sliceOf(x: number, z: number, open: Rect, slices = SLICES): number {
  const t = Math.atan2(x - (open.minX + open.maxX) / 2, (open.minZ + open.maxZ) / 2 - z) / (2 * Math.PI);
  return Math.min(slices - 1, Math.floor((t - Math.floor(t)) * slices));
}

export interface Sliced {
  /** The index list, sorted by slice, twice. */
  index: Uint16Array | Uint32Array;
  /** Where each slice starts in it. One more entry than slices. */
  starts: Uint32Array;
  /** Per slice: points whose hull holds it, x y z triples in meters. Empty slices have none. */
  hulls: Float32Array[];
}

/**
 * @param place writes the position of a vertex in meters
 * @param grow meters that the shader makes things wider and higher than their vertices
 */
export function slice(triangles: ArrayLike<number>, vertices: number, place: (vertex: number, out: Vector3) => void, open: Rect, grow = { side: 0, up: 0 }): Sliced {
  const n = triangles.length / 3;
  const [a, b, c] = [new Vector3(), new Vector3(), new Vector3()];
  const of = new Uint8Array(n);
  const starts = new Uint32Array(SLICES + 1);
  // How far each slice reaches in each direction, and its lowest and highest level.
  const N = AROUND.length;
  const reach = new Float64Array(SLICES * N).fill(-Infinity);
  const dx = new Float64Array(SLICES * N);
  const dz = new Float64Array(SLICES * N);
  for (let k = 0; k < SLICES * N; k++) {
    const angle = ((Math.floor(k / N) + 0.5) / SLICES) * 2 * Math.PI + AROUND[k % N]!;
    dx[k] = Math.sin(angle);
    dz[k] = -Math.cos(angle);
  }
  const lo = new Float32Array(SLICES).fill(Infinity);
  const hi = new Float32Array(SLICES).fill(-Infinity);
  for (let t = 0; t < n; t++) {
    place(triangles[t * 3]!, a);
    place(triangles[t * 3 + 1]!, b);
    place(triangles[t * 3 + 2]!, c);
    const s = sliceOf((a.x + b.x + c.x) / 3, (a.z + b.z + c.z) / 3, open);
    of[t] = s;
    starts[s + 1]! += 3;
    for (const p of [a, b, c]) {
      if (p.y < lo[s]!) lo[s] = p.y;
      if (p.y > hi[s]!) hi[s] = p.y;
      for (let k = s * N; k < s * N + N; k++) reach[k] = Math.max(reach[k]!, p.x * dx[k]! + p.z * dz[k]!);
    }
  }
  for (let s = 0; s < SLICES; s++) starts[s + 1]! += starts[s]!;
  const total = n * 3;
  const index = vertices < 65536 ? new Uint16Array(total * 2) : new Uint32Array(total * 2);
  const next = starts.slice(0, SLICES);
  for (let t = 0; t < n; t++) {
    const at = next[of[t]!]!;
    for (let k = 0; k < 3; k++) index[at + k] = index[at + k + total] = triangles[t * 3 + k]!;
    next[of[t]!] = at + 3;
  }
  // Corners of the outline around each slice: where the limits of neighbouring directions cross.
  const hulls = Array.from({ length: SLICES }, (_, s) => {
    if (starts[s] === starts[s + 1]) return new Float32Array(0);
    const out: number[] = [];
    for (let d = 0; d < N; d++) {
      const i = s * N + d;
      const j = s * N + ((d + 1) % N);
      const [vi, vj] = [reach[i]! + grow.side, reach[j]! + grow.side];
      const cross = dx[i]! * dz[j]! - dz[i]! * dx[j]!;
      const x = (vi * dz[j]! - vj * dz[i]!) / cross;
      const z = (vj * dx[i]! - vi * dx[j]!) / cross;
      out.push(x, lo[s]!, z, x, hi[s]! + grow.up, z);
    }
    return new Float32Array(out);
  });
  return { index, starts, hulls };
}

const point = new Vector3();
/** Place of the far plane in `Frustum.planes`. */
const FAR = 4;

/**
 * Out of view only if every hull point is outside one and the same side. The far plane is left out on purpose: the
 * shaders squeeze what lies beyond it into the last bit of depth.
 */
export function inView(hull: Float32Array, frustum: Frustum): boolean {
  if (!hull.length) return false;
  for (let p = 0; p < 6; p++) {
    if (p === FAR) continue;
    const plane = frustum.planes[p]!;
    let some = false;
    for (let i = 0; i < hull.length && !some; i += 3) some = plane.distanceToPoint(point.set(hull[i]!, hull[i + 1]!, hull[i + 2]!)) > -SLACK;
    if (!some) return false;
  }
  return true;
}

/** The shortest arc that covers all slices in view: first slice and number of slices, 0 if none. */
export function arcInView(hulls: readonly Float32Array[], frustum: Frustum): [first: number, count: number] {
  const n = hulls.length;
  let gap = 0; // longest run of slices that need not be drawn, and where it ends
  let end = 0;
  let run = 0;
  let any = false;
  for (let i = 0; i < 2 * n; i++) {
    if (inView(hulls[i % n]!, frustum)) {
      any = true;
      run = 0;
    } else if (++run > gap && run <= n) {
      gap = run;
      end = i + 1;
    }
  }
  return any ? [end % n, n - gap] : [0, 0];
}

/** Give a geometry its sliced index and a function that sets the draw range. That returns the triangles drawn. */
export function drawSlices(geometry: BufferGeometry, s: Sliced): (frustum: Frustum) => number {
  geometry.setIndex(new BufferAttribute(s.index, 1));
  const total = s.index.length / 2;
  return (frustum) => {
    const [first, count] = arcInView(s.hulls, frustum);
    const last = first + count;
    const from = s.starts[first]!;
    const to = last <= SLICES ? s.starts[last]! : s.starts[last - SLICES]! + total;
    geometry.setDrawRange(from, count ? to - from : 0);
    return count ? (to - from) / 3 : 0;
  };
}
