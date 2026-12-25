/**
 * Offline renders with the engine the game uses: same code, same files, an OfflineAudioContext instead of the
 * speakers. The context is stopped every 32 ms, `update()` runs as it would in a frame, and the context goes on.
 */
import type { Manifest } from '../../shared/types';
import { WebBank } from '../../src/audio/bank';
import { SoundEngine } from '../../src/audio/engine';
import { gustAt } from '../../src/audio/mix';
import { Mixer } from '../../src/audio/mixer';
import { MoverList } from '../../src/audio/mover-list';
import type { PlaceData } from '../../src/audio/places';
import { Places } from '../../src/audio/places';
import { SOUNDS, type SoundId } from '../../src/audio/sounds.gen';
import { CUE_IDS, renderCue } from '../../src/audio/synth';
import { type SoundEvent, emptyFrame } from '../../src/audio/types';
import { LOOP_SCENES, Player, SCENARIOS, type Scenario, moveMovers } from './scenarios';

export const RATE = 48000;
/** Twelve render quanta: offline contexts can only stop between quanta. */
const STEP = (12 * 128) / RATE;

export interface RenderStats {
  id: string;
  seconds: number;
  /** Peak of the mix before the safety stage, linear. */
  preLimiterPeak: number;
  /** Milliseconds per update(): average, 99th percentile, longest after the first. */
  update: { mean: number; p99: number; max: number; first: number };
  events: SoundEvent[];
  /** Real time the render took. */
  took: number;
}

const get = async <T>(name: string): Promise<T> => (await fetch(`${import.meta.env.BASE_URL}data/${name}.json`)).json() as Promise<T>;
let manifest: Promise<Manifest> | null = null;
export const loadManifest = (): Promise<Manifest> => (manifest ??= get('manifest'));

let world: Promise<Places> | null = null;
export function loadPlaces(): Promise<Places> {
  world ??= (async () => {
    const [paths, areas, points, trees, m, roads] = await Promise.all([get<PlaceData['paths']>('paths'), get<PlaceData['areas']>('areas'), get<PlaceData['points']>('points'), get<PlaceData['trees']>('trees'), loadManifest(), get<PlaceData['roads']>('nav/roads').catch(() => null)]);
    return new Places({ paths, areas, points, trees, manifest: m, roads });
  })();
  return world;
}

let bank: Promise<WebBank> | null = null;
/** Every file, decoded: a render must not depend on how fast something loads. */
function loadBank(): Promise<WebBank> {
  bank ??= (async () => {
    const b = new WebBank({ baseUrl: import.meta.env.BASE_URL, sampleRate: RATE, budget: Infinity, parallel: 4 });
    await Promise.all((Object.keys(SOUNDS) as SoundId[]).map((id) => b.load(id)));
    return b;
  })();
  return bank;
}

export async function renderScenario(s: Scenario, seed = 1): Promise<{ audio: AudioBuffer; stats: RenderStats }> {
  const [places, files] = await Promise.all([loadPlaces(), loadBank()]);
  const began = performance.now();
  // Channels 1-2: what the player hears. Channels 3-4: the mix before the safety stage.
  const ctx = new OfflineAudioContext({ numberOfChannels: 4, length: Math.round(s.seconds * RATE), sampleRate: RATE });
  ctx.destination.channelInterpretation = 'discrete';
  const merge = ctx.createChannelMerger(4);
  merge.connect(ctx.destination);
  const tap = (node: AudioNode, at: number): void => {
    const split = ctx.createChannelSplitter(2);
    node.connect(split);
    split.connect(merge, 0, at);
    split.connect(merge, 1, at + 1);
  };
  const out = new GainNode(ctx, { channelCount: 2, channelCountMode: 'explicit' });
  const mixer = new Mixer(ctx, out);
  const pre = new GainNode(ctx, { channelCount: 2, channelCountMode: 'explicit' });
  mixer.sum.connect(pre);
  tap(out, 0);
  tap(pre, 2);

  const events: SoundEvent[] = [];
  const surface = s.surface;
  const movers = new MoverList();
  const engine = new SoundEngine({ ctx, mixer, bank: files, places, seed, surfaceAt: surface ? () => surface : undefined, movers, only: s.only ? new Set(s.only) : undefined, onlyFixtures: s.fixture, planeAfter: s.planeAfter, log: (e) => events.push(e) });
  const player = new Player(s);
  const frame = emptyFrame();
  frame.hours = s.hours;
  const times: number[] = [];
  const step = (dt: number): void => {
    const p = player.advance(dt);
    Object.assign(frame, { x: p.x, z: p.z, vx: p.vx, vz: p.vz, yaw: p.yaw });
    frame.wind = s.wind ?? gustAt(p.x, p.z, ctx.currentTime, 0.4);
    if (s.movers) moveMovers(s.movers, ctx.currentTime, movers);
    const t = performance.now();
    engine.update(dt, frame, p.ride);
    times.push(performance.now() - t);
  };
  for (let k = 1; k * STEP < s.seconds - 0.01; k++)
    void ctx.suspend(k * STEP).then(() => {
      step(STEP);
      void ctx.resume();
    });
  step(0);
  const audio = await ctx.startRendering();
  let peak = 0;
  for (const c of [2, 3]) for (const v of audio.getChannelData(c)) peak = Math.max(peak, Math.abs(v));
  const rest = times.slice(1).sort((a, b) => a - b);
  return {
    audio,
    stats: {
      id: s.id,
      seconds: s.seconds,
      preLimiterPeak: peak,
      update: { mean: rest.reduce((a, b) => a + b, 0) / Math.max(1, rest.length), p99: rest[Math.floor(rest.length * 0.99)] ?? 0, max: rest.at(-1) ?? 0, first: times[0] ?? 0 },
      events,
      took: performance.now() - began,
    },
  };
}

/** Every interface and game cue in a row, one a second. */
export function renderCues(): { audio: AudioBuffer; stats: RenderStats } {
  const audio = new AudioBuffer({ numberOfChannels: 2, length: Math.round((CUE_IDS.length * 1.2 + 4) * RATE), sampleRate: RATE });
  const events: SoundEvent[] = [];
  let peak = 0;
  CUE_IDS.forEach((id, i) => {
    const x = renderCue(id, RATE).map((v) => v * Math.SQRT1_2);
    const at = 0.2 + i * 1.2;
    events.push({ start: at, end: at + x.length / RATE, layer: 'ui', sound: id, fade: 0 });
    for (const c of [0, 1]) {
      const out = audio.getChannelData(c);
      x.forEach((v, k) => (out[Math.round(at * RATE) + k]! += v));
    }
    for (const v of x) peak = Math.max(peak, Math.abs(v));
  });
  return { audio, stats: { id: 'cues', seconds: audio.duration, preLimiterPeak: peak, update: { mean: 0, p99: 0, max: 0, first: 0 }, events, took: 0 } };
}

/** 32-bit float stereo WAV: nothing is clipped or rounded on the way to the measuring tools. */
export function wavFile(audio: AudioBuffer): Blob {
  const n = audio.length;
  const buffer = new ArrayBuffer(44 + n * 8);
  const v = new DataView(buffer);
  const text = (at: number, s: string): void => [...s].forEach((c, i) => v.setUint8(at + i, c.charCodeAt(0)));
  text(0, 'RIFF');
  v.setUint32(4, 36 + n * 8, true);
  text(8, 'WAVEfmt ');
  v.setUint32(16, 16, true);
  v.setUint16(20, 3, true);
  v.setUint16(22, 2, true);
  v.setUint32(24, audio.sampleRate, true);
  v.setUint32(28, audio.sampleRate * 8, true);
  v.setUint16(32, 8, true);
  v.setUint16(34, 32, true);
  text(36, 'data');
  v.setUint32(40, n * 8, true);
  const samples = new Float32Array(buffer, 44);
  const [l, r] = [audio.getChannelData(0), audio.getChannelData(1)];
  for (let i = 0; i < n; i++) {
    samples[2 * i] = l[i]!;
    samples[2 * i + 1] = r[i]!;
  }
  return new Blob([buffer], { type: 'audio/wav' });
}

function save(blob: Blob, name: string): void {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30_000);
}

/** What labs/audio/tools/render.mjs calls: render one, download the WAV, return the numbers. */
export async function renderToFile(id: string, seed = 1, seconds?: number): Promise<RenderStats> {
  const s = [...SCENARIOS, ...LOOP_SCENES].find((q) => q.id === id);
  if (!s && id !== 'cues') throw new Error(`no scenario "${id}"`);
  const { audio, stats } = s ? await renderScenario(seconds ? { ...s, seconds } : s, seed) : renderCues();
  save(wavFile(audio), `${id}.wav`);
  return stats;
}
