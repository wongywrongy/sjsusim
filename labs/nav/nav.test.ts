import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { DoorLink, RoadGraph, WalkGraph, XZ } from '../../shared/types.ts';
import { createNav } from './nav.ts';

const read = <T>(file: string) => JSON.parse(readFileSync(new URL(`../../public/data/nav/${file}`, import.meta.url), 'utf8')) as T;
const nav = createNav(read<RoadGraph>('roads.json'), read<WalkGraph>('walk.json'), read<DoorLink[]>('doors.json'));

/** The slow, obvious answer to hold the quick one against. */
function slowNearest(items: { points: XZ[] }[], x: number, z: number) {
  let best = Infinity;
  for (const { points } of items)
    for (let i = 1; i < points.length; i++) {
      const [a, b] = [points[i - 1]!, points[i]!];
      const d = [b[0] - a[0], b[1] - a[1]] as const;
      const t = Math.max(0, Math.min(1, ((x - a[0]) * d[0] + (z - a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2 || 1)));
      best = Math.min(best, Math.hypot(x - a[0] - d[0] * t, z - a[1] - d[1] * t));
    }
  return best;
}

/** Shortest distances from one node by plain relaxation until nothing changes. */
function slowDistances(from: string) {
  const far = new Map([[from, 0]]);
  for (let changed = true; changed; ) {
    changed = false;
    for (const e of nav.walkways.edges) {
      const size = e.points.reduce((s, p, i) => (i ? s + Math.hypot(p[0] - e.points[i - 1]![0], p[1] - e.points[i - 1]![1]) : 0), 0);
      for (const [a, b] of [[e.a, e.b], [e.b, e.a]] as const) {
        const cost = (far.get(a) ?? Infinity) + size;
        if (cost < (far.get(b) ?? Infinity) - 1e-9) {
          far.set(b, cost);
          changed = true;
        }
      }
    }
  }
  return far;
}

describe('nearest', () => {
  it('agrees with a search through everything, inside and outside the box', () => {
    for (let i = 0; i < 120; i++) {
      const [x, z] = [-450 + ((i * 397) % 1350), -640 + ((i * 211) % 1180)];
      expect(nav.nearestLane(x, z, { within: 900 })!.distance).toBeCloseTo(slowNearest(nav.roads.lanes, x, z), 6);
      expect(nav.nearestWalkway(x, z, 900)!.distance).toBeCloseTo(slowNearest(nav.walkways.edges, x, z), 6);
    }
  });

  it('finds the lane of a street that runs the way you face', () => {
    // South 10th Street is one-way: its lanes all run south-east, so facing the other way finds none of them
    const spot = nav.roads.lanes.find((l) => l.name === 'South 10th Street' && l.use === 'car')!;
    const [x, z] = spot.points[0]!;
    const hit = nav.nearestLane(x, z, { use: 'car' })!;
    expect(hit.item.name).toBe('South 10th Street');
    expect(hit.distance).toBeLessThan(0.01);
    expect(nav.nearestLane(x, z, { use: 'car', bearingDeg: hit.bearingDeg })!.item.name).toBe('South 10th Street');
    expect(nav.nearestLane(x, z, { use: 'car', bearingDeg: hit.bearingDeg + 180 })?.item.name).not.toBe('South 10th Street');
  });

  it('says so when nothing is near', () => {
    expect(nav.nearestLane(5000, 5000, { within: 50 })).toBeNull();
  });
});

describe('walk between doors', () => {
  // Service doors are drawn but nobody walks to them, so they have no walking node.
  const doors = nav.doors.filter((d) => !d.service);

  it('is the shortest way, joined up from door to door', () => {
    const from = doors[0]!;
    const node = nav.walkways.nodes.find((n) => n.door === from.id)!;
    const far = slowDistances(node.id);
    for (const to of doors.filter((_, i) => i % 9 === 4)) {
      const walk = nav.walk(from.id, to.id)!;
      expect(walk.length).toBeCloseTo(far.get(nav.walkways.nodes.find((n) => n.door === to.id)!.id)!, 6);
      const [first, last] = [walk.points[0]!, walk.points[walk.points.length - 1]!];
      expect(Math.hypot(first[0] - from.x, first[1] - from.z)).toBeLessThan(0.1);
      expect(Math.hypot(last[0] - to.x, last[1] - to.z)).toBeLessThan(0.1);
      const drawn = walk.points.reduce((s, p, i) => (i ? s + Math.hypot(p[0] - walk.points[i - 1]![0], p[1] - walk.points[i - 1]![1]) : 0), 0);
      expect(Math.abs(drawn - walk.length)).toBeLessThan(0.05 * walk.edges.length);
    }
  });

  it('reaches every door from the first one', () => {
    expect(doors.filter((d) => !nav.walk(doors[0]!.id, d.id)).map((d) => d.id)).toEqual([]);
  });

  it('never leads to a service door', () => {
    const nodes = new Set(nav.walkways.nodes.map((n) => n.door));
    expect(nav.doors.filter((d) => d.service && nodes.has(d.id)).map((d) => d.id)).toEqual([]);
  });

  it('keeps off steps when asked', () => {
    for (const to of doors.filter((_, i) => i % 5 === 0)) {
      const walk = nav.walk(doors[0]!.id, to.id, { stepFree: true });
      if (walk) expect(walk.edges.some((e) => e.kind === 'steps')).toBe(false);
    }
  });

  it('knows no door by a wrong name', () => {
    expect(nav.walk('nowhere:1', doors[0]!.id)).toBeNull();
  });
});
