/**
 * RESOLUTION THAT ADAPTS. When frames run long, the 3D picture is drawn with fewer pixels, a small step at a time; when
 * they are on time again, it is tried a step sharper now and then. Text and menus are separate and stay sharp.
 *
 *   ?scale=0.8     pinned: 80% of the width and height the quality level allows
 *   ?scale=auto    adapts under automation too (it is pinned at 1 there, so that every picture is comparable)
 *
 * `decide` is the whole of it, a pure function of the frame times. What it goes by:
 * - A browser draws on the screen's beat, so a frame time never shows how much room is left. Room is found by trying a
 *   step up; if that fails it goes straight back, and the next try waits twice as long. So it does not pump.
 * - Below 60 frames a second counts as long, on a 120 Hz screen as well.
 * - If three steps down changed nothing, pixels are not what the frame waits for (the processor is, or the browser holds
 *   every page at 30): back to where it was, and it stays there for a long while.
 */
export interface ScaleRules {
  /** Share of the width and height that the pixel cap allows. */
  min: number;
  max: number;
  /** One step. */
  step: number;
  /** Milliseconds: a frame on time, at most. */
  target: number;
  /** Judged over at least this many milliseconds and frames. */
  windowMs: number;
  windowFrames: number;
  /** Milliseconds on time before the first try of a step up; doubles with each failure up to the second number. */
  retry: [number, number];
  /** Pixels turned out not to matter: leave it for this many milliseconds. */
  rest: number;
}

export const RULES: ScaleRules = { min: 0.7, max: 1, step: 0.05, target: 1000 / 60, windowMs: 1500, windowFrames: 20, retry: [6000, 96_000], rest: 120_000 };

export interface ScaleState {
  scale: number;
  /** Frame times of the window that is open. */
  frames: number[];
  /** Milliseconds since the last window that ran long, a failed try or a rest. */
  good: number;
  /** Milliseconds of `good` needed before the next try up. */
  retry: number;
  /** Going down: where it started and how long frames took there. */
  descent: { from: number; ms: number } | null;
  /** The last change was a try up. */
  trying: boolean;
  /** Milliseconds left of doing nothing. */
  resting: number;
}

export const startState = (scale = 1, rules = RULES): ScaleState => ({ scale, frames: [], good: 0, retry: rules.retry[0], descent: null, trying: false, resting: 0 });

/** A frame longer than this is a hidden tab, a dialog or a loading hitch. It says nothing about pixels. */
const HITCH = 250;
/** Up to this many times the target counts as on time: about one frame in six that misses its beat. */
const LONG = 1.12;
/** Three steps take away a quarter of the pixels. If pixels were the limit, a good part of that shows in the time. */
const PROOF_STEPS = 3;
const PROOF_GAIN = 0.92;

const round = (v: number): number => Math.round(v * 1000) / 1000;

/** Mean frame time without the few longest: a stutter now and then is not a reason to change anything. */
export function typical(frames: readonly number[]): number {
  const a = [...frames].sort((x, y) => x - y);
  const n = Math.max(1, Math.ceil(a.length * 0.95));
  let sum = 0;
  for (let i = 0; i < n; i++) sum += a[i] ?? 0;
  return sum / n;
}

/**
 * One frame has been drawn; `ms` since the one before. `ignore`: the game is loading, so its times mean nothing.
 * Changes `s` and returns the scale to draw with from now on.
 */
export function decide(s: ScaleState, ms: number, ignore = false, rules = RULES): number {
  if (ignore || !(ms > 0) || ms > HITCH) {
    s.frames.length = 0;
    return s.scale;
  }
  if (s.resting > 0) {
    s.resting -= ms;
    return s.scale;
  }
  s.frames.push(ms);
  const span = s.frames.reduce((a, b) => a + b, 0);
  if (span < rules.windowMs || s.frames.length < rules.windowFrames) return s.scale;
  const t = typical(s.frames);
  s.frames.length = 0;

  if (t <= rules.target * LONG) {
    s.descent = null;
    if (s.trying) {
      // The step up holds. The next one need not wait longer than usual.
      s.trying = false;
      s.retry = rules.retry[0];
      s.good = 0;
    }
    s.good += span;
    if (s.scale < rules.max && s.good >= s.retry) {
      s.scale = round(Math.min(rules.max, s.scale + rules.step));
      s.trying = true;
      s.good = 0;
    }
    return s.scale;
  }

  s.good = 0;
  if (s.trying) {
    s.trying = false;
    s.retry = Math.min(rules.retry[1], s.retry * 2);
    s.scale = round(Math.max(rules.min, s.scale - rules.step));
    return s.scale;
  }
  s.descent ??= { from: s.scale, ms: t };
  const steps = (s.descent.from - s.scale) / rules.step;
  const atEnd = s.scale <= rules.min + 1e-6;
  if (steps > 0.5 && (steps > PROOF_STEPS - 0.5 || atEnd) && t > s.descent.ms * PROOF_GAIN) {
    s.scale = s.descent.from;
    s.descent = null;
    s.resting = rules.rest;
    return s.scale;
  }
  // Down to the floor in a few seconds if it is far off, otherwise by one step.
  if (!atEnd) s.scale = round(Math.max(rules.min, s.scale - rules.step * (t > rules.target * 1.6 ? 2 : 1)));
  return s.scale;
}

export type ScaleMode = 'auto' | number;

/** What the URL and the browser ask for. */
export function scaleMode(search: string, automated: boolean, rules = RULES): ScaleMode {
  const raw = new URLSearchParams(search).get('scale');
  if (raw === 'auto') return 'auto';
  const n = raw === null || raw.trim() === '' ? Number.NaN : Number(raw);
  if (Number.isFinite(n) && n > 0) return Math.min(rules.max, Math.max(0.5, n));
  if (raw !== null) console.warn(`[app] scale="${raw}" ignored: expected auto or a number from 0.5 to 1`);
  return automated ? 1 : 'auto';
}

/** Lives in the context. The light draws the scene into part of its target; where it has none, the shell resizes the canvas. */
export interface RenderScale {
  value: number;
  /** Set by whoever draws the scene at `value` and enlarges it afterwards. */
  handled: boolean;
}
