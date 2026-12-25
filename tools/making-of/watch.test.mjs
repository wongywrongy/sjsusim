// Runs the watcher on a throwaway project in the temp folder. Never touches this repository's .git.
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync, utimesSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { deflateSync } from 'node:zlib';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { isReference, pixelSize } from './lib/images.mjs';
import { owners, readTracks } from './lib/metrics.mjs';

const watch = join(dirname(fileURLToPath(import.meta.url)), 'watch.mjs');
let root;

/** A tiny valid PNG of one colour. */
function png(w, h, shade) {
  const crcTable = Array.from({ length: 256 }, (_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
  const crc = (b) => { let c = 0xffffffff; for (const x of b) c = crcTable[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  const chunk = (type, data) => {
    const body = Buffer.concat([Buffer.from(type, 'latin1'), data]);
    const out = Buffer.alloc(body.length + 8);
    out.writeUInt32BE(data.length, 0); body.copy(out, 4); out.writeUInt32BE(crc(body), body.length + 4);
    return out;
  };
  const head = Buffer.alloc(13);
  head.writeUInt32BE(w, 0); head.writeUInt32BE(h, 4); head.set([8, 0, 0, 0, 0], 8);
  const rows = Buffer.concat(Array.from({ length: h }, () => Buffer.concat([Buffer.from([0]), Buffer.alloc(w, shade)])));
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', head), chunk('IDAT', deflateSync(rows)), chunk('IEND', Buffer.alloc(0))]);
}

const old = new Date(Date.now() - 60_000);
function put(rel, data, when = old) {
  const p = join(root, rel);
  mkdirSync(dirname(p), { recursive: true });
  writeFileSync(p, data);
  utimesSync(p, when, when);
}
const pass = (...more) => spawnSync(process.execPath, [watch, '--once', '--root', root, ...more], { encoding: 'utf8' });
const captures = () => readFileSync(join(root, 'making-of/raw/log.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l)).filter((r) => r.hash);
const git = (...a) => execFileSync('git', ['-C', root, ...a], { encoding: 'utf8', env: { ...process.env, GIT_AUTHOR_NAME: 't', GIT_AUTHOR_EMAIL: 't@t', GIT_COMMITTER_NAME: 't', GIT_COMMITTER_EMAIL: 't@t' } }).trim();
const shadow = (...a) => execFileSync('git', [`--git-dir=${join(root, 'making-of/raw/history.git')}`, ...a], { encoding: 'utf8' }).trim();

/** Every file in the project's .git with its size, time and content hash. */
function gitState() {
  const out = {};
  const walk = (d) => { for (const e of readdirSync(d, { withFileTypes: true })) { const p = join(d, e.name); if (e.isDirectory()) walk(p); else { const s = statSync(p); out[p] = `${s.size}:${s.mtimeMs}:${createHash('sha256').update(readFileSync(p)).digest('hex')}`; } } };
  walk(join(root, '.git'));
  return out;
}

beforeAll(() => {
  root = mkdtempSync(join(tmpdir(), 'recorder-test-'));
  put('.gitignore', 'refs/\n/making-of/\n.tmp/\nshots/\nnode_modules/\n');
  put('src/app/main.ts', 'export const a = 1;\n\nexport const b = 2;\n');
  put('refs/tower/photo.jpg', png(9, 9, 77));
  git('init', '-q'); git('add', '-A'); git('commit', '-qm', 'first');
  put('src/app/main.ts', 'export const a = 1;\n\nexport const b = 3;\n'); // an uncommitted change, so the index is stale on purpose
  put('.tmp/app/first.png', png(8, 4, 10));
  put('.tmp/geodata/deep/viz.png', png(5, 5, 20));
  put('shots/lawn.png', png(6, 6, 30));
});
afterAll(() => rmSync(root, { recursive: true, force: true }));

describe('watcher', () => {
  it('captures each version once, with its time, track and size', () => {
    expect(pass().status).toBe(0);
    const rows = captures();
    expect(rows.map((r) => r.source).sort()).toEqual(['.tmp/app/first.png', '.tmp/geodata/deep/viz.png', 'shots/lawn.png']);
    expect(rows.find((r) => r.track === 'app')).toMatchObject({ pixels: [8, 4] });
    expect(rows.find((r) => r.track === 'app').file).toMatch(/^app\/\d{8}-\d{6}_first\.png$/);
  });

  it('makes no duplicates after a restart, and keeps both versions of an overwritten picture', () => {
    expect(pass().status).toBe(0);
    expect(captures()).toHaveLength(3);
    put('.tmp/app/first.png', png(8, 4, 99), new Date(Date.now() - 30_000));
    put('.tmp/app/same-content.png', png(5, 5, 20));
    pass();
    expect(captures()).toHaveLength(4);
    expect(readdirSync(join(root, 'making-of/raw/app'))).toHaveLength(2);
  });

  it('leaves out references, renamed copies of them, and half-written files', () => {
    const before = captures().length;
    put('.tmp/refs/sheet.png', png(7, 7, 1));
    put('.tmp/landmarks/tower_REF.png', png(7, 7, 2));
    put('.tmp/landmarks/innocent-name.png', png(9, 9, 77)); //      byte copy of refs/tower/photo.jpg
    put('.tmp/landmarks/half.png', png(64, 64, 3).subarray(0, 60)); // no end marker yet
    put('.tmp/nature/dl/grass/color.png', png(3, 3, 4)); //           somebody else's texture
    put('.tmp/trees/dl_src/bark.png', png(3, 3, 5));
    put('.tmp/qa/run/dist/textures/wall.png', png(3, 3, 6)); //       a copy of the built game
    pass();
    expect(captures()).toHaveLength(before);
    put('.tmp/landmarks/half.png', png(64, 64, 3));
    pass();
    expect(captures()).toHaveLength(before + 1);
    expect(isReference('.tmp/refs/x.png')).toBe(true);
    expect(isReference('.tmp/app/first.png')).toBe(false);
  });

  it('stops copying at the cap, says so, deletes nothing, and goes on when there is room again', () => {
    const before = captures();
    put('.tmp/app/late.png', png(20, 20, 9));
    pass('--cap-gb', '0.0000001');
    expect(captures()).toEqual(before);
    expect(readFileSync(join(root, 'making-of/raw/log.jsonl'), 'utf8')).toMatch(/"warning":"[^"]*no more pictures/);
    for (const r of before) expect(statSync(join(root, 'making-of/raw', r.file)).size).toBe(r.bytes);
    pass();
    expect(captures()).toHaveLength(before.length + 1);
    expect(pass('--cap-gb', 'lots').status).toBe(2);
  });

  it('snapshots the source without changing one byte of the project\'s own .git', () => {
    const head = git('rev-parse', 'HEAD');
    const before = gitState();
    put('src/app/new.ts', 'export {};\n');
    expect(pass().status).toBe(0);
    expect(gitState()).toEqual(before);
    expect(git('rev-parse', 'HEAD')).toBe(head);
    const tree = shadow('ls-tree', '-r', '--name-only', 'HEAD').split('\n');
    expect(tree).toContain('src/app/new.ts');
    expect(tree.filter((p) => /^(refs|\.tmp|making-of|shots|\.git)\//.test(p))).toEqual([]);
    expect(shadow('show', 'HEAD:src/app/main.ts')).toContain('b = 3');
    expect(shadow('log', '--format=%an %ae %cn %ce').split('\n').every((l) => l === 'recorder recorder@localhost recorder recorder@localhost')).toBe(true);
  });

  it('keeps references out of the snapshots even if .gitignore loses its lines', () => {
    put('.gitignore', '!refs/\n');
    pass();
    const tree = shadow('ls-tree', '-r', '--name-only', 'HEAD').split('\n');
    expect(tree).toContain('.gitignore');
    expect(tree.filter((p) => /^(refs|\.tmp|making-of|node_modules|\.git)\//.test(p))).toEqual([]);
    expect(shadow('log', '--all', '--format=', '--name-only').includes('refs/')).toBe(false);
  });

  it('writes one row of numbers per pass', () => {
    const rows = readFileSync(join(root, 'making-of/raw/metrics.csv'), 'utf8').trim().split('\n');
    const last = (name) => rows.at(-1).split(',')[rows[0].split(',').indexOf(name)];
    expect(rows.length).toBeGreaterThan(4);
    expect(last('app_shell_code_lines')).toBe('3');
    put('tools/making-of/x.mjs', '1;\n2;\n');
    pass();
    const after = readFileSync(join(root, 'making-of/raw/metrics.csv'), 'utf8').trim().split('\n');
    expect(after.at(-1).split(',')[after[0].split(',').indexOf('recorder_code_lines')]).toBe('2');
  });

  it('knows which track owns a file, including wildcards in the table', () => {
    const own = owners({ tower: ['blender/landmarks/tower_hall/', 'public/models/landmarks/tower_hall*'], others: ['blender/landmarks/<name>/', 'public/models/landmarks/<name>*'], data: ['data/'], light: ['data/raw/backdrop_*', 'vite.config.ts'] });
    expect(['blender/landmarks/tower_hall/a.py', 'blender/landmarks/statue/a.py', 'public/models/landmarks/tower_hall_lod1.glb', 'public/models/landmarks/statue.glb', 'data/raw/x.json', 'data/raw/backdrop_y.json', 'vite.config.ts', 'README.md'].map(own))
      .toEqual(['tower', 'others', 'tower', 'others', 'data', 'light', 'light', 'other']);
    const repo = readTracks(join(dirname(watch), '..', '..'));
    expect(owners(repo)('tools/making-of/watch.mjs')).toBe('recorder');
  });

  it('reads picture sizes from the file header', () => expect(pixelSize(png(12, 34, 5))).toEqual([12, 34]));
});
