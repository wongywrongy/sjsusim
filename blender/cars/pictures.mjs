#!/usr/bin/env node
// The cars' pictures for the game, KTX2: nine shared layers of color and relief (joined into two array textures when
// loaded, src/cars/pictures.ts) and one sheet per car with the normals of its designed surface, two half floats a texel.
//
//   node tools/lock-run.mjs heavy:1 -- node blender/cars/pictures.mjs [shape]        shape: only those sheets
import { spawn } from 'node:child_process';
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createDefaultContainer, write } from 'ktx-parse';
import sharp from 'sharp';
import { encodePicture } from '../../tools/assets/optimize.mjs';

const root = join(dirname(fileURLToPath(import.meta.url)), '../..');
const from = join(root, '.tmp/cars/sheet'), to = join(root, 'public/textures/cars');
/** The order of LAYERS in kit.py. */
const LAYERS = ['plain', 'sidewall', 'tread', 'mesh', 'facets', 'cloth', 'grain', 'rotor', 'signs', 'engine'];
mkdirSync(to, { recursive: true });
const save = (name, bytes) => { writeFileSync(join(to, `${name}.ktx2`), bytes); console.log(`${name}.ktx2 ${(bytes.length / 1024).toFixed(0)} KB`); };
const jobs = ['color', 'relief'].flatMap((kind) => LAYERS.map((name) => `${kind}_${name}`));
const mine = jobs.filter((j) => process.argv.includes(j));
if (!mine.length && process.argv[2] !== 'shape') {
  // the encoder uses one core, so six of them side by side
  await Promise.all([0, 1, 2, 3, 4, 5].map((k) => new Promise((ok, no) => {
    spawn(process.execPath, [fileURLToPath(import.meta.url), ...jobs.filter((_, i) => i % 6 === k)], { stdio: 'inherit' }).on('exit', (c) => (c ? no(new Error(`encoder ${k} stopped with ${c}`)) : ok()));
  })));
}
{
  for (const kind of ['color', 'relief']) {
    for (const [i, name] of LAYERS.entries()) {
      if (!mine.includes(`${kind}_${name}`)) continue;
      const part = await sharp(join(from, `${kind}.png`), { limitInputPixels: false }).extract({ left: 0, top: i * 1024, width: 1024, height: 1024 }).png().toBuffer();
      // every layer of an array needs the same format on the graphics card, so the fine one for all
      save(`${kind}_${name}`, await encodePicture(part, { format: 'ktx2', kind: kind === 'color' ? 'color' : 'data', max: 1024, uastc: true }));
    }
  }
}
/** R16G16_SFLOAT with all its smaller copies, as shape.py wrote them. */
function floats(bytes) {
  const width = bytes.readUInt32LE(0), height = bytes.readUInt32LE(4);
  const c = createDefaultContainer();
  Object.assign(c, { vkFormat: 83, typeSize: 2, pixelWidth: width, pixelHeight: height, faceCount: 1, levels: [] });
  Object.assign(c.dataFormatDescriptor[0], {
    colorModel: 1, colorPrimaries: 0, transferFunction: 1, texelBlockDimension: [0, 0, 0, 0], bytesPlane: [4, 0, 0, 0, 0, 0, 0, 0],
    samples: [0, 1].map((i) => ({ bitOffset: i * 16, bitLength: 15, channelType: i | 0xc0, samplePosition: [0, 0, 0, 0], sampleLower: 0xbf800000, sampleUpper: 0x3f800000 })),
  });
  for (let at = 8, w = width, h = height; at < bytes.length; w = Math.max(1, w >> 1), h = Math.max(1, h >> 1)) {
    const size = w * h * 4;
    c.levels.push({ levelData: new Uint8Array(bytes.subarray(at, at + size)), uncompressedByteLength: size });
    at += size;
  }
  c.levelCount = c.levels.length;               // 0 would mean: no smaller copies in here
  return Buffer.from(write(c));
}
if (!mine.length) for (const f of readdirSync(from).filter((n) => n.endsWith('_shape.bin'))) save(f.replace('.bin', ''), floats(readFileSync(join(from, f))));
