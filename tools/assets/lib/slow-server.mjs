// A static server that sends like a real host behind a slow line. Throttling here, not in Chrome, so workers and every
// other kind of request are slowed too, and all of them share the one line.
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { extname, join, normalize, sep } from 'node:path';
import { gzipSync } from 'node:zlib';

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.wasm': 'application/wasm',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.ktx2': 'image/ktx2', '.glb': 'model/gltf-binary', '.bin': 'application/octet-stream', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.m4a': 'audio/mp4', '.webm': 'audio/webm', '.woff2': 'font/woff2',
};
/** What static hosts compress by themselves. */
const TEXT = new Set(['.html', '.js', '.css', '.json', '.svg', '.wasm']);

/** The rules a host should have (README, "Returning players"): what carries a hash in its URL stays for good, the rest is asked for again. */
const FOREVER = /^(assets|data|models|textures)\//;

/** Until the socket takes more, or is gone. */
const room = (res) =>
  new Promise((done) => {
    const go = () => {
      res.off('drain', go).off('close', go);
      done();
    };
    res.on('drain', go).on('close', go);
  });

/**
 * One line of `mbps` megabits a second for everything together, each answer starting `latency` ms after its request.
 * `line.mbps` may be changed at any time; 0 is unlimited. `log` gets { path, status, raw, sent, start, end, plain } in ms since
 * the epoch (plain: a file that may be kept for good, but its URL carries no hash); `pieces` gets every [time, bytes] put on the line.
 */
export async function slowServer(dir, line) {
  const log = [];
  const pieces = [];
  const cache = new Map();
  /** When the line is free again. Every piece books its place behind the ones before it. */
  let free = 0;
  const book = (bytes) => {
    const now = performance.now();
    // Timers here are up to 16 ms late. What the line could have sent meanwhile is made up for, up to 30 ms of it.
    free = Math.max(free, now - 30) + (line.mbps > 0 ? bytes / (line.mbps * 125) : 0);
    return free - now;
  };
  const wait = (ms) => (ms > 0 ? new Promise((r) => setTimeout(r, ms)) : null);

  const server = createServer(async (req, res) => {
    const start = Date.now();
    const path = decodeURIComponent((req.url ?? '/').split('?')[0]).replace(/^\/+/, '') || 'index.html';
    const file = normalize(join(dir, path));
    const forever = FOREVER.test(path);
    const entry = { path, status: 200, raw: 0, sent: 0, start, end: 0, plain: forever && !path.startsWith('assets/') && !/\?v=\w/.test(req.url) };
    log.push(entry);
    try {
      if (line.mbps > 0) await wait(line.latency);
      if (!file.startsWith(normalize(dir) + sep) || !existsSync(file) || !statSync(file).isFile()) {
        entry.status = 404;
        res.writeHead(404).end();
        return;
      }
      const ext = extname(file).toLowerCase();
      let body = cache.get(file);
      if (!body) {
        const raw = readFileSync(file);
        body = { raw: raw.length, tag: `"${createHash('sha1').update(raw).digest('hex').slice(0, 16)}"`, zip: TEXT.has(ext), data: TEXT.has(ext) ? gzipSync(raw, { level: 6 }) : raw };
        if (body.zip) cache.set(file, body);
      }
      entry.raw = body.raw;
      const { data } = body;
      const keep = { ETag: body.tag, 'Cache-Control': forever ? 'public, max-age=31536000, immutable' : 'no-cache' };
      if (req.headers['if-none-match'] === body.tag) {
        entry.status = 304;
        res.writeHead(304, keep).end();
        return;
      }
      res.writeHead(200, { 'Content-Type': TYPES[ext] ?? 'application/octet-stream', 'Content-Length': data.length, ...keep, ...(body.zip ? { 'Content-Encoding': 'gzip' } : {}) });
      for (let at = 0; at < data.length && !res.destroyed; at += 16_384) {
        const piece = data.subarray(at, at + 16_384);
        await wait(book(piece.length + 40)); // 40: headers of the packets that carry it, roughly
        pieces.push([Date.now(), piece.length]);
        entry.sent += piece.length;
        if (!res.write(piece)) await room(res);
      }
      res.end();
    } catch (e) {
      entry.status = 500;
      res.destroy(e);
    } finally {
      entry.end = Date.now();
    }
  });
  await new Promise((ok, no) => server.once('error', no).listen(0, '127.0.0.1', ok));
  return {
    url: `http://127.0.0.1:${server.address().port}/`,
    log,
    pieces,
    close: () => new Promise((r) => (server.close(r), server.closeAllConnections())),
  };
}

/** The most that went over the line in any full second, in Mbps. */
export function fastestSecond(pieces) {
  let best = 0;
  let sum = 0;
  let from = 0;
  for (const [t, bytes] of pieces) {
    sum += bytes;
    while (pieces[from][0] <= t - 1000) sum -= pieces[from++][1];
    best = Math.max(best, sum);
  }
  return (best * 8) / 1e6;
}
