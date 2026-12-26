// Compresses the facade pictures. Started by fetch_textures.py:  node labs/facade/tools/encode.mjs <folder of PNGs> <out>
//   <name>_color_1024.png  ->  _first_512, _first_1024 (a tenth of the bytes, faint blocks) and _color_1024
//   <name>_color_2048.png  ->  _color_2048            <name>_nr_<size>.png  ->  _nr_<size>
import { existsSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { encodePicture } from '../../../tools/assets/optimize.mjs';

const [from, to] = process.argv.slice(2);
const made = new Set();
for (const f of readdirSync(from).filter((f) => f.endsWith('.png')).sort()) {
  const png = readFileSync(join(from, f));
  const [, name, kind, size] = /^(\w+?)_(color|nr)_(\d+)\.png$/.exec(f);
  const jobs = [[`${name}_${kind}_${size}`, { max: Number(size), uastc: true }]];
  if (kind === 'color' && size === '1024') jobs.push(...[512, 1024].map((max) => [`${name}_first_${max}`, { max, small: true }]));
  for (const [out, options] of jobs) {
    const file = join(to, `${out}.ktx2`);
    made.add(`${out}.ktx2`);
    if (existsSync(file) && statSync(file).mtimeMs > statSync(join(from, f)).mtimeMs) continue;
    const bytes = await encodePicture(png, { format: 'ktx2', kind: kind === 'color' ? 'color' : 'data', ...options });
    writeFileSync(file, bytes);
    console.log(`  ${out}.ktx2  ${Math.round(bytes.length / 1024)} KB`);
  }
}
for (const f of readdirSync(to)) if (!made.has(f)) rmSync(join(to, f));
