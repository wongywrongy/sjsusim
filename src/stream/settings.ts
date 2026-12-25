/**
 * Streaming settings per quality level. The ceilings repeat this track's and the landmarks' share in
 * tools/assets/budgets.json; settings.test.ts fails if the two drift apart.
 */
import type { QualityLevel } from '../../shared/types';

export interface StreamSettings {
  /** A tile is drawn at lod 0 while the camera is within this many meters of its buildings... */
  near: number;
  /** ...at lod 1 within this many, and from the far file beyond. Tall buildings keep lod 1 for longer (see `midOf`). */
  mid: number;
  /** A region's buildings appear, at their simplest, within this many meters: near the camera's far plane. */
  region: number;
  /** On screen in full before the player can walk: tiles, models and zones within the first number, regions within the second. */
  first: [number, number];
  /** Look this many seconds ahead along the way the player is moving. */
  lookAhead: number;
  /** Parallel downloads. */
  downloads: number;
  /** Main-thread time per frame for creating and uploading what has arrived. */
  mainThreadMs: number;
  /**
   * Bytes handed to the GPU per frame, on average. A tile chunk (up to 2.5 MB) or a picture (22 MB at 2048 px without
   * KTX2) always goes in one piece; the frames after it then get less.
   */
  uploadBytes: number;
  /** Ceilings in bytes. The far files count toward the first; interiors and other zones toward the other two. */
  tileGeometry: number;
  modelGeometry: number;
  modelTextures: number;
  /** Seconds a change of detail takes to fade over. */
  fade: number;
  /**
   * Widest sun-shadow view, in meters, in which a tile casts with the level it is drawn at. Wider views have texels
   * the size of a brick or a window frame, so there the next coarser level casts instead: same outline, a tenth of
   * the triangles. [while at lod 0, while at lod 1]
   */
  shadowWidth: [number, number];
}

const MB = 1e6;

export const SETTINGS: Readonly<Record<QualityLevel, StreamSettings>> = {
  low: { near: 32, mid: 130, region: 1300, first: [90, 700], lookAhead: 3, downloads: 4, mainThreadMs: 2, uploadBytes: 0.8 * MB, tileGeometry: 30 * MB, modelGeometry: 14 * MB, modelTextures: 33 * MB, fade: 0.35, shadowWidth: [0, 150] },
  medium: { near: 64, mid: 260, region: 2500, first: [140, 1000], lookAhead: 3, downloads: 6, mainThreadMs: 2, uploadBytes: 1.6 * MB, tileGeometry: 75 * MB, modelGeometry: 38 * MB, modelTextures: 120 * MB, fade: 0.35, shadowWidth: [200, 200] },
  high: { near: 110, mid: 450, region: 3500, first: [200, 1500], lookAhead: 3, downloads: 8, mainThreadMs: 3, uploadBytes: 3 * MB, tileGeometry: 170 * MB, modelGeometry: 85 * MB, modelTextures: 280 * MB, fade: 0.35, shadowWidth: [400, 400] },
};

/** Up to twice the distance for a tile whose buildings are tall: a tower is seen over the roofs in front of it. */
export const midOf = (mid: number, height: number): number => mid * (1 + Math.max(0, Math.min(1, (height - 15) / 60)));
