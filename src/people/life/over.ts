/**
 * Somebody is interrupted: knocked over with a syllabus, asked to pose, cheering. Whatever they were up to waits, and they
 * catch up afterwards. The same for people of a Life and for those who walk about campus (crowd/sim.ts). Plain data.
 */
export interface Over {
  /** Names in moves.json: on their feet, and on a seat. */
  move: string;
  sit: string;
  /** Seconds so far, and altogether. */
  t: number;
  long: number;
  /** Turned toward this place, x and z. */
  look: readonly [number, number] | null;
  /** Falls over this way, and gets up again. */
  tip: readonly [number, number] | null;
  /** Gets in a player's way, politely. */
  sway: boolean;
  /** What they did before. */
  back: string;
}
export type Told = { move: string; sit: string; seconds: number; look?: readonly [number, number] | null; tip?: readonly [number, number] | null; sway?: boolean };

export const over = (o: Told, back = 'stand'): Over => ({ move: o.move, sit: o.sit, t: 0, long: o.seconds, look: o.look ?? null, tip: o.tip ?? null, sway: o.sway ?? false, back });

const soft = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));
/** Seconds of falling, of a small bounce, and of getting up. */
export const FALL = { down: 0.42, bounce: 0.3, up: 0.55 } as const;
const FLAT = (88 * Math.PI) / 180;

/** Radians off the upright, `t` seconds after the knock. Slowly at first, as anything that tips over. */
export function tipAt(t: number, long: number): number {
  if (t <= 0 || t >= long) return 0;
  if (t < FALL.down) return FLAT * (t / FALL.down) ** 2.4;
  const b = (t - FALL.down) / FALL.bounce;
  if (b < 1) return FLAT - 0.13 * Math.sin(Math.PI * b);
  return FLAT * (1 - soft((t - (long - FALL.up)) / FALL.up));
}
/** 0 to 1: how much of the interruption one sees. */
export const shareOf = (o: Over): number => soft(Math.min(o.t / (o.tip ? 0.12 : 0.3), (o.long - o.t) / 0.35));

/** Column-major matrix of a body, leaned over from the feet by `a` toward x, z. In place. */
export function lean(m: number[] | Float32Array, a: number, dx: number, dz: number): void {
  if (!a) return;
  const long = Math.hypot(dx, dz) || 1;
  // Up goes toward (dx, dz): a turn round the level axis square to it.
  const [ux, uz] = [dz / long, -dx / long], c = Math.cos(a), s = Math.sin(a), k = 1 - c;
  for (let i = 0; i < 12; i += 4) {
    const [x, y, z] = [m[i]!, m[i + 1]!, m[i + 2]!];
    const d = (ux * x + uz * z) * k;
    m[i] = x * c - uz * y * s + ux * d;
    m[i + 1] = y * c + (uz * x - ux * z) * s;
    m[i + 2] = z * c + ux * y * s + uz * d;
  }
  // Somebody who lies there lies on their back, not in the ground.
  m[13]! += 0.1 * s;
}
