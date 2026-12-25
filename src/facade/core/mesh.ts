/**
 * Mesh accumulation for the facade kit: one growing buffer per material key, plus the small
 * set of emit helpers everything else is built from. Plain arrays, no three.js.
 *
 * Winding is never trusted to the caller: every helper takes the normal the face is meant to
 * have and orders the triangle to match, so a face cannot come out inside-out.
 */
import type { MeshPart } from '../../../shared/types';

export type V3 = [number, number, number];

/**
 * A triangle not worth keeping: under a square millimetre, or a needle thinner than 10 micrometres
 * (its normal is noise once the positions are 32-bit floats). `cross2` is the squared length of the
 * cross product of two edges, `edge2` the squared length of the longest edge.
 */
export function tooThin(cross2: number, edge2: number): boolean {
  return cross2 < 1e-12 || cross2 < edge2 * 1e-10;
}

export class PartBuf {
  readonly material: string;
  readonly pos: number[] = [];
  readonly nrm: number[] = [];
  readonly uv: number[] = [];
  readonly ao: number[] = [];
  readonly idx: number[] = [];

  constructor(material: string) {
    this.material = material;
  }

  get vertexCount(): number {
    return this.ao.length;
  }

  v(x: number, y: number, z: number, nx: number, ny: number, nz: number, u: number, v: number, ao: number): number {
    const i = this.ao.length;
    this.pos.push(x, y, z);
    this.nrm.push(nx, ny, nz);
    this.uv.push(u, v);
    this.ao.push(ao < 0 ? 0 : ao > 1 ? 1 : ao);
    return i;
  }

  tri(a: number, b: number, c: number): void {
    this.idx.push(a, b, c);
  }
}

export interface FinishedMesh {
  parts: MeshPart[];
  triangles: number;
  /** Zero-area triangles removed at the end. Should stay near zero; the tests watch it. */
  dropped: number;
  /** Triangles that were wound against their own normals and were turned round. Slivers at spikes in an outline; the tests watch this too. */
  flipped: number;
}

export class MeshWriter {
  private readonly bufs = new Map<string, PartBuf>();

  part(material: string): PartBuf {
    let b = this.bufs.get(material);
    if (!b) {
      b = new PartBuf(material);
      this.bufs.set(material, b);
    }
    return b;
  }

  get triangles(): number {
    let n = 0;
    for (const b of this.bufs.values()) n += b.idx.length / 3;
    return n;
  }

  /** Debug hook: called with the material key and the three corners of every zero-area triangle that is removed. */
  static onDropped: ((material: string, corners: number[]) => void) | null = null;

  /** Typed arrays, parts sorted by material key, zero-area triangles removed, every triangle wound the way its normals point. */
  finish(): FinishedMesh {
    const keys = [...this.bufs.keys()].sort();
    const parts: MeshPart[] = [];
    let triangles = 0;
    let dropped = 0;
    let flipped = 0;
    for (const key of keys) {
      const b = this.bufs.get(key) as PartBuf;
      const p = b.pos;
      const kept: number[] = [];
      for (let i = 0; i + 2 < b.idx.length; i += 3) {
        const ia = b.idx[i] as number;
        const ib = b.idx[i + 1] as number;
        const ic = b.idx[i + 2] as number;
        const ax = p[ia * 3] as number;
        const ay = p[ia * 3 + 1] as number;
        const az = p[ia * 3 + 2] as number;
        const ux = (p[ib * 3] as number) - ax;
        const uy = (p[ib * 3 + 1] as number) - ay;
        const uz = (p[ib * 3 + 2] as number) - az;
        const vx = (p[ic * 3] as number) - ax;
        const vy = (p[ic * 3 + 1] as number) - ay;
        const vz = (p[ic * 3 + 2] as number) - az;
        const cx = uy * vz - uz * vy;
        const cy = uz * vx - ux * vz;
        const cz = ux * vy - uy * vx;
        const wx = vx - ux;
        const wy = vy - uy;
        const wz = vz - uz;
        const edge2 = Math.max(ux * ux + uy * uy + uz * uz, vx * vx + vy * vy + vz * vz, wx * wx + wy * wy + wz * wz);
        if (tooThin(cx * cx + cy * cy + cz * cz, edge2)) {
          dropped++;
          MeshWriter.onDropped?.(key, [ax, ay, az, ax + ux, ay + uy, az + uz, ax + vx, ay + vy, az + vz]);
          continue;
        }
        // A quad folded over itself at a spike in the outline leaves one small triangle facing backwards.
        const n = b.nrm;
        if (cx * (n[ia * 3] as number) + cy * (n[ia * 3 + 1] as number) + cz * (n[ia * 3 + 2] as number) < 0) {
          flipped++;
          kept.push(ia, ic, ib);
        } else kept.push(ia, ib, ic);
      }
      if (kept.length === 0) continue;
      triangles += kept.length / 3;
      parts.push({
        material: key,
        positions: new Float32Array(b.pos),
        normals: new Float32Array(b.nrm),
        uvs: new Float32Array(b.uv),
        indices: new Uint32Array(kept),
        ao: new Float32Array(b.ao),
      });
    }
    return { parts, triangles, dropped, flipped };
  }
}

// ---------- local frames ----------

/**
 * A wall-aligned frame. Local coordinates are (s, t, d): s along the wall left to right as
 * seen from outside, t up, d out of the wall. s x t = d, so a triangle that is counter-clockwise
 * in (s, t) faces outward.
 */
export interface Frame {
  ox: number;
  oy: number;
  oz: number;
  /** Unit s axis (horizontal). */
  sx: number;
  sz: number;
  /** Unit d axis (horizontal, outward). */
  dx: number;
  dz: number;
  /** Added to s for the u coordinate, so textures run on around corners. */
  uOff: number;
  /** Added to t for the v coordinate. */
  vOff: number;
}

export function makeFrame(ax: number, az: number, bx: number, bz: number, y: number, uOff: number, vOff = 0): Frame {
  const ex = bx - ax;
  const ez = bz - az;
  const l = Math.hypot(ex, ez) || 1;
  const sx = ex / l;
  const sz = ez / l;
  return { ox: ax, oy: y, oz: az, sx, sz, dx: -sz, dz: sx, uOff, vOff };
}

export type Ao4 = number | readonly [number, number, number, number];

/**
 * Flat fan a, b, c (, d) in frame-local coordinates. `n` is the local normal the face must have
 * (ns, nt, nd); the winding is fixed to match. UVs are meters, continuous with the wall around the edges.
 */
function fanL(part: PartBuf, f: Frame, pts: readonly V3[], n: V3, ao: Ao4 | readonly number[]): void {
  const a = pts[0] as V3;
  const b = pts[1] as V3;
  const c = pts[2] as V3;
  const nx = n[0] * f.sx + n[2] * f.dx;
  const ny = n[1];
  const nz = n[0] * f.sz + n[2] * f.dz;
  const an = Math.abs(n[0]);
  const at = Math.abs(n[1]);
  const ad = Math.abs(n[2]);
  const i0 = part.vertexCount;
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i] as V3;
    const x = f.ox + p[0] * f.sx + p[2] * f.dx;
    const y = f.oy + p[1];
    const z = f.oz + p[0] * f.sz + p[2] * f.dz;
    let u: number;
    let v: number;
    if (ad >= an && ad >= at) {
      u = f.uOff + p[0];
      v = f.vOff + p[1];
    } else if (an >= at) {
      u = f.uOff + p[0] + Math.sign(n[0]) * p[2];
      v = f.vOff + p[1];
    } else {
      u = f.uOff + p[0];
      v = f.vOff + p[1] - p[2];
    }
    part.v(x, y, z, nx, ny, nz, u, v, typeof ao === 'number' ? ao : (ao[i] as number));
  }
  // Geometric normal of (a, b, c) in local space; s x t = d so local handedness equals world handedness.
  const ux = b[0] - a[0];
  const uy = b[1] - a[1];
  const uz = b[2] - a[2];
  const vx = c[0] - a[0];
  const vy = c[1] - a[1];
  const vz = c[2] - a[2];
  const gx = uy * vz - uz * vy;
  const gy = uz * vx - ux * vz;
  const gz = ux * vy - uy * vx;
  const quad = pts.length > 3;
  if (gx * n[0] + gy * n[1] + gz * n[2] >= 0) {
    part.tri(i0, i0 + 1, i0 + 2);
    if (quad) part.tri(i0, i0 + 2, i0 + 3);
  } else {
    part.tri(i0, i0 + 2, i0 + 1);
    if (quad) part.tri(i0, i0 + 3, i0 + 2);
  }
}

/** Quad a-b-c-d in frame-local coordinates, facing the local normal `n`. */
export function quadL(part: PartBuf, f: Frame, a: V3, b: V3, c: V3, d: V3, n: V3, ao: Ao4 = 1): void {
  fanL(part, f, [a, b, c, d], n, ao);
}

/** Triangle in frame-local coordinates, facing the local normal `n`. */
export function triL(part: PartBuf, f: Frame, a: V3, b: V3, c: V3, n: V3, ao: number | readonly [number, number, number] = 1): void {
  fanL(part, f, [a, b, c], n, ao);
}

export const FACE_FRONT = 1; // +d
export const FACE_BACK = 2; // -d
export const FACE_LEFT = 4; // -s
export const FACE_RIGHT = 8; // +s
export const FACE_TOP = 16; // +t
export const FACE_BOTTOM = 32; // -t
export const FACE_ALL = 63;
export const FACE_SIDES = FACE_FRONT | FACE_BACK | FACE_LEFT | FACE_RIGHT;

/**
 * Axis-aligned box in frame-local coordinates. `aoLo` / `aoHi` shade the vertices at t0 / t1;
 * the underside is darkened a little further.
 */
export function boxL(
  part: PartBuf,
  f: Frame,
  s0: number,
  s1: number,
  t0: number,
  t1: number,
  d0: number,
  d1: number,
  faces: number = FACE_ALL,
  aoLo = 1,
  aoHi = 1,
): void {
  if (s1 - s0 < 1e-5 || t1 - t0 < 1e-5 || d1 - d0 < 1e-5) return;
  const side: Ao4 = [aoLo, aoLo, aoHi, aoHi];
  if (faces & FACE_FRONT) quadL(part, f, [s0, t0, d1], [s1, t0, d1], [s1, t1, d1], [s0, t1, d1], [0, 0, 1], side);
  if (faces & FACE_BACK) quadL(part, f, [s1, t0, d0], [s0, t0, d0], [s0, t1, d0], [s1, t1, d0], [0, 0, -1], side);
  if (faces & FACE_LEFT) quadL(part, f, [s0, t0, d0], [s0, t0, d1], [s0, t1, d1], [s0, t1, d0], [-1, 0, 0], side);
  if (faces & FACE_RIGHT) quadL(part, f, [s1, t0, d1], [s1, t0, d0], [s1, t1, d0], [s1, t1, d1], [1, 0, 0], side);
  if (faces & FACE_TOP) quadL(part, f, [s0, t1, d1], [s1, t1, d1], [s1, t1, d0], [s0, t1, d0], [0, 1, 0], aoHi);
  if (faces & FACE_BOTTOM) quadL(part, f, [s0, t0, d0], [s1, t0, d0], [s1, t0, d1], [s0, t0, d1], [0, -1, 0], aoLo * 0.8);
}

// ---------- world-space emit ----------

/**
 * Triangle in world space with a flat normal. `up` is a direction the face must not face away
 * from (roof tops pass +Y, soffits -Y); the winding is fixed to match. UVs are planar in the
 * triangle's own plane, in meters, with u horizontal, so courses of shingles or tiles stay level.
 */
export function triW(part: PartBuf, a: V3, b: V3, c: V3, up: V3, ao: readonly [number, number, number] | number = 1, uvOff = 0): void {
  let nx = (b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]);
  let ny = (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]);
  let nz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  const l = Math.hypot(nx, ny, nz);
  // Slivers left by splitting roof triangles along folds have no area; same test as finish().
  const edge2 = Math.max(
    (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + (b[2] - a[2]) ** 2,
    (c[0] - a[0]) ** 2 + (c[1] - a[1]) ** 2 + (c[2] - a[2]) ** 2,
    (c[0] - b[0]) ** 2 + (c[1] - b[1]) ** 2 + (c[2] - b[2]) ** 2,
  );
  if (tooThin(l * l, edge2)) return;
  nx /= l;
  ny /= l;
  nz /= l;
  let flip = false;
  if (nx * up[0] + ny * up[1] + nz * up[2] < 0) {
    nx = -nx;
    ny = -ny;
    nz = -nz;
    flip = true;
  }
  // In-plane axes: tu horizontal, tv up the slope. A level face uses world x and -z.
  let tux: number;
  let tuz: number;
  const h = Math.hypot(nx, nz);
  if (h < 1e-4) {
    tux = 1;
    tuz = 0;
  } else {
    // horizontal direction in the plane: Y x N, sign fixed so u does not mirror between the two sides of a ridge
    tux = nz / h;
    tuz = -nx / h;
  }
  // tv = N x tu
  const tvx = ny * tuz - nz * 0;
  const tvy = nz * tux - nx * tuz;
  const tvz = nx * 0 - ny * tux;
  const i0 = part.vertexCount;
  const pts = [a, b, c];
  for (let i = 0; i < 3; i++) {
    const p = pts[i] as V3;
    const u = p[0] * tux + p[2] * tuz + uvOff;
    const v = p[0] * tvx + p[1] * tvy + p[2] * tvz;
    part.v(p[0], p[1], p[2], nx, ny, nz, u, v, typeof ao === 'number' ? ao : (ao[i] as number));
  }
  if (flip) part.tri(i0, i0 + 2, i0 + 1);
  else part.tri(i0, i0 + 1, i0 + 2);
}

/** World-space quad a-b-c-d (any consistent order around the face) facing `up`. */
export function quadW(part: PartBuf, a: V3, b: V3, c: V3, d: V3, up: V3, ao: readonly [number, number, number, number] | number = 1, uvOff = 0): void {
  if (typeof ao === 'number') {
    triW(part, a, b, c, up, ao, uvOff);
    triW(part, a, c, d, up, ao, uvOff);
  } else {
    triW(part, a, b, c, up, [ao[0], ao[1], ao[2]], uvOff);
    triW(part, a, c, d, up, [ao[0], ao[2], ao[3]], uvOff);
  }
}
