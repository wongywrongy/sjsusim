/**
 * Which detail level each tree is drawn at. Pure TypeScript: no three.js, no DOM.
 *
 * Every tree has a natural distance for each level (from its size and the size of a leaf). One shared factor, `scale`,
 * shrinks those distances until all trees in view fit the triangle budget, so the limit holds in any view: in an open
 * street the detail reaches far, in a grove it pulls in. A tree that changes level in view fades over a third of a
 * second (two complementary dither patterns, no holes, no popping). Standing still, nothing is ever half faded.
 */

export const NEAR = 0;
export const MID = 1;
export const FAR = 2;
const NONE = 3;

export interface LevelSettings {
  /** Triangles all trees together may use in one picture. */
  triangles: number;
  /** Meters at full scale up to which single twigs are modelled. 0 switches the near models off. */
  near: number;
  /** Tree heights at full scale up to which there is a middle model, and the limits of that in meters. */
  mid: number;
  midRange: [number, number];
  /** Meters beyond which trees are not drawn. */
  reach: number;
}

/** What the picker needs to know about each tree, as plain arrays. */
export interface TreeShapes {
  count: number;
  x: Float32Array;
  y: Float32Array;
  z: Float32Array;
  height: Float32Array;
  radius: Float32Array;
  base: Float32Array;
  variant: Uint16Array;
}

/** Triangles per variant: near, middle. Distant pictures cost `farTriangles` each. */
export interface VariantCost {
  near: number;
  mid: number;
}

/** A growing list of instances. Each number packs tree, fade and flag, see `pack`. */
export class InstanceList {
  data = new Uint32Array(16);
  count = 0;
  /** Changes when the content does, so that the owner uploads only then. */
  version = 0;
  private hash = 0;
  private lastHash = -1;
  private lastCount = -1;

  clear(): void {
    this.count = 0;
    this.hash = 0;
  }
  push(v: number): void {
    if (this.count === this.data.length) {
      const bigger = new Uint32Array(this.data.length * 2);
      bigger.set(this.data);
      this.data = bigger;
    }
    this.data[this.count++] = v;
    this.hash = (Math.imul(this.hash, 31) + v) | 0;
  }
  done(): void {
    if (this.hash !== this.lastHash || this.count !== this.lastCount) this.version++;
    this.lastHash = this.hash;
    this.lastCount = this.count;
  }
}

/** Tree index in 18 bits, fade 0..63 in 6, bit 24: this is the level that fades out. */
export const TREE_BITS = 18;
export function pack(tree: number, fade: number, leaving: boolean): number {
  // 63 means done and is drawn without a pattern, so a fade that still runs must not be rounded up to it.
  const step = fade < 1 ? Math.min(62, Math.round(fade * 63)) : 63;
  return (tree | (step << TREE_BITS) | (leaving ? 1 << 24 : 0)) >>> 0;
}

const FADE_SECONDS = 0.35;
/** Most of a fade that one picture may take: after a slow frame it goes on where it was instead of jumping. */
const FADE_STEP = 0.1;
const BINS = 96;
/** A tree keeps its level until it is this much past the border. */
const STICKY = 1.07;
/** Part of the triangle budget kept for trees between two levels. */
const FADE_SHARE = 0.12;

export class LevelPicker {
  /** Level per tree as decided last. */
  readonly level: Uint8Array;
  private readonly from: Uint8Array;
  private readonly goal: Uint8Array;
  private readonly fade: Float32Array;
  /** Draw every tree at this level, whatever it costs. For looking at models in the lab. */
  force: number | null = null;
  /** Shared factor on the distances, 0..1. */
  scale = 1;
  /** Triangles the last picture used, without shadows. */
  triangles = 0;
  inView = 0;
  /** Trees between two levels in the last picture. */
  fading = 0;
  /** Per model: how close its closest tree is to getting the near model, in view or not. Below 1: it has got it. */
  readonly closest: Float32Array;
  private started = false;
  private readonly bins = new Float64Array(BINS);
  private readonly order: Uint32Array;
  private readonly key: Float32Array;
  private readonly nearShare: Float32Array;
  private readonly midShare: Float32Array;
  private readonly heads = new Int32Array(1024);
  private readonly next: Int32Array;

  constructor(
    readonly trees: TreeShapes,
    readonly costs: readonly VariantCost[],
    readonly farTriangles: number,
    public settings: LevelSettings,
  ) {
    const n = trees.count;
    this.level = new Uint8Array(n).fill(NONE);
    this.from = new Uint8Array(n).fill(NONE);
    this.goal = new Uint8Array(n);
    this.fade = new Float32Array(n).fill(1);
    this.order = new Uint32Array(n);
    this.key = new Float32Array(n);
    this.nearShare = new Float32Array(n);
    this.midShare = new Float32Array(n);
    this.next = new Int32Array(n);
    this.closest = new Float32Array(costs.length).fill(Infinity);
  }

  /** Meters from the trunk at which a tree changes to the middle model and to the near one, at full scale, seen from eye height. */
  changes(i: number): { far: number; near: number } {
    const { trees: t, settings: s } = this;
    const [r, up] = [t.radius[i]!, Math.max(0, t.base[i]! - 1.7)];
    const flat = (d: number) => r + Math.sqrt(Math.max(0, d * d - up * up));
    return { far: flat(Math.min(s.midRange[1], Math.max(s.midRange[0], s.mid * t.height[i]!))), near: Math.max(s.near / 2.2, flat(s.near)) };
  }

  /** Forget the last picture: the camera jumped, so nothing should fade. */
  reset(): void {
    this.started = false;
  }

  /**
   * Decide every tree's level for this eye and fill the lists.
   * planes: six (nx, ny, nz, d) with the inside where n . p + d >= 0. ready(variant, level): is that model loaded?
   */
  pick(
    eye: readonly [number, number, number],
    planes: ArrayLike<number>,
    dt: number,
    ready: (variant: number, level: typeof NEAR | typeof MID) => boolean,
    near: readonly InstanceList[],
    mid: readonly InstanceList[],
    far: InstanceList,
    /** Trees whose distant pictures are of the new kind go to a list of their own. */
    views?: { list: InstanceList; has: (variant: number) => boolean },
  ): void {
    const { trees: t, settings: s, costs } = this;
    const [ex, ey, ez] = eye;
    for (const l of near) l.clear();
    for (const l of mid) l.clear();
    far.clear();
    views?.list.clear();
    this.bins.fill(0);
    this.closest.fill(Infinity);
    let seen = 0;
    let sum = 0;
    for (let i = 0; i < t.count; i++) {
      const h = t.height[i]!;
      const r = t.radius[i]!;
      const dx = t.x[i]! - ex;
      const dz = t.z[i]! - ez;
      const flat = Math.sqrt(dx * dx + dz * dz);
      const up = ey - t.y[i]!;
      const cy = t.y[i]! + h * 0.5;
      const ball = Math.sqrt(h * h * 0.25 + r * r) * 1.04 + 0.3;
      let inside = flat < s.reach;
      for (let p = 0; inside && p < 24; p += 4) {
        if (planes[p]! * t.x[i]! + planes[p + 1]! * cy + planes[p + 2]! * t.z[i]! + planes[p + 3]! < -ball) inside = false;
      }
      // Distance to the crown, and to the trunk (which needs detail only close by).
      const dy = up < t.base[i]! ? t.base[i]! - up : up > h ? up - h : 0;
      const out = Math.max(0, flat - r);
      const crown = Math.sqrt(out * out + dy * dy);
      const was = this.level[i]!;
      const nearAt = s.near > 0 ? Math.min(crown, 2.2 * flat) / s.near / (was === NEAR ? STICKY : 1) : Infinity;
      const midAt = crown / Math.min(s.midRange[1], Math.max(s.midRange[0], s.mid * h)) / (was <= MID ? STICKY : 1);
      this.nearShare[i] = nearAt;
      this.midShare[i] = midAt;
      if (nearAt < this.closest[t.variant[i]!]!) this.closest[t.variant[i]!] = nearAt;
      if (!inside) {
        this.key[i] = -1;
        continue;
      }
      this.key[i] = flat;
      this.order[seen++] = i;
      const c = costs[t.variant[i]!]!;
      sum += this.farTriangles;
      // What each tree adds once the scale passes its share. A near model costs its extra on top of the middle one.
      if (midAt < 1) this.bins[Math.min(BINS - 1, Math.floor(midAt * BINS))]! += c.mid - this.farTriangles;
      if (nearAt < 1) this.bins[Math.min(BINS - 1, Math.floor(Math.max(nearAt, midAt) * BINS))]! += c.near - c.mid;
    }
    this.inView = seen;
    // The largest scale that fits. A share is kept for trees that are fading, which are drawn twice.
    const spare = s.triangles * FADE_SHARE;
    const room = s.triangles - spare;
    let want = 1;
    for (let b = 0; b < BINS; b++) {
      sum += this.bins[b]!;
      if (sum > room) {
        want = Math.max(0.02, b / BINS);
        break;
      }
    }
    // Down at once, to stay inside the limit; up slowly, so that it does not swing.
    this.scale = this.started ? Math.min(want, this.scale + 0.25 * dt) : want;

    for (let v = 0; v < this.closest.length; v++) this.closest[v]! /= this.scale;
    const step = this.started ? Math.min(FADE_STEP, dt / FADE_SECONDS) : 1;
    for (let i = 0; i < t.count; i++) {
      const v = t.variant[i]!;
      const was = this.level[i]!;
      const k = this.scale;
      let goal: number = this.nearShare[i]! < k ? NEAR : this.midShare[i]! < k ? MID : FAR;
      if (this.force !== null) goal = this.force;
      if (goal === NEAR && !ready(v, NEAR)) goal = MID;
      if (goal === MID && !ready(v, MID)) goal = FAR;
      this.goal[i] = goal;
      if (this.key[i]! < 0 || !this.started || was === NONE) {
        this.level[i] = goal;
        this.from[i] = NONE;
        this.fade[i] = 1;
      } else {
        if (goal !== was && this.fade[i]! >= 1) {
          this.from[i] = was;
          this.level[i] = goal;
          this.fade[i] = 0;
        }
        if (this.fade[i]! < 1) {
          this.fade[i] = Math.min(1, this.fade[i]! + step);
          if (this.fade[i]! >= 1) this.from[i] = NONE;
        }
      }
    }
    this.started = true;

    // Front to back, so that the graphics card can skip leaves that are hidden behind other leaves.
    this.sortByDistance(seen);
    let used = 0;
    this.fading = 0;
    const put = (level: number, i: number, fade: number, leaving: boolean) => {
      const v = t.variant[i]!;
      const word = pack(i, fade, leaving);
      if (level === NEAR) {
        near[v]!.push(word);
        used += costs[v]!.near;
      } else if (level === MID) {
        mid[v]!.push(word);
        used += costs[v]!.mid;
      } else {
        (views?.has(v) ? views.list : far).push(word);
        used += this.farTriangles;
      }
    };
    const price = (level: number, i: number) => (level === NEAR ? costs[t.variant[i]!]!.near : level === MID ? costs[t.variant[i]!]!.mid : this.farTriangles);
    let extra = 0;
    for (let k = 0; k < seen; k++) {
      const i = this.order[k]!;
      const more = this.fade[i]! < 1 ? price(this.level[i]!, i) + price(this.from[i]!, i) - price(this.goal[i]!, i) : 0;
      if (this.force === null && extra + more > spare) {
        // Too many changes at once (driving fast through a grove): the closest fade, the rest switch.
        this.level[i] = this.goal[i]!;
        this.from[i] = NONE;
        this.fade[i] = 1;
      } else extra += more;
      const f = this.fade[i]!;
      put(this.level[i]!, i, f, false);
      if (this.from[i]! !== NONE && f < 1) {
        put(this.from[i]!, i, f, true);
        this.fading++;
      }
    }
    for (const l of near) l.done();
    for (const l of mid) l.done();
    far.done();
    views?.list.done();
    this.triangles = used;
  }

  /** Bucket sort of the first `n` entries of `order` by distance: half a meter close by, coarser further out. */
  private sortByDistance(n: number): void {
    const { heads, next, order, key } = this;
    heads.fill(-1);
    for (let k = n - 1; k >= 0; k--) {
      const i = order[k]!;
      const b = Math.min(1023, Math.floor(Math.sqrt(key[i]!) * 24));
      next[i] = heads[b]!;
      heads[b] = i;
    }
    let w = 0;
    for (let b = 0; b < 1024; b++) for (let i = heads[b]!; i >= 0; i = next[i]!) order[w++] = i;
  }

  /** Trees within `reach` meters (level distance) of the eye, nearest first: what may throw a shadow into view. */
  around(x: number, z: number, reach: number, list: InstanceList, distances: number[]): void {
    const t = this.trees;
    list.clear();
    distances.length = 0;
    let n = 0;
    for (let i = 0; i < t.count; i++) {
      const d = Math.hypot(t.x[i]! - x, t.z[i]! - z);
      if (d > reach) continue;
      this.key[i] = d;
      this.order[n++] = i;
    }
    this.sortByDistance(n);
    for (let k = 0; k < n; k++) {
      const i = this.order[k]!;
      list.push(pack(i, 1, false));
      distances.push(this.key[i]!);
    }
    list.done();
  }
}
