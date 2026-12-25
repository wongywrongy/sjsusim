/**
 * Getting on and off something you can drive. The bike is the first; a cart or a car is one more object like it:
 *
 *   registerMode({ id: 'cart', step })            how it moves (src/player/sim.ts)
 *   registerVehicle({ mode: 'cart', getOn, getOff })
 *
 * The key, the prompt, the camera and the walker only know this file, so none of them changes for a new vehicle.
 * `body` is whoever does it: the player today, any person later. Pure functions of (body, world), like a step.
 */
import type { PlayerWorld } from '../player/sim';
import type { PlayerState } from '../player/state';

export interface Vehicle {
  /** The movement mode that drives it. Also its name here. */
  readonly mode: string;
  /** Put the body on it, here and now, keeping its momentum. False: not possible here, and nothing changed. */
  getOn(body: PlayerState, world: PlayerWorld): boolean;
  /** Take the body off, here and now, onto ground it can walk on. */
  getOff(body: PlayerState, world: PlayerWorld): void;
}

const vehicles = new Map<string, Vehicle>();

export function registerVehicle(v: Vehicle): void {
  vehicles.set(v.mode, v);
}

/** What the body is on or in right now. Null on foot. */
export function vehicleOf(body: PlayerState): Vehicle | null {
  return vehicles.get(body.mode) ?? null;
}

/** What the one key does: get off whatever the body is on, or get on `mode`. Null: nothing happened. */
export function switchVehicle(body: PlayerState, world: PlayerWorld, mode: string): 'on' | 'off' | null {
  const current = vehicleOf(body);
  if (current) {
    current.getOff(body, world);
    return 'off';
  }
  if (body.mode === 'fly') return null;
  return vehicles.get(mode)?.getOn(body, world) ? 'on' : null;
}
