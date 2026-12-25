/**
 * Just enough Web Audio to run the engine in Node, for the tests: it makes no sound, it remembers what was asked for.
 * Set `currentTime` by hand.
 */
import type { Bank, Sound } from './bank';
import { SOUNDS, type SoundId } from './sounds.gen';

export class FakeParam {
  curves: { values: Float32Array; at: number; length: number }[] = [];
  constructor(public value: number) {}
  setTargetAtTime(value: number): this {
    this.value = value;
    return this;
  }
  setValueCurveAtTime(values: Float32Array, at: number, length: number): this {
    this.curves.push({ values, at, length });
    return this;
  }
}

export class FakeNode {
  outs: FakeNode[] = [];
  gain = new FakeParam(1);
  pan = new FakeParam(0);
  frequency = new FakeParam(350);
  Q = new FakeParam(1);
  type = '';
  curve: unknown = null;
  constructor(readonly kind: string) {}
  connect(to: FakeNode): FakeNode {
    this.outs.push(to);
    return to;
  }
  disconnect(): void {
    this.outs = [];
  }
}

export class FakeSource extends FakeNode {
  buffer: { duration: number } | null = null;
  playbackRate = new FakeParam(1);
  loop = false;
  onended: (() => void) | null = null;
  startAt = -1;
  offset = 0;
  stopAt = Infinity;
  start(at: number, offset = 0, length?: number): void {
    this.startAt = at;
    this.offset = offset;
    if (length !== undefined) this.stopAt = at + length;
  }
  stop(at = 0): void {
    this.stopAt = Math.min(this.stopAt, at);
  }
}

export class FakeContext {
  currentTime = 0;
  readonly sampleRate = 48000;
  readonly sources: FakeSource[] = [];
  readonly destination = new FakeNode('destination');
  createGain = (): FakeNode => new FakeNode('gain');
  createBiquadFilter = (): FakeNode => new FakeNode('filter');
  createStereoPanner = (): FakeNode => new FakeNode('pan');
  createWaveShaper = (): FakeNode => new FakeNode('shaper');
  createBufferSource = (): FakeSource => {
    const s = new FakeSource('source');
    this.sources.push(s);
    return s;
  };
  createBuffer = (_channels: number, length: number, rate: number): { duration: number; copyToChannel(): void } => ({ duration: length / rate, copyToChannel: () => {} });
  /** The real type, for the engine. */
  get real(): BaseAudioContext {
    return this as unknown as BaseAudioContext;
  }
  node(kind = 'out'): AudioNode {
    return new FakeNode(kind) as unknown as AudioNode;
  }
}

/** Every sound is there, as long as the real file. */
export class FakeBank implements Bank {
  readonly asked = new Set<SoundId>();
  get(id: SoundId): Sound {
    this.asked.add(id);
    const def = SOUNDS[id];
    return { id, def, buffer: { duration: def.seconds, sampleRate: 48000 } as AudioBuffer, shift: 0 };
  }
}
