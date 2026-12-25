/**
 * Dusk Run inside the open campus: when a run can begin, how it ends, and what it leaves behind. Plain data and one
 * fixed step, like the rules it wraps (rules.ts). It reads where bodies are and never moves, stops or holds anybody:
 * exploring is the same before, during and after a run.
 *
 *   idle    a light burns in the lamp near the start point. Whoever stands there can take it.
 *   run     the campus lamps are out. Over when the light comes home, when somebody puts it back or lets it go, or by
 *           itself after a long while in the dark: then nobody is playing any more.
 *   lit     the campus burns, for as long as nobody takes the light again.
 */
import type { XZ } from '../../shared/types';
import type { FieldData } from './field';
import { type Body, type Run, type RunEvent, createRun, stepRun } from './rules';

export const GAME = {
  /** Evening the run is played in, hours: the sky is still blue, the lamps are all that lights the walks. */
  dusk: 19.42,
  /** Until this hour it is dark enough already, and the clock stays where it is. */
  dawn: 5,
  /** Seconds the sun takes to go down once the light is taken. */
  sundown: 2.6,
  /** Close enough to a lamp to put a hand on it, m. */
  hand: 4.2,
  /** Seconds in the dark before letting go is offered, and before the run lets go by itself. */
  tired: 10,
  gone: 90,
  /** Meters between two points of the trail. */
  spacing: 1.6,
};

/** One line of light: a way, as points, that is there for good up to `knot`; the rest hangs in the air. */
export interface Trail {
  by: string;
  line: number;
  points: XZ[];
  /** Points tied down by the last lamp. */
  knot: number;
}

export interface Best {
  /** Seconds, and lines of light it took. */
  time: number;
  lines: number;
}

export type Wish = 'take' | 'back' | 'let-go';

export interface GameState {
  v: 1;
  phase: 'idle' | 'run' | 'lit';
  run: Run | null;
  trails: Trail[];
  /** Seconds since the light was taken. The sun goes down on this clock. */
  since: number;
  /** The hour it was when the light was taken; and the one to give back when a run is given up. */
  from: number;
  hour: number;
  best: Best | null;
  runs: number;
}

export type GameEvent =
  | RunEvent
  | { type: 'begin'; by: string }
  /** The run is over without an end: the light went back into its lamp or was let go. */
  | { type: 'given-up' }
  | { type: 'result'; time: number; lines: number; best: boolean };

export const createGame = (best: Best | null = null): GameState => ({ v: 1, phase: 'idle', run: null, trails: [], since: 0, from: 0, hour: 0, best, runs: 0 });

/** What somebody can do where they stand. */
export function offer(game: GameState, by: string, body: Body, field: FieldData): Wish | null {
  const home = field.lamps[field.home]!;
  const there = Math.hypot(body.x - home.x, body.z - home.z) < GAME.hand;
  if (game.phase !== 'run') return there ? 'take' : null;
  const c = game.run!.carriers[by];
  if (!c || game.run!.called) return null;
  if (c.lost > GAME.tired) return 'let-go';
  // Not while still standing where it was just taken, or taking it would be one key press from giving it up.
  return there && c.distance > 25 ? 'back' : null;
}

/** The hour it should be, or null to leave the clock alone. */
export function hourOf(game: GameState): number | null {
  if (game.phase !== 'run' || game.from >= GAME.dusk || game.from < GAME.dawn) return null;
  const t = Math.min(1, game.since / GAME.sundown);
  return game.from + (GAME.dusk - game.from) * t * t * (3 - 2 * t);
}

/** Advance one fixed step. `wishes`: what each player asked for since the last one. `hour`: the time of day now. */
export function stepGame(game: GameState, bodies: Record<string, Body>, wishes: Record<string, Wish>, field: FieldData, hour: number, dt: number): GameEvent[] {
  const events: GameEvent[] = [];
  for (const [by, wish] of Object.entries(wishes)) {
    const body = bodies[by];
    if (!body || offer(game, by, body, field) !== wish) continue;
    if (wish === 'take') {
      const home = field.lamps[field.home]!;
      game.run = createRun(field, by, body);
      game.trails = [{ by, line: 0, points: [[home.x, home.z]], knot: 1 }];
      // Straight on with another run: the evening is the game's own, the hour to give back is still the first one.
      if (game.phase === 'idle' || Math.abs(hour - GAME.dusk) > 0.01) game.hour = hour;
      game.from = hour;
      game.phase = 'run';
      game.since = 0;
      game.runs++;
      events.push({ type: 'begin', by });
    } else giveUp(game, events);
  }
  const run = game.run;
  if (game.phase !== 'run' || !run) return events;
  game.since += dt;
  for (const e of stepRun(run, bodies, field, dt)) {
    events.push(e);
    trail(game, run, e);
    if (e.type !== 'finish') continue;
    const mine = { time: run.done, lines: run.lines };
    const best = !game.best || mine.time < game.best.time;
    if (best) game.best = mine;
    game.phase = 'lit';
    events.push({ type: 'result', ...mine, best });
  }
  if (game.phase !== 'run') return events;
  for (const [by, c] of Object.entries(run.carriers)) if (c.light > 0 && run.started) follow(game, by, c.x, c.z);
  if (Object.values(run.carriers).every((c) => c.lost > GAME.gone)) giveUp(game, events);
  return events;
}

function giveUp(game: GameState, events: GameEvent[]): void {
  game.phase = 'idle';
  game.run = null;
  game.trails = [];
  events.push({ type: 'given-up' });
}

const open = (game: GameState, by: string): Trail | undefined => game.trails.findLast((t) => t.by === by);

function follow(game: GameState, by: string, x: number, z: number): void {
  const t = open(game, by)!;
  const [px, pz] = t.points.at(-1)!;
  if (Math.hypot(x - px, z - pz) >= GAME.spacing) t.points.push([Math.round(x * 100) / 100, Math.round(z * 100) / 100]);
}

function trail(game: GameState, run: Run, e: RunEvent): void {
  if (e.type === 'lamp' || e.type === 'finish') {
    const c = run.carriers[e.by]!;
    follow(game, e.by, c.x, c.z);
    const t = open(game, e.by)!;
    t.knot = t.points.length;
  } else if (e.type === 'out') {
    // What no lamp had tied down falls apart.
    const t = open(game, e.by)!;
    t.points.length = t.knot;
  } else if (e.type === 'relight') {
    const c = run.carriers[e.by]!;
    game.trails.push({ by: e.by, line: c.line, points: [[c.x, c.z]], knot: 1 });
  }
}

/** A stored best result, checked like any outside data. */
export function readBest(raw: unknown): Best | null {
  const b = (raw as { best?: Partial<Best> } | null)?.best;
  return b && typeof b.time === 'number' && b.time > 0 && typeof b.lines === 'number' && b.lines >= 1 ? { time: b.time, lines: b.lines } : null;
}

export const clockText = (seconds: number): string => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
