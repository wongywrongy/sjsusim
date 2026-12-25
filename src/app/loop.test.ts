/**
 * The order of a frame, on the real controller and the real runner: the player steps first, then every system's
 * step() in list order, at 60 Hz, and update() comes after all of them.
 */
import { describe, expect, it } from 'vitest';
import type { GameContext, GameSystem } from '../../shared/types';
import { PlayerController } from '../player/controller';
import type { PlayerInput } from '../player/input';
import { FIXED_DT, type PlayerCommand, emptyCommand } from '../player/state';
import { SystemRunner, connectSteps, runFrame, startSystems } from './loop';
import { buildWorld } from './world';

/** Stands in for the keyboard: always "walk forward", looking the way it was told. */
function forwardKeyHeld() {
  return {
    yaw: 0,
    pitch: 0,
    polls: 0,
    poll(): PlayerCommand {
      this.polls++;
      return { ...emptyCommand(this.yaw, this.pitch), moveZ: 1 };
    },
    setView(yaw: number, pitch: number) {
      this.yaw = yaw;
      this.pitch = pitch;
    },
  };
}

function setup(make: (log: string[], controller: PlayerController) => GameSystem[]) {
  const input = forwardKeyHeld();
  const controller = new PlayerController(buildWorld(null, null), input as unknown as PlayerInput);
  controller.teleport(0, 0);
  const log: string[] = [];
  const reports: string[] = [];
  const ctx = { marker: 'ctx' } as unknown as GameContext;
  const runner = new SystemRunner(make(log, controller), ctx, (message) => reports.push(message));
  connectSteps(controller, runner, () => log.push(`shell sees player tick ${controller.state.tick}`));
  const frame = (dt: number) => runFrame(dt, controller, runner, () => log.push(`place camera, alpha ${controller.alpha.toFixed(2)}`));
  return { input, controller, log, reports, runner, frame, ctx };
}

const talker = (id: string, log: string[], controller: PlayerController): GameSystem => ({
  id,
  init() {},
  step: (dt) => void log.push(`${id}.step player tick ${controller.state.tick}${dt === FIXED_DT ? '' : ` dt ${dt}`}`),
  update: () => void log.push(`${id}.update`),
});

describe('one frame', () => {
  it('steps the player first, then every system in list order, and updates after the last step', () => {
    const t = setup((log, c) => [talker('a', log, c), talker('b', log, c)]);
    t.frame(2.25 * FIXED_DT);
    expect(t.log).toEqual([
      'shell sees player tick 1',
      'a.step player tick 1',
      'b.step player tick 1',
      'shell sees player tick 2',
      'a.step player tick 2',
      'b.step player tick 2',
      'place camera, alpha 0.25',
      'a.update',
      'b.update',
    ]);
    expect(t.input.polls).toBe(2); // once when the controller was made, once for this frame: not once per step
    expect(t.controller.state.z).toBeLessThan(0); // "forward" at yaw 0 is north: the player really moved
  });

  it('runs no step in a frame shorter than a step, and still draws', () => {
    const t = setup((log, c) => [talker('a', log, c)]);
    t.frame(0.4 * FIXED_DT);
    expect(t.log).toEqual(['place camera, alpha 0.40', 'a.update']);
    t.frame(0.4 * FIXED_DT);
    expect(t.log.slice(2)).toEqual(['place camera, alpha 0.80', 'a.update']);
    t.frame(0.4 * FIXED_DT); // 1.2 steps of time have passed: one step, a fifth left over
    expect(t.log.slice(4)).toEqual(['shell sees player tick 1', 'a.step player tick 1', 'place camera, alpha 0.20', 'a.update']);
  });

  it('hands step() the fixed step, update() the frame time, and both the context', () => {
    const seen: unknown[] = [];
    const t = setup(() => [{ id: 'a', init() {}, step: (dt, ctx) => void seen.push(['step', dt, ctx]), update: (dt, ctx) => void seen.push(['update', dt, ctx]) }]);
    t.frame(0.03);
    expect(seen).toEqual([
      ['step', FIXED_DT, t.ctx],
      ['update', 0.03, t.ctx],
    ]);
  });

  it('skips systems that have no step() or no update()', () => {
    const t = setup((log) => [
      { id: 'draws', init() {}, update: () => void log.push('draws.update') },
      { id: 'thinks', init() {}, step: () => void log.push('thinks.step') },
    ]);
    t.frame(1.5 * FIXED_DT);
    expect(t.log.filter((l) => !l.startsWith('shell') && !l.startsWith('place'))).toEqual(['thinks.step', 'draws.update']);
  });

  it('switches off a system that throws in step() and goes on with the others', () => {
    const t = setup((log, c) => [
      talker('a', log, c),
      {
        id: 'broken',
        init() {},
        step() {
          throw new Error('on purpose');
        },
        update: () => void log.push('broken.update'),
      },
      talker('c', log, c),
    ]);
    t.frame(3.5 * FIXED_DT);
    const calls = t.log.filter((l) => !l.startsWith('shell') && !l.startsWith('place'));
    expect(calls).toEqual(['a.step player tick 1', 'c.step player tick 1', 'a.step player tick 2', 'c.step player tick 2', 'a.step player tick 3', 'c.step player tick 3', 'a.update', 'c.update']);
    expect(t.reports).toEqual(['[app] system "broken" threw in step and was switched off:']);
    expect(t.runner.stopped).toEqual(['broken']);
    expect(t.controller.state.tick).toBe(3); // the player was not held up
  });

  it('switches off a system that throws in update(), step() included', () => {
    let steps = 0;
    const t = setup((log, c) => [
      {
        id: 'broken',
        init() {},
        step: () => void steps++,
        update() {
          throw new Error('on purpose');
        },
      },
      talker('b', log, c),
    ]);
    t.frame(1.5 * FIXED_DT);
    t.frame(1.25 * FIXED_DT);
    expect(steps).toBe(1);
    expect(t.reports).toEqual(['[app] system "broken" threw in update and was switched off:']);
    expect(t.log.filter((l) => l.startsWith('b.'))).toEqual(['b.step player tick 1', 'b.update', 'b.step player tick 2', 'b.update']);
  });

  it('keeps the systems in step when update() is replaced on the controller and called straight (the QA recorder does both)', () => {
    let steps = 0;
    const t = setup(() => [{ id: 'counter', init() {}, step: () => void steps++ }]);
    const c = t.controller;
    let wrapped = 0;
    c.update = (dt: number) => {
      wrapped++;
      (Object.getPrototypeOf(c) as PlayerController).update.call(c, dt);
    };
    t.frame(2.25 * FIXED_DT);
    expect(wrapped).toBe(1);
    expect([c.state.tick, steps]).toEqual([2, 2]);
    for (let i = 0; i < 100; i++) c.update(1 / 60); // no frame, no clock: a hundred steps in a row
    expect([c.state.tick, steps]).toEqual([102, 102]);
    delete (c as { update?: unknown }).update;
    t.frame(1.0 * FIXED_DT);
    expect([c.state.tick, steps]).toEqual([103, 103]);
  });

  it('never runs more than eight steps for one frame, however long the frame took', () => {
    let steps = 0;
    const t = setup(() => [{ id: 'counter', init() {}, step: () => void steps++ }]);
    t.frame(1.0);
    expect([t.controller.state.tick, steps]).toEqual([8, 8]);
    expect(t.controller.alpha).toBeLessThan(1e-9); // the rest of that second is dropped, not caught up later
    t.frame(0.5 * FIXED_DT);
    expect(steps).toBe(8);
  });

  it('a teleport from inside a step ends that frame on the new spot', () => {
    const t = setup((_log, c) => [
      {
        id: 'door',
        init() {},
        step() {
          if (c.state.tick === 2) c.teleport(40, -30);
        },
      },
    ]);
    t.frame(5.5 * FIXED_DT);
    expect(t.controller.state.tick).toBe(2);
    expect([t.controller.state.x, t.controller.state.z]).toEqual([40, -30]);
    expect(t.controller.alpha).toBe(0);
    t.frame(1.0 * FIXED_DT); // and the clock carries on from there
    expect(t.controller.state.tick).toBe(3);
  });
});

describe('starting the systems', () => {
  const ctx = {} as GameContext;
  /** A system whose init() ends when the test says so. */
  function gated(id: string, log: string[]) {
    let open!: () => void;
    let fail!: (e: unknown) => void;
    const gate = new Promise<void>((ok, no) => {
      open = ok;
      fail = no;
    });
    const sys: GameSystem = {
      id,
      async init() {
        log.push(`${id} begins`);
        await gate;
        log.push(`${id} is up`);
      },
    };
    return { sys, open, fail };
  }
  const turn = () => new Promise<void>((ok) => setTimeout(ok, 0));

  it('starts one after the other in list order, each finding the ones before it finished', async () => {
    const log: string[] = [];
    const a = gated('a', log);
    const b = gated('b', log);
    const c = gated('c', log);
    const done = startSystems([a.sys, b.sys, c.sys], ctx);
    await turn();
    expect(log).toEqual(['a begins']);
    a.open();
    await turn();
    expect(log).toEqual(['a begins', 'a is up', 'b begins']);
    b.open();
    c.open();
    const started = await done;
    expect(log).toEqual(['a begins', 'a is up', 'b begins', 'b is up', 'c begins', 'c is up']);
    expect(started.running.map((s) => s.id)).toEqual(['a', 'b', 'c']);
    expect(Object.keys(started.ms)).toEqual(['a', 'b', 'c']);
  });

  it('lets a system start alongside the one before it only when asked, and keeps list order for the frame', async () => {
    const log: string[] = [];
    const first = gated('first', log);
    const ground = gated('ground', log);
    const buildings = gated('buildings', log);
    const after = gated('after', log);
    const asked: string[] = [];
    const done = startSystems([first.sys, ground.sys, buildings.sys, after.sys], ctx, {
      together: (sys, before) => {
        asked.push(`${sys.id} with ${before.id}`);
        return sys.id === 'buildings';
      },
    });
    await turn();
    expect(log).toEqual(['first begins']); // the first one is always alone
    first.open();
    await turn();
    expect(log.slice(1)).toEqual(['first is up', 'ground begins', 'buildings begins']);
    buildings.open(); // the later one finishes first
    await turn();
    expect(log.slice(4)).toEqual(['buildings is up']); // "after" waits for BOTH, not just for its neighbour
    ground.open();
    await turn();
    expect(log.slice(5)).toEqual(['ground is up', 'after begins']);
    after.open();
    const started = await done;
    expect(started.running.map((s) => s.id)).toEqual(['first', 'ground', 'buildings', 'after']);
    expect(Object.keys(started.ms)).toEqual(['first', 'ground', 'buildings', 'after']);
    expect(asked).toEqual(['ground with first', 'buildings with ground', 'after with buildings']);
  });

  it('reports a system that fails to start, leaves it out, and goes on, alone or alongside', async () => {
    for (const together of [false, true]) {
      const log: string[] = [];
      const said: string[] = [];
      const a = gated('a', log);
      const b = gated('b', log);
      const c = gated('c', log);
      const done = startSystems([a.sys, b.sys, c.sys], ctx, { together: () => together, report: (message, e) => said.push(`${message} ${(e as Error).message}`) });
      a.fail(new Error('no data'));
      b.open();
      c.open();
      const started = await done;
      expect(started.running.map((s) => s.id)).toEqual(['b', 'c']);
      expect(started.ms.a).toBe('failed: no data');
      expect(typeof started.ms.b).toBe('number');
      expect(said).toEqual(['[app] system "a" failed to start: no data']);
    }
  });

  it('tells how long each one took and how far along it is', async () => {
    let t = 0;
    const slow: GameSystem = {
      id: 'slow',
      async init() {
        t += 120.4;
      },
    };
    const quick: GameSystem = {
      id: 'quick',
      init() {
        t += 3;
      },
    };
    const seen: string[] = [];
    const started = await startSystems([slow, quick], ctx, { now: () => t, progress: (i, of) => seen.push(`${i}/${of}`) });
    expect(started.ms).toEqual({ slow: 120, quick: 3 });
    expect(seen).toEqual(['0/2', '1/2']);
  });

  it('starts nothing twice and resolves for an empty list', async () => {
    expect(await startSystems([], ctx)).toEqual({ running: [], ms: {} });
    let n = 0;
    const once: GameSystem = { id: 'once', init: () => void n++ };
    await startSystems([once], ctx, { together: () => true });
    expect(n).toBe(1);
  });
});

describe('systems that start after the player can walk', () => {
  it('join the frame when they are up, at their own place in the list', async () => {
    const log: string[] = [];
    const sys = (id: string): GameSystem => ({ id, init() {}, step: () => void log.push(`${id}.step`), update: () => void log.push(`${id}.update`) });
    const list = [sys('ride'), sys('ground'), sys('trees'), sys('sound')];
    const up = new Set<GameSystem>();
    const runner = new SystemRunner(list, {} as GameContext, undefined, up);
    await startSystems([list[0]!, list[1]!], {} as GameContext, { onUp: (s) => void up.add(s) });
    runner.step(1 / 60);
    runner.update(1 / 60);
    expect(log).toEqual(['ride.step', 'ground.step', 'ride.update', 'ground.update']);
    log.length = 0;
    await startSystems([list[3]!, list[2]!], {} as GameContext, { onUp: (s) => void up.add(s) }); // whichever order they come up in
    runner.step(1 / 60);
    expect(log).toEqual(['ride.step', 'ground.step', 'trees.step', 'sound.step']);
  });

  it('never run one that failed to start', async () => {
    const log: string[] = [];
    const bad: GameSystem = { id: 'bad', init: () => Promise.reject(new Error('no')), update: () => void log.push('bad') };
    const up = new Set<GameSystem>();
    await startSystems([bad], {} as GameContext, { onUp: (s) => void up.add(s), report: () => {} });
    new SystemRunner([bad], {} as GameContext, undefined, up).update(0.016);
    expect(log).toEqual([]);
  });
});
