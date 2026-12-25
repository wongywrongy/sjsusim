/**
 * How loud each layer is, from where you are and what time it is. Pure numbers, all in dB relative to the level the
 * recording was mastered to (see `level` in labs/audio/tools/build_sounds.py), so this file is the whole balance.
 *
 * The curves over the day are written by hand: a weekday in term, late September. They are plausible, not measured.
 */
import { type DayCurve, clamp, overDay, ramp } from './math';
import type { PlaceInfo } from './places';

export const OFF = -90;

/** Share of the busiest hour's traffic. */
export const TRAFFIC_DAY: DayCurve = [
  [0, 0.1],
  [3, 0.04],
  [5, 0.12],
  [7, 0.65],
  [8.3, 0.95],
  [10, 0.7],
  [12, 0.78],
  [15, 0.85],
  [17, 1],
  [18.3, 0.85],
  [20, 0.5],
  [22, 0.3],
];

/** Song and calls: a chorus at sunrise, less at noon, a little more before sunset, none at night. */
export const BIRD_DAY: DayCurve = [
  [5.3, 0],
  [6.2, 0.9],
  [7.5, 1],
  [9.5, 0.75],
  [12.5, 0.4],
  [15.5, 0.4],
  [17.2, 0.65],
  [18.1, 0.35],
  [18.7, 0],
];

/** Crickets start as the light goes and thin out before dawn. */
export const CRICKET_DAY: DayCurve = [
  [0, 0.9],
  [3, 0.7],
  [5.2, 0.35],
  [6, 0],
  [18.1, 0],
  [19.2, 0.75],
  [20.5, 1],
];

export const MEAL_DAY: DayCurve = [
  [7, 0],
  [8.5, 0.4],
  [10, 0.6],
  [11.7, 1],
  [13.3, 1],
  [14.5, 0.7],
  [17, 0.6],
  [18.5, 0.5],
  [20.5, 0.15],
  [22, 0],
];
export const STUDY_DAY: DayCurve = [
  [7.5, 0],
  [9, 0.6],
  [10.5, 0.9],
  [15, 1],
  [17.5, 0.75],
  [19.5, 0.35],
  [22, 0.05],
  [23, 0],
];

export interface AmbienceMix {
  /** Levels in dB; OFF is silence. */
  city: number;
  avenue: number;
  wind: number;
  crickets: number;
  people: number;
  /** Low-pass for the traffic bed in Hz: far or shielded traffic loses its hiss first. */
  avenueTone: number;
  windTone: number;
  /** Bird calls per second. */
  birds: number;
  /** Vehicles, as a share of the busiest hour. */
  traffic: number;
}

export const emptyMix = (): AmbienceMix => ({ city: OFF, avenue: OFF, wind: OFF, crickets: OFF, people: OFF, avenueTone: 8000, windTone: 9000, birds: 0, traffic: 0 });

/**
 * Wind at a place and time, 0 still .. about 1, from the same two waves that move the grass and the trees
 * (WIND_GLSL in src/nature/wind.ts), with the quick one calmed down: ears hear the slow swell.
 */
export function gustAt(x: number, z: number, time: number, strength: number, dirX = 0.77, dirZ = 0.64): number {
  const along = x * dirX + z * dirZ;
  const across = z * dirX - x * dirZ;
  const gust = Math.sin(along * 0.35 - time * 1.4 + Math.sin(across * 0.21 + time * 0.3) * 1.3);
  const swell = Math.sin(along * 0.07 - time * 0.45 + across * 0.05);
  return Math.max(0, strength * (0.6 + 0.1 * gust + 0.3 * swell));
}

/** dB of a share between 0 and 1 (energy). */
const share = (v: number): number => (v <= 1e-5 ? OFF : 10 * Math.log10(v));

/**
 * `realCars`: the game has cars of its own near the player. The traffic wash then stays in the distance, because the
 * cars at the kerb already make their own sound.
 */
export function ambienceMix(place: PlaceInfo, hours: number, wind: number, out: AmbienceMix, realCars = false): AmbienceMix {
  const traffic = overDay(TRAFFIC_DAY, hours);
  out.traffic = traffic;

  // The far city: always there, a little lower at night and between walls.
  const shelter = (1 - place.open) * 5;
  out.city = -7 + share(0.25 + 0.75 * traffic) * 0.7 - shelter;

  // Nearby streets. Real level differences are about 25 dB; a third of that is taken out so nothing has to be turned up.
  const heard = place.trafficDb + share(traffic);
  out.avenue = clamp(heard * 0.68, -40, realCars ? -10 : 0) - shelter * 0.4;
  out.avenueTone = 900 + (realCars ? 3000 : 9000) * ramp(heard, -22, -2);

  // Leaves need both trees and wind. A gust adds level and brightness.
  const leaves = share(place.trees);
  out.wind = place.trees < 0.01 ? OFF : clamp(leaves * 0.6, -24, 0) + 22 * (clamp(wind, 0, 1) - 0.5);
  out.windTone = 2500 + 9000 * clamp(wind, 0, 1);

  const crickets = overDay(CRICKET_DAY, hours) * (0.06 + 0.94 * ramp(place.green + place.trees * 0.4, 0.05, 0.7));
  out.crickets = crickets < 0.004 ? OFF : share(crickets);

  const people = Math.max(place.meal * overDay(MEAL_DAY, hours), place.study * overDay(STUDY_DAY, hours));
  out.people = people < 0.01 ? OFF : share(people) * 1.3;

  // Birds live where the trees are, but a city has them on every wire: never quite none by day.
  out.birds = overDay(BIRD_DAY, hours) * (0.05 + 0.3 * ramp(place.trees + place.green * 0.3, 0.03, 0.8));
  return out;
}
