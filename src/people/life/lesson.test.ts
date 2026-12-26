import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import { checkInterior, checkKit } from '../../interiors/data';
import { Space } from '../../interiors/space';
import type { TalkFile } from '../talk';
import { Days, type ScheduleFile } from './day';
import { type ClassFile, Ledger, Lessons, checkClasses } from './lesson';
import { Life } from './life';
import type { MoveFile } from './moves';

const json = <T>(p: string): T => JSON.parse(readFileSync(`public/data/${p}`, 'utf8')) as T;
const file = json<ClassFile>('people/classes.json');
const moves = json<MoveFile>('people/moves.json');
const schedule = json<ScheduleFile>('people/schedule.json');
const talk = json<TalkFile>('people/lines.json');
const buildings = json<{ buildings: { id: string; campus?: boolean; anchor: [number, number] }[] }>('manifest.json').buildings.filter((b) => b.campus);
const days = new Days(schedule, buildings.map((b) => ({ building: b.id, x: b.anchor[0], z: b.anchor[1] })));
const kit = checkKit(json('interiors/kit.json'));
const H = 3600;
const CLARK = file.buildings.findIndex((b) => b.building === 'w411542659');
/** Outside everybody comes along one line to the door. */
const trails = (l: Lessons) => {
  const d = l.space.data.doors.find((o) => o.id === l.entry.door)!, m = [(d.a[0] + d.b[0]) / 2, (d.a[1] + d.b[1]) / 2] as const;
  return { path: () => [...l.space.frame.point(m[0], m[1] - 60), ...l.space.frame.point(m[0], m[1])], floorAt: () => 0 };
};
const make = async (i = CLARK) => {
  const b = file.buildings[i]!;
  const l = new Lessons(new Space(checkInterior(json(b.data.replace('data/', ''))), kit, () => 0), file, b, days, { meters: () => 60 }, new Ledger(), days.people + 10000 + i * 100);
  await l.play();
  return l;
};
let clark: Lessons;
beforeAll(async () => void (clark = await make()));

describe('classes', () => {
  it('are written without mistakes', () => {
    expect(checkClasses(file, moves.moves, Object.keys(moves.things), Object.keys(talk.types))).toEqual([]);
    for (const b of file.buildings) expect(existsSync(`public/${b.data}`), b.data).toBe(true);
    expect(new Set(file.buildings.map((b) => b.building)).size).toBe(file.buildings.length);
  });
  it('are held in every building with rooms for them: two rooms, thirty chairs each, all of them can be reached', async () => {
    for (let i = 0; i < file.buildings.length; i++) {
      const l = i === CLARK ? clark : await make(i);
      expect(l.rooms.map((r) => r.desks.length), l.entry.data).toEqual([30, 30]);
      expect(l.lessons.filter((o) => !o.free).length, l.entry.data).toBeGreaterThan(5);
      for (const v of l.visits) for (const a of v.acts) if (a.how === 'walk') expect(a.t1 - a.t0, `${l.entry.data} ${v.role}`).toBeLessThan(120);
    }
  }, 60000);
  it('follow on from act to act, one person at a time in a chair', () => {
    for (const v of clark.visits)
      v.acts.forEach((a, i) => {
        expect(a.t1, `${v.role} ${i} ${a.how}`).toBeGreaterThan(a.t0);
        const b = v.acts[i - 1];
        if (b) expect(Math.abs(a.t0 - b.t1) + Math.hypot(a.u0 - b.u, a.v0 - b.v), `${v.role} ${i} ${b.how} ${a.how}`).toBeLessThan(0.01);
      });
    const chairs = new Map<string, [number, number][]>();
    for (const v of clark.visits) {
      const s = v.acts.filter((a) => a.seat);
      if (!s.length) continue;
      const k = `${s[1]!.u},${s[1]!.v}`, list = chairs.get(k) ?? [];
      const [a, b] = [s[0]!.t0, s[s.length - 1]!.t1];
      for (const [c, d] of list) expect(a >= d || b <= c, k).toBe(true);
      chairs.set(k, [...list, [a, b]]);
    }
  });
  it('fill in the last minutes, and are empty before the next one', () => {
    const inside = (t: number) => clark.visits.filter((v) => v.role !== 'lunch' && v.acts.some((a) => a.seat && a.t0 <= t && a.t1 > t)).length;
    for (const l of clark.lessons.filter((o) => !o.free && o.room === clark.lessons.find((q) => !q.free)!.room)) {
      const t = l.start;
      expect(inside(t - 8.7 * 60)).toBeLessThan(4);
      expect(inside(t + 5 * 60)).toBeGreaterThan(l.people - 1);
      expect(inside(l.end + 5.5 * 60)).toBe(0);
    }
  });
  it('nobody walks through anybody, in or out', () => {
    let worst = Infinity, where = '', close = 0, n = 0;
    for (const h of [10.5, 12]) for (const from of [h * H - 480, h * H + 75 * 60 - 5]) {
      const life = new Life(clark, moves, trails(clark), schedule.seed);
      const [x, z] = clark.stage.center!;
      for (let i = 0; i < 60 * 500; i++) {
        life.step(1 / 60, from / H, [{ x, z }]);
        if (i % 6) continue;
        const l = life.people;
        for (let a = 0; a < l.length; a++) for (let b = a + 1; b < l.length; b++) {
          const [p, q] = [l[a]!, l[b]!];
          if (p.act < 0 || q.act < 0 || p.seen < 0.5 || q.seen < 0.5 || !p.inside || !q.inside) continue;
          const [hp, hq] = [p.visit.acts[p.act]!.how, q.visit.acts[q.act]!.how];
          if (hp !== 'walk' && hq !== 'walk') continue;
          const d = Math.hypot(p.x - q.x, p.z - q.z);
          n++;
          if (d < 0.45) close++;
          if (d < worst) [worst, where] = [d, `${hp} ${hq} ${p.visit.role} ${q.visit.role} at ${clark.space.frame.grid(p.x, p.z).map((o) => o.toFixed(2))} ${(life.now / H).toFixed(4)}`];
        }
      }
    }
    expect(n).toBeGreaterThan(20000);
    expect(worst, `${where}, ${close} of ${n}`).toBeGreaterThan(0.38);
  }, 120000);
  it('turn their heads to a player who walks in', () => {
    const l = clark.lessons.find((o) => !o.free && o.people > 12)!, room = clark.rooms[l.room]!;
    const life = new Life(clark, moves, null, schedule.seed);
    const [x, z] = clark.space.frame.point(room.door[0], room.door[1] - 1.2), y = clark.space.data.rooms[0]!.lo;
    const t = l.start + 1800;
    for (let i = 0; i < 60; i++) life.step(1 / 60, t / H, [{ x, y, z } as { x: number; z: number }]);
    expect(life.people.filter((a) => a.gaze).length).toBe(0);
    const [x1, z1] = clark.space.frame.point(room.door[0], room.door[1] + 0.8);
    for (let i = 0; i < 60; i++) life.step(1 / 60, t / H, [{ x: x1, y, z: z1 } as { x: number; z: number }]);
    expect(life.people.filter((a) => a.gaze).length).toBeGreaterThan(l.people * 0.8);
    for (let i = 0; i < 60 * 6; i++) life.step(1 / 60, t / H, [{ x: x1, y, z: z1 } as { x: number; z: number }]);
    expect(life.people.filter((a) => a.gaze).length).toBe(0);
  });
});
