/**
 * What the garage's traffic and the people of the campus know of each other. Both load on their own, in any order; each
 * puts its part here and asks for the other's when it needs it.
 */
import type { Block } from '../../people/life/day';
import type { Traffic } from './sim';
import type { Ways } from './ways';
import type { GarageData } from '../files';

export interface Calendar { people: number; plan(who: number): Block[]; places: readonly { building: string }[] }
export interface Spot { x: number; y: number; z: number }
export interface Running {
  sim: Traffic;
  ways: Ways;
  data: GarageData;
  /** Lights up for a moment: locked, unlocked. */
  flash(stay: string): void;
}
export const link: {
  /** The days of everybody on campus. */
  days: Calendar | null;
  /** Adds everybody on foot within `r` meters. */
  walkers: ((out: Spot[], x: number, z: number, r: number) => void) | null;
  traffic: Running | null;
} = { days: null, walkers: null, traffic: null };
