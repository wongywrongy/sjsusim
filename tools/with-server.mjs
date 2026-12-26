#!/usr/bin/env node
// Run a command with the dev server up on http://127.0.0.1:45170, and take the server down again afterwards.
//   node tools/with-server.mjs -- node labs/audio/tools/check_lab.mjs
// tools/lock-run.mjs does this by itself for the lock "gpu", so screenshots and browser checks need nothing.
//
// The first command starts a keeper that holds the server; everything that comes later shares it. The keeper takes the
// server down IDLE_MS after the last command has finished, so it never outlives the work.
// SJSU_NO_SERVER=1 skips all of it. A server that somebody runs by hand on 45170 is used and left alone.
import { spawn } from 'node:child_process';
import { mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const PORT = 45170; // above the ports Windows reserves at random (1024 to 15000 on this PC)
const dir = join(tmpdir(), `sjsu-campus-server-${PORT}`);
const ownerDir = `${dir}.owner`;
const leases = `${dir}.leases`;
const START_MS = 60_000;
const IDLE_MS = 20_000;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const alive = (pid) => { try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } };
const remove = (p) => { try { rmSync(p, { recursive: true, force: true }); } catch { /* busy or gone */ } };
const owner = () => { try { return JSON.parse(readFileSync(join(ownerDir, 'owner.json'), 'utf8')); } catch { return null; } };
function setOwner(state) {
  const tmp = join(ownerDir, `owner.${process.pid}.tmp`);
  writeFileSync(tmp, JSON.stringify({ pid: process.pid, ...state }));
  renameSync(tmp, join(ownerDir, 'owner.json')); // readers never see half a file
}
async function answers() {
  try { return (await fetch(`http://127.0.0.1:${PORT}/asset-index.json`, { signal: AbortSignal.timeout(5000) })).ok; } catch { return false; }
}
function others() {
  let list = [];
  try { list = readdirSync(leases); } catch { /* nobody joined yet */ }
  return list.filter((f) => { if (alive(Number(f))) return true; remove(join(leases, f)); return false; });
}

/** Run `work` while the server is up. Returns what `work` returns. */
export async function withServer(work) {
  if (process.env.SJSU_NO_SERVER === '1' || process.env.SJSU_SERVER === 'up') return work();
  const before = process.env.SJSU_SERVER;
  process.env.SJSU_SERVER = 'up'; // commands started inside don't do this again
  try { return await share(work); } finally { if (before === undefined) delete process.env.SJSU_SERVER; else process.env.SJSU_SERVER = before; }
}

async function share(work) {
  mkdirSync(leases, { recursive: true });
  const lease = join(leases, String(process.pid));
  const leave = () => remove(lease);
  process.on('exit', leave);
  try {
    writeFileSync(lease, ''); // first the lease, then the look at the state: the keeper does it the other way round
    let started = 0;
    for (const until = Date.now() + 3 * START_MS; ; await sleep(250)) {
      const o = owner();
      if (o ? o.state === 'open' && alive(o.pid) : false) { if (await answers()) break; }
      else if (o && !alive(o.pid)) { // killed; its server goes down with it
        if (o.server && alive(o.server)) { try { process.kill(o.server); } catch { /* gone */ } }
        remove(ownerDir);
      } else if (!o && Date.now() - started > 15_000) {
        if (await answers()) break; // somebody's own server
        started = Date.now();
        remove(ownerDir); // a crash between two steps of a start
        spawn(process.execPath, [fileURLToPath(import.meta.url), '--keep'], { cwd: root, detached: true, stdio: 'ignore', windowsHide: true }).unref();
      }
      if (Date.now() > until) throw new Error(`the dev server did not start on port ${PORT}`);
    }
    return await work();
  } finally {
    leave();
    process.off('exit', leave);
  }
}

/** The process that holds the server while anybody has a lease. */
async function keep() {
  try { mkdirSync(ownerDir); } catch { return; } // somebody else was faster
  // Vite stops by itself when its standard input ends, so it also goes down if this process is killed.
  const server = spawn(process.execPath, [join(root, 'node_modules/vite/bin/vite.js'), '--port', String(PORT), '--strictPort', '--logLevel', 'warn'], { cwd: root, stdio: ['pipe', 'ignore', 'ignore'], windowsHide: true, env: { ...process.env, CI: '' } });
  const stop = () => { server.kill(); remove(ownerDir); };
  process.on('exit', stop);
  const set = (state) => setOwner({ state, server: server.pid });
  set('starting');
  for (const until = Date.now() + START_MS; !(await answers()); await sleep(150)) if (server.exitCode !== null || Date.now() > until) process.exit(1);
  set('open');
  for (let last = Date.now(); server.exitCode === null; await sleep(1000)) {
    if (others().length > 0) last = Date.now();
    if (Date.now() - last < IDLE_MS) continue;
    set('closing');
    if (others().length === 0) break;
    set('open'); // somebody came in this moment
  }
  process.exit(0);
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const [sep, ...cmd] = process.argv.slice(2);
  if (sep === '--keep') await keep();
  if (sep !== '--' || cmd.length === 0) { console.error('usage: node tools/with-server.mjs -- <command...>'); process.exit(2); }
  process.exitCode = await withServer(() => new Promise((done) => {
    const exe = cmd[0] === 'node' ? process.execPath : cmd[0];
    const child = spawn(exe, cmd.slice(1), { stdio: 'inherit', env: process.env });
    child.on('error', (e) => { console.error(e.message); done(127); });
    child.on('exit', (code) => done(code ?? 1));
  }));
}
