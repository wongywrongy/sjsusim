/** Footsteps and wheels: rhythm, variety, the right recording for the ground. */
import { describe, expect, it } from 'vitest';
import { Joints, airLevel, emptyRideMix, rideFeel, rideMix } from './ride';
import { Picker, createRng } from './rng';
import { SOUNDS } from './sounds.gen';
import { Footsteps, STEP_SOUND, StepClock, cadence, stepTakes } from './steps';
import { FakeBank, FakeContext } from './test-context';
import { SURFACES, type SoundEvent, type Surface, emptyFrame } from './types';

describe('Picker', () => {
  it('never deals a take again within the last few, and uses them all', () => {
    const picker = new Picker(createRng(5), 4);
    const dealt = Array.from({ length: 500 }, () => picker.pick(10));
    for (let i = 1; i < dealt.length; i++) expect(dealt.slice(Math.max(0, i - 4), i)).not.toContain(dealt[i]);
    expect(new Set(dealt).size).toBe(10);
  });

  it('respects weights and copes with short lists', () => {
    const picker = new Picker(createRng(5), 4);
    for (let i = 0; i < 100; i++) expect(picker.pick(6, (k) => (k < 2 ? 1 : 0))).toBeLessThan(2);
    expect(picker.pick(1)).toBe(0);
  });
});

describe('the rhythm of walking', () => {
  const steps = (speed: number, seconds: number, dt: (k: number) => number): number[] => {
    const clock = new StepClock();
    const times: number[] = [];
    for (let t = 0, k = 0; t < seconds; k++) {
      const wait = clock.advance(dt(k), speed);
      t += dt(k);
      if (wait >= 0) times.push(t + wait);
    }
    return times;
  };

  it('is even, whatever the frame rate does', () => {
    const uneven = steps(2.4, 30, (k) => (k % 7 === 0 ? 0.045 : 0.012));
    const gaps = uneven.slice(1).map((t, i) => t - uneven[i]!);
    for (const g of gaps) expect(g).toBeCloseTo(1 / cadence(2.4), 3);
  });

  it('gets faster with speed and never becomes a machine gun', () => {
    let last = 0;
    for (let v = 0.4; v < 30; v += 0.2) {
      expect(cadence(v)).toBeGreaterThanOrEqual(last);
      last = cadence(v);
    }
    expect(last).toBeLessThanOrEqual(3.2);
    // A second without a frame is one step, not three.
    const clock = new StepClock();
    expect(clock.advance(1, 6)).toBe(0);
    expect(clock.advance(0.016, 6)).toBe(-1);
  });

  it('stops when the player stops', () => expect(steps(0.1, 5, () => 0.016)).toHaveLength(0));
});

function walk(surface: Surface, speed: number, seconds = 30): SoundEvent[] {
  const ctx = new FakeContext();
  const log: SoundEvent[] = [];
  const steps = new Footsteps(ctx.real, ctx.node(), new FakeBank(), createRng(2), (e) => log.push(e));
  const f = { ...emptyFrame(), vx: speed };
  for (let t = 0; t < seconds; t += 1 / 60) {
    ctx.currentTime = t;
    steps.update(1 / 60, f, () => surface);
  }
  return log;
}

describe('footsteps', () => {
  it.each(SURFACES)('on %s use its own recordings and never the same one twice in a row', (surface) => {
    for (const speed of [1.2, 2.4, 6]) {
      const log = walk(surface, speed);
      expect(log.length).toBeGreaterThan(40);
      expect(new Set(log.map((e) => e.sound))).toEqual(new Set([STEP_SOUND[surface]]));
      for (let i = 1; i < log.length; i++) expect(log[i]!.take).not.toBe(log[i - 1]!.take);
      expect(new Set(log.map((e) => e.take)).size).toBeGreaterThanOrEqual(4);
    }
  });

  it('run on running takes where there are any', () => {
    const takes = SOUNDS.step_concrete.takes!;
    expect(takes.some((t) => t.label === 'run')).toBe(true);
    for (const e of walk('concrete', 6)) expect(takes[e.take!]!.label).toBe('run');
    for (const e of walk('concrete', 1.4)) expect(takes[e.take!]!.label).not.toBe('run');
    expect(stepTakes([{}, {}], true)).toBeUndefined();
  });

  it('are silent in the air and land with both feet', () => {
    const ctx = new FakeContext();
    const log: SoundEvent[] = [];
    const steps = new Footsteps(ctx.real, ctx.node(), new FakeBank(), createRng(2), (e) => log.push(e));
    const f = { ...emptyFrame(), vx: 2.4, grounded: false, vy: -4 };
    for (let i = 0; i < 60; i++) steps.update(1 / 60, f, () => 'grass');
    expect(log).toHaveLength(0);
    f.grounded = true;
    steps.update(1 / 60, f, () => 'grass');
    expect(log).toHaveLength(2);
  });
});

describe('the bike', () => {
  const at = (speed: number, surface = 'concrete', pedalling = 0, braking = 0, down = true) => rideMix(speed, rideFeel(surface), pedalling, braking, down, emptyRideMix());

  it('rolls louder with speed, on what it rolls on', () => {
    expect(at(8).tire).toBeGreaterThan(at(3).tire);
    expect(at(0).tire).toBeLessThan(-55);
    expect(at(8, 'concrete', 0, 0, false).tire).toBeLessThan(-55);
    expect(rideFeel('grass').tire).toBe('tire_soft');
    expect(at(5, 'brick').bricks).toBeGreaterThan(-20);
    expect(at(5, 'asphalt').bricks).toBeLessThan(-55);
    expect(rideFeel('a surface nobody has named yet').tire).toBe('tire_hard');
  });

  it('ticks when coasting, whirs when pedalling, rubs when braking', () => {
    expect(at(6).hub).toBeGreaterThan(-10);
    expect(at(6, 'concrete', 1).hub).toBeLessThan(-55);
    expect(at(6, 'concrete', 1).chain).toBeGreaterThan(-3);
    expect(at(6, 'concrete', 0, 1).rub).toBeGreaterThan(-20);
    expect(at(6).rub).toBeLessThan(-55);
  });

  it('hears wind when fast', () => {
    expect(airLevel(2)).toBeLessThan(-55);
    expect(airLevel(12)).toBeGreaterThan(airLevel(6) + 6);
  });

  it('ticks once per joint and wheel', () => {
    const joints = new Joints();
    let [front, rear] = [0, 0];
    for (let i = 0; i < 600; i++) {
      const hit = joints.advance(0.05, 1.5);
      front += hit & 1;
      rear += hit >> 1;
    }
    expect(front).toBeGreaterThanOrEqual(19);
    expect(front).toBeLessThanOrEqual(20);
    expect(Math.abs(front - rear)).toBeLessThanOrEqual(1);
  });
});
