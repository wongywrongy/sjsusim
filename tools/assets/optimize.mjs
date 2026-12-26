#!/usr/bin/env node
// Make a GLB or a picture small, without changing what is in it.
//
//   node tools/assets/optimize.mjs model.glb                       say what it would save; writes nothing
//   node tools/assets/optimize.mjs model.glb small.glb             write the result there
//   node tools/assets/optimize.mjs model.glb --write               replace the file
//   node tools/assets/optimize.mjs color.png color.webp            a picture (.webp or .ktx2; add --data for normals,
//                                                                  roughness and masks, whose numbers are not colours)
//   --format ktx2|webp|keep   pictures inside a GLB. Default ktx2: a quarter of the GPU memory of anything else, and no
//                             decoding on the main thread. webp downloads faster: often half the size of ktx2.
//   --texture 1024            longest side of a picture. Default 2048. Smaller ones stay as they are.
//   --quality 1..100          WebP colour pictures. Default 82.
//   --uastc                   KTX2 at high quality for colours too: about 5 times the download. Normal maps always get it.
//   --pivots "door_|lid_"     nodes that something turns or moves later, by how their name starts. Default door_.
//
// Kept: every node name, empty nodes, custom properties, second UV sets, triangles, the split into meshes. Removed: what
// nothing uses (cameras, lights, spare materials and pictures), doubles. Geometry is quantized (0.1 mm per 7 m of model)
// and packed with meshopt. Same input, same bytes. The result is compared with the original before anything is written.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Logger, NodeIO, PropertyType } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression, EXTTextureWebP, KHRTextureBasisu } from '@gltf-transform/extensions';
import { dedup, getBounds, getTextureColorSpace, listTextureSlots, prune, quantize, reorder, weld } from '@gltf-transform/functions';
import { encodeToKTX2 } from 'ktx2-encoder';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import sharp from 'sharp';
import { parseArgs } from './lib/chrome.mjs';
import { gpuBytes, pictureSize, weighGlb } from './lib/glb.mjs';

const MB = 1e6;
const f = (v, d = 2) => v.toLocaleString('en-US', { maximumFractionDigits: d });

async function io(draco) {
  await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
  const deps = { 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder };
  if (draco) {
    // three ships the decoder as a plain script.
    const file = join(dirname(fileURLToPath(import.meta.url)), '../../node_modules/three/examples/jsm/libs/draco/gltf/draco_decoder.js');
    const module = { exports: {} };
    new Function('module', 'exports', 'require', '__dirname', '__filename', readFileSync(file, 'utf8'))(module, module.exports, createRequire(file), dirname(file), file);
    deps['draco3d.decoder'] = await module.exports();
  }
  return new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies(deps);
}

/** KTX2 wants sides that are multiples of 4; WebP doesn't care. */
function fit(width, height, max, step) {
  const k = Math.min(1, max / Math.max(width, height));
  const side = (v) => Math.max(step, Math.round((v * k) / step) * step);
  return k === 1 && width % step === 0 && height % step === 0 ? [width, height] : [side(width), side(height)];
}

/** `kind`: "color", "data" or "normal". Returns the bytes of a WebP or KTX2 file. */
/** `exact`: no trading of quality for file size (UASTC without RDO). */
export async function encodePicture(bytes, { format, kind, max = 2048, quality = 82, uastc = false, exact = false, small = false, mipmaps = true }) {
  const { width, height } = await sharp(bytes).metadata();
  const [w, h] = fit(width, height, max, format === 'ktx2' ? 4 : 1);
  let image = sharp(bytes);
  if (w !== width || h !== height) image = image.resize(w, h, { kernel: 'lanczos3', fit: 'fill' });
  if (format === 'webp') return image.webp(kind === 'color' ? { quality, effort: 6, smartSubsample: true } : { quality: 92, effort: 6, smartSubsample: true }).toBuffer();
  const { data } = await image.ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const fine = !small && (uastc || exact || kind === 'normal'); // small: a tenth of the bytes, with faint blocks
  const { log } = console;
  console.log = () => {}; // the encoder reports every block of every mipmap
  const out = await encodeToKTX2(new Uint8Array(data), {
    isUASTC: fine,
    ...(fine ? { needSupercompression: true, uastcLDRQualityLevel: 2, ...(exact ? {} : { enableRDO: true, rdoQualityLevel: kind === 'normal' ? 0.5 : 1 }) } : { qualityLevel: 200, compressionLevel: 2 }),
    generateMipmap: mipmaps,
    isNormalMap: kind === 'normal',
    isPerceptual: kind === 'color',
    isSetKTX2SRGBTransferFunc: kind === 'color',
    imageDecoder: async (b) => ({ width: w, height: h, data: new Uint8Array(b) }),
  }).finally(() => (console.log = log));
  return Buffer.from(out);
}

/** Give a node that turns later a child to carry its mesh, so quantizing doesn't move the node's own origin. */
const keepPivots = (starts) => (doc) => {
  const re = new RegExp(`^(?:${starts})`);
  for (const node of doc.getRoot().listNodes()) {
    const mesh = node.getMesh();
    if (!mesh || !re.test(node.getName())) continue;
    node.setMesh(null).addChild(doc.createNode(`${node.getName()}_mesh`).setMesh(mesh));
  }
};

const dropCamerasAndLights = (doc) => {
  for (const c of doc.getRoot().listCameras()) c.dispose();
  for (const e of doc.getRoot().listExtensionsUsed()) if (e.extensionName === 'KHR_lights_punctual') e.dispose();
};

/** Names, triangles and bounds of a document, to compare before and after. */
function fingerprint(doc) {
  const root = doc.getRoot();
  const scene = root.getDefaultScene() ?? root.listScenes()[0];
  let triangles = 0;
  scene.traverse((n) => {
    for (const p of n.getMesh()?.listPrimitives() ?? []) triangles += (p.getIndices() ?? p.getAttribute('POSITION')).getCount() / 3;
  });
  return { names: new Set(root.listNodes().map((n) => n.getName()).filter(Boolean)), triangles, ...getBounds(scene) };
}

export async function optimizeGlb(input, { format = 'ktx2', max = 2048, quality = 82, uastc = false, pivots = 'door_' } = {}) {
  const raw = readFileSync(input);
  const files = await io(raw.includes('KHR_draco_mesh_compression'));
  const doc = (await files.readBinary(new Uint8Array(raw))).setLogger(new Logger(Logger.Verbosity.ERROR));
  const before = fingerprint(doc);
  for (const e of doc.getRoot().listExtensionsUsed()) if (e.extensionName === 'KHR_draco_mesh_compression') e.dispose();

  await doc.transform(
    dropCamerasAndLights,
    dedup({ propertyTypes: [PropertyType.ACCESSOR, PropertyType.TEXTURE, PropertyType.MATERIAL], keepUniqueNames: true }),
    prune({ keepAttributes: true, keepIndices: true, keepLeaves: true, keepSolidTextures: true, keepExtras: true }),
    keepPivots(pivots),
    weld(),
  );
  for (const t of doc.getRoot().listTextures()) {
    const bytes = t.getImage();
    const size = bytes && pictureSize(Buffer.from(bytes));
    if (!size || format === 'keep') continue;
    // KTX2 can't be opened again here; it is as small as it gets. A WebP that is not too large only loses by a second round.
    if (size.format === 'ktx2' || (size.format === format && Math.max(size.width, size.height) <= max)) continue;
    const slots = listTextureSlots(t);
    const kind = slots.some((s) => /normal/i.test(s)) ? 'normal' : getTextureColorSpace(t) === 'srgb' ? 'color' : 'data';
    t.setImage(new Uint8Array(await encodePicture(bytes, { format, kind, max, quality, uastc }))).setMimeType(`image/${format}`);
    if (t.getURI()) t.setURI(t.getURI().replace(/\.\w+$/, `.${format}`));
  }
  const has = (mime) => doc.getRoot().listTextures().some((t) => t.getMimeType() === mime);
  if (has('image/webp')) doc.createExtension(EXTTextureWebP).setRequired(true);
  if (has('image/ktx2')) doc.createExtension(KHRTextureBasisu).setRequired(true);
  await doc.transform(
    quantize({ quantizePosition: 16, quantizeNormal: 8, quantizeTexcoord: 14, quantizeColor: 8 }),
    reorder({ encoder: MeshoptEncoder, target: 'size' }),
  );
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
  const out = Buffer.from(await files.writeBinary(doc));

  // ---------- is it still the same model? ----------
  const after = fingerprint(await files.readBinary(new Uint8Array(out)));
  const problems = [];
  const lost = [...before.names].filter((n) => !after.names.has(n));
  if (lost.length) problems.push(`${lost.length} node names are gone: ${lost.slice(0, 5).join(', ')}`);
  if (Math.abs(before.triangles - after.triangles) > 0.001 * before.triangles) problems.push(`${f(before.triangles, 0)} triangles became ${f(after.triangles, 0)}`);
  const size = Math.max(...before.max.map((v, i) => v - before.min[i]), 0.01);
  const moved = Math.max(...[0, 1, 2].flatMap((i) => [Math.abs(before.min[i] - after.min[i]), Math.abs(before.max[i] - after.max[i])]));
  if (moved > size / 20_000 + 1e-5) problems.push(`its bounds moved by ${f(moved * 1000)} mm`);
  if (problems.length) throw new Error(`the result is not the same model: ${problems.join('; ')}`);
  return out;
}

const describe = (file, bytes) => {
  const w = weighGlb(file, bytes);
  const t = w.textures.reduce((n, x) => n + gpuBytes(x), 0);
  return `${f(w.bytes / MB)} MB, ${f(w.triangles, 0)} triangles, ${w.draws} draws, textures ${f(t / MB, 1)} MB on the GPU`;
};

async function main() {
  const o = parseArgs(process.argv.slice(2), ['write', 'uastc', 'data']);
  const [input, output] = o._;
  const known = ['_', 'write', 'uastc', 'data', 'format', 'texture', 'quality', 'pivots'];
  const wrong = Object.keys(o).find((k) => !known.includes(k)) ?? (['ktx2', 'webp', 'keep', undefined].includes(o.format) ? undefined : `format ${o.format}`);
  if (!input || wrong) {
    if (wrong) console.error(`[optimize] unknown: ${wrong}`);
    console.error('usage: node tools/assets/optimize.mjs <in.glb|picture> [out] [--write] [--format ktx2|webp|keep] [--texture 1024] [--quality 82] [--uastc] [--pivots "door_"] [--data]');
    process.exit(2);
  }
  const options = { format: o.format, max: o.texture && Number(o.texture), quality: o.quality && Number(o.quality), uastc: o.uastc, pivots: o.pivots };
  for (const k of Object.keys(options)) if (options[k] === undefined) delete options[k];
  const before = readFileSync(input);
  let out;
  if (/\.glb$/i.test(input)) {
    out = await optimizeGlb(input, options);
    console.log(`before  ${describe(input)}\nafter   ${describe(output ?? input, out)}`);
  } else {
    const format = extname(output ?? '').slice(1).toLowerCase();
    if (format !== 'webp' && format !== 'ktx2') throw new Error('a picture needs an output file ending in .webp or .ktx2');
    out = await encodePicture(before, { ...options, format, kind: o.data ? (/(_nrm?|normal)/i.test(input) ? 'normal' : 'data') : 'color' });
    const s = pictureSize(out);
    console.log(`before  ${f(before.length / MB, 3)} MB\nafter   ${f(out.length / MB, 3)} MB, ${s.width} x ${s.height}, ${f(gpuBytes(s) / MB, 1)} MB on the GPU`);
  }
  const target = output ?? (o.write ? input : null);
  if (!target) return console.log('Nothing written: name an output file, or add --write to replace this one.');
  if (target === input && out.length >= before.length && !o.format && !o.texture) return console.log('Not smaller, so the file stays as it is.');
  mkdirSync(dirname(resolve(target)), { recursive: true });
  writeFileSync(target, out);
  console.log(`wrote ${target}`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((e) => {
    console.error(`[optimize] ${e.message}`);
    process.exit(1);
  });
}
