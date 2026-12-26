/** Union Square at final quality (?corner=1) without a renderer: the shell is the base building's, and every seat, line and counter can be reached. */
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { Heightfield } from '../../src/app/heightfield';
import { checkProps } from '../../src/app/placements';
import { buildWorld, checkManifest } from '../../src/app/world';
import { BODY, audit } from '../../src/interiors/audit';
import { checkIndex, checkKit } from '../../src/interiors/data';
import { Indoors } from '../../src/interiors/indoors';
import { createWorldQuery, withStoreys } from '../../src/interiors/player/storeys';
import type { InteriorData } from '../../src/interiors/types';
import { checkStructures } from '../../src/player/structures';
import { CORNER } from '../../shared/corner';

const file = (path: string) => new URL(`../../public/${path}`, import.meta.url);
const json = (path: string): unknown => JSON.parse(readFileSync(file(path), 'utf8'));
const BASE = 'data/interiors/student_union.json';
const FINAL = 'data/interiors/student_union_corner.json';

async function open(data: string, change = (d: InteriorData) => d) {
  const { manifest } = checkManifest(json('data/manifest.json'));
  const bin = readFileSync(file('data/terrain.bin'));
  const terrain = Heightfield.fromFiles(json('data/terrain.json') as never, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer);
  const world = buildWorld(manifest, terrain, checkProps(json('data/props.json')).props, checkStructures(json('data/structures.json')).file);
  const index = checkIndex(json('data/interiors/index.json'));
  for (const b of index.buildings) if (b.id === CORNER.building) b.data = data;
  const collision = withStoreys(world.collision);
  const indoors = new Indoors(index, checkKit(json(index.kit)), collision, world.groundAt, async (path) => (path === data ? change(json(path) as InteriorData) : json(path)));
  world.floors.add(indoors);
  const space = await indoors.enter(CORNER.building, 'test');
  return { space, query: createWorldQuery({ groundAt: world.groundAt, collision, bounds: world.bounds, floors: world.floors as unknown as Indoors }) };
}

describe('Union Square at final quality', () => {
  it('keeps the outline, levels, doors and windows of the building', () => {
    const [a, b] = [json(BASE), json(FINAL)] as [InteriorData, InteriorData];
    for (const k of ['frame', 'outline', 'levels', 'doors', 'windows', 'heights'] as const) expect(b[k], k).toEqual(a[k]);
  });

  it('leaves the furniture of every other room where it is', () => {
    // Union Square with the market, and the junction: the two places that are new. By place, not by number: the numbers shift.
    const elsewhere = (d: InteriorData) =>
      Object.entries(d.props ?? {})
        .flatMap(([item, rows]) => rows.filter(([u, v, h]) => !(h! > -0.5 && h! < 4.2 && ((u! > -73.8 && u! < -18) || (u! >= -18 && u! < 7 && v! < 19)))).map((r) => `${item} ${r.join(' ')}`))
        .sort();
    const [a, b] = [elsewhere(json(BASE) as InteriorData), elsewhere(json(FINAL) as InteriorData)];
    expect(a.length).toBeGreaterThan(500);
    expect(b).toEqual(a);
  });

  it('gives every spot its own id, a room and a facing', () => {
    const { spots } = json(FINAL) as InteriorData;
    expect(new Set(spots!.map((s) => s.id)).size).toBe(spots!.length);
    for (const s of spots!) expect([typeof s.room, Number.isFinite(s.yawDeg), s.p.length], s.id).toEqual(['string', true, 3]);
  });

  it('has no holes and nothing nobody can reach', async () => {
    const before = await open(BASE);
    const was = audit(before.space, before.query);
    const { space, query } = await open(FINAL);
    const a = audit(space, query);
    // Furniture is numbered by its place in the list, so the other floors' pieces have other numbers here: compare them by where they stand.
    const at = (o: typeof space, ids: string[]) => o.spots().filter((s) => ids.includes(s.id)).map((s) => `${s.kind} ${s.x.toFixed(2)} ${s.y.toFixed(2)} ${s.z.toFixed(2)} ${/[^.:]+/.exec(s.id.split(':').pop()!)![0]}`);
    const old = new Set(at(before.space, was.lostSpots));
    expect(at(space, a.lostSpots).filter((s) => !old.has(s))).toEqual([]);
    expect(a.drops.length).toBeLessThanOrEqual(was.drops.length);
    expect(a.bare.length).toBeLessThanOrEqual(was.bare.length);
    expect(a.entered).toEqual(was.entered);
    // 1.2 m wide: to every counter.
    const wide = audit(space, query, { ...BODY, radius: 0.6 });
    const near = new Set((space.data.spots ?? []).filter((s) => s.kind === 'order' && /^(square|market|stall|link)/.test(s.room ?? '')).map((s) => `${space.id}:${s.id}`));
    expect(near.size).toBe(12);
    expect(wide.lostSpots.filter((id) => near.has(id))).toEqual([]);
  }, 120_000);

  it('is ready for the noon rush: every place in line, pick-up, seat, tray return and bin can be walked to', async () => {
    type Service = { id: string; kind: string; p: [number, number, number]; yawDeg: number; room: string };
    // `p` of a service is where the person stands, facing it, as with every other spot.
    const asSpot = (s: Service) => ({ id: `at.${s.id}`, kind: 'stand' as const, p: s.p, yawDeg: s.yawDeg, room: s.room });
    const { space, query } = await open(FINAL, (d) => {
      const services = (d as unknown as { services: Service[] }).services.filter((s) => s.kind !== 'outlet');
      return { ...d, spots: [...d.spots!, ...services.map(asSpot)] };
    });
    const here = space.data.spots!.filter((s) => /^(square|market|stall|link)/.test(s.room ?? ''));
    const count = (kind: string, id = '') => here.filter((s) => s.kind === kind && s.id.startsWith(id)).length;
    expect([count('queue') > 180, count('seat') > 350, count('stand', 'at.sq.trays') === 4]).toEqual([true, true, true]);
    const ids = new Set(here.map((s) => `${space.id}:${s.id}`));
    expect(audit(space, query).lostSpots.filter((id) => ids.has(id))).toEqual([]);
    const { stalls } = space.data as unknown as { stalls: { id: string; line: number }[] };
    for (const s of stalls) expect(s.line, s.id).toBeGreaterThanOrEqual(10);
  }, 120_000);
});
