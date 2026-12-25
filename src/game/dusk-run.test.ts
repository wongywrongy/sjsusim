/** Dusk Run on the real campus data and the real bike: is the field fair, does a good line pay, does everybody get home? */
import { describe, expect, it } from 'vitest';
import { PLAYER } from '../player/state';
import { RIDE } from '../ride/tuning';
import { RIDER, hop } from './field';
import { type Run, TUNE, createRun, stepRun } from './rules';
import { furnitureId } from './static';
import { loadCampus } from './testing/load';
import { LampWays, planLine } from './testing/planner';
import { ME, play } from './testing/riders';

const { world, field } = loadCampus();
const ways = new LampWays(field, hop(PLAYER.walkSpeed));
const plan = planLine(field);
const DT = 1 / 60;

describe('the field', () => {
  it('has free ground beside every lamp, close enough to light it; only its own post may stand on the lamp', () => {
    for (const l of field.lamps) {
      const on = field.collision.solidAt(l.x, l.z);
      expect(on === null || on === furnitureId(l.id), `lamp ${l.id} stands in ${on}`).toBe(true);
      expect(field.collision.isFree(l.pass[0], l.pass[1], RIDER), `no room beside lamp ${l.id}`).toBe(true);
      expect(Math.hypot(l.pass[0] - l.x, l.pass[1] - l.z)).toBeLessThan(TUNE.reach);
    }
  });

  it('strands nobody: the light gets from the home lamp to every other in hops a walker can make', () => {
    const { dist } = ways.from(field.home);
    expect(field.lamps.filter((_, i) => dist[i] === Infinity).map((l) => l.id)).toEqual([]);
  });

  it('has its quarters, each with lamps to spare', () => {
    expect(field.quarters.length).toBeGreaterThanOrEqual(6);
    for (const q of field.quarters) expect(q.lamps.length, q.name).toBeGreaterThan(q.need);
  });
});

describe('riding it', () => {
  // Times are measured against the way there is to ride, so they hold when the map changes the way.
  const fastest = plan.length / RIDE.sprint.to;
  const steady = plan.length / RIDE.cruise.to;

  it('takes minutes, not seconds and not half an hour', () => {
    expect(plan.missing).toBe(0);
    expect(steady).toBeGreaterThan(150);
    expect(steady).toBeLessThan(300);
  });

  it('pays for a good line: unbroken, near cruising speed, clearly ahead of going lamp by lamp', () => {
    const good = play('good', 1, field, world, ways, 600, plan).run;
    const lazy = play('lazy', 1, field, world, ways, 900).run;
    expect(good.lines, 'the light went out on the good line').toBe(1);
    expect(good.done).toBeGreaterThan(fastest);
    expect(good.done).toBeLessThan(steady * 1.35);
    expect(lazy.done).toBeGreaterThan(good.done * 1.2);
  });

  it('can be done the first time, and on foot', () => {
    for (const seed of [1, 2, 3, 4]) expect(play('newcomer', seed, field, world, ways, 900).run.done, `newcomer ${seed}`).toBeGreaterThan(steady);
    expect(play('walker', 1, field, world, ways, 900).run.done).toBeGreaterThan(steady);
  });

  it('gets nowhere at random', () => {
    expect(play('wander', 1, field, world, ways, 300).run.joined).toBeLessThan(3);
  });
});

describe('the rules', () => {
  it('are the same every time, and a run survives JSON halfway', () => {
    const at = play('good', 1, field, world, ways, 60, plan);
    expect(play('good', 1, field, world, ways, 60, plan).run).toEqual(at.run);
    const copy = JSON.parse(JSON.stringify(at.run)) as Run;
    const bodies = { [ME]: { x: at.state.x + 1, z: at.state.z, speed: 3 } };
    for (const r of [at.run, copy]) for (let i = 0; i < 300; i++) stepRun(r, bodies, field, DT);
    expect(copy).toEqual(at.run);
  });

  it('wait for the first move, let the light die in the dark and give it back at a burning lamp', () => {
    const [x, z] = field.lamps[field.home]!.pass;
    const run = createRun(field, 'ana', { x, z, speed: 0 });
    const seen: string[] = [];
    const stand = (px: number, pz: number, seconds: number) => {
      for (let i = 0; i < seconds * 60; i++) for (const e of stepRun(run, { ana: { x: px, z: pz, speed: 0 } }, field, DT)) seen.push(e.type);
    };
    stand(x, z, 30);
    expect(run.time).toBe(0);
    stand(-800, 0, 1); // put somewhere else: the light stays behind
    expect(seen).toEqual(['out']);
    stand(x, z, 1);
    expect(seen).toEqual(['out', 'relight']);
    expect(run.lines).toBe(2);
    expect(run.carriers.ana!.light).toBeGreaterThan(0.7);
  });

  it('know more than one carrier: two lights join the same campus', () => {
    const at = field.lamps[field.home]!.pass;
    const run = createRun(field, 'ana', { x: at[0], z: at[1], speed: 0 });
    run.carriers.ben = { ...run.carriers.ana!, line: run.lines++ };
    const far = field.lamps.findIndex((l) => Math.hypot(l.x - at[0], l.z - at[1]) < 40 && l !== field.lamps[field.home]);
    const [bx, bz] = field.lamps[far]!.pass;
    for (let i = 1; i <= 240; i++) {
      const k = i / 240;
      stepRun(run, { ana: { x: at[0], z: at[1], speed: 0 }, ben: { x: at[0] + (bx - at[0]) * k, z: at[1] + (bz - at[1]) * k, speed: 6 } }, field, DT);
    }
    expect(run.lamps[field.lamps[far]!.id]!.by).toBe('ben');
    expect(run.carriers.ana!.light).toBe(1);
  });
});
