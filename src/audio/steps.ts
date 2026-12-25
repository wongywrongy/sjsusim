/**
 * Footsteps. The rhythm comes from speed, the sound from the surface, and every step differs a little: another take,
 * a few percent of pitch, a decibel or two, left and right foot.
 */
import type { Bank } from './bank';
import { dbToGain, lerp, ramp } from './math';
import { Picker, type Rng, between } from './rng';
import type { SoundId } from './sounds.gen';
import { playTake } from './shot';
import type { Frame, SoundLog, Surface } from './types';

/** Steps per second at a given speed in m/s: a stroll, the game's 2.4 m/s walk, its 6 m/s run. */
export function cadence(speed: number): number {
  if (speed <= 1.4) return lerp(1.2, 1.9, Math.max(0, speed) / 1.4);
  if (speed <= 2.4) return lerp(1.9, 2.3, speed - 1.4);
  return Math.min(3.2, lerp(2.3, 2.95, (speed - 2.4) / 3.6));
}

/** Steps are placed exactly in time, up to this long before they sound, so frame timing never makes a limp. */
const LOOK = 0.05;
const STANDING = 0.35;

/** Turns speed into step times. Pure. */
export class StepClock {
  private phase = 0.55;

  /** Seconds from now until a step that must be scheduled in this update, or -1. */
  advance(dt: number, speed: number): number {
    if (speed < STANDING) {
      this.phase = 0.55;
      return -1;
    }
    const rate = cadence(speed);
    // A long frame is one step at most, never a burst.
    this.phase = Math.min(this.phase + rate * dt, 1);
    const wait = (1 - this.phase) / rate;
    if (wait > LOOK) return -1;
    this.phase -= 1;
    return wait;
  }
}

/** Some files hold separate takes for running. Weights for the picker, or undefined where every take serves both. */
export function stepTakes(takes: readonly { label?: string }[], hard: boolean): ((i: number) => number) | undefined {
  const split = takes.some((t) => t.label === 'run') && takes.some((t) => t.label !== 'run');
  return split ? (i) => ((takes[i]!.label === 'run') === hard ? 1 : 0) : undefined;
}

export const STEP_SOUND: Readonly<Record<Surface, SoundId>> = { concrete: 'step_concrete', asphalt: 'step_asphalt', paving: 'step_paving', grass: 'step_grass', dirt: 'step_dirt' };

export class Footsteps {
  private readonly clock = new StepClock();
  private readonly pickers = new Map<SoundId, Picker>();
  private foot = 1;
  private airborne = false;
  private fall = 0;

  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly out: AudioNode,
    private readonly bank: Bank,
    private readonly rng: Rng,
    private readonly log?: SoundLog,
  ) {}

  /** `surfaceAt` is asked only when a foot comes down. */
  update(dt: number, f: Frame, surfaceAt: (x: number, z: number) => Surface): void {
    const now = this.ctx.currentTime;
    if (!f.grounded) {
      this.airborne = true;
      this.fall = Math.min(this.fall, f.vy);
      return;
    }
    if (this.airborne) {
      const hard = -this.fall;
      this.airborne = false;
      this.fall = 0;
      if (hard > 1.5) {
        // Both feet, a moment apart.
        const surface = surfaceAt(f.x, f.z);
        const gain = 3 + 5 * ramp(hard, 2, 7);
        this.play(surface, now, gain, 0.88, true);
        this.play(surface, now + between(this.rng, 0.02, 0.045), gain - 2, 0.94, true);
        return;
      }
    }
    const speed = Math.hypot(f.vx, f.vz);
    const wait = this.clock.advance(dt, speed);
    if (wait < 0) return;
    const run = ramp(speed, 3, 5);
    this.play(surfaceAt(f.x, f.z), now + wait, lerp(-10, 0, ramp(speed, 0.4, 2.4)) + 4 * run, 1 - 0.03 * run, run > 0.5);
  }

  /** One foot down. Also used for the foot that pushes a board. */
  play(surface: Surface, at: number, gainDb: number, pitch = 1, hard = false): void {
    const id = STEP_SOUND[surface];
    const sound = this.bank.get(id);
    if (!sound) return;
    let picker = this.pickers.get(id);
    if (!picker) this.pickers.set(id, (picker = new Picker(this.rng, 4)));
    const takes = sound.def.takes!;
    const take = picker.pick(takes.length, stepTakes(takes, hard));
    this.foot = -this.foot;
    playTake(this.ctx, sound, {
      at,
      take,
      gain: dbToGain(gainDb + between(this.rng, -1.8, 1.2) + (this.foot > 0 ? 0 : -0.6)),
      rate: pitch * between(this.rng, 0.95, 1.05),
      pan: this.foot * 0.09,
      out: this.out,
      layer: 'steps',
      log: this.log,
    });
  }
}
