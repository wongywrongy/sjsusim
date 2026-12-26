import { describe, expect, it } from 'vitest';
import { parseParams } from '../app/params';
import { browserName } from './index';
import { bytesOf } from './memory';
import { type Frames, asText, beatOf, judge, summarize, typicalGap, worst } from './report';
import { HOURS, LEGS, LEG_SECONDS, heightAt, metres, pose, profile } from './route';

const frames = (ms: number[], gpu: number[] = ms.map(() => Number.NaN)): Frames => ({ leg: 'a', lap: 0, ms, cpu: ms.map(() => 4), gpu, draws: ms.map(() => 200), triangles: ms.map(() => 1e6), textureMB: 500, geometryMB: 90 });

describe('the route', () => {
  it('is 60 seconds long, below 8 m/s, and never stands still', () => {
    expect(LEGS.length * LEG_SECONDS).toBe(60);
    for (const leg of LEGS) {
      expect(metres(leg) / LEG_SECONDS).toBeLessThan(8);
      expect(metres(leg) / LEG_SECONDS).toBeGreaterThan(1);
    }
  });
  it('depends on the time alone and turns without a jump', () => {
    for (const leg of LEGS) {
      let before = pose(leg, 0, { x: 0, z: 0, yaw: 0, pitch: 0 });
      expect([before.x, before.z, before.yaw]).toEqual([...leg.from, leg.look[0]![1]]);
      for (let t = 0; t <= LEG_SECONDS; t += 1 / 60) {
        const p = pose(leg, t, { x: 0, z: 0, yaw: 0, pitch: 0 });
        expect(Math.abs(p.yaw - before.yaw)).toBeLessThan(1);
        before = p;
      }
      const end = pose(leg, 99, { x: 0, z: 0, yaw: 0, pitch: 0 });
      expect(Math.hypot(end.x - leg.to[0], end.z - leg.to[1])).toBeLessThan(1e-9);
      expect(end.yaw).toBeCloseTo(leg.look.at(-1)![1]);
    }
  });
  it('rounds off a curb', () => {
    const h = profile(LEGS[0]!, (x) => (x > 80 ? 0.15 : 0), () => 0);
    expect(heightAt(h, 0)).toBe(0);
    expect(heightAt(h, LEG_SECONDS)).toBeCloseTo(0.15);
    for (let i = 1; i < h.length; i++) expect(h[i]! - h[i - 1]!).toBeLessThan(0.05);
  });
  it('is asked for in the URL, which also holds the rest still', () => {
    expect(parseParams('').bench).toBe(0);
    expect(parseParams('?bench=0').bench).toBe(0);
    expect(parseParams('?bench=10&time=3')).toMatchObject({ bench: 10, ui: 'off', time: HOURS, quality: 'medium' });
    expect(parseParams('?bench=1&quality=low').quality).toBe('low');
    expect(parseParams('?bench=x').problems).toHaveLength(1);
  });
});

describe('the numbers', () => {
  it('takes the mean of the slowest 1%, and keeps every hitch', () => {
    const ms = [...Array<number>(198).fill(10), 100, 50];
    expect(worst(ms)).toBe(75);
    const s = summarize([frames(ms)]);
    expect(s).toMatchObject({ frames: 200, longestMs: 100, worstMs: 75, gpu: null });
    expect(s.fps).toBeCloseTo(200_000 / 2130);
  });
  it('gives a GPU time only if most frames have one', () => {
    expect(summarize([frames([16, 16, 16], [5, 7, Number.NaN])]).gpu).toBe(6);
    expect(summarize([frames([16, 16, 16], [5, Number.NaN, Number.NaN])]).gpu).toBeNull();
    expect(summarize([frames([16, 16, 16], [0, 0, 0])]).gpu).toBeNull();
  });
  it('counts bytes of plain, half float and packed pictures', () => {
    expect(bytesOf(0x8058, 4, 4, 1)).toBe(64);
    expect(bytesOf(0x881a, 4, 4, 2)).toBe(256);
    expect(bytesOf(0x8e8c, 5, 4, 1)).toBe(32);
  });
  it('knows browsers by their name', () => {
    const mac = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko)';
    expect(browserName(`${mac} Version/18.3 Safari/605.1.15`)).toBe('Safari 18.3 on macOS');
    expect(browserName(`${mac} Chrome/140.0.0.0 Safari/537.36`)).toBe('Chrome 140 on macOS');
  });
});

describe('what the limit is', () => {
  const load = (steadyMs: number, cpu: number, gpu: number | null, worstMs = steadyMs) => ({ steadyMs, cpu, gpu, worstMs });
  const beat = 1000 / 60;
  it('is the screen if both resolutions keep up with it', () => {
    expect(judge(beat, load(16.7, 5, 3), load(16.7, 5, 1)).limit).toBe('screen');
    expect(judge(beat, load(16.7, 5, 3, 60), load(16.7, 5, 1)).why).toContain('hitches');
    expect(judge(1000 / 30, load(33.4, 5, null), load(33.3, 5, null)).why).toContain('power saving');
  });
  it('is the GPU if fewer pixels help', () => {
    expect(judge(beat, load(28, 6, 26), load(16.7, 6, 9)).limit).toBe('gpu');
    expect(judge(beat, load(40, 6, null), load(25, 6, null)).limit).toBe('gpu');
  });
  it('is the GPU too if it is busy all the time with shapes', () => {
    expect(judge(beat, load(30, 6, 28), load(29, 6, 27)).limit).toBe('gpu');
  });
  it('is the CPU if fewer pixels do not help', () => {
    expect(judge(beat, load(30, 28, 6), load(29.5, 28, 3)).limit).toBe('cpu');
    expect(judge(beat, load(30, 28, null), load(29.5, 28, null)).limit).toBe('cpu');
    expect(judge(beat, load(30, 8, 10), load(29.5, 8, 9)).why).toContain('cannot time');
  });
  it('is not put down to pixels if the CPU itself was quicker the second time', () => {
    // a real run with other programs busy during the first part
    const v = judge(1000 / 241, load(4.7, 4.5, 3.1), load(4.2, 3.6, 2.6));
    expect([v.limit, v.why.includes('quicker')]).toEqual(['cpu', true]);
    expect(judge(beat, load(28, 20, null), load(20, 13, null)).limit).toBe('unclear');
    // the main thread waits for a full GPU: its time falls too, but the GPU was busy all along
    expect(judge(beat, load(30, 27, 29), load(18, 15, 17)).limit).toBe('gpu');
  });
  it('is not guessed where nothing tells: an idle main thread and no GPU timer', () => {
    expect(judge(beat, load(33.3, 8, null), load(33.3, 8, null)).limit).toBe('unclear');
  });
  it('finds the beat of the screen, also from whole milliseconds or a busy start', () => {
    const at60 = Array.from({ length: 60 }, (_, i) => Math.round((i + 1) * beat) - Math.round(i * beat));
    expect(typicalGap(at60)! / beat).toBeCloseTo(1, 1);
    expect(beatOf(beat, at60)).toBe(beat);
    expect(beatOf(25, at60) / beat).toBeCloseTo(1, 1);
    expect(beatOf(null, at60) / beat).toBeCloseTo(1, 1);
    expect(beatOf(beat, at60.map(() => 40))).toBe(beat);
  });
});

it('writes a text with every number in it', () => {
  const s = summarize([frames([16, 17, 16])]);
  const text = asText({ setup: { date: 'today', quality: 'medium', textureLimitMB: 700, drawn: { full: '1920 x 1080', half: '960 x 540' }, window: 'w', screen: 's', browser: 'b', graphics: 'g', notes: ['odd'] }, beat: 16.7, verdict: judge(16.7, s, s), full: s, half: s, places: [{ id: 'a', title: 'Place', full: s, half: s }], laps: [s, s] });
  for (const part of ['Average fps', 'Worst 1%', 'not available', '960 x 540', 'Lap 2', 'medium', '500 MB', 'odd']) expect(text).toContain(part);
});
