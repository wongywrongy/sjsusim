// What counts as a picture, whether it is finished, and how big it is. No dependencies.

const EXT = /\.(png|jpe?g|webp|gif|avif|bmp|tiff?)$/i;
export const isImage = (name) => EXT.test(name);

/**
 * Reference photos and floor plans belong to other people and never enter the record. A path is a reference if any
 * folder or file name in it contains "ref": refs/, .tmp/refs/, tower_ref.png. This also skips innocent names such as
 * "reflection.png"; the watcher lists what it skipped in watch.log.
 */
export const isReference = (relPath) => relPath.split(/[\\/]/).some((part) => /ref/i.test(part));

/** Material an agent fetched from somewhere (texture packs and their previews), or a copy of the built game. No picture of the build. */
export const isDownload = (relPath) => relPath.split(/[\\/]/).slice(0, -1).some((part) => /^(dl([-_].*)?|downloads?|tex-src|dist)$/i.test(part));

const isPng = (b) => b.length > 24 && b.readUInt32BE(0) === 0x89504e47;
const isJpg = (b) => b.length > 4 && b[0] === 0xff && b[1] === 0xd8;
const isGif = (b) => b.length > 10 && b.toString('latin1', 0, 3) === 'GIF';
const isWebp = (b) => b.length > 30 && b.toString('latin1', 0, 4) === 'RIFF' && b.toString('latin1', 8, 12) === 'WEBP';
const isBmp = (b) => b.length > 26 && b.toString('latin1', 0, 2) === 'BM';

/** Is the marker there, near the end? Some programs add a few bytes after it. */
const endsWith = (b, marker) => { const at = b.lastIndexOf(marker); return at >= 0 && at > b.length - 4096; };

/** False while a picture is still being written: its end marker is not there yet. */
export function isComplete(b) {
  if (isPng(b)) return endsWith(b, 'IEND');
  if (isJpg(b)) return endsWith(b, Buffer.from([0xff, 0xd9]));
  if (isGif(b)) return b[b.length - 1] === 0x3b;
  if (isWebp(b)) return b.readUInt32LE(4) + 8 <= b.length;
  if (isBmp(b)) return b.readUInt32LE(2) <= b.length;
  return b.length > 0;
}

/** [width, height] in pixels, or null for formats this file does not read. */
export function pixelSize(b) {
  if (isPng(b)) return [b.readUInt32BE(16), b.readUInt32BE(20)];
  if (isGif(b)) return [b.readUInt16LE(6), b.readUInt16LE(8)];
  if (isBmp(b)) return [b.readInt32LE(18), Math.abs(b.readInt32LE(22))];
  if (isWebp(b)) {
    const kind = b.toString('latin1', 12, 16);
    if (kind === 'VP8X') return [1 + b.readUIntLE(24, 3), 1 + b.readUIntLE(27, 3)];
    if (kind === 'VP8 ') return [b.readUInt16LE(26) & 0x3fff, b.readUInt16LE(28) & 0x3fff];
    if (kind === 'VP8L') {
      const v = b.readUInt32LE(21);
      return [1 + (v & 0x3fff), 1 + ((v >>> 14) & 0x3fff)];
    }
    return null;
  }
  if (isJpg(b)) {
    for (let i = 2; i + 9 < b.length; ) {
      if (b[i] !== 0xff) { i++; continue; }
      const marker = b[i + 1];
      if (marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc) return [b.readUInt16BE(i + 7), b.readUInt16BE(i + 5)];
      if (marker === 0xff || marker === 0x01 || (marker >= 0xd0 && marker <= 0xd8)) { i += marker === 0xff ? 1 : 2; continue; }
      i += 2 + b.readUInt16BE(i + 2);
    }
  }
  return null;
}
