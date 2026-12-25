/**
 * Does knowing the campus change the result? Plays many days with every simulated player and prints the grades.
 *
 *   npx tsx labs/game-passing-period/tools/sweep.ts [days=40] [first=2026-12-24]
 */
import { readFileSync } from 'node:fs';
import type { DoorLink, WalkGraph } from '../../../shared/types';
import { buildWorld, checkManifest } from '../../../src/app/world';
import { BOTS, playDay } from '../bots';
import { resolveCampus } from '../campus';
import { RULES, daySchedule, secondsFor, shiftKey } from '../day';
import { Nav, PathGraph } from '../nav';
import { type LegResult, reportOf } from '../round';

const root = new URL('../../../', import.meta.url);
const json = (p: string) => JSON.parse(readFileSync(new URL(p, root), 'utf8'));
const { manifest } = checkManifest(json('public/data/manifest.json'));
const world = buildWorld(manifest, null);
const campus = resolveCampus(manifest, world.collision, json('public/data/nav/doors.json') as DoorLink[]);
const nav = new Nav(world.collision);
const graph = new PathGraph(json('public/data/nav/walk.json') as WalkGraph, nav);
const days = Number(process.argv[2] ?? 40);
const first = process.argv[3] ?? '2026-12-24';

const pct = (v: number) => `${Math.round(v * 100)}%`;
const mean = (a: number[]) => a.reduce((x, y) => x + y, 0) / Math.max(1, a.length);
console.log(`${days} days from ${first}. ${RULES.passing} campus minutes = ${RULES.passing * RULES.minute} s.`);
console.log('player    GPA mean / worst day   on time by class            on time   missed   min to spare   route vs shortest   seconds used by class');
for (const kind of BOTS) {
  const legs: LegResult[][] = [[], [], [], [], []];
  const reports = [];
  const off: number[] = [];
  for (let i = 0; i < days; i++) {
    const day = daySchedule(shiftKey(first, i));
    const round = playDay(day, kind, world, campus, nav, graph);
    if (round.phase !== 'over') console.warn(`! ${kind} never finished ${day.key}`);
    round.results.forEach((r, k) => legs[k]!.push(r));
    reports.push(reportOf(round.results));
    if (kind === 'regular') round.results.forEach((r, k) => off.push((RULES.passing - r.spare) * RULES.minute - secondsFor(day.meters[k]!, r.row.floor)));
  }
  const all = legs.flat();
  console.log(
    kind.padEnd(10) +
      `${mean(reports.map((r) => r.gpa)).toFixed(2)} / ${Math.min(...reports.map((r) => r.gpa)).toFixed(2)}`.padEnd(23) +
      legs.map((l) => pct(mean(l.map((r) => Number(r.spare >= 0)))).padStart(5)).join('') +
      `   ${pct(mean(all.map((r) => Number(r.spare >= 0)))).padStart(5)}` +
      `   ${pct(mean(all.map((r) => Number(r.missed)))).padStart(6)}` +
      `   ${mean(reports.map((r) => r.spare)).toFixed(1).padStart(10)}` +
      `   ${mean(all.map((r) => r.meters / r.best)).toFixed(2).padStart(14)}` +
      `           ${legs.map((l) => mean(l.map((r) => (RULES.passing - r.spare) * RULES.minute)).toFixed(0).padStart(3)).join(' ')}`,
  );
  if (off.length) console.log(`          (planned time was off by ${mean(off).toFixed(1)} s on average, ${Math.max(...off).toFixed(1)} s at worst)`);
}
