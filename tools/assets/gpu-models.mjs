#!/usr/bin/env node
// The GLBs the game loads: the modelers' files with their pictures as KTX2, which stay compressed on the graphics card
// (a quarter of the memory or less). Modelers keep writing WebP and change nothing.
//
//   node tools/assets/gpu-models.mjs            public/models/{landmarks,interiors,people}/** -> public/models/gpu/**
//   node tools/assets/gpu-models.mjs --check    change nothing; exit 1 if something is out of date
//   --jobs 6                                    pictures at a time
//
// Only the pictures are replaced. Every other byte (geometry, second UV set, materials, glass, lamps, names, extras) is
// copied as it is. All pictures become UASTC at full quality with mipmaps: no visible blocks, one byte per pixel. Full
// versions keep the size the modeler chose, light versions are at most 1024 px. Baked shade (occlusion on the second UV
// set of a GLB with asset.extras.bake) gets no mipmaps and is never resized. Pictures up to 128 px stay WebP.
// Each picture is encoded once and kept under .tmp/perf/ktx2/ by its content, so a changed building takes seconds.
// public/models/gpu/index.json says which source each file was made from. The game takes the converted file only if
// the source still has that size, so a model that was just rebuilt is shown right, only heavier, until this runs again.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { Worker } from 'node:worker_threads';
import { fileURLToPath } from 'node:url';
import { parseArgs, root } from './lib/chrome.mjs';
import { gpuBytes, pictureSize } from './lib/glb.mjs';

/** Raise it when the encoder's settings change: everything is made again. */
const VERSION = 2;
const FROM = ['models/landmarks', 'models/interiors', 'models/people'];
const KEEP_PX = 128;
const pub = join(root, 'public');
const out = join(pub, 'models/gpu');
const cache = join(root, '.tmp/perf/ktx2');
const sha = (...parts) => parts.reduce((h, p) => h.update(p), createHash('sha256')).digest('hex').slice(0, 20);
/** Full versions keep the size the modeler chose. 4096 is only a guard: that is 22 MB for one picture. */
export const capOf = (path) => (/_lod1\.glb$/.test(path) ? 1024 : 4096);
/** public/models/landmarks/x.glb -> public/models/gpu/landmarks/x.glb */
export const gpuPath = (path) => path.replace(/^models\//, 'models/gpu/');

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
            worker.postMessage({ bytes: new Uint8Array(job.bytes), kind: job.kind, max: job.max });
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
  const indexFile = join(out, 'index.json');
  const old = existsSync(indexFile) ? JSON.parse(readFileSync(indexFile, 'utf8')).files : {};
  const paths = FROM.flatMap(glbs).sort();
  const files = {};
  const stale = [];
  const jobs = new Map();
  for (const path of paths) {
    const raw = readFileSync(join(pub, path));
    const max = capOf(path);
    const hash = sha(raw, `${VERSION}/${max}`);
    const had = old[path];
    if (had?.hash === hash && existsSync(join(pub, gpuPath(path)))) {
      files[path] = had;
      continue;
    }
    const glb = openGlb(raw);
    const pictures = picturesOf(glb, max);
    if (pictures.length === 0) {
      if (old[path]) stale.push({ path, gone: true });
      continue; // nothing to win: the game loads the file as it is
    }
    for (const p of pictures) {
      p.key = sha(p.bytes, `${VERSION}/${p.kind}/${p.max}`);
      if (!existsSync(join(cache, `${p.key}.ktx2`))) jobs.set(p.key, { ...p, from: path });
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
  for (const { path, gone, raw, hash, glb, pictures } of stale) {
    const target = join(pub, gpuPath(path));
    if (gone) {
      rmSync(target, { force: true });
      continue;
    }
    const made = withPictures(glb, new Map(pictures.map((p) => [p.image, readFileSync(join(cache, `${p.key}.ktx2`))])));
    mkdirSync(dirname(target), { recursive: true });
    writeFileSync(target, made);
    const [was] = weigh(glb);
    const [textures, geometry] = weigh(openGlb(made));
    files[path] = { source: raw.length, hash, bytes: made.length, textures, geometry, before: was };
  }
  mkdirSync(out, { recursive: true });
  // One line per file, in order: same input, same bytes, and easy to read in a diff.
  const lines = Object.keys(files).sort().map((p) => `${JSON.stringify(p)}:${JSON.stringify(files[p])}`);
  writeFileSync(indexFile, `{"files":{\n${lines.join(',\n')}\n}}\n`);

  const sum = (key, light) => Object.entries(files).reduce((n, [p, v]) => n + (/_lod1\.glb$/.test(p) === light ? v[key] : 0), 0) / 1e6;
  for (const light of [false, true]) console.log(`[gpu-models] ${light ? 'light' : 'full '} versions: textures ${sum('before', light).toFixed(0)} -> ${sum('textures', light).toFixed(0)} MB on the graphics card, download ${sum('source', light).toFixed(1)} -> ${sum('bytes', light).toFixed(1)} MB`);
  console.log(`[gpu-models] ${Object.keys(files).length} files, ${stale.length} made or removed, ${jobs.size} pictures encoded, ${((performance.now() - t0) / 1000).toFixed(0)} s`);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === join(process.argv[1])) {
  main().catch((e) => {
    console.error(`[gpu-models] FAILED: ${e.stack ?? e}`);
    process.exit(1);
  });
}
