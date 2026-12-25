#!/usr/bin/env node
// Fail if anything from refs/ ended up in a folder that ships.
//   node tools/check-refs-leak.mjs <dir> [more dirs...]      (npm run build runs it on dist/)
//
// refs/ is look-only reference material (photos, floor plans). This compares SHA-1 hashes:
//   known  = every file under refs/  +  every sha1 listed in refs/index.csv (covers files deleted from disk)
//   tested = every file under <dir>
//          + every image embedded in a .glb (bufferView images in the BIN chunk and data: URIs)
//          + every base64 data: URI inside text files (.gltf .js .mjs .css .html .json .svg), because bundlers inline small images
// Zero-byte files are skipped (the empty hash matches every empty file).
//
// Limit: this only catches byte-identical copies. A resized, cropped or re-encoded reference image passes.
// The real rule is still "never texture from refs/"; this is the tripwire, not the proof.
//
// Exit codes: 0 clean, 1 leak found, 2 usage or unreadable input. A missing refs/ passes with a warning
// (refs/ is git-ignored, so a fresh clone has nothing that could leak).
import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, extname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const refsDir = join(root, 'refs');
const targets = process.argv.slice(2).filter((a) => !a.startsWith('--'));
if (targets.length === 0) {
  console.error('usage: node tools/check-refs-leak.mjs <dir> [more dirs...]');
  process.exit(2);
}

const sha1 = (buf) => createHash('sha1').update(buf).digest('hex');
const rel = (p) => relative(root, p).replace(/\\/g, '/');

function* walk(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, entry.name);
    if (entry.isDirectory()) yield* walk(p);
    else if (entry.isFile()) yield p;
  }
}

// ---------- known hashes ----------

/** sha1 -> where it came from */
const known = new Map();
if (!existsSync(refsDir)) {
  console.warn('[refs-leak] WARNING: refs/ does not exist here, so there is nothing to compare against. Passing.');
} else {
  let onDisk = 0;
  for (const file of walk(refsDir)) {
    const buf = readFileSync(file);
    if (buf.length === 0) continue;
    // Bookkeeping files are not reference material and legitimately small/generic.
    if (file === join(refsDir, 'index.csv') || file === join(refsDir, '.gitignore')) continue;
    known.set(sha1(buf), rel(file));
    onDisk++;
  }
  let listed = 0;
  const index = join(refsDir, 'index.csv');
  if (existsSync(index)) {
    const lines = readFileSync(index, 'utf8').split(/\r?\n/);
    const header = (lines.shift() ?? '').split(',').map((h) => h.trim().toLowerCase());
    const fileCol = header.indexOf('file');
    for (const line of lines) {
      // The sha1 is a 40-hex field; find it wherever it is so quoted commas in other columns can't shift it.
      const m = /(?:^|,)"?([0-9a-f]{40})"?(?:,|$)/i.exec(line);
      if (!m) continue;
      const hash = m[1].toLowerCase();
      if (hash === 'da39a3ee5e6b4b0d3255bfef95601890afd80709') continue; // empty file
      if (!known.has(hash)) known.set(hash, `${fileCol >= 0 ? line.split(',')[fileCol] ?? 'refs/?' : 'refs/?'} (listed in refs/index.csv, not on disk)`);
      listed++;
    }
  }
  console.log(`[refs-leak] ${known.size} reference hashes (${onDisk} files on disk, ${listed} rows in index.csv)`);
}

// ---------- things inside files ----------

const TEXT_EXT = new Set(['.gltf', '.js', '.mjs', '.cjs', '.css', '.html', '.htm', '.json', '.svg', '.map']);

/** Every base64 data: URI in a string, decoded. */
function* dataUris(text) {
  const re = /data:[a-z0-9.+-]+\/[a-z0-9.+-]+(?:;[a-z0-9=._-]+)*;base64,([A-Za-z0-9+/]+=*)/gi;
  for (let m; (m = re.exec(text)); ) {
    if (m[1].length < 64) continue;
    yield Buffer.from(m[1], 'base64');
  }
}

/** Images embedded in a binary glTF: [label, bytes] pairs. Throws on a malformed container. */
function* glbImages(buf) {
  if (buf.length < 20 || buf.readUInt32LE(0) !== 0x46546c67) throw new Error('not a GLB (bad magic)');
  const total = Math.min(buf.readUInt32LE(8), buf.length);
  let json = null;
  let bin = null;
  for (let off = 12; off + 8 <= total; ) {
    const len = buf.readUInt32LE(off);
    const type = buf.readUInt32LE(off + 4);
    const data = buf.subarray(off + 8, off + 8 + len);
    if (type === 0x4e4f534a && !json) json = JSON.parse(data.toString('utf8'));
    else if (type === 0x004e4942 && !bin) bin = data;
    off += 8 + len;
  }
  if (!json) throw new Error('GLB has no JSON chunk');
  const views = json.bufferViews ?? [];
  const buffers = json.buffers ?? [];
  const bufferBytes = (i) => {
    const b = buffers[i];
    if (!b) return null;
    if (b.uri === undefined) return bin;
    if (typeof b.uri === 'string' && b.uri.startsWith('data:')) return Buffer.from(b.uri.slice(b.uri.indexOf(',') + 1), 'base64');
    return null; // external file: it is hashed as a file in its own right
  };
  for (const [i, img] of (json.images ?? []).entries()) {
    const label = `image ${i}${img.name ? ` "${img.name}"` : ''}`;
    if (typeof img.uri === 'string' && img.uri.startsWith('data:')) {
      const comma = img.uri.indexOf(',');
      yield [label, Buffer.from(img.uri.slice(comma + 1), img.uri.slice(0, comma).includes(';base64') ? 'base64' : 'utf8')];
    } else if (Number.isInteger(img.bufferView)) {
      const v = views[img.bufferView];
      const src = v ? bufferBytes(v.buffer) : null;
      if (v && src) yield [label, src.subarray(v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength)];
    }
  }
}

// ---------- scan ----------

const leaks = [];
let files = 0;
let embedded = 0;
let bad = 0;
const test = (bytes, where) => {
  if (bytes.length === 0) return;
  const hit = known.get(sha1(bytes));
  if (hit) leaks.push(`${where}\n      is a copy of ${hit}`);
};

for (const target of targets) {
  const dir = resolve(target);
  if (!existsSync(dir)) {
    console.error(`[refs-leak] ${target} does not exist`);
    process.exit(2);
  }
  if (resolve(dir) === resolve(refsDir) || resolve(dir).startsWith(resolve(refsDir) + (process.platform === 'win32' ? '\\' : '/'))) {
    console.error('[refs-leak] refusing to scan refs/ against itself');
    process.exit(2);
  }
  const list = statSync(dir).isDirectory() ? walk(dir) : [dir];
  for (const file of list) {
    files++;
    const buf = readFileSync(file);
    test(buf, rel(file));
    const ext = extname(file).toLowerCase();
    if (ext === '.glb') {
      try {
        for (const [label, bytes] of glbImages(buf)) {
          embedded++;
          test(bytes, `${rel(file)} -> ${label}`);
        }
      } catch (e) {
        bad++;
        console.warn(`[refs-leak] WARNING: could not read ${rel(file)}: ${e.message}`);
      }
    }
    if (TEXT_EXT.has(ext) && known.size > 0) {
      let n = 0;
      for (const bytes of dataUris(buf.toString('latin1'))) {
        embedded++;
        test(bytes, `${rel(file)} -> data: URI #${++n}`);
      }
    }
  }
}

if (leaks.length) {
  console.error(`[refs-leak] FAILED: ${leaks.length} reference file(s) found in ${targets.join(', ')}. refs/ is look-only and must never ship.`);
  for (const l of leaks) console.error(`  - ${l}`);
  process.exit(1);
}
console.log(`[refs-leak] ok: ${files} files and ${embedded} embedded images in ${targets.join(', ')}, none from refs/${bad ? ` (${bad} unreadable GLB, see warnings)` : ''}`);
