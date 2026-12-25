/**
 * Reader for public/data/terrain16.bin, the small terrain file (16-bit height steps, differences, raw deflate).
 * It also still reads the Float32 terrain.bin, so a loader can call it for either file.
 *
 * The format is described in pipeline/terrain16.py. This gives back exactly the Float32 values of terrain.bin:
 * index = iz * width + ix, as in TerrainMeta (shared/types.ts).
 *
 * Synchronous, so Heightfield.fromFiles(meta, bin) and decodeTerrainBin(buffer, meta) keep their signatures.
 * Import it or copy it into your own loader; `npx tsx pipeline/terrain16.check.ts` compares it with terrain.bin.
 */
import { inflateSync } from 'three/addons/libs/fflate.module.js';

const HEADER = 20;

/** True when the bytes start with "TH16". */
export function isTerrain16(bin: ArrayBuffer): boolean {
  if (bin.byteLength < HEADER) return false;
  const b = new Uint8Array(bin, 0, 4);
  return b[0] === 0x54 && b[1] === 0x48 && b[2] === 0x31 && b[3] === 0x36;
}

/** Heights in meters from terrain16.bin or terrain.bin. Throws with a clear message when the file does not fit terrain.json. */
export function readTerrain(bin: ArrayBuffer, meta: { width: number; depth: number }): Float32Array {
  const n = meta.width * meta.depth;
  if (!isTerrain16(bin)) {
    if (bin.byteLength !== n * 4) throw new Error(`terrain.bin is ${bin.byteLength} bytes, expected width * depth * 4 = ${n * 4}`);
    return new Float32Array(bin.slice(0));
  }
  const head = new DataView(bin, 0, HEADER);
  const version = head.getUint16(4, true);
  const perMeter = head.getUint16(6, true);
  const width = head.getUint32(8, true);
  const depth = head.getUint32(12, true);
  const base = head.getInt32(16, true);
  if (version !== 1 || perMeter < 1) throw new Error(`terrain16.bin: version ${version} with ${perMeter} steps per meter is not known to this reader`);
  if (width !== meta.width || depth !== meta.depth) {
    throw new Error(`terrain16.bin is ${width} x ${depth} nodes, terrain.json says ${meta.width} x ${meta.depth}`);
  }
  // Low bytes of all residuals, then the high bytes. inflateSync throws if the data does not fit the buffer.
  const body = inflateSync(new Uint8Array(bin, HEADER), { out: new Uint8Array(2 * n) });
  if (body.length !== 2 * n) throw new Error(`terrain16.bin unpacks to ${body.length} bytes, expected ${2 * n}`);
  const out = new Float32Array(n);
  const above = new Int32Array(width).fill(base);
  for (let iz = 0, i = 0; iz < depth; iz++) {
    let acc = 0;
    for (let ix = 0; ix < width; ix++, i++) {
      const z = body[i] | (body[n + i] << 8);
      acc += (z >>> 1) ^ -(z & 1);
      above[ix] += acc;
      out[i] = above[ix] / perMeter;
    }
  }
  return out;
}
