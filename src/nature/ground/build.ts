/**
 * One call from data to ground meshes. Pure (no three.js): used by the game system, by a worker
 * if the app wants one, by the tests and by the report tool.
 */
import type { Terrain } from '../terrain';
import { classify, DEFAULT_GROUND_OPTIONS, type Classified, type GroundInput, type GroundOptions } from './classify';
import { DEFAULT_DRAPE, groundCells, type DrapeOptions } from './drape';
import { buildGroundMesh, DEFAULT_MESH_OPTIONS, type GroundMesh } from './mesh';
import { partition, type Partition } from './partition';

export interface GroundBuild {
  mesh: GroundMesh;
  classified: Classified;
  partition: Partition;
  /** The terrain the ground was draped over: the one given, blurred by `smooth`. Height queries use this one. */
  terrain: Terrain;
  /** Drape cells used, and the terrain tolerance in meters that met the cell budget. */
  cells: number;
  tolerance: number;
  /** Milliseconds per stage. */
  timing: { classify: number; partition: number; mesh: number };
}

export interface BuildOptions {
  ground?: Partial<GroundOptions>;
  drape?: Partial<DrapeOptions>;
  minStepRise?: number;
  /** Blur the terrain to about this many meters before draping (see Terrain.smoothed). 0 keeps it as given. */
  smooth?: number;
}

/**
 * How far the lidar grid is blurred before the ground is draped over it. At 3.5 m the curbs and kerbside
 * clutter in the grid are gone and the drape needs a tenth of the triangles; slopes, mounds and dips stay.
 */
export const DEFAULT_SMOOTH = 3.5;

const now = (): number => (typeof performance !== 'undefined' ? performance.now() : Date.now());

export function buildGround(input: GroundInput, given: Terrain, options: BuildOptions = {}): GroundBuild {
  const drape = { ...DEFAULT_DRAPE, ...options.drape };
  const t0 = now();
  const terrain = given.smoothed(options.smooth ?? DEFAULT_SMOOTH);
  const classified = classify(input, { ...DEFAULT_GROUND_OPTIONS, ...options.ground });
  const t1 = now();
  const { cells, tolerance } = groundCells(terrain, input.bounds, drape);
  const part = partition(classified, cells, drape.chunkSize, input.bounds);
  const t2 = now();
  const built = buildGroundMesh(part, classified.steps, terrain, input.bounds, {
    chunkSize: drape.chunkSize,
    minStepRise: options.minStepRise ?? DEFAULT_MESH_OPTIONS.minStepRise,
  });
  const t3 = now();
  return { mesh: built, classified, partition: part, terrain, cells: cells.length, tolerance, timing: { classify: t1 - t0, partition: t2 - t1, mesh: t3 - t2 } };
}
