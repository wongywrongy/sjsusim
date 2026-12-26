import { describe, expect, it } from 'vitest';
import { Converted } from './converted';

const index = { files: { 'models/landmarks/a.glb': { source: 100, textures: 900, geometry: 90 } } };
const assets = (files: Record<string, number>) => ({ has: (p: string) => p in files, size: (p: string) => files[p] ?? 0 });

describe('converted models', () => {
  it('are used while they belong to the file the modeler wrote last', () => {
    const c = new Converted(index, assets({ 'models/landmarks/a.glb': 100, 'models/gpu/landmarks/a.glb': 80 }));
    expect([c.pick('models/landmarks/a.glb'), c.gpuBytes('models/landmarks/a.glb')]).toEqual(['models/gpu/landmarks/a.glb', 990]);
  });

  it('are left alone when the model was rebuilt, when the file is missing and when nothing was converted', () => {
    const rebuilt = new Converted(index, assets({ 'models/landmarks/a.glb': 101, 'models/gpu/landmarks/a.glb': 80 }));
    const lost = new Converted(index, assets({ 'models/landmarks/a.glb': 100 }));
    for (const c of [rebuilt, lost, new Converted(null, assets({ 'models/landmarks/a.glb': 100 }))]) expect(c.pick('models/landmarks/a.glb')).toBe('models/landmarks/a.glb');
    expect(rebuilt.gpuBytes('models/landmarks/a.glb')).toBe(2525);
  });

  it('name their file of sharp pictures, and are not used without it', () => {
    const files = { files: { 'models/landmarks/a.glb': { source: 100, textures: 900, geometry: 90, sharp: 70 } } };
    const there = { 'models/landmarks/a.glb': 100, 'models/gpu/landmarks/a.glb': 80 };
    const whole = new Converted(files, assets({ ...there, 'models/gpu/sharp/landmarks/a.bin': 70 }));
    expect([whole.pick('models/landmarks/a.glb'), whole.sharp('models/landmarks/a.glb')]).toEqual(['models/gpu/landmarks/a.glb', 'models/gpu/sharp/landmarks/a.bin']);
    const lost = new Converted(files, assets(there));
    expect([lost.pick('models/landmarks/a.glb'), lost.sharp('models/landmarks/a.glb')]).toEqual(['models/landmarks/a.glb', null]);
  });
});
