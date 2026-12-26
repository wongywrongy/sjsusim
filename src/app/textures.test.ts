import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { LIMITS, MAX_MB, type TextureDetail, TextureTier, type TierInput, type TierMemory, decideTextures, sum, tierState } from './textures';

const memory = (value: string | null = null): TierMemory & { value: string | null } => ({ value, get() { return this.value; }, set(v) { this.value = v; } });
const input = (more: Partial<TierInput> = {}): TierInput => ({ detail: 'auto', top: 4, loading: false, scale: 1, ...more });

/** Frames of `ms` for `seconds`. */
function run(tier: TextureTier, seconds: number, ms = 16.7, { loading = false, scale = 1 } = {}): number {
  for (let t = 0; t < seconds * 1000; t += ms) tier.frame(ms, loading, scale);
  return Math.round(tier.totalMB);
}

describe('texture limits', () => {
  it('are the ones in budgets.json', () => {
    const b = JSON.parse(readFileSync('tools/assets/budgets.json', 'utf8'));
    const { share, start } = b.limits.textureMB;
    for (const q of ['low', 'medium', 'high'] as const) expect(LIMITS[q]).toEqual(share[q]);
    expect(LIMITS.start).toEqual(start.medium);
    expect([sum(LIMITS.start), sum(LIMITS.medium), MAX_MB]).toEqual([700, b.limits.textureMB.medium, b.presets.max.textureMB]);
  });
  it('low and high never change', () => {
    for (const q of ['low', 'high'] as const) {
      const t = new TextureTier(q, 'auto', null, memory());
      expect(run(t, 60)).toBe(sum(LIMITS[q]));
      expect(t.limit('nature')).toBe(LIMITS[q].nature);
    }
  });
});

describe('automatic', () => {
  it('waits for 20 s on time, then goes up step by step to 1200', () => {
    const t = new TextureTier('medium', 'auto', null, memory());
    const seen: number[] = [];
    t.on((x) => seen.push(x.totalMB));
    expect(run(t, 19)).toBe(700);
    expect(run(t, 4)).toBe(825);
    expect(run(t, 60)).toBe(1200);
    expect(seen).toEqual([700, 825, 950, 1075, 1200]);
    expect(t.limit('nature')).toBe(LIMITS.medium.nature);
  });
  it('counts 20 s in a row: loading or a lower resolution starts it over', () => {
    const t = new TextureTier('medium', 'auto', null, memory());
    run(t, 15);
    run(t, 1, 16.7, { loading: true });
    expect(run(t, 15)).toBe(700);
    run(t, 3, 16.7, { scale: 0.95 });
    expect(run(t, 15)).toBe(700);
    expect(run(t, 60, 16.7, { scale: 0.9 })).toBe(700);
  });
  it('never goes up on long frames', () => {
    expect(run(new TextureTier('medium', 'auto', null, memory()), 120, 25)).toBe(700);
  });
  it('goes back to 700 on long frames and stays there, after a reload too', () => {
    const m = memory();
    const t = new TextureTier('medium', 'auto', null, m);
    expect(run(t, 30)).toBeGreaterThan(700);
    expect(m.value).toBe('up');
    run(t, 1.6, 25); // one long window is a stutter
    expect(t.raised).toBe(true);
    expect(run(t, 4, 25)).toBe(700);
    expect(t.fell).toBe('slow');
    expect(t.givesWay).toBe(false);
    expect(run(t, 120)).toBe(700);
    t.goodbye();
    expect(run(new TextureTier('medium', 'auto', null, m), 120)).toBe(700);
  });
  it('takes several hitches as a card that is full, one as a hidden tab', () => {
    const s = tierState();
    s.stage = 2;
    decideTextures(s, 9000, input());
    expect(s.stage).toBe(2);
    for (let i = 0; i < 3; i++) decideTextures(s, 400, input());
    expect([s.stage, s.fell]).toEqual([0, 'slow']);
  });
});

describe('what the player chooses', () => {
  const at = (detail: TextureDetail, preset: 'max' | null = null, m = memory()) => new TextureTier('medium', detail, preset, m);
  it('standard: never more, and at once', () => {
    expect(run(at('standard'), 120)).toBe(700);
    const t = at('auto');
    run(t, 40);
    t.choose('standard', null);
    expect(t.totalMB).toBe(700);
  });
  it('sharp: all of it as soon as nothing loads, and long frames do not take it back', () => {
    const t = at('sharp');
    expect(run(t, 5, 16.7, { loading: true })).toBe(700);
    expect(run(t, 0.1)).toBe(1200);
    expect(run(t, 30, 30)).toBe(1200);
    expect(t.givesWay).toBe(false); // the resolution may adapt
  });
  it('max: up to 2000, spread over the same tracks', () => {
    const t = at('sharp', 'max');
    expect(run(t, 0.1)).toBe(2000);
    expect((Object.keys(LIMITS.start) as (keyof typeof LIMITS.start)[]).reduce((n, k) => n + t.limit(k), 0)).toBeCloseTo(2000);
    t.choose('sharp', null);
    expect(t.totalMB).toBe(1200);
  });
});

describe('a lost context', () => {
  it('keeps the next page at 700, whatever is chosen', () => {
    const m = memory();
    const t = new TextureTier('medium', 'sharp', null, m);
    run(t, 0.1);
    t.lost();
    t.goodbye();
    expect(m.value).toBe('lost');
    for (const detail of ['auto', 'sharp'] as const) expect(run(new TextureTier('medium', detail, 'max', m), 60)).toBe(700);
  });
  it('is assumed when the last page died with more than the start, and not after a normal goodbye', () => {
    const m = memory();
    const t = new TextureTier('medium', 'sharp', null, m);
    run(t, 0.1);
    expect(new TextureTier('medium', 'sharp', null, memory('up')).fell).toBe('lost');
    t.goodbye();
    expect(m.value).toBe(null);
  });
});
