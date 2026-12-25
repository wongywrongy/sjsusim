/**
 * Search for a great line: which lamps to aim at, in which order. The shortest line is not the fastest (tight turns
 * cost flow), so nothing is estimated: every candidate is really ridden by the good rider. It starts from the best
 * lines newcomers stumble into and improves them by small changes. Prints the list to paste into core/line.ts.
 *
 *   npx tsx labs/game-dusk-run/tools/plan.ts [--seeds 60] [--steps 260] [--from]      --from: start at the current line
 */
import { FIXED_DT } from '../../../src/player/state';
import { type BotId, createBot, seeded } from '../core/bots';
import { GOOD_LINE } from '../core/line';
import { type Run, createRun, stepRun } from '../core/rules';
import { loadCampus } from './load';
import type { XZ } from '../../../shared/types';

const arg = (name: string, fallback: number) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? Number(process.argv[i + 1]) : fallback;
};
const { world, field } = loadCampus();
const L = field.lamps;
const at = (i: number): XZ => [Math.round(L[i]!.x), Math.round(L[i]!.z)];

function ride(id: BotId, seed: number, line?: XZ[], limit = 420): Run {
  const r = createRun(field, world.groundAt);
  const bot = createBot(id, field, world, seed, line);
  for (let i = 0; i < limit * 60 && r.done < 0; i++) {
    stepRun(r, bot.command(r, FIXED_DT), world, field, FIXED_DT);
    // A broken line is not a great line: stop as soon as the light dies.
    if (id === 'good' && r.time > 1 && r.light <= 0) break;
  }
  return r;
}

const starts: { line: number[]; time: number }[] = [];
const consider = (order: number[], limit: number) => {
  const r = ride('good', 1, order.map(at), limit);
  if (r.done > 0) starts.push({ line: order, time: r.done });
};
if (process.argv.includes('--from'))
  consider(GOOD_LINE.map(([x, z]) => L.reduce((b, l, i) => (Math.hypot(l.x - x, l.z - z) < Math.hypot(L[b]!.x - x, L[b]!.z - z) ? i : b), 0)), 420);
for (let s = 1; s <= arg('seeds', 60); s++) {
  const r = ride('newcomer', s);
  if (r.done > 0) consider(r.order.filter((i) => !L[i]!.osm), 300);
}
starts.sort((a, b) => a.time - b.time);
console.log(`unbroken starts: ${starts.length}, best ${starts.slice(0, 5).map((s) => s.time.toFixed(1)).join(', ')} s`);

const rnd = seeded(11);
const pick = (n: number) => Math.floor(rnd() * n);
const finals = starts.slice(0, 2).map((start) => {
  let { line, time } = start;
  for (let k = 0; k < arg('steps', 260); k++) {
    const next = [...line];
    const m = rnd();
    if (m < 0.5) next.splice(pick(next.length), 1 + pick(3));
    else if (m < 0.65) {
      const a = pick(next.length);
      const b = Math.min(next.length, a + 2 + pick(14));
      next.splice(a, b - a, ...next.slice(a, b).reverse());
    } else if (m < 0.85) {
      const part = next.splice(pick(next.length), 1 + pick(10));
      if (rnd() < 0.5) part.reverse();
      next.splice(pick(next.length + 1), 0, ...part);
    } else {
      // Add a lamp next to one close by.
      const j = pick(next.length);
      const near = L.map((l, i) => i).filter((i) => !L[i]!.osm && !next.includes(i) && Math.hypot(L[i]!.x - L[next[j]!]!.x, L[i]!.z - L[next[j]!]!.z) < 40);
      if (!near.length) continue;
      next.splice(j + pick(2), 0, near[pick(near.length)]!);
    }
    const r = ride('good', 1, next.map(at), time);
    if (r.done > 0 && r.done < time) {
      line = next;
      time = r.done;
    }
  }
  console.log(`${start.time.toFixed(1)} s -> ${time.toFixed(1)} s with ${line.length} lamps aimed at`);
  return { line, time };
});
const best = finals.sort((a, b) => a.time - b.time)[0];
if (best) console.log(`export const GOOD_LINE: XZ[] = ${JSON.stringify(best.line.map(at))};`);
