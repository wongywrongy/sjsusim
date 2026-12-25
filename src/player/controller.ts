/**
 * Glue between input, the fixed-step simulation and the camera.
 *
 *   update(dt)   read input once, run as many 60 Hz steps as the frame needs; after each one, `onStep`
 *   apply(...)   place the camera between the last two steps, so motion is smooth at any display rate
 *
 * This is where the fixed 60 Hz clock lives. The app hangs every system's step() on `onStep`, so the player and the
 * world advance together, player first, and there is one clock however many things step on it.
 *
 * `state` is the authoritative PlayerState (plain data). For multiplayer, send `state` or the commands from
 * `input.poll()`; nothing in here needs to change.
 */
import type { PerspectiveCamera, Vector3 } from 'three';
import type { PlayerInput } from './input';
import { type PlayerWorld, placeOnGround, setMode, stepPlayer } from './sim';
import { FIXED_DT, PLAYER, type PlayerCommand, type PlayerState, clonePlayerState, createPlayerState } from './state';

const MAX_STEPS_PER_FRAME = 8;

export class PlayerController {
  state: PlayerState = createPlayerState();
  /** The command used for the most recent steps. */
  command: PlayerCommand;
  /** Called after each fixed step of the player, with the step length in seconds. */
  onStep: ((dt: number) => void) | null = null;
  private prev: PlayerState = createPlayerState();
  private accumulator = 0;
  private eyeY = Number.NaN;

  constructor(
    readonly world: PlayerWorld,
    readonly input: PlayerInput,
  ) {
    this.command = input.poll(0);
  }

  update(dt: number): void {
    this.command = this.input.poll(dt);
    this.accumulator = Math.min(this.accumulator + dt, MAX_STEPS_PER_FRAME * FIXED_DT);
    while (this.accumulator >= FIXED_DT) {
      this.prev = clonePlayerState(this.state);
      stepPlayer(this.state, this.command, this.world, FIXED_DT);
      this.accumulator -= FIXED_DT; // before the hook: a teleport in there empties the accumulator itself
      this.onStep?.(FIXED_DT);
    }
    // The view never waits for a tick.
    this.state.yaw = this.command.yaw;
    this.state.pitch = this.command.pitch;
  }

  /**
   * How far the present is past the last fixed step, 0 to 1. Anything that moves in steps is drawn at
   * previous + (current - previous) * alpha, as `apply` does for the camera.
   */
  get alpha(): number {
    return this.accumulator / FIXED_DT;
  }

  /** Feet position and velocity for GameContext.player, and the camera at eye height. */
  apply(camera: PerspectiveCamera, position: Vector3, velocity: Vector3, dt = 0): void {
    const a = this.alpha;
    const p = this.prev;
    const s = this.state;
    const x = p.x + (s.x - p.x) * a;
    const y = p.y + (s.y - p.y) * a;
    const z = p.z + (s.z - p.z) * a;
    position.set(x, y, z);
    velocity.set(s.vx, s.vy, s.vz);

    // Ease the eye over small bumps in the ground; follow jumps, falls and teleports exactly.
    const target = y + PLAYER.eyeHeight;
    const smooth = s.mode === 'walk' && s.grounded && p.grounded && Number.isFinite(this.eyeY) && Math.abs(target - this.eyeY) < 0.6 && dt > 0;
    this.eyeY = smooth ? this.eyeY + (target - this.eyeY) * (1 - Math.exp(-22 * dt)) : target;

    camera.position.set(x, this.eyeY, z);
    camera.rotation.order = 'YXZ';
    camera.rotation.set(s.pitch, -s.yaw, 0);
    camera.updateMatrixWorld();
  }

  /**
   * Stand on the ground at (x, z), or at the nearest spot that is not inside a wall. Returns how far it had to move.
   * With `y` (feet): on that floor of a loaded building.
   */
  teleport(x: number, z: number, y?: number): number {
    if (this.state.mode !== 'walk') this.state.mode = 'walk';
    if (!placeOnGround(this.state, x, z, this.world, y)) return Number.POSITIVE_INFINITY;
    this.snap();
    return Math.hypot(this.state.x - x, this.state.z - z);
  }

  /** Free flight with the eye at exactly this point. */
  flyTo(eyeX: number, eyeY: number, eyeZ: number): void {
    setMode(this.state, 'fly', this.world);
    this.state.x = eyeX;
    const feet = eyeY - PLAYER.eyeHeight;
    // Inside a building the ground outdoors means nothing: its lower floor lies below it.
    this.state.y = this.world.floors?.near(eyeX, eyeZ) ? feet : Math.max(this.world.groundAt(eyeX, eyeZ), feet);
    this.state.z = eyeZ;
    this.state.vx = this.state.vy = this.state.vz = 0;
    this.snap();
  }

  setView(yaw: number, pitch: number): void {
    this.input.setView(yaw, pitch);
    this.state.yaw = this.input.yaw;
    this.state.pitch = this.input.pitch;
  }

  toggleFly(): void {
    setMode(this.state, this.state.mode === 'fly' ? 'walk' : 'fly', this.world);
    this.snap();
  }

  /** Eye position right now (not interpolated). */
  eye(): { x: number; y: number; z: number } {
    return { x: this.state.x, y: this.state.y + PLAYER.eyeHeight, z: this.state.z };
  }

  private snap(): void {
    this.prev = clonePlayerState(this.state);
    this.accumulator = 0;
    this.eyeY = Number.NaN;
  }
}
