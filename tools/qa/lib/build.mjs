// Build the game into a folder of our own. Never `npm run build`: that empties dist/, which belongs to the lead.
import { spawn } from 'node:child_process';
import { existsSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { gzipSync } from 'node:zlib';
import { readFileSync } from 'node:fs';
import { root } from './gpu.mjs';

/** Run a command and collect what it says. Never throws: { code, ms, text }. */
export function run(command, args, { cwd = root, env = {}, timeout = 180_000, onLine } = {}) {
  return new Promise((done) => {
    const t0 = Date.now();
    let text = '';
    let timedOut = false;
    const child = spawn(command, args, { cwd, env: { ...process.env, NO_COLOR: '1', FORCE_COLOR: '0', PYTHONUTF8: '1', ...env }, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
    const timer = setTimeout(() => {
      timedOut = true;
      // On Windows, kill() leaves grandchildren (browsers) running; taskkill takes the whole tree.
      if (process.platform === 'win32') spawn('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' });
      else child.kill('SIGKILL');
    }, timeout);
    for (const s of [child.stdout, child.stderr]) s.setEncoding('utf8').on('data', (d) => { text += d; onLine?.(d); });
    child.once('error', (e) => { clearTimeout(timer); done({ code: 127, ms: Date.now() - t0, text: text + e.message, timedOut }); });
    child.once('close', (code) => { clearTimeout(timer); done({ code: timedOut ? 124 : code ?? 1, ms: Date.now() - t0, text, timedOut }); });
  });
}

/** Production build of the current sources and public/ (or `pub`) into `dir`. Returns run()'s result. */
export const buildSite = (dir, { pub } = {}) => run(process.execPath, [join(root, 'node_modules/vite/bin/vite.js'), 'build', '--outDir', dir, '--emptyOutDir'], { env: pub ? { PUBLIC_DIR: pub } : {} });

/** Every file under a folder with its size: [{ path, bytes }], paths with forward slashes. */
export function filesUnder(dir) {
  const out = [];
  const walk = (d) => {
    if (!existsSync(d)) return;
    for (const e of readdirSync(d, { withFileTypes: true })) {
      const f = join(d, e.name);
      if (e.isDirectory()) walk(f);
      else out.push({ path: relative(dir, f).replace(/\\/g, '/'), bytes: statSync(f).size });
    }
  };
  walk(dir);
  return out;
}

/** What a file costs on the wire: text is sent gzipped by any normal host, the rest as it is. */
export function wireBytes(dir, path) {
  const f = join(dir, path);
  if (!existsSync(f) || !statSync(f).isFile()) return 0;
  return /\.(html|js|mjs|css|json|svg|txt|webmanifest)$/i.test(path) ? gzipSync(readFileSync(f)).length : statSync(f).size;
}
