/**
 * The game's tree files: trees of the new kind (SPECIES below) from their raw models and pictures, all others from the
 * first build, in one list.
 *
 *   node blender/nature/trees/pack_new.mjs             ... --trial: into trial/ and trial.json, seen with ?trees=trial only
 *
 * Reads .tmp/trees/<species>/ (from <species>/build.py), .tmp/trees/build/ (from build.py) and models/nature/trees/old.json.
 * Writes public/models/nature/trees/trees.json, and new/ beside it and in public/textures/nature/trees/. The pages of
 * distant pictures and shadows are laid out again without the trees that have pictures of their own by now.
 * The files of the first build are not touched: ?trees=old still shows them.
 */
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression, KHRMeshQuantization } from '@gltf-transform/extensions';
import { encodeToKTX2 } from 'ktx2-encoder';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import sharp from 'sharp';

/**
 * Trees of the new kind. twig, bough: their leaf sheets, near and middle (one sheet for both if there is no bough). wood:
 * their bark, wood2 the other bark of a palm; a name without its own file is a bark of the first build. raw: folder of the
 * sheets, if several species share them.
 * tone: color of the leaves in the game next to their pictures. gain: brightness of the near model and the far pictures
 * against the middle model, measured where they change over (see README.md). green: mean green of the far pictures, linear.
 * slope: at least this much (see `limits`), for sheets whose leaves end in loose tips.
 * shapes: what differs for one of them; blooms = it has flowers, rare = picked less often (see placement.ts).
 */
const SPECIES = {
  plane: { twig: 'planetwig', bough: 'planebough', wood: 'planebark', tone: [0.84, 0.755, 0.82], gain: [1.18, 1.55], green: 0.096 },
  elm: { twig: 'elmtwig', bough: 'elmbough', wood: 'fissured', tone: [1, 1, 1], gain: [1.09, 1.58], green: 0.082 },
  mulberry: { twig: 'mulberrytwig', wood: 'fissured', tone: [1, 1, 1], gain: [1.02, 1.62], green: 0.09 },
  oak: { twig: 'oaktwig', wood: 'oak', tone: [1, 1, 1], gain: [1.05, 2.0], green: 0.06 },
  fan_palm: { slope: 0.05, raw: 'palms', twig: 'palmfan', wood: 'palmbark', wood2: 'boots', tone: [1, 1, 1], gain: [1, 1.3], green: 0.1 },
  date_palm: { slope: 0.03, raw: 'palms', twig: 'palmfeather', wood: 'date', tone: [1, 1, 1], gain: [1, 0.94], green: 0.1 },
  clump_palm: { raw: 'palms', twig: 'palmfan', wood: 'date', tone: [1, 1, 1], gain: [1, 1.3], green: 0.1 },
  // New species go last: which shape a tree gets depends on the shape's place in the list, so the trees above stay as they are.
  pistache: { twig: 'pistachetwig', wood: 'fissured', tone: [1, 1, 1], gain: [1.03, 1.76], green: 0.08 },
  crape: { twig: 'crapetwig', wood: 'smooth', tone: [1, 1, 1], gain: [1.03, 1.7], green: 0.08, shapes: { crape_0: { blooms: true, rare: 0.35, gain: [1.03, 1.28] } } },
};
/**
 * Leaf sheets whose gaps are the pattern of light under every crown, and how often they repeat. At half the scale the
 * plane's sheets give the same mean, contrast and size of patches as the elm and oak leaves of the first build did.
 */
const FLECKS = ['planebough', 'planetwig'];
const FLECK_SCALE = 0.5;
const first = resolve('.tmp/trees/build');
const rawOf = (kind) => resolve('.tmp/trees', kind);
/** Work in progress goes beside the game's files, never into them: others play and take pictures meanwhile. */
const TRIAL = process.argv.includes('--trial');
const DIR = TRIAL ? 'trial' : 'new';
const models = resolve('public/models/nature/trees', DIR);
const textures = resolve('public/textures/nature/trees', DIR);
const cache = resolve('.tmp/trees/pack-cache');
for (const d of [models, textures, cache]) mkdirSync(d, { recursive: true });
const kept = new Set();

const COLOR = { isUASTC: false, qualityLevel: 255, compressionLevel: 2, isPerceptual: true, isSetKTX2SRGBTransferFunc: true };
const DATA = { isUASTC: true, uastcLDRQualityLevel: 1, needSupercompression: true, isPerceptual: false, isSetKTX2SRGBTransferFunc: false };

async function pixels(file) {
  const { data, info } = await sharp(file).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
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
/** Is this a whole KTX2 file? A crash can leave one full of zeros or cut short. */
function whole(file) {
  if (!existsSync(file)) return false;
  const b = readFileSync(file);
  if (b.length < 104 || b.readUInt32LE(0) !== 0x58544bab) return false;
  const levels = Math.max(1, b.readUInt32LE(40));
  let end = 0;
  for (let i = 0; i < levels; i++) end = Math.max(end, Number(b.readBigUInt64LE(80 + i * 24)) + Number(b.readBigUInt64LE(88 + i * 24)));
  return end <= b.length && b.subarray(-512).some((v) => v !== 0);
}
async function texture(name, im, options) {
  const key = createHash('sha256').update(JSON.stringify([options, im.width, im.height])).update(im.data).digest('hex').slice(0, 32);
  const hit = join(cache, `${key}.ktx2`);
  if (!whole(hit)) {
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

// ---------- leaves and bark ----------
const slope = {};
const own = new Set(); // sheets of the new kind
for (const [kind, k] of Object.entries(SPECIES)) {
  const raw = rawOf(k.raw ?? kind);
  for (const s of [k.twig, k.bough]) {
    if (!s || s in slope) continue;
    const im = await pixels(join(raw, `leaf_${s}.png`));
    slope[s] = Math.max(limits(im), k.slope ?? 0);
    await family(`leaf_${s}`, im, true, COLOR, ['', '_1024', null, '_256']);
    await family(`leaf_${s}_data`, await pixels(join(raw, `leaf_${s}_data.png`)), false, DATA, ['', '_512', '_256']);
  }
  if (own.has(k.wood) || !existsSync(join(raw, `bark_${k.wood}.png`))) continue;
  own.add(k.wood);
  await family(`bark_${k.wood}`, await pixels(join(raw, `bark_${k.wood}.png`)), true, COLOR, ['', '_1024', null, '_256']);
  await family(`bark_${k.wood}_data`, await pixels(join(raw, `bark_${k.wood}_data.png`)), false, DATA, ['', '_512', '_256']);
}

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
  const doc = await io.read(join(rawOf(v.kind), `${v.name}.glb`));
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
const fresh = [];
for (const kind of Object.keys(SPECIES)) {
  for (let i = 0; existsSync(join(rawOf(kind), `${kind}_${i}.json`)); i++) fresh.push({ ...JSON.parse(readFileSync(join(rawOf(kind), `${kind}_${i}.json`), 'utf8')), kind });
  if (!fresh.some((v) => v.kind === kind)) throw new Error(`no ${kind} in ${rawOf(kind)}: run its build.py first`);
}
for (const v of fresh) {
  for (const [level, end] of [['hi', ''], ['near', '_near'], ['mid', '_lod1']]) await model(v, level, `${v.name}${end}.glb`);
  await family(`far_${v.name}`, await pixels(join(rawOf(v.kind), `far_${v.name}.png`)), true, COLOR, ['', '_1024']);
  await family(`far_${v.name}_data`, await pixels(join(rawOf(v.kind), `far_${v.name}_data.png`)), false, DATA, ['', '_512']);
}

// ---------- pages of the other trees, and everybody's shadow ----------
// Laid out as in pack.mjs: four level pages to a file at half their size, then the raised ones. But the raised ones
// first use up what the last file of level pages has left (its quarters hold four each), which often saves a whole file.
const list = JSON.parse(readFileSync(resolve('public/models/nature/trees/old.json'), 'utf8'));
const rest = list.variants.filter((v) => !(v.kind in SPECIES));
const levelPages = Math.ceil(rest.length / 4);
const levelFiles = Math.ceil(levelPages / 4);
const spare = [];
for (let q = levelPages; q < levelFiles * 4; q++) for (let k = 0; k < 4; k++) spare.push([levelPages - 1, (q & 1) * 512, ((q >> 1) & 1) * 512 + k * 128]);
const raisedPages = Math.ceil(Math.max(0, rest.length - spare.length) / 16);
const files = levelFiles + raisedPages;
const sheet = (px) => ({ data: new Uint8Array(px * px * 4), width: px, height: px });
function paste(to, from, x, y) {
  for (let r = 0; r < from.height; r++) to.data.set(from.data.subarray(r * from.width * 4, (r + 1) * from.width * 4), ((y + r) * to.width + x) * 4);
}
const color = Array.from({ length: files }, () => sheet(2048));
const vis = Array.from({ length: files }, () => sheet(1024));
for (const [i, v] of rest.entries()) {
  const level = [i >> 2, 0, (i & 3) * 256];
  const j = i - spare.length;
  const raised = spare[i] ?? [levelPages + (j >> 4), (j & 1) * 512, ((j >> 1) & 7) * 128]; // page levelPages - 1 + n is file levelFiles - 1 + n
  v.at = { level, raised };
  const [x0, y0] = [(level[0] & 1) * 512, ((level[0] >> 1) & 1) * 512];
  paste(color[level[0] >> 2], half(await pixels(join(first, `far_${v.name}_level.png`)), true), x0 * 2, (y0 + level[2] / 2) * 2);
  paste(vis[level[0] >> 2], half(await pixels(join(first, `far_${v.name}_level_vis.png`)), false), x0, y0 + level[2] / 2);
  paste(color[levelFiles + raised[0] - levelPages], await pixels(join(first, `far_${v.name}_raised.png`)), raised[1] * 2, raised[2] * 2);
  paste(vis[levelFiles + raised[0] - levelPages], await pixels(join(first, `far_${v.name}_raised_vis.png`)), raised[1], raised[2]);
}
// Shadows need coverage only: one page per channel. First the pages above, then eight trees of the new kind to a page.
const shadePages = files + Math.ceil(fresh.length / 8);
const shade = Array.from({ length: Math.ceil(shadePages / 4) }, () => sheet(2048));
for (let p = 0; p < files; p++) for (let i = 0; i < 2048 * 2048; i++) shade[p >> 2].data[i * 4 + (p & 3)] = color[p].data[i * 4 + 3];
for (const [i, v] of fresh.entries()) {
  const s = await pixels(join(rawOf(v.kind), `shade_${v.name}.png`));
  const page = files + (i >> 3);
  v.shadeAt = [page, i & 7];
  for (let q = 0; q < 2048 * 256; q++) shade[page >> 2].data[((i & 7) * 256 * 2048 + q) * 4 + (page & 3)] = s.data[q * 4];
}
for (let p = 0; p < files; p++) {
  await family(`far_${p}`, color[p], true, COLOR, ['', '_1024']);
  await family(`far_${p}_vis`, vis[p], false, DATA, ['', '_512']);
}
for (const [p, im] of shade.entries()) await family(`shade_${p}`, im, false, DATA, ['', '_1024']);

// ---------- list ----------
list.about = 'Written by blender/nature/trees/pack_new.mjs. Do not edit.';
// Sheets: those of the first build that somebody still wears keep their order, the new ones follow.
const wears = fresh.map((v) => {
  const k = SPECIES[v.kind];
  const bark = own.has(k.wood) ? `${DIR}/${k.wood}` : k.wood;
  return { leaf: `${DIR}/${k.twig}`, leaf2: `${DIR}/${k.bough ?? k.twig}`, bark, bark2: v.second ? k.wood2 : bark };
});
const [oldLeaf, oldBark] = [list.leaf.sheets, list.bark.sheets];
const leafNames = [...new Set([...oldLeaf.filter((_, i) => rest.some((v) => v.leaf === i)), ...wears.flatMap((w) => [w.leaf, w.leaf2])])];
const barkNames = [...new Set([...oldBark.filter((n, i) => rest.some((v) => v.bark === i || v.bark2 === i) || wears.some((w) => w.bark === n || w.bark2 === n)), ...wears.flatMap((w) => [w.bark, w.bark2])])];
for (const v of rest) {
  v.leaf = leafNames.indexOf(oldLeaf[v.leaf]);
  v.bark = barkNames.indexOf(oldBark[v.bark]);
  v.bark2 = barkNames.indexOf(oldBark[v.bark2]);
}
list.flecks = [...FLECKS.map((n) => leafNames.indexOf(`${DIR}/${n}`)), FLECK_SCALE];
if (list.flecks.includes(-1)) throw new Error('the pattern of light under the crowns needs a sheet that is gone');
list.leaf.sheets = leafNames;
list.bark.sheets = barkNames;
list.far = { pages: levelPages + raisedPages, levelPages, width: list.far.width, folder: `${DIR}/`, shades: shade.length };
list.views = { files: fresh.map((v) => `${DIR}/far_${v.name}`), level: 12, raised: 4 };
list.variants = [
  ...fresh.map((v, i) => {
    const k = SPECIES[v.kind];
    return {
      name: `${DIR}/${v.name}`, kind: v.kind, leaf: leafNames.indexOf(wears[i].leaf), leaf2: leafNames.indexOf(wears[i].leaf2), bark: barkNames.indexOf(wears[i].bark), bark2: barkNames.indexOf(wears[i].bark2),
      height: v.height, radius: v.radius, base: v.base, dbh: v.dbh, reach: v.reach, low: v.low, triangles: v.triangles, limits: [slope[k.twig], slope[k.bough ?? k.twig]],
      far: v.new.shade, at: { level: [0, 0, 0], raised: [0, 0, 0] }, shadeAt: v.shadeAt, view: { layer: i, half: v.new.half, windows: v.new.rows, mid: v.new.mid, ...(v.new.palm && { palm: v.new.palm }) },
      look: { tone: k.tone, gain: k.shapes?.[v.name]?.gain ?? k.gain, green: k.green, ...(k.shapes?.[v.name]?.blooms && { blooms: true }) }, ...(k.shapes?.[v.name]?.rare && { rare: k.shapes[v.name].rare }),
    };
  }),
  ...rest,
];
writeFileSync(resolve('public/models/nature/trees', TRIAL ? 'trial.json' : 'trees.json'), `${JSON.stringify(list)}\n`);
for (const dir of [models, textures]) for (const f of readdirSync(dir)) if (!kept.has(f)) rmSync(join(dir, f));
const sum = (test) => (Object.entries(sizes).reduce((n, [k, b]) => n + (test(k) ? b : 0), 0) / 1e6).toFixed(2);
console.log(`[pack] ${fresh.length} trees of the new kind, ${rest.length} others on ${files} files, ${shade.length} for shadows. MB: near ${sum((k) => k.endsWith('_near.glb'))}, middle ${sum((k) => k.endsWith('_lod1.glb'))}, pictures at medium ${sum((k) => /_1024$|_data_512$|_vis_512$|^shade_\d+$/.test(k) && !/^shade_\d+_1024$/.test(k))}, all ${sum(() => true)}`);
