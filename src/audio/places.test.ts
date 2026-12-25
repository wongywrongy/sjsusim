/** Surfaces, streets and places, against the real map data. */
import { existsSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { AreaFeature, PathFeature, RoadGraph, RoadLane } from '../../shared/types';
import { OFF, ambienceMix, emptyMix } from './mix';
import { type PlaceData, type PlaceInfo, Places, emptyPlace } from './places';
import { emptyStreetPoint, nearestOnStreet, streetsFromPaths, streetsFromRoads } from './streets';
import { SurfaceMap, pathSurface, surfaceFromGround, surfaceFromTag } from './surface';
import type { Surface } from './types';

const read = <T>(name: string): T => JSON.parse(readFileSync(`public/data/${name}.json`, 'utf8')) as T;
const data: PlaceData = { paths: read('paths'), areas: read('areas'), points: read('points'), trees: read('trees'), manifest: read('manifest') };
const places = new Places(data);
/** The same with the lanes and signals the game uses. */
const ROADS = 'public/data/nav/roads.json';
const withRoads = existsSync(ROADS) ? new Places({ ...data, roads: read('nav/roads') }) : null;
const at = (x: number, z: number): PlaceInfo => places.info(x, z, emptyPlace());

const path = (over: Partial<PathFeature> & Pick<PathFeature, 'points'>): PathFeature => ({ id: 'w1', kind: 'footway', width: 3, tags: {}, ...over }) as PathFeature;
const area = (kind: string, outer: [number, number][], more: Partial<AreaFeature> = {}): AreaFeature => ({ id: 'a1', kind, tags: {}, polygon: { outer }, ...more }) as AreaFeature;
const square = (r: number): [number, number][] => [[-r, -r], [r, -r], [r, r], [-r, r]];

describe('surface lookup on campus', () => {
  // What OpenStreetMap says at these spots.
  const spots: [string, number, number, Surface][] = [
    ['the Tower Lawn', -30, 40, 'grass'],
    ['the middle of 4th Street', -243, -56, 'asphalt'],
    ['El Paseo de Cesar Chavez', 100, -140, 'concrete'],
    ['a walk across the lawn', -55, 45, 'concrete'],
    ['the rose garden', 5, -53, 'dirt'],
    ['the terrace of the library', -203, -37, 'concrete'],
    ['the pavement at 4th and San Fernando', -234, -62, 'concrete'],
  ];
  it.each(spots)('%s', (_, x, z, surface) => expect(places.surface.at(x, z)).toBe(surface));

  it('gives every tagged street its own tag', () => {
    let checked = 0;
    for (const p of data.paths) {
      if (p.kind !== 'secondary' && p.kind !== 'tertiary' && p.kind !== 'residential') continue;
      const wanted = surfaceFromTag(p.surface);
      if (!wanted || (p.tags.layer ?? '0') !== '0') continue;
      const [a, b] = [p.points[0]!, p.points[1]!];
      if (places.surface.at((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) === wanted) checked++;
    }
    expect(checked).toBeGreaterThan(80);
  });
});

describe('surface rules', () => {
  it('reads OSM tags', () => {
    const cases: [string | undefined, Surface | null][] = [['asphalt', 'asphalt'], ['concrete:plates', 'concrete'], ['paving_stones', 'paving'], ['bricks', 'paving'], ['woodchips', 'dirt'], ['compacted', 'dirt'], ['grass', 'grass'], ['paved', null], [undefined, null]];
    for (const [tag, surface] of cases) expect(surfaceFromTag(tag)).toBe(surface);
    expect(pathSurface(path({ points: [], surface: 'paved' }))).toBe('concrete');
    expect(pathSurface(path({ points: [], kind: 'service' }))).toBe('asphalt');
  });

  it('puts a street over a walk, a walk over a lawn, a small area over a large one', () => {
    const lawn = area('grass', square(50));
    const bed = area('garden', square(5), { id: 'a2' });
    const walk = path({ points: [[-60, 20], [60, 20]] });
    const street = path({ id: 'w2', kind: 'secondary', width: 10, points: [[30, -60], [30, 60]] });
    const map = new SurfaceMap([walk, street], [lawn, bed]);
    expect(map.at(-20, -20)).toBe('grass');
    expect(map.at(0, 0)).toBe('dirt');
    expect(map.at(-20, 20)).toBe('concrete');
    expect(map.at(-20, 22)).toBe('grass');
    expect(map.at(30, 20)).toBe('asphalt');
    expect(map.at(200, 200)).toBe('concrete');
  });

  it('ignores corridors, tunnels and holes', () => {
    const lawn = area('grass', square(50), { polygon: { outer: square(50), holes: [square(5)] } });
    const map = new SurfaceMap([path({ kind: 'corridor', points: [[-60, 20], [60, 20]] }), path({ tags: { tunnel: 'yes' }, points: [[-60, -20], [60, -20]] })], [lawn]);
    expect(map.at(20, 20)).toBe('grass');
    expect(map.at(20, -20)).toBe('grass');
    expect(map.at(0, 0)).toBe('concrete');
  });

  it('understands what the drawn ground and the bike call things, and says so when it does not', () => {
    expect(surfaceFromGround('lawn')).toBe('grass');
    expect(surfaceFromGround('pavers')).toBe('paving');
    expect(surfaceFromGround('road')).toBe('asphalt');
    expect(surfaceFromGround('soil')).toBe('dirt');
    expect(surfaceFromGround('something new')).toBeNull();
    expect(surfaceFromGround(undefined)).toBeNull();
  });
});

describe('streets', () => {
  it('finds one-way 4th Street and both sides of San Fernando in the map', () => {
    const streets = streetsFromPaths(data.paths);
    const near = streets.map((s) => ({ s, d: nearestOnStreet(s, -234, -62, emptyStreetPoint()).distance })).filter((q) => q.d < 30);
    expect(near.filter((q) => q.s.name === 'South 4th Street')).toHaveLength(1);
    expect(near.filter((q) => q.s.name === 'East San Fernando Street')).toHaveLength(2);
    for (const { s } of near) expect(s.flow).toBeGreaterThan(100);
  });

  const lane = (over: Partial<RoadLane> & Pick<RoadLane, 'id' | 'points'>): RoadLane => ({ way: 'w1', kind: 'secondary', name: 'A Street', use: 'car', width: 3.3, speed: 11, ...over });
  const roads: Pick<RoadGraph, 'lanes' | 'junctions' | 'turns'> = {
    lanes: [
      lane({ id: 'a1', points: [[0, 0], [100, 0]], right: 'a2', to: 'j' }),
      lane({ id: 'a2', points: [[0, 3.3], [100, 3.3]], left: 'a1', to: 'j' }),
      lane({ id: 'b1', points: [[100, -3.3], [0, -3.3]] }),
      lane({ id: 'c1', points: [[0, 6], [100, 6]], use: 'bike' }),
      lane({ id: 'd1', way: 'w2', kind: 'service', name: undefined, points: [[50, 10], [50, 60]] }),
    ],
    turns: [
      { id: 't1', junction: 'j', from: 'a1', to: 'x', kind: 'left', points: [[100, 0], [110, -10]] },
      { id: 't2', junction: 'j', from: 'a2', to: 'y', kind: 'straight', points: [[100, 3.3], [120, 3.3]] },
    ],
    junctions: [{ id: 'j', x: 100, z: 0, control: 'signal', phases: [{ green: 30, yellow: 4, allRed: 1 }, { green: 20, yellow: 4, allRed: 1 }] }],
  };

  it('bundles the lanes of the shared road graph by direction, takes over its signals, leaves out bikes and driveways', () => {
    const [one, other, ...rest] = streetsFromRoads(roads).sort((p, q) => q.lanes - p.lanes);
    expect(rest).toHaveLength(0);
    expect(one).toMatchObject({ name: 'A Street', lanes: 2, flow: 600, speed: 11, cycle: 60, green: 0.5 });
    expect(one!.offset).toBeCloseTo(1.65);
    expect(other).toMatchObject({ lanes: 1, flow: 300 });
    expect(nearestOnStreet(other!, 50, 0, emptyStreetPoint()).tx).toBe(-1);
    // Lanes end at the stop line; the street goes on across the junction.
    expect(nearestOnStreet(one!, 115, 3.3, emptyStreetPoint()).distance).toBeCloseTo(0);
  });

  it('prefers the road graph once it has lanes', () => {
    expect(new Places({ ...data, roads }).streets).toHaveLength(2);
    expect(new Places({ ...data, roads: { lanes: [], junctions: [], turns: [] } }).streets.length).toBe(places.streets.length);
  });

  it.runIf(withRoads)('hears the same city through the real road graph as through the map', () => {
    for (const [x, z] of [[-234, -62], [-170, 50], [500, -75], [-30, 40], [100, -140], [197, 144]] as const) {
      expect(Math.abs(withRoads!.info(x, z, emptyPlace()).trafficDb - at(x, z).trafficDb)).toBeLessThan(1.5);
    }
    // No car is made up on the service lanes inside campus.
    const paseo = withRoads!.streets.filter((s) => nearestOnStreet(s, 100, -140, emptyStreetPoint()).distance < 90);
    expect(paseo).toHaveLength(0);
  });
});

describe('places', () => {
  it('is loud at the kerb, quiet in the middle of campus, quietest inside a courtyard', () => {
    const kerb = at(-234, -62);
    const lawn = at(-30, 40);
    const courtyard = at(197, 144);
    expect(kerb.trafficDb).toBeGreaterThan(-3);
    expect(lawn.trafficDb).toBeLessThan(-18);
    expect(courtyard.trafficDb).toBeLessThan(-20);
    expect(courtyard.open).toBeLessThan(0.2);
    expect(lawn.open).toBeGreaterThan(0.8);
  });

  it('grows steadily towards 4th, 10th and San Fernando', () => {
    for (const line of [[[-120, 20], [-150, 30], [-165, 40]], [[430, -110], [460, -95], [490, -80]], [[100, -140], [80, -170], [62, -197], [50, -215]]] as [number, number][][]) {
      const db = line.map(([x, z]) => at(x, z).trafficDb);
      for (let i = 1; i < db.length; i++) expect(db[i]!).toBeGreaterThan(db[i - 1]!);
    }
  });

  it('hears traffic from the side it is on', () => {
    // 4th Street lies to the west of the library terrace, San Fernando to the north-west of the paseo.
    expect(at(-203, -37).trafficX).toBeLessThan(-0.3);
    expect(at(100, -140).trafficZ).toBeLessThan(-0.3);
  });

  it('has people at the Union and the library, and leaves near trees only', () => {
    expect(at(187, -92).meal).toBeGreaterThan(0.8);
    expect(at(-203, -37).study).toBeGreaterThan(0.5);
    expect(at(-30, 40).meal).toBeLessThan(0.05);
    expect(at(5, -53).trees).toBeGreaterThan(at(375, 25).trees + 0.5);
  });

  it('never works out more than the cells it is allowed to', () => {
    const p = new Places(data);
    p.info(0, 0, emptyPlace(), 1);
    expect(p.cellCount).toBe(1);
    p.info(0, 0, emptyPlace(), 1);
    expect(p.cellCount).toBe(2);
  });
});

describe('the mix', () => {
  const mix = (x: number, z: number, hours: number, realCars = false) => ({ ...ambienceMix(at(x, z), hours, 0.25, emptyMix(), realCars) });

  it('has birds by day, crickets in the evening, people when they are awake', () => {
    expect(mix(-30, 40, 8).birds).toBeGreaterThan(0.1);
    expect(mix(-30, 40, 21).birds).toBe(0);
    expect(mix(-30, 40, 12).crickets).toBe(OFF);
    expect(mix(-30, 40, 21).crickets).toBeGreaterThan(-4);
    expect(mix(187, -92, 12.5).people).toBeGreaterThan(-3);
    expect(mix(187, -92, 3).people).toBe(OFF);
  });

  it('leaves the kerb to real cars but keeps the city', () => {
    const [own, shared] = [mix(-234, -62, 17), mix(-234, -62, 17, true)];
    expect(own.avenue).toBeGreaterThan(-4);
    expect(shared.avenue).toBeLessThanOrEqual(-10);
    expect(shared.city).toBe(own.city);
    expect(shared.avenueTone).toBeLessThan(own.avenueTone);
  });

  it('follows the wind', () => {
    const calm = ambienceMix(at(5, -53), 12, 0.05, emptyMix()).wind;
    const gust = ambienceMix(at(5, -53), 12, 0.5, emptyMix()).wind;
    expect(gust - calm).toBeGreaterThan(6);
  });
});
