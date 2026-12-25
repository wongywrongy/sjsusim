#!/usr/bin/env node
// Run a command with the dev server up on http://127.0.0.1:5170, and take the server down again afterwards.
//   node tools/with-server.mjs -- node labs/audio/tools/check_lab.mjs
// tools/lock-run.mjs does this by itself for the locks "gpu" and "igpu", so screenshots and browser checks need nothing.
//
// The first command starts the server. Commands that arrive while it runs share it. When the first one is done, nobody
// new may join, the others finish, and the server stops. The next command starts a fresh one. So it never outlives the work.
// SJSU_NO_SERVER=1 skips all of it. A server that somebody runs by hand on 5170 is used and left alone.
import { spawn } from 'node:child_process';
import { mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const PORT = 5170;
const dir = join(tmpdir(), `sjsu-campus-server-${PORT}`);
const ownerDir = `${dir}.owner`;
const leases = `${dir}.leases`;
const START_MS = 60_000;
const DRAIN_MS = 10 * 60_000;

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
  let ownerless = 0;
  for (;;) {
    let mine = false;
    try { mkdirSync(ownerDir); mine = true; } catch { /* somebody else runs it */ }
    if (mine) return own(work);
    const o = owner();
    if (!o) { // between two steps of a start, or a crash there
      ownerless ||= Date.now();
      if (Date.now() - ownerless > 15_000) { ownerless = 0; remove(ownerDir); }
    } else if (!alive(o.pid)) { // its server went down with it; make sure
      if (o.server && alive(o.server) && await answers()) { try { process.kill(o.server); } catch { /* gone */ } }
      remove(ownerDir);
    } else if (o.state === 'open') {
      mkdirSync(leases, { recursive: true });
      const lease = join(leases, String(process.pid));
      writeFileSync(lease, '');
      if (owner()?.state === 'open') { try { return await work(); } finally { remove(lease); } }
      remove(lease); // it closed in this moment: wait for the next one
    }
    await sleep(250);
  }
}

async function own(work) {
  let server = null;
  const stop = () => { server?.kill(); server = null; remove(ownerDir); };
  process.on('exit', stop);
  try {
    if (!(await answers())) {
      // Vite stops by itself when its standard input ends, so it also goes down if this process is killed.
      server = spawn(process.execPath, [join(root, 'node_modules/vite/bin/vite.js'), '--port', String(PORT), '--logLevel', 'warn'], { cwd: root, stdio: ['pipe', 'ignore', 'inherit'], windowsHide: true, env: { ...process.env, CI: '' } });
      setOwner({ state: 'starting', server: server.pid });
      const until = Date.now() + START_MS;
      while (!(await answers())) {
        if (server.exitCode !== null || Date.now() > until) throw new Error(`the dev server did not start on port ${PORT}`);
        await sleep(150);
      }
    }
    setOwner({ state: 'open', server: server?.pid });
    return await work();
  } finally {
    if (owner()?.pid === process.pid) setOwner({ state: 'closing', server: server?.pid });
    if (server) for (const until = Date.now() + DRAIN_MS; others().length > 0 && Date.now() < until;) await sleep(250);
    stop();
    process.off('exit', stop);
  }
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const [sep, ...cmd] = process.argv.slice(2);
  if (sep !== '--' || cmd.length === 0) { console.error('usage: node tools/with-server.mjs -- <command...>'); process.exit(2); }
  process.exitCode = await withServer(() => new Promise((done) => {
    const exe = cmd[0] === 'node' ? process.execPath : cmd[0];
    const child = spawn(exe, cmd.slice(1), { stdio: 'inherit', env: process.env });
    child.on('error', (e) => { console.error(e.message); done(127); });
    child.on('exit', (code) => done(code ?? 1));
  }));
}
