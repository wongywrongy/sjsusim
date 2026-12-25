/**
 * Tuning by simulation: every rider on the real campus, many seeds, one table.
 *
 *   npx tsx labs/game-dusk-run/tools/simulate.ts [--seeds 24] [--max 720] [--trace out.json] [--set life=8,cruise=9]
 */
import { writeFileSync } from 'node:fs';
import { FIXED_DT } from '../../../src/player/state';
import { type BotId, createBot } from '../core/bots';
import { type Run, TUNE, createRun, stepRun } from '../core/rules';
import { loadCampus } from './load';

const arg = (name: string, fallback: string) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1]! : fallback;
};
const seeds = Number(arg('seeds', '24'));
const maxTime = Number(arg('max', '720'));
for (const pair of arg('set', '').split(',').filter(Boolean)) {
  const [k, v] = pair.split('=');
  if (!(k! in TUNE)) throw new Error(`no tunable called ${k}`);
  (TUNE as Record<string, number>)[k!] = Number(v);
}

const { world, field } = loadCampus();

export interface Outcome {
  run: Run;
  joinTimes: number[];
  track: number[];
  outs: number;
}

export function play(id: BotId, seed: number): Outcome {
  const r = createRun(field, world.groundAt);
  const bot = createBot(id, field, world, seed);
  const joinTimes: number[] = [];
  const track: number[] = [];
  let outs = 0;
  for (let i = 0; i < maxTime * 60 && r.done < 0; i++) {
    for (const e of stepRun(r, bot.command(r, FIXED_DT), world, field, FIXED_DT)) {
      if (e.type === 'join') joinTimes.push(r.time);
      if (e.type === 'out') outs++;
    }
    if (i % 12 === 0) track.push(Math.round(r.x * 10) / 10, Math.round(r.z * 10) / 10, r.light > 0 ? r.line : -1);
  }
  return { run: r, joinTimes, track, outs };
}

const mmss = (t: number) => (t < 0 || !Number.isFinite(t) ? '  -  ' : `${Math.floor(t / 60)}:${String(Math.round(t % 60)).padStart(2, '0')}`);
const mid = (v: number[]) => {
  const s = [...v].sort((a, b) => a - b);
  return s.length ? s[Math.floor(s.length / 2)]! : NaN;
};

const traces: Record<string, unknown> = {};
console.log(`${field.lamps.length} lamps, ${field.quarters.length} quarters, limit ${mmss(maxTime)}`);
console.log('rider     finished   time: best  median  worst   lines  lamps lit   avg m/s  dark s  bumps  ridden m   quarters at 2:00 4:00 6:00');
for (const id of ['good', 'lazy', 'newcomer', 'wander'] as BotId[]) {
  const n = id === 'good' || id === 'lazy' ? 1 : seeds;
  const all = Array.from({ length: n }, (_, s) => play(id, s + 1));
  const fin = all.filter((o) => o.run.done >= 0).map((o) => o.run.done);
  const at = (t: number) => mid(all.map((o) => o.joinTimes.filter((j) => j <= t).length));
  console.log(
    `${id.padEnd(9)} ${`${fin.length}/${n}`.padStart(7)}   ${mmss(Math.min(...fin)).padStart(9)}  ${mmss(mid(all.map((o) => (o.run.done < 0 ? Infinity : o.run.done)))).padStart(6)}  ${mmss(Math.max(...fin)).padStart(5)}` +
      `   ${String(mid(all.map((o) => o.run.line + 1))).padStart(5)}  ${`${mid(all.map((o) => o.run.order.length))}/${field.lamps.length}`.padStart(9)}  ${(mid(all.map((o) => o.run.distance / o.run.time)) || 0).toFixed(1).padStart(7)}` +
      `  ${mid(all.map((o) => o.run.darkTime)).toFixed(0).padStart(6)}  ${String(mid(all.map((o) => o.run.bumps))).padStart(5)}  ${mid(all.map((o) => o.run.distance)).toFixed(0).padStart(8)}   ${at(120)} ${at(240)} ${at(360)} of ${field.quarters.length}`,
  );
  const show = all[0]!;
  traces[id] = { track: show.track, lit: show.run.lit, done: show.run.done };
  if (n === 1) {
    const sleeping = field.quarters.filter((q) => show.run.wokeAt[q]! < 0).map((q) => `${field.blocks[q]!.name} ${show.run.count[q]}/${field.blocks[q]!.need}`);
    console.log(`          joined at ${show.joinTimes.map(mmss).join(' ')}${sleeping.length ? `   still dark: ${sleeping.join(', ')}` : ''}`);
  }
}
const out = arg('trace', '');
if (out) writeFileSync(out, JSON.stringify(traces));
