import type { CompressedTexture, Texture, WebGLRenderer } from 'three';

/**
 * Let `old` (every texture that shows this picture) hold what `fresh` holds, and put that on the GPU at once. The texture
 * objects stay, so materials, their copies and their programs need to know nothing.
 */
export function exchange(old: readonly Texture[], fresh: CompressedTexture, renderer: Pick<WebGLRenderer, 'initTexture'>): void {
  // First free all of them: three counts the users of a picture, and finds them through the picture it still has.
  for (const t of old) t.dispose();
  for (const t of old) {
    t.source = fresh.source;
    t.mipmaps = fresh.mipmaps;
    t.format = fresh.format;
    t.type = fresh.type;
    t.needsUpdate = true;
  }
  for (const t of old) renderer.initTexture(t);
  for (const t of old) t.mipmaps = []; // main memory; the GPU has it now
}
