import { readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import { placeFurniture } from '../../nature/furniture/place';
import { type LookPlan, clothesOf, dealClothes } from '../clothes';
import { WalkGraph } from '../crowd/graph';
import type { TalkFile } from '../talk';
import { Cast, type CharacterFile, checkCharacters, markAt, spotsOf } from './cast';
import { Days, type ScheduleFile } from './day';
import { type Actor, Life } from './life';
import type { MoveFile } from './moves';
import type { Act, Visit } from './scene';
import { Speech } from './speech';
import { CLEAR, cutNear, keepClear } from './trails';

const json = <T>(p: string): T => JSON.parse(readFileSync(`public/data/${p}`, 'utf8')) as T;
const file = json<CharacterFile>('people/characters.json');
const moves = json<MoveFile>('people/moves.json');
const talk = json<TalkFile>('people/lines.json');
const buildings = json<{ buildings: { id: string; campus?: boolean; anchor: [number, number] }[] }>('manifest.json').buildings.filter((b) => b.campus);
const places = buildings.map((b) => ({ building: b.id, x: b.anchor[0], z: b.anchor[1] }));
const days = new Days(json<ScheduleFile>('people/schedule.json'), places);
const UNION = 'w25774831', H = 3600;
const trails = { meters: () => 130 };
let cast: Cast;
beforeAll(async () => {
  cast = new Cast(file, days, trails, null, new Set([UNION]));
  await cast.play();
});
const now = (v: Visit, t: number): Act | undefined => v.acts.find((a) => a.t0 <= t && a.t1 > t);
const here = (t: number) => cast.visits.filter((v) => now(v, t)?.how === 'stay');

describe('characters outdoors', () => {
  it('are written without mistakes', () => expect(checkCharacters(file, moves.moves, Object.keys(moves.things), Object.keys(talk.types))).toEqual([]));
  it('sit where the benches are', () => {
    const benches = placeFurniture({ points: json('points.json'), areas: json('areas.json'), paths: json('paths.json') } as Parameters<typeof placeFurniture>[0]).filter((i) => i.kind === 'bench');
    for (const [id, s] of Object.entries(file.sites)) if (id.includes('bench')) expect(benches.some((b) => Math.hypot(b.x - s.x, b.z - s.z) < 0.05 && Math.abs(b.bearing - s.bearing) < 0.5), id).toBe(true);
  });
  it('do not stand in the middle of a walkway', () => {
    const graph = new WalkGraph(json('nav/walk.json'));
    const off = (x: number, z: number) => {
      let best = Infinity;
      for (const e of graph.edges)
        for (let i = 2; i < e.points.length; i += 2) {
          const [ax, az] = [e.points[i - 2]!, e.points[i - 1]!], [dx, dz] = [e.points[i]! - ax, e.points[i + 1]! - az];
          const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
          best = Math.min(best, Math.hypot(ax + dx * t - x, az + dz * t - z));
        }
      return best;
    };
    for (const s of file.scenes)
      for (const id of s.sites)
        for (const [name, p] of Object.entries(s.parts))
          for (const m of p.marks) {
            const [x, z] = markAt(file.sites[id]!, m);
            expect(off(x, z), `${s.id}.${name} at ${id}`).toBeGreaterThan(0.6);
          }
  });
  it('are walked around: no lane of any walkway goes through a mark', () => {
    const spots = spotsOf(file), p = new Float64Array(4);
    const whole = new WalkGraph(json('nav/walk.json')), graph = new WalkGraph(cutNear(json('nav/walk.json'), spots));
    // Cut in pieces, but the same walkways.
    const sum = (g: WalkGraph): number => g.edges.reduce((s, e) => s + e.length, 0);
    expect(graph.edges.length).toBeGreaterThan(whole.edges.length);
    expect(sum(graph)).toBeCloseTo(sum(whole), 1);
    for (const id of whole.index.keys()) expect(graph.index.has(id)).toBe(true);
    const nearest = () => {
      let best = Infinity;
      for (const e of graph.edges)
        for (let s = 0; s <= e.length; s += 0.13)
          for (let k = 0; k <= 8; k++) {
            graph.place(e, s, e.lo + ((e.hi - e.lo) * k) / 8, p);
            for (const [x, z] of spots) { const dx = p[0]! - x, dz = p[1]! - z, d = dx * dx + dz * dz; if (d < best) best = d; }
          }
      return Math.sqrt(best);
    };
    expect(nearest()).toBeLessThan(0.2);
    expect(keepClear(graph, spots)).toBeGreaterThan(0);
    expect(nearest()).toBeGreaterThan(CLEAR - 0.03);
    // The door with the sculpture in it: one at a time, over it.
    const over = cast.visits.filter((v) => v.zone === 'door.sculpture_climb');
    expect(over.length).toBeGreaterThan(60);
    for (const v of over) expect(v.acts.some((a) => a.moves?.straddle && a.t1 - a.t0 > 5)).toBe(true);
  }, 30000);
  it('are of the type the part asks for, one place at a time', () => {
    const at = new Map<number, [number, number][]>();
    for (const v of cast.visits) {
      const part = file.scenes.find((s) => s.id === v.zone)!.parts[v.role]!;
      if (part.staff) continue;
      expect(part.only).toContain(days.typeOf(v.who));
      const [a, b] = [v.acts[0]!.t0, v.acts[v.acts.length - 1]!.t1];
      for (const [c, d] of at.get(v.who) ?? []) expect(a >= d || b <= c, `${v.who} twice`).toBe(true);
      for (const p of days.plan(v.who)) if (p.place >= 0 && places[p.place]!.building === UNION) expect(p.from >= b || p.to <= a, `${v.who} is in the Union`).toBe(true);
      at.set(v.who, [...(at.get(v.who) ?? []), [a, b]]);
    }
  });
  it('are there most of the day: all types but the two on wheels between 11 and 13', () => {
    const seen = new Set<string>();
    for (let t = 11 * H; t < 13 * H; t += 60) for (const v of here(t)) seen.add(v.type);
    for (const t of ['cs', 'business', 'engineering', 'art', 'psych', 'nursing', 'pledge', 'couple', 'commuter', 'reminder', 'on_my_way', 'performative', 'startup', 'leetcode', 'gym', 'treasurer', 'seventh_year', 'ta', 'ghost', 'freshman']) expect(seen.has(t), t).toBe(true);
  });
  it('follow on from act to act, and nobody stands in another', () => {
    for (const v of cast.visits)
      v.acts.forEach((a, i) => {
        expect(a.t1).toBeGreaterThan(a.t0);
        const b = v.acts[i - 1];
        if (b) expect(Math.abs(a.t0 - b.t1) + Math.hypot(a.u0 - b.u, a.v0 - b.v)).toBeLessThan(0.01);
      });
    for (let t = 9 * H; t < 18 * H; t += 97) {
      const all = here(t).map((v) => now(v, t)!);
      for (let i = 0; i < all.length; i++) for (let k = i + 1; k < all.length; k++) expect(Math.hypot(all[i]!.u - all[k]!.u, all[i]!.v - all[k]!.v)).toBeGreaterThan(0.55);
    }
  });
  it('at 11:58 a hand goes up, all others turn to it, and nobody stands near', () => {
    const t = 11 * H + 58 * 60 + 8;
    const all = cast.visits.filter((v) => v.zone === 'door.homework' && now(v, t)?.how === 'stay');
    const me = all.find((v) => v.type === 'reminder')!, up = now(me, t)!;
    expect(up.say).toBe('hand_up');
    expect(now(me, t - 20)!.say).toBeUndefined();
    expect(all.length).toBeGreaterThan(7);
    for (const v of all) {
      if (v === me) continue;
      const a = now(v, t)!;
      expect(Math.hypot(a.u - up.u, a.v - up.v)).toBeGreaterThan(2);
      const to = (Math.atan2(up.v - a.v, up.u - a.u) * 180) / Math.PI;
      expect(Math.abs(((a.yaw - to + 540) % 360) - 180), v.role).toBeLessThan(1);
    }
  });
  it('have no looks of their own: every type is dealt most of the bodies', () => {
    const { looks } = json<{ looks: LookPlan[] }>('people/crowd.json');
    const by = new Map<string, Set<number>>();
    for (let who = 0; who < days.people; who++) {
      const t = days.typeOf(who);
      by.set(t, (by.get(t) ?? new Set()).add(clothesOf(looks, 20000 + who).look));
    }
    for (const [t, set] of by) expect(set.size, t).toBeGreaterThanOrEqual(looks.length * 0.7);
    dealClothes(cast.visits, looks);
    for (const type of ['couple', 'nursing', 'cs']) expect(new Set(cast.visits.filter((v) => v.type === type).map((v) => clothesOf(looks, v.dress).look)).size, type).toBeGreaterThan(5);
  });
});

describe('what they say', () => {
  const walk = (at: [number, number][], from: number, minutes: number) => {
    const life = new Life(cast, moves, null, 1857, 64);
    const speech = new Speech(talk, 1857);
    const voices: string[] = [], meters: number[] = [];
    let was = '';
    for (let i = 0; i < minutes * 3600; i++) {
      const [x, z] = at[Math.floor((i / (minutes * 3600)) * at.length)]!;
      const me = [{ x, y: 0, z }];
      life.step(1 / 60, from, me);
      speech.step(1 / 60, [life], me[0]);
      const { line, meter } = speech;
      if (meter) meters.push(meter.stop - meter.from);
      const text = line ? `${(line.actor as Actor).visit.type}: ${line.text}` : '';
      if (text && text !== was) {
        voices.push(text);
        expect(Math.hypot(line!.actor.x - x, line!.actor.z - z)).toBeLessThan(10);
      }
      was = text;
    }
    return { said: speech.said, voices, meters, most: life.actors.length };
  };
  const near = (id: string, m: [number, number]): [number, number] => markAt(file.sites[id]!, m).slice(0, 2) as [number, number];

  it('comes from both sides, and nothing twice in ten minutes', () => {
    const { said, meters } = walk([near('engineering_door', [2.8, 4])], 11, 9.9);
    expect(new Set(said).size).toBe(said.length);
    expect(said.length).toBeGreaterThan(6);
    if (meters.length) expect(Math.max(...meters)).toBeLessThanOrEqual(8);
  }, 30000);
  it('has types that react to each other all over campus', () => {
    const all = new Set<string>();
    for (const id of ['union_bench_a', 'plaza_bench', 'lawn_bench_a', 'south_bench_c', 'engineering_door', 'art_door', 'library_door', 'union_terrace_west', 'union_terrace_east', 'clark_walk', 'moorhead_door', 'classroom_door'])
      for (const h of [9.9, 11.75, 13.2, 14.8]) for (const s of walk([near(id, [1, 4])], h, 14).said) all.add(s);
    const pairs = [...all].filter((s) => s.includes('+')).sort();
    console.log(all.size, 'different, exchanges:', pairs.join(', '));
    expect(new Set(pairs.map((p) => p.replace(/-\d+$/, ''))).size).toBeGreaterThanOrEqual(8);
  }, 120000);
});
