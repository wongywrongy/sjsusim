import { describe, expect, it } from 'vitest';
import type { AreaFeature, PathFeature, XZ } from '../../shared/types';
import { SURF_NAMES } from '../nature/ground/surfaces';
import { FROM_NATURE, buildSurfaceMap, fromDrawnGround } from './surface';
import { SURFACES } from './tuning';

const path = (id: string, kind: string, points: XZ[], width: number, tags: Record<string, string> = {}): PathFeature => ({ id, kind, points, width, tags, surface: tags['surface'] });
const area = (id: string, kind: string, outer: XZ[], tags: Record<string, string> = {}, holes?: XZ[][]): AreaFeature => ({ id, kind, polygon: { outer, holes }, tags });
const box = (x0: number, z0: number, x1: number, z1: number): XZ[] => [[x0, z0], [x1, z0], [x1, z1], [x0, z1]];

describe('surface map', () => {
  const at = buildSurfaceMap(
    [
      path('w1', 'pedestrian', [[0, 0], [100, 0]], 12),
      path('w2', 'footway', [[50, -40], [50, 40]], 2.5, { surface: 'concrete' }),
      path('w3', 'residential', [[-60, -80], [160, -80]], 12, { surface: 'asphalt' }),
      path('w4', 'footway', [[20, -50], [20, -30]], 3, { surface: 'paving_stones' }),
      path('w5', 'corridor', [[0, 60], [30, 60]], 3),
      path('w6', 'footway', [[0, 70], [30, 70]], 3, { tunnel: 'yes' }),
      path('w7', 'steps', [[50, 20], [50, 24]], 2.5),
    ],
    [area('a0', 'campus', box(-20, -60, 120, 90)), area('a1', 'grass', box(0, 8, 100, 50), {}, [box(70, 20, 80, 30)]), area('a2', 'garden', box(82, 20, 90, 30))],
  );

  it('knows malls, walks, brick, streets, lawns, beds and stairs', () => {
    expect(at(30, 3)).toBe('plates');
    expect(at(50.9, 10)).toBe('concrete');
    expect(at(20, -40)).toBe('brick');
    expect(at(0, -76)).toBe('asphalt');
    expect(at(30, 20)).toBe('grass');
    expect(at(86, 25)).toBe('mulch');
    expect(at(50, 22)).toBe('steps');
  });

  it('changes at the edge of a path, not a meter later', () => {
    expect(at(51.24, 30)).toBe('concrete');
    expect(at(51.26, 30)).toBe('grass');
  });

  it('leaves out holes, corridors and tunnels, and tells campus earth from city pavement', () => {
    expect(at(75, 25)).toBe('soil');
    expect(at(15, 60)).toBe('soil');
    expect(at(15, 70)).toBe('soil');
    expect(at(-100, 300)).toBe('concrete');
  });
});

describe('the drawn ground', () => {
  it('has a feel for every surface class of the nature track, in the same order', () => {
    expect(FROM_NATURE.map(([name]) => name)).toEqual(SURF_NAMES);
    for (const [, id] of FROM_NATURE) expect(SURFACES[id]).toBeDefined();
  });

  it('answers from the drawn ground, and from the map where nothing is drawn', () => {
    const at = fromDrawnGround({ sample: (x, _z, out) => ((out.surf = 1), x < 10) }, () => 'brick');
    expect(at(0, 0)).toBe('grass');
    expect(at(20, 0)).toBe('brick');
  });
});
