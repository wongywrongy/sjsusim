/**
 * Last step of the tree build (build.py calls it): raw models and pictures in, small game files out.
 *
 *   node blender/nature/trees/pack.mjs .tmp/trees/build
 *   node blender/nature/trees/pack.mjs .tmp/trees/build --textures      only the pictures; models and trees.json stay as they are
 *
 * This is the first build. pack_new.mjs, which runs after it, puts the trees of the new kind in and writes trees.json, the list the game reads.
 * public/models/nature/trees/   <tree>.glb (close, up to 39,000 triangles), <tree>_near.glb (up to 15,000), <tree>_lod1.glb (up to 3,000), old.json (read with ?trees=old)
 * public/textures/nature/trees/ leaf, bark and distant-tree pictures as KTX2, which stay compressed on the graphics card
 *
 * Same input, same bytes. Encoded textures are remembered in .tmp/trees/pack-cache/ by content, so a second run is quick.
 */
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { availableParallelism, freemem } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { isMainThread, parentPort, Worker } from 'node:worker_threads';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression, KHRMeshQuantization } from '@gltf-transform/extensions';
import { encodeToKTX2 } from 'ktx2-encoder';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import sharp from 'sharp';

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

if (!isMainThread) {
  parentPort.on('message', async ({ im, options }) => {
    const bytes = await quiet(() => encodeToKTX2(im.data, { ...options, generateMipmap: true, imageDecoder: async () => im }));
    parentPort.postMessage(bytes);
  });
  await new Promise(() => {}); // a worker only encodes
}

const args = process.argv.slice(2);
const onlyTextures = args.includes('--textures');
const raw = resolve(args.find((a) => !a.startsWith('--')) ?? '.tmp/trees/build');
const models = resolve('public/models/nature/trees');
const textures = resolve('public/textures/nature/trees');
const cache = resolve('.tmp/trees/pack-cache');
for (const d of [models, textures, cache]) mkdirSync(d, { recursive: true });

/** Order of the layers in the game's texture arrays. Same lists as sprites.py, bark.py and species.py. */
const LEAVES = ['plane', 'elm', 'mulberry', 'oak', 'magnolia', 'crape', 'pistache', 'redwood', 'cedar', 'cypress', 'fan', 'feather'];
const BARKS = ['sycamore', 'fissured', 'zelkova', 'oak', 'smooth', 'redwood', 'cypress', 'pine', 'palm', 'date', 'foot', 'boots'];
const KINDS = ['plane', 'elm', 'mulberry', 'oak', 'magnolia', 'crape', 'pistache', 'redwood', 'cedar', 'cypress', 'fan_palm', 'date_palm', 'clump_palm'];

/** Pages are 2048 pixels; places on them are written in units of a 1024 page. */
const PAGE = 2048;
const UNIT = 1024;
const mb = (n) => (n / 1e6).toFixed(2).padStart(6);

// ---------- pictures ----------

// Colors as ETC1S: a third of the download, and leaves and bark look the same at arm's length. Normals and light have
// four independent channels, which only UASTC keeps apart. On the graphics card both take one byte per pixel.
const COLOR = { isUASTC: false, qualityLevel: 255, compressionLevel: 2, isPerceptual: true, isSetKTX2SRGBTransferFunc: true };
const DATA = { isUASTC: true, uastcLDRQualityLevel: 1, needSupercompression: true, isPerceptual: false, isSetKTX2SRGBTransferFunc: false };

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

const total = { files: 0, bytes: 0 };
function write(path, bytes) {
  writeFileSync(path, bytes);
  total.files++;
  total.bytes += bytes.byteLength;
  return bytes.byteLength;
}

// Several encoders at once, as many as fit in memory.
const crew = [];
const idle = [];
const line = [];
function encode(im, options) {
  return new Promise((done, fail) => {
    line.push({ im, options, done, fail });
    next();
  });
}
function next() {
  if (line.length === 0) return;
  let w = idle.pop();
  if (!w && crew.length < Math.max(1, Math.min(6, availableParallelism() >> 1, Math.floor(freemem() / 7e8)))) {
    w = new Worker(fileURLToPath(import.meta.url));
    crew.push(w);
  }
  if (!w) return;
  const job = line.shift();
  w.once('message', (bytes) => {
    w.removeListener('error', job.fail);
    idle.push(w);
    job.done(bytes);
    next();
  });
  w.once('error', job.fail);
  w.postMessage({ im: job.im, options: job.options });
}

const kept = new Set();
const waiting = [];
/** Queues one picture; its size is added to `size[part]` when it is done. */
function texture(name, im, options, part) {
  kept.add(`${name}.ktx2`);
  waiting.push((async () => {
    const key = createHash('sha256').update(JSON.stringify([options, im.width, im.height])).update(im.data).digest('hex').slice(0, 32);
    const hit = join(cache, `${key}.ktx2`);
    if (!existsSync(hit)) writeFileSync(hit, await encode(im, options));
    size[part] += write(join(textures, `${name}.ktx2`), readFileSync(hit));
  })());
}
const size = { leaf: 0, bark: 0, far: 0, light: 0, shade: 0, medium: 0, small: 0 };

// ---------- models ----------

await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });

/** How far leaves reach past the point they hang on: [sideways, upwards] in meters. The game stretches those points only. */
function reach(doc, v) {
  const prim = doc.getRoot().listMeshes().find((m) => m.getName() === 'hi').listPrimitives()[0];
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
  const prim = doc.getRoot().listMeshes().find((m) => m.getName() === 'hi').listPrimitives()[0];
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
const keptModels = new Set(['trees.json', 'old.json']);

const variants = [];
for (const kind of KINDS) {
  for (let i = 0; existsSync(join(raw, `${kind}_${i}.json`)); i++) variants.push({ name: `${kind}_${i}`, ...JSON.parse(readFileSync(join(raw, `${kind}_${i}.json`), 'utf8')) });
}
if (variants.length === 0) throw new Error(`no trees in ${raw}: run build.py first`);
const sum = [0, 0, 0];
if (!onlyTextures) for (const v of variants) {
  for (const [i, [level, end]] of [['hi', ''], ['near', '_near'], ['mid', '_lod1']].entries()) sum[i] += await model(v, level, `${v.name}${end}.glb`);
}
if (!onlyTextures) console.log(`[pack] ${variants.length} trees        close ${mb(sum[0])} MB, near ${mb(sum[1])} MB, middle ${mb(sum[2])} MB`);

// ---------- leaves and bark ----------

// Full size (2048) for high, half for medium, and a small set for phones (low). Light data at half of that.
/** A picture and its smaller copies: names[i] is the ending of the copy that is i times halved, null = not needed. */
function family(name, im, color, cover, options, names) {
  names.forEach(([end, part], i) => {
    if (i > 0) im = half(im, color, cover);
    if (part) texture(`${name}${end}`, im, options, part);
  });
}
const skip = ['', null];
for (const s of LEAVES) {
  family(`leaf_${s}`, await pixels(join(raw, `leaf_${s}.png`)), true, true, COLOR, [['', 'leaf'], ['_1024', 'medium'], skip, ['_256', 'small']]);
  family(`leaf_${s}_data`, await pixels(join(raw, `leaf_${s}_data.png`)), false, false, DATA, [['', 'light'], ['_512', 'medium'], ['_256', 'small']]);
}
for (const b of BARKS) {
  // Nothing reads the alpha of bark. It is flat, which costs no bytes, but not full: a picture without alpha would get
  // another format on some devices, and all layers of one array need the same.
  const im = await pixels(join(raw, `bark_${b}.png`));
  for (let i = 3; i < im.data.length; i += 4) im.data[i] = 254;
  family(`bark_${b}`, im, true, false, COLOR, [['', 'bark'], ['_1024', 'medium'], skip, ['_256', 'small']]);
  family(`bark_${b}_data`, await pixels(join(raw, `bark_${b}_data.png`)), false, false, DATA, [skip, ['', 'light'], ['_512', 'medium'], ['_256', 'small']]);
}

// ---------- distant trees: several to a page ----------
// `at` in trees.json counts pages of 1024 units: level pictures are 1024 x 256 (4 to a page), raised ones 512 x 128 (16
// to a page). The files hold four level pages each, at half the size, then the raised ones as they are: a tree seen level
// turns into a picture when it is 80 to 200 pixels tall, and has 128 or 256 there. pictureCorners() in
// src/nature/trees/assets.ts knows this order. Light data has half the pixels.

const levelPages = Math.ceil(variants.length / 4);
const raisedPages = Math.ceil(variants.length / 16);
const pages = levelPages + raisedPages;
const levelFiles = Math.ceil(levelPages / 4);
const files = levelFiles + raisedPages;
const sheet = (px) => ({ data: new Uint8Array(px * px * 4), width: px, height: px });
const color = Array.from({ length: files }, () => sheet(PAGE));
const vis = Array.from({ length: files }, () => sheet(PAGE / 2));
/** What throws the shadows: only the coverage of those pages, one page per channel. */
const shade = Array.from({ length: Math.ceil(files / 4) }, () => sheet(PAGE));
function paste(to, from, x, y) {
  for (let r = 0; r < from.height; r++) to.data.set(from.data.subarray(r * from.width * 4, (r + 1) * from.width * 4), ((y + r) * to.width + x) * 4);
}
for (const [i, v] of variants.entries()) {
  const at = {
    level: [i >> 2, 0, (i & 3) * 256],
    raised: [levelPages + (i >> 4), (i & 1) * 512, ((i >> 1) & 7) * 128],
  };
  v.at = { level: at.level, raised: at.raised };
  const k = PAGE / UNIT;
  {
    const [p, , y] = at.level;
    const [x0, y0] = [(p & 1) * 512, ((p >> 1) & 1) * 512];
    paste(color[p >> 2], half(await pixels(join(raw, `far_${v.name}_level.png`)), true, true), x0 * k, (y0 + y / 2) * k);
    paste(vis[p >> 2], half(await pixels(join(raw, `far_${v.name}_level_vis.png`)), false, false), x0 * k / 2, (y0 + y / 2) * k / 2);
  }
  const [p, x, y] = at.raised;
  paste(color[levelFiles + p - levelPages], await pixels(join(raw, `far_${v.name}_raised.png`)), x * k, y * k);
  paste(vis[levelFiles + p - levelPages], await pixels(join(raw, `far_${v.name}_raised_vis.png`)), x * k / 2, y * k / 2);
}
for (let p = 0; p < files; p++) {
  for (let i = 0; i < PAGE * PAGE; i++) shade[p >> 2].data[i * 4 + (p & 3)] = color[p].data[i * 4 + 3];
  family(`far_${p}`, color[p], true, true, COLOR, [['', 'far'], ['_1024', 'medium']]);
  family(`far_${p}_vis`, vis[p], false, false, DATA, [['', 'light'], ['_512', 'medium']]);
}
shade.forEach((im, p) => family(`shade_${p}`, im, false, false, DATA, [['', 'shade'], ['_1024', 'small']]));
await Promise.all(waiting);
for (const w of crew) w.terminate();
console.log(`[pack] ${pages} pages of distant trees in ${files} files`);
console.log(`[pack] 2048 px: leaves ${mb(size.leaf)} MB, bark ${mb(size.bark)} MB, distant trees ${mb(size.far)} MB, light data ${mb(size.light)} MB, shadows ${mb(size.shade)} MB; medium ${mb(size.medium)} MB, small ${mb(size.small)} MB`);

// ---------- list ----------

const list = {
  about: 'Written by blender/nature/trees/build.py. Do not edit.',
  leaf: { sheets: LEAVES },
  bark: { sheets: BARKS },
  far: { pages, levelPages, width: 256 },
  variants: variants.map((v) => ({
    name: v.name, kind: v.kind, leaf: LEAVES.indexOf(v.sheet), bark: BARKS.indexOf(v.bark), bark2: BARKS.indexOf(v.second),
    height: v.height, radius: v.radius, base: Math.max(0.6, v.base), dbh: v.dbh, reach: v.reach, low: v.low, triangles: v.triangles, far: v.far, at: v.at,
  })),
};
if (!onlyTextures) write(join(models, 'old.json'), Buffer.from(`${JSON.stringify(list)}\n`));

// files of an earlier build that nothing uses any more
for (const [dir, keep] of [...(onlyTextures ? [] : [[models, keptModels]]), [textures, kept]]) for (const f of readdirSync(dir)) if (!keep.has(f) && statSync(join(dir, f)).isFile()) rmSync(join(dir, f));
console.log(`[pack] ${total.files} files, ${mb(total.bytes)} MB`);
