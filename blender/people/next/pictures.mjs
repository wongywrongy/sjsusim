// The shared sheets as KTX2: node tools/lock-run.mjs heavy:1 -- node blender/people/next/pictures.mjs [name ...]
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { encodePicture } from '../../../tools/assets/optimize.mjs';

const high = fileURLToPath(new URL('high/', import.meta.url));
const out = fileURLToPath(new URL('../../../public/textures/people/next/', import.meta.url));
mkdirSync(out, { recursive: true });
const names = process.argv.length > 2 ? process.argv.slice(2) : [0, 1, 2, 3].flatMap((k) => [`sheet${k}_color`, `sheet${k}_nra`, `weave${k}`]);
let all = 0;
for (const n of names) {
  if (!existsSync(`${high}${n}.png`)) throw new Error(`no ${n}.png, run bake.py first`);
  const b = await encodePicture(readFileSync(`${high}${n}.png`), { format: 'ktx2', kind: n.endsWith('color') ? 'color' : 'data', max: 1024, uastc: true });
  writeFileSync(`${out}${n}.ktx2`, b);
  all += b.length;
  console.log(n, (b.length / 1e6).toFixed(2), 'MB');
}
console.log('together', (all / 1e6).toFixed(2), 'MB');
