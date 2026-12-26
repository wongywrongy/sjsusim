#!/usr/bin/env node
// The game's own benchmark (?bench=1, src/bench), twice in a visible Chrome with a fresh page each time, and whether the two
// runs agree within 5%. The RTX 4090 says nothing about a laptop's speed; this checks the ruler, not the game.
//   node tools/audit/bench.mjs [--site DIR] [--runs 2] [--laps 1] [--quality medium] [--cpu 1] [--size 1920x1080] [--out .tmp/audit/bench]
// Without --site it builds the current sources into <out>/dist. --cpu 4 slows the main thread four times. It takes every
// slot of the GPU lock, so nothing else of ours draws meanwhile. Leave the window in front.
// --headless and --browser firefox are for trying it out, not for numbers.
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { argvOf, listen, parseArgs, root, slowCpu, underLock } from '../assets/lib/chrome.mjs';
import { serve } from '../qa/lib/serve.mjs';
import { needGpu } from '../quiet.mjs';

const o = { runs: '2', laps: '1', quality: 'medium', cpu: '1', size: '1920x1080', out: '.tmp/audit/bench', browser: 'chrome', ...parseArgs(argvOf(), ['headless', 'one-slot']) };
const out = resolve(root, o.out);
mkdirSync(out, { recursive: true });
if (!o.site && !process.env.PERF_LOCK) {
  const b = spawnSync(process.execPath, [join(root, 'node_modules/vite/bin/vite.js'), 'build', '--outDir', join(out, 'dist'), '--emptyOutDir'], { cwd: root, encoding: 'utf8' });
  if (b.status) {
    console.error(`${b.stdout}\n${b.stderr}`.trim().split('\n').slice(-8).join('\n'));
    process.exit(1);
  }
}
process.env.SJSU_NO_SERVER = '1';
await underLock(fileURLToPath(import.meta.url), 'gpu');

// ---------- the other three slots ----------
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const alive = (pid) => { try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } };
const base = join(tmpdir(), 'sjsu-campus-gpu');
const mine = [];
process.on('exit', () => mine.forEach((d) => rmSync(d, { recursive: true, force: true })));
for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(sig, () => process.exit(1));
const ownerOf = (dir) => { try { return JSON.parse(readFileSync(join(dir, 'owner.json'), 'utf8')).pid; } catch { return 0; } };
if (!o['one-slot']) {
  const until = Date.now() + 45 * 60_000;
  for (let told = false; ; ) {
    const missing = [0, 1, 2, 3].map((i) => `${base}${i ? `-${i}` : ''}.lock`).filter((d) => !mine.includes(d) && ownerOf(d) !== process.ppid);
    if (!missing.length) break;
    for (const d of missing) {
      try {
        mkdirSync(d);
        writeFileSync(join(d, 'owner.json'), JSON.stringify({ pid: process.pid, cmd: 'tools/audit/bench.mjs (needs a quiet card)', since: new Date().toISOString() }));
        mine.push(d);
      } catch {
        const pid = ownerOf(d);
        if (pid && !alive(pid)) rmSync(d, { recursive: true, force: true });
      }
    }
    if (!told && mine.length < missing.length) console.log('waiting until the other jobs on the graphics card are done');
    told = true;
    if (Date.now() > until) throw new Error('the graphics card did not get free in 45 minutes');
    await sleep(1000);
  }
}

// ---------- the runs ----------
needGpu('the benchmark');
const pw = await import('playwright-core');
const [width, height] = o.size.split('x').map(Number);
const site = await serve(o.site ? resolve(root, o.site) : join(out, 'dist'));
const results = [];
let failed = false;
try {
  for (let i = 1; i <= Number(o.runs); i++) {
    const firefox = o.browser === 'firefox';
    // Without the mark of automation the page treats this browser like a player's.
    const browser = firefox
      ? await pw.firefox.launch({ channel: 'moz-firefox', headless: !!o.headless })
      : await pw.chromium.launch({ channel: 'chrome', headless: !!o.headless, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--force_high_performance_gpu', '--disable-blink-features=AutomationControlled', '--window-position=0,0', `--window-size=${width + 16},${height + 90}`] });
    try {
      const context = await browser.newContext(o.headless ? { viewport: { width, height }, deviceScaleFactor: 1 } : { viewport: null });
      const page = await context.newPage();
      const said = listen(page);
      await page.goto(`${site.url}/?bench=${o.laps}&quality=${o.quality}`, { waitUntil: 'commit' });
      await page.bringToFront();
      const is = (states, ms) => page.waitForFunction((s) => s.includes(window.__bench?.state), states, { timeout: ms, polling: 500 });
      await is(['ready'], 240_000);
      if (Number(o.cpu) > 1) await slowCpu(await context.newCDPSession(page), Number(o.cpu));
      await page.screenshot({ path: join(out, `run${i}_start.png`) });
      await page.getByRole('button', { name: 'Start' }).click();
      await is(['done', 'invalid'], (Number(o.laps) + 1) * 60_000 * 2.5 + 600_000);
      const run = await page.evaluate(() => ({ ...window.__bench, webdriver: navigator.webdriver }));
      await page.screenshot({ path: join(out, `run${i}_result.png`) });
      if (run.result) {
        await page.getByRole('button', { name: 'Copy as text' }).click();
        await sleep(300);
        run.copied = await page.locator('#bench [role=status]').textContent();
      }
      run.errors = said.errors;
      writeFileSync(join(out, `run${i}.json`), JSON.stringify(run, null, 1));
      results.push(run);
      console.log(`run ${i}: ${run.state}${run.invalid ? `, ${run.invalid}` : ''}, steps a leg ${run.legs.map((l) => l.steps).join(' ')}, waited ${run.legs.map((l) => l.waited.toFixed(0)).join(' ')} s, automation ${run.webdriver}, button says "${run.copied}"${said.errors.length ? `, ERRORS ${said.errors.slice(0, 3).join(' | ')}` : ''}`);
      if (run.state !== 'done' || said.errors.length) failed = true;
      if (run.result) console.log(`  ${run.result.verdict.says} ${run.result.verdict.why}\n  ${JSON.stringify(run.result.setup)}`);
    } finally {
      await browser.close();
    }
  }
} finally {
  await site.close();
}

// ---------- side by side ----------
const [a, b] = results.map((r) => r.result);
if (a && b) {
  const LIMIT = 5;
  const show = (v) => (v === null ? 'n/a' : v >= 1000 ? Math.round(v).toLocaleString('en-US') : v.toFixed(2));
  let apart = 0;
  const line = (name, x, y, counts) => {
    const off = x === null || y === null ? (x === y ? 0 : 100) : x === y ? 0 : (Math.abs(x - y) / ((x + y) / 2)) * 100;
    if (counts && off > LIMIT) apart++;
    console.log(`${name.padEnd(34)}${show(x).padStart(12)}${show(y).padStart(12)}${`${off.toFixed(1)}%`.padStart(9)}${off > LIMIT ? '  APART' : ''}`);
  };
  console.log(`\n${''.padEnd(34)}${'run 1'.padStart(12)}${'run 2'.padStart(12)}${'apart'.padStart(9)}`);
  const NAMES = { triangles: 'triangles', draws: 'draw calls', textureMB: 'texture MB', cpu: 'CPU ms', gpu: 'GPU ms', worstMs: 'worst 1%, ms', worstFps: 'worst 1%, fps', longestMs: 'longest frame, ms', fps: 'average fps' };
  for (const part of ['full', 'half']) for (const [key, name] of Object.entries(NAMES)) line(`${part}: ${name}`, a[part][key], b[part][key], key !== 'longestMs' && key !== 'worstFps');
  console.log('\nplace by place, full resolution');
  a.places.forEach((p, i) => { for (const key of ['triangles', 'draws', 'cpu', 'gpu', 'worstMs']) line(`${p.id}: ${NAMES[key]}`, p.full[key], b.places[i].full[key], false); });
  console.log(apart ? `\n${apart} of the numbers are more than ${LIMIT}% apart.` : `\nThe two runs agree within ${LIMIT}%.`);
  if (apart) failed = true;
}
process.exit(failed ? 1 : 0);
