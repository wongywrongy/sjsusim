// The finished build behind `vite preview`, on a port of its own, so the QA run tests one fixed snapshot of the site the way
// a visitor gets it and doesn't depend on the shared dev server. Lives inside the tool that starts it; close() stops it.
import { existsSync, statSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { root } from './gpu.mjs';

/** Serve `dir`. Returns { url: 'http://127.0.0.1:PORT', close(), requests } (requests: path -> size of the file). */
export async function serve(dir) {
  dir = resolve(dir);
  const { preview } = await import('vite');
  // Port 0: the system picks a free one. Windows reserves whole ranges (4342-4441 on this PC), so a number of our own can fail.
  const server = await preview({ root, logLevel: 'error', build: { outDir: dir }, preview: { host: '127.0.0.1', port: 0, strictPort: false } });
  const requests = new Map();
  server.httpServer.on('request', (req) => {
    const path = decodeURIComponent((req.url ?? '/').split('?')[0]);
    const file = join(dir, path.endsWith('/') ? `${path}index.html` : path);
    if (existsSync(file)) requests.set(path, statSync(file).size);
  });
  const { port } = server.httpServer.address();
  return { url: `http://127.0.0.1:${port}`, requests, close: async () => { server.httpServer.closeAllConnections?.(); await Promise.race([server.close(), new Promise((r) => { setTimeout(r, 3000).unref(); })]); } };
}

/** The running game a part should look at: its own server for --site DIR, or whatever answers at --url. */
export async function openSite(o) {
  if (o.site) process.env.SJSU_NO_SERVER = '1'; // the GPU lock then doesn't start the shared dev server for us
  return o.site ? serve(o.site) : { url: o.url, requests: new Map(), close: async () => {} };
}
