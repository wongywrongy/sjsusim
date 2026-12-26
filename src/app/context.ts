/**
 * What the app shell hands to systems. `GameContext` (shared/types.ts) is the contract; `AppContext` is the same
 * object with the shell's extras on it. A system that wants an extra does `const app = ctx as AppContext`.
 */
import type { GameContext, QualityLevel, WorldQuery } from '../../shared/types';
import type { Assets } from './assets';
import type { PlayerController } from '../player/controller';
import type { ViewParams } from './params';
import type { RenderScale } from './resolution';
import type { Preset, TextureTier } from './textures';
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

/** The fixed clock that step() runs on. One for the whole game, however many things step. */
export interface StepClock {
  /** Seconds per step: 1/60. */
  readonly dt: number;
  /** Steps run so far. Inside step() it already counts the one being run. */
  tick: number;
  /**
   * For update(): how far this frame is past the last step, 0 to 1. Draw what moves in steps at
   * previous + (current - previous) * alpha.
   */
  alpha: number;
}

export interface AppContext extends GameContext {
  /** Floors and walls for a body of any size. Always there in the game (optional only in the shared type). */
  query: WorldQuery;
  /** Walls, ground heights, bounds and the start point as plain data. `world.collision.addWall()` is how a track adds a fence. */
  world: World;
  clock: StepClock;
  /**
   * The player of this screen: `.state` is the plain data, `.input` the keys and the view. A vehicle joins it here.
   * Always there in the game; optional in the type so a lab page that builds a context of its own still compiles.
   */
  controller?: PlayerController;
  /** The one place the time of day is set. `ctx.time` (hours, night, sunDir) is right as soon as this returns. */
  setTime(hours: number): void;
  /** What exists under public/ and how to fetch it. */
  assets: Assets;
  settings: QualitySettings;
  /** Share of the pixel cap that the scene is drawn with right now (resolution.ts). Optional for lab pages with a context of their own. */
  renderScale?: RenderScale;
  params: ViewParams;
  /** What a track's textures may take on the graphics card right now (textures.ts). Optional for lab pages. */
  textures?: TextureTier;
  /** `max`: `quality` is medium, with textures up to 2 GB and up to 3 M triangles, at medium's draw calls. Changes with the menu. */
  preset?: Preset | null;
  /** Wrap a load that should finish before screenshots: `window.__ready` waits for every tracked promise. */
  track<T>(load: Promise<T>): Promise<T>;
}

/** Scene object names of the stand-ins, so the track that replaces one can find and remove it. */
export const PLACEHOLDER = {
  terrain: 'placeholder:terrain',
  buildings: 'placeholder:buildings',
  light: 'placeholder:light',
} as const;
