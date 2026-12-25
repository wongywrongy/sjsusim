/**
 * A scripted person at the keys: looks where the way goes and holds W, or S before a sharp bend. It only produces
 * PlayerCommands, so walking, running and riding are driven the same way. Deterministic, no clock.
 */
import type { XZ } from '../../shared/types';
import { FIXED_DT, type PlayerCommand, type PlayerState, emptyCommand, wrapAngle } from '../../src/player/state';

const DEG = Math.PI / 180;
const clamp = (v: number, lo: number, hi: number) => (v < lo ? lo : v > hi ? hi : v);
export const bearing = (dx: number, dz: number) => Math.atan2(dx, -dz);

export interface PilotOptions {
  /** Hold Shift. */
  run?: boolean;
  /** Where the pilot looks up or down, degrees. */
  pitch?: number;
  loop?: boolean;
}

export class Pilot {
  /** Meters along the way, and how far beside it, at the last command. */
  along = 0;
  beside = 0;
  done = false;
  laps = 0;
  private segment = 0;
  private yaw = Number.NaN;
  private yawRate = 0;
  private readonly start: number[] = [0];
  readonly length: number;

  constructor(
    private readonly points: readonly XZ[],
    private readonly options: PilotOptions = {},
  ) {
    for (let i = 1; i < points.length; i++) this.start.push(this.start[i - 1]! + Math.hypot(points[i]![0] - points[i - 1]![0], points[i]![1] - points[i - 1]![1]));
    this.length = this.start[points.length - 1]!;
  }

  /** The point `d` meters along the way. Past the end of an open way it goes straight on. */
  at(d: number): XZ {
    const last = this.points.length - 1;
    const s = this.options.loop ? ((d % this.length) + this.length) % this.length : d;
    let i = 1;
    while (i < last && this.start[i]! < s) i++;
    const [ax, az] = this.points[i - 1]!;
    const [bx, bz] = this.points[i]!;
    const t = (s - this.start[i - 1]!) / (this.start[i]! - this.start[i - 1]!);
    return [ax + (bx - ax) * t, az + (bz - az) * t];
  }

  /** Begin `d` meters along the way instead of at its start. */
  seek(d: number): void {
    this.along = d;
    this.segment = 0;
    while (this.segment < this.points.length - 2 && this.start[this.segment + 1]! <= d) this.segment++;
  }

  /** Closest point of the way, looking only a little ahead, so crossing ways don't confuse it. */
  private locate(x: number, z: number): void {
    const n = this.points.length - 1;
    let best = Infinity;
    for (let k = 0; k < 4; k++) {
      const i = this.options.loop ? (this.segment + k) % n : Math.min(n - 1, this.segment + k);
      const [ax, az] = this.points[i]!;
      const [bx, bz] = this.points[i + 1]!;
      const ex = bx - ax;
      const ez = bz - az;
      const t = clamp(((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez), 0, 1);
      const d = Math.hypot(x - ax - ex * t, z - az - ez * t);
      if (d < best - 0.01) {
        best = d;
        const along = this.start[i]! + t * (this.start[i + 1]! - this.start[i]!);
        if (this.options.loop && along < this.along - this.length / 2) this.laps++;
        this.along = along;
        this.segment = i;
      }
    }
    this.beside = best;
  }

  command(s: PlayerState): PlayerCommand {
    const speed = Math.hypot(s.vx, s.vz);
    this.locate(s.x, s.z);
    if (!this.options.loop && this.along >= this.length - 1) this.done = true;
    const ahead = clamp(0.9 * speed + 1.5, 2, 9);
    const [tx, tz] = this.at(this.along + ahead);
    const want = bearing(tx - s.x, tz - s.z);
    if (Number.isNaN(this.yaw)) this.yaw = s.yaw;
    // A hand on a mouse: smooth, and no faster than a person turns.
    const rate = clamp(9 * wrapAngle(want - this.yaw), -4, 4);
    this.yawRate += (rate - this.yawRate) * (1 - Math.exp(-FIXED_DT / 0.05));
    this.yaw = wrapAngle(this.yaw + this.yawRate * FIXED_DT);

    // How sharp the way bends within the next second and a half.
    const [px, pz] = this.at(this.along + Math.max(3, 1.5 * speed));
    const [qx, qz] = this.at(this.along + Math.max(3, 1.5 * speed) + 2);
    const bend = Math.abs(wrapAngle(bearing(qx - px, qz - pz) - bearing(s.vx, s.vz)));
    const cmd = { ...emptyCommand(this.yaw, (this.options.pitch ?? -3) * DEG), moveZ: 1, run: this.options.run ?? false };
    if (s.mode === 'ride' && speed > 5 && bend > 40 * DEG) {
      cmd.moveZ = -0.7;
      cmd.run = false;
    }
    return cmd;
  }
}
