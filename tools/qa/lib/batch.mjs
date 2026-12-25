// Pictures for many jobs from one page load. Used by tools/shot.mjs and tools/qa/shots.mjs; nobody has to ask for it.
//
// 1. A job writes what it wants (page, views, sizes, waits, absolute output paths) into a spool folder in the temp directory
//    and gets in line for the GPU like everybody. In line it is one small process, tools/lock-run.mjs itself (runLocked).
// 2. When it gets a slot, that process starts the tool again, and this time it opens a browser. It takes the pictures of its
//    own job first. Then it takes those of jobs that wait for the same page, for up to 60 s, and leaves each a result file
//    once its pictures are on disk.
// 3. A waiting job that finds its result prints what it always prints and exits with its own code. That empties its place.
//
// Rules that keep this safe:
//   - Only a holder of the lock opens a browser, and only a result file means "done". A job that gets its slot without one
//     takes its own pictures. So if a batch crashes, the others are still in line and lose nothing but time.
//   - Several batches run at once, so a job is claimed before it is taken along (one file, created by one process only). A job
//     whose turn comes while somebody works on it waits for that result; if it doesn't come, it does the work itself.
//   - A job is never shown a page that was loaded before it asked: its owner may have saved a file just before.
//   - A page load is shared only between views of the game (window.__view is its own goto(), which forgets the last view)
//     that agree on every parameter but pos, look, time and fly. Lab pages get a load of their own in the same browser.
//   - A job gets what it would get alone. If the page, after all it has shown, has no room left for the full model of
//     something nearby (window.__stream.missing), the job gets a page load of its own.
//   - If a job fails in somebody else's batch because the page won't load or hangs, it gets no result. It is marked as tried,
//     nobody takes it along again, and it runs alone when its turn comes.
//   - Alone from the start: jobs with their own JavaScript, "fresh": true, extra browser options, files and other sites, and
//     whatever already runs under the lock. SHOT_NO_BATCH=1 switches sharing off for a job.
import { spawnSync } from 'node:child_process';
import { appendFileSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pageKeyOf, shotSession } from '../shots.mjs';
import { DEV_SERVER, QaError, holdsLock, launchChrome, runLocked } from './gpu.mjs';

const ALONG_MS = 60_000; // for others, after our own pictures
const EARLY_MS = 30_000; // of that, claimed before the browser starts, so these jobs don't start one of their own
const LOAD_MS = 16_000; // guesses, until this batch has measured its own
const VIEW_MS = 1200;

const sleep = (ms) => new Promise((r) => { setTimeout(r, ms); });
const alive = (pid) => { try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } };
const read = (file) => { try { return JSON.parse(readFileSync(file, 'utf8')); } catch { return null; } };
const remove = (file) => { try { rmSync(file, { force: true }); } catch { /* somebody reads it; the next batch cleans up */ } };
/** Readers never see half a file. */
const put = (file, data) => { const tmp = `${file}.tmp`; writeFileSync(tmp, JSON.stringify(data)); renameSync(tmp, file); };
const mean = (list, otherwise) => (list.length ? list.reduce((a, b) => a + b, 0) / list.length : otherwise);
const viewsMs = (jobs, each = VIEW_MS) => jobs.reduce((n, j) => n + j.wait + each, 0);

/** May this picture be taken together with those of others? */
export const shareable = (job) => !job.evals.length && !job.fresh && new URL(job.url).origin === DEV_SERVER;
/** The page, whatever its parameters: what "the same page" means in line. */
const pageOf = (url) => { const u = new URL(url); return u.origin + u.pathname.replace(/index\.html$/, ''); };

class Spool {
  constructor() {
    this.dir = join(process.env.SHOT_SPOOL ?? tmpdir(), 'sjsu-campus-shots');
    mkdirSync(this.dir, { recursive: true });
  }
  file(id, kind) { return join(this.dir, `${id}.${kind}`); }
  names() { try { return readdirSync(this.dir); } catch { return []; } }
  /** Jobs in line that nobody works on or has tried, oldest first. Files of jobs that are gone are cleared on the way. */
  waiting() {
    const names = new Set(this.names());
    const list = [];
    for (const name of names) {
      const m = /^(\d+-(\d+))\.(job|done|claim|tried)(\.tmp)?$/.exec(name);
      if (!m) continue;
      if (!alive(Number(m[2]))) { remove(join(this.dir, name)); names.delete(name); }
    }
    for (const name of names) {
      const id = name.replace(/\.job$/, '');
      if (id === name || names.has(`${id}.done`) || names.has(`${id}.tried`)) continue;
      if (names.has(`${id}.claim`)) {
        if (this.busy(id, true)) continue;
        remove(this.file(id, 'claim')); // whoever wanted to take it along has crashed
      }
      const job = read(join(this.dir, name));
      if (job?.share) list.push(job);
    }
    return list.sort((a, b) => a.created - b.created);
  }
  /** Take on a job. False if somebody else has, or if its owner has left. */
  claim(id) {
    try { writeFileSync(this.file(id, 'claim'), String(process.pid), { flag: 'wx' }); } catch { return false; }
    if (read(this.file(id, 'job'))) return true;
    remove(this.file(id, 'claim'));
    return false;
  }
  /** Is somebody else working on it at this moment? */
  busy(id, orWe = false) {
    const pid = read(this.file(id, 'claim'));
    if (pid !== null) return (orWe || pid !== process.pid) && alive(pid);
    try { return Date.now() - statSync(this.file(id, 'claim')).mtimeMs < 2000; } catch { return false; } // being written, or gone
  }
  log(entry) { try { appendFileSync(join(this.dir, 'log.jsonl'), `${JSON.stringify(entry)}\n`); } catch { /* only for measuring */ } }
}

/**
 * File a request and get in line. Never returns: the process ends with the job's exit code. Once we have a slot, `script`
 * runs again under the lock, finds the request with ownRequest() and calls photograph(). If a job in front has taken our
 * pictures before that, `report(result)` prints what there is to say and returns the exit code, without waiting for
 * anything; or it returns null, and `script` runs once to report, without the GPU.
 */
export async function getInLine(request, { script, label, share, env = {}, report }) {
  const created = Date.now();
  const page = pageOf(request.jobs[0].url);
  // Several pages: rarely in line for long, and hard to plan.
  share &&= process.env.SHOT_NO_BATCH !== '1' && request.jobs.every((j) => pageOf(j.url) === page);
  const spool = new Spool();
  const id = `${String(created).padStart(15, '0')}-${process.pid}`;
  put(spool.file(id, 'job'), { ...request, id, pid: process.pid, created, page, share });
  process.once('exit', () => { for (const kind of ['job', 'done', 'tried', 'claim']) remove(spool.file(id, kind)); });
  const look = () => {
    if (process.env.SJSU_GPU_LOCKED === '1' || holdsLock()) return; // our turn: from here on it is up to the tool we start
    const result = read(spool.file(id, 'done'));
    if (!result) { setTimeout(look, 250); return; }
    process.exit(report({ ...result, waitedMs: Date.now() - created, shared: true }) ?? spawnSync(process.execPath, [script, label], { stdio: 'inherit', env: { ...process.env, ...env, SHOT_TICKET: id, SJSU_GPU_LOCKED: '1' } }).status ?? 1);
  };
  if (share) setTimeout(look, 250);
  await runLocked(script, label, { ...env, SHOT_TICKET: id });
}

/** In the process that got the slot: the request that getInLine() has filed, or null if we were started by hand. */
export function ownRequest() {
  const id = process.env.SHOT_TICKET;
  if (!id) return null;
  delete process.env.SHOT_TICKET;
  const request = read(new Spool().file(id, 'job'));
  if (!request) throw new QaError(`the request ${id} is gone from the spool folder`, 1);
  return request;
}

/**
 * Take the pictures of one job, under the lock, then those of others who wait for the same page. `request`: { tool, jobs,
 * readyTimeout, strictViews, single }, see shotSession().take(), and what getInLine() has added, if it came that way. onDone
 * gets { results, heldMs, waitedMs, startMs, renderer, version, shared } as soon as this job's pictures are on disk; the
 * promise resolves when the browser is closed. Throws QaError.
 */
export async function photograph(request, { limitMs, log = () => {}, onStart = () => {}, onDone }) {
  const started = Date.now();
  const { id = `alone-${process.pid}`, share = false, created = started, page = pageOf(request.jobs[0].url) } = request;
  const waitedMs = started - created;
  const spool = new Spool();
  if (request.id) {
    // Somebody is at our pictures already, or done? Then a second browser would only cost memory.
    let result = null;
    for (;;) {
      if ((result = read(spool.file(id, 'done'))) || spool.claim(id) || !read(spool.file(id, 'job'))) break;
      if (!spool.busy(id) && !read(spool.file(id, 'done'))) remove(spool.file(id, 'claim')); // it gave up or crashed
      await sleep(100);
    }
    if (result) {
      onStart(result);
      await onDone({ ...result, waitedMs: Date.now() - created, shared: true });
      return;
    }
  }

  // ---------- our turn ----------
  const key = pageKeyOf(request.jobs[0].url);
  const along = [];
  let claimed = []; // jobs we have promised to do
  let browser = null;
  let session = null;
  let own = null;
  /** Whatever hangs, the browser is closed and the lock is given back. */
  const within = async (ms, work) => {
    let timer;
    const late = new Promise((r) => { timer = setTimeout(r, ms, null); });
    try {
      const value = await Promise.race([work, late]);
      if (value === null) { work.catch(() => {}); await Promise.race([browser?.close().catch(() => {}), sleep(5000)]); }
      return value;
    } finally { clearTimeout(timer); }
  };
  const letGo = () => { for (const w of claimed) remove(spool.file(w.id, 'claim')); claimed = []; };
  try {
    if (share && viewsMs(request.jobs) < EARLY_MS) {
      let ms = 0;
      for (const w of spool.waiting()) if (w.page === page && w.jobs.every((j) => pageKeyOf(j.url) === key) && ms + viewsMs(w.jobs) <= EARLY_MS && spool.claim(w.id)) { claimed.push(w); ms += viewsMs(w.jobs); }
    }
    own = await within(limitMs, (async () => {
      const chrome = await launchChrome();
      browser = chrome.browser;
      const about = { renderer: chrome.renderer, version: browser.version(), startMs: Date.now() - started };
      onStart(about);
      session = await shotSession(browser, { size: request.jobs[0].size });
      const results = await session.take(request.jobs, { ...request, owner: { id, created }, log });
      await session.written();
      return { ...about, results, heldMs: Date.now() - started, waitedMs, shared: false };
    })());
    if (!own) throw new QaError(`hard timeout after ${limitMs} ms; closed the browser to release the GPU`, 124);
    const reported = onDone(own);
    reported.catch(() => {}); // awaited below
    if (share && !own.results.some((r) => r.code === 4 || r.code === 5)) await takeAlong();
    letGo();
    await reported;
  } finally {
    letGo();
    await Promise.race([browser?.close().catch(() => {}), sleep(10_000)]);
    // Let the jobs that just got their pictures leave the line first, or our slot goes to one that has nothing left to do.
    for (let i = 0; i < 15 && along.some((a) => spool.names().includes(`${a.id}.done`)); i++) await sleep(100);
    spool.log({ time: new Date(started).toISOString(), tool: request.tool, page: key, alone: !share, pictures: request.jobs.length, waitedMs, heldMs: Date.now() - started, loads: own ? own.results.filter((r) => r.loaded).length : 0, along: along.map(({ id: _, ...a }) => a) });
  }

  /** Others who wait for the same page: first those that need no page load, oldest first, then those that do. */
  async function takeAlong() {
    const from = Date.now();
    const loads = own.results.filter((r) => r.loaded).map((r) => r.loadMs + 1000);
    const views = own.results.filter((r) => !r.loaded && r.ok).map((r) => r.ms);
    for (;;) {
      const { game } = (await session.look()) ?? {};
      if (!game) letGo(); // every job needs a load of its own here, so those whose turn has come had better start
      const plan = [...claimed, ...spool.waiting().filter((w) => w.page === page)].map((w) => {
        const free = session.fitsNow(w.jobs[0], w);
        const keys = game ? new Set(w.jobs.map((j) => pageKeyOf(j.url))).size : 1;
        return { w, free, cost: (keys - (free ? 1 : 0)) * mean(loads, LOAD_MS) + viewsMs(w.jobs, mean(views, VIEW_MS)) };
      }).filter((p) => alive(p.w.pid) && Date.now() - from + p.cost <= ALONG_MS).sort((a, b) => Number(b.free) - Number(a.free) || a.w.created - b.w.created);
      if (!plan.length) break;
      const { w, cost } = plan[0];
      if (claimed.includes(w)) claimed = claimed.filter((c) => c !== w);
      else if (!spool.claim(w.id)) continue;
      const s0 = Date.now();
      const results = await within((cost + mean(loads, LOAD_MS)) * 3 + 30_000, session.take(w.jobs, { ...w, owner: { id: w.id, created: w.created } })).catch(() => null);
      if (!results || !browser.isConnected() || results.some((r) => r.code === 4 || r.code === 5 || r.errors.includes('page crashed'))) {
        writeFileSync(spool.file(w.id, 'tried'), '');
        remove(spool.file(w.id, 'claim'));
        log(`a waiting job for the same page could not be taken along (${results?.flatMap((r) => r.errors)[0] ?? 'it took too long'}). It stays in line`);
        break;
      }
      await session.written();
      loads.push(...results.filter((r) => r.loaded).map((r) => r.loadMs + 1000));
      views.push(...results.filter((r) => !r.loaded && r.ok).map((r) => r.ms));
      if (alive(w.pid)) put(spool.file(w.id, 'done'), { results, renderer: own.renderer, version: own.version, startMs: 0, heldMs: Date.now() - s0 });
      along.push({ id: w.id, tool: w.tool, pictures: w.jobs.length, loads: results.filter((r) => r.loaded).length, waitedMs: Date.now() - w.created, ms: Date.now() - s0 });
    }
    if (along.length) log(`also took ${along.reduce((n, a) => n + a.pictures, 0)} picture(s) of this page for ${along.length} job(s) that waited in line, in ${((Date.now() - from) / 1000).toFixed(1)} s`);
  }
}
