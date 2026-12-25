#!/usr/bin/env node
// Records the build while everyone else works. Copies pictures, snapshots the source, writes down the numbers.
//
//   node tools/making-of/watch.mjs                 run until stopped
//   node tools/making-of/watch.mjs --minutes 120   stop by itself after two hours
//   node tools/making-of/watch.mjs --cap-gb 20     room for making-of/raw/, instead of 5 GB
//   node tools/making-of/watch.mjs --once          one pass, then exit
//   node tools/making-of/watch.mjs --stop          ask the running one to finish cleanly
//   node tools/making-of/watch.mjs --status        what it has captured
//
// Every 15 s   new or changed pictures in .tmp/<track>/ and shots/ -> making-of/raw/<track>/<date-time>_<name>
//              Each version once (by content), one line each in log.jsonl. Half-written files wait for the next pass.
//              Skipped: anything with "ref" in a file or folder name, byte copies of files in refs/, download folders
//              (dl/, dl_*/, downloads/, tex-src/), copies of the built game (dist/), the recorder's own scratch.
// Every 5 min  a commit of the source into making-of/raw/history.git (its own repository; the project's .git is never touched)
//              and a row in metrics.csv.
//
// Nothing is ever deleted. At 4 GB (80% of the cap) it warns, at 5 GB it stops copying and snapshotting and only keeps
// writing metrics.
import { createHash } from 'node:crypto';
import { appendFileSync, closeSync, existsSync, mkdirSync, openSync, readdirSync, readFileSync, renameSync, statSync, unlinkSync, utimesSync, writeFileSync, writeSync } from 'node:fs';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { snapshot } from './lib/history.mjs';
import { isComplete, isDownload, isImage, isReference, pixelSize } from './lib/images.mjs';
import { appendRow, collect } from './lib/metrics.mjs';

const args = process.argv.slice(2);
const has = (f) => args.includes(f);
const value = (f, d) => { const i = args.indexOf(f); return i >= 0 ? args[i + 1] : d; };

const root = resolve(value('--root', join(dirname(fileURLToPath(import.meta.url)), '..', '..')));
const raw = join(root, 'making-of', 'raw');
const files = { log: join(raw, 'log.jsonl'), notes: join(raw, 'watch.log'), pid: join(raw, 'watch.pid'), stop: join(raw, 'watch.stop'), csv: join(raw, 'metrics.csv'), history: join(raw, 'history.git') };

const POLL_MS = 15_000;
const SLOW_MS = 5 * 60_000;
const STOP_BYTES = Number(value('--cap-gb', 5)) * 1024 ** 3;
const WARN_BYTES = STOP_BYTES * 0.8;
if (!(STOP_BYTES > 0)) { console.error('--cap-gb needs a number above 0'); process.exit(2); }
const SETTLE_MS = 1500; //          a file changed more recently than this may still be being written
const DAMAGED_AFTER = 20; //        passes to wait for a picture's end marker before giving up on that version
const OWN_TRACK = 'making-of'; //   the recorder's own scratch, full of test frames

const pad = (n, w = 2) => String(n).padStart(w, '0');
const local = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
const stamp = (d) => local(d).replace(/[-:]/g, '').replace(' ', '-');
const mb = (n) => `${(n / 1024 ** 2).toFixed(0)} MB`;
const sha = (algo, b) => createHash(algo).update(b).digest('hex');
const slash = (p) => p.replace(/\\/g, '/');

function note(msg) {
  const line = `${local(new Date())}  ${msg}`;
  console.log(line);
  try { appendFileSync(files.notes, line + '\n'); } catch { /* the folder may be briefly locked */ }
}

function* walk(dir) {
  let entries;
  try { entries = readdirSync(dir, { withFileTypes: true }); } catch { return; }
  for (const e of entries) {
    const p = join(dir, e.name);
    if (e.isDirectory()) { if (!['node_modules', '__pycache__', '.git', '.venv'].includes(e.name)) yield* walk(p); }
    else if (e.isFile()) yield p;
  }
}

// ---------- state, rebuilt from disk on every start ----------

const known = new Set(); //   content hashes already in the archive
const seen = new Map(); //    path -> "mtime:size" last looked at
const waiting = new Map(); // path -> passes spent waiting for the end marker
const skipped = new Set(); // paths already mentioned in watch.log as left out
const refs = new Map(); //    hashes of the files in refs/, to catch a renamed copy
let captured = 0;
let rawBytes = 0;
let warned = false, full = false;

function load({ repair = true } = {}) {
  const listed = new Set();
  if (existsSync(files.log)) {
    for (const line of readFileSync(files.log, 'utf8').split('\n')) {
      if (!line) continue;
      try { const r = JSON.parse(line); if (r.hash) { known.add(r.hash); listed.add(r.file); captured++; } } catch { /* a line cut off by a crash */ }
    }
  }
  if (!repair) return;
  // A picture copied just before a crash has no line yet: hash it so it is not copied twice, and write its line now.
  for (const d of existsSync(raw) ? readdirSync(raw, { withFileTypes: true }) : []) {
    if (!d.isDirectory() || d.name === 'history.git') continue;
    for (const p of walk(join(raw, d.name))) {
      const rel = slash(p.slice(raw.length + 1));
      if (!isImage(p) || listed.has(rel)) continue;
      const b = readFileSync(p);
      const hash = sha('sha256', b);
      if (!known.has(hash)) { known.add(hash); captured++; }
      logCapture({ time: local(new Date()), track: d.name, source: null, file: rel, hash, bytes: b.length, pixels: pixelSize(b), made: local(statSync(p).mtime), note: 'found in the archive without a log line' });
    }
  }
}

function measureRaw() {
  rawBytes = 0;
  for (const p of walk(raw)) { try { rawBytes += statSync(p).size; } catch { /* gone */ } }
}

const logCapture = (r) => appendFileSync(files.log, JSON.stringify(r) + '\n');
const logWarning = (message) => { note(`WARNING: ${message}`); appendFileSync(files.log, JSON.stringify({ time: local(new Date()), warning: message }) + '\n'); };

function checkSpace() {
  if (rawBytes >= STOP_BYTES && !full) { full = true; logWarning(`making-of/raw is at ${mb(rawBytes)}. The limit is ${mb(STOP_BYTES)}: no more pictures or snapshots are stored. Nothing was deleted.`); }
  else if (rawBytes >= WARN_BYTES && !warned) { warned = true; logWarning(`making-of/raw is at ${mb(rawBytes)} of ${mb(STOP_BYTES)}.`); }
}

function hashRefs() {
  for (const dir of [join(root, 'refs'), join(root, '.tmp', 'refs')]) {
    for (const p of walk(dir)) {
      try {
        const st = statSync(p);
        const key = `${st.mtimeMs}:${st.size}`;
        if (!isImage(p) || refs.get(p)?.key === key) continue;
        refs.set(p, { key, sha1: sha('sha1', readFileSync(p)) });
      } catch { /* being written */ }
    }
  }
}

// ---------- pictures ----------

function candidates() {
  const out = [];
  const tmp = join(root, '.tmp');
  for (const d of existsSync(tmp) ? readdirSync(tmp, { withFileTypes: true }) : []) {
    if (!d.isDirectory() || d.name === OWN_TRACK) continue;
    for (const p of walk(join(tmp, d.name))) if (isImage(p)) out.push([d.name, p]);
  }
  for (const p of walk(join(root, 'shots'))) if (isImage(p)) out.push(['shots', p]);
  return out;
}

function capturePass() {
  checkSpace();
  if (full) return 0;
  const found = [];
  for (const [track, p] of candidates()) {
    const rel = slash(p.slice(root.length + 1));
    // The folder .tmp/<track> is checked too, so .tmp/refs/ is out by the same rule.
    if (isReference(rel)) {
      if (!skipped.has(rel)) { skipped.add(rel); if (!rel.startsWith('.tmp/refs/')) note(`left out (named as a reference): ${rel}`); }
      continue;
    }
    if (isDownload(rel)) {
      const dir = rel.slice(0, rel.lastIndexOf('/'));
      if (!skipped.has(dir)) { skipped.add(dir); note(`left out (downloads): ${dir}/`); }
      continue;
    }
    let st;
    try { st = statSync(p); } catch { continue; }
    if (seen.get(rel) === `${st.mtimeMs}:${st.size}`) continue;
    if (st.size === 0 || Math.abs(Date.now() - st.mtimeMs) < SETTLE_MS) continue;
    found.push({ track, p, rel, st });
  }
  found.sort((a, b) => a.st.mtimeMs - b.st.mtimeMs);
  if (found.length) hashRefs();

  let n = 0;
  for (const { track, p, rel, st } of found) {
    let b, after;
    try { b = readFileSync(p); after = statSync(p); } catch { continue; } // locked by its writer: next pass
    if (after.mtimeMs !== st.mtimeMs || after.size !== st.size || b.length !== st.size) continue;
    const mark = `${st.mtimeMs}:${st.size}`;
    if (!isComplete(b)) {
      const tries = (waiting.get(rel) ?? 0) + 1;
      waiting.set(rel, tries);
      if (tries === DAMAGED_AFTER) { seen.set(rel, mark); waiting.delete(rel); note(`left out (never finished writing): ${rel}`); }
      continue;
    }
    waiting.delete(rel);
    const hash = sha('sha256', b);
    if (known.has(hash)) { seen.set(rel, mark); continue; }
    const sha1 = sha('sha1', b);
    if ([...refs.values()].some((r) => r.sha1 === sha1)) { seen.set(rel, mark); note(`left out (a copy of a file in refs/): ${rel}`); continue; }
    if (rawBytes + b.length > STOP_BYTES) { rawBytes = STOP_BYTES; checkSpace(); break; }

    const dir = join(raw, track);
    mkdirSync(dir, { recursive: true });
    const name = p.split(/[\\/]/).pop();
    const ext = extname(name);
    const stem = `${stamp(st.mtime)}_${name.slice(0, name.length - ext.length)}`;
    let file = `${stem}${ext}`;
    for (let i = 2; existsSync(join(dir, file)); i++) file = `${stem}-${i}${ext}`;
    try {
      writeFileSync(join(dir, `${file}.part`), b);
      renameSync(join(dir, `${file}.part`), join(dir, file));
      utimesSync(join(dir, file), st.atime, st.mtime);
    } catch (e) { note(`could not store ${rel}: ${e.code ?? e.message}`); continue; }
    logCapture({ time: local(new Date()), track, source: rel, file: `${track}/${file}`, hash, bytes: b.length, pixels: pixelSize(b), made: local(st.mtime) });
    known.add(hash);
    seen.set(rel, mark);
    rawBytes += b.length;
    captured++;
    n++;
    note(`captured ${rel} -> ${track}/${file}`);
  }
  return n;
}

// ---------- every five minutes ----------

function slowPass() {
  measureRaw();
  checkSpace();
  let snap = { commit: '', files: 0 };
  if (!full) {
    try {
      snap = snapshot(root, files.history, `snapshot ${local(new Date())}`);
      if (snap.files) note(`snapshot ${snap.commit.slice(0, 10)}: ${snap.files} files changed${snap.skipped ? `; some were locked: ${snap.skipped}` : ''}`);
    } catch (e) { note(`snapshot failed: ${e.message}`); }
  }
  try {
    appendRow(files.csv, { time: local(new Date()), snapshot: snap.commit.slice(0, 10), files_changed: snap.files, images_captured: captured, raw_bytes: rawBytes, ...collect(root) });
  } catch (e) { note(`metrics failed: ${e.message}`); }
}

// ---------- one instance ----------

const readPid = () => { try { return JSON.parse(readFileSync(files.pid, 'utf8')); } catch { return null; } };
const alive = (pid) => { try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } };
/** Windows reuses process numbers, so a live pid only counts if that watcher has also written its heartbeat lately. */
const running = () => { const p = readPid(); return p && alive(p.pid) && Date.now() - p.beat < 5 * 60_000 ? p : null; };

const me = { pid: process.pid, started: local(new Date()), beat: Date.now(), cap: STOP_BYTES };
const beat = () => { me.beat = Date.now(); try { writeFileSync(files.pid, JSON.stringify(me)); } catch { /* locked for a moment */ } };

function acquire() {
  for (let i = 0; i < 3; i++) {
    try {
      const fd = openSync(files.pid, 'wx');
      writeSync(fd, JSON.stringify(me));
      closeSync(fd);
      return true;
    } catch (e) {
      if (e.code !== 'EEXIST') throw e;
      if (running()) return false;
      try { unlinkSync(files.pid); } catch { /* another starter was faster */ }
    }
  }
  return false;
}

let releasing = false;
function finish(why, code = 0) {
  if (releasing) return;
  releasing = true;
  note(`stopped (${why}). ${captured} pictures, ${mb(rawBytes)}`);
  if (readPid()?.pid === process.pid) { try { unlinkSync(files.pid); } catch { /* already gone */ } }
  try { unlinkSync(files.stop); } catch { /* none */ }
  process.exit(code);
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------- commands ----------

async function stopOther() {
  const p = running();
  if (!p) { console.log('no watcher is running'); return 0; }
  writeFileSync(files.stop, local(new Date()));
  for (let i = 0; i < 120; i++) { await sleep(500); if (!existsSync(files.pid)) { console.log(`watcher ${p.pid} stopped`); return 0; } }
  console.error(`watcher ${p.pid} did not stop within a minute`);
  return 1;
}

function status() {
  const p = running();
  load({ repair: false });
  measureRaw();
  const lines = existsSync(files.csv) ? readFileSync(files.csv, 'utf8').trim().split('\n').length - 1 : 0;
  console.log(p ? `running: pid ${p.pid} since ${p.started}, last pass ${Math.round((Date.now() - p.beat) / 1000)} s ago` : 'not running');
  console.log(`${captured} pictures, ${lines} rows of numbers, ${mb(rawBytes)} of ${mb(p?.cap ?? STOP_BYTES)} used`);
  if (existsSync(files.notes)) console.log(readFileSync(files.notes, 'utf8').trim().split('\n').slice(-6).map((l) => `  ${l}`).join('\n'));
  return 0;
}

async function main() {
  mkdirSync(raw, { recursive: true });
  if (has('--stop')) return stopOther();
  if (has('--status')) return status();
  if (!acquire()) { console.error(`already running: pid ${readPid()?.pid} since ${readPid()?.started}. Stop it with --stop.`); return 3; }
  try { unlinkSync(files.stop); } catch { /* none */ }
  for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP', 'SIGBREAK']) process.on(sig, () => finish(sig));

  const minutes = Number(value('--minutes', 0));
  const until = minutes > 0 ? Date.now() + minutes * 60_000 : Infinity;
  load();
  measureRaw();
  note(`started${has('--once') ? ' for one pass' : ''}. ${captured} pictures already in the archive, ${mb(rawBytes)}`);

  let slowAt = 0;
  for (;;) {
    const t0 = Date.now();
    beat();
    try { capturePass(); } catch (e) { note(`picture pass failed: ${e.message}`); }
    if (Date.now() >= slowAt) { slowAt = Date.now() + SLOW_MS; slowPass(); }
    if (has('--once')) finish('one pass');
    // Sleep in short steps so a stop request is answered quickly.
    while (Date.now() - t0 < POLL_MS) {
      if (existsSync(files.stop)) finish('asked to stop');
      if (Date.now() >= until) finish(`${minutes} minutes are up`);
      await sleep(500);
    }
    const holder = readPid();
    if (holder && holder.pid !== process.pid) { releasing = true; note(`stopped: watcher ${holder.pid} took over`); process.exit(0); }
  }
}

process.exitCode = await main();
