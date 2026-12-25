/**
 * Single birds in real trees. A bird picks a perch from the tree list, sings a few phrases of its own species with
 * pauses, and stops. Only a handful at a time, never at night.
 */
import type { Bank, Sound } from './bank';
import { clamp, panTo } from './math';
import type { Places } from './places';
import { Picker, type Rng, between, waitFor } from './rng';
import { playTake } from './shot';
import type { Frame, SoundLog } from './types';

interface Singer {
  x: number;
  y: number;
  z: number;
  species: string;
  left: number;
  next: number;
  gain: number;
}

/**
 * How often each species turns up, by the label of its takes: the square root of how many times it was seen within
 * 550 m of campus on iNaturalist (README.md), because people photograph what sits still. Anything not listed counts 1.
 */
const COMMON: Readonly<Record<string, number>> = { junco: 2.2, phoebe: 1.9, crow: 1.6, robin: 1.5, towhee: 1.1, hummingbird: 1.1, dove: 1, finch: 0.8, wren: 0.8, goldfinch: 0.8, chickadee: 0.5, mockingbird: 0.4 };

export class Birds {
  private readonly singers: Singer[] = [];
  private next = -1;
  private readonly species: Picker;
  private readonly phrase: Picker;
  private names: string[] = [];
  private readonly ear: Int32Array = new Int32Array(64);

  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly out: AudioNode,
    private readonly bank: Bank,
    private readonly rng: Rng,
    private readonly places: Places,
    private readonly maxSingers: number,
    private readonly log?: SoundLog,
  ) {
    this.species = new Picker(rng, 2);
    this.phrase = new Picker(rng, 5);
  }

  get voices(): number {
    return this.singers.length;
  }

  /** `rate`: birds that start singing per second. */
  update(f: Frame, rate: number): void {
    const now = this.ctx.currentTime;
    if (rate <= 0 && !this.singers.length) {
      this.next = -1;
      return;
    }
    const sound = this.bank.get('birds');
    if (!sound) return;
    if (this.next < now - 0.5) this.next = now + Math.min(6, waitFor(this.rng, rate));
    if (now >= this.next) {
      if (this.singers.length < this.maxSingers) this.arrive(sound, f, now);
      this.next = now + clamp(waitFor(this.rng, rate), 0.4, 30);
    }
    for (let i = this.singers.length - 1; i >= 0; i--) {
      const s = this.singers[i]!;
      if (now < s.next) continue;
      if (s.left <= 0 || rate <= 0) {
        this.singers.splice(i, 1);
        continue;
      }
      s.left--;
      s.next = now + this.sing(sound, s, f, now) + between(this.rng, 0.8, 4.5);
    }
  }

  private arrive(sound: Sound, f: Frame, now: number): void {
    if (!this.names.length) this.names = [...new Set(sound.def.takes!.map((t) => t.label ?? 'bird'))];
    const species = this.names[this.species.pick(this.names.length, (i) => COMMON[this.names[i]!] ?? 1)]!;
    const perch = this.findPerch(f);
    this.singers.push({ ...perch, species, left: 1 + Math.floor(this.rng() * 4), next: now, gain: between(this.rng, 0.6, 1) });
  }

  /** A tree within 70 m, nearer ones more often; with no trees about, a wire or a roof edge a little way off. */
  private findPerch(f: Frame): { x: number; y: number; z: number } {
    const t = this.places.trees;
    let n = 0;
    // Reservoir of up to 64 trees in range.
    let seen = 0;
    for (let i = 0; i < t.length; i += 4) {
      const d2 = (t[i]! - f.x) ** 2 + (t[i + 2]! - f.z) ** 2;
      if (d2 > 4900 || d2 < 16) continue;
      seen++;
      if (n < this.ear.length) this.ear[n++] = i;
      else if (this.rng() < this.ear.length / seen) this.ear[Math.floor(this.rng() * n)] = i;
    }
    if (n === 0) {
      const a = this.rng() * 2 * Math.PI;
      const d = between(this.rng, 25, 60);
      return { x: f.x + Math.sin(a) * d, y: f.ground + 8, z: f.z + Math.cos(a) * d };
    }
    let best = this.ear[0]!;
    let bestD = Infinity;
    for (let k = 0; k < 2; k++) {
      const i = this.ear[Math.floor(this.rng() * n)]!;
      const d = Math.hypot(t[i]! - f.x, t[i + 2]! - f.z);
      if (d < bestD) [best, bestD] = [i, d];
    }
    return { x: t[best]!, y: t[best + 1]!, z: t[best + 2]! };
  }

  /** Returns how long the phrase lasts. */
  private sing(sound: Sound, s: Singer, f: Frame, now: number): number {
    const takes = sound.def.takes!;
    const take = this.phrase.pick(takes.length, (i) => ((takes[i]!.label ?? 'bird') === s.species ? 1 : 0));
    const dx = s.x - f.x;
    const dz = s.z - f.z;
    const d = Math.hypot(dx, s.y - f.y - 1.6, dz);
    const shot = playTake(this.ctx, sound, {
      at: now + 0.01,
      take,
      gain: (s.gain * 11) / (8 + d),
      rate: between(this.rng, 0.97, 1.03),
      pan: panTo(dx, dz, f.yaw),
      lowpass: clamp(15000 - 130 * d, 4500, 15000),
      out: this.out,
      layer: 'birds',
      log: this.log,
    });
    return shot.end - shot.start;
  }
}
