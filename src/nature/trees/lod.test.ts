import { describe, expect, it } from 'vitest';
import { FAR, InstanceList, type LevelSettings, LevelPicker, MID, NEAR, pack, TREE_BITS } from './lod';

const SETTINGS: LevelSettings = { triangles: 300_000, near: 17, mid: 7, midRange: [30, 130], reach: 3000 };
const COST = { near: 14_000, mid: 2_800 };
/** Everything is in view: six planes that let all points through. */
const OPEN = new Float32Array(24).map((_, i) => (i % 4 === 3 ? 1e9 : 0));

function wood(places: [number, number][], settings = SETTINGS) {
  const n = places.length;
  const of = (v: number) => new Float32Array(n).fill(v);
  const picker = new LevelPicker(
    { count: n, x: Float32Array.from(places, (p) => p[0]), y: of(0), z: Float32Array.from(places, (p) => p[1]), height: of(12), radius: of(4), base: of(3), variant: new Uint16Array(n) },
    [COST], 4, settings,
  );
  const near = [new InstanceList()];
  const mid = [new InstanceList()];
  const far = new InstanceList();
  const look = (x: number, z: number, dt = 1 / 60, ready = true) => picker.pick([x, 1.7, z], OPEN, dt, () => ready, near, mid, far);
  const used = () => near[0]!.count * COST.near + mid[0]!.count * COST.mid + far.count * 4;
  return { picker, near: near[0]!, mid: mid[0]!, far, look, used };
}
const grid = (n: number, step: number): [number, number][] => Array.from({ length: n * n }, (_, i) => [((i % n) - n / 2) * step, (Math.floor(i / n) - n / 2) * step]);

describe('LevelPicker', () => {
  it('gives close trees more detail', () => {
    const w = wood([[0, -8], [0, -50], [0, -600]]);
    w.look(0, 0);
    expect([...w.picker.level]).toEqual([NEAR, MID, FAR]);
  });
  it('stays inside the triangle budget wherever the camera stands, also while trees change level', () => {
    const w = wood(grid(60, 9));
    w.look(-200, -200);
    let most = 0;
    for (let i = 0; i < 1200; i++) {
      w.look(-200 + i * 0.35, -200 + i * 0.3);
      expect(w.used()).toBe(w.picker.triangles);
      most = Math.max(most, w.used());
    }
    expect(most).toBeLessThanOrEqual(SETTINGS.triangles);
    expect(w.near.count + w.mid.count).toBeGreaterThan(20);
  });
  it('pulls detail in from the back: no far tree has more detail than a closer one of the same kind', () => {
    const w = wood(grid(40, 9));
    w.look(3, 5);
    const d = grid(40, 9).map(([x, z]) => Math.hypot(x - 3, z - 5));
    const farthestNear = Math.max(...d.filter((_, i) => w.picker.level[i] === NEAR));
    const closestFar = Math.min(...d.filter((_, i) => w.picker.level[i] === FAR));
    expect(farthestNear).toBeLessThan(closestFar);
  });
  it('fades between two levels with patterns that fill each other, then draws one', () => {
    const w = wood([[0, -40]]);
    w.look(0, 90);
    expect(w.picker.level[0]).toBe(FAR);
    let both = 0;
    for (let i = 0; i < 60; i++) {
      w.look(0, 0);
      const parts = [w.mid, w.far].flatMap((l) => [...l.data.subarray(0, l.count)]);
      if (parts.length === 2) {
        both++;
        expect((parts[0]! >> TREE_BITS) & 63).toBe((parts[1]! >> TREE_BITS) & 63);
        expect(parts.filter((p) => p & (1 << 24))).toHaveLength(1);
      }
    }
    expect(both).toBeGreaterThan(10);
    expect([w.near.count, w.mid.count, w.far.count]).toEqual([0, 1, 0]);
    expect(w.picker.fading).toBe(0);
  });
  it('does not flicker at a border', () => {
    const w = wood([[0, 0]]);
    let changes = 0;
    let last = -1;
    for (let i = 0; i < 600; i++) {
      w.look(0, 88 + Math.sin(i / 10) * 1.2);
      if (w.picker.level[0] !== last) changes++;
      last = w.picker.level[0]!;
    }
    expect(changes).toBeLessThanOrEqual(2);
  });
  it('shows a jump at once, without fading', () => {
    const w = wood(grid(20, 9));
    w.look(-90, -90);
    w.picker.reset();
    w.look(60, 60);
    expect(w.picker.fading).toBe(0);
    const again = wood(grid(20, 9));
    again.look(60, 60);
    expect([...w.picker.level]).toEqual([...again.picker.level]);
  });
  it('uses what is loaded', () => {
    const w = wood([[0, -8]]);
    w.look(0, 0, 1 / 60, false);
    expect(w.picker.level[0]).toBe(FAR);
    for (let i = 0; i < 40; i++) w.look(0, 0);
    expect(w.picker.level[0]).toBe(NEAR);
  });
  it('leaves out what is behind the camera', () => {
    const w = wood([[0, -50], [0, 50]]);
    const ahead = OPEN.slice();
    ahead.set([0, 0, -1, 0]); // only z < 0
    w.picker.pick([0, 1.7, 0], ahead, 1 / 60, () => true, [w.near], [w.mid], w.far);
    expect(w.picker.inView).toBe(1);
  });
  it('lists shadow casters from near to far', () => {
    const w = wood(grid(30, 9));
    const list = new InstanceList();
    const d: number[] = [];
    w.picker.around(10, 10, 60, list, d);
    expect(list.count).toBe(d.length);
    expect(d.length).toBeGreaterThan(50);
    for (let i = 1; i < d.length; i++) expect(d[i]! - d[i - 1]!).toBeGreaterThan(-1);
  });
});

it('never rounds a running fade up to done: the level that leaves would be drawn whole for one picture', () => {
  for (let f = 0; f < 1; f += 0.001) expect((pack(1, f, true) >> TREE_BITS) & 63).toBeLessThan(63);
  expect((pack(1, 0.9999, true) >> TREE_BITS) & 63).toBe((pack(1, 0.9999, false) >> TREE_BITS) & 63);
  expect((pack(1, 1, false) >> TREE_BITS) & 63).toBe(63);
});

it('packs tree, fade and flag', () => {
  const p = pack(4711, 1, true);
  expect(p & 0x3ffff).toBe(4711);
  expect((p >> 18) & 63).toBe(63);
  expect(p >> 24).toBe(1);
});
