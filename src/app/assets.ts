/**
 * What exists under public/, and fetching it.
 *
 * `asset-index.json` (written by vite.config.ts, live in dev and at build time) lists every file under public/ with
 * its size. The app asks the index before it asks the network, so a missing data file or GLB is a warning and a
 * fallback, never a 404 in the console.
 */

import { readVersions } from './versions';

const BASE = import.meta.env.BASE_URL;

/** How long the text of a JSON file is kept for others who ask for the same file. */
const SHARE_MS = 120_000;

export class Assets {
  private readonly texts = new Map<string, Promise<string>>();
  private readonly index: Record<string, number>;
  private readonly versions: Map<string, string> | null;
  /** False if the index itself could not be read (then nothing is assumed to exist). */
  readonly indexed: boolean;
  private loaded = 0;
  private planned = 0;
  onProgress: ((fraction: number, label: string) => void) | null = null;
  /** Resolves when the player can walk. Downloads that only refine the picture wait for it. Unset: nobody will say so. */
  walking?: Promise<void>;

  private constructor(index: Record<string, number> | null, versions: Map<string, string> | null = null) {
    this.index = index ?? {};
    this.versions = versions;
    this.indexed = index !== null;
  }

  static async load(): Promise<Assets> {
    try {
      const get = async (name: string): Promise<string> => {
        const res = await fetch(`${BASE}${name}`, { cache: 'no-cache' });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.text();
      };
      // Without the hashes everything still works; the browser only asks more often whether a file has changed.
      const hashes = get('asset-hashes.json').then((t): unknown => JSON.parse(t)).catch(() => null);
      const text = await get('asset-index.json');
      const json: unknown = JSON.parse(text);
      if (!json || typeof json !== 'object' || Array.isArray(json)) throw new Error('not an object');
      return new Assets(json as Record<string, number>, readVersions(text, Object.keys(json), await hashes));
    } catch (e) {
      console.warn(`[app] asset-index.json is not available (${(e as Error).message}); running without campus data.`);
      return new Assets(null);
    }
  }

  static empty(): Assets {
    return new Assets({});
  }

  /** Make `walking` wait. Call what this returns when the player can walk. */
  hold(): () => void {
    let walk!: () => void;
    this.walking = new Promise((resolve) => (walk = resolve));
    return walk;
  }

  /** Path relative to public/, e.g. "data/manifest.json". */
  has(path: string): boolean {
    return Object.prototype.hasOwnProperty.call(this.index, clean(path));
  }

  size(path: string): number {
    return this.index[clean(path)] ?? 0;
  }

  /** With the file's content hash, so a changed file is never taken from the browser's cache. */
  url(path: string): string {
    const p = clean(path);
    const v = this.versions?.get(p);
    return v ? `${BASE}${p}?v=${v}` : BASE + p;
  }

  /** The same for a URL that somebody put together: `${BASE_URL}textures/x.jpg`. Leaves every other URL alone. */
  stamp(url: string): string {
    return url.startsWith(BASE) ? this.url(url.slice(BASE.length)) : url;
  }

  /** Every indexed path under a folder, e.g. list("models/"). */
  list(prefix: string): string[] {
    return Object.keys(this.index).filter((p) => p.startsWith(prefix));
  }

  /** Tell the loading bar how many bytes are coming. */
  plan(paths: string[]): void {
    for (const p of paths) this.planned += this.size(p);
  }

  /**
   * A JSON file. Callers that ask here for the same file within two minutes share one request; each gets its own parsed
   * copy, so nobody sees another's changes. (A track that fetches by itself is helped only by the browser's cache.)
   */
  async json<T>(path: string): Promise<T> {
    const text = await this.text(path);
    try {
      return JSON.parse(text) as T;
    } catch {
      throw new Error(`${path}: not valid JSON (starts with "${text.slice(0, 30).replace(/\s+/g, ' ')}")`);
    }
  }

  private text(path: string): Promise<string> {
    const key = clean(path);
    const going = this.texts.get(key);
    if (going) return going;
    const load = (async () => {
      const res = await fetch(this.url(path));
      if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
      const text = await res.text();
      this.advance(this.size(path), path);
      return text;
    })();
    this.texts.set(key, load);
    const forget = () => void (this.texts.get(key) === load && this.texts.delete(key));
    // A failed load is forgotten at once, so the next caller tries again.
    load.then(() => setTimeout(forget, SHARE_MS), forget);
    return load;
  }

  async buffer(path: string): Promise<ArrayBuffer> {
    const res = await fetch(this.url(path));
    if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
    const reader = res.body?.getReader();
    if (!reader) {
      const buf = await res.arrayBuffer();
      this.advance(buf.byteLength, path);
      return buf;
    }
    const chunks: Uint8Array[] = [];
    let total = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      chunks.push(value);
      total += value.byteLength;
      this.advance(value.byteLength, path);
    }
    const out = new Uint8Array(total);
    let offset = 0;
    for (const c of chunks) {
      out.set(c, offset);
      offset += c.byteLength;
    }
    return out.buffer;
  }

  private advance(bytes: number, label: string): void {
    this.loaded += bytes;
    this.onProgress?.(this.planned > 0 ? Math.min(1, this.loaded / this.planned) : 1, label);
  }
}

function clean(path: string): string {
  return path.replace(/^\.?\/+/, '');
}
