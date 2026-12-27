import { readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import { addKit, checkInterior, checkKit } from '../../interiors/data';
import { Space } from '../../interiors/space';
import type { LookPlan } from '../clothes';
import type { TalkFile } from '../talk';
import { Days, type ScheduleFile } from './day';
import { type HangoutFile, Hangouts, checkHangouts } from './hangout';
import { Ledger } from './lesson';
import { Life } from './life';
import type { MoveFile } from './moves';
import { Wardrobe } from './wardrobe';

const json = <T>(p: string): T => JSON.parse(readFileSync(`public/data/${p}`, 'utf8')) as T;
const file = json<HangoutFile>('people/hangouts.json');
const moves = json<MoveFile>('people/moves.json');
const talk = json<TalkFile>('people/lines.json');
const looks = json<{ looks: LookPlan[] }>('people/crowd.json').looks;
const buildings = json<{ buildings: { id: string; campus?: boolean; anchor: [number, number] }[] }>('manifest.json').buildings.filter((b) => b.campus);
const days = new Days(json<ScheduleFile>('people/schedule.json'), buildings.map((b) => ({ building: b.id, x: b.anchor[0], z: b.anchor[1] })));
const shared = checkKit(json('interiors/kit.json'));
const H = 3600;
const all = new Map<string, Hangouts>();
const ledger = new Ledger();

beforeAll(async () => {
  for (const [i, [name, p]] of Object.entries(file.places).entries()) {
    const data = checkInterior(json(p.data.replace('data/', '')));
    const kit = data.kit ? addKit(shared, checkKit(json(data.kit.replace('data/', '')), data.kit), data.kit) : shared;
    const h = new Hangouts(new Space(data, kit, () => 0), file, name, days, { meters: () => 40 }, ledger, days.people + 20000 + i * 4000);
    await h.play();
    all.set(name, h);
  }
}, 120000);
const life = (h: Hangouts) => {
  const way = Object.values(h.place.ways).find((w) => w.door);
  const at = way ? h.space.frame.point(way.at[0], way.at[1]) : [0, 0];
  return new Life(h, moves, { path: () => [at[0]! + 40, at[1]!, at[0]!, at[1]!], floorAt: () => 0 }, 1857, 190, 0, 400);
};

describe('places people stay in', () => {
  it('are written without mistakes', () => {
    expect(checkHangouts(file, moves.moves, Object.keys(moves.things), Object.keys(talk.types))).toEqual([]);
  });
  it('are busy at the right hours, with a party to a place', () => {
    for (const [name, h] of all) {
      const at = (t: number) => h.visits.filter((v) => v.acts[0]!.t0 <= t && v.acts[v.acts.length - 1]!.t1 > t).length;
      console.log(name, 'visits', h.visits.length, 'acts', h.visits.reduce((n, v) => n + v.acts.length, 0), 'places', h.spots.length, 'shut', JSON.stringify(h.shut), 'at 9..21:', [9, 11, 12.2, 14, 16, 18, 19.5, 21].map((x) => at(x * H)).join(' '));
      expect(Math.max(...Array.from({ length: 60 }, (_, i) => at((7 + i / 4) * H))), name).toBeLessThan(190);
      for (const s of Object.keys(h.place.sets)) expect(h.spots.some((o) => o.set === s), `${name} ${s}`).toBe(true);
      // Two parties never have one place at a time.
      const by = new Map<string, { a: number; b: number; party: number }[]>();
      for (const v of h.visits) {
        const own = v.among.filter((o) => !o.loose);
        const m = own[0];
        if (!m || v.role === 'regular') continue;
        if (h.place.sets[v.zone.split('.')[1]!]!.play === 'browse') {
          for (const o of own) by.set(o.key, [...(by.get(o.key) ?? []), { a: o.from + 5, b: o.to, party: v.party }]);
          continue;
        }
        const sits = v.acts.filter((o) => o.how === 'stay');
        by.set(m.key, [...(by.get(m.key) ?? []), { a: v.acts.find((o) => o.how === 'down')?.t0 ?? sits[0]!.t0, b: sits[sits.length - 1]!.t1, party: v.party }]);
      }
      for (const [k, list] of by) for (const [i, p] of list.entries()) for (const q of list.slice(i + 1)) if (p.party !== q.party) expect(p.a < q.b && q.a < p.b, k).toBe(false);
    }
  });
  it('fill from the light at the west end, people far apart', () => {
    const h = all.get('library_8')!;
    const early = h.visits.filter((v) => v.zone === 'library_8.desks' && v.acts[0]!.t0 < 9.5 * H).map((v) => v.acts.find((a) => a.how === 'down')!);
    expect(early.length).toBeGreaterThan(1);
    expect(early.reduce((n, a) => n + a.u, 0) / early.length).toBeLessThan(-26);
    for (const v of h.visits) if (v.zone === 'library_8.desks') expect(v.of).toBe(1);
  });
  it('follow on from act to act', () => {
    for (const [name, h] of all)
      for (const v of h.visits)
        v.acts.forEach((a, i) => {
          expect(a.t1, `${name} ${v.zone} ${i} ${a.how}`).toBeGreaterThan(a.t0);
          expect(Number.isFinite(a.t1), `${name} ${v.zone} ${i} ${a.how}`).toBe(true);
          const b = v.acts[i - 1];
          if (b) expect(Math.abs(a.t0 - b.t1) + Math.hypot(a.u0 - b.u, a.v0 - b.v), `${name} ${v.zone} ${i} ${b.how} ${a.how}`).toBeLessThan(0.02);
        });
  });
  it('take nobody twice, and dress neighbours differently', () => {
    const busy = new Map<number, [number, number][]>();
    for (const h of all.values()) for (const v of h.visits) busy.set(v.who, [...(busy.get(v.who) ?? []), [v.acts[0]!.t0, v.acts[v.acts.length - 1]!.t1]]);
    for (const [who, list] of busy) for (const [i, a] of list.entries()) for (const b of list.slice(i + 1)) expect(a[0] < b[1] && b[0] < a[1], String(who)).toBe(false);
    const w = new Wardrobe(looks);
    for (const h of all.values()) {
      w.deal(h.visits);
      expect(Wardrobe.twins(h.visits, looks)).toBe(0);
    }
  });
  it('have people who do not walk through each other', () => {
    for (const [name, h] of all) {
      const l = life(h);
      const near: { d: number; what: string }[] = [];
      let pairs = 0;
      for (const [from, to] of [[12 * H, 12.35 * H], [18.8 * H, 19.2 * H]] as const) {
        l.step(1 / 60, from / H, []);
        const c = h.stage.center!;
        const you = [{ x: c[0], z: c[1], room: { building: h.place.building, zone: [...h.stage.zones!][0]! } }];
        for (let t = from; t < to; t += 0.1) {
          l.step(0.1, from / H + (t - from) / H, you);
          const list = l.people.filter((a) => a.act >= 0 && a.inside);
          for (let i = 0; i < list.length; i++)
            for (let k = i + 1; k < list.length; k++) {
              const [a, b] = [list[i]!, list[k]!];
              const [p, q] = [a.visit.acts[a.act]!, b.visit.acts[b.act]!];
              if (p.how === 'stay' && q.how === 'stay') continue;
              pairs++;
              const d = Math.hypot(a.x - b.x, a.z - b.z);
              if (d < 0.38) near.push({ d, what: `${a.visit.zone.split('.')[1]}:${p.how}/${b.visit.zone.split('.')[1]}:${q.how}` });
            }
        }
      }
      const kinds: Record<string, number> = {};
      for (const n of near) kinds[n.what] = (kinds[n.what] ?? 0) + 1;
      console.log(name, 'pairs', pairs, 'under 0.38 m', near.length, 'worst', Math.min(9, ...near.map((n) => n.d)).toFixed(2), JSON.stringify(Object.fromEntries(Object.entries(kinds).sort((a, b) => b[1] - a[1]).slice(0, 8))));
      expect(near.length / Math.max(1, pairs), name).toBeLessThan(0.0005);
    }
  }, 120000);
  it('sleep unless somebody can see in', () => {
    const h = all.get('union_lower')!, l = life(h), c = h.stage.center!;
    const zone = (id: string) => h.space.data.zones.findIndex((z) => z.id === id) + 1;
    const you = (id: string | null) => [{ x: c[0], z: c[1], room: id ? { building: h.place.building, zone: zone(id) } : null }];
    l.step(1 / 60, 19, you('square'));
    expect(l.awake).toBe(false);
    l.step(1 / 60, 19, you(null));
    expect(l.awake).toBe(false);
    l.step(1 / 60, 19, you('atrium'));
    expect(l.awake).toBe(true);
    expect(l.people.length).toBeGreaterThan(30);
  });
});
