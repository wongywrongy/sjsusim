/** Drives the camera along the route and writes down what every frame cost. */
import type { Game } from '../../src/app/start';
import type { StreamHandle } from '../../src/stream';
import { HoleCheck } from './holes';
import { type Route, Runner, clearance } from './route';

export interface Spread {
  median: number;
  p95: number;
  p99: number;
  max: number;
}

export interface RunReport {
  quality: string;
  size: string;
  seconds: number;
  meters: number;
  /** The closest the route comes to a building of the manifest. */
  closest: { meters: number; id: string };
  frames: number;
  /** Milliseconds between frames. On the 4090 this says nothing about a laptop; long ones do show main-thread stalls. */
  interval: Spread;
  /** Main-thread milliseconds per frame, from the start of the frame until everything is handed to the GPU. */
  main: Spread;
  /** Of that, the streaming system. */
  streaming: Spread;
  /** The slowest frame: when, where, and what was going on. */
  worst: { at: number; x: number; z: number; interval: number; main: number; streaming: number; uploadMB: number }[];
  /** Main-thread tasks over 50 ms during the run, which is what a player feels as a stutter. */
  longTasks: number[];
  calls: Spread;
  triangles: Spread;
  /** The generated buildings' own part of these, from stops along the way: drawn with and without them. */
  own: { calls: Spread; triangles: Spread };
  geometryMB: Spread;
  modelMB: Spread;
  uploadMBPerFrame: Spread;
  downloadedMB: number;
  files: number;
  dropped: number;
  cancelled: number;
  failed: number;
  /** How long tiles near the player showed less detail than their distance asks for. */
  late: { withinMeters: number; tileSeconds: number; longest: number; longestId: string; shareOfTime: number }[];
  /** Hand-made models that have a full version and were near the player without showing it. */
  models: { withinMeters: number; passed: number; seconds: number; longest: number; longestId: string }[];
  /** Models drawn as a plain block at any distance: seconds, summed over all of them. */
  plainSeconds: number;
  /** Who draws what in the frame with the most triangles: "pass group" -> draws and triangles. */
  heaviest: { at: number; calls: number; triangles: number; by: { what: string; calls: number; triangles: number }[] };
  /** Single draws that blocked the main thread, nearly always for a program that was not compiled ahead. */
  slowDraws: { at: number; ms: number; what: string }[];
  /** Present if the run checked for holes. */
  holes?: { checks: number; rays: number; through: number; buildingsChecked: number; missing: { at: number; id: string; distance: number }[] };
}

export interface RunOptions {
  /** The whole minute, for numbers that get reported. Otherwise seven seconds. */
  full?: boolean;
  /** Never faster than this many m/s. The route is faster than any player on purpose; 7 is a runner. */
  limit?: number;
  /** Compare the picture with the manifest every few frames. This slows frames down, so time them in another run. */
  holes?: boolean;
  /** Meters around the player for the hole check. */
  radius?: number;
  onProgress?: (text: string) => void;
}

const DEG = Math.PI / 180;
const EYE = 1.7;
const round = (v: number, d = 1): number => Math.round(v * 10 ** d) / 10 ** d;

export function spread(values: number[], digits = 1): Spread {
  const v = [...values].sort((a, b) => a - b);
  const q = (p: number): number => round(v[Math.min(v.length - 1, Math.floor(p * v.length))] ?? 0, digits);
  return { median: q(0.5), p95: q(0.95), p99: q(0.99), max: round(v.at(-1) ?? 0, digits) };
}

type Draws = Map<string, { calls: number; triangles: number }>;

/** Looks over the renderer's shoulder: every draw of a frame by pass and top-level group, and the ones that take long. */
class Spy {
  frame: Draws = new Map();
  slow: { ms: number; what: string }[] = [];
  private readonly names = new WeakMap<object, [top: string, full: string]>();
  private readonly undo: () => void;

  constructor({ renderer, scene }: Game['ctx']) {
    const was = renderer.renderBufferDirect;
    const { render } = renderer.info;
    const spy = this;
    renderer.renderBufferDirect = function (camera, inScene, geometry, material, object, group) {
      const [calls, triangles, t0] = [render.calls, render.triangles, performance.now()];
      was.call(this, camera, inScene, geometry, material, object, group);
      const ms = performance.now() - t0;
      let name = spy.names.get(object);
      if (!name) {
        const path: string[] = [];
        for (let o: typeof object | null = object; o && o !== scene; o = o.parent) path.unshift(o.name || o.type);
        spy.names.set(object, (name = [path[0] ?? '?', path.join(' > ')]));
      }
      const pass = (inScene as unknown) === null ? 'shadow' : 'main';
      const key = `${pass} ${name[0]}`;
      const sum = spy.frame.get(key) ?? { calls: 0, triangles: 0 };
      sum.calls += render.calls - calls;
      sum.triangles += render.triangles - triangles;
      spy.frame.set(key, sum);
      if (ms > 30) spy.slow.push({ ms: round(ms, 0), what: `${pass} ${name[1]} [${material.name || material.type}]` });
    };
    this.undo = () => (renderer.renderBufferDirect = was);
  }

  next(): { draws: Draws; slow: Spy['slow'] } {
    const out = { draws: this.frame, slow: this.slow };
    this.frame = new Map();
    this.slow = [];
    return out;
  }

  stop(): void {
    this.undo();
  }
}

/** Within the first, a hand-made model must never show its light version (medium and high). */
const RINGS = [40, 100];

async function countOwn(game: Game, runner: Runner, place: (t: number) => void, stops: number): Promise<RunReport['own']> {
  const { renderer, scene, camera } = game.ctx;
  const buildings = scene.getObjectByName('placeholder:buildings');
  const calls: number[] = [];
  const triangles: number[] = [];
  const frame = (): Promise<unknown> => new Promise((r) => requestAnimationFrame(r));
  const count = (): { calls: number; triangles: number } => {
    renderer.info.reset();
    renderer.render(scene, camera);
    return { calls: renderer.info.render.calls, triangles: renderer.info.render.triangles };
  };
  for (let i = 0; buildings && i < stops; i++) {
    place((runner.duration * i) / (stops - 1));
    for (let k = 0; k < 4; k++) await frame();
    for (const t0 = performance.now(); game.busy() && performance.now() - t0 < 3000; ) await frame();
    const all = count();
    buildings.visible = false;
    const rest = count();
    buildings.visible = true;
    calls.push(all.calls - rest.calls);
    triangles.push(all.triangles - rest.triangles);
  }
  return { calls: spread(calls, 0), triangles: spread(triangles, 0) };
}

export async function runRoute(game: Game, stream: StreamHandle, route: Route, options: RunOptions = {}): Promise<RunReport> {
  const { ctx, controller } = game;
  const { limit = Infinity } = options;
  const runner = new Runner({ ...route, steps: route.steps.map((s) => ('to' in s ? { ...s, speed: Math.min(s.speed, limit) } : s)) });
  const place = (t: number): void => {
    const p = runner.pose(t);
    controller.flyTo(p.x, ctx.groundAt(p.x, p.z) + EYE, p.z);
    controller.setView(p.yaw * DEG, 0);
  };
  // Everything around the start is loaded and drawn. (goto() without a view would go to the spawn point.)
  const first = runner.pose(0);
  await game.goto(`pos=${first.x},${first.z}&look=${((first.yaw % 360) + 360) % 360},0`);
  place(0);
  const checker = options.holes ? new HoleCheck(ctx.manifest.buildings) : null;
  const holes = { checks: 0, rays: 0, through: 0, buildingsChecked: 0, missing: [] as { at: number; id: string; distance: number }[] };
  stream.resetPeaks();
  const before = { ...stream.stats };

  const rows: { t: number; interval: number; main: number; streaming: number; uploadMB: number; calls: number; triangles: number; geometryMB: number; modelMB: number }[] = [];
  const late = RINGS.map(() => ({ seconds: 0, frames: 0, longest: 0, longestId: '' }));
  const waiting = RINGS.map(() => new Map<string, number>());
  const models = RINGS.map(() => ({ seconds: 0, longest: 0, longestId: '', passed: new Set<string>(), now: new Map<string, number>() }));
  let plain = 0;
  const longTasks: number[] = [];
  const spy = new Spy(ctx);
  const slowDraws: RunReport['slowDraws'] = [];
  let heaviest = { at: 0, calls: 0, triangles: 0, draws: new Map() as Draws };
  const observer = typeof PerformanceObserver !== 'undefined' ? new PerformanceObserver((list) => longTasks.push(...list.getEntries().map((e) => round(e.duration, 0)))) : null;
  observer?.observe({ type: 'longtask' });

  const start = performance.now();
  let last = 0;
  await new Promise<void>((resolve) => {
    // Registered after the app's own loop, so in every frame this runs right after the app has drawn.
    const frame = (now: number): void => {
      const end = performance.now();
      const t = (now - start) / 1000;
      const seen = spy.next();
      if (last > 0) {
        const interval = now - last;
        const s = stream.stats;
        const render = window.__stats as { calls: number; triangles: number };
        rows.push({ t, interval, main: end - now, streaming: s.workMs, uploadMB: s.uploadMB, calls: render.calls, triangles: render.triangles, geometryMB: s.geometryMB, modelMB: s.modelGeometryMB + s.modelTextureMB });
        for (const d of seen.slow) slowDraws.push({ at: round(t), ...d });
        if (render.triangles > heaviest.triangles) heaviest = { at: round(t), calls: render.calls, triangles: render.triangles, draws: seen.draws };
        RINGS.forEach((ring, i) => {
          const missing = stream.missing(ring);
          const w = waiting[i]!;
          const l = late[i]!;
          if (missing.length > 0) l.frames++;
          for (const m of missing) {
            const sum = (w.get(m.id) ?? 0) + interval / 1000;
            w.set(m.id, sum);
            l.seconds += interval / 1000;
            if (sum > l.longest) {
              l.longest = sum;
              l.longestId = `${m.id} at ${m.distance} m, lod ${m.shown} instead of ${m.want}`;
            }
          }
          for (const id of [...w.keys()]) if (!missing.some((m) => m.id === id)) w.delete(id);
        });
        for (const it of stream.items()) {
          if (it.pool !== 'models' || it.state[0] === 'absent') continue;
          if (it.shown === 2) plain += interval / 1000;
          RINGS.forEach((ring, i) => {
            const m = models[i]!;
            if (it.distance > ring) return void m.now.delete(it.id);
            m.passed.add(it.id);
            if (it.shown === 0) return void m.now.delete(it.id);
            const sum = (m.now.get(it.id) ?? 0) + interval / 1000;
            m.now.set(it.id, sum);
            m.seconds += interval / 1000;
            if (sum > m.longest) {
              m.longest = sum;
              m.longestId = `${it.id} at ${it.distance} m, wants ${it.want}, ${it.state.join('/')}`;
            }
          });
        }
        if (checker && rows.length % 6 === 0) {
          const r = checker.check(ctx.renderer, ctx.scene, ctx.camera, options.radius ?? 150);
          holes.checks++;
          holes.rays += r.rays;
          holes.through += r.through;
          holes.buildingsChecked += r.buildings;
          for (const m of r.missing) holes.missing.push({ at: round(t), id: m.id, distance: m.distance });
        }
      }
      last = now;
      if (t >= runner.duration) return resolve();
      place(t);
      if (rows.length % 30 === 0) options.onProgress?.(`${t.toFixed(0)} / ${runner.duration.toFixed(0)} s`);
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  });
  observer?.disconnect();
  spy.stop();

  const { stats } = stream;
  const totals = { downloadedMB: stats.downloadedMB, files: stats.files, dropped: stats.dropped, cancelled: stats.cancelled, failed: stats.failed };
  options.onProgress?.('counting the buildings alone');
  const own = await countOwn(game, runner, place, runner.duration > 20 ? 25 : 4);
  const col = (k: 'interval' | 'main' | 'streaming' | 'uploadMB' | 'calls' | 'triangles' | 'geometryMB' | 'modelMB'): number[] => rows.map((r) => r[k]);
  const canvas = ctx.renderer.domElement;
  return {
    quality: ctx.quality,
    size: `${canvas.width}x${canvas.height}`,
    seconds: round(runner.duration),
    meters: Math.round(runner.length),
    closest: ((c) => ({ meters: round(c.meters), id: c.id }))(clearance(runner, ctx.manifest.buildings)),
    frames: rows.length,
    interval: spread(col('interval')),
    main: spread(col('main')),
    streaming: spread(col('streaming'), 2),
    worst: [...rows]
      .sort((a, b) => b.main - a.main)
      .slice(0, 5)
      .map((r) => ({ at: round(r.t), x: Math.round(runner.pose(r.t).x), z: Math.round(runner.pose(r.t).z), interval: round(r.interval), main: round(r.main), streaming: round(r.streaming, 2), uploadMB: round(r.uploadMB, 2) })),
    longTasks,
    calls: spread(col('calls'), 0),
    triangles: spread(col('triangles'), 0),
    own,
    geometryMB: spread(col('geometryMB')),
    modelMB: spread(col('modelMB')),
    uploadMBPerFrame: spread(col('uploadMB'), 2),
    downloadedMB: round(totals.downloadedMB - before.downloadedMB, 2),
    files: totals.files - before.files,
    dropped: totals.dropped - before.dropped,
    cancelled: totals.cancelled - before.cancelled,
    failed: totals.failed - before.failed,
    late: RINGS.map((withinMeters, i) => ({ withinMeters, tileSeconds: round(late[i]!.seconds), longest: round(late[i]!.longest, 2), longestId: late[i]!.longestId, shareOfTime: round(late[i]!.frames / Math.max(1, rows.length), 3) })),
    models: RINGS.map((withinMeters, i) => ({ withinMeters, passed: models[i]!.passed.size, seconds: round(models[i]!.seconds), longest: round(models[i]!.longest, 2), longestId: models[i]!.longestId })),
    plainSeconds: round(plain),
    heaviest: { at: heaviest.at, calls: heaviest.calls, triangles: heaviest.triangles, by: [...heaviest.draws].map(([what, d]) => ({ what, ...d })).sort((a, b) => b.triangles - a.triangles) },
    slowDraws: slowDraws.sort((a, b) => b.ms - a.ms).slice(0, 25),
    ...(checker ? { holes } : {}),
  };
}
