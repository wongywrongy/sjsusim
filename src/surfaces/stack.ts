/** Several compressed pictures of one size and format as the layers of one. The pictures are used up. */
import { CompressedArrayTexture, type CompressedTexture } from 'three';

export function stack(list: CompressedTexture[]): CompressedArrayTexture {
  const first = list[0]!;
  const levels = first.mipmaps!.map((m, i) => {
    const parts = list.map((t) => t.mipmaps![i]!.data as unknown as Uint8Array);
    const data = new Uint8Array(parts.reduce((n, p) => n + p.byteLength, 0));
    let at = 0;
    for (const p of parts) {
      data.set(new Uint8Array(p.buffer, p.byteOffset, p.byteLength), at);
      at += p.byteLength;
    }
    return { data, width: m.width, height: m.height };
  });
  const t = new CompressedArrayTexture(levels as never, levels[0]!.width, levels[0]!.height, list.length, first.format, first.type);
  for (const x of list) x.dispose();
  return t;
}
