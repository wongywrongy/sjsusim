#!/usr/bin/env node
// Run a Blender Python script headless.
//   node tools/blender.mjs blender/landmarks/tower_hall/build.py -- --preview
//   node tools/blender.mjs --gpu blender/landmarks/tower_hall/bake.py     (takes the GPU lock)
//   node tools/blender.mjs --open file.blend script.py                    (open a .blend first)
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const exe = [process.env.BLENDER, 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe', '/Applications/Blender.app/Contents/MacOS/Blender', 'blender']
  .find((p) => p && (p === 'blender' || existsSync(p)));

let args = process.argv.slice(2);
const gpu = args.includes('--gpu');
args = args.filter((a) => a !== '--gpu');
let blend = [];
if (args[0] === '--open') { blend = [args[1]]; args = args.slice(2); }
const [script, ...rest] = args;
if (!script) { console.error('usage: node tools/blender.mjs [--gpu] [--open file.blend] <script.py> [-- args]'); process.exit(2); }

const blenderArgs = ['--background', '--factory-startup', ...blend, '--python-exit-code', '1', '--python', script, ...rest];
// CPU runs share a few slots that open only while RAM is free, so a big swarm can't run the PC out of memory.
const lock = gpu ? 'gpu' : `heavy:${process.env.HEAVY_SLOTS ?? 4}`;
const r = spawnSync(process.execPath, [join(root, 'tools', 'lock-run.mjs'), lock, '--', exe, ...blenderArgs], { stdio: 'inherit', cwd: root, env: { ...process.env, PYTHONUTF8: '1' } });
process.exit(r.status ?? 1);
