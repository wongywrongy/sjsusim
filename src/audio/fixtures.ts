/**
 * Things that sound in one spot: fountains, pools, air handlers on roofs, the central plant. All of them are ranked by
 * how loud they are where you stand; only the loudest few play.
 */
import type { Bank } from './bank';
import { clamp, dbToGain, overDay, panTo } from './math';
import { Glide } from './mixer';
import type { Fixture, Places } from './places';
import type { Rng } from './rng';
import type { SoundId } from './sounds.gen';
import { TexturePlayer } from './texture';
import type { Frame, SoundLog } from './types';

/**
 * Which sources should play. Pure. `levels[i]` is how loud source i is here (linear). One that already plays keeps its
 * place until another is clearly louder (`stick`), so walking between two fountains does not make them flicker.
 */
export function chooseLoudest(levels: ArrayLike<number>, playing: ReadonlySet<number>, max: number, floor = 0.012, stick = 1.35): number[] {
  const rank = (i: number): number => levels[i]! * (playing.has(i) ? stick : 1);
  const heard: number[] = [];
  for (let i = 0; i < levels.length; i++) if (rank(i) > floor) heard.push(i);
  return heard.sort((a, b) => rank(b) - rank(a) || a - b).slice(0, max);
}

interface Voicing {
  sound: SoundId;
  /** Level at the edge of the source, dB. */
  gain: number;
  /** Meters over which it falls to a half. */
  half: number;
}
const VOICE: Readonly<Record<Fixture['kind'], Voicing>> = {
  fountain: { sound: 'fountain', gain: 0, half: 5 },
  pool: { sound: 'pool', gain: -3, half: 9 },
  air: { sound: 'air', gain: -7, half: 9 },
  plant: { sound: 'plant', gain: 0, half: 13 },
};

/** Swimmers by day; at night only the water against the edge. */
const POOL_DAY = [
  [5.5, 0.12],
  [7, 0.6],
  [12, 1],
  [18, 0.9],
  [20.5, 0.15],
] as const;

/** Loudness of a source at a distance in meters from its edge. Pure. */
export function fixtureLevel(f: Fixture, x: number, y: number, z: number, hours: number): number {
  const v = VOICE[f.kind];
  const flat = Math.max(0, Math.hypot(f.x - x, f.z - z) - f.radius);
  const d = Math.hypot(flat, f.y - y);
  if (d > 130) return 0;
  const day = f.kind === 'pool' ? overDay(POOL_DAY, hours) : 1;
  return dbToGain(v.gain) * day * (v.half / (v.half + d)) ** 1.35;
}

interface Voice {
  player: TexturePlayer;
  filter: BiquadFilterNode;
  pan: StereoPannerNode;
  gain: GainNode;
  level: Glide;
  side: Glide;
  tone: Glide;
  /** Set once it should fade out. */
  leaving: number;
}

export class Fixtures {
  private readonly voices = new Map<number, Voice>();
  private readonly playing = new Set<number>();
  private readonly levels: Float32Array;

  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly out: AudioNode,
    private readonly bank: Bank,
    private readonly rng: Rng,
    private readonly places: Places,
    private readonly max: number,
    private readonly log?: SoundLog,
    private readonly only?: string,
  ) {
    this.levels = new Float32Array(places.fixtures.length);
  }

  get count(): number {
    return this.playing.size;
  }
  isPlaying(index: number): boolean {
    return this.playing.has(index);
  }

  /** A few times a second. */
  update(f: Frame): void {
    const now = this.ctx.currentTime;
    const list = this.places.fixtures;
    const ear = f.y + 1.6;
    for (let i = 0; i < list.length; i++) this.levels[i] = this.only && list[i]!.kind !== this.only ? 0 : fixtureLevel(list[i]!, f.x, ear, f.z, f.hours);
    const chosen = chooseLoudest(this.levels, this.playing, this.max);
    for (const i of this.playing) if (!chosen.includes(i)) this.playing.delete(i);
    for (const i of chosen) this.playing.add(i);

    for (const i of this.playing) {
      const source = list[i]!;
      let v = this.voices.get(i);
      if (!v) {
        const sound = this.bank.get(VOICE[source.kind].sound);
        if (!sound) continue;
        v = this.open(sound.buffer, source);
        this.voices.set(i, v);
      }
      v.leaving = -1;
      const dx = source.x - f.x;
      const dz = source.z - f.z;
      const d = Math.hypot(dx, dz);
      // Out of sight round a corner: duller and quieter. Roofs are above the walls.
      const hidden = (source.kind === 'fountain' || source.kind === 'pool') && d > source.radius + 2 && this.places.walls.between(f.x, f.z, source.x, source.z);
      v.level.to(this.levels[i]! * (hidden ? 0.35 : 1), now, 0.35);
      v.side.to(panTo(dx, dz, f.yaw, source.radius + 3), now, 0.12);
      v.tone.to(hidden ? 1500 : clamp(16000 - 90 * d, 4000, 16000), now, 0.35);
      v.player.update(now);
    }
    for (const [i, v] of this.voices) {
      if (this.playing.has(i)) continue;
      if (v.leaving < 0) {
        v.leaving = now;
        v.level.to(0, now, 0.4);
      } else if (now - v.leaving > 3) {
        this.close(v);
        this.voices.delete(i);
        continue;
      }
      v.player.update(now);
    }
  }

  private open(buffer: AudioBuffer, source: Fixture): Voice {
    const { ctx } = this;
    const filter = ctx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.Q.value = 0.5;
    const pan = ctx.createStereoPanner();
    const gain = ctx.createGain();
    filter.connect(pan).connect(gain).connect(this.out);
    const player = new TexturePlayer(ctx, buffer, filter, this.rng, { stretch: [5, 11], fade: 1.2 }, [], this.log, 'places', VOICE[source.kind].sound);
    return { player, filter, pan, gain, level: new Glide(gain.gain, 0, 0.001), side: new Glide(pan.pan, 0, 0.01), tone: new Glide(filter.frequency, 9000, 60), leaving: -1 };
  }

  private close(v: Voice): void {
    v.player.stop();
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
