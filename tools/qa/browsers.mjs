#!/usr/bin/env node
// The finished production build in the browsers people have: Chrome, Edge and Firefox, as installed on this machine.
// In each one, at medium and at high: does it start, on which graphics adapter, without console errors, warnings or failed
// requests? Do the W key and the camera work? An interior is loaded too. Do the views look the same as in Chrome? Safari
// can't be tested here, and the report says so.
//   node tools/qa/browsers.mjs [--site DIR] [--out DIR] [--only firefox] [--quality medium,high]
// Without --site it builds the current sources first, into <out>/dist.
import { existsSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import sharp from 'sharp';
import { addBudget } from './lib/budgets.mjs';
import { buildSite, wireBytes } from './lib/build.mjs';
import { hardLimit } from './lib/game.mjs';
import { launchChrome, root, takeGpu, watchErrors, webglRenderer } from './lib/gpu.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { serve } from './lib/serve.mjs';
import { readJson } from './lib/world.mjs';
import { contactSheet, viewQuery } from './shots.mjs';

const o = partArgs({ only: '', quality: 'medium,high' });
const part = startPart('browsers', 'Production build in Chrome, Edge and Firefox', o.out);
if (!o.site) {
  o.site = join(o.out, 'dist');
  const b = await buildSite(o.site);
  if (b.code) { part.add('fail', 'build', `the production build failed: ${b.text.trim().split('\n').slice(-3).join(' ')}`, { rank: 100 }); process.exit(part.finish({ checked: 1 })); }
}

const BROWSERS = [
  { id: 'chrome', name: 'Chrome', channel: 'chrome', adapter: /RTX 4090/ },
  { id: 'edge', name: 'Edge', channel: 'msedge', adapter: /RTX 4090/ },
  // The installed Firefox, driven over WebDriver BiDi. It hides the exact model ("NVIDIA ... or similar").
  { id: 'firefox', name: 'Firefox', channel: 'moz-firefox', adapter: /NVIDIA/ },
].filter((b) => !o.only || o.only.split(',').includes(b.id));
const RUNS = o.quality.split(',').flatMap((quality) => BROWSERS.map((b) => ({ ...b, browser: b.name, id: `${b.id}_${quality}`, name: `${b.name}, ${quality}`, quality })));
const READY_MS = 240_000;
const SLOW_MS = 120_000;

const fixed = readJson(join(root, 'tools/qa/views.json')).views;
const viewOf = (id, time) => { const q = viewQuery(fixed.find((v) => v.id === id).view); q.set('time', String(time)); return decodeURIComponent(q.toString()); };
const VIEWS = [
  { id: 'tower_hall', title: 'Tower Hall 13:00', query: viewOf('tower_hall_lawn', 13) },
  { id: 'king_library', title: 'King Library 17:00', query: viewOf('king_library_plaza', 17) },
  { id: 'campus_village', title: 'Campus Village 22:00', query: viewOf('campus_village', 22) },
  { id: 'student_union_door', title: 'Student Union, south entrance 15:30', query: 'pos=234.8,-115.5&look=329,2&time=15.5' }, // near enough to load the interior
];
const dir = join(o.out, 'browsers');
mkdirSync(dir, { recursive: true });

const site = await serve(o.site);
const seen = [];
let open = null;
let gpu = null;
let relax = () => {};
try {
  const pw = await import('playwright-core');
  gpu = await takeGpu(`qa: production build in ${RUNS.map((b) => b.name).join('; ')}`);
  relax = hardLimit(60_000 + RUNS.length * 200_000, part.id, () => open?.close());
  for (const b of RUNS) {
    const r = { ...b, version: '', errors: [], warnings: [], renderer: null, readyMs: 0, walked: null, looked: null, pictures: {}, stats: null, requests: [] };
    seen.push(r);
    try {
      open = b.browser !== 'Firefox' ? (await launchChrome({ channel: b.channel })).browser : await pw.firefox.launch({ channel: b.channel, headless: true });
      r.version = open.version();
      const context = await open.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
      const page = await context.newPage();
      watchErrors(page, (t) => r.errors.push(t), (t) => r.warnings.push(t));
      page.on('response', (q) => { if (q.status() >= 400 && !/favicon/.test(q.url())) r.errors.push(`HTTP ${q.status()}: ${q.url()}`); });
      site.requests.clear();
      const t0 = Date.now();
      await page.goto(`${site.url}/?quality=${b.quality}`, { waitUntil: 'load', timeout: 60_000 });
      const ready = await page.waitForFunction(() => window.__ready === true, null, { timeout: READY_MS }).then(() => true, () => false);
      r.readyMs = Date.now() - t0;
      r.requests = [...site.requests];
      if (!ready) r.errors.push(`the game was not ready after ${READY_MS / 1000} s${await page.evaluate(() => document.body.innerText.slice(0, 200)).then((t) => (t.trim() ? `; the page says: ${t.trim().replace(/\s+/g, ' ')}` : ''), () => '')}`);
      r.renderer = await webglRenderer(page);
      if (ready) {
        // The real W key, held until the player has gone 1.5 m (at most 6 s: right after loading, frames may still stall).
        const before = await page.evaluate(() => ({ ...window.__game.controller.state }));
        const w0 = Date.now();
        await page.keyboard.down('KeyW');
        await page.waitForFunction((b) => { const s = window.__game.controller.state; return Math.hypot(s.x - b.x, s.z - b.z) > 1.5; }, before, { timeout: 6000 }).catch(() => {});
        await page.keyboard.up('KeyW');
        r.walkMs = Date.now() - w0;
        const after = await page.evaluate(() => ({ ...window.__game.controller.state }));
        r.walked = Math.hypot(after.x - before.x, after.z - before.z);
        for (const v of VIEWS) {
          const drawn = await Promise.race([page.evaluate((q) => window.__view(q), v.query).then(() => true), page.waitForTimeout(60_000).then(() => false)]);
          if (!drawn) r.errors.push(`"${v.title}" was still loading after 60 s`);
          const file = join(dir, `${v.id}_${b.id}.png`);
          await page.screenshot({ path: file, type: 'png' });
          r.pictures[v.id] = file;
        }
        r.stats = await page.evaluate(() => ({ calls: window.__stats.calls, triangles: window.__stats.triangles, textures: window.__stats.textures }));
      }
    } catch (e) {
      r.errors.push(`could not be tested: ${String(e.message).split('\n').slice(0, 2).join(' ')}`);
    }
    await open?.close().catch(() => {});
    open = null;
  }
} finally {
  relax();
  if (gpu) Object.assign(part.numbers, { gpuSeconds: Math.round(gpu.heldMs() / 100) / 10, gpuWaitSeconds: Math.round(gpu.waitedMs / 100) / 10 });
  await gpu?.release();
  await site.close();
}

/** Share of the picture that looks different, on small copies, so single pixels along edges don't count. */
async function difference(a, b) {
  const read = (f) => sharp(f).resize(480, 270, { fit: 'fill' }).removeAlpha().raw().toBuffer();
  const [p, q] = [await read(a), await read(b)];
  let n = 0;
  for (let i = 0; i < p.length; i += 3) if (Math.max(Math.abs(p[i] - q[i]), Math.abs(p[i + 1] - q[i + 1]), Math.abs(p[i + 2] - q[i + 2])) > 40) n++;
  return n / (p.length / 3);
}

const referenceOf = (r) => seen.find((q) => q.quality === r.quality && Object.keys(q.pictures).length === VIEWS.length);
for (const r of seen) {
  const reference = referenceOf(r);
  const who = `${r.browser} ${r.version.split('.')[0]} at ${r.quality}`;
  const errors = [...new Set(r.errors)];
  for (const e of errors) part.add('fail', `error:${r.id}:${e.slice(0, 60)}`, `${who}: ${e.slice(0, 280)}`, { rank: 98 });
  for (const w of new Set(r.warnings.map((t) => t.slice(0, 200)))) if (!/GPU stall due to ReadPixels/.test(w)) part.add('warn', `warning:${r.id}:${w.slice(0, 60)}`, `${who}, warning: ${w}`, { rank: 6 });
  if (!errors.length) part.add('pass', `start:${r.id}`, `${who}: no console errors, no failed requests, ready after ${(r.readyMs / 1000).toFixed(1)} s on this machine's RTX 4090`);
  if (r.readyMs > SLOW_MS) part.add('warn', `slow:${r.id}`, `${who} needed ${(r.readyMs / 1000).toFixed(0)} s until the game was ready`, { rank: 40 });
  if (r.renderer && !r.adapter.test(r.renderer)) part.add('fail', `adapter:${r.id}`, `${who} drew on "${r.renderer}", which is not the adapter it should use here`, { rank: 60 });
  if (r.walked !== null) {
    if (r.walked < 1.2) part.add('fail', `keys:${r.id}`, `${who}: the W key held for ${(r.walkMs / 1000).toFixed(1)} s moved the player only ${r.walked.toFixed(2)} m`, { rank: 85 });
    else part.add('pass', `keys:${r.id}`, `${who}: the W key walks (${r.walked.toFixed(1)} m in ${(r.walkMs / 1000).toFixed(1)} s)`);
  }
  if (reference && r !== reference && Object.keys(r.pictures).length) {
    const off = [];
    for (const v of VIEWS) if (r.pictures[v.id]) off.push([v, await difference(reference.pictures[v.id], r.pictures[v.id])]);
    const [v, worst] = off.sort((p, q) => q[1] - p[1])[0];
    part.numbers[`differenceTo${reference.browser}_${r.id}`] = Math.round(worst * 1e4) / 1e4;
    if (worst > 0.08) part.add(worst > 0.3 ? 'fail' : 'warn', `looks:${r.id}`, `${who} looks different from ${reference.browser} on ${(worst * 100).toFixed(0)}% of "${v.title}"`, { rank: 50, pictures: [reference.pictures[v.id], r.pictures[v.id]] });
    else part.add('pass', `looks:${r.id}`, `${who} looks like ${reference.browser}: at most ${(worst * 100).toFixed(1)}% of a picture differs`);
  }
}

part.notTested.push('Safari on Mac, iPhone and iPad: there is no Safari for Windows. Someone with a Mac or an iPhone has to open the game once', 'Phones and touch controls', 'Browsers with a visible window: all of this ran headless');
const first = seen.find((r) => r.requests.length);
if (first) {
  const bytes = first.requests.reduce((a, [, n]) => a + n, 0);
  const wire = first.requests.reduce((a, [p]) => a + wireBytes(o.site, p === '/' ? 'index.html' : p.slice(1)), 0);
  addBudget(part, 'beforeWalkMB', Math.round(wire / 1e4) / 100, 'download before the player can move, in MB', { digits: 1 });
  Object.assign(part.numbers, { firstLoadRequests: first.requests.length, firstLoadMB: Math.round(bytes / 1e4) / 100, firstLoadGzippedMB: Math.round(wire / 1e4) / 100 });
}
part.numbers.browsers = seen.map((r) => ({ name: r.browser, quality: r.quality, version: r.version, errors: [...new Set(r.errors)].length, warnings: new Set(r.warnings).size, renderer: r.renderer, readyMs: r.readyMs, ...r.stats }));

const sheet = join(o.out, 'browsers.jpg');
const cells = VIEWS.flatMap((v) => seen.map((r) => ({ file: r.pictures[v.id], label: `${v.title}, ${r.name}`, note: r.version.split('.')[0], bad: r.errors.length > 0 }))).filter((c) => c.file && existsSync(c.file));
if (cells.length) await contactSheet(cells, sheet, { columns: seen.length, title: 'The production build in each browser' });
process.exitCode = part.finish({
  checked: seen.filter((r) => r.version).length, pictures: cells.length ? [sheet] : [],
  summary: `${seen.map((r) => `${r.browser} ${r.version.split('.')[0] || 'did not start'} at ${r.quality}: ${new Set(r.errors).size} errors, ${new Set(r.warnings).size} warnings`).join('; ')}. First load ${part.numbers.firstLoadMB ?? '?'} MB (${part.numbers.firstLoadGzippedMB ?? '?'} MB gzipped). Safari was NOT tested. GPU ${part.numbers.gpuSeconds} s.`,
});
