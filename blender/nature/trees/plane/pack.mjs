/**
 * Last step for trees of the new kind (the London plane so far): raw models and pictures in, small game files out.
 *
 *   node blender/nature/trees/plane/pack.mjs
 *
 * Reads .tmp/trees/plane/ (from build.py beside this file) and the list of all other trees, public/models/nature/trees/trees.json.
 * Writes public/models/nature/trees/new/ and public/textures/nature/trees/new/. new/trees.json is the whole list with
 * the old planes replaced; the game reads it with ?trees=new. The files of the other trees are not touched.
 */
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression, KHRMeshQuantization } from '@gltf-transform/extensions';
import { encodeToKTX2 } from 'ktx2-encoder';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import sharp from 'sharp';

const raw = resolve('.tmp/trees/plane');
const models = resolve('public/models/nature/trees/new');
const textures = resolve('public/textures/nature/trees/new');
const cache = resolve('.tmp/trees/pack-cache');
for (const d of [models, textures, cache]) mkdirSync(d, { recursive: true });
const kept = new Set(['trees.json']);

const COLOR = { isUASTC: false, qualityLevel: 255, compressionLevel: 2, isPerceptual: true, isSetKTX2SRGBTransferFunc: true };
const DATA = { isUASTC: true, uastcLDRQualityLevel: 1, needSupercompression: true, isPerceptual: false, isSetKTX2SRGBTransferFunc: false };

async function pixels(file) {
  const { data, info } = await sharp(join(raw, file)).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  return { data: new Uint8Array(data.buffer, data.byteOffset, data.byteLength), width: info.width, height: info.height };
}
/** Half the size. Color is averaged in linear light, weighted by coverage. */
function half(im, color) {
  const w = im.width >> 1;
  const h = im.height >> 1;
  const out = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const o = (y * w + x) * 4;
      const s = [0, 0, 0];
      let a = 0;
      let n = 0;
      for (let q = 0; q < 4; q++) {
        const i = ((y * 2 + (q >> 1)) * im.width + x * 2 + (q & 1)) * 4;
        const k = color ? im.data[i + 3] + 1 : 1;
        for (let c = 0; c < 3; c++) s[c] += (color ? (im.data[i + c] / 255) ** 2.2 : im.data[i + c]) * k;
        a += im.data[i + 3];
        n += k;
      }
      for (let c = 0; c < 3; c++) out[o + c] = Math.round(color ? 255 * (s[c] / n) ** (1 / 2.2) : s[c] / n);
      out[o + 3] = Math.round(a / 4);
    }
  }
  return { data: out, width: w, height: h };
}
const sizes = {};
async function texture(name, im, options) {
  const key = createHash('sha256').update(JSON.stringify([options, im.width, im.height])).update(im.data).digest('hex').slice(0, 32);
  const hit = join(cache, `${key}.ktx2`);
  if (!existsSync(hit)) {
    const { log } = console;
    console.log = () => {};
    try {
      writeFileSync(hit, await encodeToKTX2(im.data, { ...options, generateMipmap: true, imageDecoder: async () => im }));
    } finally {
      console.log = log;
    }
  }
  const bytes = readFileSync(hit);
  kept.add(`${name}.ktx2`);
  writeFileSync(join(textures, `${name}.ktx2`), bytes);
  sizes[name] = bytes.byteLength;
}
/** names[i]: ending of the copy that is i times halved, null = not needed. */
async function family(name, im, color, options, names) {
  for (const [i, end] of names.entries()) {
    if (i > 0) im = half(im, color);
    if (end !== null) await texture(`${name}${end}`, im, options);
  }
}
/**
 * Leaves must not thin out with distance: smaller copies of a leaf picture have fewer pixels above one half. For each
 * copy, the limit above which as much is covered as in the full picture. The game cuts there, by the size it reads.
 */
function limits(im) {
  const share = (p, t) => {
    let n = 0;
    for (let i = 3; i < p.data.length; i += 4) if (p.data[i] > t * 255) n++;
    return n / (p.width * p.height);
  };
  const full = share(im, 0.5);
  const out = [0.5];
  for (let k = 1; k < 8; k++) {
    im = half(im, true);
    let lo = 0;
    let hi = 1;
    for (let q = 0; q < 12; q++) {
      const t = (lo + hi) / 2;
      if (share(im, t) > full) lo = t;
      else hi = t;
    }
    out.push((lo + hi) / 2);
  }
  // a straight line through the sizes that matter
  let up = 0;
  let down = 0;
  for (let k = 1; k <= 5; k++) {
    up += k * (0.5 - out[k]);
    down += k * k;
  }
  const slope = Math.max(0, up / down);
  console.log(`[pack] limits per copy ${out.map((v) => v.toFixed(2)).join(' ')}  slope ${slope.toFixed(3)}, coverage ${(full * 100).toFixed(1)} %`);
  return Math.round(slope * 1000) / 1000;
}

// ---------- pictures ----------
const slope = {};
for (const s of ['planetwig', 'planebough']) {
  const im = await pixels(`leaf_${s}.png`);
  slope[s] = limits(im);
  await family(`leaf_${s}`, im, true, COLOR, ['', '_1024', null, '_256']);
  await family(`leaf_${s}_data`, await pixels(`leaf_${s}_data.png`), false, DATA, ['', '_512', '_256']);
}
await family('bark_planebark', await pixels('bark_planebark.png'), true, COLOR, ['', '_1024', null, '_256']);
await family('bark_planebark_data', await pixels('bark_planebark_data.png'), false, DATA, ['', '_512', '_256']);

// ---------- models ----------
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
/** As in ../pack.mjs: how far leaves reach past the point they hang on, and the lowest leaves away from the trunk. */
function reachAndLow(doc, v) {
  const prim = doc.getRoot().listMeshes().find((m) => m.getName() === 'near').listPrimitives()[0];
  const [pos, pivot, data] = ['POSITION', '_PIVOT', '_DATA'].map((n) => prim.getAttribute(n));
  const side = [];
  const up = [];
  const low = [];
  const [a, b, c] = [[], [], []];
  for (let i = 0; i < pos.getCount(); i++) {
    if (data.getElement(i, c)[0] < 0.5) continue;
    pos.getElement(i, a);
    pivot.getElement(i, b);
    side.push(Math.hypot(b[0], b[2]) * 32);
    up.push(b[1] * 32);
    if (Math.hypot(a[0], a[2]) * 32 > 0.6) low.push([a[1] * 32, b[1] * 32]);
  }
  const at = (list, share) => list.sort((x, y) => x - y)[Math.floor((list.length - 1) * share)];
  low.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
  const [y, wood] = low[Math.floor(low.length * 0.002)];
  const r = (n) => Math.round(n * 1000) / 1000;
  return { reach: [r(Math.max(0, v.radius - at(side, 0.97))), r(Math.max(0, v.height - at(up, 0.997)))], low: [r(wood), r(y - wood)] };
}
async function model(v, keep, file) {
  const doc = await io.read(join(raw, `${v.name}.glb`));
  if (!v.reach) Object.assign(v, reachAndLow(doc, v));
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
  kept.add(file);
  writeFileSync(join(models, file), bytes);
  sizes[file] = bytes.byteLength;
}
const planes = [];
for (let i = 0; existsSync(join(raw, `plane_${i}.json`)); i++) planes.push(JSON.parse(readFileSync(join(raw, `plane_${i}.json`), 'utf8')));
const shade = { data: new Uint8Array(2048 * 2048 * 4), width: 2048, height: 2048 };
for (const [i, v] of planes.entries()) {
  for (const [level, end] of [['hi', ''], ['near', '_near'], ['mid', '_lod1']]) await model(v, level, `${v.name}${end}.glb`);
  await family(`far_${v.name}`, await pixels(`far_${v.name}.png`), true, COLOR, ['', '_1024']);
  await family(`far_${v.name}_data`, await pixels(`far_${v.name}_data.png`), false, DATA, ['', '_512']);
  const s = await pixels(`shade_${v.name}.png`);
  for (let y = 0; y < 256; y++) for (let x = 0; x < 2048; x++) shade.data[((i * 256 + y) * 2048 + x) * 4] = s.data[(y * 2048 + x) * 4];
}
for (let i = 3; i < shade.data.length; i += 4) shade.data[i] = 254;
await family('shade_plane', shade, false, DATA, ['', '_1024']);

// ---------- list ----------
const list = JSON.parse(readFileSync(resolve('public/models/nature/trees/trees.json'), 'utf8'));
list.about = 'Written by blender/nature/trees/plane/pack.mjs. Do not edit.';
const old = { leaf: list.leaf.sheets.indexOf('plane'), bark: list.bark.sheets.indexOf('sycamore') };
if (list.variants.some((v) => v.kind !== 'plane' && (v.leaf === old.leaf || v.bark === old.bark || v.bark2 === old.bark))) throw new Error('another tree uses the old plane leaves or bark');
list.leaf.sheets[old.leaf] = 'new/planetwig';
list.leaf.sheets.push('new/planebough');
list.bark.sheets[old.bark] = 'new/planebark';
list.far.extra = ['new/shade_plane'];
list.views = { files: planes.map((v) => `new/far_${v.name}`), level: 12, raised: 4 };
list.variants = [
  ...planes.map((v, i) => ({
    name: `new/${v.name}`, kind: v.kind, leaf: old.leaf, leaf2: list.leaf.sheets.length - 1, bark: old.bark, bark2: old.bark,
    height: v.height, radius: v.radius, base: v.base, dbh: v.dbh, reach: v.reach, low: v.low, triangles: v.triangles, limits: [slope.planetwig, slope.planebough],
    far: v.new.shade, at: { level: [0, 0, 0], raised: [0, 0, 0] }, shadeRow: i, view: { layer: i, half: v.new.half, windows: v.new.rows, mid: v.new.mid },
  })),
  ...list.variants.filter((v) => v.kind !== 'plane'),
];
writeFileSync(join(models, 'trees.json'), `${JSON.stringify(list)}\n`);
for (const dir of [models, textures]) for (const f of readdirSync(dir)) if (!kept.has(f)) rmSync(join(dir, f));
const sum = (test) => (Object.entries(sizes).reduce((n, [k, b]) => n + (test(k) ? b : 0), 0) / 1e6).toFixed(2);
console.log(`[pack] ${planes.length} planes. MB: near ${sum((k) => k.endsWith('_near.glb'))}, middle ${sum((k) => k.endsWith('_lod1.glb'))}, pictures at medium ${sum((k) => /(leaf|bark|far)_[a-z0-9_]+_1024|_data_512|^shade_plane\.ktx2$/.test(k))}, all ${sum(() => true)}`);
