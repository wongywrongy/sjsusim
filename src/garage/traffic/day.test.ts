import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { RoadGraph } from '../../../shared/types';
import { Signals } from '../../streets/signals';
import { Days, type ScheduleFile } from '../../people/life/day';
import type { GarageData } from '../files';
import { Plan, type TrafficFile, commuters } from './plan';
import { MOST, type Mover, type Someone, Traffic } from './sim';
import { type BayTable, type Box, Ways, boxAt, meet, sizeOf } from './ways';

const json = <T>(f: string) => JSON.parse(readFileSync(f, 'utf8')) as T;
const file = json<TrafficFile>('public/data/garage/traffic.json'), garage = json<GarageData>('public/data/garage/south.json'), schedule = json<ScheduleFile>('public/data/people/schedule.json');
const roads = json<RoadGraph>('public/data/nav/roads.json');
const ways = new Ways(garage, roads, file.streets, json<BayTable>('public/data/garage/south-bays.json'));
const days = new Days(schedule, json<{ building: string; x: number; z: number }[]>('public/data/nav/doors.json').filter((d) => d.building));
const plan = new Plan(file, ways, commuters(days, garage.building, file.seed), schedule.classes);
const DT = 0.1;

const at = (level: number, u: number, v: number): Someone => ({ u, v, z: level < 0 ? 0 : ways.height(level, u, v) });

interface Report { /** Cars that drove into somebody on foot. */ hits: string[]; /** Longest time a car inside stood because of somebody on foot, with nobody behind it: a queue has to back out from its end. `kept`: with a queue. */ kept: number; /** The same but for the aisles that are the only way down. */ queue: number; queueAt: string; held: number; heldAt: string; /** Not where the plan has them at the end. */ owed: number; worst: number; where: string; most: number; laps: string[]; stuck: string[]; pops: string[]; live: number; parked: number; gone: number; settled: number; detours: number; longest: number; trace: string; acts: Record<string, number> }
/** Plays from one hour to another and looks for everything that must not happen. */
function play(hours: [number, number], eye: (t: number) => Someone, extra: (t: number) => Someone[] = () => [], jump = 0): Report {
  const sim = new Traffic(ways, plan), signals = new Signals(roads);
  sim.light = (j, p) => signals.lightFor(j, p);
  /** Cars on the move, and where. */
  let about = new Map<string, Mover>();
  const r: Report = { hits: [], held: 0, kept: 0, queue: 0, queueAt: '', heldAt: '', owed: 0, worst: 0, where: '', most: 0, laps: [], stuck: [], pops: [], live: 0, parked: 0, gone: 0, settled: 0, detours: 0, longest: 0, trace: '', acts: {} };
  let t = hours[0] * 3600, n = 0, next = t + jump, before = new Map<number, string>(), version = -1;
  let cells = new Map<string, { box: Box; z: number; id: string }[]>();
  const cell = (u: number, v: number) => `${Math.floor(u / 8)}|${Math.floor(v / 8)}`;
  const row = (c: Mover) => `${c.id} ${c.way} ${c.u.toFixed(1)},${c.v.toFixed(1)} L${c.k} ${c.i}/${c.path.n} to ${c.to} last ${c.last} gear ${c.path.gear[c.i]} part ${c.path.part[c.i]} v ${c.speed.toFixed(2)} stuck ${c.stuck.toFixed(0)}${c.person ? ' person' : ''} pause ${c.pause.toFixed(1)} age ${(t - c.started).toFixed(0)}: ${c.wish ? 'wants' : 'has all'} ${sim.waits(c).join(', ')}`;
  let told = 0;
  /** Where people were, and since when they stand there. */
  let stood: { u: number; v: number; t: number }[] = [];
  const still = new Map<string, { u: number; v: number; t: number; alone?: number }>();
  if (process.env.CAR) sim.onStuck = (m) => { if (m.id === process.env.CAR && t > told + 40) (told = t), console.log(`${t.toFixed(0)} stuck: ${row(m)}\n   ` + sim.cars.filter((c) => c !== m).map(row).join('\n   ')); };
  else if (process.env.WHO) sim.onStuck = (m) => { if (t > told + 600) (told = t), console.log(`${t.toFixed(0)} stuck: ${row(m)}\n   ` + sim.cars.filter((c) => c !== m).map(row).join('\n   ')); };
  sim.seat(t, eye(t));
  const seen = (m: Mover) => sim.sees(m.k, m.u, m.v, m.z);
  while (t < hours[1] * 3600) {
    t += DT;
    n++;
    if (jump && t > next) {
      // the clock was set: a quarter of an hour later
      t = (Math.floor(t / jump) + 1) * jump;
      next = t + 25;
      sim.seat(t, eye(t));
      version = -1;
      before = new Map();
      about = new Map();
    }
    const me = eye(t), people = [me, ...extra(t)];
    sim.step(DT, t, me, people);
    signals.step(DT);
    if (process.env.SEE && n % 100 === 0) { const c = sim.cars.find((x) => x.id === process.env.SEE); if (c) console.log(`${t.toFixed(0)} ${JSON.stringify(signals.state['n3614216337'])} ${JSON.stringify(c.path.lights)} ${row(c)}\n    ` + sim.cars.filter((x) => x !== c && x.k < 1).map(row).join('\n    ')); }
    // nobody may come from nowhere or go up in smoke while somebody looks; out of a bay and into one is seen
    const now = new Map(sim.cars.map((m) => [m.id + m.way, m]));
    for (const [id, m] of now) if (!about.has(id) && m.way === 'in' && !m.home && about.size && seen(m)) r.pops.push(`${t.toFixed(0)} appears ${row(m)}`);
    for (const [id, m] of about) if (!now.has(id) && m.k < 0 && seen(m)) r.pops.push(`${t.toFixed(0)} gone ${row(m)}`);
    about = now;
    stood = people.map((q, i) => (stood[i] && Math.hypot(stood[i]!.u - q.u, stood[i]!.v - q.v) < 0.01 ? stood[i]! : { u: q.u, v: q.v, t }));
    for (const m of sim.cars) if (m.speed > 0.2) for (const [i, q] of people.entries()) {
      if (Math.abs(q.z - m.z) > 1.6) continue;
      const b = boxAt(m.u, m.v, m.a, m.size), c = Math.cos(b.a), s = Math.sin(b.a), x = ((q.u - b.u) * c + (q.v - b.v) * s) * m.path.gear[m.i]!, y = (q.v - b.v) * c - (q.u - b.u) * s;
      // whoever has stood there for a moment, or is in front of a car: walking into its side is their own doing
      if (Math.abs(x) < b.l && Math.abs(y) < b.w && (t - stood[i]!.t > 3 || x > b.l - 0.6)) r.hits.push(`${t.toFixed(1)} ${row(m)} person at ${q.u.toFixed(1)}, ${q.v.toFixed(1)}, ${x.toFixed(1)} ahead, ${y.toFixed(1)} beside`);
    }
    for (const x of sim.news) {
      r[x.kind === 'parked' ? 'parked' : x.kind === 'gone' ? 'gone' : x.kind === 'left' ? 'live' : 'settled']++;
      if (x.kind === 'parked' || x.kind === 'gone') r.trace += `${t.toFixed(2)} ${x.kind} ${x.stay.id} ${x.bay.id}\n`;
    }
    r.most = Math.max(r.most, sim.cars.length);
    if (n % 3) continue;
    if (sim.version !== version) {
      version = sim.version;
      const now = new Map([...sim.parked].map(([bay, p]) => [bay, p.stay.id]));
      if (before.size) {
        // a bay may only change by itself where nobody looks
        for (const bay of new Set([...now.keys(), ...before.keys()])) if (now.get(bay) !== before.get(bay)) {
          const b = ways.bays[bay]!, id = now.get(bay) ?? before.get(bay)!;
          const drove = sim.news.some((x) => x.stay.id === id) || sim.cars.some((c) => c.id === id) || r.trace.includes(id);
          if (!drove && sim.sees(b.level, b.u + b.du * 2.3, b.v + b.dv * 2.3, ways.height(b.level, b.u, b.v))) r.pops.push(`${t.toFixed(0)} ${b.id} ${id}`);
        }
      }
      before = now;
      cells = new Map();
      for (const p of sim.parked.values()) {
        const box = boxAt(p.u, p.v, p.a, sizeOf(p.stay.type)), c = cell(box.u, box.v);
        for (const by of [1, -1]) {
          const q = sim.parked.get(p.bay.at + by);
          if (q && q.bay.row === p.bay.row && meet(box, boxAt(q.u, q.v, q.a, sizeOf(q.stay.type)))) r.laps.push(`${t.toFixed(1)} parked ${p.stay.id} and ${q.stay.id} at ${p.bay.id}`);
        }
        (cells.get(c) ?? cells.set(c, []).get(c)!).push({ box, z: ways.height(p.bay.level, p.u, p.v), id: p.stay.id });
      }
    }
    for (let i = 0; i < sim.cars.length; i++) {
      const m = sim.cars[i]!, box = boxAt(m.u, m.v, m.a, m.size);
      for (let j = 0; j < i; j++) {
        const o = sim.cars[j]!;
        if (Math.abs(o.z - m.z) < 1.6 && meet(box, boxAt(o.u, o.v, o.a, o.size))) r.laps.push(`${t.toFixed(1)} ${m.id} and ${o.id} at ${m.u.toFixed(1)}, ${m.v.toFixed(1)}`);
      }
      const cu = Math.floor(box.u / 8), cv = Math.floor(box.v / 8);
      for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) for (const q of cells.get(`${cu + a}|${cv + b}`) ?? []) if (Math.abs(q.z - m.z) < 1.6 && meet(box, q.box)) r.laps.push(`${t.toFixed(1)} ${m.id} ${m.way} and parked ${q.id} at ${m.u.toFixed(1)}, ${m.v.toFixed(1)} level ${m.k}`);
      const age = t - m.started, was = still.get(m.id + m.way);
      if (!was || Math.hypot(was.u - m.u, was.v - m.v) > 0.5) still.set(m.id + m.way, { u: m.u, v: m.v, t });
      else {
        if (t - was.t > r.worst) (r.worst = t - was.t), (r.where = row(m));
        if (m.person && m.k >= 0) {
          r.kept = Math.max(r.kept, t - was.t);
          if (Math.abs(m.v + 23.3) > 3 && t - was.t > r.queue) (r.queue = t - was.t), (r.queueAt = row(m));
          const [c, s] = [Math.cos(m.a), Math.sin(m.a)];
          if (sim.cars.some((o) => o !== m && Math.abs(o.z - m.z) < 2.5 && (o.u - m.u) * c + (o.v - m.v) * s < 0 && Math.hypot(o.u - m.u, o.v - m.v) < 60)) was.alone = t;
          else if (t - (was.alone ?? was.t) > r.held) (r.held = t - (was.alone ?? was.t)), (r.heldAt = row(m));
        }
      }
      r.longest = Math.max(r.longest, age);
      if (age > 1800) r.stuck.push(`${t.toFixed(0)} ${m.id} ${m.way} at ${m.u.toFixed(1)}, ${m.v.toFixed(1)} level ${m.k} pose ${m.i}/${m.path.n} to ${m.to} stuck ${m.stuck.toFixed(0)} person ${m.person} seen ${seen(m)}`), sim.cars.splice(i--, 1);
    }
  }
  r.detours = sim.detours;
  const there = new Set([...sim.parked.values()].map((p) => p.stay.id)), due = new Set(plan.at(t).map((s) => s.id));
  r.owed = [...due].filter((id) => !there.has(id)).length + [...there].filter((id) => !due.has(id)).length;
  r.acts = { ...sim.acts };
  return r;
}
const show = (name: string, r: Report, ms: number) => console.log(name, `${(ms / 1000).toFixed(1)} s:`, JSON.stringify({ ...r, trace: undefined, hits: [r.hits.length, ...r.hits.slice(0, 6)], laps: [r.laps.length, ...r.laps.slice(0, 6)], stuck: [r.stuck.length, ...r.stuck.slice(0, 6)], pops: [r.pops.length, ...r.pops.slice(0, 5)] }, null, 1));

const inside = at(1, 57, 0.5), outside = at(-1, 38, -50), gone = at(-1, 400, 400);
const walk = (path: [number, number, number][], speed: number, t0: number) => (t: number): Someone => {
  // up and down along a line
  const long = path.slice(1).map((p, i) => Math.hypot(p[1] - path[i]![1], p[2] - path[i]![2])), all = long.reduce((a, b) => a + b, 0);
  let s = ((t - t0) * speed) % (2 * all);
  if (s < 0) s += 2 * all;
  if (s > all) s = 2 * all - s;
  let i = 0;
  while (i < long.length - 1 && s > long[i]!) s -= long[i++]!;
  const f = Math.min(1, s / long[i]!), [p, q] = [path[i]!, path[i + 1]!];
  return at(q[0], p[1] + (q[1] - p[1]) * f, p[2] + (q[2] - p[2]) * f);
};
const FROM = Number(process.env.FROM ?? 0), TO = Number(process.env.TO ?? 24), ONLY = process.env.ONLY;
const scene = (name: string, run: () => Report, patience = 60) => {
  if (ONLY && !name.includes(ONLY)) return;
  it(name, () => {
    const from = performance.now(), r = run();
    show(name, r, performance.now() - from);
    expect(r.laps).toEqual([]);
    expect(r.hits).toEqual([]);
    expect(r.stuck).toEqual([]);
    expect(r.held).toBeLessThan(patience);
    expect(r.pops).toEqual([]);
    if (TO === 24 && name.includes('day')) expect(r.owed).toBe(0);
    // the queue behind somebody who stands in an aisle finds another way
    expect(r.queue).toBeLessThan(90);
    if (TO === 24 && name.includes('level 2')) for (const act of ['follow', 'rival', 'circle', 'goes', 'roof', 'over']) expect(r.acts[act], act).toBeGreaterThan(0);
    expect(r.worst).toBeLessThan(420);
    expect(r.most).toBeLessThanOrEqual(MOST);
  }, 200000);
};

describe('a day at South Garage: no two cars in one place, nobody stuck, and a space or the way out for everyone', () => {
  scene('all day, seen from level 2', () => play([FROM, TO], () => inside));
  scene('the morning, seen from San Salvador', () => play([Math.max(FROM, 7), Math.min(TO, 11)], () => outside));
  scene('all day, nobody near', () => play([FROM, TO], () => gone));
  scene('walking up and down an aisle', () => play([Math.max(FROM, 9), Math.min(TO, 10.5)], walk([[0, -40, -23.2], [0, 40, -23.2]], 1.3, 0)));
  // five minutes each: two aisles, over the decks, in front of bays, at the ramp up, in the gates, upstairs
  const spots: [number, number, number][] = [[0, 10, 21], [0, 49, -20], [0, -15, -23.2], [1, 20, 35.2], [0, -48, 5], [1, -49, -20], [0, 38, -42], [0, 47, -37.5], [2, 0, 7.2], [0, 50, 40], [1, 49, 22], [0, -30, 7], [2, -37, 36.9], [1, 30, -7.4]];
  scene('standing in the way', () => play([Math.max(FROM, 8.5), Math.min(TO, 12.5)], (t) => at(...spots[Math.floor(t / 300) % spots.length]!)));
  // every way down leads through this aisle: a wide car that has no room to get past can only wait until they leave
  scene('standing in the only way down', () => play([Math.max(FROM, 11), Math.min(TO, 12)], (t) => (t % 1200 < 300 ? at(2, 0, -23.2) : at(1, 57, 0.5))), 330);
  it('goes the same way every time', () => {
    if (ONLY) return;
    const [a, b] = [0, 1].map(() => play([8.2, 8.6], () => inside).trace);
    expect(a!.length).toBeGreaterThan(100);
    expect(a).toBe(b);
  }, 60000);
  scene('the clock set forward every quarter of an hour', () => play([FROM, TO], () => inside, () => [], 900));
});
