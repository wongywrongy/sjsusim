/**
 * What the app shell hands to systems. `GameContext` (shared/types.ts) is the contract; `AppContext` is the same
 * object with the shell's extras on it. A system that wants an extra does `const app = ctx as AppContext`.
 */
import type { GameContext, QualityLevel } from '../../shared/types';
import type { Assets } from './assets';
import type { ViewParams } from './params';
import type { World } from './world';

export interface QualitySettings {
  level: QualityLevel;
  /** Upper limit on drawing-buffer pixels; the pixel ratio is lowered to fit. */
  maxPixels: number;
  antialias: boolean;
  shadows: boolean;
  /** Shadow map size per cascade. */
  shadowMapSize: number;
  /** Meters from the camera that receive sun shadows. */
  shadowDistance: number;
  /** Triangle budget for the stand-in terrain mesh. */
  terrainTriangles: number;
  /** Camera far plane in meters. */
  viewDistance: number;
  anisotropy: number;
}

/** Medium is the MacBook Air target at 1080p; low is for phones. Nothing here was tuned on the 4090's frame rate. */
export const QUALITY: Record<QualityLevel, QualitySettings> = {
  low: { level: 'low', maxPixels: 1280 * 720, antialias: false, shadows: true, shadowMapSize: 1024, shadowDistance: 120, terrainTriangles: 60_000, viewDistance: 1500, anisotropy: 2 },
  medium: { level: 'medium', maxPixels: 1920 * 1080, antialias: true, shadows: true, shadowMapSize: 2048, shadowDistance: 220, terrainTriangles: 200_000, viewDistance: 3000, anisotropy: 4 },
  high: { level: 'high', maxPixels: 2560 * 1440, antialias: true, shadows: true, shadowMapSize: 4096, shadowDistance: 350, terrainTriangles: 700_000, viewDistance: 4000, anisotropy: 8 },
};

export interface AppContext extends GameContext {
  /** Walls, ground heights and bounds as plain data. `world.collision.addWall()` is how a track adds a fence. */
  world: World;
  /** What exists under public/ and how to fetch it. */
  assets: Assets;
  settings: QualitySettings;
  params: ViewParams;
  /** Wrap a load that should finish before screenshots: `window.__ready` waits for every tracked promise. */
  track<T>(load: Promise<T>): Promise<T>;
}

/** Scene object names of the stand-ins, so the track that replaces one can find and remove it. */
export const PLACEHOLDER = {
  terrain: 'placeholder:terrain',
  buildings: 'placeholder:buildings',
  light: 'placeholder:light',
} as const;
