/**
 * The bike as plain data. It hangs on PlayerState as `ride`, so it is saved, sent and replayed with its rider. Any body
 * with a PlayerState can have one: another cyclist is a second PlayerState stepped with its own commands.
 *
 * Rules that keep that true:
 *   - numbers, strings, booleans and arrays of them only; never Infinity or NaN (JSON turns those into null)
 *   - a step replaces the object instead of changing it, so a shallow copy of PlayerState is a full copy
 */
import type { PlayerState } from '../player/state';
import type { SurfaceId } from './tuning';

export type RideEventKind = 'mount' | 'dismount' | 'hop' | 'land' | 'bump' | 'crash' | 'scrape' | 'skid';

/** Something that happened in one step. The sound and view code read these; the simulation never does. */
export interface RideEvent {
  /** Counts up from 1 for the life of the ride. Remember the last one you handled. */
  n: number;
  kind: RideEventKind;
  /** Bike speed at that moment, m/s. */
  speed: number;
  /** How hard, m/s: speed lost in a crash, impact speed of a wheel in a bump or landing, speed at a skid. */
  strength: number;
  surface: SurfaceId;
  wheel?: 'front' | 'rear';
  /** Why the rider got off. */
  reason?: OffReason;
}

export type OffReason = 'key' | 'stairs' | 'blocked';

/** Where a bike stands when nobody rides it. */
export interface RestPose {
  x: number;
  z: number;
  rearY: number;
  frontY: number;
  heading: number;
}

export interface RideState {
  /** Names this bike for as long as it exists. Getting off and on again keeps it. */
  id: string;
  /** Front axle on the ground plane. The rear axle is the player's (x, z). */
  fx: number;
  fz: number;
  /** Frame between the axles, kept out of walls like the axles. */
  mx: number;
  mz: number;
  /** Compass heading of the frame, rear to front. */
  heading: number;
  /** Yaw rate from the steering keys, and from following the view, with their rates of change. */
  keyTurn: number;
  keyTurnRate: number;
  viewTurn: number;
  viewTurnRate: number;
  /** Yaw rate left over from glancing off a wall. */
  knockTurn: number;
  /** Heading the bike is making for. The view's while pedalling or braking, frozen when coasting. */
  aim: number;
  /** Lean to the right, radians. */
  lean: number;

  /**
   * Height of each wheel's lowest point, its vertical speed, and how long it has been off the ground (0: touching).
   * `Rate` is how fast the ground under it rises or falls as it rolls, which is what a bump is measured by.
   */
  rearY: number;
  rearV: number;
  rearRate: number;
  rearAir: number;
  frontY: number;
  frontV: number;
  frontRate: number;
  frontAir: number;

  /** Distance rolled (wheel angle = rolled / wheelRadius) and crank angle in radians. */
  rolled: number;
  crank: number;
  /** 0..1, what the rider is doing. */
  pedalling: number;
  braking: number;
  /** Under the front wheel. */
  surface: SurfaceId;

  /** Radians the bike has turned the rider: by the keys, and by walls. The view follows both (camera.ts). */
  carried: number;
  knocked: number;

  /** Distance to a flight of stairs ahead, -1 for none: going up, going down. */
  stairsUp: number;
  stairsDown: number;
  /** Seconds holding brake at a standstill; seconds pedalling without getting anywhere; height heaved so far. */
  backTime: number;
  stuckTime: number;
  lifted: number;
  /** The rider is taking the long way round, because a wall is in the short one: -1 left, 1 right, 0 no. */
  swing: number;
  /** Seconds pedalling while walls hold the bike still, and where that began: rear axle, heading and view. */
  jamTime: number;
  jamX: number;
  jamZ: number;
  jamHeading: number;
  jamAim: number;
  /** Seconds since a wall was last touched, up to 1. */
  wallTime: number;
  jumpHeld: boolean;
  /** Seconds since getting on. */
  time: number;

  /** Where the bike was left. Only set while nobody rides it. */
  rest: RestPose | null;
  events: RideEvent[];
}

declare module '../player/state' {
  interface PlayerState {
    /** This body's bike: being ridden in mode "ride", standing at `ride.rest` in any other mode. */
    ride?: RideState;
  }
}

/** Speed along the bike's heading in m/s, negative backwards. */
export function rideSpeed(s: PlayerState): number {
  return s.ride ? s.vx * Math.sin(s.ride.heading) - s.vz * Math.cos(s.ride.heading) : 0;
}

/** Turning right is positive, rad/s. */
export const turnRate = (r: RideState): number => r.keyTurn + r.viewTurn + r.knockTurn;

export const isRiding = (s: PlayerState): boolean => s.mode === 'ride' && s.ride !== undefined;
