import { describe, expect, it } from 'vitest';
import { readVersions, textHash } from './versions';

const index = JSON.stringify({ 'data/a.json': 3, 'models/b.glb': 5 });
const paths = ['data/a.json', 'models/b.glb'];

describe('content hashes', () => {
  it('gives every file its own hash', () => {
    const v = readVersions(index, paths, { for: textHash(index), hashes: '0123456789abcdef' });
    expect([...v!]).toEqual([['data/a.json', '01234567'], ['models/b.glb', '89abcdef']]);
  });
  it('refuses hashes of another build, a short list and the empty answer of the dev server', () => {
    expect(readVersions(index, paths, { for: textHash(index + ' '), hashes: '0123456789abcdef' })).toBeNull();
    expect(readVersions(index, paths, { for: textHash(index), hashes: '01234567' })).toBeNull();
    expect(readVersions(index, paths, {})).toBeNull();
    expect(readVersions(index, paths, null)).toBeNull();
  });
});
