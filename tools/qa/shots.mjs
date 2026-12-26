#!/usr/bin/env node
// Many screenshots from one Chrome start and, where the page allows it, one page load. Examples: tools/qa/README.md
//
//   node tools/qa/shots.mjs <list.json | set name | -> [options]        "-" reads the list from stdin
//
//   --out DIR          Where relative "file" paths go. Default .tmp/qa/shots/<list name>
//   --base URL         Site the pictures are taken from. Default http://127.0.0.1:45170 (the shared dev server)
//   --only a,b         Only shots whose name or file contains one of these
//   --times 13,night   Views only: take each view at these hours, or the times of day the list names (day, golden, night)
//   --size 1920x1080   Default size for shots that don't set their own
//   --wait MS          Extra settle time for every shot
//   --quality LEVEL    Views only: low | medium | high
//   --sheet [FILE]     Also write a labeled contact sheet (default <out>/_sheet.jpg)
//   --json FILE        Write what happened per shot: errors, camera position, draw calls, timing
//   --allow-errors     Report console errors but don't fail
//   --strict-views     Fail a shot if the camera had to be moved out of a wall. Always on for lists with "strict": true (views)
//   --ready-timeout MS (60000)   --timeout MS (whole run; default 90 s + 20 s per shot)
//
// Jobs that wait for the GPU share page loads by themselves (lib/batch.mjs): whoever is first in line also takes the
// pictures of others who wait for the same page. Lists with "eval" or "fresh" and pages on other sites run alone.
//
// A list is an array of shots, or { "defaults": {...}, "shots": [...] }. A shot:
//   view   "?pos=x,z&look=yaw,pitch&time=13" or { "pos": [x, z] | [x, y, z], "look": [yaw, pitch], "time": 13 }  (the game)
//   url    a path on the base site ("/labs/facade/?cam=2"), a full URL, or a local .html file      (default "/")
//   file   output picture, .png .jpg or .webp      name   label for the sheet; names the file if "file" is missing
//   size   "1280x720"    wait   ms    eval   JavaScript (or a list) to run before the picture    fresh   true = reload first
//
// When is a page reused? The game moves without a reload (window.__view): urls that differ only in pos, look, time and fly
// share one load. A lab page can do the same by defining `window.__shot = async (query) => {...}`; it gets the whole query
// as an object, { cam: "2", time: "9" }. On other pages, shots with the same url share the load, so evals add up.
// "fresh": true starts clean.
//
// Exit codes: 0 ok, 1 console or page errors, 2 usage, 3 not on the 4090, 4 a page never got ready, 5 a page didn't load,
//             75 gave up waiting for the GPU lock, 124 hard timeout.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { basename, dirname, extname, isAbsolute, join, relative, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { DEV_SERVER, QaError, root, underLock, watchErrors } from './lib/gpu.mjs';

/** Loaded when the first picture is there: a job that only waits in line stays small. */
const loadSharp = () => import('sharp').then((m) => m.default);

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

/**
 * Times of day as [{ id, hours }]. A list names them, e.g. { "id": "golden", "beforeSunset": 1 }; the sunset comes from
 * the game's own sun (src/app/sun.ts). On the command line: hours ("13,22") or names from the list ("day,night").
 */
export async function resolveTimes(listTimes = [], wanted = null) {
  const named = [];
  for (const t of listTimes) {
    if (typeof t === 'number') named.push({ id: clock(t), hours: t });
    else if (t.hours !== undefined) named.push({ id: t.id ?? clock(t.hours), hours: t.hours });
    else named.push({ id: t.id, hours: (await sunsetHours()) - t.beforeSunset });
  }
  if (!wanted) return named;
  return wanted.map((w) => {
    const hit = named.find((t) => t.id === w);
    if (hit) return hit;
    const hours = Number(w);
    if (w === '' || !Number.isFinite(hours)) throw new QaError(`--times: "${w}" is neither an hour nor one of ${named.map((t) => t.id).join(', ') || '(this list names none)'}`, 2);
    return { id: clock(hours), hours };
  });
}

/** In a process of its own, so that a job in line doesn't keep the TypeScript loader in memory. */
async function sunsetHours() {
  const { execFileSync } = await import('node:child_process');
  const code = `import { sunPosition } from ${JSON.stringify(pathToFileURL(join(root, 'src/app/sun.ts')).href)};
    let lo = 12, hi = 24;
    for (let i = 0; i < 40; i++) { const mid = (lo + hi) / 2; if (sunPosition(mid).elevation > 0) lo = mid; else hi = mid; }
    process.stdout.write(String(Math.round(lo * 100) / 100));`;
  return Number(execFileSync(process.execPath, ['--import', 'tsx', '--input-type=module', '-e', code], { cwd: root, encoding: 'utf8', windowsHide: true }));
}

/** Turn a parsed list into plain jobs. Throws QaError(2) with the shot's name on anything wrong. */
export function planShots(list, opts = {}) {
  const spec = Array.isArray(list) ? { shots: list } : list;
  const defaults = { ...(spec.defaults ?? {}) };
  let shots = (spec.shots ?? spec.views ?? []).map((s) => ({ ...defaults, ...s }));
  if (!shots.length) throw new QaError('the list has no shots', 2);
  const times = opts.times;
  if (times?.length) shots = shots.flatMap((s) => (s.view && viewQuery(s.view).get('time') === null ? times.map((t) => ({ ...s, time: t.hours, timeId: t.id })) : [s]));
  const used = new Set();
  const jobs = shots.map((s, i) => {
    const label = s.id ?? s.name ?? s.file ?? `shot ${i + 1}`;
    const base = opts.base ?? DEV_SERVER;
    let url = s.url ?? '/';
    if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(url)) url = !url.startsWith('/') && existsSync(resolve(url)) ? pathToFileURL(resolve(url)).href : new URL(url, base.endsWith('/') ? base : base + '/').href;
    const u = new URL(url);
    if (s.view !== undefined) for (const [k, v] of viewQuery(s.view)) u.searchParams.set(k, v);
    if (s.time !== undefined) u.searchParams.set('time', String(s.time));
    const quality = s.quality ?? opts.quality;
    if (quality) u.searchParams.set('quality', quality);
    const stamp = s.time !== undefined ? `_${s.timeId ?? clock(Number(s.time))}` : '';
    let file = s.file ?? `${String(label).replace(/[^\w.-]+/g, '_').toLowerCase()}${stamp}.png`;
    if (s.file && stamp && times?.length) file = file.replace(/(\.\w+)$/, `${stamp}$1`);
    if (!/\.(png|jpe?g|webp)$/i.test(file)) throw new QaError(`${label}: "file" must end in .png, .jpg or .webp`, 2);
    file = isAbsolute(file) ? file : resolve(opts.out ?? '.', file);
    if (used.has(file.toLowerCase())) throw new QaError(`${label}: two shots write ${file}`, 2);
    used.add(file.toLowerCase());
    return {
      name: basename(file, extname(file)),
      label: `${s.title ?? s.name ?? basename(file, extname(file))}${s.time !== undefined ? `, ${s.timeId && !/^\d+$/.test(s.timeId) ? s.timeId + ' ' : ''}${clock(Number(s.time)).replace(/(\d\d)$/, ':$1')}` : ''}`,
      url: u.href.replace(/%2C/gi, ','),
      file,
      size: sizeOf(s.size ?? opts.size ?? [1920, 1080], label),
      wait: Number(s.wait ?? 0) + Number(opts.wait ?? 0),
      evals: s.eval === undefined ? [] : [].concat(s.eval),
      fresh: s.fresh === true,
      allowErrors: s.allowErrors === true || opts.allowErrors === true,
      viewId: s.id ?? s.name ?? label,
      timeId: s.timeId ?? null,
      subject: s.subject ?? null,
      aerial: s.aerial === true,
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

function readInPage(wantText) {
  const g = window.__game;
  let stats = null;
  let text = null;
  try { text = window.__stats === undefined ? null : JSON.stringify(window.__stats); stats = window.__stats ? JSON.parse(text) : null; } catch { /* not plain data */ }
  if (stats) { delete stats.world; delete stats.systems; }
  return { token: window.__qaPage ?? null, view: typeof g?.view === 'function' ? g.view() : null, mode: g?.controller?.state?.mode ?? null, stats, text: wantText ? text : null };
}

/** How this page changes its view. `game`: through the app's own goto(), which shows exactly what a page load would show. */
function hookInPage() {
  return { hook: typeof window.__view === 'function' ? '__view' : typeof window.__shot === 'function' ? '__shot' : '', game: typeof window.__view === 'function' && window.__view === window.__game?.goto };
}

/** Things near the camera that show a simpler model than the distance asks for, although nothing is loading any more. */
function coarseInPage() {
  const near = window.__stream?.missing?.(150) ?? [];
  return near.sort((a, b) => a.distance - b.distance).map((it) => `${it.id} (${Math.round(it.distance)} m)`);
}

// ---------- taking them ----------

/** The page a job needs: its address without what a view changes. Two jobs with the same one can share a page load. */
export function pageKeyOf(url) {
  const u = new URL(url);
  for (const k of VIEW_KEYS) u.searchParams.delete(k);
  u.searchParams.sort();
  u.hash = '';
  return u.href;
}

/**
 * One browser context that takes pictures for one list after the other and keeps the page between them.
 * take(jobs, options) returns one result per job; a bad shot is recorded and the rest go on. written() resolves when all
 * files are on disk. Hooks for tools that measure as well as look, all run under the lock, so keep them short:
 * onContext(context) before the first page, onOpen(page) after each page load, onCapture(job, pngBuffer, result, page).
 */
export async function shotSession(browser, { size = [1920, 1080], settleFrames = 4, onContext, onOpen, onCapture } = {}) {
  const writes = [];
  let page = null;
  let cdp = null;
  let current = null; // result that errors are charged to
  let load = null; // the page load in use: { key, url, owner, startedAt, ms, errors, warnings, ready }
  let shown = null; // what the page shows: the job's url, or the view it was moved to
  let pageSize = '';
  let token = 0;
  const inflight = new Set();
  const context = await browser.newContext({ viewport: { width: size[0], height: size[1] }, deviceScaleFactor: 1 });
  // Other agents save files all the time. Swallow Vite's reload socket so the page can't be reloaded in mid-batch.
  await context.routeWebSocket(/^wss?:\/\/[^/]+\/\?token=/, () => {});
  if (onContext) await onContext(context);

  const drop = async () => {
    inflight.clear();
    const old = page;
    page = cdp = load = shown = null;
    await old?.close().catch(() => {});
  };
  const resize = async (job) => {
    if (pageSize === job.size.join('x')) return;
    await page.setViewportSize({ width: job.size[0], height: job.size[1] });
    pageSize = job.size.join('x');
  };
  const alive = () => page.evaluate(() => window.__qaPage ?? null).then((t) => t === token, () => false);

  const open = async (job, result, { readyTimeout, owner }) => {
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
    const [e0, w0] = [result.errors.length, result.warnings.length];
    const startedAt = Date.now();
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
    result.ready = s === 'undefined' ? 'undefined' : 'true';
    if (s === 'pending') {
      try {
        await page.waitForFunction(() => window.__ready === true, null, { timeout: readyTimeout, polling: 'raf' });
      } catch {
        result.errors.push(`window.__ready was never true (waited ${readyTimeout} ms)`);
        result.code = 4;
        result.ready = 'never';
      }
    }
    await page.evaluate((t) => { window.__qaPage = t; }, id);
    cdp = await context.newCDPSession(page);
    if (onOpen) await onOpen(page);
    load = { key: pageKeyOf(job.url), url: job.url, owner, startedAt, ms: Date.now() - startedAt, errors: result.errors.slice(e0), warnings: result.warnings.slice(w0), ready: result.ready };
    shown = job.url;
    result.loaded = true;
    result.loadMs = load.ms;
  };

  /** Could this job use the page as it is? `owner` is the request it belongs to: { id, created }, or null outside a batch. */
  const fits = (job, owner, { hook, game }) => {
    if (job.fresh) return false;
    const sameKey = load.key === pageKeyOf(job.url);
    // Somebody else's page: only if a view leaves nothing behind, and if it was loaded after this job was asked for.
    // Its owner may have saved a file just before asking, and that has to be in the picture.
    if (load.owner !== (owner?.id ?? null)) return game && sameKey && load.ready === 'true' && owner.created < load.startedAt;
    if (job.move !== undefined) return load.url === job.url || (game && sameKey);
    const [url, was] = [new URL(job.url), new URL(load.url)];
    const isRoot = url.pathname === '/' || /^\/index\.html$/.test(url.pathname);
    return shown === job.url || (game ? sameKey : hook !== '' && (sameKey || (was.origin + was.pathname === url.origin + url.pathname && !isRoot)));
  };

  const show = async (job, result, how) => {
    const owner = how.owner;
    let how2move = page && (await alive()) ? await page.evaluate(hookInPage) : null;
    let from = shown;
    const reuse = how2move !== null && fits(job, owner, how2move);
    const foreign = reuse && load.owner !== (owner?.id ?? null);
    if (reuse) {
      await resize(job);
      if (foreign && !how.told) { // what the page complained about while loading, it would have told this job too
        how.told = true;
        result.errors.push(...load.errors);
        result.warnings.push(...load.warnings);
        result.shared = true;
        result.ready = load.ready;
      }
    } else {
      await open(job, result, { readyTimeout: how.readyTimeout, owner: owner?.id ?? null });
      how2move = job.move === undefined ? null : await page.evaluate(hookInPage);
      from = job.url;
    }
    if (job.move === undefined && !foreign && from === job.url) return;
    const hook = how2move.hook;
    const query = job.move ?? new URL(job.url).search.slice(1);
    if (!hook) throw new Error(`--view "${query}": this page defines neither window.__view(text) nor window.__shot(query), so it has one view per load`);
    let timer;
    const late = new Promise((_, reject) => { timer = setTimeout(() => reject(new Error(`window.${hook} did not finish in ${how.readyTimeout} ms`)), how.readyTimeout); });
    try {
      await Promise.race([late, page.evaluate(([h, q]) => (h === '__view' ? window.__view(q) : window.__shot(Object.fromEntries(new URLSearchParams(q.replace(/^[^?]*\?/, ''))))), [hook, query])]);
    } finally { clearTimeout(timer); }
    shown = job.move === undefined ? job.url : `${job.url} moved to ${query}`;
    // The page has been elsewhere, and its memory may be full of that: a building in front of the camera then keeps its
    // simple model for good. Alone, this job would have got the full one, so it gets a page load.
    if (foreign && (await page.evaluate(coarseInPage)).length) {
      result.errors.length = result.warnings.length = 0;
      result.shared = false;
      await drop();
      await show(job, result, how);
    }
  };

  const settle = async (result, how) => {
    const end = Date.now() + 20_000;
    for (;;) {
      const ok = await page.evaluate(settleInPage, { frames: settleFrames, timeout: Math.max(1000, end - Date.now()), neverReady: result.code === 4 });
      if (ok && inflight.size === 0) return;
      if (Date.now() > end) {
        (how.single ? result.warnings : result.errors).push(`did not settle in 20 s: ${inflight.size} request(s) still loading${inflight.size ? ` (${[...inflight].slice(0, 3).map((r) => r.url()).join(', ')})` : ''}`);
        return;
      }
      if (inflight.size) await page.waitForTimeout(30);
    }
  };

  /**
   * `single`: the jobs are one call of tools/shot.mjs, a page and views of it, so nothing is left to do once it fails to
   * load. `owner`: the request the jobs belong to, when several share this session.
   */
  async function take(jobs, { readyTimeout = 60_000, strictViews = false, single = false, owner = null, log = () => {} } = {}) {
    const how = { readyTimeout, owner, single };
    const results = [];
    for (const [i, job] of jobs.entries()) {
      const t0 = Date.now();
      const result = { name: job.name, label: job.label, file: job.file, url: job.url, size: job.size, ok: false, code: 0, errors: [], warnings: [], loaded: false, ms: 0, view: null, moved: 0, stats: null };
      results.push(result);
      current = result;
      try {
        for (let attempt = 1; ; attempt++) {
          await show(job, result, how);
          for (const js of job.evals) {
            try {
              const value = await page.evaluate(js);
              if (value !== undefined) (result.eval ??= []).push(value);
            } catch (e) {
              result.errors.push(`eval threw: ${String(e.message).split('\n')[0]}`);
            }
          }
          if (job.wait) await page.waitForTimeout(job.wait);
          await settle(result, how);
          const shot = await cdp.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true, captureBeyondViewport: false });
          const info = await page.evaluate(readInPage, job.stats === true);
          const coarse = await page.evaluate(coarseInPage).catch(() => []);
          if (coarse.length) result.warnings.push(`${coarse.length} thing(s) nearby show a simpler model than they should from here: ${coarse.slice(0, 3).join(', ')}${coarse.length > 3 ? ' ...' : ''}.${result.loaded ? '' : ' A page load of its own may help ("fresh": true).'}`);
          if (info.token !== token && attempt < 3) { log(`${job.name}: the page reloaded itself; taking it again`); await drop(); continue; }
          const png = Buffer.from(shot.data, 'base64');
          Object.assign(result, { drawn: true, view: info.view, stats: info.stats, mode: info.mode, ...(job.stats ? { statsText: info.text } : {}) });
          const want = new URL(job.url).searchParams.get('pos')?.split(',').map(Number);
          const got = info.view && job.move === undefined ? viewQuery(info.view).get('pos')?.split(',').map(Number) : null;
          if (want && got && !single) {
            result.moved = Math.round(Math.hypot(got[0] - want[0], got.at(-1) - want.at(-1)) * 100) / 100;
            if (result.moved > 0.25) (strictViews ? result.errors : result.warnings).push(`the camera was moved ${result.moved} m out of a wall: asked for (${want.join(', ')}), stands at (${got.join(', ')})`);
          }
          // Encoding runs in the background on the CPU while the next picture is already being drawn.
          mkdirSync(dirname(job.file), { recursive: true });
          writes.push(encode(png, job.file).catch((e) => { result.errors.push(`could not write ${job.file}: ${e.message}`); result.ok = false; result.code ||= 1; }));
          if (onCapture) await onCapture(job, png, result, page);
          break;
        }
      } catch (e) {
        result.errors.push(e instanceof QaError || single ? String(e.message).split('\n')[0] : String(e.stack || e.message || e).split('\n').slice(0, 3).join(' | '));
        result.code ||= e.code && Number.isInteger(e.code) ? e.code : 1;
        await drop();
      }
      result.ms = Date.now() - t0;
      result.ok = result.errors.length === 0 || (job.allowErrors && result.code === 0);
      if (!result.ok) result.code ||= 1;
      for (const line of shotLines(result, i, jobs.length)) log(line);
      if (single && result.code === 5) break;
    }
    current = null;
    return results;
  }

  return {
    take,
    /** Would this job be served without a page load? A guess for planning; take() looks again. */
    fitsNow: (job, owner) => page !== null && load !== null && load.game !== false && fits(job, owner, { hook: '__view', game: true }),
    /** Look once whether other jobs may use this page at all. */
    async look() { if (page && load && (await alive())) load.game = (await page.evaluate(hookInPage)).game; return load ? { ...load } : null; },
    written: () => Promise.all(writes),
    /** The open page, if it still is ours, with errors from now on going to `result`. */
    async lastPage(result) { current = result; return page && (await alive()) ? page : null; },
    async close() { current = null; await context.close().catch(() => {}); },
  };
}

/** What the command line says about one picture. */
export function shotLines(r, i, n) {
  return [
    `${String(i + 1).padStart(String(n).length)}/${n} ${r.ok ? 'ok  ' : 'FAIL'} ${basename(r.file)}  ${r.ms} ms${r.loaded ? ' (page load)' : ''}${r.stats ? `  ${r.stats.calls} calls, ${(r.stats.triangles / 1000).toFixed(0)}k tris` : ''}`,
    ...(r.eval ?? []).map((v) => `     eval -> ${JSON.stringify(v)}`),
    ...[...new Set(r.errors)].slice(0, 8).map((e) => `     ${e}`),
    ...[...new Set(r.warnings)].slice(0, 4).map((w) => `     warning: ${w}`),
  ];
}

/**
 * Take every job's picture in one browser, for a tool that holds the lock itself. The hooks of shotSession, and
 * onEnd(page, result) at the end, while the last page is still open (null if there is none).
 */
export async function takeShots(browser, jobs, { readyTimeout, settleFrames, strictViews, log, onContext, onOpen, onCapture, onEnd } = {}) {
  const session = await shotSession(browser, { size: jobs[0].size, settleFrames, onContext, onOpen, onCapture });
  const results = await session.take(jobs, { readyTimeout, strictViews, log });
  if (onEnd) {
    const last = { name: 'end', errors: [], warnings: [] };
    await onEnd(await session.lastPage(last), last);
  }
  await session.close();
  return { results, written: session.written() };
}

async function encode(png, file) {
  const img = (await loadSharp())(png);
  if (/\.jpe?g$/i.test(file)) return img.jpeg({ quality: 88 }).toFile(file);
  if (/\.webp$/i.test(file)) return img.webp({ quality: 88 }).toFile(file);
  return img.removeAlpha().png({ compressionLevel: 6 }).toFile(file);
}

// ---------- contact sheet ----------

const xml = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

/** Pictures in a labeled grid. items: [{ file, label, note?, bad? }]. Returns the file written. */
export async function contactSheet(items, out, { columns = 3, width = 640, title = '' } = {}) {
  const sharp = await loadSharp();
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

/** Contact sheets for shot results, at most 12 pictures on each so they stay readable. Returns the files. */
export async function contactSheets(results, out, { columns = 3, title = '', perSheet = columns * 4 } = {}) {
  const items = results.map((r) => ({ file: r.file, label: r.label, note: r.stats ? `${r.stats.calls} calls  ${(r.stats.triangles / 1000).toFixed(0)}k tris` : '', bad: !r.ok }));
  const pages = Math.ceil(items.length / perSheet);
  const files = [];
  for (let p = 0; p < pages; p++) {
    const file = pages === 1 ? out : out.replace(/(\.\w+)$/, `_${p + 1}$1`);
    files.push(await contactSheet(items.slice(p * perSheet, (p + 1) * perSheet), file, { columns, title: pages === 1 ? title : `${title}  (${p + 1} of ${pages})` }));
  }
  return files;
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
  if (o.times) o.times = o.times.split(',').map((s) => s.trim());
  return o;
}

const say = (...a) => console.log('[shots]', ...a);

/** What to photograph, and what to write afterwards, from the command line. */
async function plan() {
  const o = parseArgs(process.argv.slice(2));
  const { list, title } = loadList(o.list);
  o.out = resolve(o.out ?? join(root, '.tmp', 'qa', 'shots', title));
  o.times = await resolveTimes(list.times, o.times);
  o.strictViews ||= list.strict === true;
  const jobs = planShots(list, o);
  if (!jobs.length) throw new QaError(`--only ${o.only} matches none of the shots`, 2);
  // Fail before queueing, not after ten minutes in the queue. The shared dev server may be down: the GPU lock starts it.
  for (const url of new Set(jobs.map((j) => j.url.split('?')[0]))) {
    if (!/^https?:/.test(url)) continue;
    const status = await answers(url).catch((e) => { if (url.startsWith(DEV_SERVER)) return 0; throw new QaError(`${url} does not answer (${e.code ?? e.message})`, 5); });
    if (status >= 400) throw new QaError(`${url} answered HTTP ${status}`, 5);
  }
  return {
    tool: 'shots', jobs, readyTimeout: o.readyTimeout, strictViews: o.strictViews,
    limitMs: o.timeout ?? 90_000 + jobs.length * 20_000 + jobs.reduce((a, j) => a + j.wait, 0),
    after: {
      list: o.list, base: o.base, out: o.out, title: list.title ?? title, columns: o.times.length > 1 ? o.times.length : 3, allowErrors: o.allowErrors === true,
      sheet: o.sheet === undefined ? null : o.sheet === true ? join(o.out, '_sheet.jpg') : resolve(o.sheet), json: o.json === undefined ? null : resolve(o.json),
    },
  };
}

/** The HTTP status. Not fetch(): it costs a job that waits in line 10 MB. */
async function answers(url) {
  const { get } = await import(url.startsWith('https:') ? 'node:https' : 'node:http');
  return new Promise((ok, fail) => { get(url, (res) => { res.destroy(); ok(res.statusCode); }).on('error', fail).setTimeout(10_000, function late() { this.destroy(new Error('timeout')); }); });
}

async function main() {
  const { getInLine, ownRequest, photograph, shareable } = await import('./lib/batch.mjs');
  const filed = ownRequest();
  const request = filed ?? (await plan());
  const { jobs, limitMs, after } = request;
  if (!filed && !underLock()) {
    await getInLine(request, {
      script: fileURLToPath(import.meta.url), label: `${jobs.length} picture(s): ${after.list} ${jobs[0].url.split('?')[0]}`, share: jobs.every(shareable),
      report: (out) => { if (after.sheet) return null; say(`renderer: ${out.renderer}  (Chrome ${out.version})`); return report(out, after); },
    });
  }
  let code = 0;
  await photograph(request, {
    limitMs, log: say,
    onStart: (out) => say(`renderer: ${out.renderer}  (Chrome ${out.version})`),
    onDone: async (out) => {
      if (after.sheet) say(`sheet: ${(await contactSheets(out.results, after.sheet, { columns: after.columns, title: after.title })).join(', ')}`);
      code = report(out, after);
    },
  });
  return code;
}

function report({ results, heldMs, waitedMs, startMs, shared }, { list, base, out, json, allowErrors }) {
  const moves = results.filter((r) => !r.loaded).map((r) => r.ms);
  const loads = results.filter((r) => r.loaded).map((r) => r.ms);
  const mean = (a) => (a.length ? Math.round(a.reduce((x, y) => x + y, 0) / a.length) : 0);
  const failed = results.filter((r) => !r.ok);
  if (shared) results.forEach((r, i) => shotLines(r, i, results.length).forEach((line) => say(line)));
  if (json) {
    mkdirSync(dirname(json), { recursive: true });
    writeFileSync(json, JSON.stringify({ list, base, heldMs, waitedMs, results }, null, 1));
  }
  say(`${results.length - failed.length} of ${results.length} ok, in ${relative(process.cwd(), out) || '.'}. ${shared ? 'Taken along by the job in front, in its page load. ' : ''}GPU held ${(heldMs / 1000).toFixed(1)} s (waited ${(waitedMs / 1000).toFixed(1)} s): Chrome ${startMs} ms, ${loads.length} page load(s) ${mean(loads)} ms each, ${moves.length} more picture(s) ${mean(moves)} ms each`);
  if (failed.length) console.error(`[shots] FAILED: ${failed.map((r) => r.name).join(', ')}${allowErrors ? '' : '. Use --allow-errors to accept console errors.'}`);
  return failed.length ? Math.max(...failed.map((r) => r.code || 1)) : 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().then((code) => process.exit(code), (e) => {
    console.error(`[shots] FAILED: ${e instanceof QaError ? e.message : e.stack || e}`);
    process.exit(e.code && Number.isInteger(e.code) ? e.code : 1);
  });
}
