import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { CLASSES, SPECS, classOf, classUniforms, gridAngle } from './classes';
import { Covers, wallDrops } from './enrol';
import { DRESS } from './dress';
import { PACK } from './pack';
import { LOOKS, dressOf } from './sheets';

describe('surfaces', () => {
  it('finds a class from a material name, and leaves glass and leaves alone', () => {
    expect(classOf('music_building_cream')).toBe('stucco');
    expect(classOf('bt_conc')).toBe('concrete');
    expect(classOf('eng_brick')).toBe('masonry');
    expect(classOf('sweeney_glass')).toBeNull();
    expect(classOf('sweeney_leaf')).toBeNull();
    expect(classOf('facade:stucco')).toBe('stucco');
    expect(classOf('facade:glass')).toBeNull();
    expect(classOf('something_nobody_named')).toBe('mixed');
  });

  it('gives every class a layer that is in the medium file', () => {
    for (const cls of CLASSES) {
      const [a] = classUniforms(cls);
      expect(a[0]).toBeGreaterThan(0);
      expect(a[0]).toBeLessThan(PACK.layers.medium);
      expect(SPECS[cls].blotch).toBeLessThan(0.2);
    }
  });

  it('dresses each model in the table, and only those', () => {
    for (const [model, { materials }] of Object.entries(DRESS)) {
      const glb = readFileSync(`public/models/landmarks/${model}.glb`);
      const names = (JSON.parse(glb.subarray(20, 20 + glb.readUInt32LE(12)).toString()) as { materials: { name: string }[] }).materials.map((m) => m.name);
      expect(dressOf(new Set(names)), model).toBe(materials);
      for (const { sheet, repeat } of Object.values(materials)) {
        const pieces = LOOKS[sheet].pieces;
        if (!repeat || !pieces) continue;
        // Whole bricks and whole courses in one repeat of the model's own picture, so its UVs may jump by a whole repeat.
        expect(Number.isInteger(+(repeat[0] * pieces[0]).toFixed(6)) && Number.isInteger(+(repeat[1] * pieces[1]).toFixed(6)), model).toBe(true);
      }
    }
    expect(dressOf(new Set(['glass']))).toBeNull();
    expect(dressOf(new Set(['brick', 'somebody_elses']))).toBeNull();
  });

  it('measures how far a wall point lies below the top of its wall', () => {
    // One wall 4 m wide and 3 m high facing +z, and a floor quad that is no wall.
    const p = [0, 0, 0, 4, 0, 0, 4, 3, 0, 0, 3, 0, 0, 0, 0, 4, 0, 0, 4, 0, -4, 0, 0, -4];
    const d = wallDrops(p, [0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7]);
    expect([...d.slice(0, 8)]).toEqual([3, 1, 3, 1, 0, 1, 0, 1]);
    expect([...d.slice(8)]).toEqual([0, 0, 0, 0, 0, 0, 0, 0]);
  });

  it('knows a wall under a roof as dry, and a wall under a sill as wet', () => {
    const wall = [0, 0, 0, 4, 0, 0, 4, 3, 0, 0, 3, 0];
    const quad = [0, 1, 2, 0, 2, 3];
    const roof = new Covers();
    roof.add([0, 3, 0, 4, 3, 0, 4, 3, 2, 0, 3, 2], quad);
    expect([...wallDrops(wall, quad, roof)]).toEqual([3, 0, 3, 0, 0, 0, 0, 0]);
    const sill = new Covers();
    sill.add([0, 3, 0, 4, 3, 0, 4, 3, 0.2, 0, 3, 0.2], quad);
    expect([...wallDrops(wall, quad, sill)]).toEqual([3, 1, 3, 1, 0, 1, 0, 1]);
    // A floor faces up: it covers nothing.
    const floor = new Covers();
    floor.add([0, 3, 0, 4, 3, 2, 4, 3, 0, 0, 3, 2], [0, 1, 2, 0, 3, 1]);
    expect([...wallDrops(wall, quad, floor)]).toEqual([3, 1, 3, 1, 0, 1, 0, 1]);
  });

  it('finds the direction of the street grid', () => {
    const turn = (a: number): [number, number][] => [[0, 0], [30, 0], [30, 12], [0, 12]].map(([x, z]) => [(x as number) * Math.cos(a) - (z as number) * Math.sin(a), (x as number) * Math.sin(a) + (z as number) * Math.cos(a)]);
    expect(gridAngle([turn(-0.54), turn(-0.54 + Math.PI / 2)])).toBeCloseTo(-0.54, 5);
  });
});
