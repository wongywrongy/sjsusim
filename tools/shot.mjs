#!/usr/bin/env node
// Screenshot a page in the installed Google Chrome, headless, rendered on the RTX 4090, under the GPU lock.
// Jobs that wait for the same page are taken from one page load by whoever gets the lock first (tools/qa/lib/batch.mjs).
//
//   node tools/shot.mjs <url|file> <out.png> [--size 1920x1080] [--wait ms] [--eval "js"] [--stats]
//                                            [--view "<view>" <out2.png>]... [--allow-errors] [--ready-timeout ms] [--timeout ms]
//
//   <url|file>         http(s)://, file:// or a path to a local .html file.
//   --view "<view>" <png>
//                      One more screenshot from the same page load; repeat it for as many views as you need. Everyone
//                      shares one GPU queue, so prefer this to running the tool once per view. The view is written
//                      like the query string: --view "pos=190,820,-60&look=0,-90&time=9" top.png
//                      The game moves there by itself (window.__view) and shows what a page load with that query
//                      shows: a view without `time` is at the default hour, not at the last view's.
//                      A lab page takes part by defining
//                      `window.__shot = async (query) => { ... }`; it gets the view as an object, { pos: "190,820,-60",
//                      look: "0,-90", time: "9" }, the same hook tools/qa/shots.mjs uses.
//                      For a whole batch of pictures, tools/qa/shots.mjs is quicker still (see tools/qa/README.md).
//   --size WxH         Viewport in CSS pixels; the PNG has exactly this size (device scale factor 1). Default 1920x1080.
//   --eval "js"        Runs in the page after it is ready and before --wait. A returned value is printed as JSON.
//                      Promises are awaited. Quotes, & and % are safe: arguments never pass through a shell.
//   --wait ms          Extra settle time after ready (and after --eval), before each screenshot.
//   --stats            Print window.__stats as one line of JSON ("[shot] stats {...}") after each screenshot, if the
//                      page exposes it.
//   --allow-errors     Console errors and uncaught page errors are still printed, but don't fail the run.
//   --ready-timeout ms How long to wait for window.__ready === true. Default 60000.
//   --timeout ms       Hard limit for the whole run, so a hung page can't hold the GPU. Default: ready-timeout + wait + 90 s.
//
// The ready protocol. Set `window.__ready = false` as early as you can (an inline script in <head> is best) and
// `window.__ready = true` after the first frame that shows loaded data.
//   - __ready becomes true                   -> screenshot.
//   - __ready is defined but never true      -> the PNG is still written (for debugging) and the run FAILS.
//   - __ready is never defined               -> screenshot 1.5 s after the load event (plain pages).
//
// Sharing. A plain job for a page of the dev server (no --eval, no --chrome-arg) also leaves its request in the temp
// directory while it waits. If the job in front is for the same page, it takes these pictures too, from a page load that began
// after this job was started, and this job prints its usual lines and exits early. SHOT_NO_BATCH=1 switches that off.
//
// GPU. The tool reads the unmasked WebGL renderer string from a canvas it creates itself with default context
// attributes, prints it on every run and FAILS unless it contains "RTX 4090". (Another machine can set
// SHOT_GPU_MATCH to its own adapter name; this one must not.)
//
// Lock. If the run is not already under the GPU lock it gets in line, as one small process, and starts itself again when a
// slot is free. "Already under the lock" = the env var SJSU_GPU_LOCKED=1, which tools/lock-run.mjs sets for everything it
// starts, so `node tools/lock-run.mjs gpu -- node tools/shot.mjs ...` works and doesn't deadlock.
//
// Exit codes: 0 ok, 1 console/page errors, 2 usage, 3 not on the 4090, 4 __ready timed out, 5 navigation failed,
//             75 gave up waiting for the lock, 124 hard timeout. Favicon 404s are ignored.
import { existsSync, mkdirSync, statSync } from 'node:fs';
import { basename, dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { runLocked, underLock } from './qa/lib/gpu.mjs';
import { needGpu } from './quiet.mjs';

const self = fileURLToPath(import.meta.url);
const log = (...a) => console.log('[shot]', ...a);
const err = (...a) => console.error('[shot]', ...a);

// Arguments arrive as JSON in an env var on the locked re-run, because lock-run.mjs goes through cmd.exe.
const argv = process.env.SHOT_ARGV ? JSON.parse(process.env.SHOT_ARGV) : process.argv.slice(2);

function usage(msg) {
  if (msg) err(msg);
  err('usage: node tools/shot.mjs <url|file> <out.png> [--size 1920x1080] [--wait ms] [--eval "js"] [--stats] [--view "<view>" <out2.png>]... [--allow-errors] [--ready-timeout ms] [--timeout ms]');
  process.exit(2);
}

function parseArgs(args) {
  const o = { size: [1920, 1080], wait: 0, evals: [], views: [], stats: false, allowErrors: false, readyTimeout: 60_000, timeout: 0, chromeArgs: [], pos: [] };
  const num = (flag, v) => { const n = Number(v); if (!Number.isFinite(n) || n < 0) usage(`${flag} needs a number, got "${v}"`); return n; };
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    const eq = a.startsWith('--') ? a.indexOf('=') : -1;
    const flag = eq > 0 ? a.slice(0, eq) : a;
    const val = () => (eq > 0 ? a.slice(eq + 1) : args[++i] ?? usage(`${flag} needs a value`));
    switch (flag) {
      case '--size': {
        const m = /^(\d+)[x,](\d+)$/i.exec(val());
        if (!m) usage('--size needs WIDTHxHEIGHT, e.g. 1920x1080');
        o.size = [Number(m[1]), Number(m[2])];
        break;
      }
      case '--wait': o.wait = num(flag, val()); break;
      case '--eval': o.evals.push(val()); break;
      case '--view': {
        const text = val();
        const out = args[++i];
        if (!out || out.startsWith('--')) usage('--view needs a view and an output path: --view "pos=0,300,0&look=0,-90" top.png');
        o.views.push({ text, out: resolve(out) });
        break;
      }
      case '--stats': o.stats = true; break;
      case '--allow-errors': o.allowErrors = true; break;
      case '--ready-timeout': o.readyTimeout = num(flag, val()); break;
      case '--timeout': o.timeout = num(flag, val()); break;
      case '--chrome-arg': o.chromeArgs.push(val()); break; // for testing the GPU check; the check itself can't be turned off
      case '-h': case '--help': usage();
      default:
        if (a.startsWith('--')) usage(`unknown option ${a}`);
        o.pos.push(a);
    }
  }
  if (o.pos.length !== 2) usage(o.pos.length < 2 ? 'need a url and an output path' : `unexpected argument "${o.pos[2]}"`);
  let url = o.pos[0];
  if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(url) && !/^(about|data):/i.test(url)) {
    const file = resolve(url);
    if (!existsSync(file)) usage(`"${url}" is not a URL and not an existing file`);
    url = pathToFileURL(file).href;
  }
  o.url = url.replace(/^http:\/\/127\.0\.0\.1:5170\//, 'http://127.0.0.1:45170/'); // the old port: Windows may reserve it
  o.out = resolve(o.pos[1]);
  if (!o.timeout) o.timeout = o.readyTimeout + o.wait + 90_000 + o.views.length * (o.wait + 30_000);
  return o;
}

// ---------- GPU lock ----------

const opts = parseArgs(argv);
const plain = !opts.evals.length && !opts.chromeArgs.length && opts.url.startsWith('http://127.0.0.1:45170/');
const label = `${opts.url} ${1 + opts.views.length} picture(s)`;

if (process.env.SHOT_TICKET) process.exit(await shared(opts)); // our turn, and maybe that of others with it
else if (underLock()) process.exit(await run(opts));
else if (!plain || process.env.SHOT_NO_BATCH === '1') await runLocked(self, label, { SHOT_ARGV: JSON.stringify(argv) });
else {
  const { getInLine } = await import('./qa/lib/batch.mjs');
  await getInLine(requestOf(opts), {
    script: self, label, share: true, env: { SHOT_ARGV: JSON.stringify(argv) },
    report: (out) => { log(`renderer: ${out.renderer}  (Chrome ${out.version})`); return report(out, opts); },
  });
}

// ---------- together with others who wait for the same page ----------

function requestOf(o) {
  const job = (file, move) => ({ name: basename(file), label: basename(file), url: o.url, ...(move === undefined ? {} : { move }), file, size: o.size, wait: o.wait, evals: [], fresh: false, allowErrors: o.allowErrors, stats: o.stats });
  return { tool: 'shot', single: true, readyTimeout: o.readyTimeout, jobs: [job(o.out), ...o.views.map((v) => job(v.out, v.text))] };
}

async function shared(o) {
  const { ownRequest, photograph } = await import('./qa/lib/batch.mjs');
  let exit = 0;
  try {
    await photograph(ownRequest(), {
      limitMs: o.timeout,
      log: (text) => { if (/^(also|a waiting)/.test(text)) log(text); },
      onStart: (out) => log(`renderer: ${out.renderer}  (Chrome ${out.version})`),
      onDone: async (out) => { exit = report(out, o); },
    });
    return exit;
  } catch (e) {
    err(`FAILED: ${Number.isInteger(e.code) ? e.message : e.stack || e.message || e}`);
    return Number.isInteger(e.code) ? e.code : exit || 1;
  }
}

/** The same lines and exit codes as run() below. */
function report(out, o) {
  const [first] = out.results;
  if (first.code === 5) { err(`FAILED: ${first.errors.at(-1)}`); return 5; }
  if (first.ready === 'undefined') log('ready: page never defined window.__ready; continued 1.5 s after load');
  else if (first.ready === 'true') log(out.shared ? `ready: taken along by the job in front of us, after ${(out.waitedMs / 1000).toFixed(0)} s in line` : `ready: window.__ready === true after ${out.startMs + first.loadMs} ms`);
  else if (first.ready === 'never') err(`FAILED: window.__ready was defined but not true after ${o.readyTimeout} ms`);
  const errors = [];
  const warnings = out.results.flatMap((r) => r.warnings);
  for (const w of warnings.slice(0, 20)) log(`warning: ${w}`);
  out.results.forEach((r, i) => {
    const text = i ? o.views[i - 1].text : '';
    const lost = !r.drawn || !existsSync(r.file);
    for (const e of r.errors) if (!e.startsWith('window.__ready was never true')) errors.push(i && r.code === 1 && lost ? `--view "${text}" failed: ${e}` : e);
    if (i && !lost) log(`view: ${text}`);
    if (lost) return;
    log(`wrote ${r.file}  ${o.size[0]}x${o.size[1]}  ${statSync(r.file).size} bytes  (${r.ms} ms)`);
    if (o.stats) log(r.statsText ? `stats ${r.statsText}` : 'stats: page does not expose window.__stats');
  });
  for (const e of errors) err(e);
  if (warnings.length > 20) log(`(${warnings.length - 20} more warnings not shown)`);
  let code = first.code === 4 ? 4 : 0;
  if (!errors.length) log('no console errors');
  else if (o.allowErrors) log(`${errors.length} error(s), ignored because of --allow-errors`);
  else { err(`FAILED: ${errors.length} console/page error(s). Use --allow-errors to take the shot anyway.`); code ||= 1; }
  return code;
}

// ---------- the screenshot ----------

async function run(o) {
  needGpu('a screenshot');
  const { chromium } = await import('playwright-core');
  const want = process.env.SHOT_GPU_MATCH || 'RTX 4090';
  const t0 = Date.now();
  let browser;
  let exit = 0;
  const hard = setTimeout(() => {
    err(`FAILED: hard timeout after ${o.timeout} ms; closing the browser to release the GPU`);
    Promise.resolve(browser?.close()).catch(() => {}).finally(() => process.exit(124));
    setTimeout(() => process.exit(124), 5000).unref();
  }, o.timeout);
  hard.unref();

  try {
    browser = await chromium.launch({
      channel: 'chrome',
      headless: true,
      // Measured on this machine (probe in .tmp/app/gpu-probe.mjs): headless Chrome 159 lands on the 4090 through
      // ANGLE/D3D11 with or without these. They are kept so a driver or Chrome update can't quietly move WebGL to the
      // AMD integrated adapter or to SwiftShader; the string check below is the proof on every run.
      args: ['--use-angle=d3d11', '--force_high_performance_gpu', '--ignore-gpu-blocklist', '--enable-gpu', ...o.chromeArgs],
    });
    const context = await browser.newContext({ viewport: { width: o.size[0], height: o.size[1] }, deviceScaleFactor: 1 });
    // Other agents save files all the time, and the dev server tells every open page to reload when a file it uses
    // changes. Keep that message channel shut, so the page can't be reloaded in the middle of a shot.
    await context.routeWebSocket(/^wss?:\/\/[^/]+\/\?token=/, () => {});
    const page = await context.newPage();

    // 1. Prove which adapter WebGL is on, from our own canvas with default attributes.
    await page.goto('about:blank');
    const gpu = await page.evaluate(() => {
      const gl = document.createElement('canvas').getContext('webgl2');
      if (!gl) return { renderer: null, vendor: null };
      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      const out = {
        renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
        vendor: ext ? gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR),
      };
      gl.getExtension('WEBGL_lose_context')?.loseContext();
      return out;
    });
    log(`renderer: ${gpu.renderer ?? 'NO WEBGL2 CONTEXT'}  (Chrome ${browser.version()})`);
    if (!gpu.renderer || !gpu.renderer.includes(want)) {
      err(`FAILED: WebGL is not on the "${want}". Screenshots must render on the 4090, not the AMD integrated adapter or SwiftShader.`);
      return 3;
    }

    // 2. Collect console errors and page errors from here on.
    const errors = [];
    let warnings = 0;
    const isFavicon = (u) => /\/favicon\.ico(\?|$)/.test(u ?? '');
    page.on('console', (msg) => {
      const type = msg.type();
      if (type !== 'error' && type !== 'warning') return;
      const loc = msg.location();
      const where = loc?.url ? `  (${loc.url}${loc.lineNumber ? ':' + loc.lineNumber : ''})` : '';
      if (type === 'error') {
        if (isFavicon(loc?.url)) return;
        errors.push(`console.error: ${msg.text()}${where}`);
      } else if (++warnings <= 20) {
        log(`warning: ${msg.text()}${where}`);
      }
    });
    page.on('pageerror', (e) => errors.push(`page error: ${e.stack || e.message || e}`));
    page.on('crash', () => errors.push('page crashed'));
    page.on('requestfailed', (req) => {
      if (isFavicon(req.url())) return;
      const why = req.failure()?.errorText ?? 'failed';
      if (why !== 'net::ERR_ABORTED') errors.push(`request failed: ${req.url()}  ${why}`);
    });

    // 3. Load.
    let response;
    try {
      response = await page.goto(o.url, { waitUntil: 'load', timeout: Math.min(o.timeout, 60_000) });
    } catch (e) {
      err(`FAILED: could not load ${o.url}: ${String(e.message).split('\n')[0]}`);
      return 5;
    }
    if (response && response.status() >= 400) {
      err(`FAILED: ${o.url} answered HTTP ${response.status()}`);
      return 5;
    }

    // 4. Ready protocol.
    const readyState = () => page.evaluate(() => (window.__ready === true ? 'true' : typeof window.__ready === 'undefined' ? 'undefined' : 'pending'));
    let state = await readyState();
    for (const end = Date.now() + 1500; state === 'undefined' && Date.now() < end; state = await readyState()) await page.waitForTimeout(100);
    if (state === 'undefined') {
      log('ready: page never defined window.__ready; continued 1.5 s after load');
    } else if (state === 'true') {
      log(`ready: window.__ready === true after ${Date.now() - t0} ms`);
    } else {
      try {
        await page.waitForFunction(() => window.__ready === true, null, { timeout: o.readyTimeout, polling: 100 });
        log(`ready: window.__ready === true after ${Date.now() - t0} ms`);
      } catch {
        err(`FAILED: window.__ready was defined but not true after ${o.readyTimeout} ms (value: ${await page.evaluate(() => String(window.__ready)).catch(() => '?')})`);
        exit = 4;
      }
    }

    // 5. --eval, then --wait.
    for (const js of o.evals) {
      try {
        const value = await page.evaluate(js);
        if (value !== undefined) log(`eval -> ${JSON.stringify(value)}`);
      } catch (e) {
        errors.push(`--eval threw: ${String(e.message).split('\n')[0]}`);
      }
    }
    // 6. Screenshot and stats: the page as loaded, then once more for every --view.
    const shoot = async (out) => {
      if (o.wait) await page.waitForTimeout(o.wait);
      await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(null))))).catch(() => {});
      mkdirSync(dirname(out), { recursive: true });
      await page.screenshot({ path: out, type: 'png', animations: 'allow', caret: 'initial', scale: 'css' });
      log(`wrote ${out}  ${o.size[0]}x${o.size[1]}  ${statSync(out).size} bytes  (${Date.now() - t0} ms)`);
      if (o.stats) {
        const stats = await page.evaluate(() => (typeof window.__stats === 'undefined' ? undefined : JSON.stringify(window.__stats))).catch(() => undefined);
        log(stats === undefined ? 'stats: page does not expose window.__stats' : `stats ${stats}`);
      }
    };
    await shoot(o.out);
    for (const view of o.views) {
      let timer;
      try {
        const hook = await page.evaluate(() => (typeof window.__view === 'function' ? '__view' : typeof window.__shot === 'function' ? '__shot' : ''));
        if (!hook) {
          errors.push(`--view "${view.text}": this page defines neither window.__view(text) nor window.__shot(query), so it has one view per load`);
          continue;
        }
        const late = new Promise((_, reject) => { timer = setTimeout(() => reject(new Error(`window.${hook} did not finish in ${o.readyTimeout} ms`)), o.readyTimeout); });
        const move = hook === '__view' ? page.evaluate((text) => window.__view(text), view.text) : page.evaluate((query) => window.__shot(query), Object.fromEntries(new URLSearchParams(view.text.replace(/^[^?]*\?/, ''))));
        await Promise.race([move, late]);
        log(`view: ${view.text}`);
      } catch (e) {
        errors.push(`--view "${view.text}" failed: ${String(e.message).split('\n')[0]}`);
        continue;
      } finally {
        clearTimeout(timer);
      }
      await shoot(view.out);
    }

    // 7. Errors decide the exit code.
    for (const e of errors) err(e);
    if (warnings > 20) log(`(${warnings - 20} more warnings not shown)`);
    if (errors.length) {
      if (o.allowErrors) log(`${errors.length} error(s), ignored because of --allow-errors`);
      else { err(`FAILED: ${errors.length} console/page error(s). Use --allow-errors to take the shot anyway.`); exit ||= 1; }
    } else {
      log('no console errors');
    }
    return exit;
  } catch (e) {
    err(`FAILED: ${e.stack || e.message || e}`);
    return exit || 1;
  } finally {
    clearTimeout(hard);
    await Promise.resolve(browser?.close()).catch(() => {});
  }
}
