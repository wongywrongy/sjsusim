import { readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Manifest, WorldQuery } from '../../../shared/types';
import { type Door, goalsOf } from '../crowd/goals';
import { WalkGraph } from '../crowd/graph';
import { Cast, type CharacterFile, spotsOf } from './cast';
import { Days, type ScheduleFile } from './day';
import { Life } from './life';
import type { MoveFile } from './moves';
import { CampusTrails, cutNear, keepClear } from './trails';

const json = <T>(p: string): T => JSON.parse(readFileSync(`public/data/${p}`, 'utf8')) as T;
const H = 3600;
let cast: Cast, trails: CampusTrails, seed = 0;

/** Characters on the real walkways, over flat ground. */
beforeAll(async () => {
  const file = json<CharacterFile>('people/characters.json');
  const spots = spotsOf(file);
  const graph = new WalkGraph(cutNear(json('nav/walk.json'), spots));
  keepClear(graph, spots);
  const doors = json<Door[]>('nav/doors.json');
  const stuck = new Set(Object.values(file.sites).map((s) => s.stuck));
  const goals = goalsOf(graph, doors.filter((d) => !stuck.has(d.id)), json<Manifest>('manifest.json'));
  const ways = goals.map((g) => graph.routes(g));
  const query = { floorAt: () => 0, isFree: () => true } as unknown as WorldQuery;
  trails = new CampusTrails(graph, goals, ways, query, () => 0);
  const at = new Map(doors.map((d) => [graph.index.get(`door:${d.id}`) ?? -1, d.building]));
  const days = new Days(json<ScheduleFile>('people/schedule.json'), goals.map((g) => ({ building: at.get(g)!, x: graph.x[g]!, z: graph.z[g]! })));
  seed = days.file.seed;
  cast = new Cast(file, days, trails, null, new Set(['w25774831']));
  await cast.play();
}, 60000);

/** Close calls between people of these scenes: [under 0.38 m, pairs looked at, the closest]. */
function close(from: number, to: number, of: (zone: string) => boolean): { hits: Map<string, number>; pairs: number; worst: number } {
  const life = new Life(cast, json<MoveFile>('people/moves.json'), trails, seed, 160);
  const hits = new Map<string, number>();
  let pairs = 0, worst = 9;
  for (let t = from; t < to; t += 0.1) {
    life.step(0.1, t / H, [{ x: 0, z: 0 }]);
    const list = life.people.filter((a) => a.act >= 0 && of(a.visit.zone));
    for (let i = 0; i < list.length; i++)
      for (let k = i + 1; k < list.length; k++) {
        const [a, b] = [list[i]!, list[k]!];
        const [p, q] = [a.visit.acts[a.act]!, b.visit.acts[b.act]!];
        if ((p.how === 'stay' && q.how === 'stay') || a.visit.party === b.visit.party && a.visit.who === b.visit.who) continue;
        pairs++;
        const d = Math.hypot(a.x - b.x, a.z - b.z);
        worst = Math.min(worst, d);
        if (d < 0.38) hits.set(`${a.visit.role}:${p.how}/${b.visit.role}:${q.how}`, (hits.get(`${a.visit.role}:${p.how}/${b.visit.role}:${q.how}`) ?? 0) + 1);
      }
  }
  return { hits, pairs, worst };
}

describe('scenes outdoors', () => {
  it('have a homework class that gets in without walking through each other', () => {
    let n = 0, pairs = 0;
    for (const h of [8.8333, 10.3333, 11.8333, 13.3333]) {
      const r = close((h - 0.03) * H, (h + 0.19) * H, (z) => z === 'door.homework');
      console.log('homework', h, 'pairs', r.pairs, 'worst', r.worst.toFixed(2), JSON.stringify([...r.hits]));
      for (const v of r.hits.values()) n += v;
      pairs += r.pairs;
    }
    expect(pairs).toBeGreaterThan(1000);
    expect(n / pairs).toBeLessThan(0.0005);
  }, 60000);
  it('have club tables people walk past, not through', () => {
    const r = close(11.4 * H, 11.7 * H, (z) => z.startsWith('club.'));
    console.log('clubs pairs', r.pairs, 'worst', r.worst.toFixed(2), JSON.stringify([...r.hits].sort((a, b) => b[1] - a[1])));
    expect([...r.hits.values()].reduce((a, b) => a + b, 0) / r.pairs).toBeLessThan(0.0005);
  }, 60000);
});
