/**
 * THE BENCHMARK. ?bench=1 walks a fixed 60 second route past the five heaviest views, once at full and once at half
 * resolution, and shows a result to read, photograph or copy. ?bench=10 walks it ten times before the half resolution,
 * so heat and memory show. Nothing is stored or sent. The normal game never loads this folder.
 *
 *   const bench = await prepare(laps)   before the renderer exists: measures the screen's beat, starts counting memory
 *   bench.attach(game)                  once the game runs: takes the player along the route
 *   bench.begin(now); ... bench.end()   first and last thing in every frame
 *
 * WHAT IS HELD STILL: time of day, resolution (no adapting), textures (the 700 MB of the start), the player's settings
 * (as if there were none), input and menus. The camera's place comes from the time since the leg began, never from a
 * count of frames, so a slow computer sees the same route in fewer pictures.
 * WHAT COUNTS: every frame of a leg, hitches included. Between legs the clock stands still until everything around the
 * next one has loaded.
 */
import { Vector4 } from 'three';
import type { Game } from '../app/start';
import { PLAYER } from '../player/state';
import { save } from '../ui/save';
import { settings } from '../ui/settings';
import { GpuTimer } from './gpu';
import { type Memory, countMemory } from './memory';
import { Panel } from './panel';
import { type Frames, type Result, type Setup, beatOf, judge, summarize, typicalGap } from './report';
import { HOURS, LEGS, LEG_SECONDS, type Leg, type Pose, heightAt, pose, profile } from './route';

/** Frames that one leg can hold: 12 seconds at 500 a second. */
const ROOM = 6000;
/** After a cut: this long, and this many frames, with nothing loading. The first frame draws every shadow anew. */
const CALM_MS = 1500;
const CALM_FRAMES = 10;
const PATIENCE_MS = 60_000;
const DEG = Math.PI / 180;

class Recording {
  readonly ms = new Float32Array(ROOM);
  readonly cpu = new Float32Array(ROOM);
  readonly gpu = new Float32Array(ROOM).fill(Number.NaN);
  readonly draws = new Float32Array(ROOM);
  readonly triangles = new Float32Array(ROOM);
  count = 0;
  ticks = 0;
  memory = { textureMB: 0, geometryMB: 0 };
  constructor(readonly leg: Leg, readonly lap: number, readonly half: boolean) {}

  frames(): Frames {
    const n = this.count;
    return { leg: this.leg.id, lap: this.lap, ms: this.ms.subarray(0, n), cpu: this.cpu.subarray(0, n), gpu: this.gpu.subarray(0, n), draws: this.draws.subarray(0, n), triangles: this.triangles.subarray(0, n), ...this.memory };
  }
}

type State = 'loading' | 'ready' | 'settling' | 'walking' | 'finishing' | 'done' | 'invalid';

/** What a script can read: `window.__bench`. */
export interface BenchHandle {
  state: State;
  result: Result | null;
  /** Why the run does not count. */
  invalid: string | null;
  /** Seconds waited before each leg, and 60 Hz steps run in it. */
  legs: { leg: string; half: boolean; lap: number; waited: number; steps: number; frames: number }[];
  /** The 100 longest frames of more than twice the screen's beat: where it was, and how much of it was the main thread. */
  slow: { leg: string; half: boolean; lap: number; t: number; ms: number; cpu: number }[];
}
declare global {
  interface Window {
    __bench?: BenchHandle;
  }
}

export async function prepare(laps: number): Promise<Bench> {
  // The player's settings and progress stay in the browser, unread and untouched: this page runs as in a private window.
  Object.assign(save, { storage: null, memory: null });
  settings.reset();
  const memory = countMemory();
  return new Bench(laps, await screenBeat(), memory);
}

/** Milliseconds between two pictures on a page with next to nothing to do. Null if the browser draws none. */
async function screenBeat(): Promise<number | null> {
  const times: number[] = [];
  const all = new Promise<void>((done) => {
    const next = (now: number) => {
      times.push(now);
      if (times.length > 60) done();
      else requestAnimationFrame(next);
    };
    requestAnimationFrame(next);
  });
  await Promise.race([all, new Promise((r) => setTimeout(r, 4000))]);
  return typicalGap(times.slice(1).map((t, i) => t - times[i]!));
}
export class Bench {
  private readonly panel = new Panel({ start: () => this.start(), again: () => location.reload() });
  private readonly handle: BenchHandle = { state: 'loading', result: null, invalid: null, legs: [], slow: [] };
  private readonly runs: Recording[] = [];
  private readonly at: Pose = { x: 0, z: 0, yaw: 0, pitch: 0 };
  private readonly view = new Vector4();
  private readonly drawn = { full: '', half: '' };
  private readonly notes: string[] = [];
  private game!: Game;
  private gpu!: GpuTimer;
  /** Index into the whole program: laps at full resolution, then one at half. */
  private stage = 0;
  private now: Recording | null = null;
  private heights: number[] = [0, 0];
  private y = 0;
  /** Seconds into the leg. */
  private t = 0;
  private legStart = 0;
  private last = 0;
  private cpuStart = 0;
  private calm = { since: 0, frames: 0, from: 0 };
  private tick0 = 0;

  constructor(private readonly laps: number, private readonly beat: number | null, private readonly memory: Memory) {
    window.__bench = this.handle;
  }

  attach(game: Game): void {
    this.game = game;
    const { ctx, controller } = game;
    this.gpu = new GpuTimer(ctx.renderer.getContext() as WebGL2RenderingContext);
    controller.input.enabled = false;
    game.setTime(HOURS);

    // The player walks as always, walls, floors and all, and is then put where the route says.
    const step = controller.onStep;
    controller.onStep = (dt) => {
      const s = controller.state;
      [s.x, s.y, s.z, s.grounded] = [this.at.x, this.y, this.at.z, true];
      const speed = this.handle.state === 'walking' ? 1 / LEG_SECONDS : 0;
      const { from, to } = this.leg;
      [s.vx, s.vy, s.vz] = [(to[0] - from[0]) * speed, 0, (to[1] - from[1]) * speed];
      step?.(dt);
    };
    const apply = controller.apply.bind(controller);
    controller.apply = (camera, position, velocity, dt) => {
      apply(camera, position, velocity, dt);
      position.set(this.at.x, this.y, this.at.z);
      camera.position.set(this.at.x, this.y + PLAYER.eyeHeight, this.at.z);
      camera.rotation.set(this.at.pitch * DEG, -this.at.yaw * DEG, 0);
      camera.updateMatrixWorld();
    };
    // How many pixels the scene really gets, asked while it is being drawn.
    const before = ctx.scene.onBeforeRender;
    ctx.scene.onBeforeRender = (...a) => {
      before.apply(ctx.scene, a);
      if (this.handle.state !== 'settling') return;
      const v = ctx.renderer.getCurrentViewport(this.view);
      this.drawn[this.half ? 'half' : 'full'] = `${Math.round(v.z)} x ${Math.round(v.w)}`;
    };
    addEventListener('blur', () => this.spoil('the window was not in front the whole time'));
    addEventListener('resize', () => this.spoil('the window changed its size'));
    document.addEventListener('visibilitychange', () => document.hidden && this.spoil('the tab was hidden'));

    this.cutTo(0);
    this.handle.state = 'loading';
    this.panel.intro(this.laps, this.program);
  }

  // ---------- every frame ----------

  begin(now: number): void {
    if (!this.game) return;
    this.cpuStart = performance.now();
    this.gpu.poll();
    const { state } = this.handle;
    if (state === 'walking') this.walk(now);
    else if (state === 'settling' || state === 'loading') this.settle(now);
    else if (state === 'finishing' && (this.gpu.drained || now - this.last > 2000)) this.finish();
    pose(this.leg, this.t, this.at);
    this.y = heightAt(this.heights, this.t);
    this.game.controller.setView(this.at.yaw * DEG, this.at.pitch * DEG);
    if (this.now && this.handle.state === 'walking') this.gpu.begin(this.now.gpu, this.now.count);
  }

  end(): void {
    if (!this.game) return;
    this.gpu.end();
    const r = this.now;
    if (!r || this.handle.state !== 'walking') return;
    const { calls, triangles } = this.game.ctx.renderer.info.render;
    r.draws[r.count] = calls;
    r.triangles[r.count] = triangles;
    r.cpu[r.count] = performance.now() - this.cpuStart;
  }

  /** The frame before this one lasted until `now`. */
  private walk(now: number): void {
    const r = this.now!;
    r.ms[r.count++] = now - this.last;
    this.last = now;
    this.t = (now - this.legStart) / 1000;
    if (this.t < LEG_SECONDS && r.count < ROOM) return;
    r.ticks = this.game.ctx.clock.tick - this.tick0;
    r.memory = this.memory.now(this.game.ctx.renderer.domElement);
    this.runs.push(r);
    this.handle.legs.push({ leg: r.leg.id, half: r.half, lap: r.lap, waited: (this.calm.since - this.calm.from) / 1000, steps: r.ticks, frames: r.count });
    this.now = null;
    this.t = LEG_SECONDS;
    if (this.stage + 1 < this.program * LEGS.length) this.cutTo(this.stage + 1);
    else this.handle.state = 'finishing';
  }

  /** Stand at the start of a leg until nothing loads any more. */
  private settle(now: number): void {
    const c = this.calm;
    if (!c.from) {
      c.from = c.since = now;
      return;
    }
    if (this.game.busy()) {
      c.since = now;
      c.frames = 0;
    } else c.frames++;
    const late = now - c.from > PATIENCE_MS;
    if (!late && (c.frames < CALM_FRAMES || now - c.since < CALM_MS)) return;
    // The ground and the floors are there now, so this is where the feet go.
    this.heights = this.heightsOf(this.leg);
    if (this.handle.state === 'loading') {
      if (!window.__ready) return;
      this.handle.state = 'ready';
      this.panel.ready();
      return;
    }
    if (late) this.notes.push(`${this.leg.title}: something was still loading after ${PATIENCE_MS / 1000} seconds`);
    c.since = now;
    this.panel.status('');
    this.now = new Recording(this.leg, Math.floor(this.stage / LEGS.length), this.half);
    this.handle.state = 'walking';
    this.legStart = this.last = now;
    this.tick0 = this.game.ctx.clock.tick;
  }

  // ---------- the program ----------

  private get program(): number {
    return this.laps + 1;
  }
  private get leg(): Leg {
    return LEGS[this.stage % LEGS.length]!;
  }
  private get half(): boolean {
    return this.stage >= this.laps * LEGS.length;
  }

  private start(): void {
    if (this.handle.state !== 'ready') return;
    if (document.hidden || !document.hasFocus()) return;
    this.panel.hide();
    // A laptop turns its screen off after two minutes without a key. Where the browser can't hold it, the run turns out invalid.
    void navigator.wakeLock?.request('screen').catch(() => {});
    this.cutTo(0);
  }

  private cutTo(stage: number): void {
    this.stage = stage;
    this.t = 0;
    this.heights = this.heightsOf(this.leg);
    this.calm = { since: 0, frames: 0, from: 0 };
    this.game.ctx.renderScale!.value = this.half ? 0.5 : 1;
    this.handle.state = 'settling';
    const lap = Math.floor(stage / LEGS.length);
    const what = this.half ? 'Half resolution' : this.laps > 1 ? `Lap ${lap + 1} of ${this.laps}` : 'Full resolution';
    this.panel.status(`${what}, place ${(stage % LEGS.length) + 1} of ${LEGS.length}: ${this.leg.title}`);
  }

  private heightsOf(leg: Leg): number[] {
    const { query, groundAt } = this.game.ctx;
    return profile(leg, (x, y, z) => query.floorAt({ x, y, z, radius: PLAYER.radius, height: PLAYER.height, stepUp: PLAYER.stepUp }), groundAt);
  }

  private spoil(why: string): void {
    const { state } = this.handle;
    if (state !== 'settling' && state !== 'walking') return;
    this.now = null;
    this.handle.state = 'invalid';
    this.handle.invalid = why;
    this.panel.status('');
    this.panel.invalid(why);
  }

  private finish(): void {
    const of = (list: Recording[]) => summarize(list.map((r) => r.frames()));
    const full = this.runs.filter((r) => !r.half);
    const half = this.runs.filter((r) => r.half);
    const [a, b] = [of(full), of(half)];
    if (this.beat === null) this.notes.push('The screen\u2019s rate could not be measured beforehand; it is taken from the run at half resolution');
    const beat = beatOf(this.beat, half.flatMap((r) => Array.from(r.frames().ms)));
    const result: Result = {
      setup: this.setup(),
      beat,
      verdict: judge(beat, a, b),
      full: a,
      half: b,
      places: LEGS.map((l) => ({ id: l.id, title: l.title, full: of(full.filter((r) => r.leg === l)), half: of(half.filter((r) => r.leg === l)) })),
      laps: Array.from({ length: this.laps }, (_, i) => of(full.filter((r) => r.lap === i))),
    };
    for (const r of this.runs) {
      for (let i = 0, t = 0; i < r.count; t += r.ms[i++]!) if (r.ms[i]! > beat * 2) this.handle.slow.push({ leg: r.leg.id, half: r.half, lap: r.lap, t: t / 1000, ms: r.ms[i]!, cpu: r.cpu[i]! });
    }
    this.handle.slow = this.handle.slow.sort((x, y) => y.ms - x.ms).slice(0, 100);
    this.handle.result = result;
    this.handle.state = 'done';
    this.panel.result(result);
  }

  private setup(): Setup {
    const { ctx } = this.game;
    const gl = ctx.renderer.getContext();
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    const ratio = Math.round(devicePixelRatio * 100) / 100;
    return {
      date: new Date().toLocaleString('en-US', { dateStyle: 'medium', timeStyle: 'short' }),
      quality: ctx.preset ?? ctx.quality,
      textureLimitMB: ctx.textures?.totalMB ?? 0,
      drawn: { ...this.drawn },
      window: `${innerWidth} x ${innerHeight} at ${ratio}x`,
      screen: `${screen.width} x ${screen.height}`,
      browser: browserName(navigator.userAgent),
      graphics: String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER)),
      notes: this.notes,
    };
  }
}

/** Name and version, and the system. Chrome and Safari on a Mac no longer tell the system's version, so it is left out. */
export function browserName(agent: string): string {
  const kinds: [RegExp, string][] = [[/Edg\/(\d+)/, 'Edge'], [/OPR\/(\d+)/, 'Opera'], [/Firefox\/(\d+)/, 'Firefox'], [/Chrome\/(\d+)/, 'Chrome'], [/Version\/([\d.]+).*Safari/, 'Safari']];
  const found = kinds.map(([test, name]) => ({ name, version: test.exec(agent)?.[1] })).find((k) => k.version);
  const system = /iPhone|iPad/.test(agent) ? 'iOS' : /Mac OS X/.test(agent) ? 'macOS' : /Windows/.test(agent) ? 'Windows' : /Android/.test(agent) ? 'Android' : /Linux/.test(agent) ? 'Linux' : 'unknown system';
  return `${found ? `${found.name} ${found.version}` : 'Unknown browser'} on ${system}`;
}
