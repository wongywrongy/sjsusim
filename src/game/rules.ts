/**
 * Dusk Run, the rules. Plain data and one fixed step: `stepRun(run, bodies, field, dt)`.
 * No three.js, no DOM, no clocks, no randomness: the game, the test riders and a server later all agree.
 *
 * The campus lamps are out. Somebody takes the light from one that still burns and carries it, on wheels or on foot.
 * Darkness eats it, faster the faster they go. Every dark lamp they come by takes the light and feeds it, more the closer
 * the pass. Beside a burning lamp it holds. If it dies in the dark, any burning lamp gives it back: a new line.
 * Enough lamps join a quarter of campus. When all quarters are joined Tower Hall calls, nothing fades any more, and the
 * light goes home.
 *
 * The rules don't move anybody. They read where the bodies are, so walking about is as free during a run as without one.
 */
import { RIDE } from '../ride/tuning';
import { type FieldData, distToRings } from './field';

export const TUNE = {
  /** Seconds a full light lasts at cruising speed. */
  life: 9.5,
  /** Share of that burn left at a standstill. In between it goes with speed, so a light carries nearly as far on foot. */
  still: 0.3,
  /** Wind: how much more it burns at a full sprint, on top. The price of speed. */
  wind: 0.75,
  /** Beside a burning lamp the light jumps up to `relight`, then fills slowly. Both per second. */
  poolRise: 2,
  poolFill: 0.3,
  relight: 0.8,
  /** A lamp takes the light from this far, m; closer than `near` is a perfect pass. */
  reach: 6.4,
  near: 1.6,
  feed: 0.3,
  feedNear: 0.55,
  /** How close to the goal's walls the light has to come, m. */
  goalReach: 9,
  /** Nobody moves this far in one step. Who does was put somewhere else, and the light stays behind. */
  jump: 4,
};

/** Whoever carries a light, as the rules see them. */
export interface Body {
  x: number;
  z: number;
  speed: number;
}

export interface LitLamp {
  /** The line that lit it, counted from 0, and who. */
  line: number;
  by: string;
  /** Run time, s. */
  at: number;
}

export interface Carrier {
  x: number;
  z: number;
  /** 0..1. */
  light: number;
  line: number;
  /** Lamps lit on this line. */
  chain: number;
  /** Lamp the thread of light hangs from. */
  last: string | null;
  /** How close the pass of that lamp has been, 0..1. */
  fed: number;
  /** Beside a burning lamp right now. */
  safe: boolean;
  distance: number;
  /** Seconds without light: in all, and since it last went out. */
  dark: number;
  lost: number;
}

export interface Run {
  v: 1;
  /** Seconds since a carrier first moved. */
  time: number;
  started: boolean;
  lamps: Record<string, LitLamp>;
  /** Quarter id -> lamps burning there, and when it was joined (-1: not yet). */
  quarters: Record<string, { lit: number; at: number }>;
  joined: number;
  called: boolean;
  /** When the light came home, or -1. */
  done: number;
  /** Lines begun so far. 1 = never lost the light. */
  lines: number;
  carriers: Record<string, Carrier>;
}

export type RunEvent =
  | { type: 'lamp'; by: string; lamp: string; close: number; chain: number }
  | { type: 'near'; by: string; lamp: string }
  | { type: 'join'; by: string; quarter: string; joined: number }
  | { type: 'call' }
  | { type: 'out'; by: string }
  | { type: 'relight'; by: string; lamp: string }
  | { type: 'finish'; by: string };

const clamp = (v: number, lo: number, hi: number) => (v < lo ? lo : v > hi ? hi : v);

/** Light burnt per second at a speed. */
export function burn(speed: number): number {
  const T = TUNE;
  const cruise = RIDE.cruise.to;
  return (T.still + (1 - T.still) * Math.min(1.2, speed / cruise) + T.wind * clamp((speed - cruise) / (RIDE.sprint.to - cruise), 0, 1.2)) / T.life;
}

/** How far `light` carries at a steady speed, m. */
export const carries = (light: number, speed: number): number => (light / burn(speed)) * speed;

/** The light is taken from the home lamp: it burns, everything else is dark. */
export function createRun(field: FieldData, by: string, body: Body): Run {
  const home = field.lamps[field.home]!;
  const run: Run = {
    v: 1, time: 0, started: false, lamps: {}, quarters: Object.fromEntries(field.quarters.map((q) => [q.id, { lit: 0, at: -1 }])),
    joined: 0, called: false, done: -1, lines: 1, carriers: {},
  };
  run.carriers[by] = { x: body.x, z: body.z, light: 1, line: 0, chain: 0, last: home.id, fed: 1, safe: true, distance: 0, dark: 0, lost: 0 };
  lightUp(run, field, field.home, by, []);
  return run;
}

/** Advance one fixed step. `bodies`: where each carrier is now. Returns what happened, for sound and pictures. */
export function stepRun(run: Run, bodies: Record<string, Body>, field: FieldData, dt: number): RunEvent[] {
  const events: RunEvent[] = [];
  if (run.done >= 0) return events;
  if (run.started) run.time += dt;
  for (const [id, c] of Object.entries(run.carriers)) {
    const body = bodies[id];
    if (body) carry(run, id, c, body, field, dt, events);
  }
  return events;
}

function lightUp(run: Run, field: FieldData, i: number, by: string, events: RunEvent[]): void {
  run.lamps[field.lamps[i]!.id] = { line: run.carriers[by]!.line, by, at: run.time };
  for (const k of field.quartersOf[i]!) {
    const quarter = field.quarters[k]!;
    const q = run.quarters[quarter.id]!;
    q.lit++;
    if (q.lit < quarter.need || q.at >= 0) continue;
    q.at = run.time;
    run.joined++;
    events.push({ type: 'join', by, quarter: quarter.id, joined: run.joined });
    if (run.joined < field.quarters.length) continue;
    run.called = true;
    events.push({ type: 'call' });
  }
}

function carry(run: Run, by: string, c: Carrier, body: Body, field: FieldData, dt: number, events: RunEvent[]): void {
  const T = TUNE;
  const moved = Math.hypot(body.x - c.x, body.z - c.z);
  if (!run.started && moved > 0.001) run.started = true;
  if (moved > T.jump) c.light = Math.min(c.light, 1e-9);
  else c.distance += moved;
  c.x = body.x;
  c.z = body.z;
  if (!run.started) return;

  c.safe = false;
  for (let i = 0; i < field.lamps.length; i++) {
    const l = field.lamps[i]!;
    const d = Math.hypot(l.x - c.x, l.z - c.z);
    if (d > T.reach) continue;
    const close = clamp((T.reach - d) / (T.reach - T.near), 0, 1);
    if (!run.lamps[l.id]) {
      if (c.light <= 0) continue;
      // Caught at the edge of its reach, then fed more the closer the pass gets (below).
      c.chain++;
      c.last = l.id;
      c.fed = 0;
      c.light = Math.min(1, c.light + T.feed);
      events.push({ type: 'lamp', by, lamp: l.id, close, chain: c.chain });
      lightUp(run, field, i, by, events);
    } else if (c.light <= 0) {
      c.light = T.relight;
      c.lost = 0;
      c.line = run.lines++;
      c.chain = 0;
      c.last = l.id;
      c.fed = 1;
      events.push({ type: 'relight', by, lamp: l.id });
    }
    c.safe = true;
    if (l.id === c.last && close > c.fed) {
      if (close >= 0.92 && c.fed < 0.92) events.push({ type: 'near', by, lamp: l.id });
      c.light = Math.min(1, c.light + T.feedNear * (close - c.fed));
      c.fed = close;
    }
  }

  if (run.called) c.light = 1;
  else if (c.light > 0) {
    if (c.safe) c.light = Math.min(1, c.light + (c.light < T.relight ? T.poolRise : T.poolFill) * dt);
    else c.light -= burn(body.speed) * dt;
    if (c.light <= 0) {
      c.light = 0;
      c.chain = 0;
      c.last = null;
      events.push({ type: 'out', by });
    }
  } else {
    c.dark += dt;
    c.lost += dt;
  }

  if (run.called && distToRings(field.goal.rings, c.x, c.z) < T.goalReach) {
    run.done = run.time;
    events.push({ type: 'finish', by });
  }
}
