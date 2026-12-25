/**
 * Volume groups and the last stage before the speakers. Works on a live AudioContext and on an OfflineAudioContext,
 * so the checks measure exactly what the game plays.
 *
 *   sounds -> group (volume) -> [world, can be hushed] -> sum (master volume, mute) -> safety -> out
 */
import { clamp, dbToGain } from './math';
import { GROUPS, type SoundGroup } from './types';

/** The safety stage passes everything below this untouched and rounds off what is louder. Linear amplitude. */
const KNEE = 0.708;
/** Input range the safety curve covers: +6 dB over full scale. */
const RANGE = 2;

/**
 * Curve for the safety stage: exactly linear up to the knee, then bending towards 1 without ever reaching it.
 * Normal play stays under the knee (the checks measure that), so this only catches pile-ups.
 */
export function safetyCurve(points = 8193): Float32Array<ArrayBuffer> {
  const curve = new Float32Array(points);
  for (let i = 0; i < points; i++) {
    const x = ((i / (points - 1)) * 2 - 1) * RANGE;
    const a = Math.abs(x);
    const y = a <= KNEE ? a : KNEE + (1 - KNEE) * Math.tanh((a - KNEE) / (1 - KNEE)) * 0.98;
    curve[i] = x < 0 ? -y : y;
  }
  return curve;
}

/** The whole world, so that a quiet lawn is still heard on a laptop and a truck at the kerb stays below the knee. */
const WORLD = dbToGain(3);

/** Slider position 0..1 to gain. Squared, so the lower half of a slider is useful. */
export const sliderGain = (v: number): number => clamp(v, 0, 1) ** 2;

/** Sets a parameter smoothly and skips calls that would not be heard, so the automation list stays short. */
export class Glide {
  private last: number;
  constructor(
    readonly param: AudioParam,
    initial: number,
    /** Changes smaller than this are ignored. */
    private readonly step = 0.002,
  ) {
    param.value = initial;
    this.last = initial;
  }
  get target(): number {
    return this.last;
  }
  /** `glide` is the time constant: 63 % there after that many seconds. */
  to(value: number, now: number, glide: number): void {
    if (Math.abs(value - this.last) < this.step && !(value === 0 && this.last !== 0)) return;
    this.last = value;
    this.param.setTargetAtTime(value, now, glide);
  }
}

export class Mixer {
  /** Everything, before the safety stage. The checks measure the peak here. */
  readonly sum: GainNode;
  private readonly groups = new Map<SoundGroup, { node: GainNode; glide: Glide }>();
  private readonly master: Glide;
  private readonly world: Glide;
  private readonly nodes: AudioNode[];

  constructor(
    readonly ctx: BaseAudioContext,
    out: AudioNode,
  ) {
    this.sum = ctx.createGain();
    this.master = new Glide(this.sum.gain, 1);
    const into = ctx.createGain();
    into.gain.value = 1 / RANGE;
    const safety = ctx.createWaveShaper();
    safety.curve = safetyCurve();
    this.sum.connect(into).connect(safety).connect(out);
    const world = ctx.createGain();
    this.world = new Glide(world.gain, WORLD);
    world.connect(this.sum);
    this.nodes = [this.sum, into, safety, world];
    for (const g of GROUPS) {
      const node = ctx.createGain();
      node.connect(g === 'ui' ? this.sum : world);
      this.groups.set(g, { node, glide: new Glide(node.gain, 1) });
    }
  }

  bus(group: SoundGroup): GainNode {
    return this.groups.get(group)!.node;
  }

  /** Slider positions 0..1. `instant` for the first setting, before anything plays. */
  apply(volumes: Readonly<Record<SoundGroup | 'master', number>>, muted: boolean, instant = false): void {
    const now = this.ctx.currentTime;
    const set = (glide: Glide, v: number): void => {
      if (instant) glide.param.value = v;
      glide.to(v, now, instant ? 0.001 : 0.03);
    };
    set(this.master, muted ? 0 : sliderGain(volumes.master));
    for (const g of GROUPS) set(this.groups.get(g)!.glide, sliderGain(volumes[g]));
  }

  /** Turn everything but the interface down: 0 = normal, 1 = silent. For menus and talking. */
  hush(amount: number): void {
    this.world.to(WORLD * (1 - clamp(amount, 0, 1)) ** 2, this.ctx.currentTime, 0.12);
  }

  dispose(): void {
    for (const n of this.nodes) n.disconnect();
    for (const g of this.groups.values()) g.node.disconnect();
  }
}
