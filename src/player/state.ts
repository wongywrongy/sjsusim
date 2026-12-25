/**
 * Player state and input as plain data. No three.js, no DOM, no methods: everything here survives
 * JSON.stringify, so the same structs can be sent over a network or replayed in a test.
 *
 * World frame: meters, +X east, +Y up, -Z north.
 * Yaw is a compass heading in radians: 0 looks north (-Z), +90 degrees looks east (+X).
 * Pitch is radians above the horizon: -90 degrees looks straight down.
 */

export interface PlayerState {
  /** Feet position. */
  x: number;
  y: number;
  z: number;
  /** Velocity in m/s. */
  vx: number;
  vy: number;
  vz: number;
  yaw: number;
  pitch: number;
  grounded: boolean;
  /** Movement mode id, see modes.ts. "walk" and "fly" ship here; the Player track adds faster ones. */
  mode: string;
  /** Fixed steps simulated so far. */
  tick: number;
}

/** One fixed step of intent. The view angles are absolute, so a step is a pure function of (state, command, world). */
export interface PlayerCommand {
  /** Strafe, -1 (left) .. 1 (right). */
  moveX: number;
  /** Forward, -1 (back) .. 1 (forward). */
  moveZ: number;
  /** Fly mode only: -1 (down) .. 1 (up). */
  moveY: number;
  run: boolean;
  jump: boolean;
  yaw: number;
  pitch: number;
}

/** Tunables. The Player track owns the feel from here on; change numbers, not call sites. */
export const PLAYER = {
  radius: 0.35,
  /** Top of the head above the feet: what has to fit under a beam or through a doorway. */
  height: 1.8,
  /** Tallest step climbed without jumping. */
  stepUp: 0.4,
  eyeHeight: 1.65,
  walkSpeed: 2.4,
  runSpeed: 6.0,
  /** 1/s. How fast velocity approaches the wanted velocity: starting, stopping, in the air. */
  accel: 10,
  decel: 13,
  airControl: 1.5,
  gravity: 14,
  jumpSpeed: 4.1,
  /** Walking down a slope or a kerb: stay glued to the ground if it drops less than this in one step. */
  stepDown: 0.35,
  flySpeed: 14,
  flyFastSpeed: 70,
  maxPitch: (89.9 * Math.PI) / 180,
  /** Simulation rate. */
  hz: 60,
} as const;

export const FIXED_DT = 1 / PLAYER.hz;

export function createPlayerState(init: Partial<PlayerState> = {}): PlayerState {
  return { x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, yaw: 0, pitch: 0, grounded: true, mode: 'walk', tick: 0, ...init };
}

export function emptyCommand(yaw = 0, pitch = 0): PlayerCommand {
  return { moveX: 0, moveZ: 0, moveY: 0, run: false, jump: false, yaw, pitch };
}

export function clonePlayerState(s: PlayerState): PlayerState {
  return { ...s };
}

/** Unit vector on the ground plane for a compass heading: [x, z]. */
export function headingXZ(yaw: number): [number, number] {
  return [Math.sin(yaw), -Math.cos(yaw)];
}

export function wrapAngle(a: number): number {
  const t = (a + Math.PI) % (2 * Math.PI);
  return (t < 0 ? t + 2 * Math.PI : t) - Math.PI;
}
