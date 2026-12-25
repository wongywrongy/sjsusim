/** Walks the tour in route.json (made by check.ts --route) with the game's own walk mode, on the real campus data. No GLB, no browser. */
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { audit } from '../../src/interiors/audit';
import { seams } from './seams';
import { type Place, follow, openCenter } from './walker';

type Leg = { name: string; path: [number, number, number][] };
const { legs, visit } = JSON.parse(readFileSync(new URL('./route.json', import.meta.url), 'utf8')) as { legs: Leg[]; visit: Leg[] };
const places = (path: [number, number, number][]): Place[] => path.map(([u, v, y]) => ({ u, v, y }));

describe('the recreation center from inside', () => {
  it('can be walked from the paseo over every floor and back out', async () => {
    const lib = await openCenter();
    let state;
    const rooms = new Set<string>();
    for (const leg of legs) {
      const w = follow(lib, places(leg.path), state);
      expect(w.why, leg.name).toBe('');
      state = w.state;
      rooms.add(lib.indoors.roomAt(state.x, state.y + 0.9, state.z)?.room.id ?? 'outside');
    }
    for (const id of ['lobby', 'climbing', 'fitness', 'south', 'court', 'gym', 'multipurpose', 'second.track', 'second.cardio', 'second.bay', 'terrace_s', 'terrace_n', 'outside']) expect(rooms).toContain(id);
    expect(lib.indoors.roomAt(state!.x, state!.y + 0.9, state!.z)).toBeNull();
  }, 60_000);

  it('can be visited the short way: gym, weights, pool deck, climbing hall', async () => {
    const lib = await openCenter();
    let state;
    for (const leg of visit) {
      const w = follow(lib, places(leg.path), state);
      expect(w.why, leg.name).toBe('');
      state = w.state;
    }
  }, 60_000);

  it('has no hairline gaps between floors or in doorways', async () => {
    expect(await seams()).toEqual([]);
  }, 120_000);

  it('has no holes, bare ground or places nobody can reach', async () => {
    const { space, query } = await openCenter();
    const a = audit(space, query);
    expect(a.drops).toEqual([]);
    expect(a.bare).toEqual([]);
    expect(a.lostSpots).toEqual([]);
    expect(a.entered.length).toBe(space.data.doors.filter((d) => d.outside && space.doors[d.id]).length);
  }, 120_000);
});
