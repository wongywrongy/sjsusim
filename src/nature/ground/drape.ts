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
import type { Terrain } from '../terrain';
import type { Bounds } from './classify';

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
function planar(t: Terrain, x0: number, z0: number, x1: number, z1: number, tol: number): boolean {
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
  const n = Math.min(48, Math.max(2, Math.ceil(size / t.meta.cell)));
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

export function chunkCounts(bounds: Bounds, chunkSize: number): { nx: number; nz: number } {
  return {
    nx: Math.max(1, Math.ceil((bounds.maxX - bounds.minX) / chunkSize - 1e-9)),
    nz: Math.max(1, Math.ceil((bounds.maxZ - bounds.minZ) / chunkSize - 1e-9)),
  };
}

function cellsAt(terrain: Terrain, bounds: Bounds, opts: DrapeOptions, tolerance: number): Cell[] | null {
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
    if (fine) {
      for (const f of fine) {
        const b = f.box;
        if (x1 <= b.minX || x0 >= b.maxX || z1 <= b.minZ || z0 >= b.maxZ) continue;
        if (f.tolerance !== undefined) tol = Math.min(tol, f.tolerance);
        minCell = Math.min(minCell, f.minCell);
      }
    }
    if (flat || size / 2 < minCell || planar(terrain, x0, z0, x1, z1, tol)) {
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

export function groundCells(terrain: Terrain, bounds: Bounds, opts: DrapeOptions = DEFAULT_DRAPE): DrapeCells {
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
