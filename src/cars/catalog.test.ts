import { describe, expect, it } from 'vitest';
import { AFTERMARKET, type CarType, HABITS, TYPES, dealCar } from './catalog';

const types = Object.keys(TYPES) as CarType[];

describe('cars as data', () => {
  it('deals the same car for the same seed, and every part it names exists', () => {
    for (const type of types) for (let seed = 1; seed <= 200; seed++) {
      const car = dealCar('a', seed, type, seed % 2 ? undefined : (seed % 11) / 10, seed % 3 ? undefined : HABITS[seed % HABITS.length]);
      expect(JSON.parse(JSON.stringify(car))).toEqual(dealCar('a', seed, type, seed % 2 ? undefined : (seed % 11) / 10, seed % 3 ? undefined : HABITS[seed % HABITS.length]));
      const { mods } = car, kit = TYPES[type].kit as readonly string[], rims = [...TYPES[type].rims, ...AFTERMARKET] as string[];
      expect(rims).toContain(mods.rim);
      if (mods.odd) expect(rims).toContain(mods.odd.rim);
      if (mods.wing) expect(kit).toContain(mods.wing === 'duck' ? 'spoiler_duck' : 'spoiler_wing');
      if (mods.stickers) expect(kit).toContain(mods.stickers === 'one' ? 'sticker_one' : 'stickers');
      if (mods.lip === 'blade') expect(kit).toContain('lip_blade');
      if (mods.exhaust === 'quad') expect(kit).toContain('exhaust_quad');
      if (mods.tape) expect(kit).toContain('tape');
    }
  });

  it('shows a habit on the car', () => {
    const car = (habit: (typeof HABITS)[number], type: CarType) => dealCar('a', 7, type, undefined, habit);
    for (const type of types) {
      expect(car('never_runs', type)).toMatchObject({ habit: 'never_runs', flat: expect.any(Number), mods: { stance: 'stock', wing: false } });
      expect(car('washed_daily', type)).toMatchObject({ dirt: 0, dent: 0 });
    }
    expect(car('one_sticker', 'compact_sedan').mods).toMatchObject({ stickers: 'one', wing: false, stance: 'stock' });
    expect(car('not_tuned_yet', 'compact_sedan').mods).toMatchObject({ stance: 'slammed', wing: true, stickers: true });
    expect(car('loud_early', 'tuner_coupe').mods.exhaust).toBe('quad');
  });

  it('opens a hood on enough types for a row of ten', () => {
    const open = types.filter((t) => TYPES[t].hood);
    expect(open.length).toBeGreaterThanOrEqual(7);
    expect(TYPES.mid_engine.hood?.rear).toBe(true);
  });
});
