/**
 * Sounds made in code: the interface and game cues, and three textures for riding. Nothing to download, so a menu can
 * make a sound on the very first click. Pure: plain numbers in, a Float32Array out.
 */
import { type Rng, between, createRng } from './rng';

// ---------- interface and game cues ----------

/** One struck note: a soft wooden bar, like a small marimba. Times in seconds, gain linear. */
interface Note {
  at: number;
  hz: number;
  gain: number;
  /** Time to fall to a third. */
  ring: number;
  /** Slide to this pitch over the ring time. */
  to?: number;
  /** 0 pure, 1 woody: strength of the high partials and the knock. */
  wood?: number;
}

/** The set. Everything sits in D major, so cues never clash with each other. */
const CUES = {
  // menus
  hover: [{ at: 0, hz: 1174.7, gain: 0.1, ring: 0.022, wood: 0.3 }],
  tap: [{ at: 0, hz: 740, gain: 0.26, ring: 0.045, wood: 0.8 }],
  back: [
    { at: 0, hz: 740, gain: 0.2, ring: 0.04, wood: 0.6 },
    { at: 0.055, hz: 554.4, gain: 0.22, ring: 0.06, wood: 0.6 },
  ],
  open: [
    { at: 0, hz: 440, gain: 0.2, ring: 0.06, wood: 0.5 },
    { at: 0.06, hz: 659.3, gain: 0.22, ring: 0.1, wood: 0.4 },
  ],
  close: [
    { at: 0, hz: 659.3, gain: 0.2, ring: 0.05, wood: 0.5 },
    { at: 0.06, hz: 440, gain: 0.2, ring: 0.08, wood: 0.4 },
  ],
  on: [
    { at: 0, hz: 740, gain: 0.18, ring: 0.035, wood: 0.6 },
    { at: 0.045, hz: 1108.7, gain: 0.18, ring: 0.06, wood: 0.4 },
  ],
  off: [
    { at: 0, hz: 1108.7, gain: 0.16, ring: 0.03, wood: 0.6 },
    { at: 0.045, hz: 740, gain: 0.18, ring: 0.05, wood: 0.4 },
  ],
  confirm: [
    { at: 0, hz: 587.3, gain: 0.2, ring: 0.1, wood: 0.5 },
    { at: 0.07, hz: 740, gain: 0.2, ring: 0.12, wood: 0.4 },
    { at: 0.14, hz: 880, gain: 0.22, ring: 0.22, wood: 0.3 },
  ],
  error: [
    { at: 0, hz: 196, gain: 0.34, ring: 0.09, wood: 1 },
    { at: 0.11, hz: 185, gain: 0.34, ring: 0.12, wood: 1 },
  ],
  notice: [
    { at: 0, hz: 880, gain: 0.2, ring: 0.28, wood: 0.2 },
    { at: 0.1, hz: 1318.5, gain: 0.16, ring: 0.4, wood: 0.15 },
  ],
  // games
  collect: [
    { at: 0, hz: 1108.7, gain: 0.18, ring: 0.05, wood: 0.4 },
    { at: 0.06, hz: 1480, gain: 0.2, ring: 0.2, wood: 0.2 },
  ],
  checkpoint: [
    { at: 0, hz: 587.3, gain: 0.22, ring: 0.16, wood: 0.4 },
    { at: 0.09, hz: 880, gain: 0.22, ring: 0.2, wood: 0.3 },
    { at: 0.18, hz: 1174.7, gain: 0.22, ring: 0.42, wood: 0.2 },
  ],
  count: [{ at: 0, hz: 440, gain: 0.3, ring: 0.11, wood: 0.7 }],
  go: [
    { at: 0, hz: 880, gain: 0.28, ring: 0.3, wood: 0.5 },
    { at: 0, hz: 440, gain: 0.16, ring: 0.34, wood: 0.3 },
  ],
  tick: [{ at: 0, hz: 1480, gain: 0.16, ring: 0.016, wood: 1 }],
  win: [
    { at: 0, hz: 587.3, gain: 0.2, ring: 0.24, wood: 0.4 },
    { at: 0.11, hz: 740, gain: 0.2, ring: 0.26, wood: 0.4 },
    { at: 0.22, hz: 880, gain: 0.2, ring: 0.3, wood: 0.3 },
    { at: 0.36, hz: 1174.7, gain: 0.24, ring: 0.7, wood: 0.2 },
    { at: 0.36, hz: 587.3, gain: 0.12, ring: 0.7, wood: 0.2 },
  ],
  lose: [
    { at: 0, hz: 440, gain: 0.22, ring: 0.2, wood: 0.5 },
    { at: 0.16, hz: 370, gain: 0.22, ring: 0.24, wood: 0.5 },
    { at: 0.34, hz: 293.7, gain: 0.24, ring: 0.5, to: 277.2, wood: 0.4 },
  ],
} satisfies Record<string, Note[]>;

export type CueId = keyof typeof CUES;
export const CUE_IDS = Object.keys(CUES) as CueId[];

/** What each cue is for, for the lab and the README. */
export const CUE_USE: Readonly<Record<CueId, string>> = {
  hover: 'Pointer or focus moves onto a button',
  tap: 'Press a button',
  back: 'Go back, cancel',
  open: 'A panel or the map opens',
  close: 'A panel or the map closes',
  on: 'Switch on',
  off: 'Switch off',
  confirm: 'A choice was accepted',
  error: 'Not possible',
  notice: 'A message appears',
  collect: 'Something picked up',
  checkpoint: 'Checkpoint reached',
  count: 'Countdown: three, two, one',
  go: 'Start',
  tick: 'Time is running out',
  win: 'Won, finished',
  lose: 'Lost, time is up',
};

/** Partials of a wooden bar: ratio, strength, and how much faster they die. */
const BAR = [
  [1, 1, 1],
  [3.93, 0.24, 3.4],
  [9.2, 0.07, 7],
] as const;
const ATTACK = 0.0025;

export function renderCue(id: CueId, sampleRate: number): Float32Array<ArrayBuffer> {
  const notes: readonly Note[] = CUES[id];
  const seconds = Math.max(...notes.map((n) => n.at + n.ring * 5.5)) + 0.03;
  const out = new Float32Array(Math.ceil(seconds * sampleRate));
  const rng = createRng(77);
  for (const n of notes) {
    const from = Math.round(n.at * sampleRate);
    const wood = n.wood ?? 0.5;
    const len = Math.min(out.length - from, Math.ceil(n.ring * 5.5 * sampleRate));
    for (const [ratio, strength, faster] of BAR) {
      if (n.hz * ratio > sampleRate * 0.4) continue;
      const g = n.gain * (ratio === 1 ? 1 : strength * wood);
      // High partials die sooner: no need to work out their silence.
      const count = Math.min(len, Math.ceil((len / faster) * 1.6));
      const fade = Math.exp(-faster / (n.ring * sampleRate));
      let turn = (2 * Math.PI * n.hz * ratio) / sampleRate;
      const slide = n.to ? ((2 * Math.PI * (n.to - n.hz) * ratio) / sampleRate) / (n.ring * sampleRate) : 0;
      const sliding = slide ? n.ring * sampleRate : 0;
      let phase = 0;
      let level = g;
      // A sine from its last two values: two multiplications instead of a call. Not for a gliding pitch.
      const k = 2 * Math.cos(turn);
      let [y1, y2] = [0, -Math.sin(turn)];
      for (let i = 0; i < count; i++) {
        let y: number;
        if (slide) {
          if (i < sliding) turn += slide;
          phase += turn;
          y = Math.sin(phase);
        } else {
          y = k * y1 - y2;
          y2 = y1;
          y1 = y;
        }
        const attack = i / sampleRate / ATTACK;
        out[from + i]! += level * (attack < 1 ? attack : 1) * y;
        level *= fade;
      }
    }
    // The knock of the mallet: 5 ms of dull noise.
    let low = 0;
    const knock = Math.min(len, Math.round(0.012 * sampleRate));
    for (let i = 0; i < knock; i++) {
      const t = i / sampleRate;
      low += (rng() * 2 - 1 - low) * 0.35;
      out[from + i]! += n.gain * wood * 0.35 * low * Math.min(1, t / 0.0008) * Math.exp(-t / 0.0028);
    }
  }
  const tail = Math.round(0.03 * sampleRate);
  for (let i = 0; i < tail; i++) out[out.length - 1 - i]! *= i / tail;
  return out;
}

// ---------- textures for riding ----------

export type SynthId = 'gust' | 'rub' | 'bricks';

/** Dull sounds are worked out at a low rate: a fraction of the numbers, so the frame that needs one does not stall. */
export const SYNTH_RATE: Readonly<Record<SynthId, number>> = { gust: 8000, rub: 22050, bricks: 16000 };

function normalize(x: Float32Array, rms: number): void {
  let sum = 0;
  for (let i = 0; i < x.length; i++) sum += x[i]! * x[i]!;
  const g = rms / Math.sqrt(sum / x.length || 1);
  for (let i = 0; i < x.length; i++) x[i]! *= g;
}

/** Two one-pole filters: keep what lies between `lo` and `hi`. */
function band(x: Float32Array, sampleRate: number, lo: number, hi: number): void {
  const a = 1 - Math.exp((-2 * Math.PI * hi) / sampleRate);
  const b = 1 - Math.exp((-2 * Math.PI * lo) / sampleRate);
  let l1 = 0;
  let l2 = 0;
  let h = 0;
  for (let i = 0; i < x.length; i++) {
    l1 += (x[i]! - l1) * a;
    l2 += (l1 - l2) * a;
    h += (l2 - h) * b;
    x[i] = l2 - h;
  }
}

function noise(rng: Rng, n: number): Float32Array<ArrayBuffer> {
  const x = new Float32Array(n);
  for (let i = 0; i < n; i++) x[i] = rng() * 2 - 1;
  return x;
}

/** The speed the "bricks" texture is made for; play it faster or slower in proportion. */
export const BRICK_SPEED = 5;

export function renderSynth(id: SynthId, sampleRate: number): Float32Array<ArrayBuffer> {
  const rng = createRng(id.length * 1009);
  if (id === 'gust') {
    // Air past the ears: mostly below 600 Hz, with a slow flutter.
    const x = noise(rng, Math.round(7 * sampleRate));
    band(x, sampleRate, 40, 420);
    let flutter = 0;
    let target = 0;
    const often = Math.round(sampleRate / 9);
    for (let i = 0; i < x.length; i++) {
      if (i % often === 0) target = between(rng, -1, 1);
      flutter += (target - flutter) * (12 / sampleRate);
      x[i]! *= 1 + 0.55 * flutter;
    }
    normalize(x, 0.1);
    return x;
  }
  if (id === 'rub') {
    // Rubber blocks on a rim: a dry hiss, a little uneven.
    const x = noise(rng, Math.round(4 * sampleRate));
    band(x, sampleRate, 1400, 4200);
    let wobble = 1;
    const often = Math.round(sampleRate / 40);
    for (let i = 0; i < x.length; i++) {
      if (i % often === 0) wobble = between(rng, 0.7, 1.3);
      x[i]! *= wobble;
    }
    band(x, sampleRate, 900, 6000);
    normalize(x, 0.1);
    return x;
  }
  // Bricks: a dull tap every 0.2 m for each wheel, no two alike.
  const x = new Float32Array(Math.round(5 * sampleRate));
  const every = (0.2 / BRICK_SPEED) * sampleRate;
  for (let k = 0; (k + 2) * every < x.length; k++) {
    for (const wheel of [0, 0.43]) {
      const at = Math.round((k + wheel + between(rng, -0.1, 0.1) + 0.2) * every);
      const g = between(rng, 0.35, 1) * (wheel ? 0.8 : 1);
      const hz = between(rng, 150, 230);
      let low = 0;
      for (let i = 0; i < 0.03 * sampleRate && at + i < x.length; i++) {
        const t = i / sampleRate;
        low += (rng() * 2 - 1 - low) * 0.18;
        x[at + i]! += g * Math.min(1, t / 0.001) * Math.exp(-t / 0.006) * (0.5 * Math.sin(2 * Math.PI * hz * t) + 1.1 * low);
      }
    }
  }
  // A tap pushes one way more than the other: take the drift out.
  const slow = 1 - Math.exp((-2 * Math.PI * 45) / sampleRate);
  let drift = 0;
  for (let i = 0; i < x.length; i++) {
    drift += (x[i]! - drift) * slow;
    x[i]! -= drift;
  }
  normalize(x, 0.1);
  return x;
}
