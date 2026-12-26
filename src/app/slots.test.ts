/**
 * The slots of the system list: the real system when it starts, its stand-in when it does not, and never both.
 * Fake systems stand in for the tracks; the slot code is the code the game runs.
 */
import { describe, expect, it } from 'vitest';
import type { GameContext, GameSystem } from '../../shared/types';
import { composeSystems } from './compose';
import { SystemRunner, startSystems } from './loop';
import { createSlot, createSpareSlot, isDefaultSlot, isSlot } from './slots';
import { standIns, systems } from './systems';

const ctx = {} as GameContext;

/** A system that writes what happens to it into `log`. */
function fake(id: string, log: string[], fail: '' | 'init' = ''): GameSystem {
  return {
    id,
    init: async () => {
      log.push(`${id}.init`);
      if (fail === 'init') throw new Error(`${id} broke`);
    },
    step: () => void log.push(`${id}.step`),
    update: () => void log.push(`${id}.update`),
    dispose: () => void log.push(`${id}.dispose`),
  };
}

function lightSlot(log: string[], load: () => Promise<GameSystem>, errors: string[] = []) {
  return createSlot({ id: 'light-placeholder', name: 'light', load, standIn: () => [fake('stand-in', log)], report: (m, e) => errors.push(`${m} ${(e as Error).message}`) });
}

describe('a slot', () => {
  it('runs the real system and passes step, update and dispose through to it', async () => {
    const log: string[] = [];
    const slot = lightSlot(log, async () => fake('light', log));
    expect(slot.id).toBe('light-placeholder');
    expect(isSlot(slot) && isDefaultSlot(slot)).toBe(true);
    await slot.init(ctx);
    expect(slot.ran).toBe('light');
    expect(slot.real).toBe(true);
    slot.step!(1 / 60, ctx);
    slot.update!(0.016, ctx);
    slot.dispose!();
    expect(log).toEqual(['light.init', 'light.step', 'light.update', 'light.dispose']);
    expect(slot.real).toBe(false); // nothing runs here any more
  });

  it('does not import anything until it is told to, and then only once', async () => {
    let loads = 0;
    const log: string[] = [];
    const slot = lightSlot(log, async () => (loads++, fake('light', log)));
    await Promise.resolve();
    expect(loads).toBe(0);
    slot.prepare();
    slot.prepare();
    await new Promise((r) => setTimeout(r, 0));
    expect(loads).toBe(1);
    expect(log).toEqual([]); // loaded, not started
    await slot.init(ctx);
    expect(loads).toBe(1);
    expect(log).toEqual(['light.init']);
  });

  it('falls back to the stand-in when the import fails, and says so', async () => {
    const log: string[] = [];
    const errors: string[] = [];
    const slot = lightSlot(log, () => Promise.reject(new Error('Failed to fetch dynamically imported module')), errors);
    slot.prepare(); // the failed download must not become an unhandled rejection before init looks at it
    await new Promise((r) => setTimeout(r, 0));
    await slot.init(ctx);
    slot.update!(0.016, ctx);
    expect(log).toEqual(['stand-in.init', 'stand-in.update']);
    expect(errors).toEqual(['[app] "light" could not start, so its stand-in runs instead: Failed to fetch dynamically imported module']);
    expect(slot.ran).toBe('stand-in (light failed: Failed to fetch dynamically imported module)');
    expect(slot.real).toBe(false);
  });

  it('falls back when the real system throws in init: it is disposed first, then the stand-in starts in its place', async () => {
    const log: string[] = [];
    const errors: string[] = [];
    const slot = lightSlot(log, async () => fake('light', log, 'init'), errors);
    await slot.init(ctx);
    slot.step!(1 / 60, ctx);
    slot.update!(0.016, ctx);
    expect(log).toEqual(['light.init', 'light.dispose', 'stand-in.init', 'stand-in.step', 'stand-in.update']);
    expect(errors).toHaveLength(1);
    expect(slot.ran).toBe('stand-in (light failed: light broke)');
  });

  it('falls back when what was loaded is not a system, or the loader itself throws', async () => {
    for (const load of [async () => ({ id: 'not-one' }) as unknown as GameSystem, () => { throw new Error('no loader'); }]) {
      const log: string[] = [];
      const errors: string[] = [];
      const slot = lightSlot(log, load as () => Promise<GameSystem>, errors);
      slot.prepare();
      await slot.init(ctx);
      expect(log).toEqual(['stand-in.init']);
      expect(errors).toHaveLength(1);
    }
  });

  it('still falls back when the failed system cannot even clean up', async () => {
    const log: string[] = [];
    const errors: string[] = [];
    const broken: GameSystem = { id: 'light', init: () => { throw new Error('no WebGL float textures'); }, dispose: () => { throw new Error('nothing to dispose'); } };
    const slot = lightSlot(log, async () => broken, errors);
    await slot.init(ctx);
    expect(log).toEqual(['stand-in.init']);
    expect(errors).toEqual(['[app] "light" failed and could not clean up after itself: nothing to dispose', '[app] "light" could not start, so its stand-in runs instead: no WebGL float textures']);
  });

  it('left out, runs the stand-in without loading the real code at all', async () => {
    let loads = 0;
    const log: string[] = [];
    const errors: string[] = [];
    const slot = lightSlot(log, async () => (loads++, fake('light', log)), errors);
    slot.leaveOut('?without=light');
    slot.prepare();
    await slot.init(ctx);
    expect(loads).toBe(0);
    expect(log).toEqual(['stand-in.init']);
    expect(errors).toEqual([]); // asked for, so not an error
    expect(slot.ran).toBe('stand-in (?without=light)');
  });

  it('left out after its code was already on the way, still runs the stand-in', async () => {
    const log: string[] = [];
    const slot = lightSlot(log, async () => fake('light', log));
    slot.prepare();
    slot.leaveOut('no data in public/data');
    await slot.init(ctx);
    expect(log).toEqual(['stand-in.init']);
  });

  it('without a stand-in, a failure is the shell\'s to report and nothing runs; left out, it is simply not there', async () => {
    const log: string[] = [];
    const errors: string[] = [];
    const trees = createSlot({ id: 'trees', name: 'trees', load: async () => fake('trees', log, 'init'), report: (m) => errors.push(m) });
    await expect(trees.init(ctx)).rejects.toThrow('trees broke');
    trees.update!(0.016, ctx);
    expect(log).toEqual(['trees.init', 'trees.dispose']);
    expect(errors).toEqual([]); // not reported twice: the shell does it
    expect(trees.ran).toBe('nothing (trees failed: trees broke)');

    const out = createSlot({ id: 'trees', name: 'trees', load: async () => fake('trees', log) });
    out.leaveOut('?without=trees');
    await out.init(ctx);
    expect(out.ran).toBe('nothing (?without=trees)');
  });

  it('runs every part of a stand-in that has several, in order', async () => {
    const log: string[] = [];
    const slot = createSlot({ id: 'buildings-placeholder', name: 'stream', load: () => Promise.reject(new Error('offline')), standIn: () => [fake('boxes', log), fake('signs', log)], report: () => {} });
    await slot.init(ctx);
    slot.update!(0.016, ctx);
    slot.dispose!();
    expect(log).toEqual(['boxes.init', 'signs.init', 'boxes.update', 'signs.update', 'boxes.dispose', 'signs.dispose']);
  });

  it('is switched off like any system when what runs in it throws later', async () => {
    const log: string[] = [];
    const errors: string[] = [];
    const real: GameSystem = { id: 'light', init: () => {}, update: () => { throw new Error('lost the context'); } };
    const slot = lightSlot(log, async () => real);
    await slot.init(ctx);
    const runner = new SystemRunner([slot, fake('other', log)], ctx, (m) => errors.push(m));
    runner.update(0.016);
    runner.update(0.016);
    expect(errors).toEqual(['[app] system "light-placeholder" threw in update and was switched off:']);
    expect(log).toEqual(['other.update', 'other.update']);
  });
});

describe('the models slot', () => {
  const build = (log: string[], streamLoads: boolean) => {
    const stream = createSlot({ id: 'buildings-placeholder', name: 'stream', load: async () => fake('stream', log, streamLoads ? '' : 'init'), standIn: () => [fake('boxes', log)], report: () => {} });
    const models = createSpareSlot('models', () => (stream.real ? 'stream draws the models' : null), () => fake('models', log));
    return { stream, models };
  };

  it('stays empty when streaming runs, because streaming draws the models', async () => {
    const log: string[] = [];
    const { stream, models } = build(log, true);
    await stream.init(ctx);
    await models.init(ctx);
    models.update!(0.016, ctx);
    expect(log).toEqual(['stream.init']);
    expect(models.ran).toBe('nothing (stream draws the models)');
  });

  it('comes back when streaming failed, was left out, or was never in the list', async () => {
    let log: string[] = [];
    let s = build(log, false);
    await s.stream.init(ctx);
    await s.models.init(ctx);
    s.models.update!(0.016, ctx);
    expect(log).toEqual(['stream.init', 'stream.dispose', 'boxes.init', 'models.init', 'models.update']);
    expect(s.models.ran).toBe('models');

    log = [];
    s = build(log, true);
    s.stream.leaveOut('?without=stream');
    await s.stream.init(ctx);
    await s.models.init(ctx);
    expect(log).toEqual(['boxes.init', 'models.init']);

    log = [];
    s = build(log, true); // a lab put its own buildings in the slot: this stream never starts
    await s.models.init(ctx);
    expect(log).toEqual(['models.init']);
  });
});

describe('slots in a page\'s list', () => {
  const defaults = (log: string[]) => {
    const light = createSlot({ id: 'light-placeholder', name: 'light', load: async () => fake('light', log), standIn: () => [fake('light-stand-in', log)] });
    const stream = createSlot({ id: 'buildings-placeholder', name: 'stream', load: async () => fake('stream', log), standIn: () => [fake('boxes', log)] });
    const models = createSpareSlot('models', () => (stream.real ? 'stream draws the models' : null), () => fake('models', log));
    const trees = createSlot({ id: 'trees', name: 'trees', load: async () => fake('trees', log) });
    return [light, stream, models, trees];
  };

  it('are not loaded by composing the list', async () => {
    const log: string[] = [];
    const r = await composeSystems(defaults(log));
    expect(r.list.map((s) => s.id)).toEqual(['light-placeholder', 'buildings-placeholder', 'models', 'trees']);
    expect(r.warnings).toEqual([]);
    expect(log).toEqual([]);
  });

  it('are replaced by the ids lab pages have always used, and `models: null` is silent', async () => {
    const log: string[] = [];
    const r = await composeSystems(defaults(log), { replace: { 'light-placeholder': fake('lab-light', log), 'buildings-placeholder': fake('lab-stream', log), models: null } });
    expect(r.list.map((s) => s.id)).toEqual(['lab-light', 'lab-stream', 'trees']);
    expect(r.warnings).toEqual([]);
    expect(r.errors).toEqual([]);
  });

  it('step aside for a page\'s own system with the same id, wherever the page put it', async () => {
    const log: string[] = [];
    // labs/trees and labs/campus add their own trees; labs/ride puts its own systems in front of the default list.
    const added = await composeSystems(defaults(log), { add: [() => Promise.resolve({ default: fake('trees', log) })] });
    expect(added.list.map((s) => s.id)).toEqual(['light-placeholder', 'buildings-placeholder', 'models', 'trees']);
    expect(isDefaultSlot(added.list[3]!)).toBe(false);
    expect(added.warnings).toEqual([]);

    const mine = fake('trees', log);
    const first = await composeSystems([], { systems: [mine, ...defaults(log)] });
    expect(first.list.map((s) => s.id)).toEqual(['trees', 'light-placeholder', 'buildings-placeholder', 'models']);
    expect(first.list[0]).toBe(mine);
    expect(first.warnings).toEqual([]);
  });

  it('still warns when a page brings the same id twice itself', async () => {
    const log: string[] = [];
    const r = await composeSystems(defaults(log), { add: [fake('debug', log), fake('debug', log)] });
    expect(r.warnings).toEqual(['two systems share the id "debug"']);
    expect(r.list.filter((s) => s.id === 'debug')).toHaveLength(2);
  });
});

describe('the default list', () => {
  const list = systems as GameSystem[];

  it('is the real game: the ride, light, ground, buildings, models, trees, backdrop, sound, interiors, under the ids labs replace', () => {
    expect(list.map((s) => s.id)).toEqual(['ride', 'people', 'game', 'light-placeholder', 'photo', 'terrain-placeholder', 'buildings-placeholder', 'models', 'surfaces', 'streets', 'trees', 'plants', 'backdrop', 'audio', 'interiors', 'garage']);
    expect(list.filter(isSlot).map((s) => s.name)).toEqual(['ride', 'people', 'game', 'light', 'photo', 'nature', 'stream', 'surfaces', 'streets', 'trees', 'plants', 'backdrop', 'audio', 'interiors', 'garage']);
    // Walking waits for the ride, the light, the ground and the buildings close by; nothing else.
    expect(list.filter((s) => isSlot(s) && s.background).map((s) => s.id)).toEqual(['people', 'game', 'surfaces', 'streets', 'trees', 'plants', 'backdrop', 'audio', 'interiors', 'garage']);
    expect(list.every(isDefaultSlot)).toBe(true);
  });

  it('starts only streaming early, and only next to the ground', () => {
    const early = list.filter((s) => isSlot(s) && s.early).map((s) => s.id);
    expect(early).toEqual(['buildings-placeholder']);
    expect(list[list.findIndex((s) => s.id === 'buildings-placeholder') - 1]!.id).toBe('terrain-placeholder');
  });

  it('keeps the stand-ins available under the same ids', () => {
    expect((standIns() as GameSystem[]).map((s) => s.id)).toEqual(['light-placeholder', 'terrain-placeholder', 'buildings-placeholder', 'models']);
  });
});

describe('slots starting together', () => {
  const ctx = {} as GameContext;
  // The rule the shell uses (start.ts): an early slot, right behind another slot of the default list.
  const together = (sys: GameSystem, before: GameSystem) => isSlot(sys) && sys.early && isSlot(before);

  function world() {
    const log: string[] = [];
    let groundUp!: () => void;
    const groundGate = new Promise<void>((ok) => (groundUp = ok));
    const sys = (id: string, gate?: Promise<void>): GameSystem => ({
      id,
      async init() {
        log.push(`${id} begins`);
        await gate;
        log.push(`${id} is up`);
      },
    });
    const light = createSlot({ id: 'light-placeholder', name: 'light', load: async () => sys('light') });
    const ground = createSlot({ id: 'terrain-placeholder', name: 'nature', load: async () => sys('nature', groundGate) });
    const stream = createSlot({ id: 'buildings-placeholder', name: 'stream', early: true, load: async () => sys('stream'), standIn: () => [sys('boxes')] });
    const models = createSpareSlot('models', () => (stream.real ? 'stream draws the models' : null), () => sys('models'));
    return { log, groundUp, light, ground, stream, models };
  }

  it('streaming starts while the ground is still starting, and the models slot waits for both', async () => {
    const w = world();
    const done = startSystems([w.light, w.ground, w.stream, w.models], ctx, { together });
    await new Promise((ok) => setTimeout(ok, 0));
    expect(w.log).toEqual(['light begins', 'light is up', 'nature begins', 'stream begins', 'stream is up']);
    w.groundUp();
    const started = await done;
    expect(w.log.slice(5)).toEqual(['nature is up']); // no model system: streaming runs
    expect(w.models.ran).toBe('nothing (stream draws the models)');
    expect(started.running.map((s) => s.id)).toEqual(['light-placeholder', 'terrain-placeholder', 'buildings-placeholder', 'models']);
  });

  it('a page\'s own system in the place of the ground or of streaming starts one after the other, as it always did', async () => {
    const w = world();
    const mine: GameSystem = {
      id: 'buildings-placeholder',
      async init() {
        w.log.push('mine begins');
      },
    };
    const composed = await composeSystems([w.light, w.ground, w.stream, w.models], { replace: { 'buildings-placeholder': mine } });
    const done = startSystems(composed.list, ctx, { together });
    await new Promise((ok) => setTimeout(ok, 0));
    expect(w.log).toEqual(['light begins', 'light is up', 'nature begins']);
    w.groundUp();
    await done;
    expect(w.log.slice(3)).toEqual(['nature is up', 'mine begins', 'models begins', 'models is up']);

    const v = world();
    const myGround: GameSystem = {
      id: 'terrain-placeholder',
      async init() {
        v.log.push('my ground begins');
        await new Promise((ok) => setTimeout(ok, 5));
        v.log.push('my ground is up');
      },
    };
    const other = await composeSystems([v.light, v.ground, v.stream, v.models], { replace: { 'terrain-placeholder': myGround } });
    await startSystems(other.list, ctx, { together });
    expect(v.log).toEqual(['light begins', 'light is up', 'my ground begins', 'my ground is up', 'stream begins', 'stream is up']);
  });
});
