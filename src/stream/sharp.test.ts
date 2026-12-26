import { CompressedTexture, RGBA_BPTC_Format, RGBA_S3TC_DXT5_Format, Texture } from 'three';
import { describe, expect, it, vi } from 'vitest';
// @ts-expect-error plain JavaScript without types
import { packSharp } from '../../tools/assets/gpu-models.mjs';
import { exchange } from './exchange';
import { openSharp, sharpCargo } from './sharp';

const mip = (n: number, side: number) => ({ data: new Uint8Array(n), width: side, height: side });
const small = () => new CompressedTexture([mip(16, 4)], 4, 4, RGBA_S3TC_DXT5_Format);
const large = () => new CompressedTexture([mip(64, 8), mip(16, 4)], 8, 8, RGBA_BPTC_Format);
const buffer = (b: Uint8Array): ArrayBuffer => Uint8Array.from(b).buffer as ArrayBuffer;

describe('sharp pictures', () => {
  it('come out of the file as the tool put them in', () => {
    const made = openSharp(buffer(packSharp(new Map([[3, Buffer.from([1, 2, 3, 4, 5])], [0, Buffer.from([9])]]))));
    expect([...made].map(([i, b]) => [i, [...new Uint8Array(b)]])).toEqual([[3, [1, 2, 3, 4, 5]], [0, [9]]]);
  });

  it('are refused when the file is something else or cut off', () => {
    const whole = packSharp(new Map([[0, Buffer.from([1, 2, 3, 4, 5])]]));
    for (const b of [new Uint8Array(0), new Uint8Array(4), whole.subarray(0, 18)]) expect(() => openSharp(buffer(b))).toThrow();
  });

  it('replace the small ones in every texture that shows them, which are freed first', () => {
    const a = small();
    const b = a.clone(); // the same picture on another UV set
    b.channel = 1;
    const log: string[] = [];
    for (const [name, t] of [['a', a], ['b', b]] as const) t.addEventListener('dispose', () => log.push(`free ${name} ${t.image.width}`));
    const initTexture = vi.fn((t: Texture) => void log.push(`upload ${(t.image as { width: number }).width}`));
    exchange([a, b], large(), { initTexture });
    expect(log).toEqual(['free a 4', 'free b 4', 'upload 8', 'upload 8']);
    expect([a.source === b.source, a.format, b.channel]).toEqual([true, RGBA_BPTC_Format, 1]);
  });

  it('go in one at a time and are weighed', () => {
    const made = { textureBytes: 100 };
    const old = small();
    old.userData.bytes = 16;
    const cargo = sharpCargo(made, [{ old: [old], fresh: large() }], { initTexture: () => {} });
    expect([cargo.nextBytes(), cargo.done()]).toEqual([80, false]);
    cargo.next();
    expect([cargo.nextBytes(), cargo.done(), made.textureBytes]).toEqual([0, true, 164]);
  });
});
