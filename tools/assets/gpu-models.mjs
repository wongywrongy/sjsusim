#!/usr/bin/env node
// The GLBs the game loads: the modelers' files with their pictures as KTX2, which stay compressed on the graphics card
// (a quarter of the memory or less). Modelers keep writing WebP and change nothing.
//
//   node tools/assets/gpu-models.mjs            public/models/{landmarks,interiors,people}/** -> public/models/gpu/**
//   node tools/assets/gpu-models.mjs --check    change nothing; exit 1 if something is out of date
//   --jobs 6                                    pictures at a time
//   --out DIR                                   write there instead of public/models/gpu (to try something)
//
// A model comes in two files. models/gpu/<path>.glb is complete, but its pictures are small: at most FIRST_PX pixels, and
// packed so tightly that faint blocks show from close by. That is what the player sees first. models/gpu/sharp/<path>.bin
// holds the same pictures at full quality. The game fetches it once the model stands, nearest first, and puts them in.
//
// People bring KTX2 pictures of their own, 2048 px, of which only `high` shows the largest size. Their copy without it is
// models/gpu/less/people/<id>.bin (a GLB): the same bytes otherwise, less than half of them (src/people/assets.ts).
//
// Only the pictures are replaced. Every other byte (geometry, second UV set, materials, glass, lamps, names, extras) is
// copied as it is. All sharp pictures become UASTC at full quality with mipmaps: no visible blocks, one byte per pixel. Full
// versions keep the size the modeler chose, light versions are at most 1024 px. Baked shade (occlusion on the second UV
// set of a GLB with asset.extras.bake) gets no mipmaps and is never resized. Pictures up to 128 px stay WebP.
// Each picture is encoded once and kept under .tmp/perf/ktx2/ by its content, so a changed building takes seconds.
// public/models/gpu/index.json says which source each file was made from. The game takes the converted file only if
// the source still has that size, so a model that was just rebuilt is shown right, only heavier, until this runs again.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { Worker } from 'node:worker_threads';
import { fileURLToPath } from 'node:url';
import { parseArgs, root } from './lib/chrome.mjs';
import { gpuBytes, pictureSize } from './lib/glb.mjs';

/** Raise it when the files change shape: all are written again. */
const VERSION = 3;
/** Raise it when the encoder's settings change: every picture is made again. */
const PICTURES = 2;
/** Longer side of the pictures a model starts with: [full version, light version]. */
const FIRST_PX = [512, 256];
/** A sharp picture up to this many bytes goes straight into the first file. */
const TINY = 24_000;
const FROM = ['models/landmarks', 'models/interiors', 'models/people'];
const KEEP_PX = 128;
const pub = join(root, 'public');
const cache = join(root, '.tmp/perf/ktx2');
const sha = (...parts) => parts.reduce((h, p) => h.update(p), createHash('sha256')).digest('hex').slice(0, 20);
/** Full versions keep the size the modeler chose. 4096 is only a guard: that is 22 MB for one picture. */
export const capOf = (path) => (/_lod1\.glb$/.test(path) ? 1024 : 4096);
/** public/models/landmarks/x.glb -> public/models/gpu/landmarks/x.glb */
export const gpuPath = (path) => path.replace(/^models\//, 'models/gpu/');

/** public/models/landmarks/x.glb -> public/models/gpu/sharp/landmarks/x.bin */
export const sharpPath = (path) => path.replace(/^models\//, 'models/gpu/sharp/').replace(/\.glb$/, '.bin');

/** public/models/people/x.glb -> public/models/gpu/less/people/x.bin */
export const lessPath = (path) => path.replace(/^models\//, 'models/gpu/less/').replace(/\.glb$/, '.bin');

/** A KTX2 file without its largest size. Only for UASTC: ETC1S files keep facts about every size in one place. */
export function withoutTop(b) {
  const levels = b.readUInt32LE(40);
  if (levels < 2 || b.readUInt32LE(44) === 1) throw new Error('this KTX2 file cannot lose its largest size');
  const level = (i) => [0, 8, 16].map((k) => Number(b.readBigUInt64LE(80 + i * 24 + k)));
  const kept = Array.from({ length: levels - 1 }, (_, i) => level(i + 1));
  // Between the level index and the pixels: descriptor and key/value data, moved up by one entry.
  const meta = b.subarray(80 + levels * 24, Math.min(...kept.map(([at]) => at), level(0)[0]));
  const head = Buffer.from(b.subarray(0, 80 + kept.length * 24));
  head.writeUInt32LE(Math.max(1, b.readUInt32LE(20) >> 1), 20);
  if (b.readUInt32LE(24) > 0) head.writeUInt32LE(Math.max(1, b.readUInt32LE(24) >> 1), 24);
  head.writeUInt32LE(kept.length, 40);
  for (const at of [48, 56]) if (b.readUInt32LE(at) > 0) head.writeUInt32LE(b.readUInt32LE(at) - 24, at);
  const chunks = [head, meta];
  let at = head.length + meta.length;
  for (let i = kept.length - 1; i >= 0; i--) {
    const [from, length, plain] = kept[i];
    const pad = (16 - (at % 16)) % 16;
    chunks.push(Buffer.alloc(pad), b.subarray(from, from + length));
    at += pad;
    [at, length, plain].forEach((v, k) => head.writeBigUInt64LE(BigInt(v), 80 + i * 24 + k * 8));
    at += length;
  }
  return Buffer.concat(chunks);
}

/** A person's GLB with every KTX2 picture one size smaller, or null if there is nothing to leave out. */
export function lessGlb(raw) {
  const glb = openGlb(raw);
  const pictures = new Map();
  (glb.json.images ?? []).forEach((image, i) => {
    const v = glb.json.bufferViews[image.bufferView];
    const b = glb.bin.subarray(v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength);
    const size = pictureSize(b);
    if (size?.format === 'ktx2' && size.levels > 1 && b.readUInt32LE(44) !== 1) pictures.set(i, withoutTop(b));
  });
  // All or none: the game counts sizes per body, not per picture.
  return pictures.size > 0 && pictures.size === glb.json.images.length ? withPictures(glb, pictures) : null;
}

// ---------- the sharp pictures of one model ----------
// uint32 count, then per picture uint32 image, offset, length; then the KTX2 files. Read by src/stream/sharp.ts.

export function packSharp(pictures) {
  const list = [...pictures];
  const head = new Uint32Array(1 + list.length * 3);
  head[0] = list.length;
  let at = head.byteLength;
  const chunks = [];
  list.forEach(([image, b], i) => {
    const pad = (4 - (b.length % 4)) % 4;
    head.set([image, at, b.length], 1 + i * 3);
    chunks.push(b, Buffer.alloc(pad));
    at += b.length + pad;
  });
  return Buffer.concat([Buffer.from(head.buffer), ...chunks]);
}

export function openSharp(b) {
  return new Map(Array.from({ length: b.readUInt32LE(0) }, (_, i) => [0, 1, 2].map((k) => b.readUInt32LE(4 + i * 12 + k * 4))).map(([image, at, n]) => [image, b.subarray(at, at + n)]));
}

/** The converted model as it is in the end: the first file with its sharp pictures put in. */
export function finalGlb(first, sharp) {
  return sharp ? withPictures(openGlb(first), openSharp(sharp)) : first;
}

// ---------- GLB as JSON and bytes ----------

export function openGlb(b) {
  if (b.length < 20 || b.readUInt32LE(0) !== 0x46546c67) throw new Error('not a GLB file');
  let json = null;
  let bin = Buffer.alloc(0);
  for (let at = 12; at + 8 <= b.length; ) {
    const n = b.readUInt32LE(at);
    const type = b.readUInt32LE(at + 4);
    const body = b.subarray(at + 8, at + 8 + n);
    if (type === 0x4e4f534a) json = JSON.parse(body.toString('utf8'));
    else if (type === 0x004e4942) bin = body;
    at += 8 + n;
  }
  return { json, bin };
}

function closeGlb(json, bin) {
  const pad = (b, fill) => (b.length % 4 ? Buffer.concat([b, Buffer.alloc(4 - (b.length % 4), fill)]) : b);
  const j = pad(Buffer.from(JSON.stringify(json)), 0x20);
  const d = pad(bin, 0);
  const head = Buffer.alloc(20);
  head.writeUInt32LE(0x46546c67, 0);
  head.writeUInt32LE(2, 4);
  head.writeUInt32LE(28 + j.length + d.length, 8);
  head.writeUInt32LE(j.length, 12);
  head.writeUInt32LE(0x4e4f534a, 16);
  const mid = Buffer.alloc(8);
  mid.writeUInt32LE(d.length, 0);
  mid.writeUInt32LE(0x004e4942, 4);
  return Buffer.concat([head, j, mid, d]);
}

const sourceOf = (t) => t.extensions?.KHR_texture_basisu?.source ?? t.extensions?.EXT_texture_webp?.source ?? t.extensions?.EXT_texture_avif?.source ?? t.source;

/** What each picture is for: "normal", "color", "data" (roughness, occlusion, masks) or "baked". */
function kinds(json) {
  const rank = { data: 0, color: 1, normal: 2 };
  const of = new Map();
  const look = (o) => {
    for (const [key, v] of Object.entries(o ?? {})) {
      if (!v || typeof v !== 'object') continue;
      if (/Texture$/.test(key) && Number.isInteger(v.index)) {
        const kind = /normal/i.test(key) ? 'normal' : /^(baseColor|emissive|diffuse|specularColor|sheenColor|specularGlossiness)Texture$/.test(key) ? 'color' : 'data';
        const image = sourceOf(json.textures[v.index]);
        if (!of.has(image) || rank[kind] > rank[of.get(image)]) of.set(image, kind);
      } else look(v);
    }
  };
  for (const m of json.materials ?? []) look(m);
  // Baked shade (tools/bake): thousands of small tiles without gutters, so nothing may bleed from one into the next.
  if (json.asset?.extras?.bake) for (const m of json.materials ?? []) if (m.occlusionTexture?.texCoord === 1) of.set(sourceOf(json.textures[m.occlusionTexture.index]), 'baked');
  return of;
}

/** The pictures of a GLB that are worth converting. */
export function picturesOf({ json, bin }, max) {
  const kind = kinds(json);
  return (json.images ?? []).flatMap((image, i) => {
    if (image.bufferView === undefined) return [];
    const v = json.bufferViews[image.bufferView];
    const bytes = bin.subarray(v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength);
    const size = pictureSize(bytes);
    const use = kind.get(i) ?? 'data';
    if (!size || size.format === 'ktx2' || Math.max(size.width, size.height) <= KEEP_PX) return [];
    if (use === 'baked' && (size.width % 4 || size.height % 4)) return []; // it may not be resized, and KTX2 needs blocks of 4
    return [{ image: i, bytes, kind: use, max: use === 'baked' ? 4096 : max }];
  });
}

/** The same GLB with these pictures (image index -> KTX2 bytes) in place of its own. */
export function withPictures({ json: from, bin }, pictures) {
  const json = structuredClone(from);
  const views = new Map([...pictures].map(([i, b]) => [json.images[i].bufferView, b]));
  const chunks = [];
  let length = 0;
  const put = (b) => {
    const at = length;
    const pad = (8 - (b.length % 8)) % 8;
    chunks.push(b, Buffer.alloc(pad));
    length += b.length + pad;
    return at;
  };
  json.bufferViews.forEach((v, i) => {
    const packed = v.extensions?.EXT_meshopt_compression ?? v.extensions?.KHR_meshopt_compression;
    const ref = packed ?? v; // with meshopt, `v` itself describes the unpacked data and has no bytes here
    if (ref.buffer !== 0) return;
    const swap = views.get(i);
    const b = swap ?? bin.subarray(ref.byteOffset ?? 0, (ref.byteOffset ?? 0) + ref.byteLength);
    ref.byteOffset = put(b);
    ref.byteLength = b.length;
  });
  json.buffers[0].byteLength = length;
  for (const i of pictures.keys()) json.images[i].mimeType = 'image/ktx2';
  for (const t of json.textures ?? []) {
    const source = sourceOf(t);
    if (!pictures.has(source)) continue;
    delete t.source;
    for (const e of ['EXT_texture_webp', 'EXT_texture_avif']) delete t.extensions?.[e];
    t.extensions = { ...t.extensions, KHR_texture_basisu: { source } };
  }
  const used = new Set(json.extensionsUsed ?? []);
  const need = new Set(json.extensionsRequired ?? []);
  for (const e of ['EXT_texture_webp', 'EXT_texture_avif']) {
    if ((json.textures ?? []).some((t) => t.extensions?.[e])) continue;
    used.delete(e);
    need.delete(e);
  }
  if (pictures.size > 0) for (const s of [used, need]) s.add('KHR_texture_basisu');
  if (used.size) json.extensionsUsed = [...used];
  if (need.size) json.extensionsRequired = [...need];
  else delete json.extensionsRequired;
  return closeGlb(json, Buffer.concat(chunks));
}

/** Bytes on the graphics card: [pictures, geometry]. */
export function weigh({ json, bin }) {
  let pictures = 0;
  const views = new Set();
  for (const image of json.images ?? []) {
    if (image.bufferView === undefined) continue;
    views.add(image.bufferView);
    const v = json.bufferViews[image.bufferView];
    const s = pictureSize(bin.subarray(v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength));
    if (s) pictures += gpuBytes(s);
  }
  const geometry = (json.bufferViews ?? []).reduce((n, v, i) => n + (views.has(i) ? 0 : v.byteLength), 0);
  return [Math.round(pictures), geometry];
}

// ---------- the run ----------

function glbs(folder) {
  const at = join(pub, folder);
  if (!existsSync(at)) return [];
  return readdirSync(at, { recursive: true, withFileTypes: true })
    .filter((e) => e.isFile() && e.name.endsWith('.glb'))
    .map((e) => join(e.parentPath, e.name).slice(pub.length + 1).replaceAll('\\', '/'));
}

/** Encode `jobs` (each { key, bytes, kind, max }) into the cache, `n` at a time. */
async function encodeAll(jobs, n, tell) {
  mkdirSync(cache, { recursive: true });
  const queue = [...jobs].sort((a, b) => b.bytes.length - a.bytes.length);
  let done = 0;
  await Promise.all(
    Array.from({ length: Math.min(n, queue.length) }, async () => {
      const worker = new Worker(new URL('./lib/ktx2-worker.mjs', import.meta.url));
      try {
        for (let job = queue.shift(); job; job = queue.shift()) {
          const { out: made, error } = await new Promise((resolve, reject) => {
            worker.once('message', resolve);
            worker.once('error', reject);
            worker.postMessage({ bytes: new Uint8Array(job.bytes), kind: job.kind, max: job.max, small: job.small });
          });
          worker.removeAllListeners('error');
          if (error) throw new Error(`${job.from}: ${error}`);
          writeFileSync(join(cache, `${job.key}.ktx2`), made);
          tell(++done, jobs.length);
        }
      } finally {
        await worker.terminate();
      }
    }),
  );
}

async function main() {
  const o = parseArgs(process.argv.slice(2), ['check']);
  const t0 = performance.now();
  const out = o.out ? resolve(o.out) : join(pub, 'models/gpu');
  const at = (path) => join(out, path.replace(/^models\/gpu\//, ''));
  const indexFile = join(out, 'index.json');
  const old = existsSync(indexFile) ? JSON.parse(readFileSync(indexFile, 'utf8')).files : {};
  const paths = FROM.flatMap(glbs).sort();
  const files = {};
  const stale = [];
  const jobs = new Map();
  for (const path of paths) {
    const raw = readFileSync(join(pub, path));
    const max = capOf(path);
    const px = FIRST_PX[/_lod1\.glb$/.test(path) ? 1 : 0];
    const hash = sha(raw, `${VERSION}/${PICTURES}/${max}/${px}`);
    const had = old[path];
    if (had?.hash === hash && existsSync(at(had.less ? lessPath(path) : gpuPath(path))) && (!had.sharp || existsSync(at(sharpPath(path))))) {
      files[path] = had;
      continue;
    }
    if (path.startsWith('models/people/')) {
      const less = lessGlb(raw);
      if (less) {
        stale.push({ path, raw, hash, less });
        continue;
      }
    }
    const glb = openGlb(raw);
    const pictures = picturesOf(glb, max);
    if (pictures.length === 0) {
      if (old[path]) stale.push({ path, gone: true });
      continue; // nothing to win: the game loads the file as it is
    }
    for (const p of pictures) {
      p.key = sha(p.bytes, `${PICTURES}/${p.kind}/${p.max}`);
      const small = { ...p, max: p.kind === 'baked' ? p.max : px, small: true }; // baked shade may not be resized
      p.first = small.key = sha(p.bytes, `${PICTURES}/small/${small.kind}/${small.max}`);
      for (const j of [p, small]) if (!existsSync(join(cache, `${j.key}.ktx2`))) jobs.set(j.key, { ...j, from: path });
    }
    stale.push({ path, raw, hash, glb, pictures });
  }
  for (const path of Object.keys(old)) if (!paths.includes(path)) stale.push({ path, gone: true });

  if (o.check) {
    console.log(stale.length ? `[gpu-models] OUT OF DATE: ${stale.map((s) => s.path).join(', ')}\n[gpu-models] Run: node tools/assets/gpu-models.mjs` : '[gpu-models] up to date');
    process.exit(stale.length ? 1 : 0);
  }
  let last = 0;
  await encodeAll([...jobs.values()], Number(o.jobs ?? 6), (done, all) => {
    if (done < all && performance.now() - last < 5000) return;
    last = performance.now();
    console.log(`[gpu-models] ${done}/${all} pictures   ${((last - t0) / 1000).toFixed(0)} s`);
  });
  for (const { path, gone, raw, hash, glb, pictures, less } of stale) {
    const [target, beside, smaller] = [gpuPath, sharpPath, lessPath].map((f) => at(f(path)));
    if (gone) {
      for (const f of [target, beside, smaller]) rmSync(f, { force: true });
      continue;
    }
    if (less) {
      mkdirSync(dirname(smaller), { recursive: true });
      writeFileSync(smaller, less);
      const [was] = weigh(openGlb(raw));
      const [textures, geometry] = weigh(openGlb(less));
      files[path] = { source: raw.length, hash, less: less.length, textures, geometry, before: was };
      continue;
    }
    const get = (key) => readFileSync(join(cache, `${key}.ktx2`));
    const first = new Map();
    const sharp = new Map();
    for (const p of pictures) {
      const [fine, small] = [get(p.key), get(p.first)];
      const enough = fine.length <= TINY || fine.length <= small.length * 1.3;
      first.set(p.image, enough ? fine : small);
      if (!enough) sharp.set(p.image, fine);
    }
    const made = withPictures(glb, first);
    const rest = sharp.size > 0 ? packSharp(sharp) : null;
    for (const [f, b] of [[target, made], [beside, rest]]) {
      if (!b) {
        rmSync(f, { force: true });
        continue;
      }
      mkdirSync(dirname(f), { recursive: true });
      writeFileSync(f, b);
    }
    const [was] = weigh(glb);
    const [textures, geometry] = weigh(openGlb(finalGlb(made, rest)));
    files[path] = { source: raw.length, hash, bytes: made.length, sharp: rest?.length ?? 0, textures, geometry, before: was };
  }
  mkdirSync(out, { recursive: true });
  // One line per file, in order: same input, same bytes, and easy to read in a diff.
  const lines = Object.keys(files).sort().map((p) => `${JSON.stringify(p)}:${JSON.stringify(files[p])}`);
  writeFileSync(indexFile, `{"files":{\n${lines.join(',\n')}\n}}\n`);

  const sum = (key, light) => Object.entries(files).reduce((n, [p, v]) => n + (!v.less && /_lod1\.glb$/.test(p) === light ? v[key] : 0), 0) / 1e6;
  for (const light of [false, true]) console.log(`[gpu-models] ${light ? 'light' : 'full '} versions: textures ${sum('before', light).toFixed(0)} -> ${sum('textures', light).toFixed(0)} MB on the graphics card, download ${sum('source', light).toFixed(1)} -> ${sum('bytes', light).toFixed(1)} MB first, ${sum('sharp', light).toFixed(1)} MB of sharp pictures after it`);
  const people = Object.values(files).filter((v) => v.less);
  if (people.length) console.log(`[gpu-models] people below high: download ${(people.reduce((n, v) => n + v.source, 0) / 1e6).toFixed(1)} -> ${(people.reduce((n, v) => n + v.less, 0) / 1e6).toFixed(1)} MB`);
  console.log(`[gpu-models] ${Object.keys(files).length} files, ${stale.length} made or removed, ${jobs.size} pictures encoded, ${((performance.now() - t0) / 1000).toFixed(0)} s`);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === join(process.argv[1])) {
  main().catch((e) => {
    console.error(`[gpu-models] FAILED: ${e.stack ?? e}`);
    process.exit(1);
  });
}
