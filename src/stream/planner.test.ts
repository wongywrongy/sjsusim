import { describe, expect, it } from 'vitest';
import { type Fine, type Item, type Level, Planner, type View, keepWithin, leave, levelFor, makeItem } from './planner';
import { SETTINGS } from './settings';

const MB = 1e6;
const S = SETTINGS.medium;

/** A tile of the size this campus has on average: 1.4 MB at full detail, 0.4 MB light. */
const tile = (cx: number, cz: number, over: Partial<Parameters<typeof makeItem>[0]> = {}): Item =>
  makeItem({ id: `x${cx}z${cz}`, pool: 'tiles', box: [cx * 96 + 8, 0, cz * 96 + 8, cx * 96 + 88, 9, cz * 96 + 88], near: S.near, mid: S.mid, size: [1.4 * MB, 0.41 * MB], gain: [0.25, 1.5], ...over });
const grid = (n: number): Item[] => Array.from({ length: (2 * n + 1) ** 2 }, (_, i) => tile((i % (2 * n + 1)) - n, Math.floor(i / (2 * n + 1)) - n));
const plannerFor = (items: Item[], ceiling = S.tileGeometry): Planner => new Planner(items, { downloads: S.downloads, lookAhead: S.lookAhead, ceilings: { tiles: ceiling } });
const at = (x: number, z: number, over: Partial<View> = {}): View => ({ x, y: 1.7, z, dirX: 0, dirZ: -1, vx: 0, vz: 0, ...over });

/** Everything the planner asks for is there at once, until it asks for nothing more. */
function settle(p: Planner, view: View): void {
  let quiet = 0; // stepping down on screen frees memory for the round after it
  for (let i = 0; i < 500; i++) {
    const { fetch, drop } = p.update(view);
    for (const it of p.items) it.shown = p.best(it);
    quiet = fetch.length + drop.length > 0 ? 0 : quiet + 1;
    if (quiet === 2) return;
    for (const { item, level } of fetch) item.state[level] = 'ready';
    for (const it of p.items) it.shown = p.best(it);
  }
  throw new Error('never settles');
}

/**
 * A camera on a path, a 50 Mbps line with 30 ms of delay shared by all downloads, a decoder, and uploads limited per
 * frame, all in simulated time. The same input always gives the same run.
 */
function simulate(p: Planner, seconds: number, path: (t: number) => View, each: (t: number, view: View) => void): { fetched: number; dropped: number } {
  const DT = 1 / 60;
  const DOWNLOAD: [number, number] = [76e3, 38e3];
  const flying: { item: Item; level: Fine; delay: number; left: number }[] = [];
  let arrived: { item: Item; level: Fine; ready: number }[] = [];
  const fades: { item: Item; until: number }[] = [];
  let fetched = 0;
  let dropped = 0;
  for (let f = 0; f * DT < seconds; f++) {
    const t = f * DT;
    const view = path(t);
    if (f % 5 === 0) {
      const a = p.update(view);
      fetched += a.fetch.length;
      dropped += a.drop.length;
      for (const { item, level } of a.drop) if (item.shown === level || item.fading) throw new Error(`${item.id} was dropped while it is on screen`);
      for (const c of a.cancel) flying.splice(flying.findIndex((j) => j.item === c.item && j.level === c.level), 1);
      for (const { item, level } of a.fetch) flying.push({ item, level, delay: 0.03, left: DOWNLOAD[level] });
    }
    const open = flying.filter((j) => (j.delay -= DT) <= 0);
    for (const j of open) j.left -= (6.25e6 * DT) / open.length;
    for (const j of open.filter((o) => o.left <= 0)) {
      flying.splice(flying.indexOf(j), 1);
      j.item.state[j.level] = 'arriving';
      arrived.push({ item: j.item, level: j.level, ready: t + 0.02 });
    }
    let budget = S.uploadBytes;
    arrived = arrived.filter((a) => {
      if (a.ready > t || budget <= 0) return true;
      budget -= a.item.size[a.level];
      a.item.state[a.level] = 'ready';
      return false;
    });
    for (const fade of fades.splice(0)) {
      if (fade.until <= t) fade.item.fading = false;
      else fades.push(fade);
    }
    for (const it of p.items) {
      const best = p.best(it);
      if (best === it.shown || it.fading) continue;
      it.shown = best;
      it.fading = true;
      fades.push({ item: it, until: t + S.fade });
    }
    each(t, view);
  }
  // Leave a clean state behind: fades over, what is still on the way called off.
  for (const it of p.items) {
    it.fading = false;
    for (const l of [0, 1] as const) if (it.state[l] === 'fetching' || it.state[l] === 'arriving') it.state[l] = 'idle';
  }
  return { fetched, dropped };
}

describe('level for a distance', () => {
  it('changes at the rings, and only comes back well past them', () => {
    const l = (d: number, now: Level): Level => levelFor(d, now, 64, 260);
    expect([l(0, 2), l(64, 2), l(65, 2), l(260, 2), l(261, 2)]).toEqual([0, 0, 1, 1, 2]);
    expect([l(65, 0), l(leave(64), 0), l(leave(64) + 0.1, 0)]).toEqual([0, 0, 1]);
    expect([l(261, 1), l(leave(260), 1), l(leave(260) + 0.1, 1)]).toEqual([1, 1, 2]);
  });

  it('is still for somebody pacing up and down on a ring', () => {
    const it1 = tile(0, 0);
    const p = plannerFor([it1]);
    const seen: Level[] = [];
    for (let i = 0; i < 400; i++) {
      p.measure(at(48, 88 + S.near + 2 * Math.sin(i / 7)));
      if (it1.want !== seen.at(-1)) seen.push(it1.want);
    }
    expect(seen.length).toBeLessThanOrEqual(2);
  });
});

describe('what to fetch first', () => {
  it('near before far, light before full, in front before behind', () => {
    const order = (p: Planner, v: View): string[] => p.update(v).fetch.map((j) => `${j.item.id}/${j.level}`);
    // Standing in x0z0: all of that one, then the light versions outward, then the full neighbour.
    expect(order(new Planner([tile(0, -1), tile(0, 0), tile(0, -2)], { downloads: 6, lookAhead: 3, ceilings: {} }), at(48, 48))).toEqual(['x0z0/1', 'x0z0/0', 'x0z-1/1', 'x0z-2/1', 'x0z-1/0']);
    // The same distance, one ahead and one behind.
    expect(order(new Planner([tile(0, 1), tile(0, -1)], { downloads: 1, lookAhead: 3, ceilings: {} }), at(48, 48))).toEqual(['x0z-1/1']);
    expect(order(new Planner([tile(0, 1), tile(0, -1)], { downloads: 1, lookAhead: 3, ceilings: {} }), at(48, 48, { dirZ: 1 }))).toEqual(['x0z1/1']);
  });

  it('looks ahead along the way the player moves', () => {
    const far = tile(4, 0);
    const p = plannerFor([far]);
    expect(p.update(at(8, 48)).fetch.map((j) => j.level)).toEqual([]); // 384 m away
    expect(p.update(at(8, 48, { vx: 50 })).fetch.map((j) => j.level)).toEqual([1]); // 150 m closer in three seconds
  });

  it('does not depend on the order in which items were added', () => {
    const run = (items: Item[]): string => {
      const p = plannerFor(items, 20 * MB);
      const log: string[] = [];
      const path = (t: number): View => at(-200 + 14 * t, 40, { vx: 14, dirX: 1, dirZ: 0 });
      simulate(p, 12, path, () => {});
      for (const it of [...p.items].sort((a, b) => (a.id < b.id ? -1 : 1))) log.push(`${it.id}:${it.state.join()}:${it.shown}`);
      return log.join('\n');
    };
    expect(run(grid(5).reverse())).toBe(run(grid(5)));
  });

  it('gives up on a file after two failures and says so nowhere else', () => {
    const it1 = tile(0, 0);
    const p = plannerFor([it1]);
    it1.failures[1] = 2;
    it1.failures[0] = 2;
    expect(p.update(at(48, 48)).fetch).toEqual([]);
    expect(p.missing()).toEqual([]);
    expect(p.best(it1)).toBe(2);
  });

  it('fetches only what the start needs while `only` is set', () => {
    const p = plannerFor(grid(4));
    p.only = (item, level) => item.distance < 20 && level === 1;
    const { fetch } = p.update(at(48, 48));
    expect(fetch.length).toBeGreaterThan(0);
    expect(fetch.every((j) => j.level === 1 && j.item.distance < 20)).toBe(true);
  });
});

describe('a fast run across a city of tiles, over a 50 Mbps line', () => {
  for (const [name, speed] of [['running, 6 m/s', 6], ['fast, 14 m/s', 14], ['very fast, 30 m/s', 30]] as const) {
    it(`${name}: tiles are there before the player is`, () => {
      const p = plannerFor(grid(12));
      const start = at(-1000, 40, { dirX: 1, dirZ: 0 });
      settle(p, start);
      let worst = 0;
      const run = simulate(p, 45, (t) => at(-1000 + speed * t, 40, { vx: speed, dirX: 1, dirZ: 0 }), () => {
        for (const it of p.items) {
          if (it.distance < 60) expect(it.shown, `${it.id} at ${it.distance.toFixed(0)} m`).toBeLessThan(2);
          if (it.distance < 30) expect(it.shown, `${it.id} at ${it.distance.toFixed(0)} m`).toBe(0);
        }
        worst = Math.max(worst, p.used('tiles'));
      });
      expect(worst).toBeLessThanOrEqual(S.tileGeometry);
      if (speed > 6) expect(run.dropped).toBeGreaterThan(10); // and what is behind goes away
    });
  }

  it('turning around on the spot neither loads, drops nor changes anything', () => {
    const p = plannerFor(grid(6));
    settle(p, at(40, 40));
    const before = p.items.map((it) => `${it.shown}${it.state.join()}`);
    const run = simulate(p, 3, (t) => at(40, 40, { dirX: Math.sin(t * 12), dirZ: -Math.cos(t * 12) }), () => {});
    expect(run).toEqual({ fetched: 0, dropped: 0 });
    expect(p.items.map((it) => `${it.shown}${it.state.join()}`)).toEqual(before);
  });

  it('comes to rest: standing still, nothing is loaded and thrown away in turns', () => {
    const p = plannerFor(grid(12), 12 * MB); // far too little memory for everything in range
    settle(p, at(40, 40));
    expect(simulate(p, 5, () => at(40, 40), () => {})).toEqual({ fetched: 0, dropped: 0 });
  });
});

describe('the memory ceiling', () => {
  it('holds whatever the camera does, and the nearest tiles win', () => {
    const ceiling = 14 * MB;
    const p = plannerFor(grid(8), ceiling);
    // Round in circles, with jumps.
    const path = (t: number): View => at(300 * Math.cos(t / 3) + (Math.floor(t / 7) % 2) * 250, 300 * Math.sin(t / 3), { dirX: Math.cos(t), dirZ: Math.sin(t) });
    // A tile that has to step down fetches its light version first, over the ceiling if need be: that is what frees the rest.
    const light1 = 0.41 * MB;
    simulate(p, 40, path, () => {
      const down = p.items.filter((it) => it.allowed === 1 && it.state[0] === 'ready' && it.state[1] !== 'idle').length;
      expect(p.used('tiles')).toBeLessThanOrEqual(ceiling + down * light1);
    });
    settle(p, at(40, 40));
    const light = p.items.filter((it) => it.state[1] === 'ready' || it.state[0] === 'ready').map((it) => it.distance);
    const none = p.items.filter((it) => it.state[1] !== 'ready' && it.state[0] !== 'ready').map((it) => it.distance);
    expect(light.length).toBeGreaterThan(5);
    // Facing counts for a factor of two at most, so nothing in memory is more than twice as far as something that is not.
    expect(Math.max(...light)).toBeLessThanOrEqual(2 * Math.max(4, Math.min(...none)) + 1e-6);
  });

  it('never throws away what is on screen, even for something more valuable', () => {
    const a = tile(1, 0);
    const p = plannerFor([a], 0.5 * MB);
    settle(p, at(48, 48));
    expect(a.shown).toBe(1);
    const b = tile(0, 0);
    p.add([b]);
    expect(p.update(at(48, 48))).toEqual({ fetch: [], cancel: [], drop: [] });
  });

  it('follows a ceiling that comes down while running: the farthest go, and nothing on screen', () => {
    const p = plannerFor(grid(3));
    settle(p, at(40, 40));
    const had = p.used('tiles');
    const onScreen = p.items.filter((it) => it.shown < 2).map((it) => it.id);
    p.ceilings.tiles = 21 * MB;
    const { drop, fetch } = p.update(at(40, 40));
    expect(had).toBeGreaterThan(21 * MB);
    expect(fetch).toEqual([]);
    expect(drop.length).toBeGreaterThan(0);
    expect(p.used('tiles')).toBeLessThanOrEqual(21 * MB);
    expect(p.items.filter((it) => it.shown < 2).map((it) => it.id)).toEqual(onScreen);
    expect(p.update(at(40, 40))).toEqual({ fetch: [], cancel: [], drop: [] });
  });

  it('makes room when a tile turns out larger than its estimate', () => {
    const p = plannerFor(grid(2), 12 * MB);
    settle(p, at(40, 40));
    const spare = p.items.find((it) => it.state[0] === 'ready' && it.shown === 0)!;
    spare.size[0] += 3 * MB;
    settle(p, at(40, 40));
    p.update(at(40, 40));
    expect(p.used('tiles')).toBeLessThanOrEqual(12 * MB);
  });
});

describe('hand-made models that do not fit into memory all at once', () => {
  /** Ten buildings in a row, 60 m apart, each 40 MB in full and 4 MB light: room for all light ones and two full ones. */
  const model = (i: number): Item => makeItem({ id: `m${i}`, pool: 'models', box: [i * 60 - 20, 0, -40, i * 60 + 20, 15, -10], near: 120, mid: 1e9, size: [40 * MB, 4 * MB], gain: [0.4, 3] });
  const row = (): Planner => new Planner(Array.from({ length: 10 }, (_, i) => model(i)), { downloads: 6, lookAhead: 3, ceilings: { models: 125 * MB } });
  const full = (p: Planner): string[] => p.items.filter((it) => it.shown === 0).map((it) => it.id);

  it('shows the one in front of the player in full after a jump, and none is ever missing', () => {
    const p = row();
    settle(p, at(0, 0));
    expect(full(p)).toEqual(['m0', 'm1']);
    for (const i of [5, 9, 2, 6, 0]) {
      settle(p, at(i * 60, 0));
      expect(full(p)).toContain(`m${i}`);
      expect(p.items.every((it) => it.shown < 2)).toBe(true);
      expect(p.used('models')).toBeLessThanOrEqual(125 * MB);
    }
  });

  it('does the same on foot, with downloads that take their time', () => {
    const p = row();
    let blank = 0;
    simulate(p, 60, (t) => at(t * 9, 0, { dirX: 1, dirZ: 0, vx: 9 }), (t, view) => {
      if (t < 3) return;
      const here = p.items.reduce((a, b) => (Math.abs(b.box[0] + 20 - view.x) < Math.abs(a.box[0] + 20 - view.x) ? b : a));
      if (here.shown !== 0) blank++;
    });
    expect(blank).toBe(0);
  });

  it('has the full version in memory well before it is shown, and keeps it well behind the player', () => {
    const far = makeItem({ id: 'far', pool: 'models', box: [-20, 0, -40, 20, 15, -10], near: 120, mid: 1e9, early: 100, size: [40 * MB, 4 * MB], gain: [0.4, 3] });
    const p = new Planner([far], { downloads: 6, lookAhead: 0, ceilings: { models: 125 * MB } });
    settle(p, at(0, 225));
    expect([far.state[0], far.shown]).toEqual(['idle', 1]);
    settle(p, at(0, 205));
    expect([far.state[0], far.shown]).toEqual(['ready', 1]);
    settle(p, at(0, 105));
    expect(far.shown).toBe(0);
    settle(p, at(0, 230, { dirZ: 1 }));
    expect([far.state[0], far.shown]).toEqual(['ready', 1]);
  });

  it('is still when the player turns around or paces up and down', () => {
    const p = row();
    settle(p, at(270, 0));
    for (let i = 0; i < 40; i++) expect(p.update(at(270 + (i % 2) * 3, 0, { dirX: Math.cos(i), dirZ: Math.sin(i) }))).toEqual({ fetch: [], cancel: [], drop: [] });
  });

  it('makes room for the interior the player walks into', () => {
    const p = row();
    settle(p, at(0, 0));
    p.add([makeItem({ id: 'inside', pool: 'models', box: [-20, 0, -40, 20, 15, -10], near: -1, mid: 30, size: [0, 40 * MB], gain: [0, 4], state: ['absent', 'idle'] })]);
    settle(p, at(0, -20));
    expect(p.items.find((it) => it.id === 'inside')!.shown).toBe(1);
    expect(p.items.every((it) => it.shown < 2)).toBe(true);
  });

  it('gives up buildings far away first when not even the light versions fit', () => {
    const p = row();
    p.ceilings.models = 20 * MB;
    settle(p, at(0, 0));
    expect(p.items.filter((it) => it.shown < 2).map((it) => it.id)).toEqual(['m0', 'm1', 'm2', 'm3', 'm4']);
    settle(p, at(540, 0));
    expect(p.items.filter((it) => it.shown < 2).map((it) => it.id)).toEqual(['m5', 'm6', 'm7', 'm8', 'm9']);
  });
});

describe('letting go', () => {
  it('frees a level once the camera is past the keep distance, sooner behind than in front', () => {
    expect(keepWithin(S.mid, 0.5)).toBeLessThan(keepWithin(S.mid, 1));
    for (const [facing, dirZ] of [[1, 1], [0.5, -1]] as const) {
      const it1 = tile(0, 0); // its box starts at z = 8, and the camera backs off to the north
      const p = plannerFor([it1]);
      settle(p, at(48, 48));
      expect(it1.state).toEqual(['ready', 'ready']);
      const freedAt = (meters: number): number[] => {
        const view = at(48, 8 - meters, { dirZ });
        const { drop } = p.update(view);
        it1.shown = p.best(it1);
        return [...drop, ...p.update(view).drop].map((j) => j.level);
      };
      expect(freedAt(keepWithin(S.near, facing) - 1)).toEqual([]);
      expect(freedAt(keepWithin(S.near, facing) + 1)).toEqual([0]);
      expect(freedAt(keepWithin(S.mid, facing) - 1)).toEqual([]);
      expect(freedAt(keepWithin(S.mid, facing) + 1)).toEqual([1]);
      expect(p.used('tiles')).toBe(0);
    }
  });

  it('cancels a download that is no longer wanted', () => {
    const p = plannerFor([tile(0, 0)]);
    expect(p.update(at(48, 48)).fetch.length).toBe(2);
    expect(p.update(at(48, 2000)).cancel.map((j) => j.level).sort()).toEqual([0, 1]);
    expect(p.used('tiles')).toBe(0);
  });

  it('forgets removed items and takes new ones while running', () => {
    const p = plannerFor(grid(2));
    settle(p, at(40, 40));
    const some = p.items.slice(0, 5);
    p.remove(some);
    expect(p.items.length).toBe(20);
    expect(p.items.some((it) => some.includes(it))).toBe(false);
    p.add([tile(30, 30)]);
    expect(p.items.length).toBe(21);
  });

  it('a zone loads at its own distance and is freed at its own distance', () => {
    // An interior with one door at x = 0: the way to the door counts, not the way to the wall.
    const door = (x: number, _y: number, z: number): number => (x > -30 && x < 30 && z > 0 && z < 40 ? 0 : Math.hypot(x, z));
    const room = makeItem({ id: 'room', pool: 'models', box: [-30, 0, 0, 30, 5, 40], reach: door, keep: 70, near: 0, mid: 40, size: [0, 8 * MB], gain: [0, 4], state: ['absent', 'idle'] });
    const p = new Planner([room], { downloads: 6, lookAhead: 0, ceilings: { models: 100 * MB } });
    const go = (x: number, z: number): string => {
      const { drop } = p.update(at(x, z));
      room.shown = p.best(room);
      if (room.state[1] === 'fetching') room.state[1] = 'ready';
      room.shown = p.best(room);
      return drop.length > 0 ? 'freed' : room.state[1];
    };
    expect(go(-31, 45)).toBe('idle'); // two meters from the back wall, 55 from the door
    expect(go(0, -41)).toBe('idle');
    expect(go(0, -39)).toBe('ready');
    expect(go(0, 20)).toBe('ready');
    expect(go(0, -69)).toBe('ready');
    go(0, -71);
    expect(p.update(at(0, -71)).drop.length + (room.state[1] === 'idle' ? 1 : 0)).toBeGreaterThan(0);
    expect(p.used('models')).toBe(0);
  });
});
