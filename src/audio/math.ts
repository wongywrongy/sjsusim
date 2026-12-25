/** Small number helpers. Pure. */

export const clamp = (v: number, lo: number, hi: number): number => (v < lo ? lo : v > hi ? hi : v);
export const lerp = (a: number, b: number, t: number): number => a + (b - a) * t;
/** 0 at or below `a`, 1 at or above `b`, smooth in between. */
export function ramp(v: number, a: number, b: number): number {
  const t = clamp((v - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
}

export const dbToGain = (db: number): number => 10 ** (db / 20);
export const gainToDb = (gain: number): number => (gain <= 1e-6 ? -120 : 20 * Math.log10(gain));

export type DayCurve = readonly (readonly [hour: number, value: number])[];

/** Read a curve over the day: straight lines between the points, wrapping at midnight. Points in rising order of hour. */
export function overDay(curve: DayCurve, hours: number): number {
  const h = ((hours % 24) + 24) % 24;
  const last = curve[curve.length - 1]!;
  let [h0, v0] = [last[0] - 24, last[1]];
  for (const [h1, v1] of curve) {
    if (h < h1) return lerp(v0, v1, (h - h0) / (h1 - h0));
    [h0, v0] = [h1, v1];
  }
  const first = curve[0]!;
  return lerp(v0, first[1], (h - h0) / (first[0] + 24 - h0));
}

/**
 * Where something is heard: -1 left .. 1 right, for a listener looking along `yaw` (compass radians, 0 = north = -Z).
 * Close things are pulled to the middle, so walking through a source never flips it from ear to ear.
 */
export function panTo(dx: number, dz: number, yaw: number, near = 3): number {
  const d = Math.hypot(dx, dz);
  if (d < 1e-6) return 0;
  const side = (dx * Math.cos(yaw) + dz * Math.sin(yaw)) / d;
  return side * (d / (d + near)) * 0.9;
}
