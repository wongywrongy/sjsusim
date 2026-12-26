// Packs the light maps: pairs of <in.png> <out.ktx2>. High quality (UASTC), no smaller versions: light has no fine pattern that could flicker.
import { readFileSync, writeFileSync } from 'node:fs';
import { encodePicture } from '../../../../tools/assets/optimize.mjs';

const a = process.argv.slice(2);
for (let i = 0; i < a.length; i += 2) {
  const b = await encodePicture(readFileSync(a[i]), { format: 'ktx2', kind: 'data', uastc: true, mipmaps: false });
  writeFileSync(a[i + 1], b);
  console.log(' ', a[i + 1].split(/[\\/]/).pop(), (b.length / 1e6).toFixed(2), 'MB');
}
