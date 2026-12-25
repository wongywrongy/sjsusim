/**
 * How the nature systems reach files under public/ and the shell's extras, without importing the app shell.
 *
 * The shell's context has `assets` (what exists, with sizes) and `track()` (loads that screenshots wait for).
 * A bare GameContext has neither, so both are optional here and every caller keeps working on plain fetch.
 * Every file a nature system downloads is recorded in `downloads`, which is where the download numbers come from.
 */
import type { GameContext, QualityLevel } from '../../shared/types';

interface AssetSource {
  has(path: string): boolean;
  size(path: string): number;
  url(path: string): string;
}

/** Bytes downloaded per path (relative to public/), by the nature systems only. */
export const downloads = new Map<string, number>();

export function downloadBytes(prefix = ''): number {
  let n = 0;
  for (const [path, bytes] of downloads) if (path.startsWith(prefix)) n += bytes;
  return n;
}

const assetsOf = (ctx: GameContext): AssetSource | null => {
  const a = (ctx as { assets?: Partial<AssetSource> }).assets;
  return a && typeof a.has === 'function' && typeof a.url === 'function' && typeof a.size === 'function' ? (a as AssetSource) : null;
};

/** False only when the shell's index says the file is not there. */
export function hasFile(ctx: GameContext, path: string): boolean {
  const a = assetsOf(ctx);
  return a ? a.has(path) : true;
}

/** Bytes of a file as the shell's index has it; null when there is no index or the file is not in it. */
export function fileSize(ctx: GameContext, path: string): number | null {
  const a = assetsOf(ctx);
  return a && a.has(path) ? a.size(path) : null;
}

export function fileUrl(ctx: GameContext, path: string): string {
  const a = assetsOf(ctx);
  return a ? a.url(path) : `${import.meta.env.BASE_URL}${path.replace(/^\.?\/+/, '')}`;
}

/** Wrap a load so `window.__ready` (and so every screenshot) waits for it. */
export function track<T>(ctx: GameContext, load: Promise<T>): Promise<T> {
  const t = (ctx as { track?: <U>(p: Promise<U>) => Promise<U> }).track;
  return typeof t === 'function' ? (t.call(ctx, load) as Promise<T>) : load;
}

async function get(ctx: GameContext, path: string): Promise<Response> {
  const res = await fetch(fileUrl(ctx, path));
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
  return res;
}

export async function fetchJson<T>(ctx: GameContext, path: string): Promise<T> {
  const text = await (await get(ctx, path)).text();
  downloads.set(path, assetsOf(ctx)?.size(path) || text.length);
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new Error(`${path}: not valid JSON`);
  }
}

export async function fetchBuffer(ctx: GameContext, path: string): Promise<ArrayBuffer> {
  const buf = await (await get(ctx, path)).arrayBuffer();
  downloads.set(path, buf.byteLength);
  return buf;
}

export async function fetchBlob(ctx: GameContext, path: string): Promise<Blob> {
  const blob = await (await get(ctx, path)).blob();
  downloads.set(path, blob.size);
  return blob;
}

/** A JSON array that may be missing: [] and no request when the index says so, [] and a warning when it is broken. */
export async function fetchList<T>(ctx: GameContext, path: string, who: string): Promise<T[]> {
  if (!hasFile(ctx, path)) return [];
  try {
    const json = await fetchJson<T[]>(ctx, path);
    if (!Array.isArray(json)) throw new Error('expected a JSON array');
    return json;
  } catch (e) {
    console.warn(`[${who}] ${path} skipped: ${(e as Error).message}`);
    return [];
  }
}

/** Anisotropy for the level; the shell's own number when it is there. */
export function anisotropyOf(ctx: GameContext): number {
  const s = (ctx as { settings?: { anisotropy?: number } }).settings;
  const fallback: Record<QualityLevel, number> = { low: 2, medium: 4, high: 8 };
  return Math.min(ctx.renderer.capabilities.getMaxAnisotropy(), s?.anisotropy ?? fallback[ctx.quality]);
}
