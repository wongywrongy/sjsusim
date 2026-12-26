/**
 * Streaming lab: the game with the stream system in place of the stand-in buildings and models.
 *
 *   http://127.0.0.1:45170/labs/perf/            walk around; numbers in the corner
 *   ...?run=1&full=1                            the scripted run starts by itself; the report is in the console
 *   ...?quality=low&run=1&holes=1               at another quality level, checking for missing buildings
 *   ...?pose=12.5                               stand where the run is after 12.5 seconds
 *
 * To try what the campus doesn't need yet:
 *   ...?models=1       the finished landmark GLBs in the places of their buildings, before the manifest names them
 *   ...?ceiling=20     only 20 MB for generated buildings: the farthest ones must make room
 *   ...?region=300     regions come and go at 300 m, as if the world were much larger
 *   ...?tiles=0        no tile files: every building is made in the browser
 *
 * For scripts: `await window.__perf.run({ holes: true })` returns the report (recorder.ts). labs/perf/run.mjs does that.
 */
import type { Mesh } from 'three';
import type { GameContext, GameSystem } from '../../shared/types';
import type { AppContext } from '../../src/app/context';
import { startApp } from '../../src/app/start';
import { type StreamSettings, createStreamSystem } from '../../src/stream';
import { type MemoryReport, checkMemory } from './memory-check';
import { CAMPUS_RUN, Runner, SHORT_RUN } from './route';
import { type RunOptions, type RunReport, runRoute } from './recorder';

declare global {
  interface Window {
    __perf?: { run(options?: RunOptions): Promise<RunReport>; hideTile(id: string): void; memory(): Promise<MemoryReport> };
  }
}

const query = new URLSearchParams(location.search);
const hud = Object.assign(document.createElement('pre'), { id: 'perf-hud' });
hud.style.cssText = 'position:fixed;right:10px;top:8px;margin:0;padding:6px 8px;color:#fff;background:#0008;font:12px/1.35 ui-monospace,Consolas,monospace;pointer-events:none;z-index:5';
let note = '';
let shownAt = 0;
let hidden = '';

const panel: GameSystem = {
  id: 'perf-panel',
  init() {
    if (query.get('hud') !== '0') document.body.append(hud);
  },
  update(_dt, ctx) {
    // This system comes after the stream system, so it has the last word before the frame is drawn.
    // Meshes on their way to the GPU (nothing in their draw range yet) are left alone, or they would never arrive.
    if (hidden) {
      for (const o of ctx.scene.getObjectByName('placeholder:buildings')?.children ?? []) {
        if (o.name.startsWith(`${hidden}:`) && (o as Mesh).geometry.drawRange.count > 0) o.visible = false;
      }
    }
    const now = performance.now();
    if (now - shownAt < 250 || !window.__stream) return;
    shownAt = now;
    const { stats: s } = window.__stream;
    const r = window.__stats as { calls?: number; triangles?: number };
    hud.textContent =
      `${note}draw calls ${r.calls}   triangles ${(r.triangles ?? 0).toLocaleString('en-US')}\n` +
      `tiles full/light/far ${s.shown.join('/')}   waiting ${s.waiting}   fading ${s.fading}\n` +
      `building geometry ${s.geometryMB.toFixed(1)} MB   models ${(s.modelGeometryMB + s.modelTextureMB).toFixed(1)} MB\n` +
      `downloaded ${s.downloadedMB.toFixed(1)} MB in ${s.files} files   streaming ${s.workMs.toFixed(2)} ms`;
  },
};

/** Where the finished landmarks belong. The lead's overrides will put the same into the manifest. */
const LANDMARKS: Record<string, string> = {
  king_library: 'w25774796', student_union: 'w25774831', event_center: 'w25774723', clark_hall: 'w411542659', campus_village_a: 'w25774741', campus_village_c: 'w25774740',
};
function placeLandmarks(ctx: GameContext): void {
  const { assets } = ctx as AppContext;
  for (const [name, id] of Object.entries(LANDMARKS)) {
    const entry = ctx.manifest.buildings.find((b) => b.id === id);
    const path = `models/landmarks/${name}.glb`;
    const lod1Path = `models/landmarks/${name}_lod1.glb`;
    if (entry && !entry.model && assets.has(path)) entry.model = { path, ...(assets.has(lod1Path) ? { lod1Path } : {}) };
  }
}

function changedSettings(): Partial<StreamSettings> {
  const out: Partial<StreamSettings> = {};
  if (query.has('ceiling')) out.tileGeometry = Number(query.get('ceiling')) * 1e6;
  if (query.has('region')) {
    out.region = Number(query.get('region'));
    out.first = [Math.min(140, out.region), out.region];
  }
  return out;
}

const stream = createStreamSystem({ settings: changedSettings(), tiles: query.get('tiles') !== '0' });
const streaming: GameSystem = {
  id: stream.id,
  init(ctx) {
    if (query.has('models')) placeLandmarks(ctx);
    return stream.init(ctx);
  },
  update: (dt, ctx) => stream.update?.(dt, ctx),
  dispose: () => stream.dispose?.(),
};

const game = await startApp({ replace: { 'buildings-placeholder': streaming, models: null }, add: [panel] });

const run = async (options: RunOptions = {}): Promise<RunReport> => {
  const stream = window.__stream;
  if (!stream) throw new Error('the stream system did not start');
  const report = await runRoute(game, stream, options.full ? CAMPUS_RUN : SHORT_RUN, { ...options, onProgress: (t) => (note = `run ${t}\n`) });
  note = '';
  return report;
};

window.__perf = {
  run,
  /** Break something on purpose: keep a tile's own meshes invisible from now on. The hole check must notice. */
  hideTile(id) {
    hidden = id;
  },
  /** Walk in and out of a made-up interior, then leave the campus: is everything really freed? */
  memory: () => checkMemory(game, window.__stream!),
};

if (query.has('pose')) {
  const p = new Runner(CAMPUS_RUN).pose(Number(query.get('pose')));
  game.controller.flyTo(p.x, game.ctx.groundAt(p.x, p.z) + 1.7, p.z);
  game.controller.setView((p.yaw * Math.PI) / 180, 0);
}
if (query.has('run')) void run({ holes: query.has('holes'), full: query.has('full') }).then((r) => console.info('[perf]', JSON.stringify(r, null, 2)));
