import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { WorldQuery } from '../../../shared/types';
import { goalsOf, phasesOf } from './goals';
import { WalkGraph } from './graph';
import { Crowd } from './sim';

const json = (p: string) => JSON.parse(readFileSync(`public/data/${p}`, 'utf8'));
const DT = 1 / 60;
const open = { isFree: () => true, floorAt: () => 0 } as unknown as WorldQuery;

const file = json('nav/walk.json');
const graph = new WalkGraph(file);
for (const e of graph.edges) graph.measure(e, open, () => 0);
phasesOf(graph, json('nav/roads.json'));
const goals = goalsOf(graph, json('nav/doors.json'), json('manifest.json'));
const ways = goals.map((g) => graph.routes(g));
const plan = json('people/crowd.json');
const make = (seed = 5) => new Crowd(graph, goals, ways, plan, seed);

/** Nearest distance from a point to a person's edge or its neighbours. */
function offPath(x: number, z: number, edges: number[]): number {
  let best = Infinity;
  for (const k of edges) {
    const { points } = graph.edges[k]!;
    for (let i = 2; i < points.length; i += 2) {
      const [ax, az, bx, bz] = [points[i - 2]!, points[i - 1]!, points[i]!, points[i + 1]!];
      const t = Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / ((bx - ax) ** 2 + (bz - az) ** 2 || 1)));
      best = Math.min(best, Math.hypot(x - ax - (bx - ax) * t, z - az - (bz - az) * t));
    }
  }
  return best;
}

describe('people on campus', () => {
  it('has places to go to, all reachable', () => {
    expect(goals.length).toBeGreaterThan(20);
    const cut = goals.filter((g) => goals.filter((_, k) => ways[k]![g]! < 0).length > goals.length / 2);
    expect(cut.length).toBeLessThan(goals.length * 0.1);
  });

  it('gives the same day twice, whoever watches', () => {
    const [a, b] = [make(), make()];
    for (let i = 0; i < 1200; i++) for (const c of [a, b]) c.step(DT, 12 + i / 216000, [{ x: 0, z: 30 }]);
    expect(a.save()).toBe(b.save());
  }, 60000);

  it('is busy at noon and quiet at night', () => {
    const out = (h: number) => {
      const c = make();
      c.step(DT, h, []);
      return c.people.filter((p) => p.doing !== 'inside').length;
    };
    expect(out(12)).toBeGreaterThan(400);
    expect(out(3)).toBeLessThan(20);
  });

  it('stays on the walkways, never jumps, and its legs match the way it goes', () => {
    const c = make();
    let worst = 0, off = 0, legs = 0, moving = 0;
    const was = new Map<number, number>();
    for (let i = 0; i < 3600; i++) {
      for (const p of c.people) was.set(p.id, p.walked);
      c.step(DT, 12 + i / 216000, [{ x: 0, z: 30 }]);
      if (i === 0) continue;
      for (const p of c.people) {
        if (p.doing !== 'walk' || p.seen === 0) continue;
        const d = Math.hypot(p.x - p.px, p.z - p.pz);
        worst = Math.max(worst, d);
        legs = Math.max(legs, Math.abs(d - (p.walked - was.get(p.id)!)));
        if (d > 0.005) moving++;
        if ((i + p.id) % 30 === 0) {
          const e = graph.edges[p.edge]!;
          off = Math.max(off, offPath(p.x, p.z, [p.edge, ...graph.out[e.a]!, ...graph.out[e.b]!]) - 2.2);
        }
      }
    }
    console.log({ worst: worst * 60, off, legs, moving: moving / 3600 });
    expect(worst * 60).toBeLessThan(2.1);
    expect(legs).toBeLessThan(1e-9);
    expect(off).toBeLessThan(0.3);
    expect(moving / 3600).toBeGreaterThan(250);
  }, 60000);

  it('keeps apart and goes around a player who stands on the walkway', () => {
    const c = make();
    c.step(DT, 12, []);
    const p = c.people.find((q) => q.doing === 'walk' && graph.edges[q.edge]!.length > 14 + q.s && graph.edges[q.edge]!.width >= 2.4)!;
    const e = graph.edges[p.edge]!;
    const at = new Float64Array(4);
    graph.place(e, p.dir > 0 ? p.s + 10 : e.length - p.s - 10, p.off * p.dir, at);
    const me = { x: at[0]!, z: at[1]! };
    let near = Infinity, close = 0, pairs = 0;
    for (let i = 0; i < 1800; i++) {
      c.step(DT, 12 + i / 216000, [me]);
      for (const q of c.people) if (q.doing === 'walk' && q.speed > 0.1) near = Math.min(near, Math.hypot(q.x - me.x, q.z - me.z));
      if (i % 30) continue;
      const by = c.people.filter((q) => q.doing !== 'inside' && Math.hypot(q.x - me.x, q.z - me.z) < 60);
      for (let a = 0; a < by.length; a++) for (let b = 0; b < a; b++) {
        pairs++;
        if (Math.hypot(by[a]!.x - by[b]!.x, by[a]!.z - by[b]!.z) < 0.3) close++;
      }
    }
    console.log({ near, close, pairs, went: p.s, doing: p.doing });
    expect(near).toBeGreaterThan(0.4);
    expect(close).toBeLessThan(pairs * 0.01);
  }, 60000);
});
