// Vite + Vitest config for the whole repo. App-shell-owned.
//
//   The lead runs the one shared dev server (npx vite --port 45170): game at http://127.0.0.1:45170/, lab pages at
//   /labs/<track>/. In the swarm, use that one and don't start another.
//   npm run dev            the same on port 5173, for working alone (strict port: it fails if 5173 is taken)
//   npm run build          game only, into dist/, then the refs/ leak check
//   LABS=1 npm run build   also builds every labs/<track>/index.html
//   PUBLIC_DIR=some/folder with any of the above: use another folder as public/ (a test world)
//   Each port has its own dependency cache (node_modules/.vite-<port>), so two servers never fight over one.
//
// Three things the app relies on that this file provides, in dev and in the build:
//   /asset-index.json   { "data/manifest.json": 123456, ... }  every file under public/ with its size in bytes.
//                       The app reads it to learn what exists, so a missing data file or GLB never causes a 404.
//   /asset-hashes.json  a short hash of every one of those files. The app puts it into the URL (?v=...), so a host may
//                       let browsers keep files for good (tools/assets/README.md, "Returning players"). Empty in dev.
//   <!--app-shell-->    in an HTML page is replaced by src/ui/shell.html (canvas, loading screen, credits), so the
//                       loading screen is in the page before any script arrives. Pages without it get it from script.
// Draco and Basis (KTX2) decoders need nothing here: three's loaders carry their own file URLs and Vite follows them.
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { Plugin } from 'vite';
import { defineConfig } from 'vitest/config';
import { textHash } from './src/app/versions.ts';

const root = dirname(fileURLToPath(import.meta.url));
const publicDir = resolve(root, process.env.PUBLIC_DIR || 'public');

// ---------- ports and caches: several agents run Vite at once ----------

function cliPort(): number {
  const argv = process.argv;
  for (let i = 0; i < argv.length; i++) {
    const m = /^--port(?:=(\d+))?$/.exec(argv[i] ?? '');
    if (m) return Number(m[1] ?? argv[i + 1]);
  }
  return Number(process.env.PORT) || 5173;
}
const port = cliPort();
const cacheDir = process.env.VITE_CACHE_DIR ?? (port === 5173 ? 'node_modules/.vite' : `node_modules/.vite-${port}`);

// ---------- file watching ----------

// Big folders at the repo root that no page imports from. Only the ROOT folders: a pattern like "**/data/**" would also
// hide public/data/ from Vite, and Vite then refuses to serve a file that is added there while the server is running.
const NOT_WATCHED = new Set(['refs', 'data', '.venv', '.tmp', 'dist', 'blender', 'shots', 'pipeline', 'making-of', 'docs', 'credits']);
const unix = (p: string) => (process.platform === 'win32' ? p.replace(/\\/g, '/').toLowerCase() : p);
const rootUnix = unix(root) + '/';
const publicUnix = unix(publicDir);

function notWatched(path: string): boolean {
  const p = unix(path);
  if (p === publicUnix || p.startsWith(publicUnix + '/')) return false;
  if (!p.startsWith(rootUnix)) return false;
  return NOT_WATCHED.has(p.slice(rootUnix.length).split('/', 1)[0]!);
}

// ---------- /asset-index.json ----------

function listPublic(): Record<string, number> {
  const out: Record<string, number> = {};
  const walk = (dir: string, prefix: string) => {
    if (!existsSync(dir)) return;
    for (const e of readdirSync(dir, { withFileTypes: true }).sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0))) {
      if (e.isDirectory()) walk(join(dir, e.name), `${prefix}${e.name}/`);
      else if (e.isFile()) out[`${prefix}${e.name}`] = statSync(join(dir, e.name)).size;
    }
  };
  walk(publicDir, '');
  return out;
}

function assetIndex(): Plugin {
  return {
    name: 'sjsu:asset-index',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const path = (req.url ?? '').split('?')[0];
        if (path !== '/asset-index.json' && path !== '/asset-hashes.json') return next();
        res.setHeader('Content-Type', 'application/json');
        res.setHeader('Cache-Control', 'no-store');
        res.end(path === '/asset-index.json' ? JSON.stringify(listPublic()) : '{}');
      });
    },
    generateBundle() {
      const index = listPublic();
      const text = JSON.stringify(index);
      const hashes = Object.keys(index).map((p) => createHash('sha256').update(readFileSync(join(publicDir, p))).digest('hex').slice(0, 8));
      this.emitFile({ type: 'asset', fileName: 'asset-index.json', source: text });
      this.emitFile({ type: 'asset', fileName: 'asset-hashes.json', source: JSON.stringify({ for: textHash(text), hashes: hashes.join('') }) });
    },
  };
}

// ---------- <!--app-shell--> ----------

const SHELL_MARK = '<!--app-shell-->';

function appShell(): Plugin {
  return {
    name: 'sjsu:app-shell',
    transformIndexHtml: {
      order: 'pre',
      handler: (html) => (html.includes(SHELL_MARK) ? html.replace(SHELL_MARK, readFileSync(join(root, 'src/ui/shell.html'), 'utf8')) : html),
    },
  };
}

// ---------- pages ----------

function pages(): Record<string, string> {
  const input: Record<string, string> = { main: resolve(root, 'index.html') };
  const labs = join(root, 'labs');
  if (process.env.LABS === '1' && existsSync(labs)) {
    for (const e of readdirSync(labs, { withFileTypes: true })) {
      const html = join(labs, e.name, 'index.html');
      if (e.isDirectory() && existsSync(html)) input[`labs-${e.name}`] = html;
    }
  }
  return input;
}

export default defineConfig(({ command }) => ({
  root,
  // Relative in the build so dist/ works from any folder (a project page, a zip, a CDN path).
  base: command === 'build' ? './' : '/',
  // No single-page fallback: an unknown URL is a real 404, not index.html pretending to be JSON.
  appType: 'mpa',
  cacheDir,
  publicDir,
  plugins: [assetIndex(), appShell()],
  server: {
    host: '127.0.0.1',
    port,
    strictPort: true,
    watch: { ignored: [notWatched] },
  },
  preview: { host: '127.0.0.1', port: 4173, strictPort: true },
  build: {
    target: 'es2022',
    outDir: 'dist',
    emptyOutDir: true,
    chunkSizeWarningLimit: 1200,
    rolldownOptions: { input: pages() },
  },
  test: {
    environment: 'node',
    include: ['src/**/*.test.ts', 'shared/**/*.test.ts', 'labs/**/*.test.ts', 'tools/**/*.test.{ts,mjs}', 'tests/**/*.test.{ts,mjs}'],
    exclude: ['**/node_modules/**', '**/dist/**', '**/.tmp/**', '**/.venv/**'],
    testTimeout: 30_000,
    // Memory on the build machine is tight and many agents run tests at once.
    maxWorkers: 4,
  },
}));
