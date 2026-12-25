/**
 * The light in numbers: is the sky the right color, does sunlit concrete land where a photo puts it, do shade and dusk
 * keep detail. The pictures in labs/light are the real check; these catch a change that would break them.
 */
import { describe, expect, test } from 'vitest';
import type { BuildingEntry, Polygon } from '../../shared/types';
import { type RGB, luminance, skyLight, skyRadiance, sunColorAt } from './atmosphere';
import { type Daylight, GRID_BEARING, NOON_SUN, daylightFrom } from './daylight';
import { film, toSrgb8 } from './film';
import { buildHeightMap, clearDistance, fillLine, fillPolygon, gridFor, sampleGrid, solids } from './heightmap';
import { DEFAULT_DATE, skyAtClock, sunTimes } from './solar';

const at = (hours: number) => daylightFrom(skyAtClock(DEFAULT_DATE, hours));
const dir = (azimuth: number, elevation: number) => {
  const a = (azimuth * Math.PI) / 180;
  const e = (elevation * Math.PI) / 180;
  return { x: Math.cos(e) * Math.sin(a), y: Math.sin(e), z: -Math.cos(e) * Math.cos(a) };
};
/** Screen value of a diffuse surface, 0..255 per channel. */
const seen = (d: Daylight, albedo: RGB, light: RGB): RGB => film(albedo.map((a, i) => (a / Math.PI) * light[i]! * d.exposure) as RGB).map(toSrgb8) as RGB;
const level = (d: Daylight): RGB => d.light.color.map((c, i) => c * Math.max(0, d.light.dir.y) + d.level[i]!) as RGB;
const { sunset } = sunTimes(DEFAULT_DATE);
const HOURS = { noon: 13, golden: sunset - 1, dusk: sunset + 1 / 3, night: 22 };
const CONCRETE: RGB = [0.45, 0.42, 0.37];

describe('clear sky', () => {
  const noon = skyAtClock(DEFAULT_DATE, 13).sun.dir;

  test('blue overhead, paler and brighter toward the horizon', () => {
    const zenith = skyRadiance({ x: 0, y: 1, z: 0 }, noon);
    const low = skyRadiance(dir(0, 6), noon);
    expect(zenith[2] / zenith[0]).toBeGreaterThan(2.5);
    expect(zenith[1]).toBeGreaterThan(zenith[0]);
    expect(luminance(low)).toBeGreaterThan(1.5 * luminance(zenith));
    expect(low[2] / low[0]).toBeLessThan(0.75 * (zenith[2] / zenith[0]));
  });

  test('a noon sky sheds 10 to 25 percent of the light on open ground', () => {
    const l = skyLight(noon, GRID_BEARING);
    const sky = luminance(l.level);
    const share = sky / (sky + luminance(l.sun) * noon.y);
    expect(share).toBeGreaterThan(0.1);
    expect(share).toBeLessThan(0.25);
  });

  test('the sun reddens as it sinks', () => {
    const redness = (el: number) => {
      const c = sunColorAt(0.05, Math.sin((el * Math.PI) / 180));
      return c[0] / c[2];
    };
    expect(redness(50)).toBeLessThan(1.6);
    expect(redness(11)).toBeGreaterThan(1.8);
    expect(redness(3)).toBeGreaterThan(redness(11) * 2);
    expect(sunColorAt(0.05, Math.sin((-2 * Math.PI) / 180))).toEqual([0, 0, 0]);
  });

  test('twilight is blue, not purple, and far darker than day', () => {
    const dusk = skyAtClock(DEFAULT_DATE, HOURS.dusk).sun;
    const l = skyLight(dusk.dir, GRID_BEARING).level;
    expect(l[2]).toBeGreaterThan(l[1]);
    expect(l[1]).toBeGreaterThan(l[0]);
    const ratio = luminance(l) / luminance(sunColorAt(0.05, noon.y));
    expect(ratio).toBeGreaterThan(5e-5);
    expect(ratio).toBeLessThan(2e-3);
  });
});

describe('daylight and exposure', () => {
  test('the noon sun has the documented strength', () => {
    expect(luminance(at(13).light.color)).toBeCloseTo(NOON_SUN, 0);
  });

  test('sunlit concrete is bright but not blown out; its shade keeps detail', () => {
    for (const h of [10, 13, 16]) {
      const d = at(h);
      const lit = seen(d, CONCRETE, level(d));
      expect(Math.max(...lit), `${h}:00 sunlit`).toBeLessThan(238);
      expect(lit[1], `${h}:00 sunlit`).toBeGreaterThan(185);
      const shade = seen(d, CONCRETE, d.level.map((c, i) => c * 0.6 + d.blocked[0]![i]! * 0.3) as RGB);
      expect(shade[1], `${h}:00 shade`).toBeGreaterThan(60);
      expect(shade[1], `${h}:00 shade`).toBeLessThan(140);
      // A plain gray thing in shade is gray with only a hint of sky, out in the open and next to a sunny wall.
      for (const s of [d.level.map((c, i) => c * 0.6 + d.blocked[0]![i]! * 0.3) as RGB, d.level].map((e) => seen(d, [0.4, 0.4, 0.4], e))) {
        expect(s[2] - s[0], `${h}:00 shade tint`).toBeLessThan(18);
        expect(s[2] - s[0], `${h}:00 shade tint`).toBeGreaterThan(-12);
      }
    }
  });

  test('a cream wall in the golden sun is warm and not blown out', () => {
    const d = at(HOURS.golden);
    const wall = seen(d, [0.62, 0.53, 0.38], d.light.color.map((c, i) => c * 0.97 + 0.5 * d.level[i]!) as RGB);
    expect(wall[0]).toBeLessThan(250);
    expect(wall[0]).toBeGreaterThan(wall[2] + 40);
  });

  test('it gets darker from noon to night, and never black', () => {
    const ground = (h: number) => seen(at(h), CONCRETE, level(at(h)))[1];
    const [noon, golden, dusk, night] = [ground(HOURS.noon), ground(HOURS.golden), ground(HOURS.dusk), ground(HOURS.night)];
    expect(golden).toBeLessThan(noon);
    expect(dusk).toBeLessThan(golden);
    expect(night).toBeLessThan(dusk);
    expect(night).toBeGreaterThan(14);
  });

  test('no jumps through sunset, moonrise and the hand-over from sun to moon', () => {
    // Twilight itself falls fast (0.16 stops a minute here, after adaptation), so look for a break in the slope.
    const v: number[] = [];
    for (let i = 0; i < 300; i++) v.push(Math.log2(luminance(level(at(17 + i / 60)))));
    for (let i = 1; i < v.length; i++) expect(Math.abs(v[i]! - v[i - 1]!), `minute ${i}`).toBeLessThan(0.2);
    for (let i = 2; i < v.length; i++) expect(Math.abs(v[i]! - 2 * v[i - 1]! + v[i - 2]!), `minute ${i}`).toBeLessThan(0.08); // stops
  });

  test('lamps are off by day and on 20 minutes after sunset', () => {
    expect(at(HOURS.golden).lamps).toBe(0);
    expect(at(HOURS.dusk).lamps).toBe(1);
  });
});

describe('height map', () => {
  const square: Polygon = { outer: [[10, 10], [20, 10], [20, 20], [10, 20]], holes: [[[13, 13], [17, 13], [17, 17], [13, 17]]] };
  const grid = gridFor({ minX: 0, minZ: 0, maxX: 64, maxZ: 48 }, 1);

  test('polygons fill their area, holes stay open, either winding', () => {
    for (const p of [square, { outer: [...square.outer].reverse(), holes: square.holes! }]) {
      const cells: number[] = [];
      fillPolygon(grid, p, (i) => cells.push(i));
      expect(cells.length).toBe(100 - 16);
      expect(new Set(cells).size).toBe(cells.length);
      expect(cells).not.toContain(15 * grid.width + 15);
    }
  });

  test('a line fills a band of its width', () => {
    const cells = new Set<number>();
    fillLine(grid, [[5, 30], [35, 30]], 2, (i) => cells.add(i));
    expect(cells.size).toBeGreaterThan(30 * 4 - 1);
    expect(cells.size).toBeLessThan(30 * 4 + 20);
  });

  const building = (extra: Partial<BuildingEntry>): BuildingEntry => ({
    id: 'w1', name: null, kind: 'university', tier: 'campus', campus: true, anchor: [15, 1, 15], footprint: [square], baseY: 1, height: 9, heightSource: 'lidar',
    levels: 2, roof: { shape: 'flat' }, material: { wall: 'concrete', roof: 'roof_gravel' }, collision: { type: 'footprint' }, sources: [], ...extra,
  });

  test('building tops, ground and crowns land where they should', () => {
    const m = buildHeightMap(grid, () => 1, [building({})], [{ x: 40, y: 1, z: 24, height: 10, crownRadius: 4, source: 'lidar' }]);
    expect(sampleGrid(m, m.solid, 11, 11)).toBe(10);
    expect(sampleGrid(m, m.solid, 15, 15)).toBe(1); // courtyard
    expect(sampleGrid(m, m.solid, 40, 24)).toBe(1); // a tree is not solid
    expect(sampleGrid(m, m.crown, 40.2, 24.2)).toBeGreaterThan(9.5);
    expect(sampleGrid(m, m.cover, 40.2, 24.2)).toBeGreaterThan(0.8);
    expect(sampleGrid(m, m.cover, 46, 24)).toBe(0);
  });

  test('parts replace the footprint only when they cover it', () => {
    const whole = { footprint: { outer: square.outer }, minHeight: 0, height: 20 };
    const small: Polygon = { outer: [[10, 10], [12, 10], [12, 12], [10, 12]] };
    expect(solids(building({ parts: [whole] })).map((s) => s.top)).toEqual([21]);
    expect(solids(building({ parts: [{ footprint: small, minHeight: 0, height: 20 }] })).map((s) => s.top)).toEqual([10, 21]);
  });

  test('a ray stops at the first building in its way', () => {
    const m = buildHeightMap(grid, () => 0, [building({ baseY: 0, height: 8, footprint: [{ outer: square.outer }] })], []);
    const d = clearDistance(m, 2, 4, 15, 1, 0, 0, 60);
    expect(d).toBeGreaterThan(7);
    expect(d).toBeLessThan(10);
    expect(clearDistance(m, 2, 9, 15, 1, 0, 0, 60)).toBe(60);
  });
});
