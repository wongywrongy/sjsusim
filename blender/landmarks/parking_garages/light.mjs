#!/usr/bin/env node
// Light one garage, from its build script to the files the game loads:
//   node blender/landmarks/parking_garages/light.mjs south [--samples 768] [--pack]
// 1. light.py on a machine with a graphics card: data, bake, preview pictures   (--pack: skip this, pack the last bake again)
// 2. light_pack.py: one picture, one grid, one sheet of letters, public/data/garage/<name>.json
// 3. here: KTX2 and deflate, public/textures/garage/<name>_*
// For another garage: add its lamps, signs and column marks to PLANS in plan.py, and its id to src/garage/index.ts.
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { deflateRawSync } from 'node:zlib';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..', '..', '..');
const args = process.argv.slice(2);
const name = args.find((a) => /^[a-z]+$/.test(a));
if (!name) { console.error('usage: node blender/landmarks/parking_garages/light.mjs <south> [--samples 768] [--pack | --encode]'); process.exit(2); }
const run = (cmd, a) => {
  const r = spawnSync(cmd, a, { cwd: root, stdio: 'inherit', env: { ...process.env, PYTHONUTF8: '1' } });
  if (r.status !== 0) process.exit(r.status ?? 1);
};

if (!args.includes('--encode')) {
  const at = args.indexOf('--samples');
  if (!args.includes('--pack')) run('node', ['tools/blender.mjs', '--gpu', 'blender/landmarks/parking_garages/light.py', '--', name, '--samples', at < 0 ? '768' : args[at + 1], '--views']);
  run('node', ['tools/lock-run.mjs', 'heavy:1', '--', 'python', 'blender/landmarks/parking_garages/light_pack.py', name]);
  run('node', ['tools/lock-run.mjs', 'heavy:1', '--', 'node', 'blender/landmarks/parking_garages/light.mjs', name, '--encode']);
} else {
  const { encodePicture } = await import('../../../tools/assets/optimize.mjs');
  const from = join(root, '.tmp', 'garage', 'bake', name);
  const to = join(root, 'public', 'textures', 'garage');
  mkdirSync(to, { recursive: true });
  const put = (file, bytes) => { writeFileSync(join(to, file), bytes); console.log(`[light] ${file} ${(bytes.length / 1e6).toFixed(2)} MB`); };
  put(`${name}_light.ktx2`, await encodePicture(readFileSync(join(from, 'light.png')), { format: 'ktx2', kind: 'data', max: 4096, uastc: true }));
  put('signs.ktx2', await encodePicture(readFileSync(join(from, 'sign.png')), { format: 'ktx2', kind: 'data', uastc: true }));
  put(`${name}_air.bin`, deflateRawSync(readFileSync(join(from, 'air.raw')), { level: 9 }));
}
