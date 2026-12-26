/**
 * Walks the King Library without a renderer: the real campus data, the real floors and walls, no GLB.
 *   Explorer   where a body can get to, floor by floor, starting from the street (a flood over a grid)
 *   follow     the game's own walk mode along a path the explorer found
 */
import { existsSync, readFileSync } from 'node:fs';
import type { Mover } from '../../shared/types';
import { Heightfield } from '../../src/app/heightfield';
import { buildWorld, checkManifest } from '../../src/app/world';
import { checkIndex, checkKit } from '../../src/interiors/data';
import { Indoors } from '../../src/interiors/indoors';
import { createWorldQuery, playerView, withStoreys } from '../../src/interiors/player/storeys';
import type { Space } from '../../src/interiors/space';
import { type PlayerWorld, walk } from '../../src/player/sim';
import { PLAYER, type PlayerState, createPlayerState, emptyCommand } from '../../src/player/state';

export const ID = 'w25774796';
const file = (path: string) => new URL(`../../public/${path}`, import.meta.url);
const json = (path: string): unknown => JSON.parse(readFileSync(file(path), 'utf8'));

/** Another building: its id, the index that lists it, and data files to read instead of others. */
export async function openLibrary(id = ID, list = 'data/interiors/king_library_index.json', instead: Record<string, string> = {}) {
  const { manifest } = checkManifest(json('data/manifest.json'));
  const bin = readFileSync(file('data/terrain.bin'));
  const terrain = Heightfield.fromFiles(json('data/terrain.json') as never, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer);
  const world = buildWorld(manifest, terrain);
  const index = checkIndex(json(list));
  const kit = existsSync(file(index.kit)) ? checkKit(json(index.kit)) : null;
  const collision = withStoreys(world.collision);
  const indoors = new Indoors(index, kit, collision, world.groundAt, async (path) => json(instead[path] ?? path));
  const w = { groundAt: world.groundAt, collision, bounds: world.bounds, floors: indoors };
  const space = await indoors.enter(id, 'walker');
  return { world: w, indoors, space, index, query: createWorldQuery(w) };
}
export type Library = Awaited<ReturnType<typeof openLibrary>>;

export interface Place {
  u: number;
  v: number;
  y: number;
}

/** Every cell a body can walk to, with the height it stands at there. One cell may be reached on several floors. */
export class Explorer {
  readonly nodes: Place[] = [];
  private readonly from: number[] = [];
  private readonly at = new Map<string, number[]>();
  readonly drops: (Place & { to: number })[] = [];

  constructor(
    private readonly lib: Library,
    start: Place,
    private readonly step = 0.3,
    private readonly body = { radius: PLAYER.radius, height: PLAYER.height as number, stepUp: PLAYER.stepUp as number },
    box = { u0: -62, v0: -48, u1: 70, v1: 50 },
  ) {
    const { query, space } = lib;
    const add = (u: number, v: number, y: number, from: number): void => {
      const k = `${Math.round(u / step)},${Math.round(v / step)}`;
      const list = this.at.get(k) ?? [];
      if (list.some((i) => Math.abs(this.nodes[i]!.y - y) < 0.25)) return;
      list.push(this.nodes.length);
      this.at.set(k, list);
      this.nodes.push({ u, v, y });
      this.from.push(from);
    };
    add(start.u, start.v, start.y, -1);
    for (let i = 0; i < this.nodes.length; i++) {
      const n = this.nodes[i]!;
      for (const [du, dv] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) {
        const u = (Math.round(n.u / step) + du) * step;
        const v = (Math.round(n.v / step) + dv) * step;
        if (u < box.u0 || u > box.u1 || v < box.v0 || v > box.v1) continue;
        // already been there: no need to try this side as well
        if (this.at.get(`${Math.round(u / step)},${Math.round(v / step)}`)?.some((j) => Math.abs(this.nodes[j]!.y - n.y) < 0.42)) continue;
        const [x, z] = space.frame.point(n.u, n.v);
        const m: Mover = { x, y: n.y, z, ...body };
        const [tx, tz] = space.frame.point(u, v);
        // in short moves, as a walker would
        let ok = true;
        for (let k = 3; k > 0 && ok; k--) {
          const r = query.move(m, (tx - m.x) / k, (tz - m.z) / k);
          ok = !r.hit;
          m.x = r.x;
          m.z = r.z;
          const y = query.floorAt(m);
          if (y < m.y - 0.45) {
            this.drops.push({ u: n.u, v: n.v, y: m.y, to: y });
            ok = false;
          }
          m.y = y;
        }
        if (ok) add(u, v, m.y, i);
      }
    }
  }

  /** The reached node nearest to a place, on that floor. */
  near(p: Place, within = 1.2): number {
    let best = -1;
    let d = within;
    const r = Math.ceil(within / this.step);
    const [iu, iv] = [Math.round(p.u / this.step), Math.round(p.v / this.step)];
    for (let a = -r; a <= r; a++)
      for (let b = -r; b <= r; b++)
        for (const i of this.at.get(`${iu + a},${iv + b}`) ?? []) {
          const n = this.nodes[i]!;
          const q = Math.hypot(n.u - p.u, n.v - p.v);
          if (Math.abs(n.y - p.y) < 0.6 && q < d) [best, d] = [i, q];
        }
    return best;
  }

  /** A short way between two reached nodes that keeps a hand's breadth from walls where it can. Null: there is none. */
  route(a: number, b: number): Place[] | null {
    const { query, space } = this.lib;
    const goal = this.nodes[b]!;
    const cost = new Map<number, number>([[a, 0]]);
    const came = new Map<number, number>();
    const guess = (i: number) => Math.hypot(this.nodes[i]!.u - goal.u, this.nodes[i]!.v - goal.v, 1.8 * (this.nodes[i]!.y - goal.y));
    // a heap of [estimate, node]
    const heap: [number, number][] = [[guess(a), a]];
    const up = (i: number) => {
      while (i > 0 && heap[(i - 1) >> 1]![0] > heap[i]![0]) {
        const j = (i - 1) >> 1;
        [heap[i], heap[j]] = [heap[j]!, heap[i]!];
        i = j;
      }
    };
    const pop = (): [number, number] => {
      const top = heap[0]!;
      const last = heap.pop()!;
      if (heap.length) {
        heap[0] = last;
        for (let i = 0; ; ) {
          let j = 2 * i + 1;
          if (j >= heap.length) break;
          if (j + 1 < heap.length && heap[j + 1]![0] < heap[j]![0]) j++;
          if (heap[j]![0] >= heap[i]![0]) break;
          [heap[i], heap[j]] = [heap[j]!, heap[i]!];
          i = j;
        }
      }
      return top;
    };
    const done = new Set<number>();
    const tight = new Map<number, number>();
    const price = (i: number): number => {
      let c = tight.get(i);
      if (c === undefined) {
        const n = this.nodes[i]!;
        const [x, z] = space.frame.point(n.u, n.v);
        const free = (more: number) => query.isFree({ x, y: n.y, z, ...this.body, radius: this.body.radius + more });
        tight.set(i, (c = free(0.3) ? 1 : free(0.15) ? 1.6 : 4));
      }
      return c;
    };
    while (heap.length) {
      const [, i] = pop();
      if (i === b) {
        const out: Place[] = [];
        for (let k: number | undefined = b; k !== undefined; k = came.get(k)) out.push(this.nodes[k]!);
        return out.reverse();
      }
      if (done.has(i)) continue;
      done.add(i);
      const n = this.nodes[i]!;
      const [iu, iv] = [Math.round(n.u / this.step), Math.round(n.v / this.step)];
      for (const [du, dv] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const)
        for (const j of this.at.get(`${iu + du},${iv + dv}`) ?? []) {
          const q = this.nodes[j]!;
          if (done.has(j) || Math.abs(q.y - n.y) > 0.42) continue;
          const c = cost.get(i)! + this.step * price(j);
          if (c >= (cost.get(j) ?? Infinity)) continue;
          const [x, z] = space.frame.point(n.u, n.v);
          const [tx, tz] = space.frame.point(q.u, q.v);
          const m: Mover = { x, y: n.y, z, ...this.body };
          if (query.move(m, tx - x, tz - z).hit) continue;
          cost.set(j, c);
          came.set(j, i);
          heap.push([c + guess(j), j]);
          up(heap.length - 1);
        }
    }
    return null;
  }

  /** Cells from the start to a node. */
  path(node: number): Place[] {
    const out: Place[] = [];
    for (let i = node; i >= 0; i = this.from[i]!) out.push(this.nodes[i]!);
    return out.reverse();
  }
}

export interface Walked {
  state: PlayerState;
  seconds: number;
  ok: boolean;
  /** Where it got stuck, or left the height of the path. */
  why: string;
}

/** The game's walk mode, 60 steps a second, along a path. `eye` looks for falls: feet that leave the path's height. */
export function follow(lib: Library, path: Place[], s?: PlayerState, run = false): Walked {
  const { world, space } = lib;
  const at = (p: Place) => space.frame.point(p.u, p.v);
  const [x0, z0] = at(path[0]!);
  const state = s ?? createPlayerState({ x: x0, y: path[0]!.y, z: z0 });
  let seconds = 0;
  for (let i = 1; i < path.length; i++) {
    const p = path[i]!;
    const [x, z] = at(p);
    let n = 0;
    const patience = 180 + Math.hypot(x - state.x, z - state.z) * 40;
    while (Math.hypot(x - state.x, z - state.z) > 0.12) {
      walk.step(state, { ...emptyCommand(Math.atan2(x - state.x, -(z - state.z))), moveZ: 1, run } as never, playerView(world as unknown as PlayerWorld, state), 1 / 60);
      seconds += 1 / 60;
      if (++n > patience) return { state, seconds, ok: false, why: `stuck at u ${p.u.toFixed(1)} v ${p.v.toFixed(1)} y ${p.y.toFixed(2)}, standing at y ${state.y.toFixed(2)}` };
    }
    if (Math.abs(state.y - p.y) > 0.7) return { state, seconds, ok: false, why: `at u ${p.u.toFixed(1)} v ${p.v.toFixed(1)} the path is at ${p.y.toFixed(2)} but the feet are at ${state.y.toFixed(2)}` };
  }
  return { state, seconds, ok: true, why: '' };
}

/** Is this room reached, and by how many cells? */
export function reached(lib: Library, e: Explorer): Map<string, number> {
  const rooms = new Map(lib.space.rooms.map((r) => [r.id, 0]));
  for (const n of e.nodes) {
    const [x, z] = lib.space.frame.point(n.u, n.v);
    const r = lib.space.roomAt(x, n.y + 0.9, z);
    if (r) rooms.set(r.id, (rooms.get(r.id) ?? 0) + 1);
  }
  return rooms;
}

export type { Space };
