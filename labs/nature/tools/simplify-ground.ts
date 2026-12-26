/**
 * Merge what lies flat: fewer, bigger triangles for the ground, ahead of time (build-ground.ts, build-wear.ts).
 *
 * Every corner that stays is one that was there, so heights, kerbs, steps and the outlines between surfaces hold to `ERROR`. The
 * edges of a chunk are left alone, so neighbours keep meeting. Bumps smaller than that go: they are noise of the lidar.
 */
import { MeshoptSimplifier } from 'meshoptimizer';
import type { XZ } from '../../../shared/types';
import { NOT_WALKABLE, type GroundChunk, type GroundMesh } from '../../../src/nature/ground/mesh';

/** Meters. */
export const ERROR = 0.03;
/** What a full change of the normal's x or z, and of the lawn's edge band, count for, in meters. */
const WEIGHTS = [0.06, 0.06, 0.15];

function merge(c: GroundChunk, error: number, fixed: Uint8Array): GroundChunk {
  const n = c.positions.length / 3;
  const kind = new Int16Array(n).fill(-1);
  for (let t = 0; t < c.triSurf.length; t++) {
    for (let k = 0; k < 3; k++) {
      const v = c.indices[t * 3 + k]!;
      if (kind[v] !== -1 && kind[v] !== c.triSurf[t]) kind[v] = -2;
      else kind[v] = c.triSurf[t]!;
    }
  }
  const at = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    at[i * 3] = c.normals[i * 4]! / 127;
    at[i * 3 + 1] = c.normals[i * 4 + 2]! / 127;
    at[i * 3 + 2] = c.surf[i * 4 + 1]! / 255;
  }
  const lock = Uint8Array.from(kind, (k, i) => (k === -2 || fixed[i] ? 1 : 0));
  // near the origin of the chunk: floats of world meters are coarse
  const p = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) p[i * 3 + k] = c.positions[i * 3 + k]! - c.min[k]!;
  const [idx] = MeshoptSimplifier.simplifyWithAttributes(c.indices, p, 3, at, 3, WEIGHTS, lock, 0, error, ['LockBorder', 'ErrorAbsolute']);
  const used = new Int32Array(n).fill(-1);
  let m = 0;
  for (const v of idx) if (used[v] === -1) used[v] = m++;
  const out: GroundChunk = { ...c, positions: new Float32Array(m * 3), normals: new Int8Array(m * 4), surf: new Uint8Array(m * 4), indices: new Uint32Array(idx.length), triSurf: new Uint8Array(idx.length / 3), min: [...c.min], max: [...c.max] };
  for (let i = 0; i < n; i++) {
    const to = used[i]!;
    if (to < 0) continue;
    out.positions.set(c.positions.subarray(i * 3, i * 3 + 3), to * 3);
    out.normals.set(c.normals.subarray(i * 4, i * 4 + 4), to * 4);
    out.surf.set(c.surf.subarray(i * 4, i * 4 + 4), to * 4);
  }
  for (let t = 0; t < idx.length / 3; t++) {
    let k = -2;
    for (let q = 0; q < 3; q++) {
      const v = idx[t * 3 + q]!;
      out.indices[t * 3 + q] = used[v]!;
      if (kind[v]! >= 0) k = kind[v]!;
    }
    if (k < 0) throw new Error('a merged triangle has lost its surface');
    out.triSurf[t] = k;
  }
  return out;
}

/** Height of the faces people stand on, at the corners of `of`. NaN where a mesh has none (never, inside a chunk). */
function heights(mesh: GroundChunk, of: GroundChunk): Float32Array {
  const CELL = 4;
  const w = Math.ceil((of.max[0] - of.min[0]) / CELL) + 1;
  const bins = new Map<number, number[]>();
  const { positions: p, indices: q } = mesh;
  const cell = (v: number, k: 0 | 2): number => Math.max(0, Math.floor((p[v * 3 + k]! - of.min[k]!) / CELL));
  for (let t = 0; t < mesh.triSurf.length; t++) {
    if (mesh.triSurf[t] === NOT_WALKABLE) continue;
    const [a, b, c] = [q[t * 3]!, q[t * 3 + 1]!, q[t * 3 + 2]!];
    for (let j = Math.min(cell(a, 2), cell(b, 2), cell(c, 2)); j <= Math.max(cell(a, 2), cell(b, 2), cell(c, 2)); j++) {
      for (let i = Math.min(cell(a, 0), cell(b, 0), cell(c, 0)); i <= Math.max(cell(a, 0), cell(b, 0), cell(c, 0)); i++) {
        const key = j * w + i;
        const l = bins.get(key);
        if (l) l.push(t);
        else bins.set(key, [t]);
      }
    }
  }
  const n = of.positions.length / 3;
  const out = new Float32Array(n).fill(NaN);
  for (let v = 0; v < n; v++) {
    const x = of.positions[v * 3]!;
    const z = of.positions[v * 3 + 2]!;
    const y = of.positions[v * 3 + 1]!;
    let best = Infinity;
    for (const t of bins.get(Math.floor((z - of.min[2]) / CELL) * w + Math.floor((x - of.min[0]) / CELL)) ?? []) {
      const [a, b, c] = [q[t * 3]! * 3, q[t * 3 + 1]! * 3, q[t * 3 + 2]! * 3];
      const d = (p[b]! - p[a]!) * (p[c + 2]! - p[a + 2]!) - (p[c]! - p[a]!) * (p[b + 2]! - p[a + 2]!);
      if (Math.abs(d) < 1e-9) continue;
      const s = ((x - p[a]!) * (p[c + 2]! - p[a + 2]!) - (p[c]! - p[a]!) * (z - p[a + 2]!)) / d;
      const r = ((p[b]! - p[a]!) * (z - p[a + 2]!) - (x - p[a]!) * (p[b + 2]! - p[a + 2]!)) / d;
      if (s < -1e-4 || r < -1e-4 || s + r > 1.0001) continue;
      const h = p[a + 1]! + s * (p[b + 1]! - p[a + 1]!) + r * (p[c + 1]! - p[a + 1]!);
      // several levels meet at a kerb: the one nearest to where the corner was
      if (Math.abs(h - y) < Math.abs(best - y)) best = h;
    }
    if (best !== Infinity) out[v] = best;
  }
  return out;
}

/** `keep`: places whose heights must stay as they are (door sills, floors of the models). */
export async function simplifyChunk(c: GroundChunk, error = ERROR, keep: (x: number, z: number) => boolean = () => false): Promise<GroundChunk> {
  await MeshoptSimplifier.ready;
  const n = c.positions.length / 3;
  const fixed = new Uint8Array(n);
  for (let v = 0; v < n; v++) if (keep(c.positions[v * 3]!, c.positions[v * 3 + 2]!)) fixed[v] = 1;
  // The error the merging goes by is an average. Corners that ended up further off than `error` are put back.
  for (let round = 0; ; round++) {
    const out = merge(c, error, fixed);
    const now = heights(out, c);
    let bad = 0;
    for (let v = 0; v < n; v++) {
      if (c.surf[v * 4 + 2] !== 0 || fixed[v] || Math.abs(now[v]! - c.positions[v * 3 + 1]!) <= error) continue;
      fixed[v] = 1;
      bad++;
    }
    if (!bad || round === 8) return out;
  }
}

/** Heights that stay: round doors, along the edges of the models' floors and at the feet of props. */
export function keepAt(places: { x: number; z: number; r: number }[], lines: { a: XZ; b: XZ; r: number }[]): (x: number, z: number) => boolean {
  const CELL = 8;
  const bins = new Map<string, ((x: number, z: number) => boolean)[]>();
  const add = (x0: number, z0: number, x1: number, z1: number, f: (x: number, z: number) => boolean): void => {
    for (let i = Math.floor(x0 / CELL); i <= Math.floor(x1 / CELL); i++) {
      for (let j = Math.floor(z0 / CELL); j <= Math.floor(z1 / CELL); j++) {
        const l = bins.get(`${i},${j}`);
        if (l) l.push(f);
        else bins.set(`${i},${j}`, [f]);
      }
    }
  };
  for (const p of places) add(p.x - p.r, p.z - p.r, p.x + p.r, p.z + p.r, (x, z) => Math.hypot(x - p.x, z - p.z) < p.r);
  for (const { a, b, r } of lines) {
    const [dx, dz] = [b[0] - a[0], b[1] - a[1]];
    const l2 = dx * dx + dz * dz || 1;
    add(Math.min(a[0], b[0]) - r, Math.min(a[1], b[1]) - r, Math.max(a[0], b[0]) + r, Math.max(a[1], b[1]) + r, (x, z) => {
      const t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / l2));
      return Math.hypot(x - a[0] - dx * t, z - a[1] - dz * t) < r;
    });
  }
  return (x, z) => (bins.get(`${Math.floor(x / CELL)},${Math.floor(z / CELL)}`) ?? []).some((f) => f(x, z));
}

export async function simplifyMesh(mesh: GroundMesh, error = ERROR, keep?: (x: number, z: number) => boolean): Promise<GroundMesh> {
  const chunks: GroundChunk[] = [];
  const trianglesBySurf = new Uint32Array(mesh.trianglesBySurf.length);
  for (const c of mesh.chunks) {
    const s = await simplifyChunk(c, error, keep);
    for (const k of s.triSurf) trianglesBySurf[k]!++;
    chunks.push(s);
  }
  return { ...mesh, chunks, trianglesBySurf, triangles: chunks.reduce((n, c) => n + c.triSurf.length, 0), vertices: chunks.reduce((n, c) => n + c.positions.length / 3, 0) };
}
