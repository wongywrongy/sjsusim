/** Every recording and every synthesized sound: its shape, its takes, where it is used and who made it. */
import { output } from '../../src/audio/output';
import { createRng } from '../../src/audio/rng';
import { type Shot, playTake } from '../../src/audio/shot';
import { SOUNDS, type SoundId } from '../../src/audio/sounds.gen';
import { CUE_IDS, CUE_USE, SYNTH_RATE, type SynthId, renderSynth } from '../../src/audio/synth';
import { TexturePlayer } from '../../src/audio/texture';
import type { SoundDef } from '../../src/audio/types';
import { sound } from '../../src/audio';
import { bank, wake } from './live';

const BINS = 640;
const SYNTH_USE: Readonly<Record<SynthId, string>> = {
  gust: 'Wind past the ears when running or on the bike',
  rub: 'Brake blocks on the rim',
  bricks: 'Wheels on brick and pavers',
};

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, props: Partial<HTMLElementTagNameMap[K]> & { class?: string } = {}, ...children: (Node | string)[]): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  const { class: name, ...rest } = props;
  if (name) e.className = name;
  Object.assign(e, rest);
  e.append(...children);
  return e;
}

/** Lowest and highest sample per column. */
function outline(x: Float32Array): Float32Array {
  const out = new Float32Array(BINS * 2);
  const step = x.length / BINS;
  for (let b = 0; b < BINS; b++) {
    let [lo, hi] = [0, 0];
    for (let i = Math.floor(b * step); i < (b + 1) * step && i < x.length; i++) {
      const v = x[i]!;
      if (v < lo) lo = v;
      else if (v > hi) hi = v;
    }
    out[2 * b] = lo;
    out[2 * b + 1] = hi;
  }
  return out;
}

function draw(canvas: HTMLCanvasElement, wave: Float32Array, def?: SoundDef): void {
  canvas.width = BINS;
  canvas.height = 96;
  const c = canvas.getContext('2d')!;
  if (def?.takes) {
    c.fillStyle = '#dfe9f5';
    for (const t of def.takes) c.fillRect((t.at / def.seconds) * BINS, 0, Math.max(1, (t.dur / def.seconds) * BINS), 96);
  }
  // Scaled to its own peak: the numbers below say how loud it is.
  const top = wave.reduce((m, v) => Math.max(m, Math.abs(v)), 1e-6);
  c.fillStyle = '#4d6a88';
  for (let b = 0; b < BINS; b++) {
    const [lo, hi] = [wave[2 * b]! / top, wave[2 * b + 1]! / top];
    c.fillRect(b, 48 - hi * 45, 1, Math.max(1, (hi - lo) * 45));
  }
}

/** One thing plays at a time in the list. */
let stopLast: (() => void) | null = null;
function hold(button: HTMLButtonElement, begin: () => () => void): void {
  const mine = button.getAttribute('aria-pressed') === 'true';
  stopLast?.();
  if (mine) return;
  const end = begin();
  button.setAttribute('aria-pressed', 'true');
  button.textContent = 'Stop';
  stopLast = () => {
    end();
    button.setAttribute('aria-pressed', 'false');
    button.textContent = 'Play';
    stopLast = null;
  };
}

/** Sustained the way the game does it: crossfading stretches from random places. */
function sustain(buffer: AudioBuffer, name: string): () => void {
  const ctx = output.ctx!;
  const gain = ctx.createGain();
  gain.gain.setTargetAtTime(1, ctx.currentTime, 0.05);
  gain.connect(output.mixer!.bus('ui'));
  const long = buffer.duration > 8;
  const player = new TexturePlayer(ctx, buffer, gain, createRng(Date.now()), long ? { stretch: [5, 11], fade: 1.2 } : { stretch: [1.2, 2.5], fade: 0.3 }, [], undefined, 'places', name);
  player.update(ctx.currentTime);
  const timer = setInterval(() => player.update(ctx.currentTime), 250);
  return () => {
    clearInterval(timer);
    gain.gain.setTargetAtTime(0, ctx.currentTime, 0.04);
    setTimeout(() => player.stop(), 250);
  };
}

function takesInARow(id: SoundId, which: readonly number[], done: () => void): () => void {
  const ctx = output.ctx!;
  let shot: Shot | null = null;
  let timer = 0;
  let k = 0;
  const next = (): void => {
    if (k >= which.length) return done();
    const s = bank().get(id)!;
    shot = playTake(ctx, s, { at: ctx.currentTime + 0.02, take: which[k++]!, gain: 1, out: output.mixer!.bus('ui'), layer: 'ui' });
    timer = window.setTimeout(next, (shot.end - ctx.currentTime + 0.25) * 1000);
  };
  next();
  return () => {
    clearTimeout(timer);
    shot?.gain.gain.setTargetAtTime(0, ctx.currentTime, 0.02);
  };
}

const facts = (def: SoundDef): string =>
  `${def.seconds.toFixed(1)} s, ${(def.bytes / 1000).toFixed(0)} KB, ${def.lufs.toFixed(0)} LUFS, peak ${def.peakDb.toFixed(0)} dB` + (def.takes ? `, ${def.takes.length} takes` : ', never looped: random stretches crossfade');

function fileCard(id: SoundId): { card: HTMLElement; canvas: HTMLCanvasElement } {
  const def = SOUNDS[id];
  const canvas = el('canvas', { class: def.takes ? 'takes' : '' });
  const button = el('button', { type: 'button', textContent: 'Play' });
  button.setAttribute('aria-pressed', 'false');
  button.setAttribute('aria-label', `Play ${id}`);
  const play = async (which?: readonly number[]): Promise<void> => {
    await wake();
    const { buffer } = await bank().load(id);
    if (which) stopLast?.();
    hold(button, () => (def.takes ? takesInARow(id, which ?? def.takes.map((_, i) => i), () => stopLast?.()) : sustain(buffer, id)));
  };
  button.onclick = () => void play();
  canvas.onclick = (e) => {
    const t = (e.offsetX / canvas.clientWidth) * def.seconds;
    const i = def.takes?.findIndex((q) => t >= q.at - 0.05 && t <= q.at + q.dur + 0.05) ?? -1;
    if (i >= 0) void play([i]);
  };
  const labels = el('div', { class: 'labels' });
  const names = [...new Set(def.takes?.map((t) => t.label ?? '').filter(Boolean))];
  for (const name of names) {
    const which = def.takes!.flatMap((t, i) => (t.label === name ? [i] : []));
    labels.append(el('button', { type: 'button', textContent: which.length > 1 ? `${name} (${which.length})` : name, onclick: () => void play(which) }));
  }
  const credits = el('ul');
  for (const c of def.credits) credits.append(el('li', {}, el('a', { href: c.url, target: '_blank', rel: 'noreferrer', textContent: c.title }), ` by ${c.author}, ${c.license}. ${c.edit}.`));
  const n = def.credits.length;
  const card = el('article', { class: 'file' }, el('div', { class: 'top' }, el('h3', { textContent: id }), button), el('p', { class: 'use', textContent: def.use }), canvas, ...(names.length ? [labels] : []), el('p', { class: 'facts', textContent: facts(def) }), el('details', { open: n <= 2 }, el('summary', { textContent: n === 1 ? 'Credit' : `Credits (${n})` }), credits));
  return { card, canvas };
}

function synthCard(id: SynthId): { card: HTMLElement; canvas: HTMLCanvasElement; data: Float32Array<ArrayBuffer> } {
  const rate = SYNTH_RATE[id];
  const data = renderSynth(id, rate);
  const canvas = el('canvas');
  const button = el('button', { type: 'button', textContent: 'Play' });
  button.setAttribute('aria-pressed', 'false');
  button.setAttribute('aria-label', `Play ${id}`);
  button.onclick = () =>
    void wake().then(() => {
      const buffer = output.ctx!.createBuffer(1, data.length, rate);
      buffer.copyToChannel(data, 0);
      hold(button, () => sustain(buffer, id));
    });
  const card = el('article', { class: 'file' }, el('div', { class: 'top' }, el('h3', { textContent: id }), button), el('p', { class: 'use', textContent: SYNTH_USE[id] }), canvas, el('p', { class: 'facts', textContent: `${(data.length / rate).toFixed(1)} s, made in code, nothing to download` }), el('p', { class: 'facts', textContent: 'Synthesized in src/audio/synth.ts. No recording, no credit due.' }));
  return { card, canvas, data };
}

export async function buildSheet(files: HTMLElement, cues: HTMLElement, total: HTMLElement): Promise<void> {
  const ids = Object.keys(SOUNDS) as SoundId[];
  const cards = ids.map((id) => ({ id, ...fileCard(id) }));
  files.append(...cards.map((c) => c.card));
  for (const id of Object.keys(SYNTH_RATE) as SynthId[]) {
    const s = synthCard(id);
    files.append(s.card);
    draw(s.canvas, outline(s.data));
  }
  const sum = (f: (d: SoundDef) => number): number => ids.reduce((a, id) => a + f(SOUNDS[id]), 0);
  total.textContent = `${ids.length} files, ${(sum((d) => d.bytes) / 1e6).toFixed(2)} MB, ${sum((d) => d.takes?.length ?? 0)} single takes, ${new Set(ids.flatMap((id) => SOUNDS[id].credits.map((c) => c.url))).size} credited recordings. The game loads each one the first time it is needed, never before the first click. Click a shaded part to hear that take.`;
  for (const id of CUE_IDS) cues.append(el('button', { type: 'button', onclick: () => void wake().then(() => sound.play(id)) }, id, el('span', { textContent: CUE_USE[id] })));
  // One file after the other, at a low rate: this is only for the pictures.
  for (const { id, canvas } of cards) {
    const res = await fetch(import.meta.env.BASE_URL + SOUNDS[id].file);
    if (!res.ok) throw new Error(`${SOUNDS[id].file}: HTTP ${res.status}`);
    const decoded = await new OfflineAudioContext(1, 1, 8000).decodeAudioData(await res.arrayBuffer());
    draw(canvas, outline(decoded.getChannelData(0)), SOUNDS[id]);
  }
}
