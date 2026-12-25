/**
 * A sound that is all around: one mono recording played by two texture players, one per ear, always at different
 * places in the file. That gives a wide, natural stereo image for half the download.
 */
import { clamp } from './math';
import { Glide } from './mixer';
import type { Rng } from './rng';
import { type TextureOptions, TexturePlayer } from './texture';
import type { LayerId, SoundLog } from './types';

/** Below this a bed is switched off after a while. */
const SILENT = 0.0008;
/** Two uncorrelated ears add up to twice the power of one recording; this takes it back out. */
const BOTH_EARS = Math.SQRT1_2;

export interface BedOptions extends TextureOptions {
  /** 0 = both ears the same place, 1 = one ear each. */
  width?: number;
  /** Adds a low-pass filter that can be moved with `tone`. */
  filter?: boolean;
}

export class Bed {
  private readonly level: GainNode;
  private readonly gain: Glide;
  private readonly sides: { pan: StereoPannerNode; glide: Glide; home: number }[] = [];
  private readonly filter: BiquadFilterNode | null = null;
  private readonly cutoff: Glide | null = null;
  private readonly players: TexturePlayer[] = [];
  private quietSince = -1;
  running = false;

  constructor(
    private readonly ctx: BaseAudioContext,
    out: AudioNode,
    private readonly rng: Rng,
    private readonly options: BedOptions,
    private readonly layer: LayerId,
    private readonly name: string,
    private readonly log?: SoundLog,
  ) {
    this.level = ctx.createGain();
    this.gain = new Glide(this.level.gain, 0, 0.0005);
    let head: AudioNode = this.level;
    if (options.filter) {
      this.filter = ctx.createBiquadFilter();
      this.filter.type = 'lowpass';
      this.filter.Q.value = 0.5;
      this.cutoff = new Glide(this.filter.frequency, 18000, 40);
      this.filter.connect(this.level);
      head = this.filter;
    }
    const width = options.width ?? 1;
    for (const home of [-width, width]) {
      const pan = ctx.createStereoPanner();
      pan.connect(head);
      this.sides.push({ pan, glide: new Glide(pan.pan, home, 0.02), home });
    }
    this.level.connect(out);
  }

  /**
   * Set the level (linear gain) and keep the players fed. `buffer` may be null while it loads: the bed then waits
   * and fades in when it arrives. Returns true while the bed needs its recording.
   */
  update(now: number, gain: number, glide: number, buffer: AudioBuffer | null): boolean {
    const wanted = gain > SILENT;
    if (wanted && buffer && !this.running) {
      for (let i = 0; i < 2; i++) this.players[i] = new TexturePlayer(this.ctx, buffer, this.sides[i]!.pan, this.rng, this.options, i ? [this.players[0]!] : [], this.log, this.layer, this.name);
      this.running = true;
    }
    if (!this.running) return wanted;
    this.gain.to(wanted ? gain * BOTH_EARS : 0, now, glide);
    if (wanted) this.quietSince = -1;
    else if (this.quietSince < 0) this.quietSince = now;
    else if (now - this.quietSince > 8 * glide + 0.5) {
      this.stop();
      return false;
    }
    for (const p of this.players) p.update(now);
    return true;
  }

  /** Lean to one side, -1 .. 1, keeping some width. */
  balance(lean: number, now: number): void {
    for (const s of this.sides) s.glide.to(clamp(s.home + lean * 0.7, -1, 1), now, 0.25);
  }

  tone(hz: number, now: number, glide = 0.4): void {
    this.cutoff?.to(hz, now, glide);
  }

  rate(rate: number, now: number, glide = 0.08): void {
    for (const p of this.players) p.setRate(rate, now, glide);
  }

  stop(): void {
    for (const p of this.players) p.stop();
    this.players.length = 0;
    this.running = false;
    this.quietSince = -1;
    this.gain.to(0, this.ctx.currentTime, 0.001);
  }

  dispose(): void {
    this.stop();
    for (const s of this.sides) s.pan.disconnect();
    this.filter?.disconnect();
    this.level.disconnect();
  }
}
