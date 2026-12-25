/**
 * The one way a sound is held for longer than its file: random stretches of the recording, each fading into the
 * next. There is no loop point, so there is nothing to hear repeating, and `loop = true` is never used.
 *
 *   stretch A  /~~~~~~~~\
 *   stretch B          /~~~~~~~~~~\         every stretch starts somewhere else in the file
 *   stretch C                    /~~~~~
 *
 * Neighbours are different parts of the same recording, so they are uncorrelated and equal-power fades keep the level.
 */
import { type Rng, between } from './rng';
import type { LayerId, SoundLog } from './types';

export interface TextureOptions {
  /** Shortest and longest stretch, seconds. Shortened when the file is short. */
  stretch: readonly [number, number];
  /** Crossfade, seconds. */
  fade: number;
  /** Fastest playback that will be asked for (wheels). */
  maxRate?: number;
}

/** Never played: the first and last moments of a file, where MP3 encoders leave silence. */
export const EDGE = 0.06;
/** Voices on the same file keep this far apart in it, or they would comb-filter each other. */
export const MIN_GAP = 0.7;
/** Stretches are scheduled this far ahead, so a stalled frame never leaves a hole. */
export const AHEAD = 4;

const FADE_POINTS = 65;
export const FADE_IN = Float32Array.from({ length: FADE_POINTS }, (_, i) => Math.sin((i / (FADE_POINTS - 1)) * (Math.PI / 2)));
export const FADE_OUT = Float32Array.from({ length: FADE_POINTS }, (_, i) => Math.cos((i / (FADE_POINTS - 1)) * (Math.PI / 2)));
FADE_OUT[FADE_POINTS - 1] = 0;

/** How long the next stretch lasts. At least two fades and a bit, at most what leaves room to start elsewhere. */
export function stretchLength(rng: Rng, duration: number, options: TextureOptions): number {
  const usable = (duration - 2 * EDGE) / (options.maxRate ?? 1);
  const longest = Math.min(options.stretch[1], usable * 0.65);
  const shortest = Math.min(options.stretch[0], longest);
  return Math.max(between(rng, shortest, longest), 2 * options.fade + 0.05);
}

/**
 * Where in the file the next stretch starts, given where the other voices on the same file will be at that moment
 * (`busy`). Takes the first try that keeps its distance, else the best of a dozen.
 */
export function pickOffset(rng: Rng, duration: number, need: number, busy: readonly number[], gap = MIN_GAP): number {
  const last = Math.max(EDGE, duration - EDGE - need);
  let best = EDGE;
  let bestGap = -1;
  for (let i = 0; i < 12; i++) {
    const at = between(rng, EDGE, last);
    let nearest = Infinity;
    for (const b of busy) nearest = Math.min(nearest, Math.abs(b - at));
    if (nearest >= gap) return at;
    if (nearest > bestGap) [best, bestGap] = [at, nearest];
  }
  return best;
}

interface Voice {
  src: AudioBufferSourceNode;
  gain: GainNode;
  start: number;
  end: number;
  offset: number;
}

export class TexturePlayer {
  private readonly voices: Voice[] = [];
  private nextAt = -1;
  private rate = 1;
  private readonly busy: number[] = [];

  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly buffer: AudioBuffer,
    private readonly out: AudioNode,
    private readonly rng: Rng,
    private readonly options: TextureOptions,
    /** Players on the same file that sound at the same time (the other ear). */
    private readonly peers: readonly TexturePlayer[] = [],
    private readonly log?: SoundLog,
    private readonly layer: LayerId = 'places',
    private readonly name = '',
  ) {}

  /** Keep the next stretches scheduled. Call a few times a second or more. */
  update(now: number): void {
    for (let i = this.voices.length - 1; i >= 0; i--) {
      const v = this.voices[i]!;
      if (now <= v.end + 0.1) continue;
      v.src.disconnect();
      v.gain.disconnect();
      this.voices.splice(i, 1);
    }
    // First start, or time was lost: begin now instead of catching up.
    if (this.nextAt < now) this.nextAt = now + 0.01;
    while (this.nextAt < now + AHEAD) this.schedule(this.nextAt);
  }

  setRate(rate: number, now: number, glide: number): void {
    const max = this.options.maxRate ?? 1;
    const r = Math.min(rate, max);
    if (Math.abs(r - this.rate) < 0.004) return;
    this.rate = r;
    for (const v of this.voices) v.src.playbackRate.setTargetAtTime(r, now, glide);
  }

  /** Cut everything. Fade the output first. */
  stop(): void {
    for (const v of this.voices) {
      try {
        v.src.stop();
      } catch {
        // never started: a stretch that was still waiting
      }
      v.src.disconnect();
      v.gain.disconnect();
    }
    this.voices.length = 0;
    this.nextAt = -1;
  }

  /** Where each voice will be in the file at time `t`. */
  private positionsAt(t: number, into: number[]): void {
    for (const v of this.voices) if (t < v.end + 0.5) into.push(v.offset + (t - v.start) * this.rate);
  }

  private schedule(at: number): void {
    const { buffer, options } = this;
    const length = stretchLength(this.rng, buffer.duration, options);
    const need = length * (options.maxRate ?? 1);
    this.busy.length = 0;
    this.positionsAt(at, this.busy);
    for (const p of this.peers) p.positionsAt(at, this.busy);
    const offset = pickOffset(this.rng, buffer.duration, need, this.busy);

    const src = this.ctx.createBufferSource();
    src.buffer = buffer;
    src.playbackRate.value = this.rate;
    const gain = this.ctx.createGain();
    gain.gain.value = 0;
    gain.gain.setValueCurveAtTime(FADE_IN, at, options.fade);
    gain.gain.setValueCurveAtTime(FADE_OUT, at + length - options.fade, options.fade);
    src.connect(gain).connect(this.out);
    src.start(at, offset);
    src.stop(at + length + 0.01);
    this.voices.push({ src, gain, start: at, end: at + length, offset });
    this.nextAt = at + length - options.fade;
    this.log?.({ start: at, end: at + length, layer: this.layer, sound: this.name, fade: options.fade });
  }
}
