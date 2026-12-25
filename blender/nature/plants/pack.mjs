/**
 * Last step of the plant build (build.py calls it): raw meshes and pictures in, small game files out.
 *
 *   node blender/nature/plants/pack.mjs .tmp/plants/build
 */
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression, KHRMeshQuantization } from '@gltf-transform/extensions';
import { encodeToKTX2 } from 'ktx2-encoder';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import sharp from 'sharp';

const raw = resolve(process.argv[2] ?? '.tmp/plants/build');
const models = resolve('public/models/nature/plants');
const textures = resolve('public/textures/nature/plants');
const cache = resolve('.tmp/plants/pack-cache');
for (const d of [models, textures, cache]) mkdirSync(d, { recursive: true });
const COLOR = { isUASTC: false, qualityLevel: 200, compressionLevel: 3, isPerceptual: true, isSetKTX2SRGBTransferFunc: true };
const DATA = { isUASTC: true, uastcLDRQualityLevel: 2, enableRDO: true, rdoQualityLevel: 5, needSupercompression: true, isPerceptual: false, isSetKTX2SRGBTransferFunc: false };
let bytes = 0;

async function quiet(run) {
  const { log } = console;
  const { write } = process.stdout;
  console.log = () => {};
  process.stdout.write = () => true;
  try {
    return await run();
  } finally {
    console.log = log;
    process.stdout.write = write;
  }
}

async function texture(name, image, options) {
  const { data, info } = await image.ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const im = { data: new Uint8Array(data.buffer, data.byteOffset, data.byteLength), width: info.width, height: info.height };
  const key = createHash('sha256').update(JSON.stringify([options, im.width, im.height])).update(im.data).digest('hex').slice(0, 32);
  const hit = join(cache, `${key}.ktx2`);
  if (!existsSync(hit)) writeFileSync(hit, await quiet(() => encodeToKTX2(im.data, { ...options, generateMipmap: true, imageDecoder: async () => im })));
  const out = readFileSync(hit);
  writeFileSync(join(textures, `${name}.ktx2`), out);
  bytes += out.byteLength;
  console.log(`[pack] ${name.padEnd(12)} ${im.width} px ${(out.byteLength / 1e3).toFixed(0).padStart(5)} KB`);
}

await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(join(raw, 'plants.glb'));
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
const glb = await io.writeBinary(doc);
writeFileSync(join(models, 'plants.glb'), glb);
bytes += glb.byteLength;
console.log(`[pack] plants.glb ${(glb.byteLength / 1e3).toFixed(0)} KB`);
const meta = JSON.parse(readFileSync(join(raw, 'plants.json'), 'utf8'));
writeFileSync(join(models, 'plants.json'), `${JSON.stringify({ about: 'Written by blender/nature/plants/build.py. Do not edit.', ...meta })}\n`);

for (const s of ['twigs', 'parts', 'mat']) {
  await texture(s, sharp(join(raw, `${s}.png`)), COLOR);
  await texture(`${s}_data`, sharp(join(raw, `${s}_data.png`)), DATA);
}
// The bark mulch of the beds and the concrete of the seat walls: the ground's own pictures (Poly Haven wood_chips and
// brushed_concrete_03, CC0), their unevenness in alpha.
for (const [name, file] of [['mulch', 'mulch_albedo_512'], ['wall', 'concrete_albedo_1k']]) {
  const { data: px, info } = await sharp(resolve(`public/textures/nature/ground/${file}.webp`)).removeAlpha().raw().toBuffer({ resolveWithObject: true });
  const rgba = Buffer.alloc(info.width * info.height * 4);
  for (let i = 0; i < info.width * info.height; i++) {
    for (let c = 0; c < 3; c++) rgba[i * 4 + c] = px[i * 3 + c];
    rgba[i * 4 + 3] = Math.round(0.3 * px[i * 3] + 0.59 * px[i * 3 + 1] + 0.11 * px[i * 3 + 2]);
  }
  await texture(name, sharp(rgba, { raw: { width: info.width, height: info.height, channels: 4 } }), COLOR);
}
console.log(`[pack] ${(bytes / 1e6).toFixed(2)} MB in all`);
