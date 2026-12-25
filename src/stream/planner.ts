/**
 * WHAT TO LOAD, DROP AND SHOW. Pure logic: no three.js, no network, no clock. The game feeds it the camera and what
 * has arrived; tests feed it a simulated run (planner.test.ts).
 *
 * An Item is anything that streams: a region of the world, a tile of generated buildings, a hand-made model, the inside
 * of a building. It has up to three levels:
 *   0  full detail, within `near` meters
 *   1  light version, within `mid` meters
 *   2  what is there without loading anything for this item: its region's far file, a plain block for a model, nothing
 *      for an interior. An item only stops showing it once a better level is on the GPU, so there is no moment at which
 *      a building is missing.
 *
 * Items may be added and removed at any time: a region brings its tiles along and takes them away again.
 *
 * One rule orders everything: how much detail is missing, seen from here. A level is worth `gain / distance`, half of
 * that behind the player. The most valuable missing level is fetched first; when memory is full, the least valuable
 * one in memory goes, and only if it is worth less than what would replace it.
 */

export type Level = 0 | 1 | 2;
export type Fine = 0 | 1;
/** arriving = downloaded, waiting for the decoder or the GPU. absent = this item has no such level. */
export type LoadState = 'idle' | 'fetching' | 'arriving' | 'ready' | 'absent';
export type Box = readonly [minX: number, minY: number, minZ: number, maxX: number, maxY: number, maxZ: number];

export interface Item {
  readonly id: string;
  /** Items in one pool share a memory ceiling. */
  readonly pool: string;
  readonly box: Box;
  /** Meters from a point to the item, if not simply to its box. */
  readonly reach?: ((x: number, y: number, z: number) => number) | undefined;
  /** Thrown away beyond this many meters, if not by the usual rule (`keepWithin`). */
  readonly keep?: number | undefined;
  near: number;
  mid: number;
  /** Per level 0 and 1: GPU bytes, and meters of detail that the next coarser level lacks. */
  readonly size: [number, number];
  readonly gain: readonly [number, number];
  readonly state: [LoadState, LoadState];
  /** Failed loads per level. After two it is not tried again. */
  readonly failures: [number, number];
  /** Level that suits the distance, and the level on screen (or fading in). */
  want: Level;
  shown: Level;
  /** Two levels are on screen at once, so neither may be dropped. */
  fading: boolean;
  /** Meters from the camera to the box: now, and at the nearest point of the way ahead. */
  distance: number;
  ahead: number;
  /** 1 in front of the camera .. 0.5 behind it. */
  facing: number;
}

export interface View {
  x: number;
  y: number;
  z: number;
  /** Unit vector on the ground. (0, 0) when looking straight up or down: then every direction counts the same. */
  dirX: number;
  dirZ: number;
  /** Smoothed, m/s. */
  vx: number;
  vz: number;
}

export interface PlannerOptions {
  downloads: number;
  lookAhead: number;
  /** Bytes per pool. A pool that is not listed has no ceiling. May change while running. */
  ceilings: Record<string, number>;
}

export interface Job {
  item: Item;
  level: Fine;
}

export interface Actions {
  /** Start these downloads, in this order. */
  fetch: Job[];
  /** Stop these downloads: out of reach. */
  cancel: Job[];
  /** Free these. Never a level that is on screen. */
  drop: Job[];
}

export function boxDistance(b: Box, x: number, y: number, z: number): number {
  const dx = Math.max(b[0] - x, 0, x - b[3]);
  const dy = Math.max(b[1] - y, 0, y - b[4]);
  const dz = Math.max(b[2] - z, 0, z - b[5]);
  return Math.hypot(dx, dy, dz);
}

/** How far past a ring the camera must go before the coarser level comes back, so standing on a ring does not flicker. */
export const leave = (r: number): number => r * 1.08 + 3;
/** Beyond this a level is thrown away; behind the player sooner than in front. */
export const keepWithin = (r: number, facing: number): number => (facing < 0.75 ? r * 1.2 + 15 : r * 1.4 + 30);

export function levelFor(distance: number, current: Level, near: number, mid: number): Level {
  if (distance <= near || (current === 0 && distance <= leave(near))) return 0;
  if (distance <= mid || (current <= 1 && distance <= leave(mid))) return 1;
  return 2;
}

export type ItemInit = Pick<Item, 'id' | 'pool' | 'box' | 'near' | 'mid' | 'size' | 'gain' | 'reach' | 'keep'> & { state?: [LoadState, LoadState] };

export function makeItem(init: ItemInit): Item {
  return { state: ['idle', 'idle'], ...init, failures: [0, 0], want: 2, shown: 2, fading: false, distance: Infinity, ahead: Infinity, facing: 1 };
}

const busy = (s: LoadState): boolean => s === 'fetching' || s === 'arriving';

export class Planner {
  readonly items: Item[];
  readonly ceilings: Record<string, number>;
  /**
   * Fetch only what passes this, with no limit on how much may wait for the GPU: for the start, when nothing is drawn
   * yet and the player waits for exactly this. Null = normal running.
   */
  only: ((item: Item, level: Fine) => boolean) | null = null;
  private readonly o: PlannerOptions;

  constructor(items: Item[], options: PlannerOptions) {
    this.items = [...items];
    this.o = options;
    this.ceilings = options.ceilings;
  }

  add(items: Iterable<Item>): void {
    this.items.push(...items);
  }

  /** Forget these. Whatever they have loaded or are loading is the caller's to clean up. */
  remove(items: Iterable<Item>): void {
    const gone = new Set(items);
    const left = this.items.filter((it) => !gone.has(it));
    this.items.length = 0;
    this.items.push(...left);
  }

  /** What a level is worth from here. Also the download priority: highest first. */
  value(item: Item, level: Fine): number {
    return (item.gain[level] / Math.max(4, (item.distance + item.ahead) / 2)) * item.facing;
  }

  /** The best level in memory for what the distance asks. The level on screen should move to this one. */
  best(item: Item): Level {
    const { state, want } = item;
    if (want === 2) return 2;
    if (state[want] === 'ready') return want;
    // Not there yet: the next best thing. Better too much detail than too little.
    if (want === 0 && state[1] === 'ready') return 1;
    if (want === 1 && state[0] === 'ready') return 0;
    return 2;
  }

  /** Bytes per pool: in memory, or on the way. */
  used(pool: string): number {
    let sum = 0;
    for (const it of this.items) {
      if (it.pool !== pool) continue;
      for (const l of [0, 1] as const) if (it.state[l] === 'ready' || busy(it.state[l])) sum += it.size[l];
    }
    return sum;
  }

  /** What could go: in memory but not on screen. Least valuable first. */
  private spare(pool: string): { job: Job; value: number }[] {
    const out: { job: Job; value: number }[] = [];
    for (const item of this.items) {
      if (item.pool !== pool || item.fading) continue;
      for (const level of [0, 1] as const) if (item.state[level] === 'ready' && item.shown !== level) out.push({ job: { item, level }, value: this.value(item, level) });
    }
    return out.sort((a, b) => a.value - b.value || (a.job.item.id < b.job.item.id ? 1 : -1));
  }

  /** Is everything that this distance asks for on screen? Items beyond `within` meters are not looked at. */
  missing(within = Infinity): Item[] {
    return this.items.filter((it) => it.distance <= within && it.want < 2 && it.shown !== it.want && !(it.state[it.want as Fine] === 'absent' || it.failures[it.want as Fine] >= 2));
  }

  measure(view: View): void {
    const { lookAhead } = this.o;
    const looking = view.dirX !== 0 || view.dirZ !== 0;
    for (const it of this.items) {
      const b = it.box;
      const from = it.reach ?? ((x: number, y: number, z: number): number => boxDistance(b, x, y, z));
      it.distance = from(view.x, view.y, view.z);
      let ahead = it.distance;
      if (view.vx !== 0 || view.vz !== 0) for (const t of [0.5, 1]) ahead = Math.min(ahead, from(view.x + view.vx * lookAhead * t, view.y, view.z + view.vz * lookAhead * t));
      it.ahead = ahead;
      it.facing = 1;
      if (looking && it.distance > 0) {
        // Toward the nearest point of the box: a long building that starts in view is in view.
        const px = Math.max(b[0], Math.min(b[3], view.x + view.dirX * it.distance)) - view.x;
        const pz = Math.max(b[2], Math.min(b[5], view.z + view.dirZ * it.distance)) - view.z;
        const l = Math.hypot(px, pz);
        const cos = l > 0 ? (px * view.dirX + pz * view.dirZ) / l : 1;
        it.facing = 0.5 + 0.5 * Math.max(0, Math.min(1, (cos + 0.2) / 0.7));
      }
      it.want = levelFor(it.distance, it.want, it.near, it.mid);
    }
  }

  update(view: View): Actions {
    this.measure(view);
    const { ceilings, o: { downloads } } = this;
    const out: Actions = { fetch: [], cancel: [], drop: [] };

    // ---- let go of what is out of reach ----
    const wanted: { job: Job; value: number }[] = [];
    let fetching = 0;
    let arriving = 0;
    for (const item of this.items) {
      for (const level of [0, 1] as const) {
        const r = level === 0 ? item.near : item.mid;
        const near = Math.min(item.distance, item.ahead);
        const state = item.state[level];
        if (state === 'fetching') {
          if (near > (item.keep ?? keepWithin(r, 1))) {
            out.cancel.push({ item, level });
            item.state[level] = 'idle';
          } else fetching++;
        } else if (state === 'arriving') {
          arriving++;
        } else if (state === 'ready') {
          // On screen, or about to be: stays. (`want` changes well inside the keep distance, so this resolves itself.)
          if (near > (item.keep ?? keepWithin(r, item.facing)) && !item.fading && item.shown !== level && this.best(item) !== level) {
            out.drop.push({ item, level });
            item.state[level] = 'idle';
          }
        } else if (state === 'idle' && item.failures[level] < 2 && r > 0 && near <= r + (item.keep === undefined ? 10 : 0)) {
          if (this.only && !this.only(item, level)) continue;
          wanted.push({ job: { item, level }, value: this.value(item, level) });
        }
      }
    }

    // ---- a ceiling has come down, or something turned out larger than expected: the least valuable goes ----
    const used: Record<string, number> = {};
    for (const [pool, ceiling] of Object.entries(ceilings)) {
      let have = this.used(pool);
      if (have > ceiling) {
        for (const { job } of this.spare(pool)) {
          if (have <= ceiling) break;
          have -= job.item.size[job.level];
          job.item.state[job.level] = 'idle';
          out.drop.push(job);
        }
      }
      used[pool] = have;
    }

    // ---- fetch the most valuable missing levels, within the memory ceilings ----
    wanted.sort((a, b) => b.value - a.value || (a.job.item.id < b.job.item.id ? -1 : 1));
    for (const { job, value } of wanted) {
      if (fetching >= downloads || (!this.only && fetching + arriving >= downloads * 2)) break;
      const { item, level } = job;
      const ceiling = ceilings[item.pool] ?? Infinity;
      let have = (used[item.pool] ??= this.used(item.pool));
      if (have + item.size[level] > ceiling) {
        let free = ceiling - have;
        const chosen: Job[] = [];
        for (const v of this.spare(item.pool)) {
          if (free >= item.size[level] || v.value >= value) break;
          free += v.job.item.size[v.job.level];
          chosen.push(v.job);
        }
        if (free < item.size[level]) continue; // no room for this one; a smaller one further down may still fit
        for (const v of chosen) {
          out.drop.push(v);
          v.item.state[v.level] = 'idle';
          have -= v.item.size[v.level];
        }
      }
      used[item.pool] = have + item.size[level];
      item.state[level] = 'fetching';
      fetching++;
      out.fetch.push(job);
    }
    return out;
  }
}
