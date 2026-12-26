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
  /** Hand-made models show their full version within the distance they ask for, times the first, but at least within the second. */
  modelNear: [number, number];
  /** Load full detail this many meters before it is shown: [tiles, hand-made models]. It waits in memory, undrawn. */
  early: [number, number];
  /** On screen before the player can walk: hand-made models within this many meters in full (a quarter of that behind the player), further ones light. */
  firstFull: number;
  /** Light versions of hand-made models get their sharp pictures within this many meters; beyond, a pixel covers more than the small ones hold. */
  sharpLight: number;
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
  low: { near: 32, mid: 130, region: 1300, modelNear: [1, 0], early: [10, 10], firstFull: 0, sharpLight: 200, first: [90, 700], lookAhead: 3, downloads: 4, mainThreadMs: 2, uploadBytes: 0.8 * MB, tileGeometry: 30 * MB, modelGeometry: 14 * MB, modelTextures: 33 * MB, fade: 0.35, shadowWidth: [0, 150] },
  medium: { near: 64, mid: 260, region: 2500, modelNear: [1, 50], early: [40, 100], firstFull: 60, sharpLight: 350, first: [140, 1000], lookAhead: 3, downloads: 8, mainThreadMs: 2, uploadBytes: 2.5 * MB, tileGeometry: 90 * MB, modelGeometry: 55 * MB, modelTextures: 230 * MB, fade: 0.35, shadowWidth: [200, 200] },
  high: { near: 150, mid: 600, region: 3500, modelNear: [1.5, 80], early: [80, 200], firstFull: 120, sharpLight: 800, first: [250, 1500], lookAhead: 3, downloads: 12, mainThreadMs: 3, uploadBytes: 6 * MB, tileGeometry: 300 * MB, modelGeometry: 200 * MB, modelTextures: 1000 * MB, fade: 0.35, shadowWidth: [400, 400] },
};

/** Up to twice the distance for a tile whose buildings are tall: a tower is seen over the roofs in front of it. */
export const midOf = (mid: number, height: number): number => mid * (1 + Math.max(0, Math.min(1, (height - 15) / 60)));
