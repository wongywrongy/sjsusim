import { readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import { addKit, checkInterior, checkKit } from '../../interiors/data';
import { Space } from '../../interiors/space';
import { type Block, Days, type ScheduleFile } from './day';
import { Life } from './life';
import type { MoveFile } from './moves';
import { type Act, Scene } from './scene';
import { type ZoneFile, checkZones } from './zones';
import { type LookPlan, clothesOf, dealClothes } from '../clothes';

const json = <T>(p: string): T => JSON.parse(readFileSync(`public/data/${p}`, 'utf8')) as T;
const zones = json<ZoneFile>('people/zones.json');
const moves = json<MoveFile>('people/moves.json');
const schedule = json<ScheduleFile>('people/schedule.json');
const buildings = json<{ buildings: { id: string; campus?: boolean; anchor: [number, number] }[] }>('manifest.json').buildings.filter((b) => b.campus);
const places = buildings.map((b) => ({ building: b.id, x: b.anchor[0], z: b.anchor[1] }));
const days = new Days(schedule, places);
const [id, place] = Object.entries(zones.places)[0]!;
const data = checkInterior(json(place.data.replace('data/', '')));
const kit = addKit(checkKit(json('interiors/kit.json')), checkKit(json(data.kit!.replace('data/', ''))), data.kit!);
const make = async () => {
  const s = new Scene(new Space(data, kit, () => 0), zones, id, days, null);
  await s.play();
  return s;
};
const H = 3600;
let scene: Scene;
beforeAll(async () => void (scene = await make()));

describe('the day everybody has', () => {
  it('is in order, without holes that go backward', () => {
    for (let who = 0; who < 800; who++) {
      const plan = days.plan(who);
      plan.forEach((b: Block, i) => {
        expect(b.to).toBeGreaterThanOrEqual(b.from);
        if (i) expect(b.from).toBeGreaterThanOrEqual(plan[i - 1]!.to - 1e-6);
      });
    }
  });
  it('answers for any time in any order, always the same', () => {
    const ask = (who: number, t: number) => JSON.stringify(new Days(schedule, places).at(who, t));
    const later = days.at(17, 15 * H);
    expect(ask(17, 12.2 * H)).toBe(JSON.stringify(days.at(17, 12.2 * H)));
    expect(days.at(17, 15 * H)).toEqual(later);
  });
  it('gives a type that says nothing about looks', () => expect(new Set(Array.from({ length: 400 }, (_, i) => days.typeOf(i))).size).toBeGreaterThan(5));
});

describe('zones', () => {
  it('are written without mistakes', () => {
    expect(checkZones(zones, Object.keys(moves.moves))).toEqual([]);
    const things = zones.zones.flatMap((z) => Object.keys(z.gives ?? {}));
    for (const t of things) expect(moves.things[t], t).toBeDefined();
    for (const m of ['walk', 'stand', 'sit', 'take', ...Object.values(moves.things).flatMap((t) => [t.walk ?? 'walk', t.stand ?? 'stand'])]) expect(moves.moves[m], m).toBeDefined();
  });
  it('need no code: a new one is only data', async () => {
    const more = structuredClone(zones);
    more.zones.push({ id: 'test.stare', place: id, for: ['hang'], hours: [9, 18], every: [20, 21], roles: { one: { count: 1, steps: [{ do: 'go', to: { service: 'microwave' } }, { do: 'stay', seconds: [60, 90], moves: { arms_folded: 1 } }] } } });
    const s = new Scene(new Space(data, kit, () => 0), more, id, days, null);
    await s.play();
    expect(s.visits.filter((v) => v.zone === 'test.stare').length).toBeGreaterThan(10);
  });
});

const now = (acts: Act[], t: number) => acts.find((a) => a.t0 <= t && a.t1 > t);
describe('lines', () => {
  const inLine = (t: number, s = scene) => s.visits.flatMap((v) => (now(v.acts, t)?.say === 'line' ? [{ v, a: now(v.acts, t)! }] : []));
  it('are there at noon, not in the morning, and no longer than allowed', () => {
    expect(inLine(11.92 * H).length).toBeGreaterThan(30);
    expect(inLine(9.8 * H).length).toBeLessThan(6);
    expect(scene.count.longest).toBeLessThanOrEqual(zones.kinds.food_line!.most!);
  });
  it('have one person per place, at any time', () => {
    for (let t = 11.7 * H; t < 12.6 * H; t += 7) {
      const at = scene.visits.flatMap((v) => {
        const a = now(v.acts, t);
        return a?.how === 'stay' ? [[a.u, a.v] as const] : [];
      });
      for (let i = 0; i < at.length; i++) for (let k = i + 1; k < at.length; k++) if (Math.hypot(at[i]![0] - at[k]![0], at[i]![1] - at[k]![1]) < 0.4) throw new Error(`two at ${at[i]} and ${at[k]}, ${(t / H).toFixed(3)} h`);
    }
  });
  it('end: everybody is served or gives up, and goes home', () => {
    for (const v of scene.visits) {
      expect(v.end, `${v.zone} ${v.who}`).not.toBe('going');
      if (v.role !== 'guest') continue;
      expect(v.acts[v.acts.length - 1]!.how).toBe('walk');
      for (const a of v.acts) if (a.say === 'line') expect(a.t1 - a.t0).toBeLessThan(15 * 60);
    }
    expect(scene.count.served).toBeGreaterThan(800);
  });
  it('acts follow each other in time and place', () => {
    for (const v of scene.visits)
      v.acts.forEach((a, i) => {
        expect(a.t1).toBeGreaterThanOrEqual(a.t0);
        const b = v.acts[i - 1];
        if (!b) return;
        expect(Math.abs(a.t0 - b.t1)).toBeLessThan(1e-6);
        expect(Math.hypot(a.u0 - b.u, a.v0 - b.v), `${v.zone} ${i} ${b.how} ${a.how}`).toBeLessThan(0.01);
      });
  });
});

describe('clothes', () => {
  it('are not the same on two people in one line or at one table, and stay on all day', () => {
    const { looks } = json<{ looks: LookPlan[] }>('people/crowd.json');
    dealClothes(scene.visits, looks);
    const mine = new Map<number, number>();
    for (const v of scene.visits) expect(mine.get(v.who) ?? v.dress).toBe((mine.set(v.who, v.dress), v.dress));
    let twins = 0, met = 0, seen = 0, across = 0, faces = 0;
    const fresh = new Set(looks.flatMap((l, i) => (l.next ? [i] : [])));
    for (let t = 11.7 * H; t < 13 * H; t += 60) {
      const worn = scene.visits.flatMap((v) => v.among.filter((a) => a.from <= t && a.to > t).map((a) => {
        const { look, tints } = clothesOf(looks, v.dress, v.wear);
        return { loose: !!a.loose, face: fresh.has(look) ? `${a.key} ${look} ${tints.top}` : null, as: `${a.key} ${look} ${tints.top} ${tints.bottom}` };
      }));
      const near = worn.filter((w) => !w.loose).map((w) => w.as), far = worn.filter((w) => w.loose).map((w) => w.as);
      // In the new look nobody has the same face and the same hoodie as somebody beside them.
      const known = worn.flatMap((w) => (!w.loose && w.face ? [w.face] : []));
      faces += known.length - new Set(known).size;
      met += near.length;
      twins += near.length - new Set(near).size;
      seen += far.length;
      across += far.length - new Set(far).size;
    }
    expect(met).toBeGreaterThan(4000);
    expect(twins).toBe(0);
    expect(faces).toBe(0);
    // In two different lines it happens: there are more people than outfits. But seldom.
    expect(across / seen).toBeLessThan(0.1);
  });
});

describe('the room', () => {
  const player = [{ x: 190, y: 0, z: -120 }];
  const life = (s = scene) => new Life(s, moves, null, schedule.seed);
  it('is the same after a jump as after waiting, person by person', () => {
    const waited = life(), jumped = life();
    waited.step(1 / 60, 12, player);
    for (let i = 0; i < 60 * 600; i++) waited.step(1 / 60, 12, []);
    jumped.step(1 / 60, waited.now / H, player);
    waited.step(1 / 60, 12, player);
    const by = (l: Life) => new Map(l.people.map((a) => [a.visit.id, a]));
    const [a, b] = [by(waited), by(jumped)];
    expect([...a.keys()].sort()).toEqual([...b.keys()].sort());
    let far = 0;
    for (const [k, p] of a) if (Math.hypot(p.x - b.get(k)!.x, p.z - b.get(k)!.z) > 0.6) far++;
    expect(far).toBeLessThanOrEqual(2);
  }, 30000);
  it('plays the same twice', async () => {
    const [a, b] = [life(), life(await make())];
    for (let i = 0; i < 900; i++) for (const l of [a, b]) l.step(1 / 60, 11.9, player);
    expect(a.save()).toBe(b.save());
  }, 30000);
  it('moves nobody faster than people walk', () => {
    const l = life();
    l.step(1 / 60, 11.85, player);
    let worst = 0;
    for (let i = 0; i < 60 * 60; i++) {
      l.step(1 / 60, 11.85, player);
      for (const a of l.people) if (a.visit.acts[a.act]!.t0 < l.now - 0.1) worst = Math.max(worst, Math.hypot(a.x - a.px, a.z - a.pz) * 60);
    }
    expect(worst).toBeLessThan(2.6);
  }, 30000);
});
