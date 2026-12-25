import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import type { AreaFeature, PathFeature, PointFeature } from '../../../shared/types';
import { pathOnGround } from '../ground/classify';
import { SURF } from '../ground/surfaces';
import { isLamp } from '../lamps';
import { rng } from '../util/hash';
import { FURNITURE_KINDS, type FurnitureItem } from './items';
import { BOLLARD_SPACING, HOOPS_DEFAULT, HOOPS_MAX, HOOP_SPACING, RESCUE_RANGE, WALK_CLEARANCE, bearingOf, directionOf, emptyReport, placeFurniture, type PlaceInput } from './place';

const point = (id: string, kind: string, x: number, z: number, tags: Record<string, string> = {}): PointFeature => ({ id, kind, x, y: 0, z, tags });
const path = (id: string, kind: string, width: number, points: [number, number][], tags: Record<string, string> = {}): PathFeature => ({ id, kind, width, points, tags });
const row = (id: string, points: [number, number][], tags: Record<string, string> = { barrier: 'bollard' }): AreaFeature => ({ id, kind: 'bollard', line: true, polygon: { outer: points }, tags });

/** An east-west walk 2.5 m wide along z = 0, a mall 10 m wide along z = 40, a street along x = 60. */
const paths: PathFeature[] = [
  path('walk', 'footway', 2.5, [[-50, 0], [50, 0]]),
  path('mall', 'pedestrian', 10, [[-50, 40], [50, 40]]),
  path('street', 'residential', 8, [[60, -80], [60, 80]]),
  path('crossing', 'footway', 3, [[56, 20], [64, 20]], { footway: 'crossing' }),
  path('upstairs', 'footway', 2, [[-50, -30], [50, -30]], { level: '1' }),
];

const place = (points: PointFeature[], extra: Partial<PlaceInput> = {}): FurnitureItem[] => placeFurniture({ points, areas: [], paths, ...extra });
const one = (items: FurnitureItem[], id: string): FurnitureItem => {
  const found = items.find((i) => i.id === id);
  if (!found) throw new Error(`no item ${id}`);
  return found;
};
/** Smallest angle between two bearings, in degrees. */
const apart = (a: number, b: number): number => Math.abs(((a - b + 540) % 360) - 180);

function shuffled<T>(list: T[], seed: number): T[] {
  const out = list.slice();
  const next = rng(seed);
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(next() * (i + 1));
    [out[i], out[j]] = [out[j]!, out[i]!];
  }
  return out;
}

describe('bearings', () => {
  it('are compass bearings: north is -Z, east is +X', () => {
    expect(bearingOf(0, -1)).toBe(0);
    expect(bearingOf(1, 0)).toBe(90);
    expect(bearingOf(0, 1)).toBe(180);
    expect(bearingOf(-1, 0)).toBe(270);
    for (const b of [0, 37.5, 90, 180, 271.25, 359.99]) {
      const [dx, dz] = directionOf(b);
      expect(bearingOf(dx, dz)).toBeCloseTo(b, 2);
    }
  });
});

describe('placing furniture', () => {
  it('turns a bench beside a walk toward the walk and leaves it where it is mapped', () => {
    const items = place([point('n1', 'bench', 10, 4), point('n2', 'bench', -10, -6)]);
    expect(one(items, 'n1')).toMatchObject({ kind: 'bench', x: 10, z: 4, y: 0, bearing: 0 }); // south of the walk, looks north
    expect(one(items, 'n2')).toMatchObject({ x: -10, z: -6, bearing: 180 }); // north of it, looks south
  });

  it('moves a bench mapped on the walk to its own edge, facing across', () => {
    const report = emptyReport();
    const items = placeFurniture({ points: [point('n1', 'bench', 5, 0.6), point('n2', 'bench', 20, -1.3)], areas: [], paths }, report);
    const edge = 1.25 + WALK_CLEARANCE.bench!;
    expect(one(items, 'n1')).toMatchObject({ x: 5, bearing: 0 });
    expect(one(items, 'n1').z).toBeCloseTo(edge, 3);
    expect(one(items, 'n2')).toMatchObject({ x: 20, bearing: 180 });
    expect(one(items, 'n2').z).toBeCloseTo(-edge, 3);
    expect(report.moved).toBe(2);
    expect(report.maxMove).toBeCloseTo(edge - 0.6, 3);
  });

  it('puts a bench mapped exactly on the line on the northern edge, looking south', () => {
    const b = one(place([point('n1', 'bench', 0, 0)]), 'n1');
    expect(b.x).toBe(0);
    expect(b.z).toBeCloseTo(-(1.25 + WALK_CLEARANCE.bench!), 3);
    expect(b.bearing).toBe(180);
  });

  it('leaves what is mapped inside a wide mall in place, facing its middle', () => {
    expect(one(place([point('n1', 'bench', 0, 42)]), 'n1')).toMatchObject({ x: 0, z: 42, bearing: 0 });
    // on the mall's centre line there is no side to face: south
    expect(one(place([point('n2', 'waste_basket', 0, 40)]), 'n2')).toMatchObject({ kind: 'waste_bin', x: 0, z: 40, bearing: 180 });
  });

  it('never moves or filters a lamp post', () => {
    const lamps = [
      point('n1', 'street_lamp', 3, 0, { highway: 'street_lamp' }), // on the walk's line
      point('n2', 'street_lamp', 8, 1, { highway: 'street_lamp', indoor: 'yes', level: '2' }),
      point('n3', 'other', 200, 200, { highway: 'street_lamp' }), // inside a "building"
    ];
    const items = place(lamps, { surfaceAt: () => SURF.slab });
    expect(items.map((i) => i.id)).toEqual(['n1', 'n2', 'n3']);
    for (const p of lamps) expect(one(items, p.id)).toMatchObject({ kind: 'lamp_post', x: p.x, z: p.z });
    expect(one(items, 'n1').bearing).toBe(180); // on the line: front to the south
    expect(one(items, 'n2').bearing).toBe(0); // beside it: front to the walk
  });

  it('skips what is indoors, on another floor, inside a footprint or has no model, and says why', () => {
    const report = emptyReport();
    const items = placeFurniture(
      {
        points: [
          point('n1', 'table', 0, 10, { indoor: 'yes', level: '0' }),
          point('n2', 'table', 4, 10, { level: '1' }),
          point('n3', 'table', 8, 10, { level: '0' }),
          point('n4', 'bench', 100, 100),
          point('n5', 'bike_rack', 0, 12, { bicycle_parking: 'lockers', capacity: '8' }),
          point('n6', 'cafe', 0, 14, { amenity: 'cafe' }),
          point('n7', 'bench', Number.NaN, 0),
        ],
        areas: [row('w1', [[0, 20], [6, 20]], { barrier: 'bollard', bollard: 'flexible' })],
        paths,
        surfaceAt: (x) => (x > 90 ? SURF.slab : SURF.concrete),
      },
      report,
    );
    expect(items.map((i) => i.id)).toEqual(['n3']);
    expect(one(items, 'n3').kind).toBe('picnic_table');
    expect(report.skipped).toEqual({
      'picnic_table: indoor': 1,
      'picnic_table: on another floor': 1,
      'bench: inside a building footprint': 1,
      'bike_rack: bike lockers or shed (no model)': 1,
      'bench: no position': 1,
      'bollard: flexible lane posts (no model)': 1,
    });
  });

  it('draws a bike rack as a row of hoops along the walk', () => {
    const items = place([
      point('n1', 'bike_rack', 0, 6, { capacity: '8' }),
      point('n2', 'bike_rack', 20, 6),
      point('n3', 'bike_rack', -30, 6, { capacity: '30' }),
      point('n4', 'bike_rack', 40, 6, { capacity: '2' }),
    ]);
    const hoops = (id: string): FurnitureItem[] => items.filter((i) => i.id.startsWith(`${id}:`));
    expect(hoops('n1').map((h) => h.id)).toEqual(['n1:0', 'n1:1', 'n1:2', 'n1:3']);
    expect(hoops('n2')).toHaveLength(HOOPS_DEFAULT);
    expect(hoops('n3')).toHaveLength(HOOPS_MAX);
    expect(hoops('n4')).toHaveLength(1);
    const h = hoops('n1');
    // the walk runs east-west: the row does too, centred on the mapped point
    for (const x of h) expect(x).toMatchObject({ kind: 'bike_rack', z: 6, bearing: 90 });
    for (let i = 1; i < h.length; i++) expect(h[i]!.x - h[i - 1]!.x).toBeCloseTo(HOOP_SPACING, 3);
    expect((h[0]!.x + h[3]!.x) / 2).toBeCloseTo(0, 3);
  });

  it('spaces the bollards of a row evenly, ends included', () => {
    const items = placeFurniture({ points: [], areas: [row('w1', [[0, 20], [6, 20]]), row('w2', [[0, 30], [3, 30], [3, 34]])], paths });
    const w1 = items.filter((i) => i.id.startsWith('w1:'));
    expect(w1.map((i) => i.x)).toEqual([0, 1.5, 3, 4.5, 6]);
    for (const b of w1) expect(b).toMatchObject({ kind: 'bollard', z: 20 });
    // a bent row: 7 m of line, 6 bollards 1.4 m apart, one of them at neither corner
    const w2 = items.filter((i) => i.id.startsWith('w2:'));
    expect(w2).toHaveLength(Math.round(7 / BOLLARD_SPACING) + 1);
    expect(w2[0]).toMatchObject({ x: 0, z: 30 });
    expect(w2[w2.length - 1]).toMatchObject({ x: 3, z: 34 });
  });

  it('falls back to a road, then to the street grid', () => {
    // 10 m west of the street, no walk in range: faces the street
    expect(one(place([point('n1', 'waste_basket', 46, -70)]), 'n1').bearing).toBe(90);
    // nothing in range: along the grid (the street runs north-south), front to the south
    expect(one(place([point('n2', 'bench', -300, -300)]), 'n2').bearing).toBe(180);
    // the crossing and the walk on another floor turn nothing
    expect(one(place([point('n3', 'bench', 20, -31)]), 'n3').bearing).toBe(180);
  });

  it('gives the same list for the same data in any order', () => {
    const points = [
      point('n1', 'bench', 5, 0.6),
      point('n2', 'bike_rack', 0, 6, { capacity: '8' }),
      point('n3', 'street_lamp', 3, 0),
      point('n4', 'waste_basket', -20, 1),
      point('n5', 'table', 8, 10, { level: '0' }),
    ];
    const areas = [row('w1', [[0, 20], [6, 20]]), row('w2', [[0, 30], [3, 30], [3, 34]])];
    const a = placeFurniture({ points, areas, paths });
    expect(placeFurniture({ points, areas, paths })).toEqual(a);
    for (const seed of [1, 2, 3]) expect(placeFurniture({ points: shuffled(points, seed), areas: shuffled(areas, seed), paths: shuffled(paths, seed) })).toEqual(a);
    expect(a.map((i) => i.id)).toEqual(a.map((i) => i.id).sort());
    expect(new Set(a.map((i) => i.id)).size).toBe(a.length);
  });
});

describe('placing furniture on ground it knows', () => {
  const BLOCKED: number[] = [SURF.water, SURF.road, SURF.curb, SURF.slab, SURF.steps];
  const lane = path('lane', 'footway', 1.6, [[-50, 100], [50, 100]]);

  it('does not step a bench into a basin: it stands on the walk against that edge', () => {
    // south of the walk along z = 0 lies water
    const report = emptyReport();
    const surfaceAt = (_x: number, z: number): number => (z > 1.25 ? SURF.water : z >= -1.25 ? SURF.pavers : SURF.lawn);
    const b = one(placeFurniture({ points: [point('n1', 'bench', 5, 0.6)], areas: [], paths, surfaceAt: surfaceAt as PlaceInput['surfaceAt'] }, report), 'n1');
    expect(b.x).toBe(5);
    expect(b.z).toBeCloseTo(1.25 - WALK_CLEARANCE.bench!, 3);
    expect(b.bearing).toBe(0); // its back to the water, looking across the walk
    expect(Object.keys(report.adjusted)).toEqual(['bench: stands on the walk against its edge (water, a road, a curb or a building beyond)']);
    // the other way round nothing is in the way, and nothing is said
    const dry = emptyReport();
    expect(one(placeFurniture({ points: [point('n1', 'bench', 5, -0.6)], areas: [], paths, surfaceAt: surfaceAt as PlaceInput['surfaceAt'] }, dry), 'n1').z).toBeCloseTo(-1.25 - WALK_CLEARANCE.bench!, 3);
    expect(dry.adjusted).toEqual({});
  });

  it('crosses a walk too narrow to stand on, and stays put when neither side is free', () => {
    const roadSouth = (_x: number, z: number): number => (z > 100.8 ? SURF.road : SURF.concrete);
    const report = emptyReport();
    const b = one(placeFurniture({ points: [point('n1', 'bench', 0, 100.3)], areas: [], paths: [lane], surfaceAt: roadSouth as PlaceInput['surfaceAt'] }, report), 'n1');
    expect(b.z).toBeCloseTo(100 - 0.8 - WALK_CLEARANCE.bench!, 3);
    expect(b.bearing).toBe(180); // looks back across the walk
    expect(Object.keys(report.adjusted)).toEqual(['bench: put on the other side of the walk (water, a road, a curb or a building on its own side)']);

    const roadBoth = (_x: number, z: number): number => (Math.abs(z - 100) > 0.8 ? SURF.road : SURF.concrete);
    const stuck = emptyReport();
    const c = one(placeFurniture({ points: [point('n1', 'bench', 0, 100.3)], areas: [], paths: [lane], surfaceAt: roadBoth as PlaceInput['surfaceAt'] }, stuck), 'n1');
    expect(c).toMatchObject({ x: 0, z: 100.3 });
    expect(stuck.moved).toBe(0);
    expect(Object.keys(stuck.adjusted)).toEqual(['bench: left where it was mapped on the walk (no free ground beside it)']);
  });

  it('takes a bin off the carriageway to the nearest free ground', () => {
    // the street along x = 60 is 8 m wide
    const surfaceAt = (x: number): number => (Math.abs(x - 60) <= 4 ? SURF.road : SURF.concrete);
    const report = emptyReport();
    const input: PlaceInput = { points: [point('n1', 'waste_basket', 58, -70)], areas: [], paths, surfaceAt: surfaceAt as PlaceInput['surfaceAt'] };
    const b = one(placeFurniture(input, report), 'n1');
    expect(BLOCKED).not.toContain(surfaceAt(b.x));
    expect(b.x).toBeLessThan(56 - 0.3); // the whole bin, not just its middle
    expect(Math.hypot(b.x - 58, b.z + 70)).toBeLessThanOrEqual(RESCUE_RANGE + 0.002); // positions are rounded to the millimeter
    expect(apart(b.bearing, 90)).toBeLessThan(30); // still turned to the street
    expect(report.adjusted).toEqual({ 'waste_bin: moved off water, a road or a curb': 1 });
    expect(report.moved).toBe(1);
    expect(placeFurniture(input)).toEqual([b]);
    // nowhere to go within reach: it stays, and that is said
    const sea = emptyReport();
    expect(one(placeFurniture({ ...input, surfaceAt: () => SURF.water }, sea), 'n1')).toMatchObject({ x: 58, z: -70 });
    expect(sea.adjusted).toEqual({ [`waste_bin: left on water, a road or a curb (no free ground within ${RESCUE_RANGE} m)`]: 1 });
    expect(sea.moved).toBe(0);
    // a lamp post in the same place stays: lamps are never moved
    expect(one(placeFurniture({ ...input, points: [point('n2', 'street_lamp', 58, -70)] }), 'n2')).toMatchObject({ x: 58, z: -70 });
    // and bollards block roads on purpose
    const posts = placeFurniture({ ...input, points: [], areas: [row('w1', [[57, -60], [63, -60]])] });
    expect(posts.map((i) => i.x)).toEqual([57, 58.5, 60, 61.5, 63]);
  });

  it('slides a row of hoops clear of a building, and leaves out the hoops it cannot clear', () => {
    const rack = [point('n1', 'bike_rack', 0, 6, { capacity: '8' })];
    const wallEast = (x: number): number => (x > 1 ? SURF.slab : SURF.concrete);
    const report = emptyReport();
    const slid = placeFurniture({ points: rack, areas: [], paths, surfaceAt: wallEast as PlaceInput['surfaceAt'] }, report);
    expect(slid.map((h) => h.id)).toEqual(['n1:0', 'n1:1', 'n1:2', 'n1:3']);
    expect(slid.map((h) => h.x)).toEqual([-1.8, -0.9, 0, 0.9]);
    expect(report.adjusted).toEqual({ 'bike_rack: row slid along its line (a building, a road or a curb at one end)': 1 });
    expect(report.moved).toBe(1);
    expect(report.maxMove).toBeCloseTo(HOOP_SPACING / 2, 3);

    // walls on both sides, closer together than the row is long: the end hoops go, the others keep their ids
    const walls = (x: number): number => (Math.abs(x) > 1 ? SURF.slab : SURF.concrete);
    const tight = emptyReport();
    const kept = placeFurniture({ points: rack, areas: [], paths, surfaceAt: walls as PlaceInput['surfaceAt'] }, tight);
    expect(kept.map((h) => h.id)).toEqual(['n1:1', 'n1:2']);
    expect(kept.map((h) => h.x)).toEqual([-0.45, 0.45]);
    expect(tight.skipped).toEqual({ 'bike_rack: hoop inside a building footprint, on a road or on a curb': 2 });
  });

  it('turns a bench at a fountain toward it, from the far edge of the walk around it', () => {
    const circle = (r: number, n: number): [number, number][] => Array.from({ length: n + 1 }, (_, k) => [200 + r * Math.cos((2 * Math.PI * k) / n), 200 + r * Math.sin((2 * Math.PI * k) / n)]);
    const fountain: AreaFeature = { id: 'w9', kind: 'fountain', polygon: { outer: circle(5, 32) }, tags: { amenity: 'fountain' } };
    const ring = path('ring', 'footway', 2.5, circle(7, 128));
    const report = emptyReport();
    // mapped on the ring's inner half, east and north of the fountain; and one 30 m away that has nothing to do with it
    const items = placeFurniture({ points: [point('n1', 'bench', 206.6, 200), point('n2', 'bench', 200, 193.1), point('n3', 'bench', 230, 200)], areas: [fountain], paths: [ring] }, report);
    for (const [id, toward] of [['n1', 270], ['n2', 180]] as const) {
      const b = one(items, id);
      expect(Math.hypot(b.x - 200, b.z - 200)).toBeCloseTo(7 + 1.25 - WALK_CLEARANCE.bench!, 1);
      expect(apart(b.bearing, toward)).toBeLessThan(1);
    }
    expect(one(items, 'n3')).toMatchObject({ x: 230, z: 200, bearing: 270 }); // the nearest walk is the ring, to its west
    expect(report.adjusted).toEqual({ 'bench: faces the fountain it stands at': 2 });
    // a bin there is no bench: it steps to its own side as anywhere
    const bin = one(placeFurniture({ points: [point('n4', 'waste_basket', 206.6, 200)], areas: [fountain], paths: [ring] }), 'n4');
    expect(Math.hypot(bin.x - 200, bin.z - 200)).toBeCloseTo(7 - 1.25 - WALK_CLEARANCE.waste_bin!, 1);
  });
});

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const data = join(root, 'public', 'data');
const haveData = ['points.json', 'areas.json', 'paths.json'].every((f) => existsSync(join(data, f)));

describe.skipIf(!haveData)('furniture from public/data', () => {
  const json = <T>(name: string): T => JSON.parse(readFileSync(join(data, name), 'utf8')) as T;
  const input = (): PlaceInput => ({ points: json<PointFeature[]>('points.json'), areas: json<AreaFeature[]>('areas.json'), paths: json<PathFeature[]>('paths.json') });
  const real = input();
  const report = emptyReport();
  const items = placeFurniture(real, report);
  const byPoint = new Map(real.points.map((p) => [p.id, p]));

  it('stands one post on every mapped lamp, exactly there', () => {
    const lamps = real.points.filter((p) => isLamp(p) && Number.isFinite(p.x) && Number.isFinite(p.z));
    const posts = items.filter((i) => i.kind === 'lamp_post');
    expect(lamps.length).toBeGreaterThan(0);
    expect(posts.map((i) => i.id)).toEqual(lamps.map((p) => p.id).sort());
    for (const post of posts) {
      const p = byPoint.get(post.id)!;
      expect(post.x).toBeCloseTo(p.x, 3);
      expect(post.z).toBeCloseTo(p.z, 3);
    }
  });

  it('gives every item a unique id, a known kind and a bearing in [0, 360)', () => {
    expect(new Set(items.map((i) => i.id)).size).toBe(items.length);
    expect(items.map((i) => i.id)).toEqual(items.map((i) => i.id).sort());
    for (const i of items) {
      expect(FURNITURE_KINDS).toContain(i.kind);
      expect(Number.isFinite(i.x) && Number.isFinite(i.z)).toBe(true);
      expect(i.bearing).toBeGreaterThanOrEqual(0);
      expect(i.bearing).toBeLessThan(360);
      expect(i.y).toBe(0);
    }
  });

  it('leaves indoor tables out', () => {
    for (const i of items) {
      if (i.kind !== 'picnic_table') continue;
      const tags = byPoint.get(i.id)!.tags;
      expect(tags['indoor'] === undefined || tags['indoor'] === 'no').toBe(true);
    }
    const indoor = real.points.filter((p) => p.kind === 'table' && p.tags['indoor'] === 'yes').length;
    expect(report.skipped['picnic_table: indoor'] ?? 0).toBeGreaterThanOrEqual(indoor);
  });

  it('keeps racks and bollard rows evenly spaced, and what it moves close to the map', () => {
    const groups = new Map<string, FurnitureItem[]>();
    for (const i of items) {
      const cut = i.id.indexOf(':');
      if (cut < 0) continue;
      const key = i.id.slice(0, cut);
      let list = groups.get(key);
      if (!list) groups.set(key, (list = []));
      list[Number(i.id.slice(cut + 1))] = i;
    }
    let racks = 0;
    let rows = 0;
    for (const list of groups.values()) {
      const whole = list.filter(Boolean);
      const rack = whole[0]!.kind === 'bike_rack';
      if (rack) racks++;
      else rows++;
      if (rack) expect(whole.length).toBeLessThanOrEqual(HOOPS_MAX);
      for (let k = 1; k < list.length; k++) {
        if (!list[k] || !list[k - 1]) continue;
        const d = Math.hypot(list[k]!.x - list[k - 1]!.x, list[k]!.z - list[k - 1]!.z);
        if (rack) expect(d).toBeCloseTo(HOOP_SPACING, 2);
        else {
          // straight-line distance between neighbours: at most the spacing along the line
          expect(d).toBeGreaterThan(0.5);
          expect(d).toBeLessThan(BOLLARD_SPACING * 1.5 + 0.01);
        }
      }
    }
    expect(racks).toBeGreaterThan(0);
    expect(rows).toBeGreaterThan(0);
    // nothing is moved further than across an ordinary walk
    expect(report.maxMove).toBeLessThan(2 + Math.max(...Object.values(WALK_CLEARANCE)) + 0.01);
    for (const i of items) {
      const p = byPoint.get(i.id);
      if (p && (i.kind === 'bench' || i.kind === 'waste_bin')) expect(Math.hypot(i.x - p.x, i.z - p.z)).toBeLessThanOrEqual(report.maxMove + 1e-3);
    }
  });

  it('does not depend on the order of the files', () => {
    expect(placeFurniture(input())).toEqual(items);
    const mixed = input();
    expect(placeFurniture({ points: shuffled(mixed.points, 7), areas: shuffled(mixed.areas, 8), paths: shuffled(mixed.paths, 9) })).toEqual(items);
  });

  it('turns every bench so that it looks at a walk', () => {
    // Independent of the placement code: walk forward from the bench and meet the centre line of a walk.
    const walks = real.paths.filter((p) => ['footway', 'path', 'pedestrian', 'cycleway', 'bridleway', 'track'].includes(p.kind) && pathOnGround(p) === null && p.tags['footway'] !== 'crossing');
    const toLine = (x: number, z: number): number => {
      let best = Infinity;
      for (const p of walks) {
        for (let k = 1; k < p.points.length; k++) {
          const a = p.points[k - 1]!;
          const c = p.points[k]!;
          const ex = c[0] - a[0];
          const ez = c[1] - a[1];
          const len2 = ex * ex + ez * ez;
          if (len2 < 1e-9) continue;
          const t = Math.max(0, Math.min(1, ((x - a[0]) * ex + (z - a[1]) * ez) / len2));
          best = Math.min(best, Math.hypot(x - a[0] - ex * t, z - a[1] - ez * t));
        }
      }
      return best;
    };
    const benches = items.filter((i) => i.kind === 'bench');
    expect(benches.length).toBeGreaterThan(0);
    for (const b of benches) {
      if (toLine(b.x, b.z) > 20) continue; // nothing to look at: the grid fallback
      const [dx, dz] = directionOf(b.bearing);
      let nearestAhead = Infinity;
      for (let s = 0; s <= 30; s += 0.05) nearestAhead = Math.min(nearestAhead, toLine(b.x + dx * s, b.z + dz * s));
      expect(nearestAhead).toBeLessThan(0.1);
      // and it does not stand on that walk: its middle keeps clear of the line
      expect(toLine(b.x, b.z)).toBeGreaterThan(0.3 + WALK_CLEARANCE.bench!);
    }
  });
});
