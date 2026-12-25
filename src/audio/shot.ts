/** Playing one take from a file: source -> (low-pass) -> (pan) -> gain -> out. Cleans up after itself. */
import type { Sound } from './bank';
import type { LayerId, SoundLog } from './types';

export interface ShotOptions {
  /** Context time. */
  at: number;
  take: number;
  /** Linear. */
  gain: number;
  rate?: number;
  pan?: number;
  /** Low-pass cutoff in Hz. Left out = no filter node. */
  lowpass?: number;
  out: AudioNode;
  layer: LayerId | 'ui';
  log?: SoundLog;
}

export interface Shot {
  src: AudioBufferSourceNode;
  gain: GainNode;
  pan: StereoPannerNode | null;
  filter: BiquadFilterNode | null;
  start: number;
  end: number;
}

/** Takes are faded and separated by silence in the file, so starting a hair early or late is safe. */
const MARGIN = 0.012;

export function playTake(ctx: BaseAudioContext, sound: Sound, o: ShotOptions): Shot {
  const take = sound.def.takes![o.take]!;
  const rate = o.rate ?? 1;
  const src = ctx.createBufferSource();
  src.buffer = sound.buffer;
  src.playbackRate.value = rate;
  const gain = ctx.createGain();
  gain.gain.value = o.gain;
  let tail: AudioNode = src;
  let filter: BiquadFilterNode | null = null;
  let pan: StereoPannerNode | null = null;
  if (o.lowpass !== undefined) {
    filter = ctx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.Q.value = 0.5;
    filter.frequency.value = o.lowpass;
    tail = tail.connect(filter);
  }
  if (o.pan !== undefined) {
    pan = ctx.createStereoPanner();
    pan.pan.value = o.pan;
    tail = tail.connect(pan);
  }
  tail.connect(gain).connect(o.out);
  const from = Math.max(0, take.at + sound.shift - MARGIN);
  const length = take.dur + 2 * MARGIN;
  const start = Math.max(o.at, ctx.currentTime);
  src.start(start, from, length);
  src.onended = () => {
    src.disconnect();
    filter?.disconnect();
    pan?.disconnect();
    gain.disconnect();
  };
  const end = start + length / rate;
  o.log?.({ start, end, layer: o.layer, sound: sound.id, fade: 0, take: o.take });
  return { src, gain, pan, filter, start, end };
}
