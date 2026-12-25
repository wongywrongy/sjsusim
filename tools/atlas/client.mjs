// Runs a Blender job on whichever machine is free: this PC (tools/lock-run.mjs) or the second one over SSH (runner.py).
// Used by tools/blender.mjs only. Anything that goes wrong with the second machine ends in a normal run here.
//
// Inputs: the Blender scripts and textures travel first, by checksum. Everything else a script opens (public/data, data/derived,
// GLBs, .tmp files) is fetched the moment it asks for it. refs/ and pictures of references never leave this PC.
// Outputs: files the job wrote come back, checked and renamed into place in one go.
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync, utimesSync, writeFileSync, copyFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, isAbsolute, join, posix, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import zlib from 'node:zlib';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const work = join(root, '.tmp', 'atlas');
const HOST = process.env.SJSU_REMOTE ?? 'atlas';            // an alias from ~/.ssh/config; empty or "off" = this PC only
const FOLDER = process.env.SJSU_REMOTE_DIR ?? '~/code/sjsu-blender';
const HERE_AFTER = Number(process.env.SJSU_HERE_AFTER ?? 180) * 1000; // how long a job waits there before it also lines up here
const DOWN = join(tmpdir(), 'sjsu-remote-down');
const say = (...a) => console.error('[atlas]', ...a);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const sha256 = (b) => createHash('sha256').update(b).digest('hex');
const stat = (p) => { try { return statSync(p); } catch { return null; } };
const abs = (rel) => join(root, ...rel.split('/'));

export const remoteOn = () => HOST !== '' && HOST !== 'off' && !existsSync(join(work, 'off'));

// ---------- what may travel ----------
/** Never sent: refs/, anything named after a reference in .tmp/, secrets, git. */
function secret(rel) {
  const parts = rel.split('/');
  if (parts.includes('refs') || parts.includes('.git') || parts.includes('node_modules') || /^\.env/.test(parts.at(-1))) return true;
  return parts[0] === '.tmp' && parts.slice(1).some((p) => /(^|[^a-z])refs?([^a-z]|$)/i.test(p));
}
const junk = (name) => /\.(pyc|blend1|blend2|blend@|part)$/.test(name) || name === '__pycache__';

/** Repo-relative path with forward slashes, or null if `p` is not a path inside the repo. */
function inRepo(p) {
  const r = relative(root, isAbsolute(p) ? p : resolve(root, p)).replaceAll('\\', '/');
  return r && !r.startsWith('..') && !isAbsolute(r) ? r : null;
}

const hashFile = join(work, 'hashes.json');
let hashes = null;
function entry(rel) {                                        // [path, sha, mtime in seconds]
  hashes ??= (() => { try { return JSON.parse(readFileSync(hashFile, 'utf8')); } catch { return {}; } })();
  const s = statSync(abs(rel));
  const known = hashes[rel];
  if (known && known[0] === s.size && known[1] === s.mtimeMs) return [rel, known[2], s.mtimeMs / 1000];
  const sha = sha256(readFileSync(abs(rel)));
  hashes[rel] = [s.size, s.mtimeMs, sha];
  return [rel, sha, s.mtimeMs / 1000];
}
function saveHashes() {
  if (!hashes) return;
  const t = `${hashFile}.${process.pid}`;
  try { writeFileSync(t, JSON.stringify(hashes)); renameSync(t, hashFile); } catch { rmSync(t, { force: true }); }
}

function walk(rel, keep, out) {
  for (const e of readdirSync(abs(rel), { withFileTypes: true })) {
    const p = `${rel}/${e.name}`;
    if (junk(e.name) || secret(p)) continue;
    if (e.isDirectory()) walk(p, keep, out);
    else if (keep(p)) out.push(p);
  }
}

/** Output folders that exist here must exist there too, empty: scripts write into them without creating them. */
function folders(rel, depth, out) {
  for (const e of readdirSync(abs(rel), { withFileTypes: true })) {
    const p = `${rel}/${e.name}`;
    if (!e.isDirectory() || junk(e.name) || secret(p)) continue;
    out.push(p);
    if (depth > 1) folders(p, depth - 1, out);
  }
  return out;
}

/** The agent's own folder under blender/: landmarks/<name>, interiors, nature, ride, ... */
function ownFolder(script) {
  const p = script.split('/');
  if (p[0] !== 'blender') return null;
  return p[1] === 'landmarks' ? p.slice(0, 3).join('/') : p.slice(0, 2).join('/');
}

function inputs(script, files) {
  const out = [];
  walk('blender', () => true, out);                          // with the .blend files: Blender opens those itself, unseen by the runner
  walk('shared', () => true, out);
  for (const d of ['pipeline', 'tools']) walk(d, (p) => p.endsWith('.py'), out);
  const dir = posix.dirname(script);
  for (const n of readdirSync(abs(dir))) if (/\.(py|mjs|json)$/.test(n) && !secret(`${dir}/${n}`)) out.push(`${dir}/${n}`);
  return [...new Set([...out, 'package.json', script, ...files])];
}

/** Where a job of this script may write. Anything else is kept aside and reported. */
function mayWrite(rel, script) {
  if (secret(rel)) return false;
  if (rel.startsWith('.tmp/')) return true;
  const own = ownFolder(script);
  if (!own) return false;
  if (rel.startsWith(`${own}/`)) return true;
  const kind = script.split('/')[1];
  return ['models', 'textures', 'data'].some((d) => rel.startsWith(`public/${d}/${kind}/`));
}

// ---------- the connection ----------
class Remote {
  constructor() {
    const git = 'C:\\Program Files\\Git\\usr\\bin\\ssh.exe'; // ten times faster through a pipe than the one in System32
    const code = readFileSync(join(root, 'tools', 'atlas', 'runner.py'));
    const boot = `python3 -I -c 'import sys;b=sys.stdin.buffer;exec(compile(b.read(int(b.readline())),"runner","exec"))' ${FOLDER}`;
    this.child = spawn(existsSync(git) ? git : 'ssh', ['-T', '-a', '-x', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=4', '-o', 'ServerAliveInterval=10',
      '-o', 'ServerAliveCountMax=3', HOST, boot], { stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true, env: { ...process.env, HOME: process.env.HOME ?? process.env.USERPROFILE } });
    this.heard = Date.now();
    this.queue = [];
    this.wake = null;
    this.closed = false;
    this.errors = '';
    this.child.on('error', (e) => { this.errors += e.message; this.end(); });
    this.drained = [];
    const flow = () => { for (const f of this.drained.splice(0)) f(); };
    this.child.stdin.on('drain', flow);
    this.child.on('close', () => { this.end(); flow(); });
    this.child.stdin.on('error', () => {});
    this.child.stderr.on('data', (d) => { this.errors = (this.errors + d).slice(-2000); });
    let parts = [], have = 0, head = null;
    const take = (n) => { const b = Buffer.concat(parts); parts = [b.subarray(n)]; have -= n; return b.subarray(0, n); };
    this.child.stdout.on('data', (d) => {
      this.heard = Date.now();
      parts.push(d); have += d.length;
      for (;;) {
        if (!head) {
          if (have < 4) return;
          const n = Buffer.concat(parts).readUInt32BE(0);
          if (have < 4 + n) return;
          head = JSON.parse(take(4 + n).subarray(4).toString('utf8'));
        }
        if (have < (head.n ?? 0)) return;
        if (head.n !== undefined) head.body = Buffer.from(take(head.n));
        if (head.t !== 'ping') { this.queue.push(head); this.wake?.(); }
        head = null;
      }
    });
    this.child.stdin.write(`${code.length}\n`);
    this.child.stdin.write(code);
    this.timer = setInterval(() => {
      if (Date.now() - this.heard > 45_000) { this.errors += 'no answer for 45 seconds'; this.kill(); } else this.send({ t: 'ping' });
    }, 10_000);
  }
  end() { this.closed = true; clearInterval(this.timer); this.wake?.(); }
  kill() { try { this.child.kill(); } catch { /* gone */ } this.end(); }
  send(obj, body) {
    if (this.closed) return Promise.resolve();
    const head = Buffer.from(JSON.stringify(body ? { ...obj, n: body.length } : obj));
    const len = Buffer.alloc(4);
    len.writeUInt32BE(head.length);
    const ok = this.child.stdin.write(body ? Buffer.concat([len, head, body]) : Buffer.concat([len, head]));
    return ok ? Promise.resolve() : new Promise((r) => { this.drained.push(r); });
  }
  /** The next message, or null when the connection is gone (or after `ms`). */
  async next(ms) {
    const end = ms ? Date.now() + ms : Infinity;
    while (!this.queue.length) {
      if (this.closed || Date.now() >= end) return null;
      await new Promise((r) => { this.wake = r; if (ms) setTimeout(r, Math.max(1, end - Date.now())); });
      this.wake = null;
    }
    return this.queue.shift();
  }
  async bye() {
    await this.send({ t: 'bye' });
    this.child.stdin.end();
    for (let i = 0; i < 50 && !this.closed; i++) await sleep(100);
    this.kill();
  }
}

export async function status() {
  const r = new Remote();
  await r.send({ t: 'status' });
  const m = await r.next(15_000);
  r.kill();
  console.log(m ? JSON.stringify(m, null, 1) : `no answer: ${r.errors.trim()}`);
  return m ? 0 : 1;
}

// ---------- one job over there ----------
class Elsewhere extends Error {}                             // "run it here instead", with the reason

async function runThere(r, job) {
  const { script, blend, rest } = job;
  const t0 = Date.now();
  // Absolute paths of this PC become paths of the job folder. /proc/self/cwd is that folder without the home folder's name in
  // it, because Blender writes its paths into .blend files.
  const files = [], dirs = [...folders('.tmp', 2, []), ...folders('public', 4, []), ...folders('data', 2, [])];
  const map = (a) => {
    const [, key, val] = /^([\w-]+=)?(.*)$/s.exec(a);
    const slash = val.replaceAll('\\', '/');
    const rel = val && (/[\\/]/.test(val) || /\.\w+$/.test(val)) ? inRepo(val) : null;
    if (!rel) {
      if (/^[a-z]:[\\/]/i.test(val)) throw new Elsewhere(`${val} is outside the project`);
      return a;
    }
    const s = stat(abs(rel));
    if (s && secret(rel)) throw new Elsewhere(`${rel} must stay on this PC`);
    if (s?.isFile()) files.push(rel); else if (s?.isDirectory()) dirs.push(rel);
    return (key ?? '') + (isAbsolute(val) ? `/proc/self/cwd/${rel}` : slash);
  };
  const args = ['--background', '--factory-startup', ...blend.map((b) => `/proc/self/cwd/${inRepo(b)}`), '--python-exit-code', '1',
    '--python', '@prelude', '--python', `/proc/self/cwd/${script}`, ...rest.map(map)];
  const list = inputs(script, [...files, ...blend.map(inRepo)]).map(entry);
  const sent = new Map(list.map(([p, sha]) => [p, sha]));
  const bySha = new Map(list.map(([p, sha]) => [sha, p]));
  const lockText = readFileSync(join(root, 'package-lock.json'));
  await r.send({ t: 'go', root: resolve(root).replaceAll('\\', '/'), files: list, dirs, args, lockSha: sha256(lockText),
    package: { 'package.json': readFileSync(join(root, 'package.json'), 'utf8'), 'package-lock.json': lockText.toString('utf8') } });
  saveHashes();

  const give = async (m) => {
    const s = stat(abs(m.path));
    if (s && secret(m.path)) return r.send({ t: 'give', blocked: true });
    const got = [], sub = [];
    if (s?.isFile() && m.what === 'file') got.push(m.path);
    else if (s?.isDirectory()) {
      sub.push(m.path);
      if (m.what === 'list') {
        let bytes = 0, kept = 0;
        for (const e of readdirSync(abs(m.path), { withFileTypes: true })) {
          const p = `${m.path}/${e.name}`;
          if (junk(e.name) || sent.has(p)) continue;
          if (secret(p)) kept++;
          else if (e.isDirectory()) sub.push(p);
          else { bytes += statSync(abs(p)).size; got.push(p); }
        }
        if (bytes > 400e6) throw new Elsewhere(`${m.path} is too big to send`);
        if (kept) say(`${kept} reference file(s) in ${m.path} stayed on this PC`);
      }
    }
    const add = got.map(entry);
    for (const [p, sha] of add) { sent.set(p, sha); bySha.set(sha, p); }
    return r.send({ t: 'give', files: add, dirs: sub });
  };

  let done = null, tail = '';
  while (!done) {
    const m = await r.next();
    if (!m) throw new Elsewhere(`the connection dropped (${r.errors.trim().split('\n').at(-1) || 'no reason given'})`);
    if (m.t === 'out') { process.stdout.write(m.body); tail = (tail + m.body.toString('utf8')).slice(-20_000); }
    else if (m.t === 'want') {
      for (const old of m.sha) {
        const body = readFileSync(abs(bySha.get(old)));
        const sha = sha256(body);
        if (sha !== old) sent.set(bySha.get(old), sha);
        await r.send({ t: 'blob', old, sha }, body);
      }
    } else if (m.t === 'ask') await give(m);
    else if (m.t === 'start') say(`running there after ${((Date.now() - t0) / 1000).toFixed(1)} s of copying`);
    else if (m.t === 'error') throw new Elsewhere(m.why);
    else if (m.t === 'done') done = m;
  }
  saveHashes();
  if (done.blocked) throw Object.assign(new Elsewhere(`it reads ${done.blocked}, which must stay on this PC`), { remember: true });
  if (done.limit) throw new Elsewhere(`stopped: ${done.limit}`);
  if (done.code !== 0) {
    // A plain error in the script is the agent's to fix. One that may come from the other machine is tried again here.
    const odd = done.code < 0 || /ModuleNotFoundError|ImportError|FileNotFoundError|PermissionError|No such file|ENOENT|Cannot find (module|package)|annot (open|read|load)|OptiX|CUDA|out of memory|MemoryError/i.test(tail);
    if (odd) throw Object.assign(new Elsewhere(`it failed there with code ${done.code}, perhaps because of the machine`), { remember: true });
  }

  // ---------- bring the results back ----------
  const stage = join(work, 'in', job.id);
  const ready = [], held = [], failed = [];
  try {
    for (const [rel, sha] of done.changed) {
      if (done.code !== 0 && !rel.startsWith('.tmp/')) { failed.push(rel); continue; }
      const ok = mayWrite(rel, script) && !process.env.SJSU_HOLD;  // SJSU_HOLD=1: a trial run, results only to .tmp/atlas/held/
      const here = stat(abs(rel));
      if (ok && here?.isFile() && here.size < 200e6 && entry(rel)[1] === sha) { utimesSync(abs(rel), new Date(), new Date()); continue; }
      await r.send({ t: 'fetch', path: rel });
      const m = await r.next();
      if (m?.t !== 'file') throw new Elsewhere('the connection dropped while the results were copied');
      if (sha256(m.body) !== sha) throw new Elsewhere(`${rel} arrived damaged`);
      if (!rel.startsWith('.tmp/') && namesTheServer(m.body)) throw new Elsewhere(`${rel} would contain a path of the other machine`);
      const part = join(stage, String(ready.length + held.length));
      mkdirSync(stage, { recursive: true });
      writeFileSync(part, m.body);
      (ok ? ready : held).push([rel, part, sha]);
    }
    for (const [rel, part] of ready) {
      const target = abs(rel);
      const now = stat(target);
      if (now && now.mtimeMs > t0 && entry(rel)[1] !== sent.get(rel)) {
        const copy = join(work, 'replaced', job.id, ...rel.split('/'));
        mkdirSync(dirname(copy), { recursive: true });
        copyFileSync(target, copy);
        say(`NOTE: ${rel} changed on this PC while the job ran. The job's version is in place; the other one is in ${inRepo(copy)}`);
      }
      mkdirSync(dirname(target), { recursive: true });
      await put(part, target);
    }
    for (const [rel, part] of held) {
      const copy = join(work, 'held', job.id, ...rel.split('/'));
      mkdirSync(dirname(copy), { recursive: true });
      await put(part, copy);
      say(`NOTE: ${rel} is outside this script's own output folders and was not put in place. It is in ${inRepo(copy)}`);
    }
  } finally {
    rmSync(stage, { recursive: true, force: true });
  }
  saveHashes();
  if (failed.length) say(`the script failed, so these stay as they were: ${failed.join(', ')}`);
  say(`done there: exit ${done.code}, Blender ${done.seconds} s, ${((Date.now() - t0) / 1000).toFixed(1)} s with copying, ${ready.length} file(s) back`);
  return done.code;
}

/** Rename into place; a reader (dev server, OneDrive) can hold the old file for a moment. */
async function put(from, to) {
  for (let i = 0; ; i++) {
    try { renameSync(from, to); return; } catch (e) {
      if (i >= 40) throw new Elsewhere(`could not replace ${inRepo(to)}: ${e.code}`);
      await sleep(250);
    }
  }
}

/** A compressed .blend is many zstd frames with a table of their sizes at the end. */
function frames(b) {
  if (b.readUInt32LE(b.length - 4) !== 0x8f92eab1) return [b];
  const n = b.readUInt32LE(b.length - 9), step = b[b.length - 5] & 0x80 ? 12 : 8, table = b.length - 9 - n * step;
  const out = [];
  for (let i = 0, at = 0; i < n; i++) { const size = b.readUInt32LE(table + i * step); out.push(b.subarray(at, at + size)); at += size; }
  return out;
}

function namesTheServer(body) {
  let b = body;
  if (b.length > 4 && b.readUInt32LE(0) === 0xfd2fb528) {
    try { b = Buffer.concat(frames(b).map((f) => zlib.zstdDecompressSync(f))); } catch (e) { say('could not look into a compressed file:', e.message); return true; }
  }
  const text = b.toString('latin1');
  return /\/home\/[^/\s"]+\/code\//.test(text) || text.includes('sjsu-blender/jobs');
}

// ---------- which machine ----------
const memory = (job) => join(work, 'pc-only', sha256(JSON.stringify([job.script, job.rest])).slice(0, 20));

/** Runs the job; `here(claim)` starts it on this PC and returns { done: Promise<code>, cancel() }. */
export async function run(job, here) {
  mkdirSync(work, { recursive: true });
  const plain = () => here(null).done;
  const only = job.force === 'atlas';
  const script = inRepo(job.script);
  const no = !script ? 'the script is outside the project' : secret(script) ? 'it lives in a reference folder'
    : job.blend.some((b) => !inRepo(b)) ? 'the .blend is outside the project'
      : !only && Date.now() - (stat(memory({ ...job, script }))?.mtimeMs ?? 0) < 86_400_000 ? 'it needs files of this PC' : null;
  if (no) { say(`runs on this PC: ${no}`); return only ? 1 : plain(); }
  if (!only && Date.now() - (stat(DOWN)?.mtimeMs ?? 0) < 60_000) return plain();
  job = { ...job, script, id: `${Date.now().toString(36)}-${process.pid}` };

  let r;
  try { r = new Remote(); } catch (e) { say(e.message); return only ? 1 : plain(); }
  process.on('exit', () => r.kill());
  for (const s of ['SIGINT', 'SIGTERM', 'SIGHUP', 'SIGBREAK']) process.on(s, () => { r.kill(); process.exit(130); });
  await r.send({ t: 'hello', job: job.id, kind: job.gpu ? 'gpu' : 'cpu' });
  let m = await r.next(12_000);
  if (!m || m.t === 'error') {
    const why = m?.why ?? (r.errors.trim().split('\n').at(-1) || 'no answer');
    r.kill();
    if (!m) try { writeFileSync(DOWN, ''); } catch { /* only a hint */ }
    say(`not available (${why})${only ? '' : ', running on this PC'}`);
    return only ? 1 : plain();
  }

  let local = null;
  if (m.t === 'busy') {
    // Wait over there first: this PC is short of memory. After a while wait in both queues; whoever creates the claim folder
    // first gets the job.
    const since = Date.now();
    const claim = join(tmpdir(), `sjsu-claim-${job.id}`);
    say(`busy there (${m.why}), waiting for a slot`);
    let code = null;
    try {
      for (;;) {
        if (!only && !local && Date.now() - since > HERE_AFTER) {
          say('still busy there, also waiting for a slot on this PC');
          local = here(claim);
          local.done.then((c) => { code = c; });
        }
        if (local && existsSync(claim)) { r.bye(); return await local.done; }
        if (code !== null && code !== 75) { r.bye(); return code; }
        m = await r.next(300);
        if (m?.t === 'slot') {
          try { mkdirSync(claim); } catch { r.bye(); return await local.done; }
          local?.cancel();
          break;
        }
        if (r.closed || m?.t === 'error') {
          if (only) { say(m?.why ?? r.errors.trim()); return 1; }
          if (code === 75) return 75;
          say(`gone (${m?.why ?? (r.errors.trim().split('\n').at(-1) || 'no answer')}), running on this PC`);
          return await (local ? local.done : plain());
        }
      }
    } finally {
      setTimeout(() => rmSync(claim, { recursive: true, force: true }), 0);
      if (local) await sleep(400);                            // the loser looks at the claim before it is removed
    }
  }
  try {
    const code = await runThere(r, job);
    await r.bye();
    return code;
  } catch (e) {
    r.kill();
    say(e instanceof Elsewhere ? e.message : e.stack);
    if (only) return 1;
    say('running it on this PC');
    const code = await plain();
    if (e.remember && code === 0) { mkdirSync(dirname(memory(job)), { recursive: true }); writeFileSync(memory(job), `${job.script} ${job.rest.join(' ')}\n`); }
    return code;
  }
}
