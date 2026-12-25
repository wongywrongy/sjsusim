#!/usr/bin/env node
// The 12 fixed viewpoints (views.json) as contact sheets: noon, golden hour and night at medium, and golden hour at high.
//   node tools/qa/sheets.mjs [--site DIR | --url BASE] [--out DIR] [--only clark] [--sets day:medium,golden:medium,night:medium,golden:high]
// Writes <out>/sheet_<time>_<quality>.jpg and the full-size pictures in <out>/sheets/. A console error, a failed request, a
// camera that had to be moved and a page that isn't drawn by the RTX 4090 are failures.
import { join } from 'node:path';
import { hardLimit } from './lib/game.mjs';
import { launchChrome, takeGpu } from './lib/gpu.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { openSite } from './lib/serve.mjs';
import { contactSheet, loadList, planShots, resolveTimes, takeShots } from './shots.mjs';

const NAMES = { day: 'noon', golden: 'golden hour', night: 'night' };
const o = partArgs({ only: '', sets: 'day:medium,golden:medium,night:medium,golden:high' });
const part = startPart('sheets', 'The 12 fixed viewpoints as contact sheets', o.out);
const { list } = loadList('views');
const site = await openSite(o);
const only = o.only ? o.only.toLowerCase().split(',') : null;
const sets = [];
for (const s of o.sets.split(',')) {
  const [time, quality] = s.split(':');
  const times = await resolveTimes(list.times, [time]);
  sets.push({ time, quality, jobs: planShots(list, { base: site.url, out: join(o.out, 'sheets', `${time}_${quality}`), times, quality, only }) });
}
sets.sort((a, b) => a.quality.localeCompare(b.quality) * -1); // all of medium in one page load, then high
const jobs = sets.flatMap((s) => s.jobs);

let browser = null;
let relax = () => {};
let results = [];
const gpu = await takeGpu(`qa: ${jobs.length} pictures of the fixed viewpoints`);
try {
  relax = hardLimit(120_000 + jobs.length * 15_000, part.id, () => browser?.close());
  browser = (await launchChrome()).browser;
  ({ results } = await takeShots(browser, jobs, { readyTimeout: 120_000, strictViews: true, log: (t) => console.log(t) }));
} finally {
  relax();
  await browser?.close().catch(() => {});
  Object.assign(part.numbers, { gpuSeconds: Math.round(gpu.heldMs() / 100) / 10, gpuWaitSeconds: Math.round(gpu.waitedMs / 100) / 10 });
  await gpu.release();
  await site.close();
}

const byFile = new Map(results.map((r) => [r.file, r]));
const files = [];
for (const s of sets) {
  const items = s.jobs.map((j) => { const r = byFile.get(j.file); return { file: j.file, label: j.label, note: r?.stats ? `${r.stats.calls} calls  ${(r.stats.triangles / 1e6).toFixed(2)} M tris` : '', bad: !r?.ok }; });
  const file = join(o.out, `sheet_${s.time}_${s.quality}.jpg`);
  files.push(await contactSheet(items, file, { columns: 4, title: `Fixed viewpoints, ${NAMES[s.time] ?? s.time}, ${s.quality}` }));
  const got = s.jobs.map((j) => byFile.get(j.file)).filter(Boolean);
  for (const [i, j] of s.jobs.entries()) {
    const r = byFile.get(j.file);
    const key = `${j.viewId}:${s.time}:${s.quality}`;
    if (!r || !r.ok) part.add('fail', key, `${j.label}, ${s.quality}: ${[...new Set(r?.errors ?? ['no picture'])].slice(0, 3).join('; ').slice(0, 400)}`, { rank: 90 - i / 100, pictures: r ? [j.file] : [] });
    else part.add('pass', key, `${j.label}, ${s.quality}: ${r.stats?.calls ?? '?'} draw calls, ${((r.stats?.triangles ?? 0) / 1e6).toFixed(2)} M triangles`);
  }
  const worst = (k) => Math.max(0, ...got.map((r) => r.stats?.[k] ?? 0));
  part.numbers[`${s.time}_${s.quality}`] = { calls: worst('calls'), triangles: worst('triangles') };
}
const n = part.numbers;
process.exitCode = part.finish({
  checked: results.length, pictures: files,
  summary: `${results.filter((r) => r.ok).length} of ${jobs.length} pictures without errors. Heaviest view: ${sets.map((s) => `${s.time} ${s.quality} ${n[`${s.time}_${s.quality}`].calls} calls, ${(n[`${s.time}_${s.quality}`].triangles / 1e6).toFixed(2)} M triangles`).join('; ')}. GPU ${n.gpuSeconds} s.`,
});
