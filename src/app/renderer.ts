/**
 * The WebGL2 renderer: sRGB output, filmic tone mapping, soft shadow maps, and the numbers in `window.__stats`.
 */
import { ACESFilmicToneMapping, PCFShadowMap, type PerspectiveCamera, SRGBColorSpace, WebGLRenderer } from 'three';
import type { QualitySettings } from './context';

// A type alias, not an interface, so it fits `window.__stats: Record<string, unknown>` (see start.ts).
export type RenderStats = {
  /** Draw calls and triangles of the last frame, shadow passes included. */
  calls: number;
  triangles: number;
  points: number;
  lines: number;
  /** Live GPU resources. */
  geometries: number;
  textures: number;
  programs: number;
  /** Frames rendered so far. */
  frame: number;
  /** Drawing buffer size in pixels and the pixel ratio in use. */
  width: number;
  height: number;
  pixelRatio: number;
  /** Share of that width and height the scene is drawn with, 1 = all of it (resolution.ts). */
  scale: number;
  quality: string;
  /** Filled in by the app: what is in the world. */
  world?: Record<string, unknown>;
  /** Each system: init time in ms, or the error that stopped it. */
  systems?: Record<string, number | string>;
  /** What runs in each slot of the default list: the real system's id, or "stand-in (why)" / "nothing (why)". */
  slots?: Record<string, string>;
  /** Milliseconds from opening the page: the world's data loaded, and the moment the player could press start. */
  start?: { dataMs: number; walkableMs: number };
};

export function createRenderer(canvas: HTMLCanvasElement, settings: QualitySettings): WebGLRenderer {
  // three.js r188's WebGLRenderer is WebGL2 only; it throws if the browser can't give it a context.
  const renderer = new WebGLRenderer({ canvas, antialias: settings.antialias, alpha: false, stencil: false, powerPreference: 'high-performance' });
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.toneMapping = ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1;
  renderer.shadowMap.enabled = settings.shadows;
  renderer.shadowMap.type = PCFShadowMap; // filtered and soft in r188; PCFSoftShadowMap was removed
  // Count the whole frame (shadow passes too): reset by hand once per frame instead of once per render() call.
  renderer.info.autoReset = false;
  return renderer;
}

/** Fit the drawing buffer to the canvas' CSS size, staying under the quality level's pixel budget. `scale`: a share of that size. */
export function fitRenderer(renderer: WebGLRenderer, camera: PerspectiveCamera, settings: QualitySettings, scale = 1): void {
  const canvas = renderer.domElement;
  const w = Math.max(1, canvas.clientWidth || window.innerWidth);
  const h = Math.max(1, canvas.clientHeight || window.innerHeight);
  const ratio = Math.min(window.devicePixelRatio || 1, Math.sqrt(settings.maxPixels / (w * h)));
  renderer.setPixelRatio(Math.max(0.5, ratio) * scale);
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}

export function readStats(renderer: WebGLRenderer, stats: RenderStats, frame: number, quality: string): RenderStats {
  const info = renderer.info;
  stats.calls = info.render.calls;
  stats.triangles = info.render.triangles;
  stats.points = info.render.points;
  stats.lines = info.render.lines;
  stats.geometries = info.memory.geometries;
  stats.textures = info.memory.textures;
  stats.programs = info.programs?.length ?? 0;
  stats.frame = frame;
  stats.width = renderer.domElement.width;
  stats.height = renderer.domElement.height;
  stats.pixelRatio = Math.round(renderer.getPixelRatio() * 1000) / 1000;
  stats.quality = quality;
  return stats;
}

export function emptyStats(): RenderStats {
  return { calls: 0, triangles: 0, points: 0, lines: 0, geometries: 0, textures: 0, programs: 0, frame: 0, width: 0, height: 0, pixelRatio: 1, scale: 1, quality: '' };
}
