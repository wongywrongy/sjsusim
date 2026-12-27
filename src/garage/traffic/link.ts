/**
 * What the garage's traffic and the people of the campus know of each other. Both load on their own, in any order; each
 * puts its part here and asks for the other's when it needs it.
 */
import type { Block } from '../../people/life/day';
import type { Traffic } from './sim';
import type { Ways } from './ways';
import type { GarageData } from '../files';
import type { Look } from './seated';
import type { Rider } from '../../people/life/riders';

export interface Calendar { people: number; plan(who: number): Block[]; places: readonly { building: string }[] }
export interface Spot { x: number; y: number; z: number }
export interface Running {
  sim: Traffic;
  ways: Ways;
  data: GarageData;
  /** Lights up for a moment: locked, unlocked. */
  flash(stay: string): void;
  /** The driver's door of a parked car opens, stays open for some seconds and shuts. */
  door(stay: string, hold: number): void;
  /** Who sits in a parked car, by stay: until when (sim.now), and how much on the phone (0..1). */
  inside: Map<string, Inside>;
  /** A line of a kind (traffic.json, `says`) over the head of somebody, or over a car. Not the same one again for ten minutes. */
  says(kind: string, from: string | Voice): void;
}
/** Somebody who can be heard, see Speaker in src/people/life/speech.ts. */
export interface Voice { who: number; here: boolean; turn: number; x: number; y: number; z: number; px: number; py: number; pz: number; put: number; hears: readonly [number, number] | null }
export interface Inside { until: number; phone: number }
export const link: {
  /** The days of everybody on campus. */
  days: Calendar | null;
  /** Adds everybody on foot within `r` meters. */
  walkers: ((out: Spot[], x: number, z: number, r: number) => void) | null;
  /** What somebody of the campus looks like. */
  look: ((who: number) => Look) | null;
  /** Seats people in the nearest cars, each frame; false while there are none. */
  ride: ((list: readonly (Rider | null)[], dt: number) => boolean) | null;
  /** Puts words over somebody, if the player is near enough to hear them. */
  say: ((from: Voice, text: string) => void) | null;
  traffic: Running | null;
} = { days: null, walkers: null, look: null, ride: null, say: null, traffic: null };
