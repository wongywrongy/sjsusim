/**
 * Content hashes of the files under public/. The build writes them to `asset-hashes.json`; the app puts them into every
 * URL (`?v=1a2b3c4d`). A changed file gets a new URL, so a browser may keep every file it has for good.
 * Used by vite.config.ts too: no browser code in here.
 */

/** FNV-1a. Tells whether the hashes belong to this index: after a new version goes online, a browser may meet one old and one new file. */
export function textHash(text: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 0x01000193);
  return (h >>> 0).toString(16).padStart(8, '0');
}

/** Path to hash, or null if the hashes do not belong to this index (then URLs stay plain, and the browser asks again). */
export function readVersions(indexText: string, paths: string[], file: unknown): Map<string, string> | null {
  const { for: of, hashes } = (file ?? {}) as { for?: unknown; hashes?: unknown };
  if (typeof hashes !== 'string' || hashes.length !== paths.length * 8 || of !== textHash(indexText)) return null;
  return new Map(paths.map((p, i) => [p, hashes.slice(i * 8, i * 8 + 8)]));
}
