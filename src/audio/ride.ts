/**
 * The bike. It reads the ride track's own state (src/ride/state.ts): speed, surface, pedalling, braking and its list
 * of events. Any object of the same shape works, so another vehicle can use it too.
 *
 *   tires     a rolling recording by surface; joints in concrete tick once per wheel; bricks buzz with speed
 *   hub       the freewheel ticks while coasting, the chain whirs while pedalling
 *   brakes    rubber on the rim while braking; skids as events
 *   air       wind past the ears, growing with the square of speed (also heard when running)
 *   events    mount, dismount, hop, land, bump, crash, scrape, skid
 */
import type { Bank } from './bank';
import { Bed } from './bed';
import { clamp, dbToGain, gainToDb, ramp } from './math';
import { OFF } from './mix';
import { Picker, type Rng, between } from './rng';
import type { SoundId } from './sounds.gen';
import { playTake } from './shot';
import { BRICK_SPEED, type SynthId } from './synth';
import type { SoundLog, Surface } from './types';

export interface RideEventLike {
  /** Counts up; each number is played once. */
  n: number;
  kind: string;
  strength: number;
  wheel?: 'front' | 'rear';
}

/** The part of `RideState` (src/ride) that can be heard. */
export interface RideLike {
  surface: string;
  pedalling: number;
  braking: number;
  crank?: number;
  frontAir?: number;
  rearAir?: number;
  events?: readonly RideEventLike[];
}

interface Feel {
  /** Which rolling recording, its level and its brightness. */
  tire: 'tire_hard' | 'tire_soft';
  gain: number;
  tone: number;
  /** Meters between joints that tick, 0 = none. */
  joints: number;
  bricks: boolean;
}

const HARD: Feel = { tire: 'tire_hard', gain: 0, tone: 6500, joints: 1.5, bricks: false };
/** By the ride track's surface names. */
const FEEL: Readonly<Record<string, Feel>> = {
  concrete: HARD,
  plates: { ...HARD, joints: 3 },
  steps: { ...HARD, joints: 0.3 },
  water: { ...HARD, joints: 0 },
  court: { ...HARD, gain: -1, joints: 0 },
  asphalt: { ...HARD, gain: 2, tone: 9000, joints: 0 },
  brick: { ...HARD, gain: 1, tone: 5500, joints: 0, bricks: true },
  paving: { ...HARD, gain: 1, tone: 5500, joints: 0, bricks: true },
  grass: { tire: 'tire_soft', gain: -4, tone: 2600, joints: 0, bricks: false },
  soil: { tire: 'tire_soft', gain: 1, tone: 8000, joints: 0, bricks: false },
  dirt: { tire: 'tire_soft', gain: 1, tone: 8000, joints: 0, bricks: false },
  mulch: { tire: 'tire_soft', gain: -1, tone: 4500, joints: 0, bricks: false },
};
export const rideFeel = (surface: string): Feel => FEEL[surface] ?? HARD;

export interface RideMix {
  tire: number;
  tireRate: number;
  tireTone: number;
  bricks: number;
  bricksRate: number;
  hub: number;
  hubRate: number;
  chain: number;
  chainRate: number;
  rub: number;
}
export const emptyRideMix = (): RideMix => ({ tire: OFF, tireRate: 1, tireTone: 6000, bricks: OFF, bricksRate: 1, hub: OFF, hubRate: 1, chain: OFF, chainRate: 1, rub: OFF });

/** Levels in dB at a speed in m/s. Pure. `down` is false while both wheels are in the air. */
export function rideMix(speed: number, feel: Feel, pedalling: number, braking: number, down: boolean, out: RideMix): RideMix {
  const v = Math.abs(speed);
  const rolling = v < 0.15 || !down ? OFF : clamp(20 * Math.log10(v / 6), -32, 5);
  out.tire = rolling + feel.gain - 1;
  out.tireRate = clamp(0.72 + v * 0.05, 0.75, 1.3);
  out.tireTone = feel.tone * (0.35 + 0.65 * ramp(v, 0.5, 7));
  // The synthesized sounds are about 10 dB hotter than the recordings.
  out.bricks = feel.bricks ? rolling - 9 : OFF;
  out.bricksRate = clamp(v / BRICK_SPEED, 0.2, 2.2);
  const coasting = (1 - ramp(pedalling, 0.05, 0.4)) * ramp(v, 0.4, 2);
  out.hub = gainToDb(coasting) - 4;
  // The recorded freewheel ticks as it does at about 4 m/s.
  out.hubRate = clamp(v / 4, 0.35, 2);
  out.chain = gainToDb(ramp(pedalling, 0.05, 0.6) * ramp(v, 0.2, 2.5));
  out.chainRate = clamp(0.8 + v * 0.03, 0.8, 1.15);
  out.rub = gainToDb(ramp(braking, 0.05, 0.8) * ramp(v, 0.2, 4)) - 13;
  return out;
}

/** Wind past the ears in dB: silent below a run, strong at a sprint. Pure. */
export const airLevel = (speed: number): number => (speed < 3 ? OFF : clamp(40 * Math.log10(speed / 12.5), -32, 4));

/** Meters between the axles. */
const WHEELBASE = 1.08;

/** Counts joints passing under two wheels, the rear one a wheelbase behind. Pure. */
export class Joints {
  private rolled = 0;
  /** Bits: 1 front wheel, 2 rear wheel. One tick per wheel and update at most. */
  advance(meters: number, spacing: number): number {
    if (spacing <= 0) {
      this.rolled = 0;
      return 0;
    }
    const from = this.rolled > 1e4 ? this.rolled % spacing : this.rolled;
    const to = from + Math.max(0, meters);
    this.rolled = to;
    const passed = (behind: number): boolean => Math.floor((to - behind) / spacing) > Math.floor((from - behind) / spacing);
    return (passed(0) ? 1 : 0) | (passed(WHEELBASE) ? 2 : 0);
  }
}

type BedName = 'tire' | 'bricks' | 'hub' | 'chain' | 'rub' | 'air';

export class RideSound {
  private readonly beds: Record<BedName, Bed>;
  private readonly mix = emptyRideMix();
  private readonly joints = new Joints();
  private readonly picker: Picker;
  private tireFile: 'tire_hard' | 'tire_soft' = 'tire_hard';
  private lastEvent = -1;
  private scrapeAt = 0;
  private riding = false;

  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly out: AudioNode,
    private readonly bank: Bank,
    private readonly synth: (id: SynthId) => AudioBuffer,
    private readonly rng: Rng,
    private readonly log?: SoundLog,
  ) {
    this.picker = new Picker(rng, 2);
    const make = (name: BedName, width: number, stretch: [number, number], fade: number, maxRate = 1, filter = false): Bed => new Bed(ctx, out, rng, { stretch, fade, maxRate, width, filter }, 'ride', name, log);
    this.beds = {
      tire: make('tire', 0.35, [2.5, 6], 0.5, 1.3, true),
      bricks: make('bricks', 0.2, [1.2, 2.2], 0.25, 2.2),
      hub: make('hub', 0.12, [1.5, 3.5], 0.3, 2),
      chain: make('chain', 0.2, [1.5, 5], 0.35, 1.15),
      rub: make('rub', 0.2, [1, 2], 0.25),
      air: make('air', 0.9, [2.5, 4], 0.6, 1, true),
    };
  }

  /** `ride` is null when nobody is on the bike; `speed` is the player's speed either way. */
  update(dt: number, speed: number, ride: RideLike | null): void {
    const now = this.ctx.currentTime;
    const m = this.mix;
    const air = airLevel(ride ? speed : speed - 1.5);
    this.bed('air', air, now, 0.2, () => this.synth('gust'));
    this.beds.air.tone(350 + 110 * speed, now, 0.2);

    if (!ride) {
      if (this.riding) {
        for (const name of ['tire', 'bricks', 'hub', 'chain', 'rub'] as const) this.beds[name].update(now, 0, 0.05, null);
        if (!this.beds.tire.running && !this.beds.hub.running && !this.beds.chain.running && !this.beds.bricks.running && !this.beds.rub.running) this.riding = false;
      }
      return;
    }
    this.riding = true;
    const feel = rideFeel(ride.surface);
    const down = !((ride.frontAir ?? 0) > 0.05 && (ride.rearAir ?? 0) > 0.05);
    rideMix(speed, feel, ride.pedalling, ride.braking, down, m);

    // A new kind of ground: let the old recording go and start the other.
    if (feel.tire !== this.tireFile) {
      this.beds.tire.stop();
      this.tireFile = feel.tire;
    }
    this.bed('tire', m.tire, now, 0.06, () => this.file(feel.tire));
    this.beds.tire.rate(m.tireRate, now);
    this.beds.tire.tone(m.tireTone, now, 0.1);
    this.bed('bricks', m.bricks, now, 0.05, () => this.synth('bricks'));
    this.beds.bricks.rate(m.bricksRate, now);
    this.bed('hub', m.hub, now, 0.04, () => this.file('hub'));
    this.beds.hub.rate(m.hubRate, now);
    // The chain pulls twice per turn of the cranks.
    const pull = ride.crank === undefined ? 0 : 2 * Math.abs(Math.sin(ride.crank)) - 1;
    this.bed('chain', m.chain === OFF ? OFF : m.chain + 2.5 * pull, now, 0.05, () => this.file('chain'));
    this.beds.chain.rate(m.chainRate, now);
    this.bed('rub', m.rub, now, 0.05, () => this.synth('rub'));

    const hit = down ? this.joints.advance(speed * dt, feel.joints) : 0;
    const tick = clamp(-13 + 9 * Math.log10(Math.max(speed, 0.5) / 5), -26, -9);
    if (hit & 1) this.take('joint', now, tick, 1);
    if (hit & 2) this.take('joint', now, tick - 1.5, 0.92);
    this.events(ride.events, now);
  }

  /** Bell, and anything else a game wants from the bike. */
  play(label: string, gainDb = 0): void {
    this.take(label, this.ctx.currentTime, gainDb, 1);
  }

  private events(list: readonly RideEventLike[] | undefined, now: number): void {
    const newest = list?.[list.length - 1]?.n;
    if (newest === undefined) return;
    // First look at a list with a history, or a new ride: only the latest event is news.
    if (this.lastEvent < 0 || newest < this.lastEvent) this.lastEvent = newest - 1;
    for (const e of list!) {
      if (e.n <= this.lastEvent) continue;
      this.lastEvent = e.n;
      const s = e.strength;
      if (e.kind === 'mount' || e.kind === 'dismount') this.take(e.kind, now, -6, 1);
      else if (e.kind === 'hop') this.take('bump', now, -14, 1.12);
      else if (e.kind === 'land') this.take('land', now, -10 + 10 * ramp(s, 0.6, 4), e.wheel === 'rear' ? 0.95 : 1);
      else if (e.kind === 'bump') this.take('bump', now, -15 + 12 * ramp(s, 0.6, 3.5), e.wheel === 'rear' ? 0.93 : 1.02);
      else if (e.kind === 'crash') this.take('crash', now, -12 + 14 * ramp(s, 0.5, 6), 1);
      else if (e.kind === 'skid') this.take('skid', now, -8 + 8 * ramp(s, 2, 9), 1);
      else if (e.kind === 'scrape' && now > this.scrapeAt) {
        this.scrapeAt = now + 0.5;
        this.take('scrape', now, -12 + 8 * ramp(s, 0.2, 3), 1);
      }
    }
  }

  private take(label: string, at: number, gainDb: number, pitch: number): void {
    const sound = this.bank.get('bike');
    if (!sound) return;
    const takes = sound.def.takes!;
    if (!takes.some((t) => t.label === label)) return;
    const take = this.picker.pick(takes.length, (i) => (takes[i]!.label === label ? 1 : 0));
    playTake(this.ctx, sound, { at, take, gain: dbToGain(gainDb + between(this.rng, -1.5, 1)), rate: pitch * between(this.rng, 0.96, 1.04), out: this.out, layer: 'ride', log: this.log });
  }

  private file(id: SoundId): AudioBuffer | null {
    return this.bank.get(id)?.buffer ?? null;
  }

  private bed(name: BedName, db: number, now: number, glide: number, buffer: () => AudioBuffer | null): void {
    const gain = db <= -55 ? 0 : dbToGain(db);
    const bed = this.beds[name];
    if (gain === 0 && !bed.running) return;
    bed.update(now, gain, glide, buffer());
  }

  dispose(): void {
    for (const b of Object.values(this.beds)) b.dispose();
  }
}
