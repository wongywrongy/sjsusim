/** Dusk Run on the real campus data: is the field fair, does a good line pay, can a first-timer get home? */
import { describe, expect, it } from 'vitest';
import { FIXED_DT } from '../../../src/player/state';
import { loadCampus } from '../tools/load';
import { type BotId, createBot } from './bots';
import { nearestNode, polylineLength, route, segmentClear } from './graph';
import { type Run, type RunEvent, TUNE, createRun, stepRun } from './rules';

const { world, field } = loadCampus();

function play(id: BotId, seed: number, limit: number, from?: Run): { run: Run; events: RunEvent[] } {
  const run = from ?? createRun(field, world.groundAt);
  const bot = createBot(id, field, world, seed);
  const events: RunEvent[] = [];
  for (let i = 0; i < limit * 60 && run.done < 0; i++) events.push(...stepRun(run, bot.command(run, FIXED_DT), world, field, FIXED_DT));
  return { run, events };
}

describe('the field', () => {
  it('stands every lamp on open ground, beside a path that leads to the start', () => {
    const start = nearestNode(field.graph, field.start.x, field.start.z);
    for (const l of field.lamps) {
      expect(world.collision.solidAt(l.x, l.z), `lamp at ${l.x}, ${l.z} is inside a building`).toBeNull();
      expect(route(field.graph, start, nearestNode(field.graph, l.x, l.z)), `no way to the lamp at ${l.x}, ${l.z}`).not.toBeNull();
    }
    expect(field.lamps.filter((l) => l.osm).length).toBeGreaterThan(5);
  });

  it('strands nobody: from any burning lamp a slow rider can carry the light to every other lamp, hop by hop', () => {
    const { lamps, graph } = field;
    const carry = TUNE.relight * TUNE.life * TUNE.cruise * 0.85 + TUNE.reach;
    const near = (l: { x: number; z: number }) => nearestNode(graph, l.x, l.z);
    const hop = (a: number, b: number): boolean => {
      const [p, q] = [lamps[a]!, lamps[b]!];
      if (Math.hypot(p.x - q.x, p.z - q.z) > carry) return false;
      if (segmentClear(world.collision, [p.x, p.z], [q.x, q.z], TUNE.radius)) return true;
      const way = route(graph, near(p), near(q))!.map((n): [number, number] => [graph.x[n]!, graph.z[n]!]);
      return polylineLength([[p.x, p.z], ...way, [q.x, q.z]]) < carry;
    };
    const reached = new Set([0]);
    for (const a of reached) for (let b = 0; b < lamps.length; b++) if (!reached.has(b) && hop(a, b)) reached.add(b);
    expect(lamps.filter((_, i) => !reached.has(i)).map((l) => `${l.x}, ${l.z}`)).toEqual([]);
  });

  it('gives every quarter more lamps than it needs, so there is a choice', () => {
    for (const q of field.quarters) expect(field.blocks[q]!.lamps.length, field.blocks[q]!.name).toBeGreaterThan(field.blocks[q]!.need);
  });
});

describe('tuning', () => {
  it('a good line wins clearly, a lazy one still gets home', () => {
    const good = play('good', 1, 600).run;
    const lazy = play('lazy', 1, 900).run;
    const asleep = field.quarters.filter((q) => good.wokeAt[q]! < 0).map((q) => `${field.blocks[q]!.name} ${good.count[q]} of ${field.blocks[q]!.need}`);
    expect(asleep, 'quarters the good line leaves asleep: add their lamps to core/line.ts').toEqual([]);
    expect(good.done).toBeGreaterThan(150);
    expect(good.done).toBeLessThan(270);
    expect(good.line).toBe(0);
    expect(lazy.done).toBeGreaterThan(good.done * 1.6);
  });

  it('first-timers finish, slower and in more than one line', () => {
    for (const seed of [1, 2, 3, 4]) {
      const { run } = play('newcomer', seed, 720);
      expect(run.done, `newcomer ${seed}`).toBeGreaterThan(200);
      expect(run.order.length).toBeGreaterThan(80);
    }
  });

  it('riding at random gets nowhere', () => {
    expect(play('wander', 1, 300).run.joined).toBeLessThan(3);
  });
});

describe('the rules', () => {
  it('are the same every time, and a ride survives JSON halfway', () => {
    const whole = play('good', 1, 60).run;
    expect(play('good', 1, 60).run).toEqual(whole);
    // The state is all there is: a copy that went through JSON rides on exactly like the original.
    const a = play('newcomer', 7, 40).run;
    const b = JSON.parse(JSON.stringify(a)) as Run;
    expect(play('good', 1, 20, b).run).toEqual(play('good', 1, 20, a).run);
  });

  it('let the light die in the dark, and give it back at any burning lamp', () => {
    const r = createRun(field, world.groundAt);
    const idle = { moveX: 0, moveZ: 0, moveY: 0, run: false, jump: false, yaw: field.start.yaw, pitch: 0 };
    const first = field.lamps.reduce((a, l) => (Math.hypot(l.x - r.x, l.z - r.z) < Math.hypot(a.x - r.x, a.z - r.z) ? l : a));
    const seen: string[] = [];
    const run = (seconds: number, moveZ = 0) => {
      for (let i = 0; i < seconds * 60; i++) for (const e of stepRun(r, { ...idle, moveZ }, world, field, FIXED_DT)) seen.push(e.type);
    };
    // Nothing runs down before the first push.
    run(30);
    expect(r.light).toBe(1);
    expect(r.time).toBe(0);
    run(0.1, 1);
    r.x = first.x + 1;
    r.z = first.z;
    r.speed = 0;
    run(0.1);
    expect(seen).toContain('lamp');
    const [x, z] = [r.x, r.z];
    // Off to a dark corner until it is out.
    r.x = field.start.x - 30;
    r.z = field.start.z + 18;
    run(TUNE.life + 1);
    expect(r.light).toBe(0);
    expect(seen).toContain('out');
    r.x = x;
    r.z = z;
    run(0.1);
    expect(seen).toContain('relight');
    expect(r.line).toBe(1);
    expect(r.light).toBeGreaterThan(0.7);
  });
});
