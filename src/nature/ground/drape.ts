/**
 * Where the ground needs vertices so that flat triangles follow the terrain.
 *
 * The world is cut into square chunks (one draw call each). A chunk whose terrain stays close to
 * a plane is one cell; otherwise it splits into four, down to `minCell`. Ground polygons are
 * clipped to these cells before triangulation, so no triangle is larger than its cell and every
 * triangle lies within twice the tolerance of the terrain (its corners are within the tolerance
 * of the cell's plane, and so is the terrain under it).
 * Flat terrain gives one cell per chunk and the fewest possible triangles.
 */
import type { Bounds } from './classify';
import type { HeightField, HeightPatch } from './zones';

export interface Cell {
  /** Chunk indices. */
  ix: number;
  iz: number;
  minX: number;
  minZ: number;
  maxX: number;
  maxZ: number;
}

export interface FineBox {
  box: Bounds;
  /** Smallest cell edge in meters inside the box. */
  minCell: number;
  /** Allowed gap in meters inside the box. Without it: the same as everywhere else. */
  tolerance?: number;
  /** Largest cell edge in meters inside the box. */
  maxCell?: number;
  /** The heights that count here instead of the terrain's (zones.ts): a cell must lie flat on each one it touches. */
  patches?: HeightPatch[];
  /** How closely those heights are looked at, in meters, and the gap allowed at a place. */
  sample?: number;
  toleranceAt?: (x: number, z: number) => number;
}

export interface DrapeOptions {
  /** Chunk edge in meters. */
  chunkSize: number;
  /** Allowed gap between a cell's plane and the terrain, in meters. */
  tolerance: number;
  /** Smallest cell edge in meters. */
  minCell: number;
  /**
   * Budget. When the terrain is rough enough to need more cells than this, the tolerance is
   * relaxed in steps until it fits: a noisy height map must not turn into a million triangles.
   */
  maxCells: number;
  /**
   * Places that are followed more closely than the rest (reshaped ground, the foot of a statue): a cell
   * that touches a box may split down to that box's cell size, and uses its tolerance if it gives one.
   */
  fine?: FineBox[];
}

/**
 * Chunks are 256 m so that the whole map is at most 25 draw calls (the ground's share is 15 to 60 a frame).
 * 0.15 m keeps every rise and dip a walker would notice on the blurred lidar terrain with about 8,000 cells
 * and as many again for 1 m cells along the edges of the landmarks' terrain patches (7 km of them), where the
 * mesh then is the terrain grid itself. The budget only stops a noisy height map from running away;
 * 0.03 m would need 50,000.
 */
export const DEFAULT_DRAPE: DrapeOptions = { chunkSize: 256, tolerance: 0.15, minCell: 3, maxCells: 40000 };

export interface DrapeCells {
  cells: Cell[];
  /** The tolerance that met the budget. */
  tolerance: number;
}

/** Is the terrain over the rectangle within `tol` of the least-squares plane through its corners? */
function planar(t: Pick<HeightField, 'heightAt'>, x0: number, z0: number, x1: number, z1: number, tol: number, cell: number): boolean {
  const h00 = t.heightAt(x0, z0);
  const h10 = t.heightAt(x1, z0);
  const h01 = t.heightAt(x0, z1);
  const h11 = t.heightAt(x1, z1);
  const mean = (h00 + h10 + h01 + h11) / 4;
  const gu = (h10 - h00 + h11 - h01) / 2;
  const gv = (h01 - h00 + h11 - h10) / 2;
  // the corners themselves must be near the plane (a twisted patch is not planar)
  if (Math.abs(h00 - (mean - gu / 2 - gv / 2)) > tol) return false;
  const size = Math.max(x1 - x0, z1 - z0);
  const n = Math.min(48, Math.max(2, Math.ceil(size / cell)));
  for (let j = 0; j <= n; j++) {
    const v = j / n;
    const z = z0 + (z1 - z0) * v;
    for (let i = 0; i <= n; i++) {
      const u = i / n;
      const plane = mean + gu * (u - 0.5) + gv * (v - 0.5);
      if (Math.abs(t.heightAt(x0 + (x1 - x0) * u, z) - plane) > tol) return false;
    }
  }
  return true;
}

/** The same for heights that count only in part of the rectangle, each place with its own tolerance: against the plane that fits best. */
function planarWhere(p: HeightPatch, x0: number, z0: number, x1: number, z1: number, cell: number, tolAt: (x: number, z: number) => number): boolean {
  const n = Math.min(48, Math.max(2, Math.ceil(Math.max(x1 - x0, z1 - z0) / cell)));
  const at: [number, number, number, number][] = [];
  let suu = 0;
  let suv = 0;
  let svv = 0;
  let suh = 0;
  let svh = 0;
  let mean = [0, 0, 0];
  for (let j = 0; j <= n; j++) {
    for (let i = 0; i <= n; i++) {
      const x = x0 + ((x1 - x0) * i) / n;
      const z = z0 + ((z1 - z0) * j) / n;
      if (p.covers && !p.covers(x, z)) continue;
      const h = p.heightAt(x, z);
      at.push([x, z, h, tolAt(x, z)]);
      mean = [mean[0]! + x, mean[1]! + z, mean[2]! + h];
    }
  }
  if (at.length < 4) return true;
  mean = mean.map((v) => v / at.length);
  for (const [x, z, h] of at) {
    const u = x - mean[0]!;
    const v = z - mean[1]!;
    suu += u * u;
    suv += u * v;
    svv += v * v;
    suh += u * (h - mean[2]!);
    svh += v * (h - mean[2]!);
  }
  const det = suu * svv - suv * suv;
  const gu = Math.abs(det) > 1e-9 ? (suh * svv - svh * suv) / det : 0;
  const gv = Math.abs(det) > 1e-9 ? (svh * suu - suh * suv) / det : 0;
  return at.every(([x, z, h, tol]) => Math.abs(h - mean[2]! - gu * (x - mean[0]!) - gv * (z - mean[1]!)) <= tol);
}

export function chunkCounts(bounds: Bounds, chunkSize: number): { nx: number; nz: number } {
  return {
    nx: Math.max(1, Math.ceil((bounds.maxX - bounds.minX) / chunkSize - 1e-9)),
    nz: Math.max(1, Math.ceil((bounds.maxZ - bounds.minZ) / chunkSize - 1e-9)),
  };
}

function cellsAt(terrain: HeightField, bounds: Bounds, opts: DrapeOptions, tolerance: number): Cell[] | null {
  const { nx, nz } = chunkCounts(bounds, opts.chunkSize);
  const flat = terrain.isFlat;
  const cells: Cell[] = [];
  let over = false;
  const fine = opts.fine && opts.fine.length ? opts.fine : null;
  const split = (ix: number, iz: number, x0: number, z0: number, x1: number, z1: number): void => {
    if (over) return;
    const size = Math.max(x1 - x0, z1 - z0);
    let tol = tolerance;
    let minCell = opts.minCell;
    let own: FineBox | null = null as FineBox | null;
    let big = false;
    if (fine) {
      for (const f of fine) {
        const b = f.box;
        if (x1 <= b.minX || x0 >= b.maxX || z1 <= b.minZ || z0 >= b.maxZ) continue;
        if (f.tolerance !== undefined) tol = Math.min(tol, f.tolerance);
        minCell = Math.min(minCell, f.minCell);
        if (f.maxCell !== undefined && size > f.maxCell) big = true;
        if (f.patches) own = f;
      }
    }
    const level = (): boolean => {
      if (!own?.patches) return planar(terrain, x0, z0, x1, z1, tol, terrain.meta.cell);
      for (const p of own.patches) {
        const xa = Math.max(x0, p.box.minX);
        const xb = Math.min(x1, p.box.maxX);
        const za = Math.max(z0, p.box.minZ);
        const zb = Math.min(z1, p.box.maxZ);
        if (xa < xb && za < zb && !planarWhere(p, xa, za, xb, zb, own.sample ?? terrain.meta.cell, own.toleranceAt ?? (() => tol))) return false;
      }
      return true;
    };
    if (flat || size / 2 < minCell || (!big && level())) {
      cells.push({ ix, iz, minX: x0, minZ: z0, maxX: x1, maxZ: z1 });
      if (cells.length > opts.maxCells) over = true;
      return;
    }
    const xm = (x0 + x1) / 2;
    const zm = (z0 + z1) / 2;
    split(ix, iz, x0, z0, xm, zm);
    split(ix, iz, xm, z0, x1, zm);
    split(ix, iz, x0, zm, xm, z1);
    split(ix, iz, xm, zm, x1, z1);
  };
  for (let iz = 0; iz < nz && !over; iz++) {
    for (let ix = 0; ix < nx && !over; ix++) {
      const x0 = bounds.minX + ix * opts.chunkSize;
      const z0 = bounds.minZ + iz * opts.chunkSize;
      split(ix, iz, x0, z0, Math.min(bounds.maxX, x0 + opts.chunkSize), Math.min(bounds.maxZ, z0 + opts.chunkSize));
    }
  }
  return over ? null : cells;
}

export function groundCells(terrain: HeightField, bounds: Bounds, opts: DrapeOptions = DEFAULT_DRAPE): DrapeCells {
  let tolerance = opts.tolerance;
  for (let attempt = 0; attempt < 24; attempt++) {
    const cells = cellsAt(terrain, bounds, opts, tolerance);
    if (cells) return { cells, tolerance };
    tolerance *= 1.5;
  }
  // Give up on following the terrain closely: one cell per chunk.
  const { nx, nz } = chunkCounts(bounds, opts.chunkSize);
  const cells: Cell[] = [];
  for (let iz = 0; iz < nz; iz++) {
    for (let ix = 0; ix < nx; ix++) {
      const x0 = bounds.minX + ix * opts.chunkSize;
      const z0 = bounds.minZ + iz * opts.chunkSize;
      cells.push({ ix, iz, minX: x0, minZ: z0, maxX: Math.min(bounds.maxX, x0 + opts.chunkSize), maxZ: Math.min(bounds.maxZ, z0 + opts.chunkSize) });
    }
  }
  return { cells, tolerance: Infinity };
}
