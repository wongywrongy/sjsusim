import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import type { PointFeature, Polygon } from '../../../shared/types';
import { isLamp, isStreetLight } from '../lamps';
import { insideBuilding, lightOf, mappedPoints, PROPS_INDEX, SAME_BIN, surveyedItems, type PropsFile } from './fixed';
import { LAMP_KINDS, PROP_KINDS } from './items';

const point = (id: string, kind: string, x: number, z: number, tags: Record<string, string> = {}): PointFeature => ({ id, kind, x, y: 0, z, tags });
const garage: Polygon = { outer: [[0, 0], [40, 0], [40, 40], [0, 40]], holes: [[[10, 10], [20, 10], [20, 20], [10, 20]]] };

describe('surveyed furniture', () => {
  it('reads the list, sorted by id, and leaves out what makes no sense', () => {
    const file: PropsFile = {
      items: [
        { id: 'b', kind: 'mall_lamp', x: 1, z: 2, bearing: 90 },
        { id: 'a', kind: 'precast_bin', x: 3, z: 4, bearing: 0 },
        { id: 'a', kind: 'precast_bin', x: 9, z: 9, bearing: 0 },
        { id: 'c', kind: 'no_such_kind', x: 0, z: 0, bearing: 0 },
        { id: 'd', kind: 'mall_lamp', x: 'east', z: 0 },
        null,
      ],
    };
    expect(surveyedItems(file)).toEqual([
      { id: 'a', kind: 'precast_bin', x: 3, z: 4, y: 0, bearing: 0 },
      { id: 'b', kind: 'mall_lamp', x: 1, z: 2, y: 0, bearing: 90 },
    ]);
    expect(surveyedItems(null)).toEqual([]);
    expect(surveyedItems({ items: 'nothing' })).toEqual([]);
  });

  it('knows a courtyard from a roof', () => {
    expect(insideBuilding([garage], 5, 5)).toBe(true);
    expect(insideBuilding([garage], 15, 15)).toBe(false);
    expect(insideBuilding([garage], 50, 5)).toBe(false);
  });

  it('leaves out roof lamps and what the survey has at the same spot', () => {
    const surveyed = surveyedItems({
      items: [
        { id: 'bin', kind: 'precast_bin', x: 100, z: 100, bearing: 0 },
        { id: 'lamp', kind: 'plaza_lamp', x: 200, z: 100, bearing: 0 },
      ],
    });
    const points = [
      point('n1', 'street_lamp', 5, 5),
      point('n2', 'street_lamp', 60, 5),
      point('n3', 'street_lamp', 203, 100),
      point('n4', 'waste_basket', 100 + SAME_BIN - 0.1, 100),
      point('n5', 'waste_basket', 100 + SAME_BIN + 0.1, 100),
      point('n6', 'bench', 100, 100),
      point('n7', 'street_lamp', Number.NaN, 0),
    ];
    const out = mappedPoints(points, surveyed, [garage], isLamp);
    expect(out.points.map((p) => p.id)).toEqual(['n2', 'n5', 'n6', 'n7']);
    expect(out.skipped).toEqual({
      'lamp_post: mapped on the roof deck of a building': 1,
      'lamp_post: a surveyed lamp stands there': 1,
      'waste_bin: a surveyed bin stands there': 1,
    });
  });

  it('puts the light of a lamp on an arm in front of the post', () => {
    const model = { light: [0, 4.61, 0.66] };
    const east = lightOf({ x: 10, z: 20, bearing: 90 }, model)!;
    expect(east.x).toBeCloseTo(10.66, 6);
    expect(east.z).toBeCloseTo(20, 6);
    expect(east.height).toBe(4.61);
    const north = lightOf({ x: 10, z: 20, bearing: 0 }, model)!;
    expect(north.x).toBeCloseTo(10, 6);
    expect(north.z).toBeCloseTo(19.34, 6);
    expect(lightOf({ x: 0, z: 0, bearing: 0 }, {})).toBeNull();
  });

  it('does not take a city street light for a campus lamp', () => {
    expect(isLamp(point('n1', 'street_lamp', 0, 0, { highway: 'street_lamp' }))).toBe(true);
    expect(isLamp(point('n1', 'street_lamp', 0, 0, { lamp_mount: 'straight_mast', height: '4' }))).toBe(true);
    const city: Record<string, string>[] = [{ lamp_mount: 'bent_mast' }, { height: '9.1' }, { lamp_mount: 'cast_steel_mast;arm' }];
    for (const tags of city) {
      const p = point('c1', 'street_lamp', 0, 0, { highway: 'street_lamp', ...tags });
      expect(isStreetLight(p)).toBe(true);
      expect(isLamp(p)).toBe(false);
    }
    expect(isLamp(point('c2', 'street_light', 0, 0, { highway: 'street_lamp' }))).toBe(false);
  });
});

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const file = join(ROOT, 'public', PROPS_INDEX);

describe.skipIf(!existsSync(file))('the shipped survey', () => {
  const props = JSON.parse(existsSync(file) ? readFileSync(file, 'utf8') : '{}') as PropsFile;
  const read = <T>(path: string): T => JSON.parse(readFileSync(join(ROOT, 'public', path), 'utf8')) as T;

  it('has a model with both files for every kind it places', () => {
    const items = surveyedItems(props);
    expect(items.length).toBe((props.items as unknown[]).length);
    expect(items.length).toBeGreaterThan(100);
    for (const kind of new Set(items.map((i) => i.kind))) {
      const model = props.models?.[kind];
      expect(PROP_KINDS).toContain(kind);
      for (const lod of ['lod0', 'lod1'] as const) expect(existsSync(join(ROOT, 'public', props.dir!, model!.files![lod]!)), `${kind} ${lod}`).toBe(true);
      if (LAMP_KINDS.has(kind)) expect(lightOf(items[0]!, model)).not.toBeNull();
    }
    expect(items.every((i) => !i.id.includes(':'))).toBe(true);
  });

  it('takes the place of ten mapped bins, and the ten lamps on garage roofs are gone', () => {
    const points = read<PointFeature[]>('data/points.json');
    const footprints = read<{ buildings: { footprint: Polygon[] }[] }>('data/manifest.json').buildings.flatMap((b) => b.footprint);
    const out = mappedPoints(points, surveyedItems(props), footprints, isLamp);
    // points.json grows with every city layer (164 city lamp posts came in on 2026-12-25), so no exact totals here
    expect(out.skipped['waste_bin: a surveyed bin stands there']).toBeGreaterThanOrEqual(10);
    expect(out.skipped['lamp_post: mapped on the roof deck of a building']).toBeGreaterThanOrEqual(10);
    const lamps = out.points.filter(isLamp).length;
    expect(lamps).toBeGreaterThanOrEqual(25);
    expect(lamps).toBeLessThan(points.filter(isLamp).length);
  });
});
