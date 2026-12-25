// A small static file server for a finished build, so the QA run tests one fixed snapshot of the site and doesn't
// depend on the shared dev server. Lives inside the tool that starts it, on a free port; close() stops it.
import { createReadStream, existsSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { extname, join, normalize, sep } from 'node:path';

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.webp': 'image/webp', '.avif': 'image/avif', '.ico': 'image/x-icon', '.wasm': 'application/wasm', '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json', '.ktx2': 'image/ktx2', '.hdr': 'application/octet-stream', '.bin': 'application/octet-stream',
  '.woff2': 'font/woff2', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.m4a': 'audio/mp4', '.wav': 'audio/wav', '.webmanifest': 'application/manifest+json',
};

/** Serve `dir`. Returns { url: 'http://127.0.0.1:PORT', close(), requests } (requests: path -> bytes sent). */
export async function serve(dir) {
  const requests = new Map();
  const server = createServer((req, res) => {
    const path = decodeURIComponent((req.url ?? '/').split('?')[0]);
    let file = normalize(join(dir, path));
    if (file !== normalize(dir) && !file.startsWith(normalize(dir).replace(/[\\/]$/, '') + sep)) return void res.writeHead(403).end();
    if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
    if (!existsSync(file)) return void res.writeHead(404, { 'Content-Type': 'text/plain' }).end('not found');
    const size = statSync(file).size;
    requests.set(path, size);
    const range = /^bytes=(\d+)-(\d*)$/.exec(req.headers.range ?? '');
    const head = { 'Content-Type': TYPES[extname(file).toLowerCase()] ?? 'application/octet-stream', 'Cache-Control': 'no-store', 'Accept-Ranges': 'bytes' };
    if (range) {
      const from = Number(range[1]);
      const to = range[2] ? Math.min(size - 1, Number(range[2])) : size - 1;
      res.writeHead(206, { ...head, 'Content-Range': `bytes ${from}-${to}/${size}`, 'Content-Length': to - from + 1 });
      return void createReadStream(file, { start: from, end: to }).pipe(res);
    }
    res.writeHead(200, { ...head, 'Content-Length': size });
    createReadStream(file).pipe(res);
  });
  await new Promise((ok, fail) => server.once('error', fail).listen(0, '127.0.0.1', ok));
  return { url: `http://127.0.0.1:${server.address().port}`, requests, close: () => new Promise((r) => { server.closeAllConnections?.(); server.close(() => r()); }) };
}

/** The running game a part should look at: its own server for --site DIR, or whatever answers at --url. */
export async function openSite(o) {
  if (o.site) process.env.SJSU_NO_SERVER = '1'; // the GPU lock then doesn't start the shared dev server for us
  return o.site ? serve(o.site) : { url: o.url, requests: new Map(), close: async () => {} };
}
