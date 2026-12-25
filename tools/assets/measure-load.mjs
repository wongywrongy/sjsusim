#!/usr/bin/env node
// How long until a visitor can walk? Builds the game, opens it in a fresh Chrome behind a 50 Mbps line with the CPU
// slowed 4x, and reports bytes and seconds against the limits in budgets.json.
//
//   node tools/assets/measure-load.mjs                    medium, 1920 x 1080
//   --quality low|medium|high     --mbps 50     --latency 30     --cpu 4     --size 1920x1080     --runs 1
//   --tour        afterwards look at the whole campus, at full speed, and add up the downloads
//   --no-build    measure the build that is in .tmp/perf/dist already
//   --with X      more of the page's own options: --with "without=trees,backdrop"
//
// What counts here is the network and the main thread. Graphics run on the RTX 4090, much faster than a laptop, so a
// laptop needs longer than this. Not covered either: the CPU slowdown is Chrome's and holds for the main thread only; workers, picture decoding and the
// graphics driver run at full speed. The server speaks HTTP/1.1 (six requests at a time) and compresses text with gzip.
// Exit code 1: over a limit, slower than 10 s, or an error in the console.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { GPUS, argvOf, listen, openChrome, parseArgs, rendererOf, root, slowCpu, underLock } from './lib/chrome.mjs';
import { fastestSecond, slowServer } from './lib/slow-server.mjs';

const GOAL_S = 10;
const o = parseArgs(argvOf(), ['tour', 'no-build']);
const quality = o.quality ?? 'medium';
const mbps = Number(o.mbps ?? 50);
const latency = Number(o.latency ?? 30);
const cpu = Number(o.cpu ?? 4);
const [width, height] = (o.size ?? (quality === 'low' ? '1280x720' : '1920x1080')).split('x').map(Number);
const { limits } = JSON.parse(readFileSync(join(root, 'tools/assets/budgets.json'), 'utf8'));
if (!(quality in limits.beforeWalkMB) || !(mbps > 0) || !(cpu >= 1) || !width || !height) {
  console.error('usage: node tools/assets/measure-load.mjs [--quality low|medium|high] [--mbps 50] [--latency 30] [--cpu 4] [--size 1920x1080] [--runs 1] [--tour] [--no-build] [--with "..."]');
  process.exit(2);
}
const dist = join(root, '.tmp', 'perf', 'dist'); // never dist/, which belongs to the lead

process.env.SJSU_NO_SERVER = '1'; // the dev server has no part in this
if (!process.env.PERF_LOCK && !o['no-build']) {
  console.log('[load] building into .tmp/perf/dist');
  const b = spawnSync(process.execPath, [join(root, 'node_modules/vite/bin/vite.js'), 'build', '--outDir', dist, '--emptyOutDir', '--logLevel', 'warn'], { cwd: root, stdio: 'inherit' });
  if (b.status !== 0) process.exit(b.status ?? 1);
}
if (!existsSync(join(dist, 'index.html'))) {
  console.error('[load] there is no build in .tmp/perf/dist: run without --no-build');
  process.exit(2);
}
await underLock(fileURLToPath(import.meta.url), GPUS[4090].lock);

const SHARES = [
  [/^data\/tiles\//, 'buildings'], [/^(models|data)\/(landmarks|interiors)\//, 'landmarks'], [/^textures\/nature\/ground\//, 'ground'], [/^(textures|models|data)\/nature\//, 'nature'],
  [/^textures\/facade\//, 'facade'], [/^(textures|data)\/light\//, 'light'], [/^models\/ride\//, 'ride+player'], [/^data\/backdrop\//, 'backdrop'], [/^audio\//, 'sound'], [/^data\//, 'terrain+manifest'],
  [/^(assets\/|index\.html$|asset-index\.json$|[^/]*\.(js|css|ico|svg|webmanifest)$)/, 'code'],
];
const shareOf = (path) => SHARES.find(([re]) => re.test(path))?.[1] ?? 'other';
const mb = (v) => (v / 1e6).toFixed(2);

const line = { mbps, latency };
const server = await slowServer(dist, line);
const browser = await openChrome('4090');
const hard = setTimeout(() => {
  console.error('[load] FAILED: took too long; closing the browser');
  void browser.close().finally(() => process.exit(124));
}, 300_000);

async function load() {
  server.log.length = server.pieces.length = 0;
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 }); // a context of its own: nothing cached
  const page = await context.newPage();
  const said = listen(page);
  const cdp = await context.newCDPSession(page);
  if (cpu > 1) await slowCpu(cdp, cpu);
  await page.addInitScript(() => {
    const t = (window.__load = { walk: 0, settled: 0, tasks: [] });
    new PerformanceObserver((l) => t.tasks.push(...l.getEntries().map((e) => [Math.round(e.startTime), Math.round(e.duration)]))).observe({ type: 'longtask', buffered: true });
    const look = () => {
      const screen = document.getElementById('loading');
      if (!t.walk && window.__game && screen && (screen.hidden || screen.style.opacity === '0')) t.walk = performance.now();
      if (!t.settled && window.__ready) t.settled = performance.now();
      if (!t.settled) requestAnimationFrame(look);
    };
    requestAnimationFrame(look);
  });
  await page.goto(`${server.url}?quality=${quality}${o.with ? `&${o.with}` : ''}`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__load?.settled > 0, null, { timeout: 120_000, polling: 250 });
  const t = await page.evaluate(() => ({ ...window.__load, origin: performance.timeOrigin, own: window.__stats?.start ?? null, slots: window.__stats?.slots ?? null, paint: performance.getEntriesByName('first-contentful-paint')[0]?.startTime ?? 0 }));
  const until = (ms) => {
    const by = {};
    let sum = 0;
    for (const e of server.log) {
      if (e.start > t.origin + ms) continue;
      // A file still on its way counts in full: the page has asked for it.
      by[shareOf(e.path)] = (by[shareOf(e.path)] ?? 0) + (e.end && e.end <= t.origin + ms ? e.sent : e.sent * Math.min(1, (t.origin + ms - e.start) / Math.max(1, (e.end || Date.now()) - e.start)));
    }
    for (const v of Object.values(by)) sum += v;
    return { by, sum, files: server.log.filter((e) => e.end && e.end <= t.origin + ms).length };
  };
  const walk = until(t.walk);
  return { page, context, cdp, said, t, walk, settled: until(t.settled), line: fastestSecond(server.pieces), missing: server.log.filter((e) => e.status !== 200).map((e) => e.path), renderer: await rendererOf(page) };
}

let failed = false;
try {
  const runs = [];
  for (let i = 0; i < Number(o.runs ?? 1); i++) {
    await runs.at(-1)?.context.close();
    runs.push(await load());
  }
  runs.sort((a, b) => a.t.walk - b.t.walk);
  const r = runs[Math.floor((runs.length - 1) / 2)];
  const s = (ms) => (ms / 1000).toFixed(1);
  const limit = limits.beforeWalkMB[quality];
  const share = limits.beforeWalkMB.share[quality];
  console.log(`\nLoading the production build, ${quality}, ${width} x ${height}`);
  console.log(`  graphics  ${GPUS[4090].label}  [${r.renderer}]`);
  console.log(`  network   ${mbps} Mbps for everything together, ${latency} ms before each answer; busiest second ${r.line.toFixed(1)} Mbps`);
  console.log(`  CPU       main thread slowed ${cpu}x\n`);
  console.log(`  first picture (loading screen)  ${s(r.t.paint)} s`);
  console.log(`  the player can walk             ${s(r.t.walk)} s after ${mb(r.walk.sum)} MB in ${r.walk.files} files   (goal ${GOAL_S} s, ${limit} MB)${runs.length > 1 ? `   all runs: ${runs.map((x) => s(x.t.walk)).join(', ')} s` : ''}`);
  console.log(`  nothing left to load there      ${s(r.t.settled)} s after ${mb(r.settled.sum)} MB in ${r.settled.files} files`);
  const before = r.t.tasks.filter(([at]) => at < r.t.walk);
  console.log(`  main thread busy before walking ${s(before.reduce((n, [, d]) => n + d, 0))} s in tasks over 50 ms, the longest ${s(Math.max(0, ...before.map(([, d]) => d)))} s; after walking the longest is ${Math.max(0, ...r.t.tasks.filter(([at]) => at >= r.t.walk).map(([, d]) => d))} ms\n`);
  console.log(`  ${'before walking'.padEnd(20)}${'MB'.padStart(8)}${'share'.padStart(8)}`);
  for (const k of [...new Set([...Object.keys(share).filter((k) => share[k] > 0), ...Object.keys(r.walk.by)])]) {
    const v = r.walk.by[k] ?? 0;
    console.log(`  ${k.padEnd(20)}${mb(v).padStart(8)}${String(share[k] ?? '-').padStart(8)}${v / 1e6 > (share[k] ?? 0) + 0.005 ? '   over its share' : ''}`);
  }
  const big = server.log.filter((e) => e.end && e.end <= r.t.origin + r.t.walk).sort((a, b) => b.sent - a.sent).slice(0, 8);
  if (runs.length === 1) console.log(`\n  largest: ${big.map((e) => `${e.path} ${mb(e.sent)}`).join(', ')}`);
  if (r.t.walk > GOAL_S * 1000) failed = !!console.error(`[load] over the goal: ${s(r.t.walk)} s to walk, ${GOAL_S} s wanted`) || true;
  if (r.walk.sum / 1e6 > limit) failed = !!console.error(`[load] over the limit: ${mb(r.walk.sum)} MB before walking, ${limit} MB allowed`) || true;
  if (r.line > mbps * 1.05) failed = !!console.error('[load] the line was faster than it should be, so these times are too good') || true;

  const report = { quality, size: `${width}x${height}`, mbps, latency, cpu, gpu: GPUS[4090].label, renderer: r.renderer, paintMs: r.t.paint, walkMs: r.t.walk, settledMs: r.t.settled, own: r.t.own, beforeWalkMB: r.walk.sum / 1e6, settledMB: r.settled.sum / 1e6, shares: Object.fromEntries(Object.entries(r.walk.by).map(([k, v]) => [k, v / 1e6])), slots: r.t.slots, runs: runs.map((x) => x.t.walk) };

  if (o.tour) {
    line.mbps = 0;
    await slowCpu(r.cdp, 1);
    await r.page.mouse.click(width / 2, height / 2); // sound loads after the first click
    // A look from every 120 m of campus, and once around each landmark's edge, is what a thorough visitor loads.
    const { buildings } = JSON.parse(readFileSync(join(dist, 'data/manifest.json'), 'utf8'));
    const own = buildings.filter((b) => b.campus);
    const xs = own.map((b) => b.anchor[0]);
    const zs = own.map((b) => b.anchor[2]);
    const stops = [];
    for (let z = Math.min(...zs); z <= Math.max(...zs) + 60; z += 120) for (let x = Math.min(...xs); x <= Math.max(...xs) + 60; x += 120) stops.push([x, z]);
    for (const b of own) if (b.model) stops.push([b.anchor[0], b.anchor[2]]);
    for (const [x, z] of stops) await r.page.evaluate((q) => window.__view(q), `pos=${x.toFixed(0)},${z.toFixed(0)}&look=0,0`);
    const seen = new Map();
    for (const e of server.log) if (e.status === 200) seen.set(e.path, Math.max(seen.get(e.path) ?? 0, e.sent));
    const by = {};
    for (const [path, v] of seen) by[shareOf(path)] = (by[shareOf(path)] ?? 0) + v;
    const total = Object.values(by).reduce((a, b) => a + b, 0);
    const cap = limits.totalMB[quality];
    const parts = limits.totalMB.share[quality];
    console.log(`\n  after looking around at ${stops.length} places all over campus: ${mb(total)} MB in ${seen.size} files   (limit ${cap} MB)`);
    for (const k of [...new Set([...Object.keys(parts), ...Object.keys(by)])]) console.log(`  ${k.padEnd(20)}${mb(by[k] ?? 0).padStart(8)}${String(parts[k] ?? '-').padStart(8)}${(by[k] ?? 0) / 1e6 > (parts[k] ?? 0) + 0.005 ? '   over its share' : ''}`);
    if (total / 1e6 > cap) failed = !!console.error(`[load] over the limit: ${mb(total)} MB in all, ${cap} MB allowed`) || true;
    report.totalMB = total / 1e6;
    report.totalShares = Object.fromEntries(Object.entries(by).map(([k, v]) => [k, v / 1e6]));
  }
  if (r.missing.length) failed = !!console.error(`[load] not found on the server: ${r.missing.join(', ')}`) || true;
  for (const e of r.said.errors) failed = !!console.error(`[load] console error: ${e}`) || true;
  for (const w of r.said.warnings) console.log(`[load] warning: ${w}`);
  const out = join(root, '.tmp', 'perf', `load-${quality}-${mbps}mbps-cpu${cpu}.json`);
  mkdirSync(join(root, '.tmp', 'perf'), { recursive: true });
  writeFileSync(out, JSON.stringify(report, null, 2));
  console.log(`\n[load] ${failed ? 'FAILED' : 'passed'}; numbers in ${out}`);
} catch (e) {
  console.error(`[load] FAILED: ${e.stack ?? e}`);
  failed = true;
} finally {
  clearTimeout(hard);
  await browser.close().catch(() => {});
  await server.close();
}
process.exit(failed ? 1 : 0);
