// Packs the pictures of the corner's surfaces: one KTX2 file per layer, 1024 px, all in one format so that the game can join them.
//   node blender/interiors/student_union/corner/pictures.mjs [layer...]
import { mkdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { encodeToKTX2 } from 'ktx2-encoder';
import sharp from 'sharp';
import { encodePicture } from '../../../../tools/assets/optimize.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../..');
const kit = JSON.parse(readFileSync(path.join(root, 'public/data/interiors/student_union_corner_kit.json'), 'utf8'));
const only = process.argv.slice(2);
const out = path.join(root, 'public', kit.pictures);
mkdirSync(out, { recursive: true });
let sum = 0;

/** Small lettering: the same format as the rest (the game joins them), with the largest codebook it has. */
async function lettering(png) {
  const { data, info } = await sharp(png).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const { log } = console;
  console.log = () => {};
  return encodeToKTX2(new Uint8Array(data), {
    isUASTC: false, qualityLevel: 255, compressionLevel: 4, generateMipmap: true, isPerceptual: true, isSetKTX2SRGBTransferFunc: true,
    imageDecoder: async (b) => ({ width: info.width, height: info.height, data: new Uint8Array(b) }),
  }).finally(() => (console.log = log));
}
for (const layer of kit.surfaces.layers) {
  const to = path.join(out, `${layer}.ktx2`);
  if (only.length && !only.includes(layer)) continue;
  const shared = path.join(root, 'public/models/interiors/kit', `${layer}.webp`);
  const own = path.join(root, '.tmp/interiors/build/pictures', `${layer}.png`);
  const bytes = /^(menu|notes)/.test(layer) ? await lettering(readFileSync(own)) : await encodePicture(readFileSync(existsSync(shared) ? shared : own), { format: 'ktx2', kind: 'color', max: 1024 });
  const buf = Buffer.from(bytes.data ?? bytes);
  writeFileSync(to, buf);
  sum += buf.length;
  console.log(layer, (buf.length / 1024).toFixed(0), 'KB');
}
console.log('sum', (sum / 1e6).toFixed(2), 'MB');
