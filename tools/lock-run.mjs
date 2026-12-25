#!/usr/bin/env node
// Run a command while holding a machine-wide lock, so only one agent uses a shared resource at a time.
//   node tools/lock-run.mjs gpu -- blender -b --python bake.py
//   node tools/lock-run.mjs npm -- npm install earcut
// Waits for the lock (default up to 45 min, LOCK_WAIT_MIN to change). A lock whose owner process died is taken over.
import { spawn } from 'node:child_process';
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const [name, sep, ...cmd] = process.argv.slice(2);
if (!name || sep !== '--' || cmd.length === 0) {
  console.error('usage: node tools/lock-run.mjs <gpu|npm> -- <command...>');
  process.exit(2);
}
const dir = join(tmpdir(), `sjsu-campus-${name}.lock`);
const info = join(dir, 'owner.json');
const waitMs = Number(process.env.LOCK_WAIT_MIN ?? 45) * 60_000;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const alive = (pid) => { try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } };

const start = Date.now();
let told = 0;
for (;;) {
  try {
    mkdirSync(dir); // atomic: fails if someone else holds it
    writeFileSync(info, JSON.stringify({ pid: process.pid, cmd: cmd.join(' ').slice(0, 200), since: new Date().toISOString() }));
    break;
  } catch (e) {
    if (e.code !== 'EEXIST') throw e;
    let owner = null;
    try { owner = JSON.parse(readFileSync(info, 'utf8')); } catch { /* being written */ }
    if (owner && !alive(owner.pid)) { rmSync(dir, { recursive: true, force: true }); continue; }
    if (!owner && Date.now() - start > 15_000 && told === 0) { rmSync(dir, { recursive: true, force: true }); continue; }
    if (Date.now() - start > waitMs) { console.error(`[lock:${name}] gave up waiting`, owner); process.exit(75); }
    if (Date.now() - told > 60_000) { console.error(`[lock:${name}] waiting, held by`, owner); told = Date.now(); }
    await sleep(1500);
  }
}

const release = () => { try { rmSync(dir, { recursive: true, force: true }); } catch { /* gone */ } };
// On Windows a shell is needed to find .cmd shims (npm, npx); quote arguments so spaces survive it.
const win = process.platform === 'win32';
const q = (a) => (win && /[\s&|<>^()]/.test(a) && !/^".*"$/.test(a) ? `"${a.replace(/"/g, '\\"')}"` : a);
const child = spawn(q(cmd[0]), cmd.slice(1).map(q), { stdio: 'inherit', shell: win });
for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(sig, () => { child.kill(); release(); process.exit(130); });
process.on('exit', release);
child.on('error', (e) => { console.error(`[lock:${name}]`, e.message); release(); process.exit(127); });
child.on('exit', (code) => { release(); process.exit(code ?? 1); });
