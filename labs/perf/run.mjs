#!/usr/bin/env node
// The scripted run across campus, in Chrome on the shared dev server: draw calls, triangles, memory and main-thread
// time of every frame. It runs on the RTX 4090, so it reports no frame rate.
//
//   node labs/perf/run.mjs [--full] [--quality low|medium|high] [--holes] [--cpu 4] [--mbps 50] [--latency 30]
//                          [--memory] [--with "models=1"] [--size 1920x1080] [--shots]
//                          [--url http://127.0.0.1:45170/labs/perf/] [--out .tmp/perf/run-medium.json]
//
//   (nothing)   seven seconds of the route, for trying things out
//   --full      the whole minute: for numbers that get reported
//   --mbps N    network speed for everything the page loads; 0 = not throttled
//   --speed N   never faster than N m/s: 7 is a runner. Without it the route goes 14 to 30, faster than any player
//   --profile   what the main thread did during its longest tasks, by function
//   --cpu N     slow the main thread N times (Chrome's own emulation)
//   --holes     every few frames, compare the picture with the manifest: is any building missing? Slows frames down,
//               so use a separate run for frame times
//   --hide ID   with --holes: make one tile invisible first (x1z0, say). The run must then FAIL; it proves that the
//               check can see a hole
//   --shots     one picture per 10 seconds of the run, into .tmp/perf/
//   --memory    instead of the run: walk in and out of a made-up interior, go six kilometers away and come back, and
//               compare what is on the GPU before and after
//   --with X    options of the lab page, as in its address: --with "models=1&ceiling=20" (see main.ts)
//
// What carries over to other machines: draw calls, triangles, memory, bytes, whether buildings are there in time, and,
// with --cpu 4, roughly the main-thread milliseconds.
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { GPUS, argvOf, listen, noReloads, openChrome, parseArgs, rendererOf, root, slowCpu, slowNetwork, underLock } from '../../tools/assets/lib/chrome.mjs';
import { printReport } from './report.mjs';

const o = parseArgs(argvOf(), ['holes', 'shots', 'memory', 'full', 'profile']);
const gpu = '4090';
await underLock(fileURLToPath(import.meta.url), GPUS[gpu].lock);
const quality = o.quality ?? 'medium';
const [width, height] = (o.size ?? '1920x1080').split('x').map(Number);
const cpu = Number(o.cpu ?? 1);
const mbps = Number(o.mbps ?? 50);
const latency = Number(o.latency ?? 30);
const url = new URL(o.url ?? 'http://127.0.0.1:45170/labs/perf/');
url.searchParams.set('quality', quality);
for (const [k, v] of new URLSearchParams(o.with ?? '')) url.searchParams.set(k, v);

const browser = await openChrome(gpu);
let exit = 0;
const hard = setTimeout(() => {
  console.error('[run] FAILED: took too long; closing the browser');
  void browser.close().finally(() => process.exit(124));
}, o.full ? 330_000 : 150_000);
/** The main thread's longest stretches without a rest: which functions had the time, with everything they called. */
function printLongest({ nodes, samples, timeDeltas }) {
  const byId = new Map(nodes.map((n) => [n.id, n]));
  for (const n of nodes) for (const c of n.children ?? []) byId.get(c).parent = n;
  const idle = new Set(nodes.filter((n) => n.callFrame.functionName === '(idle)').map((n) => n.id));
  const tasks = [];
  let task = null;
  samples.forEach((id, i) => {
    const n = byId.get(id);
    let top = n;
    while (top.parent?.parent) top = top.parent;
    // A new task starts after a rest, or when the outermost function changes.
    if (idle.has(id)) task = null;
    else {
      if (!task || (n.callFrame.functionName !== '(program)' && n.callFrame.functionName !== '(garbage collector)' && task.top !== top)) tasks.push((task = { top, us: 0, own: new Map(), all: new Map() }));
      const us = timeDeltas[i];
      task.us += us;
      const name = ({ callFrame: f }) => `${f.functionName || '(anonymous)'} ${f.url.split('/').slice(-2).join('/').split('?')[0]}:${f.lineNumber + 1}`;
      task.own.set(name(n), (task.own.get(name(n)) ?? 0) + us);
      const seen = new Set();
      for (let q = n; q.parent; q = q.parent) seen.add(name(q));
      for (const s of seen) task.all.set(s, (task.all.get(s) ?? 0) + us);
    }
  });
  const list = (m, k) => [...m].sort((a, b) => b[1] - a[1]).slice(0, k).map(([s, us]) => `${(us / 1000).toFixed(0)} ${s}`).join('\n        ');
  for (const t of tasks.sort((a, b) => b.us - a.us).slice(0, 6)) console.log(`  ${(t.us / 1000).toFixed(0)} ms without a rest\n      by itself:\n        ${list(t.own, 6)}\n      with what it called:\n        ${list(t.all, 14)}`);
}

try {
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
  await noReloads(context);
  const page = await context.newPage();
  const { errors, warnings } = listen(page);
  const cdp = await context.newCDPSession(page);
  // The code comes from the dev server in hundreds of small files, which a real visitor never does: load it at full speed.
  await page.goto(url.href, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__ready === true && window.__perf, null, { timeout: 120_000, polling: 100 });
  const renderer = await rendererOf(page);
  if (o.memory) {
    const m = await page.evaluate(() => window.__perf.memory());
    console.log(`\nWhat is on the GPU, ${quality} (${renderer})\n`);
    console.log(`  ${''.padEnd(28)}${['regions', 'geometries', 'textures', 'programs', 'interior MB', 'streamed MB'].map((h) => h.padStart(12)).join('')}`);
    for (const s of m.lines) console.log(`  ${s.where.padEnd(28)}${[s.regions, s.geometries, s.textures, s.programs, s.zoneMB.toFixed(2), s.streamMB.toFixed(2)].map((v) => String(v).padStart(12)).join('')}`);
    const left = (l) => `${l.geometries} geometries, ${l.textures} textures, ${l.megabytes} MB`;
    console.log(`\n  interior: loaded ${m.zone.loads}x, shown ${m.zone.shows}x, freed ${m.zone.frees}x; left behind after the last visit: ${left(m.zone.leaked)}`);
    console.log(`  campus: ${m.away.left} MB left when far away; more than before after coming back: ${left(m.away.leaked)}\n`);
    // Fewer than before is fine: the walk had kept a few tiles that nobody needs after the jump.
    const clean = (l) => l.geometries <= 0 && l.textures <= 0 && l.megabytes < 0.01;
    const ok = errors.length === 0 && m.zone.loads === 3 && m.zone.shows === 3 && m.zone.frees === 3 && m.lines.some((s) => s.zoneMB > 5) && clean(m.zone.leaked) && clean(m.away.leaked) && m.away.left < 0.01;
    for (const w of warnings) console.log(`[run] warning: ${w}`);
    for (const e of errors) console.error(`[run] console error: ${e}`);
    console.log(ok ? '[run] leaving frees everything' : '[run] FAILED: something stays behind');
    clearTimeout(hard);
    await browser.close();
    process.exit(ok ? 0 : 1);
  }
  if (mbps > 0) await slowNetwork(cdp, mbps, latency);
  if (cpu > 1) await slowCpu(cdp, cpu);

  if (o.hide) {
    console.log(`[run] hiding tile ${o.hide} on purpose`);
    await page.evaluate((id) => window.__perf.hideTile(id), o.hide);
  }
  if (o.profile) {
    await cdp.send('Profiler.enable');
    await cdp.send('Profiler.setSamplingInterval', { interval: 1000 });
    await cdp.send('Profiler.start');
  }
  const running = page.evaluate((options) => window.__perf.run(options), { holes: Boolean(o.holes), full: Boolean(o.full), ...(o.speed ? { limit: Number(o.speed) } : {}) });
  let done = false;
  void running.finally(() => (done = true)).catch(() => {});
  for (let i = 1; o.shots && !done; i++) {
    await page.waitForTimeout(10_000);
    if (!done) await page.screenshot({ path: join(root, '.tmp', 'perf', `run-${quality}-${i}0s.png`) });
  }
  const report = await running;
  report.setup = { renderer, gpu: GPUS[gpu].label, network: mbps > 0 ? `${mbps} Mbps, ${latency} ms` : 'not throttled', cpu: cpu > 1 ? `main thread slowed ${cpu}x` : 'not slowed' };
  printReport(report);
  if (o.profile) printLongest((await cdp.send('Profiler.stop')).profile);
  const out = resolve(root, o.out ?? `.tmp/perf/run-${quality}${o.full ? '' : '-short'}${cpu > 1 ? `-cpu${cpu}` : ''}${o.with ? `-${o.with.replace(/[^a-z0-9]+/gi, '')}` : ''}${o.holes ? '-holes' : ''}.json`);
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, JSON.stringify(report, null, 2));
  console.log(`[run] wrote ${out}`);
  for (const w of new Set(warnings.map((w) => w.replace(/\(\d+,\d+\)/, '(line)')))) console.log(`[run] warning: ${w}`);
  for (const e of errors) console.error(`[run] console error: ${e}`);
  const near = report.models[0];
  if (quality !== 'low' && near.longest > 0) console.error(`[run] FAILED: a hand-made model within ${near.withinMeters} m was not shown in full`);
  if (errors.length > 0 || report.holes?.missing.length > 0 || report.failed > 0 || (quality !== 'low' && near.longest > 0)) exit = 1;
} catch (e) {
  console.error(`[run] FAILED: ${e.stack ?? e}`);
  exit = 1;
} finally {
  clearTimeout(hard);
  await browser.close().catch(() => {});
}
process.exit(exit);
