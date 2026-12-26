import { expect, it } from 'vitest';
import { readFile } from './assets';

it('asks again when the network drops a file, and gives up in the end', async () => {
  let calls = 0;
  const flaky = (fails: number) => ({ buffer: async () => { if (calls++ < fails) throw new Error('network changed'); return new ArrayBuffer(4); } });
  expect((await readFile(flaky(2), 'a.ktx2', [0, 0, 0])).byteLength).toBe(4);
  expect(calls).toBe(3);
  calls = 0;
  await expect(readFile(flaky(99), 'a.ktx2', [0, 0, 0])).rejects.toThrow('network changed');
  expect(calls).toBe(4);
});
