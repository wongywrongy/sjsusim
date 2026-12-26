#!/usr/bin/env node
// Run a command while holding a machine-wide lock, so agents don't fight over shared resources.
//   node tools/lock-run.mjs gpu -- <command>       RTX 4090: up to GPU_SLOTS (4) at once while RAM is free
//   node tools/lock-run.mjs heavy:3 -- <command>   up to 3 at once, and only while enough RAM is free
//   node tools/lock-run.mjs npm -- npm install earcut   one at a time, first come first served
// The integrated AMD chip is off limits (owner's order), so "igpu" is the same line as "gpu".
// "gpu" jobs also get the dev server on http://127.0.0.1:45170 for as long as they run.
// LOCK_WAIT_MIN (default 45) limits the wait; giving up exits with 75. LOCK_MIN_FREE_GB (default 2) is the RAM a new
// "heavy" job needs to find free; one job may always run. Locks and tickets of dead processes are cleared.
import { spawn } from 'node:child_process';
import { mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { freemem, tmpdir } from 'node:os';
import { join } from 'node:path';
import { needGpu, quietUntil, stepAside } from './quiet.mjs';

const [spec, sep, ...cmd] = process.argv.slice(2);
const [, asked, slotText] = /^([a-z0-9-]+)(?::(\d+))?$/i.exec(spec ?? '') ?? [];
const name = asked === 'igpu' ? 'gpu' : asked;
if (!name || sep !== '--' || cmd.length === 0) {
  console.error('usage: node tools/lock-run.mjs <gpu|npm|heavy:N> -- <command...>');
  process.exit(2);
}
// Quiet hours (tools/quiet.mjs): no graphics card, and one heavy job at a time at the lowest priority.
if (name === 'gpu') needGpu(cmd.join(' ').slice(0, 120));
const quiet = quietUntil();
if (quiet) stepAside();
const slots = quiet ? 1 : Math.max(1, Number(name === 'gpu' ? process.env.GPU_SLOTS ?? 4 : slotText ?? 1));
const minFree = slots > 1 ? Number(process.env.LOCK_MIN_FREE_GB ?? (name === 'gpu' ? 4.5 : 2)) * 2 ** 30 : 0;
const waitMs = Number(process.env.LOCK_WAIT_MIN ?? 45) * 60_000;
const base = join(tmpdir(), `sjsu-campus-${name}`);
const queue = `${base}.queue`;
const lockDirs = slots > 1 ? Array.from({ length: slots }, (_, i) => (name === 'gpu' && i === 0 ? `${base}.lock` : `${base}-${i}.lock`)) : [`${base}.lock`];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const alive = (pid) => { try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } };
const remove = (p) => { try { rmSync(p, { recursive: true, force: true }); } catch { /* busy or gone; the next pass retries */ } };
const owner = (dir) => { try { return JSON.parse(readFileSync(join(dir, 'owner.json'), 'utf8')); } catch { return null; } };

// ---------- queue: the oldest living ticket goes first ----------
const ticket = `${String(Date.now()).padStart(15, '0')}-${process.pid}`;
mkdirSync(queue, { recursive: true });
writeFileSync(join(queue, ticket), '');
const line = () => {
  let list = [];
  try { list = readdirSync(queue).sort(); } catch { /* recreated on next use */ }
  return list.filter((t) => {
    if (t === ticket || alive(Number(t.split('-')[1]))) return true;
    remove(join(queue, t));
    return false;
  });
};

// ---------- take a slot ----------
const ownerless = new Map(); // lock folder without an owner file: a crash between the two steps
function take() {
  if (minFree) {
    const running = lockDirs.map(owner).filter((o) => o && alive(o.pid));
    if (running.length > 0 && freemem() < minFree) return null;
    if (running.some((o) => Date.now() - Date.parse(o.since) < (name === 'gpu' ? 20_000 : 5000))) return null; // let the last one show its RAM use
  }
  for (const dir of lockDirs) {
    try {
      mkdirSync(dir); // atomic: fails if someone else holds it
    } catch {
      const o = owner(dir);
      if (o) { ownerless.delete(dir); if (!alive(o.pid)) remove(dir); }
      else if (!ownerless.has(dir)) ownerless.set(dir, Date.now());
      else if (Date.now() - ownerless.get(dir) > 15_000) { ownerless.delete(dir); remove(dir); }
      continue;
    }
    writeFileSync(join(dir, 'owner.json'), JSON.stringify({ pid: process.pid, cmd: cmd.join(' ').slice(0, 200), since: new Date().toISOString() }));
    return dir;
  }
  return null;
}

let held = null;
const release = () => { remove(join(queue, ticket)); if (held) { remove(held); held = null; } };
process.on('exit', release);

const start = Date.now();
let told = Date.now() - 45_000;
for (;;) {
  const place = line().indexOf(ticket);
  if (place <= 0) held = take();
  if (held) break;
  if (Date.now() - start > waitMs) { console.error(`[lock:${name}] gave up waiting (${place} ahead)`); process.exit(75); }
  if (Date.now() - told > 60_000) {
    told = Date.now();
    console.error(`[lock:${name}] waiting, ${Math.max(0, place)} ahead, held by`, lockDirs.map(owner).filter(Boolean).map((o) => o.cmd));
  }
  await sleep(place <= 0 ? 250 : 1000);
}
remove(join(queue, ticket));

// ---------- run ----------
// Real programs start directly. Only .cmd shims (npm, npx) need a shell on Windows; quote arguments so they survive it.
const win = process.platform === 'win32';
if (name === 'gpu') Object.assign(process.env, { SJSU_GPU_LOCKED: '1', SHOT_LOCKED: asked }); // tools started inside don't get in line again
const exe = cmd[0] === 'node' ? process.execPath : cmd[0];
const shell = win && !/\.exe$/i.test(exe);
const q = (a) => (/[\s&|<>^()]/.test(a) && !/^".*"$/.test(a) ? `"${a.replace(/"/g, '\\"')}"` : a);
const run = () => new Promise((done) => {
  const child = shell ? spawn([exe, ...cmd.slice(1)].map(q).join(' '), { stdio: 'inherit', shell }) : spawn(exe, cmd.slice(1), { stdio: 'inherit' });
  for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(sig, () => { child.kill(); release(); process.exit(130); });
  child.on('error', (e) => { console.error(`[lock:${name}]`, e.message); release(); done(127); });
  child.on('exit', (code) => { release(); done(code ?? 1); });
});
// Browser jobs find the dev server on port 45170: it starts with the job and stops after it (tools/with-server.mjs).
const wantsServer = name === 'gpu' && !/blender(\.exe|\.mjs)?\b/i.test(cmd.slice(0, 2).join(' '));
process.exit(await (wantsServer ? (await import('./with-server.mjs')).withServer(run) : run()));
