/**
 * Sound. What other tracks may import; see README.md in this folder.
 *
 *   import { sound } from '../audio';
 *   sound.play('confirm');                                     interface and game cues, safe at any time
 *   sound.play('collect', { x: 12, z: -40 });                  the same, heard from a spot in the world
 *   sound.setVolumes({ master: 0.8, steps: 0.5 });             the shape of `volumes` in src/ui/settings.ts
 *   sound.mute(true);   sound.hush(0.6);                       silence; or only turn the world down behind a menu
 *
 *   sound.add('car:17', 'car', { x, y, z, speed });            a moving thing your system owns; only the loudest few play
 *   sound.move('car:17', car);   sound.remove('car:17');
 *   sound.trafficFrom(80);                                     your cars do the streets within 80 m, ours the rest
 *
 *   () => import('../audio')                                   the line for src/app/systems.ts
 *
 * Importing this file is cheap: the engine is downloaded after the first click, the recordings after that.
 */
import { panTo } from './math';
import { type Volumes, output } from './output';
import { cueData } from './made';
import { type CueId, CUE_IDS } from './synth';
import type { MoverKind, MoverState } from './mover-list';
import { createAudioSystem, ears, told } from './system';
import type { SoundGroup } from './types';

export { createAudioSystem, type AudioSystemOptions } from './system';
export type { MoverKind, MoverState } from './mover-list';
export { type CueId, CUE_IDS } from './synth';
export { GROUPS, type SoundGroup, type Surface } from './types';
export type { Volumes } from './output';

/** Names for the volume sliders, in menu order. */
export const GROUP_LABELS: Readonly<Record<SoundGroup | 'master', string>> = {
  master: 'Everything',
  ambience: 'City and nature',
  places: 'Fountains and machines',
  steps: 'Footsteps',
  ride: 'Bike',
  ui: 'Menus and games',
};

export interface PlayOptions {
  /** 0 to 1, on top of the group volume. */
  volume?: number;
  /** 1 is as written, 2 an octave up. */
  pitch?: number;
  /** Give both to place the cue in the world: it is panned and gets quieter with distance. */
  x?: number;
  z?: number;
}

const cues = new Map<CueId, AudioBuffer>();
const lastPlayed = new Map<CueId, number>();

export const sound = {
  /** Play a cue. Never throws; before the first click, or when muted, it does nothing. */
  play(cue: CueId, options: PlayOptions = {}): void {
    if (output.muted) return;
    if (!output.ctx) {
      // The very first click may arrive here before the window listener saw it.
      if (typeof navigator === 'undefined' || !navigator.userActivation?.isActive) return;
      output.arm();
      output.wake();
    }
    const { ctx, mixer } = output;
    if (!ctx || !mixer) return;
    const now = ctx.currentTime;
    if (now - (lastPlayed.get(cue) ?? -1) < 0.03) return;
    lastPlayed.set(cue, now);
    let buffer = cues.get(cue);
    if (!buffer) {
      if (!CUE_IDS.includes(cue)) {
        console.warn(`[audio] there is no cue "${String(cue)}". Cues: ${CUE_IDS.join(', ')}`);
        return;
      }
      const data = cueData(cue, ctx.sampleRate);
      buffer = ctx.createBuffer(1, data.length, ctx.sampleRate);
      buffer.copyToChannel(data, 0);
      cues.set(cue, buffer);
    }
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.playbackRate.value = options.pitch ?? 1;
    const gain = ctx.createGain();
    gain.gain.value = Math.max(0, options.volume ?? 1);
    let tail: AudioNode = src.connect(gain);
    let pan: StereoPannerNode | null = null;
    if (options.x !== undefined && options.z !== undefined) {
      const dx = options.x - ears.x;
      const dz = options.z - ears.z;
      gain.gain.value *= Math.min(1, 12 / (6 + Math.hypot(dx, dz)));
      pan = ctx.createStereoPanner();
      pan.pan.value = panTo(dx, dz, ears.yaw);
      tail = tail.connect(pan);
    }
    tail.connect(mixer.bus('ui'));
    src.onended = () => {
      src.disconnect();
      gain.disconnect();
      pan?.disconnect();
    };
    src.start();
  },

  /** Slider positions 0..1. Groups that are left out, or unknown, are ignored. */
  setVolumes(volumes: Partial<Record<string, number>>): void {
    output.setVolumes(volumes);
  },
  get volumes(): Readonly<Volumes> {
    return output.volumes;
  },

  mute(on = true): void {
    output.mute(on);
  },
  get muted(): boolean {
    return output.muted;
  },
  /** Turn the world (not the interface) down: 0 normal, 1 silent. */
  hush(amount: number): void {
    output.mixer?.hush(amount);
  },
  /** True once the browser lets sound out. */
  get running(): boolean {
    return output.running;
  },
  /** A moving thing starts to exist. `id` is yours: any stable string. Adding it again replaces it. */
  add(id: string, kind: MoverKind, at: MoverState): void {
    told.movers.add(id, kind, at);
  },
  /** Where it is now and how fast it goes. Pass your own state object; its numbers are copied. */
  move(id: string, at: MoverState): void {
    told.movers.move(id, at);
  },
  remove(id: string): void {
    told.movers.remove(id);
  },
  /**
   * How far away the made-up vehicles start. 0 (as it is without real cars): everywhere. 80: only on streets farther
   * than that, because your cars drive the near ones. Infinity: none at all. The distant hum always stays.
   */
  trafficFrom(meters: number): void {
    told.trafficFrom = meters;
    if (ears.engine) ears.engine.trafficFrom = meters;
  },

  /** Ring the bike's bell. */
  bell(): void {
    ears.engine?.ride?.play('bell');
  },
};

/** For the registry: `() => import('../audio')`. */
export default createAudioSystem();
