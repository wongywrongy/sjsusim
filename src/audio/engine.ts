/**
 * Everything you hear in the world, put together. Runs on any audio context: the game gives it a live one, the checks
 * an offline one. It is told where the player is and what time it is, and nothing else; its only clock is
 * `ctx.currentTime` and its only randomness is the seed.
 *
 * `update()` is meant to cost next to nothing: footsteps and wheels every frame, everything else ten times a second.
 */
import type { Bank } from './bank';
import { Bed } from './bed';
import { Birds } from './birds';
import { Fixtures } from './fixtures';
import { synthData } from './made';
import { clamp, dbToGain } from './math';
import type { Mixer } from './mixer';
import { ambienceMix, emptyMix } from './mix';
import type { MoverList } from './mover-list';
import { Movers } from './movers';
import { type Places, emptyPlace } from './places';
import { Planes } from './planes';
import { type RideLike, RideSound } from './ride';
import { type Rng, createRng } from './rng';
import type { SoundId } from './sounds.gen';
import { Footsteps, STEP_SOUND } from './steps';
import { SYNTH_RATE, type SynthId } from './synth';
import { Traffic } from './traffic';
import type { Frame, LayerId, SoundLog, Surface } from './types';

export interface EngineOptions {
  ctx: BaseAudioContext;
  mixer: Mixer;
  bank: Bank;
  places: Places;
  /** Same seed, same input: same sound. */
  seed: number;
  /** Fewer simultaneous voices, for phones. */
  light?: boolean;
  /** Overrides the map's idea of the ground, for example with the drawn ground. Null = no opinion. */
  surfaceAt?: (x: number, z: number) => Surface | null;
  /** Moving things other systems own. */
  movers?: MoverList;
  /** Only these layers. For the checks and the lab. */
  only?: ReadonlySet<LayerId>;
  /** Seconds until the first plane. For the checks. */
  planeAfter?: number;
  /** Only fixtures of this kind. For the checks and the lab. */
  onlyFixtures?: string;
  log?: SoundLog;
}

/** Seconds between looks at the surroundings. */
const SLOW = 0.1;
/** Meters in one update that can only be a teleport. */
const JUMP = 6;

/** Levels in dB on top of the mix, per bed: how the recordings sit against each other. */
const TRIM = { city: 0, avenue: 0, wind: 0, crickets: 0, people: 0 } as const;
type BedId = keyof typeof TRIM;

export class SoundEngine {
  readonly place = emptyPlace();
  readonly mix = emptyMix();
  surface: Surface = 'concrete';
  private readonly beds: Partial<Record<BedId, Bed>> = {};
  private readonly steps: Footsteps | null;
  private readonly traffic: Traffic | null;
  private readonly birds: Birds | null;
  private readonly planes: Planes | null;
  private readonly fixtures: Fixtures | null;
  private readonly movers: Movers | null;
  readonly ride: RideSound | null;
  private readonly synths = new Map<SynthId, AudioBuffer>();
  private realCars = false;
  private slowAt = -1;
  private lastX = Number.NaN;
  private lastZ = Number.NaN;

  constructor(private readonly options: EngineOptions) {
    const { ctx, mixer, bank, places, log, light } = options;
    const on = (layer: LayerId): boolean => !options.only || options.only.has(layer);
    // One stream of random numbers per part, so muting one does not change the others.
    const rng = (k: number): Rng => createRng(options.seed * 7919 + k * 104729);
    const ambience = mixer.bus('ambience');
    const bed = (id: BedId, k: number, stretch: [number, number], fade: number, filter = false, width = 1): void => {
      if (on(id)) this.beds[id] = new Bed(ctx, ambience, rng(k), { stretch, fade, filter, width }, id, id, log);
    };
    bed('city', 1, [9, 18], 3);
    bed('avenue', 2, [7, 15], 2.5, true);
    bed('wind', 3, [6, 13], 2, true);
    bed('crickets', 4, [6, 12], 2);
    bed('people', 5, [6, 13], 2, false, 0.8);
    this.traffic = on('passby') ? new Traffic(ctx, ambience, bank, rng(6), places, light ? 3 : 5, log) : null;
    this.birds = on('birds') ? new Birds(ctx, ambience, bank, rng(7), places, light ? 2 : 4, log) : null;
    this.planes = on('plane') ? new Planes(ctx, ambience, bank, rng(8), options.planeAfter, log) : null;
    this.fixtures = on('places') ? new Fixtures(ctx, mixer.bus('places'), bank, rng(9), places, light ? 2 : 3, log, options.onlyFixtures) : null;
    this.movers = on('movers') && options.movers ? new Movers(ctx, ambience, mixer.bus('steps'), bank, rng(12), places, options.movers, light ? 4 : 8, log) : null;
    this.steps = on('steps') ? new Footsteps(ctx, mixer.bus('steps'), bank, rng(10), log) : null;
    this.ride = on('ride') ? new RideSound(ctx, mixer.bus('ride'), bank, (id) => this.synth(id), rng(11), log) : null;
  }

  get voices(): { traffic: number; birds: number; fixtures: number; movers: number } {
    return { traffic: this.traffic?.voices ?? 0, birds: this.birds?.voices ?? 0, fixtures: this.fixtures?.count ?? 0, movers: this.movers?.playingCount ?? 0 };
  }

  /**
   * Leave the streets nearer than this to cars the game drives itself (see movers.ts): 0 = all vehicles are made up
   * here, 80 = only those farther than 80 m, Infinity = none. The hum of the city always stays.
   */
  set trafficFrom(meters: number) {
    if (this.traffic) this.traffic.from = meters;
    this.realCars = meters > 0;
  }

  private readonly surfaceAt = (x: number, z: number): Surface => (this.surface = this.options.surfaceAt?.(x, z) ?? this.options.places.surface.at(x, z));

  /** Every frame. `ride` is the bike being ridden, or null. */
  update(dt: number, f: Frame, ride: RideLike | null = null): void {
    const now = this.options.ctx.currentTime;
    const jumped = Math.hypot(f.x - this.lastX, f.z - this.lastZ) > JUMP;
    this.lastX = f.x;
    this.lastZ = f.z;
    const slow = now >= this.slowAt || jumped;
    if (slow) {
      const first = this.slowAt < 0;
      this.slowAt = now + SLOW;
      this.look(f, now, first || jumped);
    }
    this.movers?.update(dt, f, slow);
    if (!ride && !jumped) this.steps?.update(dt, f, this.surfaceAt);
    this.ride?.update(dt, Math.hypot(f.vx, f.vz), ride);
  }

  /** Look around: what is near, what time it is, and what that should sound like. */
  private look(f: Frame, now: number, fresh: boolean): void {
    const { places, bank } = this.options;
    places.info(f.x, f.z, this.place, fresh ? 4 : 1);
    ambienceMix(this.place, f.hours, f.wind, this.mix, this.realCars);
    if (fresh && this.steps) bank.get(STEP_SOUND[this.surfaceAt(f.x, f.z)]);

    const m = this.mix;
    const glide = fresh ? 0.5 : 0.9;
    this.bed('city', m.city, now, glide);
    this.bed('avenue', m.avenue, now, glide);
    this.bed('wind', m.wind, now, 0.5);
    this.bed('crickets', m.crickets, now, 1.5);
    this.bed('people', m.people, now, 1.2);
    // Turn the head and the street moves to the other ear.
    const { avenue, wind } = this.beds;
    const [right, ahead] = [Math.cos(f.yaw), Math.sin(f.yaw)];
    if (avenue) {
      avenue.balance(clamp(this.place.trafficX * right + this.place.trafficZ * ahead, -1, 1), now);
      avenue.tone(m.avenueTone, now);
    }
    if (wind) {
      wind.balance(clamp((this.place.treesX * right + this.place.treesZ * ahead) * 0.8, -1, 1), now);
      wind.tone(m.windTone, now);
    }
    this.traffic?.update(f, m.traffic);
    this.birds?.update(f, m.birds);
    this.planes?.update(f);
    this.fixtures?.update(f);
  }

  private bed(id: BedId, db: number, now: number, glide: number): void {
    const bed = this.beds[id];
    if (!bed) return;
    const gain = db <= -60 ? 0 : dbToGain(db + TRIM[id]);
    if (gain === 0 && !bed.running) return;
    bed.update(now, gain, glide, this.options.bank.get(id as SoundId)?.buffer ?? null);
  }

  private synth(id: SynthId): AudioBuffer {
    let buffer = this.synths.get(id);
    if (!buffer) {
      const { ctx } = this.options;
      const data = synthData(id);
      buffer = ctx.createBuffer(1, data.length, SYNTH_RATE[id]);
      buffer.copyToChannel(data, 0);
      this.synths.set(id, buffer);
    }
    return buffer;
  }

  /** What is loud right now, for the lab: level per bed in dB. */
  levels(): Record<BedId, number> {
    const m = this.mix;
    return { city: m.city, avenue: m.avenue, wind: m.wind, crickets: m.crickets, people: m.people };
  }

  dispose(): void {
    for (const b of Object.values(this.beds)) b.dispose();
    this.fixtures?.dispose();
    this.movers?.dispose();
    this.ride?.dispose();
  }
}
