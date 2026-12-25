/**
 * Last step of the tree build (build.py calls it): raw models and pictures in, small game files out.
 *
 *   node blender/nature/trees/pack.mjs .tmp/trees/build
 *
 * public/models/nature/trees/   <tree>.glb (near, up to 15,000 triangles), <tree>_lod1.glb (middle, up to 3,000), trees.json
 * public/textures/nature/trees/ leaf, bark and distant-tree pictures as KTX2, which stay compressed on the graphics card
 *
 * Same input, same bytes. Encoded textures are remembered in .tmp/trees/pack-cache/ by content, so a second run is quick.
 */
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression, KHRMeshQuantization } from '@gltf-transform/extensions';
import { encodeToKTX2 } from 'ktx2-encoder';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import sharp from 'sharp';

const raw = resolve(process.argv[2] ?? '.tmp/trees/build');
const models = resolve('public/models/nature/trees');
const textures = resolve('public/textures/nature/trees');
const cache = resolve('.tmp/trees/pack-cache');
for (const d of [models, textures, cache]) mkdirSync(d, { recursive: true });

/** Order of the layers in the game's texture arrays. Same lists as sprites.py, bark.py and species.py. */
const LEAVES = ['plane', 'elm', 'mulberry', 'oak', 'magnolia', 'crape', 'pistache', 'redwood', 'cedar', 'cypress', 'fan', 'feather'];
const BARKS = ['sycamore', 'fissured', 'zelkova', 'oak', 'smooth', 'redwood', 'cypress', 'pine', 'palm', 'date'];
const KINDS = ['plane', 'elm', 'mulberry', 'oak', 'magnolia', 'crape', 'pistache', 'redwood', 'cedar', 'cypress', 'fan_palm', 'date_palm', 'clump_palm'];

const PAGE = 1024;
const mb = (n) => (n / 1e6).toFixed(2).padStart(6);

// ---------- pictures ----------

/** ETC1S: tiny files, good for color. UASTC: four independent channels, for normals and light. */
const COLOR = { isUASTC: false, qualityLevel: 200, compressionLevel: 3, isPerceptual: true, isSetKTX2SRGBTransferFunc: true };
const DATA = { isUASTC: true, uastcLDRQualityLevel: 2, enableRDO: true, rdoQualityLevel: 5, needSupercompression: true, isPerceptual: false, isSetKTX2SRGBTransferFunc: false };

async function pixels(file) {
  const { data, info } = await sharp(file).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  return { data: new Uint8Array(data.buffer, data.byteOffset, data.byteLength), width: info.width, height: info.height };
}

/** Half the size. Color is averaged in linear light; that of leaves is weighted by coverage, so they keep their color. */
function half(im, color, cover = color) {
  const w = im.width >> 1;
  const h = im.height >> 1;
  const out = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const o = (y * w + x) * 4;
      const s = [0, 0, 0];
      let a = 0;
      for (const [dx, dy] of [[0, 0], [1, 0], [0, 1], [1, 1]]) {
        const i = ((y * 2 + dy) * im.width + x * 2 + dx) * 4;
        const k = cover ? im.data[i + 3] + 1 : 1;
        for (let c = 0; c < 3; c++) s[c] += (color ? (im.data[i + c] / 255) ** 2.2 : im.data[i + c]) * k;
        a += im.data[i + 3];
      }
      const n = cover ? a + 4 : 4;
      for (let c = 0; c < 3; c++) out[o + c] = Math.round(color ? 255 * (s[c] / n) ** (1 / 2.2) : s[c] / n);
      out[o + 3] = Math.round(a / 4);
    }
  }
  return { data: out, width: w, height: h };
}

/** The encoder reports every slice of every picture. */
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

const total = { files: 0, bytes: 0 };
function write(path, bytes) {
  writeFileSync(path, bytes);
  total.files++;
  total.bytes += bytes.byteLength;
  return bytes.byteLength;
}

const kept = new Set();
async function texture(name, im, options) {
  const key = createHash('sha256').update(JSON.stringify([options, im.width, im.height])).update(im.data).digest('hex').slice(0, 32);
  const hit = join(cache, `${key}.ktx2`);
  if (!existsSync(hit)) {
    const bytes = await quiet(() => encodeToKTX2(im.data, { ...options, generateMipmap: true, imageDecoder: async () => im }));
    writeFileSync(hit, bytes);
  }
  kept.add(`${name}.ktx2`);
  return write(join(textures, `${name}.ktx2`), readFileSync(hit));
}

// ---------- models ----------

await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });

/** How far leaves reach past the point they hang on: [sideways, upwards] in meters. The game stretches those points only. */
function reach(doc, v) {
  const prim = doc.getRoot().listMeshes().find((m) => m.getName() === 'near').listPrimitives()[0];
  const pivot = prim.getAttribute('_PIVOT');
  const data = prim.getAttribute('_DATA');
  const side = [];
  const up = [];
  const p = [];
  const d = [];
  for (let i = 0; i < pivot.getCount(); i++) {
    if (data.getElement(i, d)[0] < 0.5) continue;
    pivot.getElement(i, p);
    side.push(Math.hypot(p[0], p[2]) * 32);
    up.push(p[1] * 32);
  }
  const at = (list, share) => list.sort((a, b) => a - b)[Math.floor((list.length - 1) * share)];
  return [Math.max(0, v.radius - at(side, 0.97)), Math.max(0, v.height - at(up, 0.997))].map((n) => Math.round(n * 1000) / 1000);
}

/** The leaves that hang lowest away from the trunk: height of the wood that carries them, and how far they reach below it (negative). */
function lowest(doc) {
  const prim = doc.getRoot().listMeshes().find((m) => m.getName() === 'near').listPrimitives()[0];
  const [pos, pivot, data] = ['POSITION', '_PIVOT', '_DATA'].map((n) => prim.getAttribute(n));
  const list = [];
  const [a, b, c] = [[], [], []];
  for (let i = 0; i < pos.getCount(); i++) {
    if (data.getElement(i, c)[0] < 0.5) continue;
    pos.getElement(i, a);
    pivot.getElement(i, b);
    if (Math.hypot(a[0], a[2]) * 32 > 0.6) list.push([a[1] * 32, b[1] * 32]);
  }
  list.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
  const [y, wood] = list[Math.floor(list.length * 0.002)];
  return [wood, y - wood].map((n) => Math.round(n * 1000) / 1000);
}

async function model(v, keep, file) {
  const doc = await io.read(join(raw, `${v.name}.glb`));
  v.reach ??= reach(doc, v);
  v.low ??= lowest(doc);
  doc.setLogger({ debug() {}, info() {}, warn: console.warn, error: console.error });
  const root = doc.getRoot();
  for (const n of root.listNodes()) if (n.getName() !== keep) n.dispose();
  for (const m of root.listMeshes()) {
    if (m.getName() === keep) continue;
    for (const p of m.listPrimitives()) {
      for (const a of [p.getIndices(), ...p.listAttributes()]) a.dispose();
      p.dispose();
    }
    m.dispose();
  }
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
  const bytes = await io.writeBinary(doc);
  keptModels.add(file);
  return write(join(models, file), bytes);
}
const keptModels = new Set(['trees.json']);

const variants = [];
for (const kind of KINDS) {
  for (let i = 0; existsSync(join(raw, `${kind}_${i}.json`)); i++) variants.push({ name: `${kind}_${i}`, ...JSON.parse(readFileSync(join(raw, `${kind}_${i}.json`), 'utf8')) });
}
if (variants.length === 0) throw new Error(`no trees in ${raw}: run build.py first`);
let near = 0;
let mid = 0;
for (const v of variants) {
  near += await model(v, 'near', `${v.name}.glb`);
  mid += await model(v, 'mid', `${v.name}_lod1.glb`);
}
console.log(`[pack] ${variants.length} trees        near ${mb(near)} MB, middle ${mb(mid)} MB`);

// ---------- leaves and bark ----------

// Full size for high, half for medium, and a small set for phones (low).
const size = { leaf: 0, leaf512: 0, leafData: 0, bark: 0, bark512: 0, barkData: 0, far: 0, farVis: 0, small: 0 };
const gain = [];
for (const s of LEAVES) {
  const full = await pixels(join(raw, `leaf_${s}.png`));
  size.leaf += await texture(`leaf_${s}`, full, COLOR);
  const small = half(full, true);
  size.leaf512 += await texture(`leaf_${s}_512`, small, COLOR);
  const data = await pixels(join(raw, `leaf_${s}_data.png`));
  size.leafData += await texture(`leaf_${s}_data`, data, DATA);
  size.small += await texture(`leaf_${s}_256`, half(small, true), COLOR) + await texture(`leaf_${s}_data_256`, half(data, false), DATA);
  gain.push(JSON.parse(readFileSync(join(raw, `leaf_${s}.json`), 'utf8')).mipGain);
}
for (const b of BARKS) {
  const full = await pixels(join(raw, `bark_${b}.png`));
  size.bark += await texture(`bark_${b}`, full, COLOR);
  const small = half(full, true, false);
  size.bark512 += await texture(`bark_${b}_512`, small, COLOR);
  const data = half(await pixels(join(raw, `bark_${b}_data.png`)), false);
  size.barkData += await texture(`bark_${b}_data`, data, DATA);
  size.small += await texture(`bark_${b}_256`, half(small, true, false), COLOR) + await texture(`bark_${b}_data_256`, half(data, false), DATA);
}
console.log(`[pack] leaves          1024 px ${mb(size.leaf)} MB, 512 px ${mb(size.leaf512)} MB, light data ${mb(size.leafData)} MB`);
console.log(`[pack] bark            1024 px ${mb(size.bark)} MB, 512 px ${mb(size.bark512)} MB, light data ${mb(size.barkData)} MB`);

// ---------- distant trees: several to a page ----------
// Level pictures are 1024 x 256 (4 to a page), raised ones 512 x 128 (16 to a page). Light data has a quarter of that.

const levelPages = Math.ceil(variants.length / 4);
const pages = levelPages + Math.ceil(variants.length / 16);
const sheet = (px) => ({ data: new Uint8Array(px * px * 4), width: px, height: px });
const color = Array.from({ length: pages }, () => sheet(PAGE));
const vis = Array.from({ length: pages }, () => sheet(PAGE / 4));
function paste(to, from, x, y) {
  for (let r = 0; r < from.height; r++) to.data.set(from.data.subarray(r * from.width * 4, (r + 1) * from.width * 4), ((y + r) * to.width + x) * 4);
}
for (const [i, v] of variants.entries()) {
  const at = {
    level: [i >> 2, 0, (i & 3) * 256],
    raised: [levelPages + (i >> 4), (i & 1) * 512, ((i >> 1) & 7) * 128],
  };
  v.at = { level: at.level, raised: at.raised };
  for (const part of ['level', 'raised']) {
    const [p, x, y] = at[part];
    paste(color[p], await pixels(join(raw, `far_${v.name}_${part}.png`)), x, y);
    paste(vis[p], await pixels(join(raw, `far_${v.name}_${part}_vis.png`)), x / 4, y / 4);
  }
}
for (let p = 0; p < pages; p++) {
  size.far += await texture(`far_${p}`, color[p], COLOR);
  size.small += await texture(`far_${p}_512`, half(color[p], true), COLOR);
  size.farVis += await texture(`far_${p}_vis`, vis[p], DATA);
}
console.log(`[pack] distant trees   ${pages} pages ${mb(size.far)} MB, light data ${mb(size.farVis)} MB`);
console.log(`[pack] small set       ${mb(size.small)} MB`);

// ---------- list ----------

const list = {
  about: 'Written by blender/nature/trees/build.py. Do not edit.',
  leaf: { sheets: LEAVES, gain },
  bark: { sheets: BARKS },
  far: { pages, levelPages, width: 256 },
  variants: variants.map((v) => ({
    name: v.name, kind: v.kind, leaf: LEAVES.indexOf(v.sheet), bark: BARKS.indexOf(v.bark),
    height: v.height, radius: v.radius, base: v.base, dbh: v.dbh, reach: v.reach, low: v.low, triangles: v.triangles, far: v.far, at: v.at,
  })),
};
write(join(models, 'trees.json'), Buffer.from(`${JSON.stringify(list)}\n`));

// files of an earlier build that nothing uses any more
for (const [dir, keep] of [[models, keptModels], [textures, kept]]) for (const f of readdirSync(dir)) if (!keep.has(f) && statSync(join(dir, f)).isFile()) rmSync(join(dir, f));
console.log(`[pack] ${total.files} files, ${mb(total.bytes)} MB`);
