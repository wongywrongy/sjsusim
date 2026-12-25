#!/usr/bin/env node
// The scripted run across campus, in Chrome on the shared dev server, with what every frame cost.
//
//   node labs/perf/run.mjs [--full] [--quality low|medium|high] [--holes] [--cpu 4] [--mbps 50] [--latency 30]
//                          [--memory] [--with "models=1"] [--gpu amd|4090] [--size 1920x1080] [--shots]
//                          [--url http://127.0.0.1:5170/labs/perf/] [--out .tmp/perf/run-medium.json]
//
//   (nothing)   seven seconds of the route, for trying things out
//   --full      the whole minute: for numbers that get reported
//   --gpu       amd (default): the integrated GPU, with a lock of its own, so nobody waits for the RTX 4090.
//               4090: through the GPU lock everybody shares. Nothing here needs it; keep it short
//   --mbps N    network speed for everything the page loads; 0 = not throttled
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
// with the CPU's speed in mind, main-thread milliseconds. Frame times on the AMD chip: tools/assets/measure-amd.mjs.
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { GPUS, argvOf, listen, noReloads, openChrome, parseArgs, rendererOf, root, slowCpu, slowNetwork, underLock } from '../../tools/assets/lib/chrome.mjs';
import { printReport } from './report.mjs';

const o = parseArgs(argvOf(), ['holes', 'shots', 'memory', 'full']);
const gpu = o.gpu ?? 'amd';
if (!GPUS[gpu]) {
  console.error('--gpu is amd or 4090');
  process.exit(2);
}
await underLock(fileURLToPath(import.meta.url), GPUS[gpu].lock);
const quality = o.quality ?? 'medium';
const [width, height] = (o.size ?? '1920x1080').split('x').map(Number);
const cpu = Number(o.cpu ?? 1);
const mbps = Number(o.mbps ?? 50);
const latency = Number(o.latency ?? 30);
const url = new URL(o.url ?? 'http://127.0.0.1:5170/labs/perf/');
url.searchParams.set('quality', quality);
for (const [k, v] of new URLSearchParams(o.with ?? '')) url.searchParams.set(k, v);

const browser = await openChrome(gpu);
let exit = 0;
const hard = setTimeout(() => {
  console.error('[run] FAILED: took more than 4 minutes; closing the browser to free the GPU');
  void browser.close().finally(() => process.exit(124));
}, 240_000);
try {
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
  await noReloads(context);
  const page = await context.newPage();
  const { errors, warnings } = listen(page);
  const cdp = await context.newCDPSession(page);
  // The code comes from the dev server in hundreds of small files, which a real visitor never does: load it at full speed.
  await page.goto(url.href, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__ready === true && window.__perf, null, { timeout: 90_000, polling: 100 });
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
  const running = page.evaluate((options) => window.__perf.run(options), { holes: Boolean(o.holes), full: Boolean(o.full) });
  let done = false;
  void running.finally(() => (done = true)).catch(() => {});
  for (let i = 1; o.shots && !done; i++) {
    await page.waitForTimeout(10_000);
    if (!done) await page.screenshot({ path: join(root, '.tmp', 'perf', `run-${quality}-${i}0s.png`) });
  }
  const report = await running;
  report.setup = { renderer, gpu: GPUS[gpu].label, network: mbps > 0 ? `${mbps} Mbps, ${latency} ms` : 'not throttled', cpu: cpu > 1 ? `main thread slowed ${cpu}x` : 'not slowed' };
  printReport(report);
  const out = resolve(root, o.out ?? `.tmp/perf/run-${quality}-${gpu}${o.full ? '' : '-short'}${cpu > 1 ? `-cpu${cpu}` : ''}${o.with ? `-${o.with.replace(/[^a-z0-9]+/gi, '')}` : ''}${o.holes ? '-holes' : ''}.json`);
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, JSON.stringify(report, null, 2));
  console.log(`[run] wrote ${out}`);
  for (const w of warnings) console.log(`[run] warning: ${w}`);
  for (const e of errors) console.error(`[run] console error: ${e}`);
  if (errors.length > 0 || report.holes?.missing.length > 0 || report.failed > 0) exit = 1;
} catch (e) {
  console.error(`[run] FAILED: ${e.stack ?? e}`);
  exit = 1;
} finally {
  clearTimeout(hard);
  await browser.close().catch(() => {});
}
process.exit(exit);
