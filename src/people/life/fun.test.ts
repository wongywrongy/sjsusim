import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { WorldQuery } from '../../../shared/types';
import { checkInterior, checkKit } from '../../interiors/data';
import { Space } from '../../interiors/space';
import { goalsOf, phasesOf } from '../crowd/goals';
import { WalkGraph } from '../crowd/graph';
import { Crowd } from '../crowd/sim';
import { type AnticInput, Antics, COOL, WAIT } from './antics';
import { Days } from './day';
import { type EventInput, type EventWorld, type Happening, Happenings } from './events';
import type { FunFile } from './fun';
import { Ledger, Lessons } from './lesson';
import { Life } from './life';
import type { MoveFile } from './moves';
import { type Told, lean, tipAt } from './over';
import { PRESENT, SitIn, freeDesk, teacherIn } from './sitin';
import type { Soul } from './souls';
import { SHAPES } from './things';
import { Troupe } from './troupe';

const json = <T>(p: string): T => JSON.parse(readFileSync(`public/data/${p}`, 'utf8')) as T;
const file = json<FunFile>('people/fun.json'), moves = json<MoveFile>('people/moves.json');
const DT = 1 / 60;

const soul = (id: string, x: number, z: number, more: Partial<Soul> = {}): Soul & { told: Told[] } => {
  const told: Told[] = [];
  return { id, who: Number(id.slice(1)), x, y: 0, z, heading: 0, type: '', seated: false, speed: 0, free: true, speaker: null as never, told, tell: (t) => (told.push(t), true), ...more };
};

describe('somebody who is interrupted', () => {
  it('tips over, lies there and gets up, feet where they were', () => {
    expect(tipAt(0, 2.3)).toBe(0);
    expect(tipAt(1, 2.3)).toBeGreaterThan(1.5);
    expect(tipAt(2.3, 2.3)).toBe(0);
    for (let t = 0, was = 0; t < 2.3; t += DT) {
      const a = tipAt(t, 2.3);
      expect(Math.abs(a - was)).toBeLessThan(0.16);
      was = a;
    }
    const m = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 5, 0, 7, 1];
    lean(m, Math.PI / 2, 1, 0);
    // The head is now east of the feet.
    expect(m.slice(4, 7).map((v) => Math.round(v * 1e6) / 1e6 + 0)).toEqual([1, 0, 0]);
    expect([m[12], m[14]]).toEqual([5, 7]);
  });
  it('catches up with their day afterwards, and with new orders at once', () => {
    const troupe = new Troupe({ floorAt: () => 0, free: () => true });
    const life = new Life(troupe, moves, null, 1857, 16);
    troupe.join(life);
    let t = 0;
    const run = (s: number) => {
      for (let i = 0; i < s * 60; i++, t += DT) life.step(DT, 12 + t / 3600, [{ x: 0, z: 0 }]);
    };
    run(0.1);
    const one = troupe.enter({ who: 1, type: 'x', wear: null, dress: 0 }, [0, 0], 0, 'x', { pace: 1.5 });
    one.walk([0, -12], 0).stay(60, { stand: 1 }, 0);
    run(3);
    const a = life.people[0]!, z = a.z;
    expect(z).toBeLessThan(-2);
    expect(life.interrupt(a, { move: 'out_cold', sit: 'sleep', seconds: 2, tip: [1, 0] })).toBe(true);
    expect(life.interrupt(a, { move: 'clap', sit: 'sit_clap', seconds: 2 })).toBe(false);
    run(1);
    expect(a.z).toBe(z);
    expect(a.move).toBe('out_cold');
    run(1.2);
    expect(a.over).toBeNull();
    let far = 0;
    for (let i = 0; i < 600; i++) {
      const was = a.z;
      run(DT);
      far = Math.max(far, Math.abs(a.z - was));
    }
    expect(a.z).toBeCloseTo(-12, 1);
    // Nobody jumps to where they should have been.
    expect(far * 60).toBeLessThan(2.2);
  });
});

describe('what a player can do', () => {
  const play = (souls: Soul[], me: Partial<AnticInput> = {}, o: { gentle?: boolean; tickets?: number } = {}) => {
    const log: string[] = [];
    let tickets = o.tickets ?? 0, label: string | null = null;
    const a = new Antics(file.antics, {
      near: (r) => souls.filter((s) => Math.hypot(s.x, s.z) < r).sort((p, q) => Math.hypot(p.x, p.z) - Math.hypot(q.x, q.z)), find: (id) => souls.find((s) => s.id === id) ?? null, prompt: (l) => void (label = l),
      say: (s, t) => void log.push(`say ${s.id} ${t}`), message: (t) => void log.push(`message ${t}`), flat: () => true, swing: () => void log.push('swing'), flash: () => void log.push('flash'), fall: () => void log.push('fall'),
      tickets: () => tickets, handOver: () => (tickets-- > 0 ? 'Standing' : null), ticket: (r) => void log.push(`ticket ${r}`), gentle: () => !!o.gentle, count: (w) => void log.push(`count ${w}`),
    }, 1857);
    const input: AnticInput = { x: 0, z: 0, yaw: 0, speed: 0, mode: 'walk', ground: true, eyes: true, busy: false, ...me };
    const run = (s: number) => {
      for (let i = 0; i < s * 60; i++) a.step(DT, input);
    };
    const press = (n: number) => {
      for (let i = 0; i < n; i++) {
        a.press();
        run(0.1);
      }
    };
    return { a, log, run, press, input, label: () => label };
  };

  it('offers something only to somebody ahead, and does it a moment after the last press', () => {
    const s = soul('p1', 0, -1.5), p = play([s, soul('p2', 0, 1.5)]);
    p.run(0.3);
    expect(p.label()).toBe(file.antics.ask);
    p.press(1);
    expect(p.label()).toContain(file.antics.names.bonk);
    expect(p.log).toEqual([]);
    p.run(WAIT + 3.5);
    expect(p.log[0]).toBe('swing');
    expect(p.log).toContain('count bonks');
    expect(s.told[0]!.tip).toEqual([0, -1]);
    expect(p.log.some((l) => l.startsWith('say p1'))).toBe(true);
    // Not again at once.
    expect(p.a.options(p.input, s)).not.toContain('bonk');
    p.run(COOL);
    expect(p.a.options(p.input, s)).toContain('bonk');
  });
  it('never knocks anybody over off open ground, on a seat or when it is switched off, however often one asks', () => {
    for (const [me, more, o] of [[{ ground: false }, {}, {}], [{}, { seated: true }, {}], [{}, {}, { gentle: true }]] as const)
      for (let n = 1; n < 9; n++) {
        const s = soul('p1', 0, -1.5, more), p = play([s], me, o);
        p.run(0.3);
        p.press(n);
        p.run(12);
        expect(p.log).not.toContain('swing');
        expect(s.told.every((t) => !t.tip)).toBe(true);
        if (me === undefined || ('ground' in me && !me.ground)) expect(p.log).not.toContain('fall');
      }
  });
  it('has everybody pose, clap, stare and take a ticket', () => {
    const many = () => Array.from({ length: 8 }, (_, i) => soul(`p${i + 1}`, Math.sin(i) * 0.3 * i, -1.2 - i * 0.5));
    const does = (kind: string, more: Partial<AnticInput> = {}, o = {}) => {
      const list = many(), p = play(list, { ground: false, ...more }, o);
      p.run(0.3);
      p.press(p.a.options(p.input, list[0]!).indexOf(kind as never) + 1);
      p.run(14);
      return { list, log: p.log };
    };
    const picture = does('picture');
    expect(picture.list.every((s) => s.told.length === 1)).toBe(true);
    expect(picture.log).toContain('flash');
    expect(does('clap').list.filter((s) => s.told[0]?.move === 'clap').length).toBe(8);
    const ticket = does('ticket', {}, { tickets: 1 });
    expect(ticket.log.some((l) => l.includes('Standing'))).toBe(true);
    expect(does('phone').log.filter((l) => l.startsWith('message You')).length).toBe(1);
    expect(does('exit').log.some((l) => file.antics.stayed.some((t) => l.endsWith(t)))).toBe(true);
  });
  it('dances with whoever is followed too closely, and scares those a bike passes', () => {
    const s = soul('p1', 0, -1.2, { speed: 1.3 }), p = play([s], { speed: 1.3 });
    p.run(4);
    expect(s.told.length).toBe(0);
    p.run(1.5);
    expect(s.told[0]!.sway).toBe(true);
    const by = soul('p1', 0.6, -0.5), q = play([by], { mode: 'ride', speed: 6 });
    q.run(1);
    expect(q.log).toContain('count near');
  });
  it('says no line twice within ten minutes', () => {
    const p = play([soul('p1', 0, -1.5)]);
    for (let i = 0; i < 40; i++) {
      p.press(1);
      p.run(9);
    }
    const said = p.log.filter((l) => l.startsWith('say'));
    expect(said.length).toBeGreaterThan(8);
    expect(new Set(said).size).toBe(said.length);
  });
});

describe('campus events', () => {
  const fake = (souls: Soul[]) => {
    const log: string[] = [];
    const troupe = new Troupe({ floorAt: () => 0, free: () => true });
    const life = new Life(troupe, moves, null, 1857, 16);
    troupe.join(life);
    life.step(DT, 12, [{ x: 0, z: 0 }]);
    const w: EventWorld = {
      message: (t) => void log.push(`message ${t}`), say: (_s, t) => void log.push(`say ${t}`), near: (r) => souls.filter((s) => Math.hypot(s.x, s.z) < r), find: (id) => souls.find((s) => s.id === id) ?? null, free: () => true, clear: (a, b) => troupe.clear(a, b),
      table: () => ({ node: 1, at: [4, -8], faces: 180, place: 'Clark Hall' }), door: () => ({ door: 1, node: 2, at: [0, -6], place: 'Clark Hall' }), gather: () => 12, emerge: () => void log.push('emerge'), disperse: () => void log.push('disperse'), hurry: () => void log.push('hurry'),
      enter: (i, at, faces, m) => troupe.enter({ who: 100 + i, type: 'passer', wear: null, dress: 0 }, at, faces, 'x', { moves: m }), tell: (_e, t) => void log.push(`tell ${t}`), honk: (_a, t) => void log.push(`honk ${t}`), floor: () => 0, count: (c) => void log.push(`count ${c}`),
    };
    const e = new Happenings(file.events, w, 1857);
    const me: EventInput = { x: 0, y: 0, z: 0, hours: 12, open: true, lesson: null };
    let t = 0;
    const run = (s: number, each?: () => void) => {
      for (let i = 0; i < s * 60; i++, t += DT) {
        life.step(DT, 12 + t / 3600, [{ x: 0, z: 0 }]);
        troupe.tidy(DT);
        e.step(DT, me);
        each?.();
      }
    };
    return { e, me, log, run, life };
  };
  const crowd = () => Array.from({ length: 10 }, (_, i) => soul(`p${i}`, Math.sin(i * 2.4) * (2 + i * 0.6), -Math.cos(i * 2.4) * (2 + i * 0.6)));

  it('come every ten to fifteen minutes, never the same twice in a row', () => {
    const { e, run } = fake(crowd());
    const starts: number[] = [], ends: number[] = [];
    let was: Happening | null = null;
    run(5400, () => {
      if (e.now && !was) starts.push(e.t);
      if (!e.now && was) ends.push(e.t);
      was = e.now;
    });
    expect(starts[0]!).toBeGreaterThan(180);
    expect(starts[0]!).toBeLessThan(340);
    starts.slice(1).forEach((s, i) => {
      expect(s - ends[i]!).toBeGreaterThan(599);
      expect(s - ends[i]!).toBeLessThan(920);
    });
    expect(e.had.length).toBeGreaterThan(5);
    for (let i = 1; i < e.had.length; i++) expect(e.had[i]).not.toBe(e.had[i - 1]);
    expect(new Set(e.had).size).toBeGreaterThan(3);
  }, 60000);
  it('begin, have something to say and end, every one of them', () => {
    for (const what of ['food', 'outage', 'alarm', 'squirrel', 'goose', 'proposal', 'cancelled'] as const) {
      const { e, me, log, run, life } = fake(crowd());
      if (what === 'proposal') [me.x, me.z] = [-13.4 + 9, 59.95 + 8];
      if (what === 'cancelled') me.lesson = { id: 'x', teacher: soul('a1', 0, -3), pupils: Array.from({ length: 8 }, (_, i) => soul(`a${i + 2}`, i, 2, { seated: true })) };
      expect(e.start(what, me), what).toBe(true);
      let loose = 0;
      run(75, () => {
        for (const l of e.loose()) {
          loose++;
          expect(SHAPES[l.thing], l.thing).toBeDefined();
          expect(moves.things[l.thing], l.thing).toBeDefined();
          expect(Number.isFinite(l.u + l.v + l.yaw + l.lift)).toBe(true);
        }
      });
      expect(e.now, what).toBeNull();
      expect(log, what).toContain('count events');
      expect(log.filter((l) => /^(say|tell|honk)/.test(l)).length, what).toBeGreaterThan(0);
      if (['food', 'squirrel', 'goose'].includes(what)) expect(loose).toBeGreaterThan(0);
      if (what === 'alarm') expect(log.filter((l) => l === 'emerge').length).toBe(30);
      if (what === 'proposal') expect(life.people.length).toBeLessThan(3);
    }
  }, 60000);
  it('send nobody running unless the player is on open ground', () => {
    const { e, me, log, run } = fake(crowd());
    me.open = false;
    run(4000);
    expect(e.had.every((h) => h === 'outage')).toBe(true);
    expect(log).not.toContain('hurry');
    expect(log).not.toContain('emerge');
  }, 60000);
});

describe('the crowd', () => {
  const graph = new WalkGraph(json('nav/walk.json'));
  for (const e of graph.edges) graph.measure(e, { isFree: () => true, floorAt: () => 0 } as unknown as WorldQuery, () => 0);
  phasesOf(graph, json('nav/roads.json'));
  const goals = goalsOf(graph, json('nav/doors.json'), json('manifest.json')), ways = goals.map((g) => graph.routes(g));

  it('runs to where something is, stands around it, and goes on afterwards', () => {
    const crowd = new Crowd(graph, goals, ways, json('people/crowd.json'), 1857);
    const node = graph.index.get('n11159450754')!, [x, z] = [graph.x[node]!, graph.z[node]!];
    let t = 0;
    const run = (s: number, each?: () => void) => {
      for (let i = 0; i < s * 60; i++, t += DT) {
        crowd.step(DT, 12 + t / 3600, [{ x, z }]);
        each?.();
      }
    };
    run(2);
    const n = crowd.gather(node, x + 2, z, 80, 34, 2.3);
    let fast = 0;
    run(50, () => {
      if (t < 2.5) return;
      for (const p of crowd.people) if (p.doing !== 'inside' && p.seen === 1) fast = Math.max(fast, Math.hypot(p.x - p.px, p.z - p.pz) * 60);
    });
    const there = crowd.people.filter((p) => p.doing === 'stand' && Math.hypot(p.x - x, p.z - z) < 9);
    let close = 0;
    for (const a of there) for (const b of there) if (a.id < b.id && Math.hypot(a.x - b.x, a.z - b.z) < 0.3) close++;
    console.log({ n, there: there.length, fast, close });
    expect(n).toBeGreaterThan(5);
    expect(there.length).toBeGreaterThan(n * 0.6);
    expect(fast).toBeLessThan(4.6);
    expect(close).toBeLessThan(8);
    crowd.disperse();
    run(60);
    expect(crowd.people.filter((p) => p.goal >= crowd.doors).length).toBe(0);
    expect(there.filter((p) => p.doing === 'stand' && Math.hypot(p.x - x, p.z - z) < 9).length).toBeLessThan(there.length * 0.2 + 1);
  }, 60000);
  it('comes out of a door and goes back in', () => {
    const crowd = new Crowd(graph, goals, ways, json('people/crowd.json'), 1857);
    const door = Array.from({ length: crowd.doors }, (_, i) => i).find((i) => crowd.before(i, 13) >= 0)!, node = crowd.before(door, 13), at = crowd.doorAt(door);
    let t = 0;
    const run = (s: number) => {
      for (let i = 0; i < s * 60; i++, t += DT) crowd.step(DT, 12 + t / 3600, [{ x: at.x, z: at.z }]);
    };
    run(1);
    crowd.gather(node, at.x, at.z, 1, 0, 1);
    const out = new Set<number>();
    for (let i = 0; i < 26; i++) {
      out.add(crowd.emerge(door, 1.35)!.id);
      run(0.62);
    }
    run(25);
    expect(out.size).toBe(26);
    const wait = crowd.people.filter((p) => out.has(p.id) && p.doing === 'stand');
    expect(wait.length).toBeGreaterThan(18);
    crowd.disperse(door);
    run(60);
    expect(crowd.people.filter((p) => out.has(p.id) && p.doing === 'stand').length).toBe(0);
  }, 60000);
});

describe('sitting in on a class', () => {
  it('finds a chair nobody of the class has, and is there after a while', async () => {
    const classes = json<ConstructorParameters<typeof Lessons>[1]>('people/classes.json'), i = classes.buildings.findIndex((b) => b.building === 'w411542659'), b = classes.buildings[i]!;
    const at = json<{ buildings: { id: string; campus?: boolean; anchor: [number, number] }[] }>('manifest.json').buildings.filter((o) => o.campus).map((o) => ({ building: o.id, x: o.anchor[0], z: o.anchor[1] }));
    const days = new Days(json('people/schedule.json'), at);
    const l = new Lessons(new Space(checkInterior(json(b.data.replace('data/', ''))), checkKit(json('interiors/kit.json')), () => 0), classes, b, days, { meters: () => 60 }, new Ledger(), days.people + 10000);
    await l.play();
    let found = 0, held = 0;
    for (const lesson of l.lessons.filter((o) => !o.free)) {
      held++;
      const room = l.rooms[lesson.room]!, t = lesson.start + 900, y = l.space.data.rooms.find((r) => r.id === room.id)!.lo;
      for (const d of room.desks) {
        const [x, z] = l.space.frame.point(...d.stand), desk = freeDesk(l, t, x, y, z);
        if (!desk) continue;
        found++;
        const q = room.desks[desk.desk]!;
        for (const v of l.visits) {
          const down = v.acts.findIndex((a) => a.how === 'down' && Math.abs(a.u - q.u) + Math.abs(a.v - q.v) < 0.1);
          if (down >= 0 && v.zone.endsWith(room.id)) expect(v.acts[down]!.t0 < lesson.end && v.acts[v.acts.length - 1]!.t1 > lesson.start).toBe(false);
        }
        break;
      }
      expect(freeDesk(l, lesson.end + 200, ...l.space.frame.point(...room.desks[0]!.stand).flatMap((v, k) => (k ? [y, v] : [v])) as [number, number, number])).toBeNull();
    }
    expect(found).toBeGreaterThan(held * 0.6);
    const s = new SitIn({ building: '', room: 0, desk: 0, x: 0, z: 0, faces: 0 });
    let n = 0;
    for (let k = 0; k < (PRESENT + 20) * 60; k++) if (s.step(DT)) n++;
    expect(n).toBe(1);
  }, 60000);

  it('is answered by whoever teaches now, not by the next one on the way in', () => {
    const who = (who: number, zone: string, how: string, act = 0, here = true) => ({ who, here, act, visit: { zone, role: 'teacher', acts: [{ how }] } }) as never;
    const people = [who(1, 'w1.a', 'walk'), who(2, 'w1.a', 'stay', -1), who(3, 'w1.a', 'stay', 0, false), who(4, 'w1.b', 'stay'), who(5, 'w1.a', 'stay')];
    expect(teacherIn(people, 'w1.a')?.who).toBe(5);
    expect(teacherIn(people.slice(0, 4), 'w1.a')).toBeUndefined();
  });
});

describe('the lines', () => {
  const lists: [string, string[]][] = [];
  const walk = (o: unknown, at: string): void => {
    if (Array.isArray(o)) {
      if (o.every((v) => typeof v === 'string')) lists.push([at, o]);
      else o.forEach((v, i) => walk(v, `${at}.${i}`));
    } else if (o && typeof o === 'object') for (const [k, v] of Object.entries(o)) walk(v, `${at}.${k}`);
  };
  walk(file, 'fun');
  it('are short, and all different', () => {
    const all = lists.flatMap(([, l]) => l);
    expect(new Set(all).size).toBe(all.length);
    for (const [at, l] of lists) for (const t of l) expect(t.length, `${at}: ${t}`).toBeLessThan(74);
  });
  it('ask for moves there are, on a seat and on their feet', () => {
    const text = ['antics', 'events'].map((f) => readFileSync(`src/people/life/${f}.ts`, 'utf8')).join('\n');
    for (const [, m] of text.matchAll(/\bmove: '(\w+)'/g)) expect(moves.moves[m!] && !moves.moves[m!]!.seat, m).toBeTruthy();
    for (const [, m] of text.matchAll(/\bsit: '(\w+)'/g)) expect(moves.moves[m!]?.seat, m).toBeTruthy();
  });
});
