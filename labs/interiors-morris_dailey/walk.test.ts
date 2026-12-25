/**
 * Morris Dailey Auditorium on foot, with the real files and no graphics: from the lawn through the portal, down the aisles,
 * up the stairs to the balcony, onto the stage. A flood fill then proves that every seat can be reached and that nobody can
 * leave through a wall or fall out of the building.
 */
import { readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Mover } from '../../shared/types';
import { Heightfield } from '../../src/app/heightfield';
import { checkIndex, checkKit } from '../../src/interiors/data';
import { Indoors } from '../../src/interiors/indoors';
import { collisionFromBuildings } from '../../src/player/collision';
import { CollisionWorld } from '../../src/interiors/player/collision';
import { createWorldQuery, playerView } from '../../src/interiors/player/storeys';
import type { Space } from '../../src/interiors/space';
import { type PlayerWorld, walk } from '../../src/player/sim';
import { PLAYER, createPlayerState, emptyCommand } from '../../src/player/state';

const ID = 'w25774628';
const json = (path: string) => JSON.parse(readFileSync(`public/${path}`, 'utf8')) as unknown;

const bin = readFileSync('public/data/terrain.bin');
const land = Heightfield.fromFiles(json('data/terrain.json') as never, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer);
const ground = land.heightAt;
const collision = new CollisionWorld();
const manifest = json('data/manifest.json') as { buildings: Parameters<typeof collisionFromBuildings>[0] };
collisionFromBuildings(manifest.buildings, collision as never);
const indoors = new Indoors(checkIndex(json('data/interiors/index.json')), checkKit(json('data/interiors/kit.json')), collision, ground, async (p) => json(p));
const world = { groundAt: ground, collision, bounds: { minX: -400, minZ: -400, maxX: 400, maxZ: 400 }, floors: indoors };
let space: Space;
const AX = -0.89;

beforeAll(async () => {
  space = await indoors.enter(ID, 'test');
});

type State = ReturnType<typeof createPlayerState>;
const at = (u: number, v: number, y?: number): State => {
  const [x, z] = space.frame.point(u, v);
  return createPlayerState({ x, z, y: y ?? ground(x, z) });
};

/** Walks to each point in turn. Returns the ones it did not reach, and the lowest and highest point of the feet. */
function go(s: State, path: [number, number][], seconds = 14) {
  const missed: string[] = [];
  let low = s.y;
  let high = s.y;
  for (const [u, v] of path) {
    const [x, z] = space.frame.point(u, v);
    let done = false;
    for (let i = 0; i < seconds * 60 && !done; i++) {
      done = Math.hypot(x - s.x, z - s.z) < 0.25;
      if (!done) walk.step(s, { ...emptyCommand(Math.atan2(x - s.x, -(z - s.z))), moveZ: 1 }, playerView(world as unknown as PlayerWorld, s), 1 / 60);
      low = Math.min(low, s.y);
      high = Math.max(high, s.y);
    }
    if (!done) missed.push(`${u}, ${v}: stopped at ${space.frame.grid(s.x, s.z).map((q) => q.toFixed(2)).join(', ')} height ${s.y.toFixed(2)}`);
  }
  return { missed, low, high };
}
const where = (s: State) => indoors.roomAt(s.x, s.y + 1, s.z)?.room.id ?? null;

describe('Morris Dailey Auditorium on foot', () => {
  it('has the portal as its only open outside door, under the number of the nav data', () => {
    const entry = indoors.entry(ID)!;
    const nav = json('data/nav/doors.json') as { doors?: { id: string; x: number; z: number }[] } | { id: string; x: number; z: number }[];
    const list = Array.isArray(nav) ? nav : nav.doors!;
    expect(entry.doors.filter((d) => d.opens).map((d) => d.name)).toEqual(['Main entrance']);
    for (const d of entry.doors) {
      const n = list.find((q) => q.id === d.id);
      expect(n, d.id).toBeDefined();
      expect(Math.hypot(n!.x - d.x, n!.z - d.z), d.id).toBeLessThan(1);
    }
  });

  it('lets a visitor in from the lawn, down both aisles and up to the edge of the stage', () => {
    for (const sg of [1, -1]) {
      const s = at(-27, AX + 0.6);
      const r = go(s, [[-20.4, AX + 0.6], [-17, AX + 0.6], [-11.2, AX + 0.6], [-10.9, AX + sg * 5.85], [-8.6, AX + sg * 5.85]]);
      expect(r.missed).toEqual([]);
      expect(where(s)).toBe('hall.rear');
      expect(s.y).toBeCloseTo(1.11, 2);
      expect(go(s, [[14.6, AX + sg * 5.85], [15.2, AX]]).missed).toEqual([]);
      expect(where(s)).toBe('hall');
      expect(s.y).toBeCloseTo(0.21, 2);
      go(s, [[18, AX]], 3); // straight at the stage: its front stops a body
      expect(space.frame.grid(s.x, s.z)[0]).toBeCloseTo(16.9 - PLAYER.radius, 1);
      expect(go(s, [[14.6, AX - sg * 5.85], [-8.6, AX - sg * 5.85], [-8.6, AX], [-10.9, AX], [-17, AX], [-24.6, AX - 0.8]]).missed).toEqual([]);
      expect(where(s)).toBeNull();
    }
  });

  it('leads up both stairs, through the foyer into the balcony and down to its rail', () => {
    for (const sg of [1, -1]) {
      const wall = AX + sg * 6.98;
      const inner = wall - sg * 2.32;
      const outer = wall - sg * 0.72;
      const s = at(-11, AX, 1.11);
      const r = go(s, [[-11.2, inner], [-15.9, inner], [-16.2, outer], [-15.4, outer], [-10.9, outer], [-10.9, AX + sg * 5.85], [-8.7, AX + sg * 5.85]]);
      expect(r.missed).toEqual([]);
      expect(where(s)).toBe('balcony');
      expect(s.y).toBeCloseTo(5.39, 2);
      expect(go(s, [[-2.6, AX + sg * 5.85], [-2.55, AX]]).missed).toEqual([]);
      expect(s.y).toBeCloseTo(4.39, 2);
      go(s, [[4, AX]], 3); // over the rail? no
      expect(space.frame.grid(s.x, s.z)[0]).toBeLessThan(-2.1);
      expect(s.y).toBeCloseTo(4.39, 2);
      const back = go(s, [[-2.6, AX + sg * 5.85], [-8.7, AX + sg * 5.85], [-10.9, AX + sg * 5.85], [-10.9, outer], [-15.4, outer], [-16.2, inner], [-11.2, inner], [-11.2, AX]]);
      expect(back.missed).toEqual([]);
      expect(s.y).toBeCloseTo(1.11, 2);
    }
  });

  it('leads up the ramp onto the front of the stage, as far as the curtain line', () => {
    const s = at(14.6, AX + 5.5, 0.21);
    expect(go(s, [[15.2, 4.2], [16.2, 5.0], [16.25, 10.25], [17.65, 10.25], [17.65, 4.6], [17.9, 3.2], [17.9, 0]]).missed).toEqual([]);
    go(s, [[21, 0]], 3);
    expect(space.frame.grid(s.x, s.z)[0]).toBeLessThan(18.5);
    expect(s.y).toBeCloseTo(1.36, 2);
  });

  it('reaches every seat and stays inside', () => {
    const q = createWorldQuery(world as never);
    const step = 0.15;
    const seen = new Map<string, [number, number, number]>();
    const key = (u: number, v: number, y: number) => `${Math.round(u / step)},${Math.round(v / step)},${Math.round(y / 0.6)}`;
    const queue: [number, number, number][] = [];
    const body = (u: number, v: number, y: number): Mover => {
      const [x, z] = space.frame.point(u, v);
      return { x, y, z, radius: PLAYER.radius, height: PLAYER.height, stepUp: PLAYER.stepUp };
    };
    const push = (u: number, v: number, y: number) => {
      const k = key(u, v, y);
      if (!seen.has(k)) {
        seen.set(k, [u, v, y]);
        queue.push([u, v, y]);
      }
    };
    push(-17 - ((-17) % step), 0, 1.11);
    const bad: string[] = [];
    while (queue.length) {
      const [u, v, y] = queue.pop()!;
      for (const [du, dv] of [[step, 0], [-step, 0], [0, step], [0, -step]] as const) {
        const m = body(u, v, y);
        const [tx, tz] = space.frame.point(u + du, v + dv);
        const to = q.move(m, tx - m.x, tz - m.z);
        if (Math.hypot(to.x - tx, to.z - tz) > 0.02) continue;
        const h = q.floorAt({ ...m, x: to.x, z: to.z });
        if (u + du < -19.6) continue; // out through the portal: fine
        const inside = u + du < -9.6 ? v + dv > -7.9 && v + dv < 6.12 : u + du < 18.9 ? v + dv > -13.55 && v + dv < 11.8 : v + dv > -5.95 && v + dv < 4.2;
        if (!inside || h < 0.2 || Math.abs(h - y) > 0.45) bad.push(`${(u + du).toFixed(2)}, ${(v + dv).toFixed(2)} height ${h.toFixed(2)} from ${y.toFixed(2)}`);
        else push(u + du, v + dv, h);
      }
    }
    expect(bad.slice(0, 5)).toEqual([]);
    const spots = space.spots('seat').filter((s) => s.id.includes('md_seat'));
    expect(spots.length).toBe(781);
    const places = [...seen.values()];
    const grid = new Map<string, [number, number, number][]>();
    for (const p of places) {
      const k = `${Math.round(p[0])},${Math.round(p[1])}`;
      (grid.get(k) ?? grid.set(k, []).get(k)!).push(p);
    }
    const lost = spots.filter((s) => {
      const [u, v] = space.frame.grid(s.x, s.z);
      for (const i of [-1, 0, 1]) for (const j of [-1, 0, 1]) for (const p of grid.get(`${Math.round(u) + i},${Math.round(v) + j}`) ?? []) if (Math.hypot(p[0] - u, p[1] - v) < 0.3 && Math.abs(p[2] - s.y) < 0.15) return false;
      return true;
    });
    expect(lost.map((s) => `${s.id} ${space.frame.grid(s.x, s.z).map((q2) => q2.toFixed(2)).join(', ')}`).slice(0, 5)).toEqual([]);
    expect(new Set(spots.map((s) => s.room))).toEqual(new Set(['hall', 'hall.rear', 'balcony']));
    console.log(`flood fill: ${places.length} places`);
  });

  it('is solid from outside', () => {
    const ring = space.data.outline;
    const stuck: string[] = [];
    for (let i = 0; i < ring.length; i++) {
      const a = ring[i]!;
      const b = ring[(i + 1) % ring.length]!;
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
      for (let t = 0.6; t < L - 0.5; t += 0.9) {
        const u = a[0] + ((b[0] - a[0]) * t) / L;
        const v = a[1] + ((b[1] - a[1]) * t) / L;
        const n: [number, number] = [(b[1] - a[1]) / L, -(b[0] - a[0]) / L]; // the ring runs counter-clockwise
        if (Math.abs(u + 19.27) < 0.1 && Math.abs(v - AX) < 2.6) continue;
        const s = at(u + n[0] * 2.2, v + n[1] * 2.2);
        if (!collision.isFree(s.x, s.z, PLAYER.radius, { y: s.y, height: 1.8, stepUp: 0.4 })) continue; // another part of the building
        go(s, [[u - n[0] * 2, v - n[1] * 2]], 3);
        if (where(s)) stuck.push(`${u.toFixed(1)}, ${v.toFixed(1)} -> ${where(s)}`);
      }
    }
    expect(stuck).toEqual([]);
  });

  it('is back to a solid block when everybody has left', () => {
    indoors.leave(ID, 'test');
    const [x, z] = [space.frame.point(5, 0)[0], space.frame.point(5, 0)[1]];
    expect(collision.isFree(x, z, 0.3)).toBe(false);
  });
});
