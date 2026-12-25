/**
 * Check of the browser reader against the files on disk: npx tsx pipeline/terrain16.check.ts [public/data]
 * terrain16.bin must unpack to exactly the Float32 values of terrain.bin. Exit code 1 when it does not.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { isTerrain16, readTerrain } from './terrain16.ts';

const dir = process.argv[2] ?? 'public/data';
const buffer = (name: string): ArrayBuffer => {
  const b = readFileSync(join(dir, name));
  return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer;
};
const meta = JSON.parse(readFileSync(join(dir, 'terrain.json'), 'utf8')) as { width: number; depth: number };
const packed = buffer('terrain16.bin');
const plain = buffer('terrain.bin');
const t0 = performance.now();
const a = readTerrain(packed, meta);
const ms = performance.now() - t0;
const b = readTerrain(plain, meta);
const ua = new Uint32Array(a.buffer, a.byteOffset, a.length);
const ub = new Uint32Array(b.buffer, b.byteOffset, b.length);
let differ = 0;
for (let i = 0; i < ua.length; i++) if (ua[i] !== ub[i]) differ++;
let refused = 0;
for (const bad of [packed.slice(0, 19), packed.slice(0, packed.byteLength - 200), plain.slice(4)]) {
  try {
    readTerrain(bad, meta);
  } catch {
    refused++;
  }
}
try {
  readTerrain(packed, { width: meta.width + 1, depth: meta.depth });
} catch {
  refused++;
}
const ok = isTerrain16(packed) && !isTerrain16(plain) && a.length === meta.width * meta.depth && differ === 0 && refused === 4;
console.log(
  `terrain16.bin ${packed.byteLength} bytes, terrain.bin ${plain.byteLength} bytes (${(plain.byteLength / packed.byteLength).toFixed(1)} times smaller); ` +
    `unpacked ${a.length} heights in ${ms.toFixed(0)} ms; ${differ} differ from terrain.bin; ${refused} of 4 damaged files refused: ${ok ? 'ok' : 'FAILED'}`,
);
process.exit(ok ? 0 : 1);
