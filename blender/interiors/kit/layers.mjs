// Packs the pictures every interior shares for the graphics card: <layer>.webp to <layer>.ktx2 beside it, 1024 px. The game
// takes the KTX2 files when all of them are there (src/interiors/runtime/kit.ts): 22 MB on the card instead of 90.
//   node blender/interiors/kit/layers.mjs [layer...]          after textures.py or signs.py
import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { encodeToKTX2 } from 'ktx2-encoder';
import sharp from 'sharp';
import { encodePicture } from '../../../tools/assets/optimize.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const folder = path.join(root, 'public/models/interiors/kit');
const { layers } = JSON.parse(readFileSync(path.join(root, 'public/data/interiors/kit.json'), 'utf8')).surfaces;
const only = process.argv.slice(2);

/** Signs are read: the same format, with the largest codebook it has. */
async function lettering(picture) {
  const { data, info } = await sharp(picture).resize(1024, 1024).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const { log } = console;
  console.log = () => {};
  return encodeToKTX2(new Uint8Array(data), {
    isUASTC: false, qualityLevel: 255, compressionLevel: 4, generateMipmap: true, isPerceptual: true, isSetKTX2SRGBTransferFunc: true,
    imageDecoder: async (b) => ({ width: info.width, height: info.height, data: new Uint8Array(b) }),
  }).finally(() => (console.log = log));
}

let sum = 0;
for (const layer of layers) {
  if (only.length && !only.includes(layer)) continue;
  const from = readFileSync(path.join(folder, `${layer}.webp`));
  const made = layer === 'signs' ? await lettering(from) : await encodePicture(from, { format: 'ktx2', kind: 'color', max: 1024 });
  const buf = Buffer.from(made.data ?? made);
  writeFileSync(path.join(folder, `${layer}.ktx2`), buf);
  sum += buf.length;
  console.log(layer, (buf.length / 1024).toFixed(0), 'KB');
}
console.log('sum', (sum / 1e6).toFixed(2), 'MB');
