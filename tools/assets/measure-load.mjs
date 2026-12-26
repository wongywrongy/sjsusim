#!/usr/bin/env node
// How long until a visitor can walk? Builds the game, opens it in a fresh Chrome behind a 50 Mbps line with the CPU
// slowed 4x, and reports bytes and seconds. For information: neither is a limit any more.
//
//   node tools/assets/measure-load.mjs                    medium, 1920 x 1080
//   --quality low|medium|high     --mbps 50     --latency 30     --cpu 4     --size 1920x1080     --runs 1
//   --tour        afterwards look at the whole campus, at full speed, and add up the downloads
//   --no-build    measure the build that is there already
//   --dist DIR    build into this folder instead of .tmp/perf/dist (two agents can then measure at the same time)
//   --files       list every file fetched before walking
//   --out FILE    write the numbers there instead of .tmp/perf/load-<quality>-....json
//   --shots DIR   also take pictures: when the player can walk, 1, 2, 4 and 8 s later, and with everything there. Taking
//                 them costs time, so use another run for the numbers
//   --again       a second visit too: close the browser, open it again with the same profile, and see what is still
//                 downloaded. The server sends the caching rules of README.md
//   --with X      more of the page's own options: --with "without=trees,backdrop"
//
// What counts here is the network and the main thread. Graphics run on the RTX 4090, much faster than a laptop, so a
// laptop needs longer than this. Not covered either: the CPU slowdown is Chrome's and holds for the main thread only; workers, picture decoding and the
// graphics driver run at full speed. The server speaks HTTP/1.1 (six requests at a time) and compresses text with gzip.
// Exit code 1: a missing file or an error in the console.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { GPUS, argvOf, listen, openChrome, openProfile, parseArgs, rendererOf, root, slowCpu, underLock } from './lib/chrome.mjs';
import { fastestSecond, slowServer } from './lib/slow-server.mjs';

const o = parseArgs(argvOf(), ['tour', 'no-build', 'files', 'again']);
const quality = o.quality ?? 'medium';
const mbps = Number(o.mbps ?? 50);
const latency = Number(o.latency ?? 30);
const cpu = Number(o.cpu ?? 4);
const [width, height] = (o.size ?? (quality === 'low' ? '1280x720' : '1920x1080')).split('x').map(Number);
const { information } = JSON.parse(readFileSync(join(root, 'tools/assets/budgets.json'), 'utf8'));
if (!(quality in information.beforeWalkMB) || !(mbps > 0) || !(cpu >= 1) || !width || !height) {
  console.error('usage: node tools/assets/measure-load.mjs [--quality low|medium|high] [--mbps 50] [--latency 30] [--cpu 4] [--size 1920x1080] [--runs 1] [--tour] [--no-build] [--with "..."]');
  process.exit(2);
}
const dist = resolve(root, o.dist ?? '.tmp/perf/dist'); // never dist/, which belongs to the lead
if (dist === join(root, 'dist')) throw new Error('dist/ belongs to the lead: use another folder');

process.env.SJSU_NO_SERVER = '1'; // the dev server has no part in this
if (!process.env.PERF_LOCK && !o['no-build']) {
  console.log(`[load] building into ${relative(root, dist)}`);
  const b = spawnSync(process.execPath, [join(root, 'node_modules/vite/bin/vite.js'), 'build', '--outDir', dist, '--emptyOutDir', '--logLevel', 'warn'], { cwd: root, stdio: 'inherit' });
  if (b.status !== 0) process.exit(b.status ?? 1);
}
if (!existsSync(join(dist, 'index.html'))) {
  console.error(`[load] there is no build in ${relative(root, dist)}: run without --no-build`);
  process.exit(2);
}
await underLock(fileURLToPath(import.meta.url), GPUS[4090].lock);

const SHARES = [
  // models/gpu/ holds the converted copies of models/ (gpu-models.mjs)
  [/^data\/tiles\//, 'buildings'], [/^(models\/gpu|models|data)\/(landmarks|interiors)\/|^models\/gpu\/index\.json$/, 'landmarks'], [/^(textures|models)\/nature\/ground\/|^textures\/city\/|^data\/city_photo\//, 'ground'], [/^(textures|models|data)\/nature\/|^data\/(trees|plants)/, 'nature'],
  [/^textures\/(facade|surfaces)\//, 'facade'], [/^(textures|data)\/light\//, 'light'], [/^models\/ride\//, 'ride+player'], [/^(models\/gpu|models|data)\/people\//, 'people+cars'], [/^(textures|models|data)\/streets\//, 'streets'], [/^data\/backdrop\//, 'backdrop'], [/^audio\//, 'sound'], [/^data\//, 'terrain+manifest'],
  [/^(assets\/|index\.html$|asset-(index|hashes)\.json$|[^/]*\.(js|css|ico|svg|webmanifest)$)/, 'code'],
];
const shareOf = (path) => SHARES.find(([re]) => re.test(path))?.[1] ?? 'other';
const mb = (v) => (v / 1e6).toFixed(2);

const line = { mbps, latency };
const server = await slowServer(dist, line);
const browser = await openChrome('4090');
const hard = setTimeout(() => {
  console.error('[load] FAILED: took too long; closing the browser');
  void browser.close().finally(() => process.exit(124));
}, o.again ? 600_000 : 300_000);

async function load(profile) {
  server.log.length = server.pieces.length = 0;
  const look = { viewport: { width, height }, deviceScaleFactor: 1 };
  const context = profile ? await openProfile('4090', profile, look) : await browser.newContext(look); // a context of its own: nothing cached
  const page = await context.newPage();
  const said = listen(page);
  const cdp = await context.newCDPSession(page);
  if (cpu > 1) await slowCpu(cdp, cpu);
  await page.addInitScript(() => {
    const t = (window.__load = { walk: 0, settled: 0, tasks: [] });
    new PerformanceObserver((l) => t.tasks.push(...l.getEntries().map((e) => [Math.round(e.startTime), Math.round(e.duration)]))).observe({ type: 'longtask', buffered: true });
    const look = () => {
      if (!t.walk) t.walk = window.__stats?.start?.walkableMs ?? 0; // since the page began to load, as performance.now()
      if (!t.settled && window.__ready) t.settled = performance.now();
      if (!t.settled) requestAnimationFrame(look);
    };
    requestAnimationFrame(look);
  });
  await page.goto(`${server.url}?quality=${quality}${o.with ? `&${o.with}` : ''}`, { waitUntil: 'commit' });
  if (o.shots) {
    mkdirSync(resolve(root, o.shots), { recursive: true });
    const shot = (name) => page.screenshot({ path: join(resolve(root, o.shots), `${name}.jpg`), type: 'jpeg', quality: 92 });
    await page.waitForFunction(() => window.__load?.walk > 0, null, { timeout: 120_000, polling: 20 });
    const since = Date.now();
    await shot('0s');
    for (const at of [1, 2, 4, 8]) {
      await new Promise((r) => setTimeout(r, Math.max(0, since + at * 1000 - Date.now())));
      await shot(`${at}s`);
    }
  }
  await page.waitForFunction(() => window.__load?.settled > 0, null, { timeout: 180_000, polling: 250 });
  if (o.shots) await page.screenshot({ path: join(resolve(root, o.shots), 'end.jpg'), type: 'jpeg', quality: 92 });
  const t = await page.evaluate(() => ({ ...window.__load, origin: performance.timeOrigin, own: window.__stats?.start ?? null, slots: window.__stats?.slots ?? null, systems: window.__stats?.systems ?? null, paint: performance.getEntriesByName('first-contentful-paint')[0]?.startTime ?? 0 }));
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
  return { page, context, cdp, said, t, walk, settled: until(t.settled), line: fastestSecond(server.pieces), missing: server.log.filter((e) => e.status >= 400).map((e) => e.path), renderer: await rendererOf(page) };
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
  const expected = information.beforeWalkMB[quality];
  const share = information.beforeWalkMB.share[quality];
  console.log(`\nLoading the production build, ${quality}, ${width} x ${height}`);
  console.log(`  graphics  ${GPUS[4090].label}  [${r.renderer}]`);
  console.log(`  network   ${mbps} Mbps for everything together, ${latency} ms before each answer; busiest second ${r.line.toFixed(1)} Mbps`);
  console.log(`  CPU       main thread slowed ${cpu}x\n`);
  console.log(`  first picture (loading screen)  ${s(r.t.paint)} s`);
  console.log(`  the player can walk             ${s(r.t.walk)} s after ${mb(r.walk.sum)} MB in ${r.walk.files} files   (${expected} MB expected)${runs.length > 1 ? `   all runs: ${runs.map((x) => s(x.t.walk)).join(', ')} s` : ''}`);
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
  if (o.files) for (const e of server.log.filter((e) => e.start <= r.t.origin + r.t.walk).sort((a, b) => a.start - b.start)) console.log(`  ${String(Math.round(e.start - r.t.origin)).padStart(7)} ${String(Math.round(e.end - r.t.origin)).padStart(7)} ${mb(e.sent).padStart(7)}  ${e.path}`);
  if (r.line > mbps * 1.05) failed = !!console.error('[load] the line was faster than it should be, so these times are too good') || true;

  const report = { quality, size: `${width}x${height}`, mbps, latency, cpu, gpu: GPUS[4090].label, renderer: r.renderer, paintMs: r.t.paint, walkMs: r.t.walk, settledMs: r.t.settled, own: r.t.own, beforeWalkMB: r.walk.sum / 1e6, settledMB: r.settled.sum / 1e6, shares: Object.fromEntries(Object.entries(r.walk.by).map(([k, v]) => [k, v / 1e6])), slots: r.t.slots, systems: r.t.systems, tasks: r.t.tasks,
    /** path, MB as sent, [ms from, ms to] since the page began to load */
    files: server.log.map((e) => [e.path, e.sent / 1e6, e.start - r.t.origin, e.end - r.t.origin].map((v) => (typeof v === 'number' ? Math.round(v * 1000) / 1000 : v))), runs: runs.map((x) => x.t.walk) };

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
    const cap = information.totalMB[quality];
    const parts = information.totalMB.share[quality];
    console.log(`\n  after looking around at ${stops.length} places all over campus: ${mb(total)} MB in ${seen.size} files   (${cap} MB expected)`);
    for (const k of [...new Set([...Object.keys(parts), ...Object.keys(by)])]) console.log(`  ${k.padEnd(20)}${mb(by[k] ?? 0).padStart(8)}${String(parts[k] ?? '-').padStart(8)}${(by[k] ?? 0) / 1e6 > (parts[k] ?? 0) + 0.005 ? '   over its share' : ''}`);
    report.totalMB = total / 1e6;
    report.totalShares = Object.fromEntries(Object.entries(by).map(([k, v]) => [k, v / 1e6]));
  }
  if (o.again) {
    await runs.at(-1).context.close();
    line.mbps = mbps;
    const profile = mkdtempSync(join(tmpdir(), 'sjsu-load-'));
    try {
      const first = await load(profile);
      const plain = [...new Set(server.log.filter((e) => e.plain).map((e) => e.path))];
      if (plain.length) failed = !!console.error(`[load] asked for without a hash in the URL, so an old copy could stay for good: ${plain.join(', ')}`) || true;
      await first.context.close(); // writes the cache to disk
      const second = await load(profile);
      const got = server.log.filter((e) => e.sent > 0).sort((a, b) => b.sent - a.sent);
      const text = (x) => `can walk after ${s(x.t.walk)} s and ${mb(x.walk.sum)} MB, everything after ${s(x.t.settled)} s and ${mb(x.settled.sum)} MB`;
      console.log(`\n  first visit   ${text(first)}`);
      console.log(`  second visit  ${text(second)}; ${got.length} files sent, ${server.log.filter((e) => e.status === 304).length} only asked about`);
      console.log(`  sent again: ${got.slice(0, 12).map((e) => `${e.path} ${mb(e.sent)}`).join(', ') || 'nothing'}`);
      report.again = Object.fromEntries([['first', first], ['second', second]].map(([k, x]) => [k, { walkMs: x.t.walk, settledMs: x.t.settled, beforeWalkMB: x.walk.sum / 1e6, settledMB: x.settled.sum / 1e6 }]));
      report.again.sent = got.map((e) => [e.path, e.sent / 1e6]);
      for (const x of [first, second]) for (const e of x.said.errors) failed = !!console.error(`[load] console error: ${e}`) || true;
      await second.context.close();
    } finally {
      rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 500 });
    }
  }
  if (r.missing.length) failed = !!console.error(`[load] not found on the server: ${r.missing.join(', ')}`) || true;
  for (const e of r.said.errors) failed = !!console.error(`[load] console error: ${e}`) || true;
  for (const w of r.said.warnings) console.log(`[load] warning: ${w}`);
  const out = o.out ? resolve(root, o.out) : join(root, '.tmp', 'perf', `load-${quality}-${mbps}mbps-cpu${cpu}.json`);
  mkdirSync(dirname(out), { recursive: true });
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
