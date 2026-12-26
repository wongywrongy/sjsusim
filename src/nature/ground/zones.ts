/**
 * Places where the ground is known better than the 1 m terrain: finer heights, and lines where it breaks (steps, walls,
 * the edge of a terrace). A zone is an outline with its own heights; where two zones, or a zone and the terrain, meet at
 * different heights the mesh gets a vertical face (mesh.ts closeRims). Without zones the builder does what it always did.
 *
 * Only the bake uses this (labs/nature/tools/build-wear.ts).
 */
import type { Path64 } from 'clipper2-ts';
import type { Terrain } from '../terrain';
import type { Bounds } from './classify';
import type { FineBox } from './drape';
import type { SurfId } from './surfaces';

/** What the builder asks of a terrain. */
export type HeightField = Pick<Terrain, 'heightAt' | 'normalAt' | 'isFlat' | 'meta'>;

export interface HeightPatch {
  box: Bounds;
  heightAt(x: number, z: number): number;
  /** Does it count at this place? Missing: in the whole box. */
  covers?(x: number, z: number): boolean;
}

export interface ZonePath {
  /** Outline in integer millimeters, +Y north, as everything in partition.ts. */
  path: Path64;
  /** Surface class that replaces the mapped one inside the outline. */
  surf?: SurfId;
}

export interface Zone extends HeightPatch, ZonePath {
  name: string;
  normalAt: Terrain['normalAt'];
}

export interface Zones {
  /** The terrain outside every zone. */
  terrain: HeightField;
  /** In priority order: where two overlap the first one counts. */
  zones: Zone[];
  /** How finely the place is meshed. */
  fine: FineBox;
}
