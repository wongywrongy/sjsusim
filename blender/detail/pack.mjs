// The baked layers (.tmp/detail/layers) -> public/textures/detail/<sheet>_{a,b}.ktx2 and <sheet>.json.
//
//   node blender/detail/pack.mjs [name ...] [--2k]
//
// 1024 px; --2k also writes <sheet>_{a,b}_2k.ktx2 with 2048 px, which nothing in the game loads (no visible gain from 2 m). What is in each channel: blender/detail/sheets.py.
import { mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { encodeToKTX2 } from 'ktx2-encoder';
import sharp from 'sharp';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const from = resolve(root, '.tmp/detail/layers');
const to = resolve(root, 'public/textures/detail');
mkdirSync(to, { recursive: true });
const big = process.argv.includes('--2k');
const want = process.argv.slice(2).filter((a) => !a.startsWith('--'));
const names = readdirSync(from).filter((f) => f.endsWith('.json')).map((f) => f.slice(0, -5)).filter((n) => !want.length || want.includes(n)).sort();

/** Halves a normal map the right way: the average of the directions, not of the numbers. */
async function raw(file, size, normal) {
  const { data, info } = await sharp(file).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  let n = info.width, d = Float32Array.from(data);
  while (n > size) {
    const h = n / 2, o = new Float32Array(h * h * 4);
    for (let y = 0; y < h; y++) for (let x = 0; x < h; x++) for (let c = 0; c < 4; c++) {
      const i = (y * 2 * n + x * 2) * 4 + c, e = [d[i], d[i + 4], d[i + n * 4], d[i + n * 4 + 4]];
      o[(y * h + x) * 4 + c] = !normal && c < 3 ? 255 * ((e.reduce((s, v) => s + (v / 255) ** 2.2, 0) / 4) ** (1 / 2.2)) : (e[0] + e[1] + e[2] + e[3]) / 4;
    }
    n = h; d = o;
  }
  return { data: Uint8Array.from(d, (v) => Math.max(0, Math.min(255, Math.round(v)))), width: n, height: n };
}

const log = console.log;
let total = 0;
for (const name of names) {
  const meta = JSON.parse(readFileSync(resolve(from, name + '.json'), 'utf8'));
  const bytes = {};
  for (const [side, normal] of [['a', false], ['b', true]]) for (const [tail, size] of [['', 1024], ...(big ? [['_2k', 2048]] : [])]) {
    const src = resolve(from, `${name}_${side}.png`);
    if (tail && (await sharp(src).metadata()).width < size) continue;
    const img = await raw(src, size, normal);
    console.log = () => {};
    const out = await encodeToKTX2(img.data, {
      isUASTC: true, uastcLDRQualityLevel: 2, enableRDO: true, rdoQualityLevel: normal ? 0.6 : 1, needSupercompression: true,
      generateMipmap: true, isNormalMap: false, isPerceptual: !normal, isSetKTX2SRGBTransferFunc: !normal, enableDebug: false, imageDecoder: async () => img,
    }).finally(() => { console.log = log; });
    writeFileSync(resolve(to, `${name}_${side}${tail}.ktx2`), out);
    bytes[side + tail] = out.length;
    total += out.length;
  }
  meta.channels = { a: 'colour (sRGB) + wear (0.5 none, up worn edge, down dirt)', b: 'normal x y (V up), roughness, ambient shade' };
  writeFileSync(resolve(to, name + '.json'), JSON.stringify(meta, null, 1) + '\n');
  log(name.padEnd(9), Object.entries(bytes).map(([k, v]) => `${k} ${(v / 1e6).toFixed(2)} MB`).join('  '));
}
log(`${(total / 1e6).toFixed(1)} MB in all`, statSync(to).isDirectory() ? to : '');
