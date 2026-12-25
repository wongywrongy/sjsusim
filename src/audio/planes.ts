/**
 * Jets on their way into San José airport. In normal operations arrivals come in over downtown ("north flow", see
 * README.md for the source), a few hundred meters south-west of campus and low, so they are part of the place.
 */
import type { Bank } from './bank';
import { type DayCurve, clamp, dbToGain, overDay, panTo } from './math';
import { Glide } from './mixer';
import { type Rng, between, waitFor } from './rng';
import { type Shot, playTake } from './shot';
import type { Frame, SoundLog } from './types';

/**
 * Closest point of the approach line to Tower Hall and the direction of flight, worked out from the runway's position
 * and heading: the line continues the runway to the south-east. Height is a 3 degree glide path at that distance.
 */
const LINE = { x: -507, z: 507, tx: -0.707, tz: -0.707, height: 190, speed: 70 } as const;
/** Slant distance from Tower Hall at the closest point: the level of the recording refers to it. */
const HOME = 740;

/** Arrivals per hour. The noise curfew runs from 23:30 to 6:30. An estimate for the busy hours. */
const ARRIVALS: DayCurve = [
  [6.4, 0],
  [6.6, 8],
  [9, 12],
  [16, 11],
  [22, 10],
  [23.4, 4],
  [23.5, 0],
];

export class Planes {
  private next: number;
  private shot: Shot | null = null;
  private when = 0;
  private gain: Glide | null = null;
  private pan: Glide | null = null;
  private level = 1;

  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly out: AudioNode,
    private readonly bank: Bank,
    private readonly rng: Rng,
    /** Seconds until the first one. */
    first = 0,
    private readonly log?: SoundLog,
  ) {
    this.next = ctx.currentTime + (first || between(rng, 25, 240));
  }

  update(f: Frame): void {
    const now = this.ctx.currentTime;
    if (this.shot) {
      if (now > this.shot.end) this.shot = null;
      else this.follow(f, now);
      return;
    }
    const rate = overDay(ARRIVALS, f.hours) / 3600;
    if (rate <= 0) return;
    // Have the recording ready in time.
    const sound = this.next - now < 20 ? this.bank.get('plane') : null;
    if (now < this.next) return;
    this.next = now + 75 + Math.min(600, waitFor(this.rng, rate));
    if (!sound) return;
    const number = Math.floor(this.rng() * sound.def.takes!.length);
    const take = sound.def.takes![number]!;
    this.shot = playTake(this.ctx, sound, { at: now + 0.02, take: number, gain: 0, rate: between(this.rng, 0.95, 1.04), pan: 0, lowpass: 3200, out: this.out, layer: 'plane', log: this.log });
    this.when = this.shot.start + (take.peak ?? take.dur / 2);
    this.level = dbToGain(between(this.rng, -4, 1));
    this.gain = new Glide(this.shot.gain.gain, 0, 0.0005);
    this.pan = new Glide(this.shot.pan!.pan, 0, 0.01);
    this.follow(f, now);
  }

  private follow(f: Frame, now: number): void {
    const along = LINE.speed * (now - this.when);
    const dx = LINE.x + LINE.tx * along - f.x;
    const dz = LINE.z + LINE.tz * along - f.z;
    // The recording swells and fades by itself; distance here is to the flight line.
    const side = Math.abs((f.x - LINE.x) * LINE.tz - (f.z - LINE.z) * LINE.tx);
    this.gain!.to(this.level * clamp(HOME / Math.hypot(side, LINE.height), 0.4, 1.6), now, 0.5);
    // Overhead sounds are never hard left or right.
    this.pan!.to(panTo(dx, dz, f.yaw) * 0.7, now, 0.4);
  }
}
