#!/usr/bin/env node
// Run a Blender Python script headless, on this PC or on the second machine ("atlas", over SSH), whichever has a free slot.
//   node tools/blender.mjs blender/landmarks/tower_hall/build.py -- --preview
//   node tools/blender.mjs --gpu blender/landmarks/tower_hall/bake.py     (takes a GPU slot)
//   node tools/blender.mjs --open file.blend script.py                    (open a .blend first)
//   node tools/blender.mjs --here ...  /  --atlas ...                     (force this PC / the second machine)
//   node tools/blender.mjs --status                                       (what runs on the second machine)
// The second machine is asked first; if it is busy the job waits in both queues, if it is away the job runs here.
// SJSU_REMOTE=off, or a file .tmp/atlas/off, switches it off. How it works: tools/atlas/client.mjs.
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { quietUntil } from './quiet.mjs';

const self = fileURLToPath(import.meta.url);
const root = join(dirname(self), '..');
let args = process.argv.slice(2);

// The last step of a job that waits in both queues: it runs only if it is the first to create the claim folder.
if (args[0] === '--claim') {
  try { mkdirSync(args[1]); } catch { process.exit(0); }
  process.exit(spawnSync(args[2], args.slice(3), { stdio: 'inherit' }).status ?? 1);
}

const exe = [process.env.BLENDER, 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe', '/Applications/Blender.app/Contents/MacOS/Blender', 'blender']
  .find((p) => p && (p === 'blender' || existsSync(p)));

const gpu = args.includes('--gpu');
args = args.filter((a) => a !== '--gpu');
let blend = [], force = null, status = false;
for (;;) {
  if (args[0] === '--open') { blend = [args[1]]; args = args.slice(2); }
  else if (args[0] === '--here' || args[0] === '--atlas') { force = args[0].slice(2); args = args.slice(1); }
  else if (args[0] === '--status') { status = true; args = args.slice(1); }
  else break;
}
const [script, ...rest] = args;
// Half load (tools/load.mjs): Cycles on the graphics card takes all of it, so those jobs run on the second machine or not at all.
if (gpu) {
  if (force === 'here') { console.error('[load] no Blender jobs on this PC\'s graphics card (owner\'s order, half load). Use the second machine.'); process.exit(75); }
  force = 'atlas';
}
// Quiet hours (tools/quiet.mjs): only the second machine, unless a job without the graphics card must run here.
if (!force && quietUntil()) force = 'atlas';
if (!script && !status) { console.error('usage: node tools/blender.mjs [--gpu] [--here | --atlas] [--open file.blend] <script.py> [-- args]'); process.exit(2); }

const blenderArgs = ['--background', '--factory-startup', ...blend, '--python-exit-code', '1', '--python', script, ...rest];
// CPU runs share a few slots that open only while RAM is free, so a big swarm can't run the PC out of memory.
const lock = gpu ? 'gpu' : `heavy:${2}`;

/** Start the job on this PC. With `claim` it runs only if nobody else created that folder first. */
function here(claim) {
  const command = claim ? [process.execPath, self, '--claim', claim, exe, ...blenderArgs] : [exe, ...blenderArgs];
  const child = spawn(process.execPath, [join(root, 'tools', 'lock-run.mjs'), lock, '--', ...command], { stdio: 'inherit', cwd: root, env: { ...process.env, PYTHONUTF8: '1' } });
  const done = new Promise((r) => { child.on('error', () => r(1)); child.on('exit', (code) => r(code ?? 1)); });
  const cancel = () => {                                     // it is still waiting in line: take its ticket out
    child.kill();
    const queue = join(tmpdir(), `sjsu-campus-${lock.split(':')[0]}.queue`);
    try { for (const t of readdirSync(queue)) if (t.endsWith(`-${child.pid}`)) rmSync(join(queue, t), { force: true }); } catch { /* cleared by the others */ }
  };
  return { done, cancel };
}

let remote = null;
if (force !== 'here') {
  try {
    remote = await import('./atlas/client.mjs');
    if (!remote.remoteOn()) remote = null;
  } catch (e) { console.error('[atlas] switched off by an error:', e.message); }
}
if (status) process.exit(remote ? await remote.status() : (console.log('the second machine is switched off'), 0));
if (!remote && force === 'atlas') { console.error('[atlas] the second machine is switched off'); process.exit(1); }
process.exit(await (remote ? remote.run({ script, blend, rest, gpu, force }, here) : here(null).done));
