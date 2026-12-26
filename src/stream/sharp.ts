/**
 * The sharp pictures of a hand-made model. It comes with small ones (tools/assets/gpu-models.mjs), so it stands early;
 * these take their place while it is on screen. Shape, materials and programs stay as they are: only what a texture
 * holds is exchanged, so whatever refers to it (crossfades, detail layers) needs to know nothing.
 */
import type { CompressedTexture, Texture, WebGLRenderer } from 'three';
import type { Cargo } from './cargo';
import { type Loaded, textureBytes } from './objects';

/** Picture index in the GLB -> KTX2 bytes. The layout is described at `packSharp` in gpu-models.mjs. */
export function openSharp(file: ArrayBuffer): Map<number, ArrayBuffer> {
  const n = file.byteLength >= 4 ? new DataView(file).getUint32(0, true) : 0;
  if (n === 0 || 4 + n * 12 > file.byteLength) throw new Error('not a file of sharp pictures');
  const head = new Uint32Array(file, 4, n * 3);
  const out = new Map<number, ArrayBuffer>();
  for (let i = 0; i < n; i++) {
    const at = head[i * 3 + 1]!;
    const end = at + head[i * 3 + 2]!;
    if (end > file.byteLength) throw new Error('the file of sharp pictures is cut off');
    out.set(head[i * 3]!, file.slice(at, end));
  }
  return out;
}

/** Let `old` (every texture that shows this picture) hold what `fresh` holds, and put that on the GPU at once. */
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

/** One picture per turn, like everything that goes to the GPU while the player walks. `done` once all are in. */
export function sharpCargo(made: Pick<Loaded, 'textureBytes'>, pictures: readonly { old: readonly Texture[]; fresh: CompressedTexture }[], renderer: Pick<WebGLRenderer, 'initTexture'>): Cargo {
  const left = [...pictures];
  return {
    nextBytes: () => (left[0] ? Math.max(1, textureBytes(left[0].fresh)) : 0),
    next: () => {
      const p = left.shift();
      if (!p) return;
      const bytes = textureBytes(p.fresh);
      for (const t of p.old) made.textureBytes += bytes - ((t.userData.bytes as number | undefined) ?? 0);
      exchange(p.old, p.fresh, renderer);
    },
    done: () => left.length === 0,
    discard: () => void (left.length = 0),
  };
}
