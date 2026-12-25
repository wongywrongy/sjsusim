/** Walks the tour in route.json (made by check.ts --route) with the game's own walk mode, on the real campus data. No GLB, no browser. */
import { existsSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { Mover } from '../../shared/types';
import { ID, type Place, follow, openArena } from './walker';

const here = new URL('../../public/data/interiors/event_center.json', import.meta.url);
const legs = (JSON.parse(readFileSync(new URL('./route.json', import.meta.url), 'utf8')) as { legs: { name: string; path: [number, number, number][] }[] }).legs;
const places = (path: [number, number, number][]): Place[] => path.map(([u, v, y]) => ({ u, v, y }));

describe.skipIf(!existsSync(here))('the Event Center from inside', () => {
  it('can be walked from the street around the concourse, down an aisle to the floor, up on the other side and out again', async () => {
    const lib = await openArena();
    let state;
    const rooms = new Set<string>();
    for (const leg of legs) {
      const w = follow(lib, places(leg.path), state);
      expect(w.why, leg.name).toBe('');
      state = w.state;
      const at = lib.indoors.roomAt(state.x, state.y + 0.9, state.z);
      if (at) rooms.add(at.room.id);
    }
    for (const id of ['s.entry', 'n.entry', 's.foyer', 's.arm.e', 'n.arm.w', 's.court.e', 'n.hall', 'passage', 'lobby']) expect(rooms).toContain(id);
  });

  it('lets the way be walked back, by a smaller body as well', async () => {
    const lib = await openArena();
    const m: Mover = { x: 0, y: 0, z: 0, radius: 0.25, height: 1.6, stepUp: 0.35 };
    const all = places(legs.flatMap((l) => l.path)).reverse();
    [m.x, m.z] = lib.space.frame.point(all[0]!.u, all[0]!.v);
    m.y = lib.query.floorAt({ ...m, y: all[0]!.y });
    for (const p of all) {
      const [x, z] = lib.space.frame.point(p.u, p.v);
      for (let n = 0; Math.hypot(x - m.x, z - m.z) > 0.02; n++) {
        const d = Math.max(1, Math.hypot(x - m.x, z - m.z) / 0.05);
        const r = lib.query.move(m, (x - m.x) / d, (z - m.z) / d);
        m.x = r.x;
        m.z = r.z;
        m.y = lib.query.floorAt(m);
        if (n > 2000) throw new Error(`stuck before u ${p.u} v ${p.v} y ${p.y}, at ${lib.space.frame.grid(m.x, m.z).map((g) => g.toFixed(2)).join()} y ${m.y}`);
      }
      expect(Math.abs(m.y - p.y), `u ${p.u} v ${p.v}`).toBeLessThan(0.5);
    }
  });

  it('is solid again when nobody holds it, and stops a body at a closed door', async () => {
    const lib = await openArena();
    const door = lib.space.doorStates().find((d) => d.outside && d.open)!;
    const b = (door.bearingDeg * Math.PI) / 180;
    const body: Mover = { x: door.x + Math.sin(b) * 1.5, y: door.y, z: door.z - Math.cos(b) * 1.5, radius: 0.35, height: 1.8, stepUp: 0.4 };
    const through = (): number => {
      const m = { ...body, y: lib.query.floorAt(body) };
      for (let i = 0; i < 60; i++) {
        const r = lib.query.move(m, -Math.sin(b) * 0.05, Math.cos(b) * 0.05);
        [m.x, m.z] = [r.x, r.z];
        m.y = lib.query.floorAt(m);
      }
      return (m.x - door.x) * Math.sin(b) - (m.z - door.z) * Math.cos(b);
    };
    expect(through()).toBeLessThan(-1);
    lib.space.setDoor(door.id, false);
    expect(through()).toBeGreaterThan(0.2);
    lib.space.setDoor(door.id, true);
    lib.indoors.leave(ID, 'walker');
    expect(through()).toBeGreaterThan(0.2);
  });
});
