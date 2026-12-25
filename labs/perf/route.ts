/**
 * The scripted run: where the camera is at every moment. Pure, so the same second always shows the same view.
 *
 * East from Tower Lawn at 14 m/s (more than twice the running speed), a long straight at 30 m/s with a look back, a
 * full turn on the spot in half a second, then home past the front of Tower Hall. `clearance` measures how close it
 * comes to the manifest's buildings; the report says so.
 */
import type { BuildingEntry } from '../../shared/types';

export type Step =
  /** Move to (x, z) at this many m/s. */
  | { to: readonly [x: number, z: number]; speed: number }
  /** Stand still and turn by this many degrees in this many seconds. */
  | { turn: number; seconds: number };

export interface Route {
  start: readonly [x: number, z: number];
  steps: readonly Step[];
  /** Seconds at which the runner whips around to look back (a quarter second), looks for 0.6 s, and turns forward again. */
  glances: readonly number[];
}

export interface Pose {
  x: number;
  z: number;
  /** Compass degrees: 0 north, 90 east. */
  yaw: number;
  speed: number;
}

const FAST = 14;
const VERY_FAST = 30;

export const CAMPUS_RUN: Route = {
  start: [-22, 56],
  steps: [
    { to: [48, 58], speed: FAST },
    { to: [160, 12], speed: FAST },
    { to: [170, 12], speed: FAST },
    { to: [202, 66], speed: FAST },
    { to: [206, 104], speed: FAST },
    { to: [236, 122], speed: FAST },
    { to: [290, 190], speed: FAST },
    { turn: 360, seconds: 0.5 },
    { to: [170, -36], speed: VERY_FAST },
    { to: [142, -70], speed: VERY_FAST },
    { to: [104, -132], speed: VERY_FAST },
    { to: [60, -150], speed: FAST },
    { to: [-60, -60], speed: FAST },
    { to: [-76, -104], speed: FAST },
    { turn: 180, seconds: 0.25 },
  ],
  glances: [6, 19, 36],
};

/** Seven seconds of it, for trying things out: very fast between buildings, one look back, one full turn. */
export const SHORT_RUN: Route = {
  start: [48, 58],
  steps: [{ to: [160, 12], speed: VERY_FAST }, { to: [170, 12], speed: FAST }, { to: [202, 66], speed: VERY_FAST }, { turn: 360, seconds: 0.5 }],
  glances: [1.5],
};

const DEG = 180 / Math.PI;
const smooth = (t: number): number => t * t * (3 - 2 * t);

interface Span {
  t0: number;
  seconds: number;
  from: readonly [number, number];
  to: readonly [number, number];
  speed: number;
  turn: number;
}

export class Runner {
  readonly duration: number;
  /** Meters. */
  readonly length: number;
  private readonly spans: Span[] = [];
  private readonly route: Route;

  constructor(route: Route) {
    this.route = route;
    let at = route.start;
    let t = 0;
    let length = 0;
    for (const s of route.steps) {
      if ('to' in s) {
        const d = Math.hypot(s.to[0] - at[0], s.to[1] - at[1]);
        this.spans.push({ t0: t, seconds: d / s.speed, from: at, to: s.to, speed: s.speed, turn: 0 });
        at = s.to;
        length += d;
        t += d / s.speed;
      } else {
        this.spans.push({ t0: t, seconds: s.seconds, from: at, to: at, speed: 0, turn: s.turn });
        t += s.seconds;
      }
    }
    this.duration = t;
    this.length = length;
  }

  private at(t: number): Span {
    const c = Math.max(0, Math.min(this.duration, t));
    return this.spans.findLast((s) => s.t0 <= c) ?? this.spans[0]!;
  }

  private point(t: number): [number, number] {
    const s = this.at(t);
    const k = s.seconds > 0 ? Math.max(0, Math.min(1, (t - s.t0) / s.seconds)) : 1;
    return [s.from[0] + (s.to[0] - s.from[0]) * k, s.from[1] + (s.to[1] - s.from[1]) * k];
  }

  /** Compass bearing of the way ahead, eased over the corners. */
  private heading(t: number): number {
    const a = this.point(t - 0.25);
    const b = this.point(t + 0.55);
    const dx = b[0] - a[0];
    const dz = b[1] - a[1];
    if (Math.hypot(dx, dz) < 0.5) {
      // Standing: the way we came.
      const last = this.spans.findLast((s) => s.t0 <= t && s.speed > 0) ?? this.spans[0]!;
      return Math.atan2(last.to[0] - last.from[0], -(last.to[1] - last.from[1])) * DEG;
    }
    return Math.atan2(dx, -dz) * DEG;
  }

  pose(t: number): Pose {
    const c = Math.max(0, Math.min(this.duration, t));
    const s = this.at(c);
    const [x, z] = this.point(c);
    let yaw = this.heading(c);
    if (s.turn !== 0) yaw += s.turn * smooth(Math.min(1, (c - s.t0) / s.seconds));
    for (const g of this.route.glances) {
      const k = c - g;
      if (k < 0 || k > 1.1) continue;
      yaw += 180 * (k < 0.25 ? smooth(k / 0.25) : k < 0.85 ? 1 : 1 + smooth((k - 0.85) / 0.25));
    }
    return { x, z, yaw, speed: s.speed };
  }
}

/** The closest the route comes to a building, in meters; 0 = it goes through one. */
export function clearance(runner: Runner, entries: readonly BuildingEntry[]): { meters: number; id: string } {
  let best = { meters: Infinity, id: '' };
  for (let t = 0; t <= runner.duration; t += 0.05) {
    const { x, z } = runner.pose(t);
    for (const e of entries) {
      for (const { outer } of e.footprint) {
        let inside = false;
        let d = Infinity;
        for (let i = 0, j = outer.length - 1; i < outer.length; j = i++) {
          const [ax, az] = outer[j]!;
          const [bx, bz] = outer[i]!;
          if (az > z !== bz > z && x < ((bx - ax) * (z - az)) / (bz - az) + ax) inside = !inside;
          const k = Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / ((bx - ax) ** 2 + (bz - az) ** 2 || 1)));
          d = Math.min(d, Math.hypot(ax + (bx - ax) * k - x, az + (bz - az) * k - z));
        }
        if (inside) d = 0;
        if (d < best.meters) best = { meters: d, id: e.id };
      }
    }
  }
  return best;
}
