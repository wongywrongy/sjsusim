import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { RoadGraph } from '../../../shared/types';
import { Days, type ScheduleFile, line } from '../../people/life/day';
import type { GarageData } from '../files';
import { EXTRA, Plan, type TrafficFile, commuters } from './plan';
import { type BayTable, Ways, sizeOf } from './ways';

const json = <T>(f: string) => JSON.parse(readFileSync(f, 'utf8')) as T;
const file = json<TrafficFile>('public/data/garage/traffic.json');
const garage = json<GarageData>('public/data/garage/south.json');
const ways = new Ways(garage, json<RoadGraph>('public/data/nav/roads.json'), file.streets, json<BayTable>('public/data/garage/south-bays.json'));
const schedule = json<ScheduleFile>('public/data/people/schedule.json');
const places = json<{ building: string; x: number; z: number }[]>('public/data/nav/doors.json').filter((d) => d.building);
const days = new Days(schedule, places);

describe('the day of a garage', () => {
  const from = performance.now();
  const people = commuters(days, garage.building, file.seed), plan = new Plan(file, ways, people, schedule.classes);
  const ms = performance.now() - from;

  it('follows the curve', () => {
    const rows: string[] = [];
    let off = 0;
    for (let h = 0; h < 24; h += 0.5) {
      const now = plan.at(h * 3600), want = line(file.full, h), by = garage.levels.map((_, k) => now.filter((s) => ways.bays[s.bay]!.level === k).length);
      rows.push(`${h} ${(now.length / ways.bays.length).toFixed(3)} for ${want.toFixed(3)}  ${by.join(' ')}`);
      off = Math.max(off, Math.abs(now.length / ways.bays.length - want));
      // lower floors first
      if (now.length > 400 && now.length < 1700) expect(by[0]!).toBeGreaterThan(by[3]!);
    }
    console.log(ms.toFixed(0), 'ms', people.length, 'from campus,', plan.stays.length, 'cars,', plan.still.length, 'still\n' + rows.join('\n'));
    expect(off).toBeLessThan(0.05);
  });

  it('gives everybody a bay of their own that their car gets into', () => {
    const last = new Map<number, number>(), who = new Set<number>();
    for (const s of plan.stays) {
      expect(s.from - (last.get(s.bay) ?? -1e9), s.id).toBeGreaterThan(200);
      last.set(s.bay, s.to);
      expect(s.to, s.id).toBeGreaterThan(s.from);
      expect(ways.takes(ways.bays[s.bay]!, sizeOf(s.type)), s.id).toBe(true);
      expect(who.has(s.who)).toBe(false);
      who.add(s.who);
    }
    // those from the campus come when their day says so
    expect(plan.stays.filter((s) => s.who < EXTRA).length).toBeGreaterThan(people.length * 0.95);
  });

  it('is the same every time', () => {
    expect(new Plan(file, ways, people, schedule.classes).stays).toEqual(plan.stays);
  });
});
