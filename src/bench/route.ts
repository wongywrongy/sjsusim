/**
 * The way the benchmark goes: five legs of 12 seconds, one past each of the five heaviest views of the campus, with a cut
 * between them. One path past all five would be over 680 m long, more than 11 m/s. Plain data and pure functions, so
 * other tools can walk the same five paths.
 *
 *   pose(LEGS[0], 3.5, out)     where the feet are and where the eyes look, 3.5 seconds into the first leg
 *
 * Positions are world meters, angles are degrees: yaw as a compass bearing, pitch above the horizon.
 */
export interface Leg {
  id: string;
  title: string;
  /** Feet, x and z. A straight line at constant speed. */
  from: readonly [number, number];
  to: readonly [number, number];
  /** [share of the leg, yaw, pitch]. The key that is not at an end is the heavy view itself, or close to it. */
  look: readonly (readonly [number, number, number])[];
  /** Height of the floor, for a leg inside a building. Outdoors the feet follow the ground. */
  floor?: number;
}

export const LEG_SECONDS = 12;
/** The same light every time: a low sun with long shadows. */
export const HOURS = 15.5;

export const LEGS: readonly Leg[] = [
  { id: 'carlos', title: 'San Carlos Street', from: [60.9, 192.5], to: [102.4, 168.5], look: [[0, 40, 2], [0.3, 57, 4], [1, 85, 3]] },
  { id: 'paseo', title: 'Paseo, east side', from: [204.8, 54.8], to: [188.4, 9.7], look: [[0, 350, 3], [0.42, 329, 3], [1, 300, 4]] },
  { id: 'statue', title: 'Lawn by the statue', from: [56.3, -66.4], to: [72.8, -21.3], look: [[0, 190, 4], [0.38, 165, 5], [1, 135, 6]] },
  { id: 'sf4', title: 'Fourth and San Fernando', from: [-267, -69.4], to: [-228.8, -55.5], look: [[0, 103, 9], [0.5, 125, 6], [1, 90, 6]] },
  { id: 'library', title: 'King Library, inside', from: [-185, -42.5], to: [-165.08, -25.75], look: [[0, 150, 8], [0.6, 118, 12], [1, 100.3, 14]], floor: -0.4 },
];

export interface Pose {
  x: number;
  z: number;
  yaw: number;
  pitch: number;
}

/** Fills `out`; `t` is seconds into the leg. Depends on nothing else, so every run sees the same pictures. */
export function pose(leg: Leg, t: number, out: Pose): Pose {
  const share = Math.min(1, Math.max(0, t / LEG_SECONDS));
  out.x = leg.from[0] + (leg.to[0] - leg.from[0]) * share;
  out.z = leg.from[1] + (leg.to[1] - leg.from[1]) * share;
  const keys = leg.look;
  let i = 1;
  while (i < keys.length - 1 && share > keys[i]![0]) i++;
  const [a, b] = [keys[i - 1]!, keys[i]!];
  const k = (share - a[0]) / (b[0] - a[0]);
  const ease = k * k * (3 - 2 * k);
  out.yaw = a[1] + (b[1] - a[1]) * ease;
  out.pitch = a[2] + (b[2] - a[2]) * ease;
  return out;
}

export const metres = (leg: Leg): number => Math.hypot(leg.to[0] - leg.from[0], leg.to[1] - leg.from[1]);

/** Heights along the leg, one every STEP m, with curbs and steps rounded off as the player's own eye does it. */
const STEP = 0.5;
export function profile(leg: Leg, floorAt: (x: number, y: number, z: number) => number, groundAt: (x: number, z: number) => number): number[] {
  const n = Math.max(2, Math.ceil(metres(leg) / STEP) + 1);
  const raw: number[] = [];
  let y = leg.floor ?? groundAt(leg.from[0], leg.from[1]);
  for (let i = 0; i < n; i++) {
    const s = i / (n - 1);
    y = leg.floor ?? floorAt(leg.from[0] + (leg.to[0] - leg.from[0]) * s, y, leg.from[1] + (leg.to[1] - leg.from[1]) * s);
    raw.push(y);
  }
  return raw.map((_, i) => {
    let sum = 0;
    let w = 0;
    for (let k = -3; k <= 3; k++) {
      const v = raw[Math.min(n - 1, Math.max(0, i + k))]!;
      sum += v * (4 - Math.abs(k));
      w += 4 - Math.abs(k);
    }
    return sum / w;
  });
}
export function heightAt(heights: readonly number[], t: number): number {
  const at = Math.min(1, Math.max(0, t / LEG_SECONDS)) * (heights.length - 1);
  const i = Math.min(heights.length - 2, Math.floor(at));
  return heights[i]! + (heights[i + 1]! - heights[i]!) * (at - i);
}
