#!/usr/bin/env node
// Baked light for the hand-made buildings: how much sky every spot sees, how dark corners are, and the light of the
// building's own lamps and windows after dark. Nothing in it depends on the hour, so it is right at noon and at night.
//
//   node tools/bake/bake.mjs student_union             after build.py: puts the bake back (seconds, no Blender), or says it
//                                                      is out of date and exits 1
//   node tools/bake/bake.mjs student_union --bake      bakes again first if it is out of date (RTX 4090, under the GPU lock)
//   node tools/bake/bake.mjs --check                   every landmark that has a bake: up to date, missing from the GLB, or old
//   node tools/bake/bake.mjs --all                     the same as naming every landmark that has a bake
//     --force      bake again even if nothing changed          --samples 512   rays per point
//     --refit      only make the picture again from the light traced last (after changing the strength in fit.py)
//     --cpu        bake on the processor (for trying things)   --to DIR        write the GLBs there, leave public/ alone
//     --accept 1   percent of the surface that may have changed since the bake; it borrows its shade from next to it
//
// ORDER AFTER A CHANGE:  build.py  ->  this  ->  tools/assets/gpu-models.mjs (part of npm run postdata).
// Running it on an already baked file is fine.
//
// WHERE: results lie in blender/bake/results/<file>.bake (keep them: they are the bake), work files in .tmp/bake/.
// The GLB gets one lossless WebP in its glTF occlusion slot on the second UV set and asset.extras.bake
// = { key }, by which gpu-models.mjs knows to make it KTX2 without mipmaps or resizing. R, G and B are explained in tools/bake/fit.py; src/light reads them.
// STEPS: dump.mjs (GLB to arrays), charts.py (flat pieces, sample points, neighbors), blender/bake/trace.py (Cycles),
// fit.py (picture and UVs), lib/result.mjs (into the GLB). Python steps need numpy and scipy: .venv has both.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, readdirSync, renameSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { gpuBytes, weighGlb } from '../assets/lib/glb.mjs';
import { dump } from './dump.mjs';
import { apply, compare, readResult, writeResult } from './lib/result.mjs';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const MODELS = join(root, 'public/models/landmarks');
const RESULTS = join(root, 'blender/bake/results');
const WORK = join(root, '.tmp/bake');
const python = [join(root, '.venv/Scripts/python.exe'), join(root, '.venv/bin/python')].find(existsSync) ?? 'python';

const args = process.argv.slice(2);
const flag = (n) => args.includes(`--${n}`);
const value = (n, d) => (flag(n) ? args[args.indexOf(`--${n}`) + 1] : d);
const taking = new Set(['samples', 'to', 'accept', 'sky', 'near'].filter(flag).map((n) => args.indexOf(`--${n}`) + 1));
const names = args.filter((a, i) => !a.startsWith('--') && !taking.has(i));
const accept = Number(value('accept', 1)) / 100;
const samples = value('samples', '512');

const run = (cmd, a) => {
  const r = spawnSync(cmd, a, { cwd: root, stdio: ['ignore', 'pipe', 'pipe'], encoding: 'utf8', env: { ...process.env, PYTHONUTF8: '1' }, maxBuffer: 1e8 });
  const text = `${r.stdout ?? ''}${r.stderr ?? ''}`;
  for (const line of text.split(/\r?\n/)) if (/^\[(charts|trace|fit|gpu|lock)/.test(line) && !/round \d/.test(line)) console.log(line);
  if (r.status !== 0) throw new Error(`${relative(root, a.find((x) => /\.(py|mjs)$/.test(x)) ?? cmd)} failed\n${text.slice(-2500)}`);
};
/** The Python steps take a gigabyte or two: only as many at once as the memory allows. */
const heavy = (a) => run(process.execPath, ['tools/lock-run.mjs', 'heavy:3', '--', python, ...a]);
const MB = (n) => (n / 1e6).toFixed(2);
const levels = (name) => [name, `${name}_lod1`].filter((n) => existsSync(join(MODELS, `${n}.glb`)));

const manifest = JSON.parse(readFileSync(join(root, 'public/data/manifest.json'), 'utf8'));
const idOf = new Map(manifest.buildings.filter((b) => b.model).map((b) => [b.model.path.split('/').pop().replace('.glb', ''), b.id]));

/** Far versions of the hand-made buildings as arrays, for whatever stands next to them. */
async function around() {
  const at = {};
  for (const [name, id] of idOf) {
    const file = [`${name}_lod1`, name].map((n) => join(MODELS, `${n}.glb`)).find(existsSync);
    if (!file) continue;
    const out = join(WORK, '_around', name);
    const done = join(out, 'model.json');
    // BAKE_AROUND=keep: several bakes side by side must not write here at the same time.
    if (!existsSync(done) || (process.env.BAKE_AROUND !== 'keep' && statSync(done).mtimeMs < statSync(file).mtimeMs)) await dump(file, out);
    at[id] = out;
  }
  return at;
}

/** Red, green and blue have to come back exactly as they went in. */
const picture = (png) => sharp(png).webp({ lossless: true, exact: true, effort: 6 }).toBuffer();

async function bake(name, list) {
  const id = idOf.get(name);
  if (!id) throw new Error(`no building in the manifest uses models/landmarks/${name}.glb`);
  const work = (n) => join(WORK, n);
  const near = flag('refit') ? {} : await around();
  for (const n of flag('refit') ? [] : list) {
    await dump(join(MODELS, `${n}.glb`), join(work(n), 'model'));
    writeFileSync(join(work(n), 'neighbors.json'), JSON.stringify(near));
    heavy(['tools/bake/charts.py', work(n), id, ...(n.endsWith('_lod1') ? ['--lod1'] : [])]);
  }
  // One short job for both levels; everything else happens outside the lock.
  if (!flag('refit')) run(process.execPath, ['tools/blender.mjs', ...(flag('cpu') ? [] : ['--gpu']), 'blender/bake/trace.py', '--', ...list.map((n) => relative(root, work(n)).replaceAll('\\', '/')), '--samples', samples, ...(flag('cpu') ? ['--cpu'] : [])]);
  mkdirSync(RESULTS, { recursive: true });
  for (const n of list) {
    heavy(['tools/bake/fit.py', work(n), ...(n.endsWith('_lod1') ? ['--lod1'] : []), ...['sky', 'near'].flatMap((k) => (flag(k) ? [`--${k}`, value(k)] : []))]);
    const floats = (f) => { const b = readFileSync(join(work(n), f)); return new Float32Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); };
    const fit = JSON.parse(readFileSync(join(work(n), 'fit.json'), 'utf8'));
    writeResult(join(RESULTS, `${n}.bake`), {
      pos: floats('model/pos.f32'), uv: floats('uv1.f32'), picture: await picture(join(work(n), 'picture.png')),
      head: { building: id, samples: Number(samples), width: fit.width, height: fit.height },
    });
  }
}

const describe = (file, b) => {
  const w = weighGlb(file, b);
  return `${MB(w.bytes)} MB, ${w.draws} draws, ${w.triangles} triangles, textures ${MB(w.textures.reduce((n, t) => n + gpuBytes(t), 0))} MB on the GPU`;
};

/** Returns "ok", "put back" or "old". */
async function put(n, write) {
  const file = join(MODELS, `${n}.glb`);
  const r = readResult(join(RESULTS, `${n}.bake`));
  if (!r) return console.log(`${n}: not baked yet`), 'old';
  const c = await compare(file, r);
  const share = `${(c.changed * 100).toFixed(2)} % of its surface`;
  if (c.changed > accept) return console.log(`${n}: OUT OF DATE, ${share} changed since the bake (${c.lost} new triangles). Run: node tools/bake/bake.mjs ${n.replace('_lod1', '')} --bake`), 'old';
  const note = c.changed > 1e-5 ? ` (${share} is new and borrows its shade from next to it)` : '';
  if (c.marked?.key === r.head.key && !value('to')) return console.log(`${n}: up to date${note}`), 'ok';
  if (!write) return console.log(`${n}: the bake fits but is not in the GLB${note}. Run: node tools/bake/bake.mjs ${n.replace('_lod1', '')}`), 'old';
  const before = readFileSync(file);
  const out = await apply(c, r);
  // Still the same building?
  const target = value('to') ? join(root, value('to'), `${n}.glb`) : file;
  mkdirSync(dirname(target), { recursive: true });
  writeFileSync(`${target}.new`, out);
  const again = await compare(`${target}.new`, r);
  const [a, b] = [weighGlb(file, before), weighGlb(target, out)];
  if (again.P.length !== c.P.length || again.changed > accept + 1e-6 || a.draws !== b.draws || Math.abs(a.triangles - b.triangles) > 0) throw new Error(`${n}: the result is not the same model (${describe(file, before)} became ${describe(target, out)})`);
  for (const m of again.doc.getRoot().listMaterials()) if (m.getOcclusionTexture() && (m.getOcclusionTextureInfo().getMinFilter() !== 9729 || m.getOcclusionTextureInfo().getTexCoord() !== 1)) throw new Error(`${n}: the picture lost its sampler`);
  renameSync(`${target}.new`, target);
  console.log(`${n}: bake put back${note}\n   before ${describe(file, before)}\n   after  ${describe(target, out)}`);
  return 'put back';
}

async function main() {
  const known = existsSync(RESULTS) ? readdirSync(RESULTS).filter((f) => f.endsWith('.bake')).map((f) => f.replace(/(_lod1)?\.bake$/, '')) : [];
  const list = flag('check') || flag('all') ? [...new Set([...names, ...known])] : names;
  if (!list.length) { console.error('usage: node tools/bake/bake.mjs <landmark ...> [--bake] [--force] [--refit] [--check] [--all] [--accept 1] [--samples 512] [--cpu] [--to DIR]'); process.exit(2); }
  let bad = 0;
  for (const name of list) {
    const files = levels(name);
    if (!files.length) { console.error(`${name}: no such model in public/models/landmarks`); bad++; continue; }
    if (flag('bake') || flag('force') || flag('refit')) {
      const old = [];
      for (const n of files) {
        const r = readResult(join(RESULTS, `${n}.bake`));
        if (flag('force') || flag('refit') || !r || (await compare(join(MODELS, `${n}.glb`), r)).changed > accept) old.push(n);
      }
      if (old.length) await bake(name, old);
    }
    for (const n of files) if ((await put(n, !flag('check'))) === 'old') bad++;
  }
  process.exit(bad ? 1 : 0);
}
main().catch((e) => { console.error(`[bake] ${e.message}`); process.exit(1); });
