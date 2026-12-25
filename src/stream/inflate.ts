/** Raw inflate: the browser's own where it has one (Chrome 103, Firefox 113, Safari 16.4), else in JavaScript. */
import { inflateSync } from 'three/addons/libs/fflate.module.js';

export async function inflateRaw(data: Uint8Array, size: number): Promise<Uint8Array> {
  if (typeof DecompressionStream !== 'undefined') {
    try {
      const stream = new Blob([data as Uint8Array<ArrayBuffer>]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
      return new Uint8Array(await new Response(stream).arrayBuffer());
    } catch {
      // Older browsers know DecompressionStream but not 'deflate-raw'. Damaged data fails again below, with a message.
    }
  }
  return inflateSync(data, { out: new Uint8Array(size) });
}
