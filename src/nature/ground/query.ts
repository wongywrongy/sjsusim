/**
 * What is under a point: the height of the ground mesh itself (not of the terrain grid), the
 * surface class and the lawn edge weight. Exact to the triangle, so feet, trunks and bench legs
 * meet the drawn ground on curbs, lowered streets and steps.
 *
 * Each chunk gets a grid of bins listing the walkable triangles that touch them. Bins are built
 * the first time a chunk is asked about.
 */
import type { Terrain } from '../terrain';
import { chunkCounts } from './drape';
import { NOT_WALKABLE, type GroundChunk, type GroundMesh } from './mesh';
import type { SurfId } from './surfaces';

export interface GroundHit {
  y: number;
  surf: SurfId;
  /** Lawn edge weight 0..1 (1 away from lawn edges and on every other surface). */
  weight: number;
  /** Upward unit normal of the triangle. */
  nx: number;
  ny: number;
  nz: number;
}

/** One walkable triangle of the drawn ground, as forEachTriangle() hands it out. The object is reused: copy what you keep. */
export interface GroundTri {
  surf: SurfId;
  ax: number;
  ay: number;
  az: number;
  /** Lawn edge weight 0..1 at each corner (see GroundHit.weight). */
  wa: number;
  bx: number;
  by: number;
  bz: number;
  wb: number;
  cx: number;
  cy: number;
  cz: number;
  wc: number;
}

const BIN = 4;

interface ChunkIndex {
  chunk: GroundChunk;
  x0: number;
  z0: number;
  n: number;
  /** CSR: triangles of bin b are list[start[b] .. start[b + 1]). */
  start: Uint32Array;
  list: Uint32Array;
  /** Per triangle: the number of the forEachTriangle() call that last handed it out. */
  seen: Uint32Array | null;
}

function triangleTouchesBox(ax: number, az: number, bx: number, bz: number, cx: number, cz: number, x0: number, z0: number, x1: number, z1: number): boolean {
  if (Math.max(ax, bx, cx) < x0 || Math.min(ax, bx, cx) > x1 || Math.max(az, bz, cz) < z0 || Math.min(az, bz, cz) > z1) return false;
  // separating axis on each triangle edge: all four box corners strictly outside
  const outside = (px: number, pz: number, qx: number, qz: number, rx: number, rz: number): boolean => {
    const ex = qx - px;
    const ez = qz - pz;
    // side of the third vertex
    const s = ex * (rz - pz) - ez * (rx - px);
    const sign = s >= 0 ? 1 : -1;
    const f = (x: number, z: number): number => (ex * (z - pz) - ez * (x - px)) * sign;
    return f(x0, z0) < 0 && f(x1, z0) < 0 && f(x0, z1) < 0 && f(x1, z1) < 0;
  };
  return !(outside(ax, az, bx, bz, cx, cz) || outside(bx, bz, cx, cz, ax, az) || outside(cx, cz, ax, az, bx, bz));
}

function indexChunk(chunk: GroundChunk, x0: number, z0: number, size: number): ChunkIndex {
  const n = Math.max(1, Math.ceil(size / BIN));
  const p = chunk.positions;
  const idx = chunk.indices;
  const tris = idx.length / 3;
  const counts = new Uint32Array(n * n + 1);
  const visit = (emit: (bin: number, t: number) => void): void => {
    for (let t = 0; t < tris; t++) {
      if (chunk.triSurf[t] === NOT_WALKABLE) continue;
      const a = idx[t * 3]! * 3;
      const b = idx[t * 3 + 1]! * 3;
      const c = idx[t * 3 + 2]! * 3;
      const ax = p[a]!;
      const az = p[a + 2]!;
      const bx = p[b]!;
      const bz = p[b + 2]!;
      const cx = p[c]!;
      const cz = p[c + 2]!;
      const i0 = Math.max(0, Math.floor((Math.min(ax, bx, cx) - x0) / BIN));
      const i1 = Math.min(n - 1, Math.floor((Math.max(ax, bx, cx) - x0) / BIN));
      const j0 = Math.max(0, Math.floor((Math.min(az, bz, cz) - z0) / BIN));
      const j1 = Math.min(n - 1, Math.floor((Math.max(az, bz, cz) - z0) / BIN));
      for (let j = j0; j <= j1; j++) {
        for (let i = i0; i <= i1; i++) {
          const bx0 = x0 + i * BIN;
          const bz0 = z0 + j * BIN;
          if (triangleTouchesBox(ax, az, bx, bz, cx, cz, bx0 - 1e-3, bz0 - 1e-3, bx0 + BIN + 1e-3, bz0 + BIN + 1e-3)) emit(j * n + i, t);
        }
      }
    }
  };
  visit((bin) => {
    counts[bin + 1]!++;
  });
  for (let i = 0; i < n * n; i++) counts[i + 1]! += counts[i]!;
  const list = new Uint32Array(counts[n * n]!);
  const fill = counts.slice(0, n * n);
  visit((bin, t) => {
    list[fill[bin]!++] = t;
  });
  return { chunk, x0, z0, n, start: counts, list, seen: null };
}

export class GroundQuery {
  private readonly byKey = new Map<number, GroundChunk>();
  private readonly indexed = new Map<number, ChunkIndex>();
  private readonly nx: number;
  private readonly nz: number;
  private readonly scratch: GroundHit = { y: 0, surf: 0, weight: 1, nx: 0, ny: 1, nz: 0 };
  private readonly tri: GroundTri = { surf: 0, ax: 0, ay: 0, az: 0, wa: 1, bx: 0, by: 0, bz: 0, wb: 1, cx: 0, cy: 0, cz: 0, wc: 1 };
  private stamp = 0;

  constructor(
    readonly mesh: GroundMesh,
    readonly terrain: Terrain,
  ) {
    const { nx, nz } = chunkCounts(mesh.bounds, mesh.chunkSize);
    this.nx = nx;
    this.nz = nz;
    for (const c of mesh.chunks) this.byKey.set(c.iz * nx + c.ix, c);
  }

  /** Bytes held by the bins built so far. */
  get indexBytes(): number {
    let b = 0;
    for (const i of this.indexed.values()) b += i.start.byteLength + i.list.byteLength;
    return b;
  }

  /** Height of the ground surface at (x, z) in meters. Outside the mesh: the terrain height. */
  heightAt(x: number, z: number): number {
    return this.sample(x, z, this.scratch) ? this.scratch.y : this.terrain.heightAt(x, z);
  }

  /** The bins of chunk (ix, iz), built on first use. Null where the mesh has no chunk. */
  private indexOf(ix: number, iz: number): ChunkIndex | null {
    if (ix < 0 || iz < 0 || ix >= this.nx || iz >= this.nz) return null;
    const key = iz * this.nx + ix;
    let ci = this.indexed.get(key);
    if (!ci) {
      const chunk = this.byKey.get(key);
      if (!chunk) return null;
      const { bounds, chunkSize } = this.mesh;
      ci = indexChunk(chunk, bounds.minX + ix * chunkSize, bounds.minZ + iz * chunkSize, chunkSize);
      this.indexed.set(key, ci);
    }
    return ci;
  }

  /**
   * Every walkable triangle (any surface: test `t.surf`) that may touch the box, each exactly once.
   * Triangles are whole, not clipped to the box, and a few that only come near it are included.
   * `t` is one object that is overwritten for each triangle.
   */
  forEachTriangle(minX: number, minZ: number, maxX: number, maxZ: number, visit: (t: GroundTri) => void): void {
    const { bounds, chunkSize } = this.mesh;
    const stamp = ++this.stamp;
    const t = this.tri;
    const cx0 = Math.max(0, Math.floor((minX - bounds.minX) / chunkSize));
    const cx1 = Math.min(this.nx - 1, Math.floor((maxX - bounds.minX) / chunkSize));
    const cz0 = Math.max(0, Math.floor((minZ - bounds.minZ) / chunkSize));
    const cz1 = Math.min(this.nz - 1, Math.floor((maxZ - bounds.minZ) / chunkSize));
    for (let cz = cz0; cz <= cz1; cz++) {
      for (let cx = cx0; cx <= cx1; cx++) {
        const ci = this.indexOf(cx, cz);
        if (!ci) continue;
        const seen = (ci.seen ??= new Uint32Array(ci.chunk.triSurf.length));
        const p = ci.chunk.positions;
        const idx = ci.chunk.indices;
        const s = ci.chunk.surf;
        const i0 = Math.max(0, Math.floor((minX - ci.x0) / BIN));
        const i1 = Math.min(ci.n - 1, Math.floor((maxX - ci.x0) / BIN));
        const j0 = Math.max(0, Math.floor((minZ - ci.z0) / BIN));
        const j1 = Math.min(ci.n - 1, Math.floor((maxZ - ci.z0) / BIN));
        for (let j = j0; j <= j1; j++) {
          for (let i = i0; i <= i1; i++) {
            const bin = j * ci.n + i;
            for (let k = ci.start[bin]!; k < ci.start[bin + 1]!; k++) {
              const tri = ci.list[k]!;
              if (seen[tri] === stamp) continue;
              seen[tri] = stamp;
              const ia = idx[tri * 3]!;
              const ib = idx[tri * 3 + 1]!;
              const ic = idx[tri * 3 + 2]!;
              t.surf = ci.chunk.triSurf[tri]! as SurfId;
              t.ax = p[ia * 3]!;
              t.ay = p[ia * 3 + 1]!;
              t.az = p[ia * 3 + 2]!;
              t.wa = s[ia * 4 + 1]! / 255;
              t.bx = p[ib * 3]!;
              t.by = p[ib * 3 + 1]!;
              t.bz = p[ib * 3 + 2]!;
              t.wb = s[ib * 4 + 1]! / 255;
              t.cx = p[ic * 3]!;
              t.cy = p[ic * 3 + 1]!;
              t.cz = p[ic * 3 + 2]!;
              t.wc = s[ic * 4 + 1]! / 255;
              visit(t);
            }
          }
        }
      }
    }
  }

  /** Fills `out` and returns true when a ground triangle lies under the point. */
  sample(x: number, z: number, out: GroundHit): boolean {
    const { bounds, chunkSize } = this.mesh;
    const ix = Math.floor((x - bounds.minX) / chunkSize);
    const iz = Math.floor((z - bounds.minZ) / chunkSize);
    const ci = this.indexOf(ix, iz);
    if (!ci) return false;
    const bi = Math.min(ci.n - 1, Math.max(0, Math.floor((x - ci.x0) / BIN)));
    const bj = Math.min(ci.n - 1, Math.max(0, Math.floor((z - ci.z0) / BIN)));
    const bin = bj * ci.n + bi;
    const p = ci.chunk.positions;
    const idx = ci.chunk.indices;
    let found = false;
    let bestY = -Infinity;
    for (let k = ci.start[bin]!; k < ci.start[bin + 1]!; k++) {
      const t = ci.list[k]!;
      const ia = idx[t * 3]!;
      const ib = idx[t * 3 + 1]!;
      const ic = idx[t * 3 + 2]!;
      const ax = p[ia * 3]!;
      const az = p[ia * 3 + 2]!;
      const bx = p[ib * 3]!;
      const bz = p[ib * 3 + 2]!;
      const cx = p[ic * 3]!;
      const cz = p[ic * 3 + 2]!;
      const d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
      if (d === 0) continue;
      const u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d;
      const v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d;
      const w = 1 - u - v;
      const EPS = -1e-4;
      if (u < EPS || v < EPS || w < EPS) continue;
      const ay = p[ia * 3 + 1]!;
      const by = p[ib * 3 + 1]!;
      const cy = p[ic * 3 + 1]!;
      const y = u * ay + v * by + w * cy;
      if (y <= bestY) continue;
      bestY = y;
      found = true;
      const s = ci.chunk.surf;
      out.y = y;
      out.surf = ci.chunk.triSurf[t]! as SurfId;
      out.weight = (u * s[ia * 4 + 1]! + v * s[ib * 4 + 1]! + w * s[ic * 4 + 1]!) / 255;
      // face normal, pointing up
      const e1x = bx - ax;
      const e1y = by - ay;
      const e1z = bz - az;
      const e2x = cx - ax;
      const e2y = cy - ay;
      const e2z = cz - az;
      let nx = e1y * e2z - e1z * e2y;
      let ny = e1z * e2x - e1x * e2z;
      let nz = e1x * e2y - e1y * e2x;
      const len = Math.hypot(nx, ny, nz) || 1;
      if (ny < 0) {
        nx = -nx;
        ny = -ny;
        nz = -nz;
      }
      out.nx = nx / len;
      out.ny = ny / len;
      out.nz = nz / len;
    }
    return found;
  }
}
