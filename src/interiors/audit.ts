/**
 * Is a building walkable? Floods it with a body, from the street through its doors, on the data alone, and reports what
 * is wrong in the building's own grid. Pure; used by buildings.test.ts for every building in index.json.
 */
import type { Mover, WorldQuery } from '../../shared/types';
import { inRing } from './floors';
import type { Space } from './space';

export interface Audit {
  /** Square metres of floor a body gets to, per room. '' = inside the outline but in no room. */
  area: Record<string, number>;
  /** Doors to the outside that let the body in. */
  entered: string[];
  /** Steps down of more than a body can take: missing railings, holes, floors that don't meet. [u, v, from, to] */
  drops: [number, number, number, number][];
  /** Where the way leads onto no floor of the file, only the outdoor ground: a gap in a wall, or a floor that is missing. */
  bare: [number, number, number][];
  /** Spots to stand or queue at that are blocked or can't be reached, and seats nobody can get to. */
  lostSpots: string[];
}

export const BODY = { radius: 0.35, height: 1.75, stepUp: 0.4 };
const STEP = 0.25;
const DROP = 0.6;

const same = (a: number, b: number) => Math.abs(a - b) < 0.7;

export function audit(space: Space, q: WorldQuery, body: Omit<Mover, 'x' | 'y' | 'z'> = BODY, only?: string): Audit {
  const f = space.frame;
  const seen = new Map<string, number[]>();
  const out: Audit = { area: {}, entered: [], drops: [], bare: [], lostSpots: [] };
  const m: Mover = { x: 0, y: 0, z: 0, ...body };
  const list: [number, number, number][] = [];
  const world = f.ring(space.data.outline);
  const visit = (i: number, k: number, y: number): boolean => {
    const id = `${i},${k}`;
    const ys = seen.get(id);
    if (ys?.some((o) => same(o, y))) return false;
    if (ys) ys.push(y);
    else seen.set(id, [y]);
    list.push([i, k, y]);
    return true;
  };
  const at = (u: number, v: number, y: number) => {
    [m.x, m.z] = f.point(u, v);
    m.y = y;
    return m;
  };
  for (const d of space.data.doors) {
    if (!d.outside || !space.doors[d.id] || (only && d.id !== only)) continue;
    const u = Math.round(((d.a[0] + d.b[0]) / 2 + d.out[0] * 1.6) / STEP);
    const v = Math.round(((d.a[1] + d.b[1]) / 2 + d.out[1] * 1.6) / STEP);
    const y = q.floorAt(at(u * STEP, v * STEP, d.h + 0.3));
    if (q.isFree(at(u * STEP, v * STEP, y))) visit(u, v, y);
  }
  for (let n = 0; n < list.length; n++) {
    const [i, k, y] = list[n]!;
    const [u, v] = [i * STEP, k * STEP];
    const [wx, wz] = f.point(u, v);
    const found = space.roomAt(wx, y + 0.5, wz);
    const inside = found !== null || inRing(world, wx, wz); // a lower level may reach beyond the outline on the ground
    if (inside) {
      const room = found?.id ?? '';
      out.area[room] = (out.area[room] ?? 0) + STEP * STEP;
      const floor = space.floors.floorAt(wx, wz, y + 0.05);
      // Report the first step onto it and go no further: from there the whole ground under the building is open.
      if (floor === null || Math.abs(floor - y) > 0.05) {
        out.bare.push([u, v, y]);
        continue;
      }
    } else if (list.length > 1 && !space.data.doors.some((d) => d.outside && Math.hypot((d.a[0] + d.b[0]) / 2 - u, (d.a[1] + d.b[1]) / 2 - v) < 3)) continue; // the street is not ours
    for (const [di, dk] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) {
      // Been there, on the same floor to a few centimetres: the step back can neither fall nor lead anywhere new.
      if (seen.get(`${i + di},${k + dk}`)?.some((o) => Math.abs(o - y) < 0.05)) continue;
      const [tx, tz] = f.point(u + di * STEP, v + dk * STEP);
      const to = q.move(at(u, v, y), tx - wx, tz - wz);
      if (Math.hypot(to.x - tx, to.z - tz) > 0.01) continue;
      const ny = q.floorAt(at(u + di * STEP, v + dk * STEP, y));
      if (ny < y - DROP && inside) out.drops.push([u, v, y, ny]);
      else visit(i + di, k + dk, ny);
    }
  }
  const got = (u: number, v: number, y: number, reach: number): boolean => {
    const r = Math.ceil(reach / STEP);
    const [ci, ck] = [Math.round(u / STEP), Math.round(v / STEP)];
    for (let i = -r; i <= r; i++) for (let k = -r; k <= r; k++) if (seen.get(`${ci + i},${ck + k}`)?.some((o) => same(o, y))) return true;
    return false;
  };
  for (const d of space.data.doors) if (d.outside && space.doors[d.id] && got((d.a[0] + d.b[0]) / 2 - d.out[0] * 0.7, (d.a[1] + d.b[1]) / 2 - d.out[1] * 0.7, d.h, 0.3)) out.entered.push(d.id);
  for (const s of space.spots()) {
    const [u, v] = f.grid(s.x, s.z);
    if (!got(u, v, s.y, s.kind === 'seat' ? 0.9 : 0.5)) out.lostSpots.push(s.id);
  }
  for (const k of Object.keys(out.area)) out.area[k] = Math.round(out.area[k]! * 10) / 10;
  return out;
}
