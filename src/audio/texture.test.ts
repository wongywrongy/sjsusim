/** Loop points: how a recording is held for longer than it lasts. */
import { describe, expect, it } from 'vitest';
import { createRng } from './rng';
import { SOUNDS, type SoundId } from './sounds.gen';
import { FakeContext, FakeNode, type FakeSource } from './test-context';
import { AHEAD, EDGE, FADE_IN, FADE_OUT, MIN_GAP, type TextureOptions, TexturePlayer, pickOffset, stretchLength } from './texture';

const TEXTURES = (Object.keys(SOUNDS) as SoundId[]).filter((id) => SOUNDS[id].kind === 'texture');
const OPTIONS: TextureOptions = { stretch: [6, 13], fade: 2 };
const ALL: TextureOptions[] = [OPTIONS, { stretch: [1.5, 5], fade: 0.35, maxRate: 1.15 }, { stretch: [9, 18], fade: 3 }];

describe('crossfades', () => {
  it('keep the power constant and start and end at silence', () => {
    for (let i = 0; i < FADE_IN.length; i++) expect(FADE_IN[i]! ** 2 + FADE_OUT[i]! ** 2).toBeCloseTo(1, 5);
    expect(FADE_IN[0]).toBe(0);
    expect(FADE_OUT.at(-1)).toBe(0);
  });
});

describe('stretches', () => {
  it('stay inside the file, clear of its ends, whatever the file and the seed', () => {
    for (const id of TEXTURES) {
      const { seconds } = SOUNDS[id];
      for (const options of ALL) {
        const rng = createRng(id.length * 31);
        for (let k = 0; k < 200; k++) {
          const length = stretchLength(rng, seconds, options);
          expect(length).toBeGreaterThan(2 * options.fade);
          const need = length * (options.maxRate ?? 1);
          const at = pickOffset(rng, seconds, need, []);
          expect(at).toBeGreaterThanOrEqual(EDGE);
          expect(at + need).toBeLessThanOrEqual(seconds - EDGE + 1e-9);
        }
      }
    }
  });

  it('start away from what else plays from the same file', () => {
    const rng = createRng(4);
    for (let k = 0; k < 300; k++) {
      const busy = [2 + rng() * 10, 2 + rng() * 10];
      const at = pickOffset(rng, 20, 6, busy);
      expect(Math.min(...busy.map((b) => Math.abs(b - at)))).toBeGreaterThanOrEqual(MIN_GAP);
    }
  });
});

function play(seconds: number, duration = 18, stall?: [from: number, to: number]): { ctx: FakeContext; stretches: { start: number; end: number; offset: number; src: FakeSource; gain: FakeNode }[] } {
  const ctx = new FakeContext();
  const player = new TexturePlayer(ctx.real, { duration } as AudioBuffer, ctx.node(), createRng(9), OPTIONS);
  for (let t = 0; t < seconds; t += 0.1) {
    if (stall && t > stall[0] && t < stall[1]) continue;
    ctx.currentTime = t;
    player.update(t);
  }
  const stretches = ctx.sources.map((src) => {
    const gain = src.outs[0] ?? new FakeNode('gone');
    return { start: src.startAt, end: src.stopAt - 0.01, offset: src.offset, src, gain };
  });
  return { ctx, stretches };
}

describe('the player', () => {
  it('starts each stretch exactly where the last one begins to fade, for ten minutes', () => {
    const { stretches } = play(600);
    expect(stretches.length).toBeGreaterThan(50);
    for (let i = 1; i < stretches.length; i++) expect(stretches[i]!.start).toBeCloseTo(stretches[i - 1]!.end - OPTIONS.fade, 6);
  });

  it('never loops a file and never starts twice at the same place', () => {
    const { stretches } = play(600);
    expect(stretches.every((s) => !s.src.loop)).toBe(true);
    expect(new Set(stretches.map((s) => s.offset.toFixed(4))).size).toBe(stretches.length);
    // No beat either: the times between starts are all different.
    const gaps = stretches.slice(1).map((s, i) => (s.start - stretches[i]!.start).toFixed(3));
    expect(new Set(gaps).size).toBeGreaterThan(gaps.length * 0.9);
  });

  it('leaves no hole when frames stop for less than it plans ahead', () => {
    const { stretches } = play(120, 18, [30, 30 + AHEAD - 0.3]);
    for (let i = 1; i < stretches.length; i++) expect(stretches[i]!.start).toBeLessThanOrEqual(stretches[i - 1]!.end - OPTIONS.fade + 1e-6);
  });

  it('goes on from now after a long stall instead of catching up in a burst', () => {
    const { stretches } = play(120, 18, [30, 75]);
    const late = stretches.filter((s) => s.start > 60 && s.start < 80);
    expect(late.length).toBeLessThanOrEqual(4);
    expect(late[0]!.start).toBeGreaterThan(74.9);
  });
});
