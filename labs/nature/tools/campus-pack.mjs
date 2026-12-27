/**
 * The campus masks (campus_wear.py) as KTX2 in public/textures/nature/wear/campus/, which there are, and how many marks lie on each.
 *
 *   node tools/lock-run.mjs heavy:1 -- node labs/nature/tools/campus-pack.mjs
 *
 * The encoder is pipeline/city_photo/pack.mjs, which remembers what it has packed. Tiles that show no ground are left out.
 */
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, readdirSync, statSync, unlinkSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../../', import.meta.url));
const work = join(root, 'data/cache/wear/campus');
const out = join(root, 'public/textures/nature/wear/campus');
const { tiles, marks, kinds } = JSON.parse(readFileSync(join(work, 'index.json'), 'utf8'));
const names = tiles.map((t) => `${t}.ktx2`).sort();
mkdirSync(out, { recursive: true });
const r = spawnSync(process.execPath, [join(root, 'pipeline/city_photo/pack.mjs'), work, out, JSON.stringify(names)], { stdio: 'inherit', cwd: root });
if (r.status !== 0) process.exit(r.status ?? 1);
for (const f of readdirSync(out)) if (!names.includes(f)) unlinkSync(join(out, f));
writeFileSync(join(root, 'public/data/nature/wear/campus.json'), `${JSON.stringify({ tiles, marks, kinds })}\n`);
const sizes = names.map((n) => statSync(join(out, n)).size);
console.log(`[wear] ${names.length} tiles, ${(sizes.reduce((a, b) => a + b, 0) / 1e6).toFixed(1)} MB, largest ${(Math.max(...sizes) / 1e3).toFixed(0)} kB`);
