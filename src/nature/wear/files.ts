/** Where the corner's ground detail lives, and the shape of its files. Pure, so tools and the game share it. */
import type { XZ } from '../../../shared/types';
import type { GroundIndexChunk } from '../ground/pack';

export const WEAR_DIR = 'data/nature/wear/';
export const WEAR_GROUND = `${WEAR_DIR}ground.json`;

/** ground.json: the ground chunks that replace the campus ones while the corner is on (labs/nature/tools/build-wear.ts). */
export interface WearGround {
  /** `source` of the campus ground it belongs to; with another one it is not used. */
  source: string;
  chunks: GroundIndexChunk[];
  /** Slabs pushed up by roots: outline, and the rise of the highest edge in meters. */
  lifts: { ring: XZ[]; rise: number }[];
}
