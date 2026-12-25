/**
 * Moving things that other systems own: cars, carts, bikes, people walking by. They say where each one is; this file
 * decides which of them are heard and how. Any number may be listed, only the loudest few play.
 *
 *   sound.add('car:17', 'car', { x, y, z, speed: 9 });     once
 *   sound.move('car:17', car);                              whenever it moves; `car` is your own state, it is copied
 *   sound.remove('car:17');                                 when it is gone
 */
import type { Bank } from './bank';
import { chooseLoudest } from './fixtures';
import { clamp, dbToGain, panTo, ramp } from './math';
import { Glide } from './mixer';
import type { Places } from './places';
import { rideFeel } from './ride';
import { Picker, type Rng, between, createRng } from './rng';
import { playTake } from './shot';
import type { SoundId } from './sounds.gen';
import { STEP_SOUND, StepClock, cadence, stepTakes } from './steps';
import { surfaceFromGround } from './surface';
import { TexturePlayer } from './texture';
import type { Frame, SoundLog } from './types';

export type MoverKind = 'car' | 'truck' | 'cart' | 'bike' | 'footsteps';

export interface MoverState {
  x: number;
  y: number;
  z: number;
  /** Meters per second. */
  speed: number;
  /** What it runs on: any surface name of the ground or the ride track. Default asphalt for vehicles, else concrete. */
  surface?: string;
}

export interface Mover extends Required<MoverState> {
  id: string;
  kind: MoverKind;
}

/** The list: plain data, no audio. It exists before the first click, so nobody has to ask whether sound is on. */
export class MoverList {
  readonly items = new Map<string, Mover>();

  add(id: string, kind: MoverKind, at: MoverState): void {
    const surface = at.surface ?? (kind === 'car' || kind === 'truck' ? 'asphalt' : 'concrete');
    this.items.set(id, { id, kind, x: at.x, y: at.y, z: at.z, speed: at.speed, surface });
  }
  /** Copies the numbers. An id that was never added is ignored. */
  move(id: string, at: MoverState): void {
    const m = this.items.get(id);
    if (!m) return;
    m.x = at.x;
    m.y = at.y;
    m.z = at.z;
    m.speed = at.speed;
    if (at.surface !== undefined) m.surface = at.surface;
  }
  remove(id: string): void {
    this.items.delete(id);
  }
  clear(): void {
    this.items.clear();
  }
}

interface Voicing {
  /** Rolling sound, its level in dB at `full` m/s and 6 m away, and the engine or motor when standing. */
  roll: SoundId;
  level: number;
  full: number;
  idle: SoundId | null;
  idleLevel: number;
}
const VOICE: Readonly<Record<Exclude<MoverKind, 'footsteps'>, Voicing>> = {
  car: { roll: 'car_roll', level: 0, full: 11, idle: 'car_idle', idleLevel: -9 },
  truck: { roll: 'car_roll', level: 3, full: 11, idle: 'car_idle', idleLevel: -3 },
  cart: { roll: 'car_roll', level: -13, full: 6, idle: null, idleLevel: 0 },
  bike: { roll: 'tire_hard', level: -6, full: 6, idle: null, idleLevel: 0 },
};
const HEARING = 140;

/** Loudness by distance: 1 at 6 m, half at about 16 m. Pure. */
const spread = (d: number): number => 9.6 / (3.6 + Math.max(d, 1.5));

/** How loud a mover is `d` meters away, linear. Tire noise grows about 9 dB with every doubling of speed. Pure. */
export function moverLevel(kind: MoverKind, speed: number, d: number): number {
  if (d > HEARING) return 0;
  if (kind === 'footsteps') return speed < 0.35 || d > 45 ? 0 : (2 / (1 + Math.max(d, 1))) * dbToGain(-8 + 10 * ramp(speed, 0.5, 5));
  const v = VOICE[kind];
  const roll = speed < 0.3 ? 0 : dbToGain(v.level + clamp(30 * Math.log10(speed / v.full), -40, 6));
  return spread(d) * Math.hypot(roll, v.idle ? dbToGain(v.idleLevel) : 0);
}

interface Voice {
  key: number;
  players: { player: TexturePlayer; level: GainNode; glide: Glide; idle: boolean }[];
  filter: BiquadFilterNode;
  pan: StereoPannerNode;
  gain: GainNode;
  loud: Glide;
  side: Glide;
  tone: Glide;
  clock: StepClock;
  picker: Picker;
  distance: number;
  blocked: boolean;
  look: number;
  leaving: number;
}

export class Movers {
  private readonly order: Mover[] = [];
  private readonly voices = new Map<string, Voice>();
  private readonly levels: number[] = [];
  private readonly playing = new Set<number>();
  private count = 0;

  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly out: AudioNode,
    private readonly stepsOut: AudioNode,
    private readonly bank: Bank,
    private readonly rng: Rng,
    private readonly places: Places,
    private readonly list: MoverList,
    private readonly max: number,
    private readonly log?: SoundLog,
  ) {}

  get playingCount(): number {
    return this.playing.size;
  }

  /** Every frame. With nothing listed it costs nothing. */
  update(dt: number, f: Frame, choose: boolean): void {
    if (!this.list.items.size && !this.voices.size) return;
    const now = this.ctx.currentTime;
    if (choose) this.choose(f);
    for (const i of this.playing) {
      const m = this.order[i]!;
      if (this.list.items.get(m.id) !== m) continue;
      let v = this.voices.get(m.id);
      if (!v) this.voices.set(m.id, (v = this.open()));
      v.leaving = -1;
      this.follow(m, v, f, dt, now, choose);
    }
    for (const [id, v] of this.voices) {
      const m = this.list.items.get(id);
      const at = m ? this.order.indexOf(m) : -1;
      if (at >= 0 && this.playing.has(at)) continue;
      if (v.leaving < 0) {
        v.leaving = now;
        v.loud.to(0, now, 0.12);
      } else if (now - v.leaving > 1) {
        this.close(v);
        this.voices.delete(id);
        continue;
      }
      for (const p of v.players) p.player.update(now);
    }
  }

  private choose(f: Frame): void {
    // Keep the places of those that already play, by id: the list's order may have changed.
    const kept = new Set([...this.playing].map((i) => this.order[i]!.id));
    this.order.length = 0;
    this.levels.length = 0;
    this.playing.clear();
    for (const m of this.list.items.values()) {
      if (kept.has(m.id)) this.playing.add(this.order.length);
      this.order.push(m);
      this.levels.push(moverLevel(m.kind, m.speed, Math.hypot(m.x - f.x, m.y - f.y, m.z - f.z)));
    }
    const chosen = chooseLoudest(this.levels, this.playing, this.max, 0.02);
    this.playing.clear();
    for (const i of chosen) this.playing.add(i);
  }

  private open(): Voice {
    const { ctx } = this;
    const filter = ctx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.Q.value = 0.5;
    const pan = ctx.createStereoPanner();
    const gain = ctx.createGain();
    filter.connect(pan).connect(gain).connect(this.out);
    // Each voice draws from its own stream, so one more car does not change how the others sound.
    const rng = createRng(++this.count * 7907 + Math.floor(this.rng() * 1e6));
    return { key: this.count, players: [], filter, pan, gain, loud: new Glide(gain.gain, 0, 0.0005), side: new Glide(pan.pan, 0, 0.01), tone: new Glide(filter.frequency, 9000, 60), clock: new StepClock(), picker: new Picker(rng, 4), distance: -1, blocked: false, look: 0, leaving: -1 };
  }

  private follow(m: Mover, v: Voice, f: Frame, dt: number, now: number, choose: boolean): void {
    const dx = m.x - f.x;
    const dz = m.z - f.z;
    const d = Math.hypot(dx, m.y - f.y, dz);
    if (choose) v.blocked = d > 4 && this.places.walls.between(f.x, f.z, m.x, m.z);
    if (m.kind === 'footsteps') {
      this.walk(m, v, d, panTo(dx, dz, f.yaw), now, dt);
      return;
    }
    const voicing = VOICE[m.kind];
    const feel = m.kind === 'bike' ? rideFeel(m.surface) : null;
    if (!v.players.length) {
      for (const [id, idle] of [
        [feel?.tire ?? voicing.roll, false],
        [voicing.idle, true],
      ] as const) {
        const sound = id && this.bank.get(id);
        if (!id || !sound) continue;
        const level = this.ctx.createGain();
        level.connect(v.filter);
        v.players.push({ player: new TexturePlayer(this.ctx, sound.buffer, level, createRng(v.key * 31 + (idle ? 7 : 3)), { stretch: [3, 7], fade: 0.6, maxRate: 1.5 }, [], this.log, 'movers', id), level, glide: new Glide(level.gain, 0, 0.0005), idle });
      }
      if (!v.players.length) return;
    }
    // Pitch falls as it goes by. Taken from the change of distance, so nobody has to send a velocity.
    const away = v.distance < 0 || dt <= 0 ? 0 : clamp((d - v.distance) / dt, -30, 30);
    v.distance = d;
    const doppler = 343 / (343 + away);
    const speed = Math.abs(m.speed);
    const rolling = speed < 0.3 ? 0 : dbToGain(voicing.level + (feel?.gain ?? 0) + clamp(30 * Math.log10(speed / voicing.full), -40, 6));
    // Revs climb and drop again with each gear.
    const revs = 0.95 + 0.42 * ((speed % 9) / 9) + 0.02 * speed;
    for (const p of v.players) {
      p.glide.to(p.idle ? dbToGain(voicing.idleLevel + 5 * ramp(speed, 0.5, 6)) : rolling, now, 0.1);
      p.player.setRate((p.idle ? revs : clamp(0.8 + speed * 0.02, 0.8, 1.2)) * doppler, now, 0.1);
      p.player.update(now);
    }
    v.loud.to(spread(d) * (v.blocked ? 0.35 : 1), now, 0.07);
    v.side.to(panTo(dx, dz, f.yaw), now, 0.05);
    v.tone.to(v.blocked ? 900 : (feel?.tone ?? 14000) - 9000 * ramp(d, 10, HEARING), now, 0.15);
  }

  private walk(m: Mover, v: Voice, d: number, pan: number, now: number, dt: number): void {
    const wait = v.clock.advance(dt, m.speed);
    if (wait < 0) return;
    const sound = this.bank.get(STEP_SOUND[surfaceFromGround(m.surface) ?? 'concrete']);
    if (!sound) return;
    playTake(this.ctx, sound, {
      at: now + wait,
      take: v.picker.pick(sound.def.takes!.length, stepTakes(sound.def.takes!, m.speed > 3.6)),
      gain: moverLevel('footsteps', m.speed, d) * (v.blocked ? 0.35 : 1) * dbToGain(between(this.rng, -2, 1)),
      // Everyone walks a little differently: a pitch of their own, and a cadence that fits their speed.
      rate: (0.9 + 0.2 * ((v.key * 0.618) % 1)) * between(this.rng, 0.96, 1.04) * (cadence(m.speed) > 2.6 ? 0.97 : 1),
      pan,
      lowpass: v.blocked ? 1200 : clamp(14000 - 180 * d, 3500, 14000),
      out: this.stepsOut,
      layer: 'movers',
      log: this.log,
    });
  }

  private close(v: Voice): void {
    for (const p of v.players) {
      p.player.stop();
      p.level.disconnect();
    }
    v.filter.disconnect();
    v.pan.disconnect();
    v.gain.disconnect();
  }

  dispose(): void {
    for (const v of this.voices.values()) this.close(v);
    this.voices.clear();
    this.playing.clear();
  }
}
