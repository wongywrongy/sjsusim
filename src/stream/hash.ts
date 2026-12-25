/**
 * Small, stable hashes. Pure TypeScript: the tile builder (Node) and the game (browser) must agree on every bit.
 */
import type { BuildingEntry } from '../../shared/types';

/** FNV-1a, 32 bit, over the character codes. */
export function fnv1a(text: string, seed = 0x811c9dc5): number {
  let h = seed >>> 0;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 0x01000193);
  return h >>> 0;
}

export function fnv1aBytes(bytes: Uint8Array, seed = 0x811c9dc5): number {
  let h = seed >>> 0;
  for (let i = 0; i < bytes.length; i++) h = Math.imul(h ^ bytes[i]!, 0x01000193);
  return h >>> 0;
}

export const hex8 = (h: number): string => (h >>> 0).toString(16).padStart(8, '0');

/** A stable number in [0, 1) from a string. */
export const hash01 = (text: string): number => fnv1a(text) / 4294967296;

/** Entry fields that cannot change what the facade kit draws. Everything else counts, so a new field is safe by default. */
const NOT_GEOMETRY = new Set(['model', 'interior', 'sources', 'qa', 'collision', 'heightSource']);

/**
 * Fingerprint of a manifest entry as far as its generated shape goes. The tile index stores one per building; the game
 * compares them with the live manifest and rebuilds a building that changed since the tiles were made.
 */
export function signature(e: BuildingEntry): string {
  let h = 0x811c9dc5;
  const record = e as unknown as Record<string, unknown>;
  for (const key of Object.keys(record).sort()) {
    if (NOT_GEOMETRY.has(key) || record[key] === undefined) continue;
    h = fnv1a(`${key}=${JSON.stringify(record[key])};`, h);
  }
  return hex8(h);
}
