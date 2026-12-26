/**
 * One call from data to ground meshes. Pure (no three.js): used by the game system, by a worker
 * if the app wants one, by the tests and by the report tool.
 */
import type { KeepRegion, Terrain } from '../terrain';
import { classify, DEFAULT_GROUND_OPTIONS, type Bounds, type Classified, type GroundInput, type GroundOptions } from './classify';
import { DEFAULT_DRAPE, groundCells, type DrapeOptions, type FineBox } from './drape';
import { buildGroundMesh, DEFAULT_MESH_OPTIONS, type GroundMesh } from './mesh';
import { partition, type Partition } from './partition';
import type { Zones } from './zones';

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
  /**
   * Ground that is not blurred and is draped finely: the terrain patches of structures.json (pool beds,
   * sunken entrances) and the surroundings of hero props (the lawn at a statue's foot).
   */
  keep?: KeepRegion[];
  /** A place with finer heights and real breaks (steps, walls, kerbs): given the blurred terrain, returns what replaces it. */
  zones?: (terrain: Terrain) => Zones;
}

/**
 * How kept ground is draped. Around a prop: within 4 cm, with cells down to 1 m. At a terrain patch: cells down
 * to 1 m where the usual tolerance asks for them, which is along its edge, where the ground steps.
 */
const KEEP_DRAPE = { tolerance: 0.04, minCell: 1, margin: 1 };

function keepBoxes(keep: KeepRegion[]): FineBox[] {
  const boxes: FineBox[] = [];
  for (const k of keep) {
    if (k.ring) {
      const b: Bounds = { minX: Infinity, minZ: Infinity, maxX: -Infinity, maxZ: -Infinity };
      for (const [x, z] of k.ring) {
        b.minX = Math.min(b.minX, x);
        b.maxX = Math.max(b.maxX, x);
        b.minZ = Math.min(b.minZ, z);
        b.maxZ = Math.max(b.maxZ, z);
      }
      if (b.minX > b.maxX) continue;
      const m = KEEP_DRAPE.margin;
      boxes.push({ box: { minX: b.minX - m, minZ: b.minZ - m, maxX: b.maxX + m, maxZ: b.maxZ + m }, minCell: KEEP_DRAPE.minCell });
    } else if (k.x !== undefined && k.z !== undefined && k.radius !== undefined) {
      boxes.push({ box: { minX: k.x - k.radius, minZ: k.z - k.radius, maxX: k.x + k.radius, maxZ: k.z + k.radius }, minCell: KEEP_DRAPE.minCell, tolerance: KEEP_DRAPE.tolerance });
    }
  }
  return boxes;
}

/**
 * How far the lidar grid is blurred before the ground is draped over it. At 3.5 m the curbs and kerbside
 * clutter in the grid are gone and the drape needs a tenth of the triangles; slopes, mounds and dips stay.
 */
export const DEFAULT_SMOOTH = 3.5;

const now = (): number => (typeof performance !== 'undefined' ? performance.now() : Date.now());

export function buildGround(input: GroundInput, given: Terrain, options: BuildOptions = {}): GroundBuild {
  const keep = options.keep ?? [];
  const drape = { ...DEFAULT_DRAPE, ...options.drape };
  if (keep.length && !drape.fine) drape.fine = keepBoxes(keep);
  const t0 = now();
  const terrain = given.smoothed(options.smooth ?? DEFAULT_SMOOTH, keep);
  const classified = classify(input, { ...DEFAULT_GROUND_OPTIONS, ...options.ground });
  const t1 = now();
  const zoned = options.zones?.(terrain);
  if (zoned) drape.fine = [...(drape.fine ?? []), zoned.fine];
  const surface = zoned?.terrain ?? terrain;
  const { cells, tolerance } = groundCells(terrain, input.bounds, drape);
  const part = partition(classified, cells, drape.chunkSize, input.bounds, zoned?.zones);
  const t2 = now();
  const built = buildGroundMesh(part, classified.steps, surface, input.bounds, {
    chunkSize: drape.chunkSize,
    minStepRise: options.minStepRise ?? DEFAULT_MESH_OPTIONS.minStepRise,
  }, zoned?.zones);
  const t3 = now();
  return { mesh: built, classified, partition: part, terrain, cells: cells.length, tolerance, timing: { classify: t1 - t0, partition: t2 - t1, mesh: t3 - t2 } };
}
