/**
 * Vehicles going by on the real streets around the player: sound only, there is no car to see. Each direction of each
 * street runs its own clock: arrivals are random but come in groups, the way signals release them. A vehicle is a
 * recording of a pass-by, played so that its loudest moment falls where the street is nearest, and moved across the
 * stereo field along the street's real direction.
 *
 * Once the game has real cars (movers.ts), `from` keeps these to streets farther away.
 */
import type { Bank } from './bank';
import { clamp, dbToGain, panTo, ramp } from './math';
import { Glide } from './mixer';
import type { Places } from './places';
import { Picker, type Rng, between, waitFor } from './rng';
import { type Shot, playTake } from './shot';
import { type Street, type StreetPoint, emptyStreetPoint, nearestOnStreet } from './streets';
import type { Frame, SoundLog } from './types';

/** Beyond this a single car is part of the hum. */
export const HEARING = 130;
/** Level of the recordings refers to a listener this many meters from the lane. */
const NEAR = 6;

interface Lane {
  street: Street;
  point: StreetPoint;
  /** Vehicles still to be expected until the next one: counted down at the present rate, so it keeps up with the signals. */
  wait: number;
  /** Not before this: two cars in one lane keep their distance. */
  hold: number;
  phase: number;
  cycle: number;
}

interface Pass {
  shot: Shot;
  /** Point of closest approach and direction of travel when it was sent. */
  x: number;
  z: number;
  tx: number;
  tz: number;
  speed: number;
  /** Context time at that point. */
  when: number;
  level: number;
  blocked: boolean;
  gain: Glide;
  pan: Glide;
  tone: Glide;
}

/** How dense traffic is at time `t` within the signal cycle: groups with quiet stretches between them. Average 1. */
export function platoon(t: number, phase: number, cycle = 80, green = 0.45): number {
  const u = (((t / cycle + phase) % 1) + 1) % 1;
  const lull = 0.35;
  return u < green ? (1 - lull * (1 - green)) / green : lull;
}

/**
 * Where a street is in the signal cycle, as a share of it. Streets that cross take turns: while 4th Street waits, San
 * Fernando goes, so a corner is never quiet from both sides at once. Pure.
 */
export function signalPhase(s: Pick<Street, 'segments'>): number {
  let [x, z] = [0, 0];
  for (let i = 0; i < s.segments.length; i += 4) {
    x += Math.abs(s.segments[i + 2]! - s.segments[i]!);
    z += Math.abs(s.segments[i + 3]! - s.segments[i + 1]!);
  }
  return x > z ? 0.5 : 0;
}

/** Signals downtown run on one shared cycle; tens of seconds keep crossing streets in step. */
const sharedCycle = (seconds: number): number => Math.max(40, Math.round(seconds / 10) * 10);

/** Loudness of a vehicle `d` meters away, relative to the recording. */
export const distanceGain = (d: number): number => (NEAR * 1.6) / (NEAR * 0.6 + Math.max(d, 2));

/**
 * How near a vehicle comes to the listener at (dx, dz) from its closest point, driving along the unit vector (tx, tz).
 * That is the distance to the line it drives on, unless the street ends: 7th Street stops at San Fernando, but its
 * line runs on down the middle of the paseo. Pure.
 */
export const passDistance = (dx: number, dz: number, tx: number, tz: number): number => Math.max(Math.abs(dx * tz - dz * tx), Math.hypot(dx, dz) - 15);

export class Traffic {
  private readonly lanes: Lane[];
  private readonly passes: Pass[] = [];
  private readonly picker: Picker;
  private last = -1;
  /** Only streets at least this far away get vehicles from here. 0 = all of them, Infinity = none. */
  from = 0;

  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly out: AudioNode,
    private readonly bank: Bank,
    private readonly rng: Rng,
    private readonly places: Places,
    private readonly maxVoices: number,
    private readonly log?: SoundLog,
  ) {
    this.picker = new Picker(rng, 4);
    const start = rng();
    this.lanes = places.streets.filter((s) => s.flow >= 20).map((street) => ({ street, point: emptyStreetPoint(), wait: waitFor(rng, 1), hold: 0, phase: start + signalPhase(street), cycle: sharedCycle(street.cycle) }));
  }

  get voices(): number {
    return this.passes.length;
  }

  /** A few times a second. `share` is the hour's part of the busiest hour's traffic. */
  update(f: Frame, share: number): void {
    const now = this.ctx.currentTime;
    // After a stall the traffic goes on from here; nobody catches up.
    const passed = this.last < 0 ? 0 : Math.min(now - this.last, 0.5);
    this.last = now;
    for (const lane of this.lanes) {
      const p = nearestOnStreet(lane.street, f.x, f.z, lane.point);
      if (p.distance > HEARING || p.distance < this.from) continue;
      lane.wait -= (lane.street.flow / 3600) * share * platoon(now, lane.phase, lane.cycle, lane.street.green) * passed;
      if (lane.wait > 0 || now < lane.hold) continue;
      this.send(lane, f, now);
      lane.wait = waitFor(this.rng, 1);
      lane.hold = now + 0.9;
    }
    for (let i = this.passes.length - 1; i >= 0; i--) {
      if (now > this.passes[i]!.shot.end) this.passes.splice(i, 1);
      else this.follow(this.passes[i]!, f, now);
    }
  }

  private send(lane: Lane, f: Frame, now: number): void {
    const { point, street } = lane;
    if (this.passes.length >= this.maxVoices) return;
    const blocked = this.places.walls.between(f.x, f.z, point.x, point.z);
    if (distanceGain(point.distance) * (blocked ? 0.35 : 1) < 0.03) return;
    const sound = this.bank.get('passby');
    if (!sound) return;
    const takes = sound.def.takes!;
    // Trucks and motorcycles are the exception, and rarer at night.
    const take = this.picker.pick(takes.length, (i) => (/truck|bus|motorcycle/.test(takes[i]!.label ?? '') ? 0.22 : 1));
    // One of the lanes going this way, meters to the right of the street's line.
    const side = street.offset + (Math.floor(this.rng() * street.lanes) - (street.lanes - 1) / 2) * street.laneWidth;
    const x = point.x - point.tz * side;
    const z = point.z + point.tx * side;
    const rate = between(this.rng, 0.93, 1.07);
    const shot = playTake(this.ctx, sound, { at: now + 0.02, take, gain: 0, rate, pan: 0, lowpass: 12000, out: this.out, layer: 'passby', log: this.log });
    const pass: Pass = {
      shot,
      x,
      z,
      tx: point.tx,
      tz: point.tz,
      speed: street.speed * between(this.rng, 0.85, 1.15),
      when: shot.start + (takes[take]!.peak ?? takes[take]!.dur / 2) / rate,
      level: dbToGain(between(this.rng, -3, 2)),
      blocked,
      gain: new Glide(shot.gain.gain, 0, 0.0005),
      pan: new Glide(shot.pan!.pan, 0, 0.01),
      tone: new Glide(shot.filter!.frequency, 12000, 60),
    };
    this.passes.push(pass);
    this.follow(pass, f, now, true);
  }

  private follow(p: Pass, f: Frame, now: number, first = false): void {
    // The recording already swells and fades; distance here is how near it comes.
    const line = passDistance(f.x - p.x, f.z - p.z, p.tx, p.tz);
    const along = p.speed * (now + 0.05 - p.when);
    const dx = p.x + p.tx * along - f.x;
    const dz = p.z + p.tz * along - f.z;
    const gain = distanceGain(line) * p.level * (p.blocked ? 0.35 : 1);
    const pan = clamp(panTo(dx, dz, f.yaw), -0.9, 0.9);
    const tone = p.blocked ? 900 : 14000 - 11000 * ramp(line, 10, HEARING);
    if (first) {
      p.pan.param.value = pan;
      p.tone.param.value = tone;
    }
    p.gain.to(gain, now, first ? 0.12 : 0.2);
    p.pan.to(pan, now, 0.06);
    p.tone.to(tone, now, 0.2);
  }
}
