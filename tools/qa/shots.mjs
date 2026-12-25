#!/usr/bin/env node
// Many screenshots from one Chrome start and, where the page allows it, one page load. Examples: tools/qa/README.md
//
//   node tools/qa/shots.mjs <list.json | set name | -> [options]        "-" reads the list from stdin
//
//   --out DIR          Where relative "file" paths go. Default .tmp/qa/shots/<list name>
//   --base URL         Site the pictures are taken from. Default http://127.0.0.1:5170 (the shared dev server)
//   --only a,b         Only shots whose name or file contains one of these
//   --times 13,22      Views only: take each view at these hours instead of the ones in the list
//   --size 1920x1080   Default size for shots that don't set their own
//   --wait MS          Extra settle time for every shot
//   --quality LEVEL    Views only: low | medium | high
//   --sheet [FILE]     Also write a labeled contact sheet (default <out>/_sheet.jpg)
//   --json FILE        Write what happened per shot: errors, camera position, draw calls, timing
//   --allow-errors     Report console errors but don't fail
//   --strict-views     Fail a shot if the camera had to be moved out of a wall
//   --ready-timeout MS (60000)   --timeout MS (whole run; default 90 s + 20 s per shot)
//
// A list is an array of shots, or { "defaults": {...}, "shots": [...] }. A shot:
//   view   "?pos=x,z&look=yaw,pitch&time=13" or { "pos": [x, z] | [x, y, z], "look": [yaw, pitch], "time": 13 }  (the game)
//   url    a path on the base site ("/labs/facade/?cam=2"), a full URL, or a local .html file      (default "/")
//   file   output picture, .png .jpg or .webp      name   label for the sheet; names the file if "file" is missing
//   size   "1280x720"    wait   ms    eval   JavaScript (or a list) to run before the picture    fresh   true = reload first
//
// When is a page reused? The game moves with window.__game, so every view at one quality shares one load. On other pages,
// shots with the same url share the load, so evals add up; "fresh": true starts clean. A lab that defines
// window.__shot = async (query) => {...} also gets url changes that differ only in the query without a reload.
//
// Exit codes: 0 ok, 1 console or page errors, 2 usage, 3 not on the 4090, 4 a page never got ready, 5 a page didn't load,
//             75 gave up waiting for the GPU lock, 124 hard timeout.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { basename, dirname, extname, isAbsolute, join, relative, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import sharp from 'sharp';
import { DEV_SERVER, QaError, launchChrome, root, takeGpu, watchErrors } from './lib/gpu.mjs';

const VIEW_KEYS = ['pos', 'look', 'time', 'fly'];

// ---------- reading a list ----------

const sizeOf = (v, what) => {
  if (Array.isArray(v) && v.length === 2) return v.map(Number);
  const m = /^(\d+)[x,](\d+)$/i.exec(String(v));
  if (!m) throw new QaError(`${what}: size needs WIDTHxHEIGHT, got "${v}"`, 2);
  return [Number(m[1]), Number(m[2])];
};

export const clock = (h) => {
  const m = Math.round(h * 60);
  return `${String(Math.floor(m / 60) % 24).padStart(2, '0')}${String(m % 60).padStart(2, '0')}`;
};

/** A view as a query string. Accepts "?pos=..", "pos=..", or an object. */
export function viewQuery(v) {
  const q = new URLSearchParams(typeof v === 'string' ? v.replace(/^.*\?/, '') : '');
  if (v && typeof v === 'object') for (const [k, x] of Object.entries(v)) if (x !== undefined && x !== null) q.set(k, Array.isArray(x) ? x.join(',') : String(x));
  return q;
}

/** Turn a parsed list into plain jobs. Throws QaError(2) with the shot's name on anything wrong. */
export function planShots(list, opts = {}) {
  const spec = Array.isArray(list) ? { shots: list } : list;
  const defaults = { ...(spec.defaults ?? {}) };
  let shots = (spec.shots ?? spec.views ?? []).map((s) => ({ ...defaults, ...s }));
  if (!shots.length) throw new QaError('the list has no shots', 2);
  const times = opts.times ?? spec.times;
  if (times?.length) shots = shots.flatMap((s) => (s.view && viewQuery(s.view).get('time') === null ? times.map((t) => ({ ...s, time: t.hours ?? t, timeName: t.name })) : [s]));
  const used = new Set();
  const jobs = shots.map((s, i) => {
    const label = s.name ?? s.file ?? `shot ${i + 1}`;
    const base = opts.base ?? DEV_SERVER;
    let url = s.url ?? '/';
    if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(url)) url = !url.startsWith('/') && existsSync(resolve(url)) ? pathToFileURL(resolve(url)).href : new URL(url, base.endsWith('/') ? base : base + '/').href;
    const u = new URL(url);
    if (s.view !== undefined) for (const [k, v] of viewQuery(s.view)) u.searchParams.set(k, v);
    if (s.time !== undefined) u.searchParams.set('time', String(s.time));
    const quality = s.quality ?? opts.quality;
    if (quality) u.searchParams.set('quality', quality);
    const stamp = s.time !== undefined ? `_${clock(Number(s.time))}` : '';
    let file = s.file ?? `${String(label).replace(/[^\w.-]+/g, '_').toLowerCase()}${stamp}.png`;
    if (s.file && stamp && times?.length) file = file.replace(/(\.\w+)$/, `${stamp}$1`);
    if (!/\.(png|jpe?g|webp)$/i.test(file)) throw new QaError(`${label}: "file" must end in .png, .jpg or .webp`, 2);
    file = isAbsolute(file) ? file : resolve(opts.out ?? '.', file);
    if (used.has(file.toLowerCase())) throw new QaError(`${label}: two shots write ${file}`, 2);
    used.add(file.toLowerCase());
    return {
      name: s.name ?? basename(file, extname(file)),
      label: `${s.title ?? s.name ?? basename(file, extname(file))}${s.time !== undefined ? `  ${s.timeName ?? ''} ${clock(Number(s.time)).replace(/(\d\d)$/, ':$1')}` : ''}`,
      url: u.href.replace(/%2C/gi, ','),
      file,
      size: sizeOf(s.size ?? opts.size ?? [1920, 1080], label),
      wait: Number(s.wait ?? 0) + Number(opts.wait ?? 0),
      evals: s.eval === undefined ? [] : [].concat(s.eval),
      fresh: s.fresh === true,
      allowErrors: s.allowErrors === true || opts.allowErrors === true,
      viewId: s.id ?? s.name,
    };
  });
  const only = opts.only;
  return only?.length ? jobs.filter((j) => only.some((o) => j.name.toLowerCase().includes(o) || basename(j.file).toLowerCase().includes(o))) : jobs;
}

export function loadList(name) {
  if (name === '-') return { list: JSON.parse(readFileSync(0, 'utf8')), title: 'stdin' };
  const here = dirname(fileURLToPath(import.meta.url));
  const file = [resolve(name), join(here, `${name}.json`), join(here, 'sets', `${name}.json`)].find((f) => /\.json$/i.test(f) && existsSync(f));
  if (!file) throw new QaError(`"${name}" is neither a .json file nor a set in tools/qa/ or tools/qa/sets/`, 2);
  try {
    return { list: JSON.parse(readFileSync(file, 'utf8').replace(/^\uFEFF/, '')), title: basename(file, '.json') };
  } catch (e) {
    throw new QaError(`${file}: ${e.message}`, 2);
  }
}

// ---------- in the page ----------

/** Move the game's camera without a reload, by the same rules as its URL parameters. Returns what it did. */
function moveInPage({ pos, look, time, fly }) {
  const g = window.__game;
  let snapped = 0;
  if (pos) {
    const [x, y, z] = pos.length === 3 ? pos : [pos[0], null, pos[1]];
    const eye = g.ctx.groundAt(x, z) + 1.65;
    if (fly || (y !== null && y > eye + 0.5)) g.controller.flyTo(x, y ?? eye, z);
    else snapped = g.controller.teleport(x, z) ?? 0;
  }
  if (look) g.look(look[0], look[1] ?? 0);
  if (time !== null) g.setTime(time);
  return snapped;
}

/** Resolve after a few frames with nothing new arriving: no change in geometries, textures or shader programs. */
function settleInPage({ frames, timeout, neverReady }) {
  return new Promise((done) => {
    const t0 = performance.now();
    const signature = () => { const s = window.__stats; return s ? `${s.geometries}|${s.textures}|${s.programs}` : ''; };
    let last = signature();
    let same = 0;
    const tick = () => {
      const now = signature();
      same = now === last ? same + 1 : 0;
      last = now;
      const busy = (window.__ready === false && !neverReady) || (typeof window.__game?.busy === 'function' && !!window.__game.busy());
      if (same >= frames && !busy) return done(true);
      if (performance.now() - t0 > timeout) return done(false);
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
}

function readInPage() {
  const g = window.__game;
  let stats = null;
  try { stats = window.__stats ? JSON.parse(JSON.stringify(window.__stats)) : null; } catch { /* not plain data */ }
  if (stats) { delete stats.world; delete stats.systems; }
  return { token: window.__qaPage ?? null, view: typeof g?.view === 'function' ? g.view() : null, mode: g?.controller?.state?.mode ?? null, stats };
}

// ---------- taking them ----------

/**
 * Take every job's picture in one browser. Returns one result per job; a bad shot is recorded and the rest go on.
 * `hooks.onCapture(job, pngBuffer, result, page)` runs under the lock right after each picture; keep it short.
 */
export async function takeShots(browser, jobs, { readyTimeout = 60_000, settleFrames = 4, strictViews = false, log = () => {}, onCapture } = {}) {
  const results = [];
  const writes = [];
  let page = null;
  let cdp = null;
  let current = null; // result that errors are charged to
  let pageKey = '';
  let pageUrl = null;
  let pageSize = '';
  let token = 0;
  const inflight = new Set();
  const context = await browser.newContext({ viewport: { width: jobs[0].size[0], height: jobs[0].size[1] }, deviceScaleFactor: 1 });
  // Other agents save files all the time. Swallow Vite's reload socket so the page can't be reloaded in mid-batch.
  await context.routeWebSocket(/^wss?:\/\/[^/]+\/\?token=/, () => {});

  const keyOf = (job) => {
    const u = new URL(job.url);
    for (const k of VIEW_KEYS) u.searchParams.delete(k);
    return u.href;
  };
  const drop = async () => {
    inflight.clear();
    const old = page;
    page = cdp = pageUrl = null;
    pageKey = '';
    await old?.close().catch(() => {});
  };
  const open = async (job, result) => {
    await drop();
    page = await context.newPage();
    pageSize = '';
    await resize(job);
    const mine = page;
    watchErrors(page, (text) => { if (page === mine && current) current.errors.push(text); }, (text) => { if (page === mine && current) current.warnings.push(text); });
    page.on('request', (r) => { if (!/^(data|blob):/.test(r.url())) inflight.add(r); });
    page.on('requestfinished', (r) => inflight.delete(r));
    page.on('requestfailed', (r) => inflight.delete(r));
    const id = ++token;
    let response;
    try {
      response = await page.goto(job.url, { waitUntil: 'load', timeout: 60_000 });
    } catch (e) {
      throw new QaError(`could not load ${job.url}: ${String(e.message).split('\n')[0]}`, 5);
    }
    if (response && response.status() >= 400) throw new QaError(`${job.url} answered HTTP ${response.status()}`, 5);
    const state = () => page.evaluate(() => (window.__ready === true ? 'true' : typeof window.__ready === 'undefined' ? 'undefined' : 'pending'));
    let s = await state();
    for (const end = Date.now() + 1500; s === 'undefined' && Date.now() < end; s = await state()) await page.waitForTimeout(50);
    if (s === 'pending') {
      try {
        await page.waitForFunction(() => window.__ready === true, null, { timeout: readyTimeout, polling: 'raf' });
      } catch {
        result.errors.push(`window.__ready was never true (waited ${readyTimeout} ms)`);
        result.code = 4;
      }
    }
    await page.evaluate((t) => { window.__qaPage = t; }, id);
    cdp = await context.newCDPSession(page);
    pageKey = keyOf(job);
    pageUrl = job.url;
    result.loaded = true;
  };
  const resize = async (job) => {
    if (pageSize === job.size.join('x')) return;
    await page.setViewportSize({ width: job.size[0], height: job.size[1] });
    pageSize = job.size.join('x');
  };
  const alive = () => page.evaluate(() => window.__qaPage ?? null).then((t) => t === token, () => false);

  const show = async (job, result) => {
    const url = new URL(job.url);
    let reuse = false;
    if (page && !job.fresh && (await alive())) {
      const canMove = await page.evaluate(() => ({ game: typeof window.__game?.controller?.teleport === 'function' && typeof window.__game?.look === 'function', shot: typeof window.__shot === 'function' }));
      const samePath = pageUrl && new URL(pageUrl).origin + new URL(pageUrl).pathname === url.origin + url.pathname;
      reuse = pageUrl === job.url || (canMove.game && pageKey === keyOf(job)) || (canMove.shot && samePath);
      if (reuse) {
        await resize(job);
        if (canMove.shot) await page.evaluate((q) => window.__shot(q), Object.fromEntries(url.searchParams));
        else if (canMove.game) {
          const nums = (k) => url.searchParams.get(k)?.split(',').map(Number) ?? null;
          await page.evaluate(moveInPage, { pos: nums('pos'), look: nums('look'), time: url.searchParams.has('time') ? Number(url.searchParams.get('time')) : null, fly: url.searchParams.get('fly') === '1' });
        }
        pageUrl = job.url;
      }
    }
    if (!reuse) await open(job, result);
  };

  const settle = async (result) => {
    const end = Date.now() + 20_000;
    for (;;) {
      const ok = await page.evaluate(settleInPage, { frames: settleFrames, timeout: Math.max(1000, end - Date.now()), neverReady: result.code === 4 });
      if (ok && inflight.size === 0) return;
      if (Date.now() > end) {
        result.errors.push(`did not settle in 20 s: ${inflight.size} request(s) still loading${inflight.size ? ` (${[...inflight].slice(0, 3).map((r) => r.url()).join(', ')})` : ''}`);
        return;
      }
      if (inflight.size) await page.waitForTimeout(30);
    }
  };

  for (const [i, job] of jobs.entries()) {
    const t0 = Date.now();
    const result = { name: job.name, label: job.label, file: job.file, url: job.url, size: job.size, ok: false, code: 0, errors: [], warnings: [], loaded: false, ms: 0, view: null, moved: 0, stats: null };
    results.push(result);
    current = result;
    try {
      for (let attempt = 1; ; attempt++) {
        await show(job, result);
        for (const js of job.evals) {
          try {
            const value = await page.evaluate(js);
            if (value !== undefined) (result.eval ??= []).push(value);
          } catch (e) {
            result.errors.push(`eval threw: ${String(e.message).split('\n')[0]}`);
          }
        }
        if (job.wait) await page.waitForTimeout(job.wait);
        await settle(result);
        const shot = await cdp.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true, captureBeyondViewport: false });
        const info = await page.evaluate(readInPage);
        if (info.token !== token && attempt < 3) { log(`${job.name}: the page reloaded itself; taking it again`); await drop(); continue; }
        const png = Buffer.from(shot.data, 'base64');
        Object.assign(result, { view: info.view, stats: info.stats, mode: info.mode });
        const want = new URL(job.url).searchParams.get('pos')?.split(',').map(Number);
        const got = info.view ? viewQuery(info.view).get('pos')?.split(',').map(Number) : null;
        if (want && got) {
          result.moved = Math.round(Math.hypot(got[0] - want[0], got.at(-1) - want.at(-1)) * 100) / 100;
          if (result.moved > 0.25) (strictViews ? result.errors : result.warnings).push(`the camera was moved ${result.moved} m out of a wall: asked for (${want.join(', ')}), stands at (${got.join(', ')})`);
        }
        // Encoding runs in the background on the CPU while the next picture is already being drawn.
        mkdirSync(dirname(job.file), { recursive: true });
        writes.push(encode(png, job.file).catch((e) => result.errors.push(`could not write ${job.file}: ${e.message}`)));
        if (onCapture) await onCapture(job, png, result, page);
        break;
      }
    } catch (e) {
      result.errors.push(e instanceof QaError ? e.message : String(e.stack || e.message || e).split('\n').slice(0, 3).join(' | '));
      result.code ||= e.code && Number.isInteger(e.code) ? e.code : 1;
      await drop();
    }
    result.ms = Date.now() - t0;
    result.ok = result.errors.length === 0 || (job.allowErrors && result.code === 0);
    if (!result.ok) result.code ||= 1;
    log(`${String(i + 1).padStart(String(jobs.length).length)}/${jobs.length} ${result.ok ? 'ok  ' : 'FAIL'} ${basename(job.file)}  ${result.ms} ms${result.loaded ? ' (page load)' : ''}${result.stats ? `  ${result.stats.calls} calls, ${(result.stats.triangles / 1000).toFixed(0)}k tris` : ''}`);
    for (const v of result.eval ?? []) log(`     eval -> ${JSON.stringify(v)}`);
    for (const e of [...new Set(result.errors)].slice(0, 8)) log(`     ${e}`);
    for (const w of [...new Set(result.warnings)].slice(0, 4)) log(`     warning: ${w}`);
  }
  current = null;
  await context.close().catch(() => {});
  return { results, written: Promise.all(writes) };
}

function encode(png, file) {
  const img = sharp(png);
  if (/\.jpe?g$/i.test(file)) return img.jpeg({ quality: 88 }).toFile(file);
  if (/\.webp$/i.test(file)) return img.webp({ quality: 88 }).toFile(file);
  return img.removeAlpha().png({ compressionLevel: 6 }).toFile(file);
}

// ---------- contact sheet ----------

const xml = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

/** Pictures in a labeled grid. items: [{ file, label, note?, bad? }]. Returns the file written. */
export async function contactSheet(items, out, { columns = 3, width = 640, title = '' } = {}) {
  const pad = 10;
  const bar = 30;
  const head = title ? 44 : 0;
  const cells = await Promise.all(items.map(async (it) => {
    if (!existsSync(it.file)) return { ...it, h: Math.round((width * 9) / 16), img: null };
    const { data, info } = await sharp(it.file).resize({ width }).toBuffer({ resolveWithObject: true });
    return { ...it, h: info.height, img: data };
  }));
  const rows = [];
  for (let i = 0; i < cells.length; i += columns) rows.push(cells.slice(i, i + columns));
  const W = pad + Math.min(columns, cells.length) * (width + pad);
  let y = pad + head;
  const layers = [];
  const text = [];
  if (title) text.push(`<text x="${pad + 2}" y="${pad + 28}" font-size="24" font-weight="600" fill="#fff">${xml(title)}</text>`);
  for (const row of rows) {
    const h = Math.max(...row.map((c) => c.h));
    row.forEach((c, k) => {
      const x = pad + k * (width + pad);
      if (c.img) layers.push({ input: c.img, left: x, top: y });
      else text.push(`<rect x="${x}" y="${y}" width="${width}" height="${h}" fill="#511"/><text x="${x + 16}" y="${y + h / 2}" font-size="20" fill="#fff">no picture</text>`);
      if (c.bad) text.push(`<rect x="${x + 2}" y="${y + 2}" width="${width - 4}" height="${c.h - 4}" fill="none" stroke="#ff4d4d" stroke-width="4"/>`);
      text.push(`<text x="${x + 2}" y="${y + h + 21}" font-size="17" fill="${c.bad ? '#ff8080' : '#fff'}">${xml(c.label)}</text>`);
      if (c.note) text.push(`<text x="${x + width - 2}" y="${y + h + 21}" font-size="14" text-anchor="end" fill="#a8b0b8">${xml(c.note)}</text>`);
    });
    y += h + bar + pad;
  }
  layers.push({ input: Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${y}" font-family="Segoe UI, Arial, sans-serif">${text.join('')}</svg>`), left: 0, top: 0 });
  mkdirSync(dirname(out), { recursive: true });
  const sheet = sharp({ create: { width: W, height: y, channels: 3, background: '#181c20' } }).composite(layers);
  await (/\.png$/i.test(out) ? sheet.png() : sheet.jpeg({ quality: 85 })).toFile(out);
  return out;
}

// ---------- command line ----------

function parseArgs(args) {
  const o = { list: null, base: process.env.QA_BASE ?? DEV_SERVER, readyTimeout: 60_000 };
  const flags = { '--out': 'out', '--base': 'base', '--url': 'base', '--size': 'size', '--wait': 'wait', '--quality': 'quality', '--json': 'json', '--ready-timeout': 'readyTimeout', '--timeout': 'timeout', '--only': 'only', '--times': 'times' };
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === '--allow-errors') o.allowErrors = true;
    else if (a === '--strict-views') o.strictViews = true;
    else if (a === '--sheet') o.sheet = args[i + 1] && !args[i + 1].startsWith('--') && /\.(png|jpg)$/i.test(args[i + 1]) ? args[++i] : true;
    else if (flags[a]) { o[flags[a]] = args[++i]; if (o[flags[a]] === undefined) throw new QaError(`${a} needs a value`, 2); }
    else if (a.startsWith('--')) throw new QaError(`unknown option ${a}`, 2);
    else if (o.list === null) o.list = a;
    else throw new QaError(`unexpected argument "${a}"`, 2);
  }
  if (o.list === null) throw new QaError('usage: node tools/qa/shots.mjs <list.json | set name | -> [options], see tools/qa/README.md', 2);
  for (const k of ['wait', 'readyTimeout', 'timeout']) if (o[k] !== undefined && !Number.isFinite((o[k] = Number(o[k])))) throw new QaError(`--${k} needs a number`, 2);
  if (o.only) o.only = o.only.toLowerCase().split(',').map((s) => s.trim()).filter(Boolean);
  if (o.times) o.times = o.times.split(',').map(Number);
  return o;
}

async function main() {
  const log = (...a) => console.log('[shots]', ...a);
  const o = parseArgs(process.argv.slice(2));
  const { list, title } = loadList(o.list);
  o.out = resolve(o.out ?? join(root, '.tmp', 'qa', 'shots', title));
  const jobs = planShots(list, o);
  if (!jobs.length) throw new QaError(`--only ${o.only} matches none of the shots`, 2);
  // Fail before queueing, not after ten minutes in the queue.
  for (const url of new Set(jobs.map((j) => j.url.split('?')[0]))) {
    if (!/^https?:/.test(url)) continue;
    const res = await fetch(url).catch((e) => { throw new QaError(`${url} does not answer (${e.cause?.code ?? e.message}). Is the dev server running?`, 5); });
    if (!res.ok) throw new QaError(`${url} answered HTTP ${res.status}`, 5);
  }

  const gpu = await takeGpu(`qa shots: ${jobs.length} pictures (${title})`);
  let browser = null;
  let out;
  const limit = o.timeout ?? 90_000 + jobs.length * 20_000 + jobs.reduce((a, j) => a + j.wait, 0);
  const hard = setTimeout(() => {
    console.error(`[shots] FAILED: hard timeout after ${limit} ms; closing the browser to release the GPU`);
    Promise.resolve(browser?.close()).catch(() => {}).finally(() => process.exit(124));
    setTimeout(() => process.exit(124), 5000).unref();
  }, limit);
  const t0 = Date.now();
  let startMs = 0;
  try {
    const chrome = await launchChrome();
    browser = chrome.browser;
    startMs = Date.now() - t0;
    log(`renderer: ${chrome.renderer}  (Chrome ${browser.version()})`);
    out = await takeShots(browser, jobs, { readyTimeout: o.readyTimeout, strictViews: o.strictViews, log });
  } finally {
    clearTimeout(hard);
    await browser?.close().catch(() => {});
    out && (out.heldMs = gpu.heldMs());
    await gpu.release();
  }
  await out.written;

  const { results, heldMs } = out;
  const moves = results.filter((r) => !r.loaded).map((r) => r.ms);
  const loads = results.filter((r) => r.loaded).map((r) => r.ms);
  const mean = (a) => (a.length ? Math.round(a.reduce((x, y) => x + y, 0) / a.length) : 0);
  const failed = results.filter((r) => !r.ok);
  if (o.sheet) {
    const sheet = o.sheet === true ? join(o.out, '_sheet.jpg') : resolve(o.sheet);
    await contactSheet(results.map((r) => ({ file: r.file, label: r.label, note: r.stats ? `${r.stats.calls} calls  ${(r.stats.triangles / 1000).toFixed(0)}k tris` : '', bad: !r.ok })), sheet, { columns: list.times && !o.times ? list.times.length : 3, title });
    log(`sheet: ${sheet}`);
  }
  if (o.json) {
    mkdirSync(dirname(resolve(o.json)), { recursive: true });
    writeFileSync(resolve(o.json), JSON.stringify({ list: o.list, base: o.base, heldMs, waitedMs: gpu.waitedMs, results }, null, 1));
  }
  log(`${results.length - failed.length} of ${results.length} ok, in ${relative(process.cwd(), o.out) || '.'}. GPU held ${(heldMs / 1000).toFixed(1)} s (waited ${(gpu.waitedMs / 1000).toFixed(1)} s): Chrome ${startMs} ms, ${loads.length} page load(s) ${mean(loads)} ms each, ${moves.length} more picture(s) ${mean(moves)} ms each`);
  if (failed.length) console.error(`[shots] FAILED: ${failed.map((r) => r.name).join(', ')}${o.allowErrors ? '' : '. Use --allow-errors to accept console errors.'}`);
  return failed.length ? Math.max(...failed.map((r) => r.code || 1)) : 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().then((code) => process.exit(code), (e) => {
    console.error(`[shots] FAILED: ${e instanceof QaError ? e.message : e.stack || e}`);
    process.exit(e.code && Number.isInteger(e.code) ? e.code : 1);
  });
}
