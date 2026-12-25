/**
 * The files the streets are made from, each fetched once however many systems ask (the ground asks too).
 * Works with the app shell's context and with a bare GameContext.
 */
import type { AreaFeature, GameContext, PathFeature, RoadGraph, WalkGraph } from '../../shared/types';

interface AssetSource {
  has(path: string): boolean;
  url(path: string): string;
}

const cache = new Map<string, Promise<unknown>>();

export function hasFile(ctx: GameContext, path: string): boolean {
  const a = (ctx as { assets?: AssetSource }).assets;
  return a ? a.has(path) : true;
}

export function fileUrl(ctx: GameContext, path: string): string {
  const a = (ctx as { assets?: AssetSource }).assets;
  return a ? a.url(path) : `${import.meta.env.BASE_URL}${path}`;
}

function json<T>(ctx: GameContext, path: string): Promise<T> {
  let p = cache.get(path) as Promise<T> | undefined;
  if (!p) {
    p = (async () => {
      if (!hasFile(ctx, path)) throw new Error(`${path} is not there`);
      const res = await fetch(fileUrl(ctx, path));
      if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
      return (await res.json()) as T;
    })();
    cache.set(path, p);
    p.catch(() => cache.delete(path));
  }
  return p;
}

export const loadRoads = (ctx: GameContext): Promise<RoadGraph> => json(ctx, 'data/nav/roads.json');
export const loadWalk = (ctx: GameContext): Promise<WalkGraph> => json(ctx, 'data/nav/walk.json');
export const loadPaths = (ctx: GameContext): Promise<PathFeature[]> => json(ctx, 'data/paths.json');

export const loadPoints = (ctx: GameContext): Promise<{ id: string; kind: string; x: number; z: number }[]> => json(ctx, 'data/points.json');
export const loadExits = (ctx: GameContext): Promise<{ name: string; side: string; width: number; x: number; z: number }[]> =>
  json<{ exits?: { name: string; side: string; width: number; x: number; z: number }[] }>(ctx, 'data/backdrop/backdrop.json').then((b) => b.exits ?? []);
export const loadAreas = (ctx: GameContext): Promise<AreaFeature[]> => json(ctx, 'data/areas.json');

/** Wrap a load so `window.__ready` (and so every screenshot) waits for it. */
export function track<T>(ctx: GameContext, load: Promise<T>): Promise<T> {
  const t = (ctx as { track?: <U>(p: Promise<U>) => Promise<U> }).track;
  return typeof t === 'function' ? (t.call(ctx, load) as Promise<T>) : load;
}
