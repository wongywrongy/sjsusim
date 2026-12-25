#!/usr/bin/env node
// Frame times on the weak graphics chip of this PC: "AMD integrated GPU, stand-in, not a MacBook Air".
//
//   node tools/assets/measure-amd.mjs                        medium, 1920 x 1080, standing at six places
//   --quality low|medium|high     --size 1280x720     --seconds 2     --cpu 4 (slow the main thread)
//   --view "pos=48,58&look=90,2&time=8.5"                    this place only
//   --with "without=trees"                                   options of the page: what does one part cost?
//   --url http://127.0.0.1:5170/labs/light/                  another page that runs the game
//
// Chrome picks the chip by its number (lib/chrome.mjs), and the script stops if WebGL reports anything else. It runs
// under the lock "igpu", next to the 4090's. The frame rate is not limited to the screen's here:
//   main thread   what the page itself does per frame
//   GPU           drawing time, from the graphics driver (EXT_disjoint_timer_query)
//   frame         from one frame to the next, flat out. The larger of the two, plus Chrome's own work
// Use it to compare: before and after a change, one view with another, with and without a part. On paper this chip has
// about a quarter of an M1's arithmetic, so a frame that takes 60 ms here is not proof that a MacBook Air fails, and
// nobody has measured one.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { GPUS, argvOf, listen, noReloads, openChrome, parseArgs, rendererOf, root, slowCpu, underLock } from './lib/chrome.mjs';

const VIEWS = {
  'start view': '',
  'Tower Hall lawn': 'pos=60,20&look=300,4&time=10',
  'Student Union': 'pos=130,-60&look=60,4&time=15',
  'King Library': 'pos=-150,-95&look=330,8&time=15',
  'street with houses': 'pos=60,420&look=180,2&time=17',
  'from above': 'pos=40,60,260&look=0,-20&time=11',
};

const o = parseArgs(argvOf());
const quality = o.quality ?? 'medium';
const [width, height] = (o.size ?? (quality === 'low' ? '1280x720' : quality === 'high' ? '2560x1440' : '1920x1080')).split('x').map(Number);
const seconds = Number(o.seconds ?? 2);
const cpu = Number(o.cpu ?? 1);
if (o._.length || !['low', 'medium', 'high'].includes(quality) || !width || !height || !(seconds > 0) || !(cpu >= 1)) {
  console.error('usage: node tools/assets/measure-amd.mjs [--quality low|medium|high] [--size 1920x1080] [--seconds 2] [--cpu 4] [--view "pos=..."] [--with "without=trees"] [--url ...]');
  process.exit(2);
}
await underLock(fileURLToPath(import.meta.url), GPUS.amd.lock);

const browser = await openChrome('amd', ['--disable-frame-rate-limit', '--disable-gpu-vsync']);
const hard = setTimeout(() => {
  console.error('[amd] FAILED: took too long; closing the browser');
  void browser.close().finally(() => process.exit(124));
}, 300_000);
let failed = false;
try {
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
  await noReloads(context);
  const page = await context.newPage();
  const { errors } = listen(page);
  await page.addInitScript(() => {
    // Every animation callback goes through here. While `on`, each frame leaves its start, its length and a timer query.
    const probe = (window.__probe = { on: false, frames: [], queries: [] });
    const raf = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (cb) =>
      raf((now) => {
        if (!probe.on || probe.busy) return cb(now);
        const { gl, ext } = probe;
        probe.busy = true;
        const q = ext && gl.createQuery();
        if (q) gl.beginQuery(ext.TIME_ELAPSED_EXT, q);
        const t0 = performance.now();
        try {
          cb(now);
        } finally {
          const t1 = performance.now();
          if (q) gl.endQuery(ext.TIME_ELAPSED_EXT);
          if (q) probe.queries.push(q);
          probe.frames.push([t0, t1 - t0]);
          probe.busy = false;
        }
      });
    probe.measure = async (ms) => {
      const gl = (probe.gl = window.__game.ctx.renderer.getContext());
      const ext = (probe.ext = gl.getExtension('EXT_disjoint_timer_query_webgl2'));
      probe.frames = [];
      probe.queries = [];
      probe.on = true;
      await new Promise((r) => setTimeout(r, ms));
      probe.on = false;
      for (let i = 0; i < 100 && probe.queries.length && !gl.getQueryParameter(probe.queries.at(-1), gl.QUERY_RESULT_AVAILABLE); i++) await new Promise((r) => setTimeout(r, 20));
      const broken = ext ? gl.getParameter(ext.GPU_DISJOINT_EXT) : true;
      const gpu = broken ? [] : probe.queries.map((q) => gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6);
      for (const q of probe.queries) gl.deleteQuery(q);
      const s = window.__stats;
      return { main: probe.frames.map((f) => f[1]), frame: probe.frames.slice(1).map((f, i) => f[0] - probe.frames[i][0]), gpu, calls: s.calls, triangles: s.triangles, buffer: [gl.drawingBufferWidth, gl.drawingBufferHeight] };
    };
  });
  const url = new URL(o.url ?? 'http://127.0.0.1:5170/');
  url.searchParams.set('quality', quality);
  url.searchParams.set('ui', '0');
  for (const [k, v] of new URLSearchParams(o.with ?? '')) url.searchParams.set(k, v);
  const t0 = Date.now();
  await page.goto(url.href, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 90_000, polling: 100 });
  const renderer = await rendererOf(page);
  if (cpu > 1) await slowCpu(await context.newCDPSession(page), cpu);

  const since = (t) => ((Date.now() - t) / 1000).toFixed(0);
  console.log(`[amd] the game is up, ${since(t0)} s after opening the page`);
  const at = (list, p) => [...list].sort((a, b) => a - b)[Math.min(list.length - 1, Math.floor(list.length * p))] ?? Number.NaN;
  const lines = [];
  for (const [name, view] of Object.entries(o.view === undefined ? VIEWS : { [o.view]: o.view })) {
    const t1 = Date.now();
    await page.evaluate((q) => window.__view(q), view);
    const loaded = since(t1);
    await page.evaluate(() => window.__probe.measure(300)); // the chip needs a moment to reach its full clock
    const m = await page.evaluate((ms) => window.__probe.measure(ms), seconds * 1000);
    lines.push({ name, frames: m.main.length, calls: m.calls, triangles: m.triangles, main: at(m.main, 0.5), gpu: at(m.gpu, 0.5), gpu95: at(m.gpu, 0.95), frame: at(m.frame, 0.5), frame95: at(m.frame, 0.95), buffer: m.buffer });
    console.log(`[amd] ${name}: everything there after ${loaded} s; ${m.main.length} frames measured, GPU ${at(m.gpu, 0.5).toFixed(1)} ms, main thread ${at(m.main, 0.5).toFixed(1)} ms`);
  }
  const n = (v, d = 1) => (Number.isNaN(v) ? '-' : v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }));
  console.log(`\n${GPUS.amd.label}\n  [${renderer}]\n  ${quality}, drawn at ${lines[0].buffer.join(' x ')}${cpu > 1 ? `, main thread slowed ${cpu}x` : ''}${o.with ? `, ${o.with}` : ''}; standing still, frame rate not limited; milliseconds\n`);
  console.log(`  ${''.padEnd(22)}${['draw calls', 'triangles', 'main thread', 'GPU', 'GPU p95', 'frame', 'frame p95'].map((h) => h.padStart(12)).join('')}`);
  for (const l of lines) console.log(`  ${l.name.slice(0, 21).padEnd(22)}${[n(l.calls, 0), n(l.triangles, 0), n(l.main), n(l.gpu), n(l.gpu95), n(l.frame), n(l.frame95)].map((v) => v.padStart(12)).join('')}`);
  if (lines.some((l) => Number.isNaN(l.gpu))) console.log('\n  No GPU times: the driver gave none, or its clock changed while measuring. Go by "frame".');
  for (const e of errors) failed = !!console.error(`[amd] console error: ${e}`) || true;
  const out = join(root, '.tmp', 'perf', `amd-${quality}-${width}x${height}${cpu > 1 ? `-cpu${cpu}` : ''}${o.with ? `-${o.with.replace(/[^a-z0-9]+/gi, '')}` : ''}.json`);
  mkdirSync(join(root, '.tmp', 'perf'), { recursive: true });
  writeFileSync(out, JSON.stringify({ label: GPUS.amd.label, renderer, quality, width, height, cpu, with: o.with ?? '', lines }, null, 2));
  console.log(`\n[amd] wrote ${out}`);
} catch (e) {
  console.error(`[amd] FAILED: ${e.stack ?? e}`);
  failed = true;
} finally {
  clearTimeout(hard);
  await browser.close().catch(() => {});
}
process.exit(failed ? 1 : 0);
