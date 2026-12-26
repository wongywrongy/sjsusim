import { describe, expect, it } from 'vitest';
import { RULES, type ScaleState, decide, scaleMode, startState, typical } from './resolution';

/** A machine: how long a frame takes at a scale, put on the beat of its screen. */
interface Machine {
  /** Milliseconds the graphics card needs at full size, and the part of it that does not depend on pixels. */
  gpu: number;
  fixed?: number;
  cpu?: number;
  hz?: number;
}

/** Frames as a browser delivers them: each one shows at the first beat after it is done, two may be under way. */
function run(s: ScaleState, m: Machine, seconds: number, more: (t: number, i: number) => { extra?: number; ignore?: boolean } = () => ({})): { changes: { t: number; scale: number }[]; scale: number } {
  const beat = 1000 / (m.hz ?? 60);
  const changes: { t: number; scale: number }[] = [];
  let t = 0;
  let done = 0;
  for (let i = 0; t < seconds * 1000; i++) {
    const { extra = 0, ignore = false } = more(t / 1000, i);
    const fixed = m.fixed ?? 0;
    const need = Math.max(m.cpu ?? 0, fixed + (m.gpu - fixed) * s.scale ** 2) + extra;
    done = Math.max(done, t) + need;
    const shown = Math.max(t + beat, Math.ceil((done - beat) / beat - 1e-9) * beat);
    const before = s.scale;
    decide(s, shown - t, ignore);
    t = shown;
    if (s.scale !== before) changes.push({ t: t / 1000, scale: s.scale });
  }
  return { changes, scale: s.scale };
}

describe('resolution that adapts', () => {
  it('leaves a machine that keeps up alone, on every screen', () => {
    for (const hz of [60, 75, 90, 120, 144]) expect(run(startState(), { gpu: 11, hz }, 60).changes, `${hz} Hz`).toEqual([]);
  });

  it('is content with 60 on a 120 Hz screen', () => {
    expect(run(startState(), { gpu: 15.5, hz: 120 }, 60).changes).toEqual([]);
  });

  it('goes down in small steps, never two within a second, and settles where frames are on time', () => {
    const s = startState();
    const { changes } = run(s, { gpu: 24, fixed: 3 }, 30);
    expect(changes.length).toBeGreaterThan(1);
    let before = { t: 0, scale: 1 };
    for (const c of changes) {
      expect(Math.abs(c.scale - before.scale)).toBeLessThanOrEqual(RULES.step * 2 + 1e-9);
      expect(c.t - before.t).toBeGreaterThan(1);
      before = c;
    }
    expect(3 + 21 * s.scale ** 2).toBeLessThan(1000 / 60 * 1.12);
    expect(s.scale).toBeGreaterThanOrEqual(0.75);
  });

  it('stops at the floor when even that is not enough', () => {
    const s = startState();
    run(s, { gpu: 60 }, 40);
    expect(s.scale).toBe(RULES.min);
  });

  it('does not pump: at the edge, tries up become rare', () => {
    const s = startState();
    const { changes } = run(s, { gpu: 21 }, 600);
    // After the way down, each failed try is one step up and one down.
    const late = changes.filter((c) => c.t > 300);
    expect(late.length).toBeLessThanOrEqual(8);
    for (const c of late) expect(c.scale).toBeGreaterThanOrEqual(0.8);
  });

  it('comes back up when the view gets lighter', () => {
    const s = startState();
    run(s, { gpu: 30 }, 20);
    expect(s.scale).toBeLessThan(0.85);
    run(s, { gpu: 9 }, 120);
    expect(s.scale).toBe(1);
  });

  it('a frame that waits for the processor: goes back up and stays there', () => {
    const s = startState();
    const { changes } = run(s, { gpu: 8, cpu: 27 }, 100);
    expect(s.scale).toBe(1);
    expect(changes.length).toBeLessThanOrEqual(4);
    expect(changes.at(-1)!.t).toBeLessThan(12);
  });

  it('a browser that holds every page at 30 frames a second: the same', () => {
    const s = startState();
    run(s, { gpu: 6, hz: 30 }, 60);
    expect(s.scale).toBe(1);
  });

  it('hidden tabs, stutters and loading change nothing', () => {
    const s = startState();
    for (let i = 0; i < 20; i++) decide(s, 1000);
    decide(s, 60_000);
    decide(s, 0);
    expect(run(s, { gpu: 10 }, 60, (_, i) => ({ extra: i % 40 === 0 ? 90 : 0 })).changes).toEqual([]);
    expect(run(s, { gpu: 40 }, 30, () => ({ ignore: true })).changes).toEqual([]);
  });

  it('typical() ignores the longest twentieth', () => {
    expect(typical([...new Array<number>(19).fill(10), 200])).toBe(10);
    expect(typical([])).toBe(0);
  });
});

describe('?scale=', () => {
  it('is fixed at 1 under automation unless asked', () => {
    expect(scaleMode('', true)).toBe(1);
    expect(scaleMode('', false)).toBe('auto');
    expect(scaleMode('?scale=auto', true)).toBe('auto');
    expect(scaleMode('?scale=0.8', false)).toBe(0.8);
    expect(scaleMode('?scale=9', true)).toBe(1);
  });
});
