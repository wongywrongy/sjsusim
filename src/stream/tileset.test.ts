import { createHash } from 'node:crypto';
import { inflateRawSync } from 'node:zlib';
import { deflateSync } from 'three/addons/libs/fflate.module.js';
import { describe, expect, it } from 'vitest';
import type { BuildingEntry, Polygon, XZ } from '../../shared/types';
import { FORMAT_VERSION, type GpuTile, decodeTile, openFile } from './format';
import { reconcile } from './reconcile';
import { type FileInfo, REGION_TILES, TILE_SIZE, checkIndex, checkRegion, regionIdOf, regionOfTile, regionOrigin, tileIdOf, tileOrigin } from './tile-index';
import { type Previous, type Tileset, buildTileset } from './tileset';

/** A w x d building with its middle at (x, z), standing on y. Corners counter-clockwise seen from above. */
function building(id: string, x: number, z: number, w: number, d: number, height: number, over: Partial<BuildingEntry> = {}): BuildingEntry {
  const footprint: Polygon[] = [{ outer: [[x - w / 2, z + d / 2], [x + w / 2, z + d / 2], [x + w / 2, z - d / 2], [x - w / 2, z - d / 2]] }];
  const y = over.baseY ?? 0;
  return {
    id, name: null, kind: 'house', tier: 'backdrop', campus: false, anchor: [x, y, z], footprint, baseY: y, height, heightSource: 'lidar', levels: null, roof: { shape: 'flat' },
    material: { wall: 'stucco', roof: 'gravel' }, collision: { type: 'footprint' }, sources: ['test'], ...over,
  };
}

/** Two regions, four tiles, every kind of roof the kit makes simply, one building with a model. */
const TOWN: BuildingEntry[] = [
  building('w10', 20, 30, 14, 10, 6, { roof: { shape: 'gabled', ridgeHeight: 2.4, ridgeAzimuthDeg: 90 } }),
  building('w11', 60, 34, 30, 18, 12.5, { kind: 'university', campus: true, tier: 'campus', baseY: 1.25 }),
  building('w12', 130, 40, 40, 24, 21, { kind: 'apartments' }),
  building('w9', 150, 220, 9, 11, 4.2, { roof: { shape: 'hipped', ridgeHeight: 1.8 } }),
  building('r7', -40, -30, 18, 12, 9, { kind: 'commercial' }),
  building('w13', 40, 70, 20, 20, 10, { model: { path: 'models/landmarks/x.glb' } }),
];
const FRONTS = new Map<string, XZ>([['w10', [0, 1]], ['w12', [0.6000001, -0.8]]]);

const deflateRaw = (d: Uint8Array): Uint8Array => deflateSync(d, { level: 9, mem: 9 });
const build = (entries: readonly BuildingEntry[], previous: Previous | null = null, kit = 'kit'): Tileset => buildTileset(entries, FRONTS, { deflateRaw, kit, previous });
const sha = (b: Uint8Array): string => createHash('sha256').update(b).digest('hex');
const hashes = (files: Map<string, Uint8Array>): Record<string, string> => Object.fromEntries([...files].map(([n, b]) => [n, sha(b)] as const).sort(([a], [b]) => (a < b ? -1 : 1)));
const open = async (set: Tileset, name: string): Promise<GpuTile> => decodeTile(await openFile(set.files.get(name)!, (b) => new Uint8Array(inflateRawSync(b))));

/** A folder with what one build after another has written: what the next build finds. */
class Folder {
  readonly files = new Map<string, Uint8Array>();
  private last: Tileset | null = null;

  build(entries: readonly BuildingEntry[], kit = 'kit'): Tileset {
    const { last } = this;
    const set = build(entries, last && { index: last.index, regions: last.regions, has: (f: Pick<FileInfo, 'file'>) => this.files.has(f.file) }, kit);
    for (const [n, b] of set.files) this.files.set(n, b);
    for (const n of [...this.files.keys()]) if (!set.files.has(n) && !set.kept.has(n)) this.files.delete(n);
    this.last = set;
    return set;
  }
}

describe('the grid', () => {
  it('goes on in every direction, with the same names for the same places', () => {
    expect([tileIdOf(0, 0), tileIdOf(95.99, -0.01), tileIdOf(-96, 96), tileIdOf(5000, -7000)]).toEqual(['x0z0', 'x0z-1', 'x-1z1', 'x52z-73']);
    expect(tileIdOf(-0, -0)).toBe('x0z0');
    for (const [x, z] of [[0, 0], [-1, -1], [767.9, 768], [-768.1, 12], [123456.7, -98765.4]] as const) {
      expect(regionOfTile(tileIdOf(x, z))).toBe(regionIdOf(x, z));
      const t = tileOrigin(tileIdOf(x, z));
      const r = regionOrigin(regionIdOf(x, z));
      expect(Math.max(Math.abs(t[0] - x), Math.abs(t[2] - z))).toBeLessThanOrEqual(TILE_SIZE / 2);
      expect(Math.max(Math.abs(r[0] - x), Math.abs(r[2] - z))).toBeLessThanOrEqual((TILE_SIZE * REGION_TILES) / 2);
      expect([...t, ...r].every(Number.isInteger)).toBe(true);
    }
  });
});

describe('building the tiles', () => {
  const first = build(TOWN);

  it('gives the same bytes twice, whatever the order of the manifest', () => {
    expect(hashes(build(structuredClone(TOWN)).files)).toEqual(hashes(first.files));
    expect(hashes(build([...TOWN].reverse()).files)).toEqual(hashes(first.files));
  });

  it('writes an index the game accepts, with true sizes and hashes', () => {
    const parse = (name: string): unknown => JSON.parse(new TextDecoder().decode(first.files.get(name)));
    const index = checkIndex(parse('index.json'), FORMAT_VERSION);
    expect(index).toEqual(first.index);
    expect(index.regions.map((r) => [r.id, r.buildings])).toEqual([['x-1z-1', 1], ['x0z0', 4]]);
    for (const line of index.regions) {
      const region = checkRegion(parse(line.info.file), line.id);
      expect(region).toEqual(first.regions.get(line.id));
      for (const f of [line.info, line.far, ...region.tiles.flatMap((t) => t.levels)]) expect(first.files.get(f.file)?.length, f.file).toBe(f.bytes);
    }
    expect([...first.files.keys()].sort()).toEqual(
      ['index.json', ...index.regions.flatMap((r) => [r.info.file, r.far.file, ...first.regions.get(r.id)!.tiles.flatMap((t) => t.levels.map((l) => l.file))])].sort(),
    );
    expect(() => checkIndex(parse('index.json'), FORMAT_VERSION + 1)).toThrow(/format/);
    expect(() => checkRegion(parse('regions/x0z0.json'), 'x1z0')).toThrow(/not this region/);
  });

  it('puts every building into its tile and its region, where the manifest has it, and leaves out those with a model', async () => {
    const made = TOWN.filter((e) => !e.model);
    const idsIn = async (prefix: string): Promise<string[]> => (await Promise.all([...first.files.keys()].filter((n) => n.startsWith(prefix)).map((n) => open(first, n)))).flatMap((t) => t.buildings).sort();
    for (const p of ['l0/', 'l1/', 'far/']) expect(await idsIn(p)).toEqual(made.map((e) => e.id).sort());

    for (const e of made) {
      const tile = tileIdOf(e.anchor[0], e.anchor[2]);
      for (const name of [`l0/${tile}.bin`, `l1/${tile}.bin`, `far/${regionOfTile(tile)}.bin`]) {
        const file = decodeTile(await openFile(first.files.get(name)!, (b) => new Uint8Array(inflateRawSync(b))), (id) => id === e.id);
        const min = [0, 1, 2].map((a) => Math.min(...file.chunks.map((c) => c.min[a]!)) + file.origin[a]!);
        const max = [0, 1, 2].map((a) => Math.max(...file.chunks.map((c) => c.max[a]!)) + file.origin[a]!);
        const xs = e.footprint[0]!.outer.map((p) => p[0]);
        const zs = e.footprint[0]!.outer.map((p) => p[1]);
        const near = (a: number, b: number, slack: number): void => expect(Math.abs(a - b), `${e.id} in ${name}`).toBeLessThan(slack);
        // Eaves and front porches stick out (2.9 m here); nothing may be somewhere else.
        near(min[0]!, Math.min(...xs), 3.2);
        near(max[0]!, Math.max(...xs), 3.2);
        near(min[2]!, Math.min(...zs), 3.2);
        near(max[2]!, Math.max(...zs), 3.2);
        near(max[1]!, e.baseY + e.height + (e.roof.ridgeHeight ?? 0), 4);
        expect(min[1]).toBeLessThanOrEqual(e.baseY + 0.05);
      }
    }
  });

  it('is coarser at every level, and small', () => {
    for (const r of first.regions.values()) for (const t of r.tiles) expect(t.levels[1].triangles, t.id).toBeLessThan(t.levels[0].triangles);
    for (const line of first.index.regions) {
      const light = first.regions.get(line.id)!.tiles.reduce((n, t) => n + t.levels[1].triangles, 0);
      expect(line.far.triangles).toBeLessThan(light);
      expect(line.far.gpu).toBe(line.far.vertices * 32 + line.far.triangles * 6);
    }
  });
});

describe('a world that grows', () => {
  it('leaves every existing file alone, byte for byte, when something is built far away', () => {
    const far = [building('w900', 2040, -3100, 22, 14, 8), building('w901', -1500, 910, 12, 12, 5), building('w1', 900, 20, 12, 12, 5)];
    const before = build(TOWN);
    const after = build([...TOWN, ...far]);
    for (const [name, bytes] of before.files) if (name !== 'index.json') expect(sha(after.files.get(name)!), name).toBe(sha(bytes));
    // The index gets three more lines; the old ones stay as they are.
    for (const line of before.index.regions) expect(after.index.regions).toContainEqual(line);
    expect(after.index.regions.length).toBe(before.index.regions.length + 3);
    expect(after.index.regions.map((r) => r.id)).toEqual(expect.arrayContaining([regionIdOf(2040, -3100), regionIdOf(-1500, 910), regionIdOf(900, 20)]));

    // And with the last build at hand, only the new places are built at all.
    const folder = new Folder();
    folder.build(TOWN);
    const grown = folder.build([...TOWN, ...far]);
    const built = [...grown.files.keys()].filter((n) => n.endsWith('.bin'));
    expect(built.length).toBe(9); // three tiles at two levels, three far files
    expect(hashes(folder.files)).toEqual(hashes(after.files));
  });

  it('building only what changed gives the same folder as building everything', () => {
    const folder = new Folder();
    folder.build(TOWN);
    const same = folder.build(structuredClone(TOWN));
    expect([...same.files.keys()].filter((n) => n.endsWith('.bin'))).toEqual([]);

    // One building gets taller, one gets a model, one is new, one is gone; in this order, each on top of the last.
    let town = TOWN.map((e) => (e.id === 'w12' ? { ...e, height: 24 } : e));
    const taller = folder.build(town);
    expect([...taller.files.keys()].filter((n) => n.endsWith('.bin')).sort()).toEqual(['far/x0z0.bin', 'l0/x1z0.bin', 'l1/x1z0.bin']);
    expect(hashes(folder.files)).toEqual(hashes(build(town).files));

    town = town.map((e) => (e.id === 'w11' ? { ...e, model: { path: 'models/landmarks/y.glb' } } : e));
    folder.build(town);
    expect(hashes(folder.files)).toEqual(hashes(build(town).files));

    town = [...town, building('w50', 75, 80, 8, 8, 4)];
    folder.build(town);
    expect(hashes(folder.files)).toEqual(hashes(build(town).files));

    town = town.filter((e) => e.id !== 'r7');
    folder.build(town);
    expect(hashes(folder.files)).toEqual(hashes(build(town).files));
    expect([...folder.files.keys()].some((n) => n.includes('x-1z-1'))).toBe(false);
  });

  it('builds everything again for a new facade kit, and a file again that has gone missing', () => {
    const folder = new Folder();
    const all = [...folder.build(TOWN).files.keys()].filter((n) => n.endsWith('.bin')).length;
    expect([...folder.build(TOWN, 'newer kit').files.keys()].filter((n) => n.endsWith('.bin')).length).toBe(all);
    folder.files.delete('l1/x1z2.bin');
    folder.files.delete('far/x-1z-1.bin');
    expect([...folder.build(TOWN, 'newer kit').files.keys()].filter((n) => n.endsWith('.bin')).sort()).toEqual(['far/x-1z-1.bin', 'far/x0z0.bin', 'l0/x1z2.bin', 'l1/x1z2.bin']);
    expect(hashes(folder.files)).toEqual(hashes(build(TOWN, null, 'newer kit').files));
  });
});

describe('tiles older than the manifest', () => {
  const { regions } = build(TOWN);
  const of = (entries: BuildingEntry[], id = 'x0z0') => reconcile(entries.filter((e) => regionIdOf(e.anchor[0], e.anchor[2]) === id), regions.get(id)?.tiles ?? []);
  const counts = ({ added, changed, gone, modelled, make, drop }: ReturnType<typeof reconcile>) => ({ added, changed, gone, modelled, make: make.map((m) => `${m.entry.id}@${m.tile}`), drop: [...drop].sort() });

  it('nothing to do when they match, also if only bookkeeping changed', () => {
    const none = { added: 0, changed: 0, gone: 0, modelled: 0, make: [], drop: [] };
    expect(counts(of(TOWN))).toEqual(none);
    expect(counts(of(TOWN.map((e) => ({ ...e, sources: ['other'], qa: { lidarHeight: 3 } }))))).toEqual(none);
  });

  it('makes what is new or changed, and hides what is gone or has a model', () => {
    const now = TOWN.filter((e) => e.id !== 'w9').map((e) => (e.id === 'w12' ? { ...e, height: 30 } : e.id === 'w11' ? { ...e, model: { path: 'm.glb' } } : e));
    now.push(building('w77', 300, 300, 9, 9, 4));
    expect(counts(of(now))).toEqual({ added: 1, changed: 1, gone: 1, modelled: 1, make: ['w12@x1z0', 'w77@x3z3'], drop: ['w11', 'w12', 'w9'] });
    // It keeps facing the street it faced.
    expect(of(now).make.find((m) => m.entry.id === 'w12')!.front).toEqual([0.6, -0.8]);
  });

  it('makes a building in its new tile when its anchor moved into another', () => {
    const now = TOWN.map((e) => (e.id === 'w10' ? { ...e, anchor: [100, 0, 30] as [number, number, number] } : e));
    expect(counts(of(now))).toMatchObject({ changed: 1, make: ['w10@x1z0'], drop: ['w10'] });
  });

  it('makes everything when there are no tiles', () => {
    expect(reconcile(TOWN, []).make.length).toBe(5);
  });
});
