/** The promises the game makes, checked with the real rules, the real walls and the real player step. */
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { DoorLink, WalkGraph } from '../../shared/types';
import { buildWorld, checkManifest } from '../../src/app/world';
import { createWorldQuery } from '../../src/player/query';
import { PLAYER } from '../../src/player/state';
import { type BotKind, playDay } from './bots';
import { ARRIVALS, STANDS, resolveCampus } from './campus';
import { Crowd, crowdRoutes } from './crowd';
import { RULES, RUN, WALK, daySchedule, gradeFor, seeded, shiftKey, todayKey } from './day';
import { Nav, PathGraph } from './nav';
import { Round, reportOf } from './round';

const json = (p: string) => JSON.parse(readFileSync(new URL(`../../public/data/${p}`, import.meta.url), 'utf8'));
const { manifest } = checkManifest(json('manifest.json'));
const world = buildWorld(manifest, null);
const campus = resolveCampus(manifest, world.collision, json('nav/doors.json') as DoorLink[]);
const nav = new Nav(world.collision);
const graph = new PathGraph(json('nav/walk.json') as WalkGraph, nav);
const DAYS = ['2026-12-24', '2027-02-01'];
const play = (key: string, kind: BotKind) => playDay(daySchedule(key), kind, world, campus, nav, graph);

describe('the schedule', () => {
  it('is the same for everyone on the same day, and changes from day to day', () => {
    const year = Array.from({ length: 365 }, (_, i) => daySchedule(shiftKey('2026-12-24', i)));
    expect(daySchedule('2026-12-24')).toEqual(year[0]);
    // A handful of days in a year look like another one; two in a row never do.
    expect(new Set(year.map((d) => JSON.stringify(d.classes))).size).toBeGreaterThan(340);
    year.slice(1).forEach((d, i) => expect(d.classes).not.toEqual(year[i]!.classes));
    // Written down once: if this line has to change, everybody's day has changed.
    expect(year[0]!.classes.map((c) => `${c.code} ${c.room}`)).toMatchInlineSnapshot(`
      [
        "WSQ 109",
        "SPXC 152",
        "MH 424",
        "CCB 102",
        "ISB 536",
      ]
    `);
    for (const d of year) {
      expect(d.classes.map((c) => c.start)).toEqual([540, 630, 720, 810, 900]);
      expect(new Set(d.classes.map((c) => c.code)).size).toBe(5);
    }
  });

  it('knows what day it is in San José, not where the player sits', () => {
    expect(todayKey(new Date('2026-12-25T07:30:00Z'))).toBe('2026-12-24');
    expect(todayKey(new Date('2026-12-25T08:30:00Z'))).toBe('2026-12-25');
  });

  it('is planned with the speeds the player really has', () => {
    expect([WALK, RUN]).toEqual([PLAYER.walkSpeed, PLAYER.runSpeed]);
  });
});

describe('the campus', () => {
  it('has every building and every door where the map data puts them', () => {
    expect(campus.problems).toEqual([]);
    expect(campus.doors.length).toBeGreaterThan(45);
    for (const d of campus.doors) expect(world.collision.isFree(d.outX, d.outZ, PLAYER.radius), `${d.code} door ${d.index} is blocked`).toBe(true);
    const reach = nav.flood(ARRIVALS[0]!.at);
    for (const p of [...STANDS, ...ARRIVALS]) {
      expect(world.collision.isFree(p.at[0], p.at[1], 0.5), `something stands at ${p.at}`).toBe(true);
      expect(Number.isFinite(reach(p.at)), `nobody gets to ${p.at}`).toBe(true);
    }
  });

  it('is as far from door to door as the schedule was planned with', () => {
    for (const key of DAYS) {
      const day = daySchedule(key);
      const first = new Round(day, campus, nav).shortest().length;
      expect(Math.abs(first - day.meters[0]!), 'distances moved: run npx tsx labs/game-passing-period/tools/legs.ts').toBeLessThan(10 + first * 0.1);
    }
  });
});

describe('a day', () => {
  const good = DAYS.map((k) => play(k, 'regular'));

  it('can be done perfectly by somebody who knows the way, with less and less time to spare', () => {
    for (const r of good) {
      expect(r.phase).toBe('over');
      expect(r.results.map((l) => l.letter)).toEqual(['A+', 'A+', 'A+', 'A+', 'A+']);
      const spare = r.results.map((l) => l.spare * RULES.minute);
      expect(spare[4]!, 'seconds left at the last class').toBeGreaterThan(5);
      expect(spare[4]!).toBeLessThan(spare[0]!);
    }
  });

  it('goes worse for somebody who sticks to the paths, and worst for somebody who walks', () => {
    DAYS.forEach((key, i) => {
      const best = reportOf(good[i]!.results);
      const paths = reportOf(play(key, 'pavement').results);
      const slow = reportOf(play(key, 'stroller').results);
      expect(paths.meters).toBeGreaterThan(best.meters * 1.05);
      expect(paths.spare).toBeLessThan(best.spare);
      expect(slow.gpa).toBeLessThan(paths.gpa);
      expect(slow.onTime).toBeLessThan(3);
    });
  });

  it('comes out the same every time', () => {
    expect(reportOf(play(DAYS[0]!, 'regular').results)).toEqual(reportOf(good[0]!.results));
  });

  it('grades by the minute', () => {
    expect(gradeFor(3, true).letter).toBe('A+');
    expect(gradeFor(0, false)).toEqual({ letter: 'A', points: 4 });
    expect(gradeFor(-0.2, true).points).toBe(3.7);
    expect(gradeFor(-9.5, false).points).toBe(0.7);
  });
});

describe('the class-change crowd', () => {
  it('is plain data, seeded, and mostly gone by the bell', () => {
    const routes = crowdRoutes(campus, graph, seeded('everyone else'), 120);
    const run = () => {
      const crowd = new Crowd(60, createWorldQuery(world), routes);
      crowd.begin([[0, 0]], null, seeded('crowd'));
      const counts: number[] = [];
      for (let tick = 0; tick <= 75 * 60; tick++) {
        if (tick % (5 * 60) === 0) counts.push(crowd.walkers.filter((w) => w.visible).length);
        crowd.step(1 / 60, 1e4, 1e4, 0, 0);
      }
      return { counts, walkers: JSON.parse(JSON.stringify(crowd.walkers)) };
    };
    const a = run();
    expect(routes.length).toBeGreaterThan(20);
    expect(a).toEqual(run());
    const at = (seconds: number) => a.counts[seconds / 5]!;
    expect(at(5)).toBeGreaterThan(30);
    expect(at(40)).toBeLessThan(at(5) * 0.8);
    expect(at(65)).toBeLessThan(at(5) * 0.25);
  });
});
