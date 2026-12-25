/**
 * Fetching and decoding. Nothing is requested before `open()`, and then only what is asked for: a sound is loaded the
 * first time something wants it and dropped again when memory runs over the budget.
 */
import { SOUNDS, type SoundId } from './sounds.gen';
import type { SoundDef } from './types';

/** What the engine needs from a bank. The checks use the same one with an offline context. */
export interface Bank {
  /** The decoded sound, or null while it is on its way. Asking is what starts the load. */
  get(id: SoundId): Sound | null;
}

export interface Sound {
  id: SoundId;
  def: SoundDef;
  buffer: AudioBuffer;
  /** Seconds to add to every position in the table: some decoders keep the MP3 encoder's delay, some remove it. */
  shift: number;
}

/**
 * Seconds between where the first sound should be and where it is. Works on the first channel. `onset` was measured
 * by the build script the same way: the first sample over a tenth of the peak of the first `window` seconds.
 */
export function onsetShift(samples: Float32Array, sampleRate: number, onset: number, window = 1.2): number {
  const n = Math.min(samples.length, Math.floor(window * sampleRate));
  let peak = 0;
  for (let i = 0; i < n; i++) peak = Math.max(peak, Math.abs(samples[i]!));
  if (peak < 1e-4) return 0;
  let first = 0;
  while (first < n && Math.abs(samples[first]!) < peak * 0.1) first++;
  const shift = first / sampleRate - onset;
  // Encoder delay is 25 to 60 ms late. Anything else is a measuring accident: leave the table alone.
  return shift > -0.03 && shift < 0.08 ? shift : 0;
}

export interface WebBankOptions {
  /** Folder that public/ is served from, ending in "/". */
  baseUrl: string;
  /** Rate to decode at: the context's own. */
  sampleRate: number;
  /** Decoded audio kept in memory, bytes. */
  budget?: number;
  /** Simultaneous downloads. */
  parallel?: number;
  onError?: (id: SoundId, error: Error) => void;
}

interface Entry {
  state: 'waiting' | 'loading' | 'ready' | 'failed';
  sound: Sound | null;
  /** When it was last asked for, milliseconds. */
  used: number;
  tries: number;
}

export class WebBank implements Bank {
  private readonly entries = new Map<SoundId, Entry>();
  private isOpen = false;
  private active = 0;
  /** Bytes fetched so far, for the lab and the report. */
  bytes = 0;

  constructor(private readonly options: WebBankOptions) {}

  /** Allow downloads from now on. */
  open(): void {
    this.isOpen = true;
    this.pump();
  }

  get(id: SoundId): Sound | null {
    let e = this.entries.get(id);
    if (!e) {
      e = { state: 'waiting', sound: null, used: 0, tries: 0 };
      this.entries.set(id, e);
      this.pump();
    }
    e.used = performance.now();
    return e.sound;
  }

  /** Load now and wait for it. */
  async load(id: SoundId): Promise<Sound> {
    this.isOpen = true;
    for (;;) {
      const s = this.get(id);
      if (s) return s;
      if (this.entries.get(id)!.state === 'failed') throw new Error(`could not load ${SOUNDS[id].file}`);
      await new Promise((r) => setTimeout(r, 15));
    }
  }

  /** Decoded bytes held now. */
  get memory(): number {
    let sum = 0;
    for (const e of this.entries.values()) if (e.sound) sum += e.sound.buffer.length * e.sound.buffer.numberOfChannels * 4;
    return sum;
  }

  /** Over budget: drop what nobody has asked for in 40 seconds, oldest first, until the rest fits. */
  trim(): void {
    const budget = this.options.budget ?? 48e6;
    if (this.memory <= budget) return;
    const now = performance.now();
    const idle = [...this.entries].filter(([, e]) => e.sound && now - e.used > 40_000).sort((a, b) => a[1].used - b[1].used);
    for (const [id] of idle) {
      this.entries.delete(id);
      if (this.memory <= budget) return;
    }
  }

  private pump(): void {
    if (!this.isOpen) return;
    for (const [id, e] of this.entries) {
      if (this.active >= (this.options.parallel ?? 2)) return;
      if (e.state !== 'waiting') continue;
      e.state = 'loading';
      this.active++;
      this.fetchOne(id, e)
        .catch((error: Error) => {
          // One retry, later; then stay silent rather than asking again and again.
          e.tries++;
          e.state = 'failed';
          this.options.onError?.(id, error);
          if (e.tries < 2) {
            setTimeout(() => {
              e.state = 'waiting';
              this.pump();
            }, 8000);
          }
        })
        .finally(() => {
          this.active--;
          this.pump();
        });
    }
  }

  private async fetchOne(id: SoundId, e: Entry): Promise<void> {
    const def: SoundDef = SOUNDS[id];
    const res = await fetch(this.options.baseUrl + def.file);
    if (!res.ok) throw new Error(`${def.file}: HTTP ${res.status}`);
    const data = await res.arrayBuffer();
    this.bytes += data.byteLength;
    // Decoding in a context with the file's own rate keeps dull sounds small in memory. Bright ones are decoded at the
    // output rate, because playback resamples with less care than the decoder.
    const rate = def.sampleRate < 40000 ? def.sampleRate : this.options.sampleRate;
    const buffer = await new OfflineAudioContext(1, 1, rate).decodeAudioData(data);
    const shift = def.kind === 'takes' ? onsetShift(buffer.getChannelData(0), buffer.sampleRate, def.onset) : 0;
    e.sound = { id, def, buffer, shift };
    e.state = 'ready';
  }
}
