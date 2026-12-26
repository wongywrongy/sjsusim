#!/usr/bin/env node
// Is every GLB and every texture in public/ inside its budget? Limits: tools/assets/budgets.json ("files" and "share").
//
//   node tools/assets/check.mjs                         everything, only what needs attention
//   node tools/assets/check.mjs models/landmarks        one folder or file (relative to public/)
//   node tools/assets/check.mjs --all                   every file with its numbers
//   node tools/assets/check.mjs --json                  the same for scripts
//
// A model that gpu-models.mjs has converted counts with the pictures and the size of the file the game loads.
//
// OVER   a limit is broken: too many triangles, too much texture memory, no _lod1 file, unknown picture format. Exit
//        code 1. File sizes are shown, but never a failure.
// note   allowed, but costs something for nothing: uncompressed geometry, PNG inside, cameras, unused materials.
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { finalGlb, gpuPath, sharpPath } from './gpu-models.mjs';
import { gpuBytes, pictureSize, weighGlb } from './lib/glb.mjs';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const MB = 1e6;
const f = (v, d = 1) => v.toLocaleString('en-US', { maximumFractionDigits: d });

/** `*` = anything but a slash, `**` = any folders. */
export function globToRegExp(glob) {
  const body = glob.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*\*\/|\*\*|\*/g, (m) => (m === '**/' ? '(?:.*/)?' : m === '**' ? '.*' : '[^/]*'));
  return new RegExp(`^${body}$`);
}
export const ruleFor = (rules, path) => rules.find((r) => globToRegExp(r.match).test(path)) ?? null;
/** "a_lod0.glb" and "a.glb" both have their light version in "a_lod1.glb". */
export const lod1Of = (path) => path.replace(/(_lod0)?\.glb$/, '_lod1.glb');

export function checkModel(path, w, rule, exists) {
  const over = [];
  const notes = [...w.junk];
  const limit = (what, value, max, unit = '') => max !== undefined && value > max && over.push(`${what} ${f(value, 2)}${unit}, limit ${f(max, 2)}${unit}`);
  const textureMB = w.textures.reduce((n, t) => n + gpuBytes(t), 0) / MB;
  if (rule) {
    limit('triangles', w.triangles, rule.triangles);
    limit('draws', w.draws, rule.draws);
    limit('texture memory', textureMB, rule.textureMB, ' MB');
    for (const t of w.textures) if (Math.max(t.width, t.height) > rule.texturePx) over.push(`"${t.name}" is ${t.width} x ${t.height}, limit ${rule.texturePx} px`);
    if (rule.needsLod1 && !exists(lod1Of(path))) over.push(`no light version (${lod1Of(path).split('/').at(-1)})`);
  }
  if (!w.compressed && w.bytes > 100_000) notes.push('geometry is not compressed (meshopt)');
  for (const t of w.textures) {
    if (t.format === 'png' && t.bytes > 50_000) notes.push(`"${t.name}" is a PNG inside`);
    if (t.format === 'ktx2' && (t.width % 4 || t.height % 4)) over.push(`"${t.name}" is ${t.width} x ${t.height}: KTX2 needs multiples of 4`);
  }
  return { over, notes: [...new Set(notes)], textureMB };
}

export function checkPicture(size, bytes, rule) {
  if (!size) return { over: ['unknown picture format'], notes: [], textureMB: 0 };
  const over = [];
  const notes = [];
  if (rule && Math.max(size.width, size.height) > rule.px) over.push(`${size.width} x ${size.height}, limit ${rule.px} px`);
  if (size.format === 'ktx2' && (size.width % 4 || size.height % 4)) over.push('KTX2 needs multiples of 4');
  if (size.format === 'png' && bytes > 200_000) notes.push('PNG: WebP is smaller, KTX2 needs a quarter of the memory');
  return { over, notes, textureMB: gpuBytes(size) / MB };
}

function main() {
  const args = process.argv.slice(2);
  const bad = args.find((a) => a.startsWith('--') && !['--all', '--json'].includes(a));
  if (bad) {
    console.error('usage: node tools/assets/check.mjs [folder or file under public/ ...] [--all] [--json]');
    process.exit(2);
  }
  const publicDir = join(root, 'public');
  const { files } = JSON.parse(readFileSync(join(root, 'tools/assets/budgets.json'), 'utf8'));
  const wanted = args.filter((a) => !a.startsWith('--')).map((a) => (existsSync(join(publicDir, a)) ? join(publicDir, a) : resolve(a)));
  for (const w of wanted) {
    if (existsSync(w)) continue;
    console.error(`[assets] there is no ${relative(root, w)}`);
    process.exit(2);
  }
  const index = join(publicDir, 'models/gpu/index.json');
  const converted = existsSync(index) ? JSON.parse(readFileSync(index, 'utf8')).files : {};
  const found = [];
  const walk = (p) => {
    if (p === join(publicDir, 'models/gpu')) return;
    if (statSync(p).isDirectory()) for (const e of readdirSync(p).sort()) walk(join(p, e));
    else if (/\.(glb|gltf|png|jpe?g|webp|ktx2|avif)$/i.test(p)) found.push(p);
  };
  for (const p of wanted.length ? wanted : [publicDir]) walk(p);

  const rows = found.map((file) => {
    const path = relative(publicDir, file).replace(/\\/g, '/');
    try {
      if (/\.gltf$/i.test(path)) return { path, over: ['the game loads .glb only'], notes: [] };
      if (/\.glb$/i.test(path)) {
        const w = weighGlb(file);
        const made = converted[path];
        const gpu = join(publicDir, gpuPath(path));
        if (made?.source === w.bytes && existsSync(gpu)) {
          const sharp = join(publicDir, sharpPath(path));
          const { textures } = weighGlb('', finalGlb(readFileSync(gpu), existsSync(sharp) ? readFileSync(sharp) : null));
          Object.assign(w, { bytes: made.bytes + (made.sharp ?? 0), textures });
        }
        const { textures, ...numbers } = w;
        return { path, ...numbers, pictures: textures.length, ...checkModel(path, w, ruleFor(files.models, path), (p) => existsSync(join(publicDir, p))) };
      }
      const b = readFileSync(file);
      return { path, bytes: b.length, ...checkPicture(pictureSize(b), b.length, ruleFor(files.textures, path)) };
    } catch (e) {
      return { path, over: [`can't be read: ${e.message}`], notes: [] };
    }
  });
  const over = rows.filter((r) => r.over.length);
  if (args.includes('--json')) {
    console.log(JSON.stringify(rows, null, 2));
    process.exit(over.length ? 1 : 0);
  }
  for (const r of rows) {
    if (!args.includes('--all') && !r.over.length && !r.notes.length) continue;
    const numbers = r.triangles === undefined ? `${f((r.bytes ?? 0) / MB, 2)} MB` : `${f(r.triangles)} triangles, ${r.draws} draws, ${f(r.bytes / MB, 2)} MB, textures ${f(r.textureMB)} MB`;
    console.log(`${r.over.length ? 'OVER' : r.notes.length ? 'note' : 'ok  '} ${r.path}   ${numbers}`);
    for (const o of r.over) console.log(`       ! ${o}`);
    for (const o of r.notes) console.log(`       - ${o}`);
  }
  const models = rows.filter((r) => r.triangles !== undefined);
  console.log(`[assets] ${models.length} models (${f(models.reduce((n, r) => n + r.bytes, 0) / MB)} MB) and ${rows.length - models.length} pictures (${f(rows.filter((r) => r.triangles === undefined).reduce((n, r) => n + (r.bytes ?? 0), 0) / MB)} MB); ${over.length} over a limit`);
  process.exit(over.length ? 1 : 0);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
