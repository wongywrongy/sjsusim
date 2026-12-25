import { describe, expect, it } from 'vitest';
import type { BuildingEntry, GameSystem, HeroProp, Manifest } from '../../shared/types';
import { stepPlayer } from '../player/sim';
import { FIXED_DT, PLAYER, createPlayerState, emptyCommand } from '../player/state';
import { composeSystems } from './compose';
import { BUILDING_LOD1_DISTANCE, PROP_LOD1_DISTANCE, checkProps, distanceTo, pickLod, placementsFrom, resolveModels, resolveProps } from './placements';
import { buildWorld } from './world';

const files = (present: Record<string, number>) => ({ has: (p: string) => p in present, size: (p: string) => present[p] ?? 0 });

function building(id: string, x: number, z: number, model?: BuildingEntry['model']): BuildingEntry {
  return {
    id,
    name: `Hall ${id}`,
    kind: 'university',
    tier: 'campus',
    campus: true,
    anchor: [x, 2, z],
    footprint: [{ outer: [[x - 30, z + 10], [x + 30, z + 10], [x + 30, z - 10], [x - 30, z - 10]] }],
    baseY: 2,
    height: 12,
    heightSource: 'default',
    levels: 3,
    roof: { shape: 'flat' },
    material: { wall: 'concrete', roof: 'roof_gravel' },
    collision: { type: 'footprint' },
    ...(model ? { model } : {}),
    sources: ['test'],
  };
}
const manifestOf = (...buildings: BuildingEntry[]): Manifest => ({ version: 1, y0: 0, buildings });

describe('model files', () => {
  it('a missing model file takes the model off the entry, with one warning', () => {
    const m = manifestOf(building('a', 0, 0, { path: 'models/a.glb' }), building('b', 100, 0, { path: 'models/b.glb' }), building('c', 200, 0));
    const warnings: string[] = [];
    const kept = resolveModels(m, files({ 'models/b.glb': 500 }), (w) => warnings.push(w));
    expect(kept.map((e) => e.id)).toEqual(['b']);
    expect(m.buildings[0]!.model).toBeUndefined();
    expect(m.buildings[1]!.model?.path).toBe('models/b.glb');
    expect(warnings).toHaveLength(1);
    expect(warnings[0]).toContain('models/a.glb');
  });

  it('an empty file counts as missing', () => {
    const m = manifestOf(building('a', 0, 0, { path: 'models/a.glb' }));
    expect(resolveModels(m, files({ 'models/a.glb': 0 }), () => {})).toHaveLength(0);
  });

  it('a missing lod1 file is dropped and the full model stays', () => {
    const m = manifestOf(building('a', 0, 0, { path: 'models/a.glb', lod1Path: 'models/a_lod1.glb' }));
    const warnings: string[] = [];
    resolveModels(m, files({ 'models/a.glb': 500 }), (w) => warnings.push(w));
    expect(m.buildings[0]!.model).toEqual({ path: 'models/a.glb' });
    expect(warnings[0]).toContain('lod1');
  });
});

describe('props.json', () => {
  const good: HeroProp = { id: 'statue', name: 'Statue', path: 'models/statue.glb', x: 66, z: -35, collision: [[64, -33], [68, -33], [68, -37], [64, -37]] };

  it('accepts a list and drops entries it cannot use, saying why', () => {
    const { props, dropped } = checkProps([good, { id: 'x' }, { id: 'statue', name: 'again', path: 'p.glb', x: 0, z: 0 }, { name: 'nameless', path: 'p.glb', x: 0, z: 0 }, { id: 'bad', name: 'b', path: 'p.glb', x: 0, z: 0, collision: [[0, 0], [1, 1]] }]);
    expect(props.map((p) => p.id)).toEqual(['statue']);
    expect(dropped).toEqual(['x: no path', 'statue: duplicate id', '(no id): no id', 'bad: bad collision outline']);
  });

  it('accepts an empty list and rejects something that is not a list', () => {
    expect(checkProps([]).props).toEqual([]);
    expect(() => checkProps({ statue: good })).toThrow(/list/);
    expect(() => checkProps(null)).toThrow(/list/);
  });

  it('a prop whose file is missing is left out; a missing lod1 is dropped from a copy', () => {
    const fountain: HeroProp = { id: 'fountain', name: 'Fountain', path: 'models/fountain.glb', lod1Path: 'models/fountain_lod1.glb', x: 0, z: 0 };
    const warnings: string[] = [];
    const kept = resolveProps([good, fountain], files({ 'models/fountain.glb': 900 }), (w) => warnings.push(w));
    expect(kept).toEqual([{ id: 'fountain', name: 'Fountain', path: 'models/fountain.glb', x: 0, z: 0 }]);
    expect(fountain.lod1Path).toBe('models/fountain_lod1.glb');
    expect(warnings).toHaveLength(2);
  });

  it("a prop's outline is a wall: the player is stopped at it and never gets inside", () => {
    const world = buildWorld(null, null, [good]);
    expect(world.props).toHaveLength(1);
    expect(world.collision.solidAt(66, -35)).toBe('prop:statue');
    const s = createPlayerState();
    s.x = 66;
    s.z = -20;
    s.yaw = 0; // north, straight at the statue's south edge at z = -33
    const cmd = { ...emptyCommand(), moveZ: 1, run: true, yaw: 0 };
    for (let i = 0; i < 600; i++) {
      stepPlayer(s, cmd, world, FIXED_DT);
      expect(world.collision.solidAt(s.x, s.z)).toBeNull();
    }
    expect(s.z).toBeCloseTo(-33 + PLAYER.radius, 2);
  });

  it('a prop without an outline does not block anything', () => {
    const world = buildWorld(null, null, [{ id: 'bench', name: 'Bench', path: 'models/bench.glb', x: 5, z: 5 }]);
    expect(world.collision.wallCount).toBe(0);
  });
});

describe('placements', () => {
  const m = manifestOf(building('a', 10, -20, { path: 'models/a.glb', lod1Path: 'models/a_lod1.glb', rotationYDeg: 90, scale: 2 }), building('b', 300, 0, { path: 'models/b.glb', lod1Distance: 200 }), building('c', 500, 0));
  const props: HeroProp[] = [
    { id: 'statue', name: 'Statue', path: 'models/statue.glb', lod1Path: 'models/statue_lod1.glb', x: 66, z: -35, rotationYDeg: -30, collision: [[64, -33], [68, -33], [68, -37], [64, -37]] },
    { id: 'arch', name: 'Arch', path: 'models/arch.glb', x: 1, z: 2, y: 7.5, lod1Distance: 40 },
  ];
  const list = placementsFrom(m, props, (x, z) => x / 10 + z / 100);

  it('lists buildings with a model and every prop', () => {
    expect(list.map((p) => p.id)).toEqual(['a', 'b', 'prop:statue', 'prop:arch']);
  });

  it('puts a building at its anchor with its rotation and scale, and a prop on the ground', () => {
    const [a, , statue, arch] = list;
    expect([a!.x, a!.y, a!.z]).toEqual([10, 2, -20]);
    expect(a!.rotationY).toBeCloseTo(Math.PI / 2);
    expect(a!.scale).toBe(2);
    expect(statue!.y).toBeCloseTo(66 / 10 - 35 / 100);
    expect(statue!.rotationY).toBeCloseTo(-Math.PI / 6);
    expect(arch!.y).toBe(7.5);
    expect(arch!.scale).toBe(1);
  });

  it('uses 120 m for buildings and 80 m for props unless the data says otherwise', () => {
    expect(BUILDING_LOD1_DISTANCE).toBe(120);
    expect(PROP_LOD1_DISTANCE).toBe(80);
    expect(list.map((p) => p.lod1Distance)).toEqual([120, 200, 80, 40]);
    expect(list.map((p) => p.lod1Path)).toEqual(['models/a_lod1.glb', null, 'models/statue_lod1.glb', null]);
  });

  it('measures distance to the edge of the thing, not to its centre', () => {
    const a = list[0]!;
    expect(a.radius).toBeCloseTo(Math.hypot(30, 10));
    expect(distanceTo(a, 10, 2, -20)).toBe(0); // standing at the anchor
    expect(distanceTo(a, 10 + a.radius + 50, 2, -20)).toBeCloseTo(50); // 50 m outside its circle
    expect(distanceTo(a, 10, 2 + 300, -20)).toBeCloseTo(300); // straight above
    expect(list[3]!.radius).toBe(0);
  });

  it('switches level of detail with a little slack so the edge does not flicker', () => {
    expect(pickLod(100, 120, 0)).toBe(0);
    expect(pickLod(121, 120, 0)).toBe(0); // 5% slack on the way out
    expect(pickLod(127, 120, 0)).toBe(1);
    expect(pickLod(121, 120, 1)).toBe(1);
    expect(pickLod(119, 120, 1)).toBe(0); // back as soon as it is inside the distance
  });
});

describe('which systems run', () => {
  const sys = (id: string): GameSystem => ({ id, init() {} });
  const base = [sys('light-placeholder'), sys('terrain-placeholder'), () => Promise.resolve({ default: sys('lazy-default') }), () => Promise.resolve({ system: sys('lazy-named') })];
  const ids = (r: { list: GameSystem[] }) => r.list.map((s) => s.id);

  it('runs the default list in order, importing lazy entries', async () => {
    const r = await composeSystems(base);
    expect(ids(r)).toEqual(['light-placeholder', 'terrain-placeholder', 'lazy-default', 'lazy-named']);
    expect(r.errors).toEqual([]);
    expect(r.warnings).toEqual([]);
  });

  it('replaces by id in the same place, drops with null and adds at the end', async () => {
    const r = await composeSystems(base, { replace: { 'light-placeholder': sys('light'), 'lazy-default': null, 'terrain-placeholder': () => Promise.resolve({ default: sys('ground') }) }, add: [sys('debug')] });
    expect(ids(r)).toEqual(['light', 'ground', 'lazy-named', 'debug']);
    expect(r.errors).toEqual([]);
    expect(r.warnings).toEqual([]);
  });

  it('an id that matches nothing is a warning, and the system still runs, at the end', async () => {
    const r = await composeSystems(base, { replace: { nope: sys('mine') } });
    expect(ids(r)).toEqual(['light-placeholder', 'terrain-placeholder', 'lazy-default', 'lazy-named', 'mine']);
    expect(r.warnings).toHaveLength(1);
    expect(r.warnings[0]).toContain('"nope"');
  });

  it('an entry that will not import is reported and the rest still run', async () => {
    const r = await composeSystems([sys('a'), () => Promise.reject(new Error('no such module')), sys('c')], { add: [() => Promise.resolve({ default: { id: 'broken' } as unknown as GameSystem })] });
    expect(ids(r)).toEqual(['a', 'c']);
    expect(r.errors).toHaveLength(2);
    expect(r.errors[0]).toContain('no such module');
  });

  it('a replacement that will not import leaves the original running', async () => {
    const r = await composeSystems(base, { replace: { 'light-placeholder': () => Promise.reject(new Error('typo')) } });
    expect(ids(r)[0]).toBe('light-placeholder');
    expect(r.errors).toHaveLength(1);
  });

  it('can start from another list, and says so when two systems share an id', async () => {
    const r = await composeSystems(base, { systems: [sys('only')], add: [sys('only')] });
    expect(ids(r)).toEqual(['only', 'only']);
    expect(r.warnings[0]).toContain('share the id');
  });
});
