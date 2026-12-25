// A moment of the build, taken back out of the shadow history into a scratch folder, where it can be run again.
// It lives inside the repository's .tmp/, so it finds today's node_modules by itself: no links to clean up afterwards.
import { spawnSync } from 'node:child_process';
import { cpSync, createReadStream, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { join, normalize } from 'node:path';

const git = (root, args, opts = {}) => {
  const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^GIT_/i.test(k)));
  const r = spawnSync('git', [`--git-dir=${join(root, 'making-of/raw/history.git')}`, ...args], { env, encoding: 'utf8', windowsHide: true, maxBuffer: 1 << 28, ...opts });
  if (r.status !== 0) throw new Error(`git ${args[0]}: ${String(r.stderr).trim()}`);
  return r.stdout;
};

const pad = (n) => String(n).padStart(2, '0');
const local = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;

/** Every snapshot, newest first: { commit, time: "2026-12-24 20:16:31" }. */
export function snapshots(root) {
  return git(root, ['log', '--format=%H %ct']).trim().split('\n').map((l) => { const [commit, t] = l.split(' '); return { commit, time: local(new Date(Number(t) * 1000)) }; });
}

/** The snapshot named by a commit prefix, or the last one at or before "20:24", "2026-12-24 20:24". Default: the newest. */
export function find(root, at) {
  const all = snapshots(root);
  if (!at) return all[0];
  if (/^[0-9a-f]{6,40}$/.test(at)) return all.find((s) => s.commit.startsWith(at));
  const when = (/^\d{1,2}:\d{2}/.test(at) ? `${local(new Date()).slice(0, 10)} ${at.padStart(5, '0')}` : at).padEnd(19, ':59');
  return all.find((s) => s.time <= when);
}

/** Unpack a snapshot. The recorder's own page and cameras are today's, so every moment is photographed the same way. */
export function unpack(root, commit) {
  const base = join(root, '.tmp/making-of/moment');
  const dir = join(base, commit.slice(0, 10));
  mkdirSync(base, { recursive: true });
  for (const old of readdirSync(base)) if (old !== commit.slice(0, 10)) { try { rmSync(join(base, old), { recursive: true, force: true }); } catch { /* still open somewhere: next time */ } }
  if (!existsSync(join(dir, 'index.html'))) {
    mkdirSync(dir, { recursive: true });
    const tar = join(base, 'moment.tar');
    git(root, ['archive', '--format=tar', '-o', tar, commit]);
    // Windows' own tar by its full path: Git Bash has another one that reads "C:" as a computer name.
    const exe = process.platform === 'win32' ? join(process.env.SystemRoot ?? 'C:/Windows', 'System32/tar.exe') : 'tar';
    const r = spawnSync(exe, ['-xf', tar, '-C', dir], { encoding: 'utf8', windowsHide: true });
    if (r.status !== 0) throw new Error(`tar: ${r.stderr}`);
    rmSync(tar, { force: true });
  }
  cpSync(join(root, 'labs/making-of'), join(dir, 'labs/making-of'), { recursive: true });
  cpSync(join(root, 'tools/making-of/views.json'), join(dir, 'tools/making-of/views.json'), { recursive: true });
  return dir;
}

/** The first thing the bundler complained about, in one line. */
function firstError(text, dir) {
  // eslint-disable-next-line no-control-regex
  const lines = text.replace(/\x1b\[[0-9;]*m/g, '').replaceAll(dir + '\\', '').replaceAll(dir.replace(/\\/g, '/') + '/', '').split('\n').map((l) => l.trim());
  const from = lines.findIndex((l) => /^Build failed with/.test(l));
  const said = lines.slice(from + 1).filter((l) => l && !/^(at |error during build|.? ?Build failed)/.test(l));
  const end = said.findIndex((l) => /^[\u2500-\u257f]/.test(l));
  return (said.slice(0, end < 0 ? 2 : Math.min(end, 2)).join(' ') || 'the build failed').slice(0, 300);
}

/** Build the moment into `<dir>/.site`: the game as a visitor would get it, plus making-of.js. Needs no graphics card. -> '' or why it can't run. */
export function build(root, dir) {
  if (!existsSync(join(dir, 'index.html')) || !existsSync(join(dir, 'vite.config.ts'))) return 'there was no app yet';
  const r = spawnSync(process.execPath, [join(root, 'node_modules/vite/bin/vite.js'), 'build', '--config', 'labs/making-of/vite.config.ts', '--logLevel', 'error'], {
    cwd: dir, encoding: 'utf8', windowsHide: true, timeout: 180_000, env: { ...process.env, RECORDER_OUT: join(dir, '.site') },
  });
  return r.status === 0 ? '' : firstError(`${r.stderr}\n${r.stdout}`, dir);
}

const TYPES = {
  html: 'text/html; charset=utf-8', js: 'text/javascript', mjs: 'text/javascript', css: 'text/css', json: 'application/json', wasm: 'application/wasm',
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', avif: 'image/avif', svg: 'image/svg+xml', ktx2: 'image/ktx2',
  glb: 'model/gltf-binary', gltf: 'model/gltf+json', woff2: 'font/woff2', mp3: 'audio/mpeg', ogg: 'audio/ogg', wav: 'audio/wav',
};

/** Serve a built moment from inside this process, on this machine only, until close(). */
export async function serve(root, dir, port = 0) {
  const decoders = join(root, 'node_modules/three/examples/jsm/libs');
  const places = [[/^/, join(dir, '.site')], [/^/, join(dir, 'public')], [/^decoders\/draco\//, join(decoders, 'draco/gltf')], [/^decoders\/basis\//, join(decoders, 'basis')]];
  const server = createServer((req, res) => {
    const path = normalize(decodeURIComponent((req.url ?? '/').split('?')[0]).replace(/\/$/, '/index.html').slice(1)).replace(/\\/g, '/');
    if (path.startsWith('..')) { res.writeHead(403).end(); return; }
    for (const [prefix, folder] of places) {
      if (!prefix.test(path)) continue;
      const file = join(folder, path.replace(prefix, ''));
      if (!existsSync(file) || !statSync(file).isFile()) continue;
      res.writeHead(200, { 'Content-Type': TYPES[file.split('.').pop().toLowerCase()] ?? 'application/octet-stream', 'Content-Length': statSync(file).size, 'Cache-Control': 'no-store' });
      createReadStream(file).pipe(res);
      return;
    }
    res.writeHead(404).end();
  });
  await new Promise((ok, no) => server.once('error', no).listen(port, '127.0.0.1', ok));
  return { url: `http://127.0.0.1:${server.address().port}/`, close: () => new Promise((ok) => { server.close(ok); server.closeAllConnections(); }) };
}

/** Ground height at (x, z) from the moment's own terrain files, 0 if it has none. */
export function groundReader(dir) {
  try {
    const m = JSON.parse(readFileSync(join(dir, 'public/data/terrain.json'), 'utf8'));
    const b = readFileSync(join(dir, 'public/data/terrain.bin'));
    const h = new Float32Array(b.buffer, b.byteOffset, m.width * m.depth);
    return (x, z) => {
      const fx = Math.min(m.width - 1.001, Math.max(0, (x - m.minX) / m.cell)), fz = Math.min(m.depth - 1.001, Math.max(0, (z - m.minZ) / m.cell));
      const ix = Math.floor(fx), iz = Math.floor(fz), tx = fx - ix, tz = fz - iz, at = (i, j) => h[j * m.width + i];
      return (at(ix, iz) * (1 - tx) + at(ix + 1, iz) * tx) * (1 - tz) + (at(ix, iz + 1) * (1 - tx) + at(ix + 1, iz + 1) * tx) * tz;
    };
  } catch { return () => 0; }
}
