/** Where the corner's ground detail lives, and the shape of its files. Pure, so tools and the game share it. */
import type { XZ } from '../../../shared/types';
import type { GroundIndexChunk } from '../ground/pack';

export const WEAR_DIR = 'data/nature/wear/';
export const WEAR_GROUND = `${WEAR_DIR}ground.json`;
/** How much each half meter is walked on: one byte a pixel of the ground's context map, deflated (labs/nature/tools/campus_wear.py). */
export const WEAR_LANES = `${WEAR_DIR}lanes.bin`;
/** Which mask tiles there are (labs/nature/tools/campus-pack.mjs). */
export const WEAR_CAMPUS = `${WEAR_DIR}campus.json`;

/** What lies about on them: marks.ts. */
export const WEAR_MARKS = `${WEAR_DIR}marks.bin`;

/** The wear outside the corner. `?wear=0` shows the campus without it. */
export const wearOn: boolean = typeof location === 'undefined' || new URLSearchParams(location.search).get('wear') !== '0';

/** ground.json: the ground chunks that replace the campus ones while the corner is on (labs/nature/tools/build-wear.ts). */
export interface WearGround {
  /** `source` of the campus ground it belongs to; with another one it is not used. */
  source: string;
  chunks: GroundIndexChunk[];
  /** Slabs pushed up by roots: outline, and the rise of the highest edge in meters. */
  lifts: { ring: XZ[]; rise: number }[];
}
