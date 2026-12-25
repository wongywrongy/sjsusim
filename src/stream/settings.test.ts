import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { QualityLevel } from '../../shared/types';
import { SETTINGS, midOf } from './settings';

interface Limit {
  low: number;
  medium: number;
  high: number;
  share: Record<QualityLevel, Record<string, number>>;
}
const budgets = JSON.parse(readFileSync(new URL('../../tools/assets/budgets.json', import.meta.url), 'utf8')) as { limits: Record<string, Limit>; streaming: Record<QualityLevel, { mainThreadMs: number; downloads: number }> };
const LEVELS = ['low', 'medium', 'high'] as const;

describe('budgets.json', () => {
  it('every share adds up to its limit, and holds something back for people and cars', () => {
    for (const [name, limit] of Object.entries(budgets.limits)) {
      for (const q of LEVELS) {
        const sum = Object.values(limit.share[q]).reduce((a, b) => a + b, 0);
        // Before the player can walk there is a little room left on purpose.
        if (name === 'beforeWalkMB') expect(sum, `${name} ${q}`).toBeLessThanOrEqual(limit[q] + 1e-6);
        else expect(sum, `${name} ${q}`).toBeCloseTo(limit[q], 6);
        expect(limit.share[q]['people+cars'], `${name} ${q}`).toBeDefined();
        if (name !== 'beforeWalkMB') expect(limit.share[q]['people+cars'], `${name} ${q}`).toBeGreaterThan(0);
      }
      expect(limit.low, name).toBeLessThanOrEqual(name === 'simulationMs' ? 4 : limit.medium);
    }
  });
});

describe('streaming settings', () => {
  it('stay inside the budget', () => {
    for (const q of LEVELS) {
      const s = SETTINGS[q];
      expect(s.tileGeometry / 1e6, q).toBeLessThanOrEqual(budgets.limits.geometryMB!.share[q].buildings!);
      expect(s.modelGeometry / 1e6, q).toBeLessThanOrEqual(budgets.limits.geometryMB!.share[q].landmarks!);
      expect(s.modelTextures / 1e6, q).toBeLessThanOrEqual(budgets.limits.textureMB!.share[q].landmarks!);
      expect(s.mainThreadMs, q).toBeLessThanOrEqual(budgets.streaming[q].mainThreadMs);
      expect(s.downloads, q).toBeLessThanOrEqual(budgets.streaming[q].downloads);
    }
  });

  it('light tiles reach further for tall buildings, twice as far at most', () => {
    expect([midOf(260, 5), midOf(260, 15), midOf(260, 45), midOf(260, 75), midOf(260, 300)]).toEqual([260, 260, 390, 520, 520]);
  });
});
