import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { Manifest, XZ } from '../../../shared/types';
import { type Door, goalsOf } from '../crowd/goals';
import { WalkGraph } from '../crowd/graph';
import { type CharacterFile, spotsOf } from './cast';
import { DARK, Edge, type EdgeInput } from './edge';
import { Life } from './life';
import type { MoveFile } from './moves';
import { type Car, Patrol } from './patrol';
import type { StreetFile } from './street';
import { cutNear, keepClear } from './trails';
import { Troupe } from './troupe';
import { SHAPES } from './things';

const json = <T>(p: string): T => JSON.parse(readFileSync(`public/data/${p}`, 'utf8')) as T;
const file = json<StreetFile>('people/street.json'), moves = json<MoveFile>('people/moves.json');
const DT = 1 / 60;
const members = (type: string, n: number) => Array.from({ length: n }, (_, i) => ({ who: 60000 + i, type, wear: null, dress: 0 }));

function stage(free: (x: number, z: number) => boolean = () => true) {
  const troupe = new Troupe({ floorAt: () => 0, free });
  const life = new Life(troupe, moves, null, 1857, 16);
  troupe.join(life);
  return { troupe, life };
}
const me = (x: number, far: number, more: Partial<EdgeInput> = {}): EdgeInput => ({ x, z: 0, far, open: true, riding: false, ...more });

describe('the edge of the map', () => {
  const play = (met = 0) => {
    const { troupe, life } = stage();
    const log: string[] = [];
    const out = { message: (t: string) => void log.push(`message ${t}`), say: (_w: unknown, t: string) => void log.push(`say ${t}`), hold: (on: boolean) => void log.push(`hold ${on}`), wake: () => void log.push('wake'), count: () => void log.push('count') };
    const edge = new Edge(file.edge, troupe, members('crew', 3), out, 1857, met);
    let t = 0;
    const run = (seconds: number, at: (t: number) => EdgeInput, until?: () => boolean) => {
      for (let s = 0; s < seconds && !until?.(); s += DT, t += DT) {
        life.step(DT, 12 + t / 3600, [{ x: 0, z: 0 }]);
        if (troupe.tidy(DT)) edge.lost();
        edge.step(DT, at(s));
      }
    };
    /** A menu is open: people go on, the edge waits. */
    const menu = (seconds: number) => {
      for (let s = 0; s < seconds; s += DT, t += DT) life.step(DT, 12 + t / 3600, [{ x: 0, z: 0 }]);
    };
    return { edge, life, log, run, menu };
  };

  it('warns twice, then bonks, and gives control back within four seconds', () => {
    const { edge, life, log, run } = play();
    run(5, () => me(0, 200));
    expect(log).toEqual([]);
    run(30, (t) => me(t, Math.max(10, 50 - t * 2)), () => edge.mood === 'crew');
    expect(log.map((l) => l.split(' ')[0])).toEqual(['message', 'message']);
    expect(life.people.length).toBe(0);
    let held = 0;
    run(40, () => me(20, 10), () => edge.mood === 'dark');
    expect(edge.mood).toBe('dark');
    expect(log).toContain(`say ${file.edge.pitch[0]}`);
    run(6, () => {
      held += edge.mood === 'dark' ? DT : 0;
      return me(-500, 300);
    }, () => edge.mood === 'after');
    expect(held).toBeLessThan(4);
    expect(held).toBeCloseTo(DARK.over, 1);
    expect(log.slice(-4)).toEqual(['count', 'hold true', 'wake', 'hold false']);
    // They walk off and are gone.
    run(20, () => me(-500, 300));
    expect(life.people.length).toBe(0);
  });
  it('does not bonk anybody once the crew went away behind an open menu', () => {
    const { edge, life, log, run, menu } = play();
    run(5, () => me(0, 200));
    run(30, (t) => me(t, Math.max(10, 50 - t * 2)), () => edge.mood === 'crew');
    run(20, () => me(20, 10), () => edge.mood === 'pitch');
    expect(edge.mood).toBe('pitch');
    menu(40);
    expect(life.people.length).toBe(0);
    run(DT * 3, () => me(20, 10));
    expect(edge.mood).toBe('text');
    expect(log.some((l) => l.startsWith('hold'))).toBe(false);
  });
  it('lets go of whoever turns round', () => {
    const { edge, log, run } = play(3);
    run(5, () => me(0, 200));
    run(30, (t) => me(t, Math.max(10, 50 - t * 2)), () => edge.mood === 'crew');
    run(20, (t) => me(20 - t * 2.4, 10 + t * 5));
    expect(log.some((l) => l.startsWith('hold'))).toBe(false);
    expect(['calm', 'lights', 'text']).toContain(edge.mood);
  });
  it('never comes to somebody beside a building of the campus', () => {
    const { log, run } = play();
    run(60, () => me(0, 5, { open: false }));
    expect(log).toEqual([]);
  });
  it('says something else every time', () => {
    const first = play(0).edge, second = play(1).edge;
    expect(first.flyer).not.toEqual(second.flyer);
    for (const k of ['pitch', 'bonk', 'dark', 'texts'] as const) expect(new Set(file.edge[k]).size).toBe(file.edge[k].length);
  });
});

describe('parking enforcement', () => {
  const cars: Car[] = Array.from({ length: 8 }, (_, i) => ({ id: `car-${i}`, x: 30 + i * 6, y: 0, z: 4, yaw: Math.PI / 2 }));
  const play = () => {
    const { troupe, life } = stage((x, z) => !cars.some((c) => Math.abs(x - c.x) < 2.3 && Math.abs(z - c.z) < 1.05));
    const tickets: string[] = [], said: string[] = [];
    const patrol = new Patrol(file.patrol, troupe, members('officer', 5), { say: (_w, t) => void said.push(t), ticket: (r) => void tickets.push(r) }, 1857);
    let t = 0;
    const run = (seconds: number, at: (t: number) => { x: number; z: number; open?: boolean; bike?: [number, number] }) => {
      for (let s = 0; s < seconds; s += DT, t += DT) {
        const p = at(s);
        life.step(DT, 12 + t / 3600, [p]);
        if (troupe.tidy(DT)) patrol.lost();
        patrol.step(DT, { open: true, bike: null, ...p }, cars);
      }
    };
    return { patrol, life, troupe, run, tickets, said };
  };

  it('goes along a row of cars and leaves tickets, without standing in one', () => {
    const { patrol, life, troupe, run } = play();
    let inside = 0;
    run(240, (t) => {
      for (const a of life.people) if (cars.some((c) => Math.abs(a.x - c.x) < 2.2 && Math.abs(a.z - c.z) < 0.95)) inside++;
      return { x: Math.sin(t) * 3, z: 0 };
    });
    expect(patrol.done.length).toBeGreaterThan(4);
    expect(new Set(patrol.done).size).toBe(patrol.done.length);
    expect(troupe.left.length).toBe(patrol.done.length);
    expect(inside).toBe(0);
  });
  it('tickets whoever stands still for two minutes, once, and nobody who walks on', () => {
    const a = play();
    a.run(110, () => ({ x: 0, z: 0 }));
    expect(a.tickets).toEqual([]);
    a.run(60, () => ({ x: 0, z: 0 }));
    expect(a.tickets).toEqual([file.patrol.reasons[0]]);
    a.run(120, () => ({ x: 0, z: 0 }));
    expect(a.tickets.length).toBe(1);
    const b = play();
    b.run(126, () => ({ x: 0, z: 0 }));
    b.run(60, (t) => ({ x: -t * 1.4, z: 0 }));
    expect(b.tickets).toEqual([]);
  });
  it('tickets a bike on a lawn behind its owner', () => {
    const { run, tickets } = play();
    run(5, () => ({ x: 0, z: 0, bike: [-60, 0] }));
    run(60, (t) => ({ x: Math.max(-57, -t * 2), z: 0, bike: [-60, 0] }));
    expect(tickets.length).toBe(1);
  });
  it('has worse and worse reasons, and never runs out', () => {
    const { patrol } = play();
    expect(patrol.reason(0)).toBe(file.patrol.reasons[0]);
    for (let n = 1; n < 200; n++) expect(patrol.reason(n)).not.toBe(patrol.reason(n - 1));
  });
});

describe('sites in the streets', () => {
  it('leave every door reachable', () => {
    const f = json<CharacterFile>('people/characters.json');
    const old = { ...f, scenes: f.scenes.filter((s) => !s.id.startsWith('works.') && s.id !== 'street.scuffle') };
    const doors = json<Door[]>('nav/doors.json');
    const reach = (c: CharacterFile) => {
      const spots = spotsOf(c), graph = new WalkGraph(cutNear(json('nav/walk.json'), spots));
      keepClear(graph, spots);
      const goals = goalsOf(graph, doors, json<Manifest>('manifest.json'));
      const from = goals[0]!;
      return { goals: goals.length, open: goals.filter((g) => g === from || graph.routes(g)[from]! >= 0).length, shut: graph.edges.filter((e) => e.shut).length };
    };
    const [a, b] = [reach(old), reach(f)];
    console.log('reach before', JSON.stringify(a), 'after', JSON.stringify(b));
    expect(b.open).toBe(a.open);
  });
  it('are made of things that exist', () => {
    for (const k of ['bike', 'sash', 'ticket', 'scooter', 'jackhammer', 'paddle']) {
      expect(SHAPES[k], k).toBeDefined();
      expect(moves.things[k], k).toBeDefined();
      const n = SHAPES[k]!().reduce((s, g) => s + g.getAttribute('position').count / 3, 0);
      console.log('triangles', k, n);
      expect(n).toBeLessThan(1900);
    }
  });
  it('have an edge one can walk to, away from the campus', async () => {
    const { fenceOf, awayFrom } = await import('./street');
    const { exits } = json<{ exits: { side: string; x: number; z: number }[] }>('backdrop/backdrop.json');
    const far = fenceOf(exits);
    // Metres to the fence on one side only: the others are moved out of the way.
    const only = (side: string) => fenceOf(exits.map((e) => (e.side === side ? e : { ...e, x: Math.sign(e.x) * 1e6, z: Math.sign(e.z) * 1e6 })));
    const sides = Object.fromEntries([...new Set(exits.map((e) => e.side))].map((k) => [k, { far: only(k), met: 0 }]));
    const rings = json<Manifest>('manifest.json').buildings.filter((b) => b.campus).flatMap((b) => (b.footprint as unknown as { outer: XZ[] }[]).map((p) => p.outer));
    const graph = new WalkGraph(json('nav/walk.json'));
    let quiet = 0;
    for (const e of graph.edges) {
      const [x, z] = [e.points[0]!, e.points[1]!], d = far(x, z);
      if (d < 2 || d > file.edge.meet) continue;
      if (Math.min(...rings.map((r) => awayFrom(r, x, z))) < 30) quiet++;
      else for (const o of Object.values(sides)) if (Math.abs(o.far(x, z) - d) < 1e-6) o.met++;
    }
    console.log('edge of the map: walkways where they come', JSON.stringify(Object.fromEntries(Object.entries(sides).map(([k, o]) => [k, o.met]))), 'and beside the campus', quiet);
    // On every side of the world one can meet them.
    expect(Object.keys(sides).sort()).toEqual(['east', 'north', 'south', 'west']);
    for (const [k, o] of Object.entries(sides)) expect(o.met, k).toBeGreaterThan(0);
    expect(far(-22, 56)).toBeGreaterThan(file.edge.lights + 60);
    expect(far(277, -469)).toBeGreaterThan(0);
  });
});
