#!/usr/bin/env node
// What the game costs at medium, against tools/assets/budgets.json: runs the streaming track's measure-sum.mjs on the build
// (12 viewpoints, a spot inside each big interior, one stop at every hand-made model) and puts its table into the report.
//   node tools/qa/cost.mjs --site DIR [--out DIR] [--quality medium]
import { copyFileSync, existsSync, mkdirSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { run } from './lib/build.mjs';
import { root } from './lib/gpu.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { readJson } from './lib/world.mjs';

const o = partArgs({ quality: 'medium' });
const part = startPart('cost', `Draw calls, triangles and memory at ${o.quality}, against the budgets`, o.out);
const from = join(root, '.tmp/perf/sum');
const file = join(from, `${o.quality}.json`);
rmSync(file, { force: true }); // an old result must not pass for a new one
let text = '';
const r = await run(process.execPath, [join(root, 'tools/assets/measure-sum.mjs'), '--dist', o.site || join(root, 'dist'), '--quality', o.quality], { timeout: 50 * 60_000, onLine: (t) => { text += t; process.stdout.write(t); } });
if (!existsSync(file)) {
  part.add('fail', 'run', `measure-sum.mjs broke off (exit code ${r.code}): ${text.trim().split('\n').slice(-3).join(' ').slice(0, 300)}`, { rank: 90 });
  process.exit(part.finish({ checked: 1 }));
}
const { rows, max, over, missing, errors } = readJson(file);
const stops = rows.filter((q) => q.who);
const tour = rows.find((q) => q.id === 'tour');
for (const t of over) part.add('fail', `over:${t.split(' (')[0]}`, `over the budget at ${t}`, { rank: 60 });
for (const t of errors) part.add('fail', `console:${t.slice(0, 60)}`, t.slice(0, 300), { rank: 95 });
for (const t of missing) part.add('fail', `missing:${t}`, `missing file ${t}`, { rank: 90 });
for (const q of stops) if (!over.some((t) => t.startsWith(`${q.id}:`))) part.add('pass', `stop:${q.id}`, `${q.id}: ${q.calls} draw calls (usually ${q.callsMid}), ${(q.triangles / 1e6).toFixed(2)} M triangles (usually ${(q.trianglesMid / 1e6).toFixed(2)} M), ${q.textureMB.toFixed(0)} MB of textures`);
mkdirSync(join(o.out, 'cost'), { recursive: true });
const pictures = stops.filter((q) => q.id.startsWith('inside')).map((q) => { const name = `${o.quality}_${q.id.replaceAll(' ', '_')}.jpg`; const to = join(o.out, 'cost', name); if (existsSync(join(from, name))) copyFileSync(join(from, name), to); return to; }).filter((p) => existsSync(p));
const top = (k) => Math.max(...stops.map((q) => q[k]), tour?.peak?.[k] ?? 0);
part.numbers.cost = ['calls', 'triangles', 'textureMB', 'geometryMB'].map((k) => ({ key: k, worst: Math.round(top(k)), at: stops.reduce((a, b) => (b[k] > a[k] ? b : a)).id, limit: max[k] }));
process.exitCode = part.finish({
  checked: stops.length + (tour?.stops ?? 0), pictures,
  summary: `Heaviest frame ${top('calls')} draw calls (limit ${max.calls}), ${(top('triangles') / 1e6).toFixed(2)} M triangles (limit ${max.triangles / 1e6} M), ${top('textureMB').toFixed(0)} MB of textures (limit ${max.textureMB}), ${top('geometryMB').toFixed(0)} MB of geometry (limit ${max.geometryMB}).`,
});
