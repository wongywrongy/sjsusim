#!/usr/bin/env node
// The production build: does it build, does it hold only what it may, are its files all there, how big is it?
//   node tools/qa/check-build.mjs [--out DIR] [--site DIR]
// Builds into <out>/dist (never into dist/, which is the lead's). --site: look at a finished build instead.
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { buildSite, filesUnder, run, wireBytes } from './lib/build.mjs';
import { addBudget } from './lib/budgets.mjs';
import { root } from './lib/gpu.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { readJson } from './lib/world.mjs';

const o = partArgs();
const part = startPart('build', 'Production build', o.out);
const dir = o.site || join(o.out, 'dist');
if (!o.site) {
  const b = await buildSite(dir);
  if (b.code) {
    part.add('fail', 'build', `the production build failed: ${b.text.trim().split('\n').filter((l) => /error|fail/i.test(l)).slice(0, 3).join(' ').slice(0, 300) || b.text.trim().slice(-300)}`, { rank: 100 });
    process.exit(part.finish({ checked: 1, summary: 'No build, so nothing that needs one could be checked.' }));
  }
  part.add('pass', 'build', `the production build takes ${(b.ms / 1000).toFixed(1)} s`);
  for (const w of new Set([...b.text.matchAll(/^.*(?:warning|\(!\)).*$/gim)].map((m) => m[0].trim()))) part.add('warn', `build:${w.slice(0, 50)}`, `build warning: ${w.slice(0, 240)}`, { rank: 4 });
}

const leak = await run(process.execPath, [join(root, 'tools/check-refs-leak.mjs'), dir]);
part.add(leak.code ? 'fail' : 'pass', 'refs', leak.code ? `the reference photo check failed: ${leak.text.trim().split('\n').slice(-3).join(' ').slice(0, 300)}` : 'no reference photo is in the build', { rank: 97 });

const files = filesUnder(dir);
const sizes = new Map(files.map((f) => [f.path, f.bytes]));
const mb = (n) => Math.round(n / 1e4) / 100;
const group = (re) => mb(files.filter((f) => re.test(f.path)).reduce((a, f) => a + f.bytes, 0));

// The game asks asset-index.json what exists, so the index has to be right.
const index = existsSync(join(dir, 'asset-index.json')) ? readJson(join(dir, 'asset-index.json')) : null;
if (!index) part.add('fail', 'index', 'asset-index.json is missing: the game will find none of its data', { rank: 96 });
else {
  const wrong = Object.entries(index).filter(([p, n]) => sizes.get(p) !== n).map(([p]) => p);
  if (wrong.length) part.add('fail', 'index', `asset-index.json lists ${wrong.length} files that are missing or have another size, e.g. ${wrong.slice(0, 3).join(', ')}`, { rank: 80 });
  else part.add('pass', 'index', `asset-index.json is right about all ${Object.keys(index).length} files`);
}
// Absolute links break the site in a subfolder; a local address breaks it everywhere else.
const html = existsSync(join(dir, 'index.html')) ? readFileSync(join(dir, 'index.html'), 'utf8') : '';
const absolute = [...html.matchAll(/(?:src|href)="(\/[^/"][^"]*)"/g)].map((m) => m[1]);
if (!html) part.add('fail', 'html', 'there is no index.html', { rank: 100 });
else if (absolute.length) part.add('warn', 'html', `index.html has absolute links, which break the site in a subfolder: ${absolute.slice(0, 3).join(', ')}`, { rank: 14 });
const local = files.filter((f) => /\.(js|html|css)$/.test(f.path) && /https?:\/\/(localhost|127\.0\.0\.1)/.test(readFileSync(join(dir, f.path), 'utf8')));
if (local.length) part.add('warn', 'local', `${local.map((f) => f.path).join(', ')} mention a local address`, { rank: 14 });

const total = files.reduce((a, f) => a + wireBytes(dir, f.path), 0) / 1e6;
addBudget(part, 'totalMB', Math.round(total * 100) / 100, 'everything on the site together, in MB of download (text gzipped)', { digits: 1 });
Object.assign(part.numbers, { files: files.length, totalMB: mb(files.reduce((a, f) => a + f.bytes, 0)), totalGzippedMB: Math.round(total * 100) / 100, codeMB: group(/^assets\/.*\.(js|css|wasm)$|\.html$/), dataMB: group(/^data\//), modelsMB: group(/^models\//), texturesMB: group(/^textures\//), audioMB: group(/^audio\//), largest: files.sort((a, b) => b.bytes - a.bytes).slice(0, 5).map((f) => `${f.path} ${mb(f.bytes)} MB`) });
process.exitCode = part.finish({ checked: files.length, summary: `${files.length} files, ${part.numbers.totalMB} MB (${part.numbers.totalGzippedMB} MB with text gzipped): code ${part.numbers.codeMB}, data ${part.numbers.dataMB}, models ${part.numbers.modelsMB}, textures ${part.numbers.texturesMB}, audio ${part.numbers.audioMB}.` });
