import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import type { Polygon, TerrainMeta, XZ } from '../../shared/types';
import { addEntry } from './buildings';
import { MeshBuilder, SKIRT, extrudePolygon, lowestAlong, polygonArea, signedAreaMap } from './extrude';
import { Heightfield } from './heightfield';
import { formatView, mergeView, parseParams } from './params';
import { nightFactor, sunPosition } from './sun';
import { buildWorld, checkManifest } from './world';

const deg = Math.PI / 180;

describe('heightfield', () => {
  const meta: TerrainMeta = { minX: -10, minZ: 20, cell: 2, width: 4, depth: 3, minY: 0, maxY: 11, source: 'lidar' };
  // heights[iz * width + ix]
  const hf = new Heightfield(meta, new Float32Array([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]));

  it('returns sample values at sample positions (node-registered grid)', () => {
    expect(hf.heightAt(-10, 20)).toBe(0);
    expect(hf.heightAt(-8, 20)).toBe(1);
    expect(hf.heightAt(-10, 22)).toBe(4);
    expect(hf.heightAt(-4, 24)).toBe(11);
    expect(hf.maxX).toBe(-4);
    expect(hf.maxZ).toBe(24);
  });

  it('interpolates between samples and clamps outside', () => {
    expect(hf.heightAt(-9, 20)).toBeCloseTo(0.5, 6);
    expect(hf.heightAt(-9, 21)).toBeCloseTo(2.5, 6);
    expect(hf.heightAt(-1000, -1000)).toBe(0);
    expect(hf.heightAt(1000, 1000)).toBe(11);
  });

  it('rejects files that do not match each other', () => {
    expect(() => Heightfield.fromFiles(meta, new ArrayBuffer(10))).toThrow(/expected width \* depth \* 4 = 48/);
    expect(() => Heightfield.fromFiles({ ...meta, width: Number.NaN }, new ArrayBuffer(48))).toThrow(/width/);
    const ok = Heightfield.fromFiles(meta, new Float32Array(12).fill(3).buffer);
    expect(ok.heightAt(-7, 22)).toBe(3);
  });

  it('reads the small terrain file to the same heights as the Float32 one', () => {
    const at = (name: string): string => fileURLToPath(new URL(`../../public/data/${name}`, import.meta.url));
    if (!existsSync(at('terrain16.bin')) || !existsSync(at('terrain.bin'))) return; // no data on this machine
    const real = JSON.parse(readFileSync(at('terrain.json'), 'utf8')) as TerrainMeta;
    const buffer = (name: string): ArrayBuffer => { const b = readFileSync(at(name)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer; };
    const small = Heightfield.fromFiles(real, buffer('terrain16.bin'));
    const full = Heightfield.fromFiles(real, buffer('terrain.bin'));
    expect(small.heights.length).toBe(real.width * real.depth);
    let differ = 0;
    for (let i = 0; i < full.heights.length; i++) if (small.heights[i] !== full.heights[i]) differ++;
    expect(differ).toBe(0);
    expect(() => Heightfield.fromFiles({ ...real, width: real.width + 1 }, buffer('terrain16.bin'))).toThrow(/terrain16\.bin is/);
  });

  it('has a flat fallback', () => {
    const flat = Heightfield.flat();
    expect(flat.isFlat).toBe(true);
    expect(flat.heightAt(123, -456)).toBe(0);
  });
});

describe('sun', () => {
  it('is due south and 52.7 degrees up at noon on the equinox', () => {
    const s = sunPosition(12, 265);
    expect(s.elevation / deg).toBeGreaterThan(52);
    expect(s.elevation / deg).toBeLessThan(54);
    expect(s.x).toBeCloseTo(0, 6);
    expect(s.z).toBeGreaterThan(0); // +Z is south
    expect(Math.hypot(s.x, s.y, s.z)).toBeCloseTo(1, 9);
  });

  it('rises in the east and sets in the west', () => {
    expect(sunPosition(8).x).toBeGreaterThan(0.5);
    expect(sunPosition(16).x).toBeLessThan(-0.5);
    expect(sunPosition(0).y).toBeLessThan(0);
    expect(sunPosition(9).azimuth / deg).toBeLessThan(180);
    expect(sunPosition(15).azimuth / deg).toBeGreaterThan(180);
  });

  it('is higher in June than in December', () => {
    expect(sunPosition(12, 172).elevation).toBeGreaterThan(sunPosition(12, 355).elevation + 40 * deg);
  });

  it('turns day into night through twilight', () => {
    expect(nightFactor(30 * deg)).toBe(0);
    expect(nightFactor(-20 * deg)).toBe(1);
    expect(nightFactor(-2 * deg)).toBeGreaterThan(0);
    expect(nightFactor(-2 * deg)).toBeLessThan(1);
  });
});

describe('url parameters', () => {
  it('parses a full view', () => {
    const p = parseParams('?pos=-22,1.65,56&look=20,-5&time=13.5&quality=high');
    expect(p.pos).toEqual({ x: -22, y: 1.65, z: 56 });
    expect(p.look).toEqual({ yaw: 20, pitch: -5 });
    expect(p.time).toBe(13.5);
    expect(p.quality).toBe('high');
    expect(p.problems).toEqual([]);
  });

  it('accepts x,z and yaw alone, and defaults everything else', () => {
    const p = parseParams('?pos=10,-20&look=90');
    expect(p.pos).toEqual({ x: 10, y: null, z: -20 });
    expect(p.look).toEqual({ yaw: 90, pitch: 0 });
    expect(p.time).toBeNull();
    expect(p.quality).toBeNull();
    expect(p.ui).toBe('auto');
    expect(parseParams('').pos).toBeNull();
  });

  it('reports bad values instead of guessing', () => {
    const p = parseParams('?pos=1,2,x&look=&time=25&quality=ultra');
    expect(p.pos).toBeNull();
    expect(p.look).toBeNull();
    expect(p.time).toBeNull();
    expect(p.quality).toBeNull();
    expect(p.problems).toHaveLength(4);
  });

  it('clamps pitch and reads flags', () => {
    expect(parseParams('?look=0,-135').look).toEqual({ yaw: 0, pitch: -90 });
    const p = parseParams('?fly=1&flat=1&ui=0&debug');
    expect([p.fly, p.flat, p.ui, p.debug]).toEqual([true, true, 'off', true]);
    expect(parseParams('?ui=1').ui).toBe('on');
  });

  it('lays one view over another field by field, and a position brings its own fly flag', () => {
    const lab = parseParams('?pos=5,40,6&fly=1&look=90,-10&time=18');
    expect(mergeView(parseParams(''), lab)).toMatchObject({ pos: { x: 5, y: 40, z: 6 }, fly: true, look: { yaw: 90, pitch: -10 }, time: 18 });
    // The URL names a spot on the ground: the lab's "fly" belonged to the lab's position and does not come along.
    expect(mergeView(parseParams('?pos=1,2'), lab)).toMatchObject({ pos: { x: 1, y: null, z: 2 }, fly: false, look: { yaw: 90, pitch: -10 }, time: 18 });
    expect(mergeView(parseParams('?time=9&look=0'), lab)).toMatchObject({ pos: { x: 5, y: 40, z: 6 }, fly: true, look: { yaw: 0, pitch: 0 }, time: 9 });
    expect(mergeView(parseParams('?fly=1'), parseParams('?pos=3,4'))).toMatchObject({ pos: { x: 3, y: null, z: 4 }, fly: true });
    const url = parseParams('?pos=1,2&time=7');
    expect(mergeView(url, null)).toBe(url);
    expect(mergeView(url, lab)).not.toBe(url);
    expect(url.look).toBeNull(); // the URL's own record is left alone
  });

  it('round-trips through formatView', () => {
    const q = formatView({ x: -22.004, y: 1.65, z: 56.129 }, 380 * deg, -5.04 * deg, 13.5, 'medium');
    expect(q).toBe('?pos=-22,1.65,56.13&look=20,-5&time=13.5&quality=medium');
    const p = parseParams(q);
    expect(p.pos).toEqual({ x: -22, y: 1.65, z: 56.13 });
    expect(p.look).toEqual({ yaw: 20, pitch: -5 });
  });
});

describe('extrusion', () => {
  // A 20 x 10 building north-east of the origin (north is -Z), listed counter-clockwise in map view.
  const outer: XZ[] = [[10, -30], [30, -30], [30, -40], [10, -40]];

  const check = (polygon: Polygon, y0: number, y1: number) => {
    const m = new MeshBuilder();
    extrudePolygon(m, polygon, y0, y1, [1, 0, 0], [0, 1, 0]);
    const p = m.positions;
    const n = m.normals;
    let cx = 0;
    let cz = 0;
    for (const [x, z] of polygon.outer) {
      cx += x / polygon.outer.length;
      cz += z / polygon.outer.length;
    }
    for (let t = 0; t < m.indices.length; t += 3) {
      const [a, b, c] = [m.indices[t]! * 3, m.indices[t + 1]! * 3, m.indices[t + 2]! * 3];
      const ux = p[b]! - p[a]!, uy = p[b + 1]! - p[a + 1]!, uz = p[b + 2]! - p[a + 2]!;
      const vx = p[c]! - p[a]!, vy = p[c + 1]! - p[a + 1]!, vz = p[c + 2]! - p[a + 2]!;
      const gx = uy * vz - uz * vy, gy = uz * vx - ux * vz, gz = ux * vy - uy * vx;
      // The winding agrees with the stored normal (so back-face culling shows the outside).
      expect(gx * n[a]! + gy * n[a + 1]! + gz * n[a + 2]!).toBeGreaterThan(0);
    }
    return { m, cx, cz };
  };

  it('fills exactly the footprint, north stays north', () => {
    const { m } = check({ outer }, 2, 14);
    expect(signedAreaMap(outer)).toBeGreaterThan(0);
    const b = m.bounds();
    expect(b.min).toEqual([10, 2, -40]);
    expect(b.max).toEqual([30, 14, -30]);
    expect(m.triangleCount).toBe(4 * 2 + 2); // four walls and a cap
  });

  it('points wall normals outward and the roof up, whichever way the ring winds', () => {
    for (const ring of [outer, [...outer].reverse()]) {
      const { m, cx, cz } = check({ outer: ring }, 0, 10);
      const p = m.positions;
      const n = m.normals;
      let roof = 0;
      for (let i = 0; i < p.length; i += 3) {
        if (n[i + 1] === 1) {
          roof++;
          expect(p[i + 1]).toBe(10);
        } else {
          expect(n[i + 1]).toBe(0);
          expect((p[i]! - cx) * n[i]! + (p[i + 2]! - cz) * n[i + 2]!).toBeGreaterThan(0); // away from the centre
        }
      }
      expect(roof).toBe(4);
    }
  });

  it('leaves a courtyard open, with walls facing into it', () => {
    const hole: XZ[] = [[15, -33], [15, -37], [25, -37], [25, -33]];
    const polygon = { outer, holes: [hole] };
    const { m } = check(polygon, 0, 10);
    expect(polygonArea(polygon)).toBeCloseTo(200 - 40, 9);
    const p = m.positions;
    const n = m.normals;
    let capArea = 0;
    for (let t = 0; t < m.indices.length; t += 3) {
      const [a, b, c] = [m.indices[t]! * 3, m.indices[t + 1]! * 3, m.indices[t + 2]! * 3];
      if (n[a + 1] !== 1) continue;
      capArea += Math.abs((p[b]! - p[a]!) * (p[c + 2]! - p[a + 2]!) - (p[b + 2]! - p[a + 2]!) * (p[c]! - p[a]!)) / 2;
    }
    expect(capArea).toBeCloseTo(160, 6); // the roof does not cover the courtyard
    for (let i = 0; i < p.length; i += 3) {
      const onHole = p[i]! > 10.5 && p[i]! < 29.5 && p[i + 2]! > -39.5 && p[i + 2]! < -30.5;
      if (onHole && n[i + 1] === 0) expect((p[i]! - 20) * n[i]! + (p[i + 2]! + 35) * n[i + 2]!).toBeLessThan(0); // toward the courtyard centre
    }
  });

  it('ignores degenerate input', () => {
    const m = new MeshBuilder();
    extrudePolygon(m, { outer: [[0, 0], [1, 1]] }, 0, 5, [1, 1, 1], [1, 1, 1]);
    extrudePolygon(m, { outer }, 5, 5, [1, 1, 1], [1, 1, 1]);
    expect(m.vertexCount).toBe(0);
  });
});

describe('stand-in buildings on sloping ground', () => {
  const entry = {
    id: 'w1',
    name: 'On a slope',
    kind: 'university',
    tier: 'campus',
    campus: true,
    anchor: [5, 5, 5],
    footprint: [{ outer: [[0, 10], [10, 10], [10, 0], [0, 0]] }],
    baseY: 5,
    height: 6,
    heightSource: 'lidar',
    roof: { shape: 'flat' },
    material: { wall: 'concrete', roof: 'roof_gravel' },
    collision: { type: 'footprint' },
    sources: ['test'],
  } as unknown as Parameters<typeof addEntry>[1];
  // Level with the base on the west side, 4 m lower on the east side.
  const slope = (x: number) => 5 - 0.4 * Math.max(0, x);

  it('finds the lowest ground along an outline, between corners too', () => {
    expect(lowestAlong([[0, 0], [10, 0], [10, 10], [0, 10]], slope)).toBeCloseTo(1, 6);
    const dip = (x: number, z: number) => (Math.abs(x - 5) < 1.1 && z === 0 ? -3 : 0);
    expect(lowestAlong([[0, 0], [10, 0], [10, 10], [0, 10]], dip)).toBe(-3);
  });

  it('carries the walls down to the ground where it falls away, and no further than the skirt where it does not', () => {
    const plain = new MeshBuilder();
    addEntry(plain, entry);
    expect(plain.bounds().min[1]).toBeCloseTo(5 - SKIRT, 6); // 3.5: a 2.5 m gap on the east side
    const grounded = new MeshBuilder();
    addEntry(grounded, entry, slope);
    expect(grounded.bounds().min[1]).toBeLessThanOrEqual(1 - 0.3 + 1e-9);
    expect(grounded.bounds().max[1]).toBeCloseTo(11, 6);
    const level = new MeshBuilder();
    addEntry(level, entry, () => 5);
    expect(level.bounds().min[1]).toBeCloseTo(5 - SKIRT, 6);
  });
});

describe('world', () => {
  const entry = (over: Record<string, unknown> = {}) => ({
    id: 'w1', name: 'Test', kind: 'yes', tier: 'campus', campus: true, anchor: [5, 0, 5], footprint: [{ outer: [[0, 0], [10, 0], [10, 10], [0, 10]] }], baseY: 0, height: 9,
    heightSource: 'default', levels: null, roof: { shape: 'flat' }, material: { wall: 'concrete', roof: 'roof_gravel' }, collision: { type: 'footprint' }, sources: [], ...over,
  });

  it('keeps good entries and drops bad ones with a reason', () => {
    const { manifest, dropped } = checkManifest({
      version: 1,
      y0: 25.4,
      buildings: [entry(), entry({ id: 'w1' }), entry({ id: 'w2', height: 0 }), entry({ id: 'w3', footprint: [{ outer: [[0, 0]] }] }), entry({ id: 'w4', collision: { type: 'polygons' } }), entry({ id: 'w5' })],
    });
    expect(manifest.buildings.map((b) => b.id)).toEqual(['w1', 'w5']);
    expect(manifest.y0).toBe(25.4);
    expect(dropped).toEqual(['w1: duplicate id', 'w2: bad height', 'w3: bad footprint', 'w4: bad collision polygons']);
  });

  it('refuses things that are not a manifest', () => {
    expect(() => checkManifest('<!doctype html>')).toThrow(/manifest/);
    expect(() => checkManifest({ version: 2, buildings: [] })).toThrow(/version/);
  });

  it('builds a flat empty world when there is no data', () => {
    const w = buildWorld(null, null);
    expect(w.hasData).toBe(false);
    expect(w.groundAt(1, 2)).toBe(0);
    expect(w.collision.wallCount).toBe(0);
    expect(w.bounds.maxX).toBeGreaterThan(500);
  });
});
