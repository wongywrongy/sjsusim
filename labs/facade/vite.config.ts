// Stand-alone dev server for the facade lab:  npx vite --config labs/facade/vite.config.ts
// then open http://127.0.0.1:5174/labs/facade/
//
// The shared dev server (see CLAUDE.md) serves the same page at /labs/facade/; this file is only
// for running the lab on its own. Root is the repo root so the lab reads public/ and src/ in place.
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');

export default defineConfig({
  root,
  appType: 'mpa',
  publicDir: resolve(root, 'public'),
  cacheDir: resolve(root, '.tmp/facade/vite'),
  server: {
    host: '127.0.0.1',
    port: 5174,
    strictPort: true,
    watch: { ignored: ['**/refs/**', '**/data/**', '**/.venv/**', '**/.tmp/**', '**/dist/**', '**/blender/**', '**/making-of/**'] },
  },
});
