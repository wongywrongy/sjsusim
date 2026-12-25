/**
 * 2.5D collision: the player is a circle on the ground plane, buildings are polygons whose edges are walls.
 * Pure TypeScript (no three.js, no DOM) so the same code runs in the game, in Node tests and on a server.
 *
 * The one promise: a circle that starts free and only moves through `move()` stays free. "Free" means its centre is
 * at least `radius - EPS` from every wall and not inside any solid. `move()` never returns a position that isn't.
 *
 * STOREYS. Every query takes an optional last argument `body`: the floor it stands on, its height, the step it can climb.
 *   without a body   outdoors as always: every building outline is solid, interiors do not exist
 *   with a body      outlines whose interior is open (setOpen) no longer count; the walls of interior groups (group) do,
 *                    each only if it crosses that body: above its step height and below its head
 * So code that knows nothing about storeys keeps working unchanged and simply never enters a building. Nothing about
 * the body is kept between calls: any number of bodies of any size can ask in turn.
 */
import type { Polygon, XZ } from '../../shared/types';

/** Slack on the "at least radius from every wall" test, in meters. */
export const EPS = 1e-3;

export interface MoveResult {
  x: number;
  z: number;
  /** A wall was touched during the move. */
  hit: boolean;
  /** Unit normal of the last wall touched, pointing away from it. (0, 0) when nothing was hit. */
  nx: number;
  nz: number;
  /** The move had to be cut short to stay free (a corner too tight to slide through). */
  blocked: boolean;
}

/** Whoever asks: feet on the floor at `y`, this tall, able to climb a step this high. Any Mover fits. */
export interface Body {
  y: number;
  height: number;
  stepUp: number;
}

/** Bottom and top of a wall, in world Y. Walls without one stand from the ground to the sky. */
export interface HeightRange {
  lo: number;
  hi: number;
}

interface Solid {
  id: string;
  range: HeightRange | null;
  /** An outline you can walk into because its interior is loaded. See setOpen(). */
  open: boolean;
  /** Outer ring first, then holes. Even-odd fill, so winding doesn't matter. */
  rings: XZ[][];
  minX: number;
  minZ: number;
  maxX: number;
  maxZ: number;
}

/** Does something between lo and hi stop this body? Lower is a step, higher is overhead. */
const crosses = (r: HeightRange, b: Body) => r.lo < b.y + b.height && r.hi > b.y + b.stepUp;

const key = (ix: number, iz: number) => (ix + 32768) * 65536 + (iz + 32768);

export class CollisionWorld {
  readonly cell: number;
  /** Wall endpoints, 4 numbers per wall: ax, az, bx, bz. */
  private seg: number[] = [];
  /** Per wall: its height range, and the solid it belongs to (-1 for a free-standing wall). */
  private segRange: (HeightRange | null)[] = [];
  private segSolid: number[] = [];
  /** Walls that only exist for queries that pass a body. One group per loaded interior. */
  private groups = new Map<string, CollisionWorld>();
  private segCells = new Map<number, number[]>();
  private solids: Solid[] = [];
  private solidCells = new Map<number, number[]>();
  private stamp = new Uint32Array(1024);
  private stampId = 0;
  private readonly near = { d2: 0, cx: 0, cz: 0 };

  constructor(cell = 8) {
    this.cell = cell;
  }

  get wallCount(): number {
    return this.seg.length / 4;
  }

  get solidCount(): number {
    return this.solids.length;
  }

  // ---------- building the world ----------

  /** A solid with optional holes. A hole (courtyard) is open ground; its edges are walls too. */
  addPolygon(id: string, polygon: Polygon, range: HeightRange | null = null): void {
    const rings = [polygon.outer, ...(polygon.holes ?? [])].map(cleanRing).filter((r) => r.length >= 3);
    if (rings.length === 0 || ringArea(rings[0]!) < 1e-6) return;
    let minX = Infinity;
    let minZ = Infinity;
    let maxX = -Infinity;
    let maxZ = -Infinity;
    for (const [x, z] of rings[0]!) {
      if (x < minX) minX = x;
      if (x > maxX) maxX = x;
      if (z < minZ) minZ = z;
      if (z > maxZ) maxZ = z;
    }
    const index = this.solids.length;
    this.solids.push({ id, range, open: false, rings, minX, minZ, maxX, maxZ });
    this.eachCell(minX, minZ, maxX, maxZ, (k) => push(this.solidCells, k, index));
    for (const ring of rings) for (let i = 0; i < ring.length; i++) this.pushWall(ring[i]!, ring[(i + 1) % ring.length]!, range, index);
  }

  /** A solid simple polygon (no holes). */
  addRing(id: string, ring: XZ[], range: HeightRange | null = null): void {
    this.addPolygon(id, { outer: ring }, range);
  }

  /** A free-standing wall with nothing solid behind it: a fence, a railing. */
  addWall(a: XZ, b: XZ, range: HeightRange | null = null): void {
    this.pushWall(a, b, range, -1);
  }

  private pushWall(a: XZ, b: XZ, range: HeightRange | null, solid: number): void {
    if (Math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6) return;
    const index = this.seg.length / 4;
    this.seg.push(a[0], a[1], b[0], b[1]);
    this.segRange.push(range);
    this.segSolid.push(solid);
    if (index >= this.stamp.length) {
      const grown = new Uint32Array(this.stamp.length * 2);
      grown.set(this.stamp);
      this.stamp = grown;
    }
    this.eachCell(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1]), (k) => push(this.segCells, k, index));
  }

  // ---------- interiors ----------

  /** The walls of one loaded interior. Made on first use; fill it with addPolygon / addWall and height ranges. */
  group(name: string): CollisionWorld {
    let g = this.groups.get(name);
    if (!g) {
      g = new CollisionWorld(4);
      this.groups.set(name, g);
    }
    return g;
  }

  removeGroup(name: string): void {
    this.groups.delete(name);
  }

  /**
   * Let bodies with a known floor walk through this building's outline, because its interior is loaded. `inside`: points
   * in its rooms. Only outlines around one of them open; planters and walls outside that share the building's id stay.
   */
  setOpen(id: string, open: boolean, inside?: XZ[]): void {
    const mine = this.solids.filter((s) => s.id === id);
    const around = inside ? mine.filter((s) => inside.some(([x, z]) => pointInRing(s.rings[0]!, x, z))) : [];
    for (const s of around.length ? around : mine) s.open = open;
  }

  // ---------- queries ----------

  /** Distance from a point to the nearest wall, or Infinity if none is within `maxDist`. */
  distanceToWalls(x: number, z: number, maxDist: number, body?: Body): number {
    let best = maxDist * maxDist;
    let found = false;
    this.eachWallNear(
      x,
      z,
      maxDist,
      (i) => {
        const d2 = this.dist2(i, x, z);
        if (d2 <= best) {
          best = d2;
          found = true;
        }
      },
      body,
    );
    let d = found ? Math.sqrt(best) : Infinity;
    if (body) for (const g of this.groups.values()) d = Math.min(d, g.distanceToWalls(x, z, maxDist, body));
    return d;
  }

  /** Id of the solid that contains the point, or null. Courtyards (holes) are not inside. */
  solidAt(x: number, z: number, body?: Body): string | null {
    const list = this.solidCells.get(key(Math.floor(x / this.cell), Math.floor(z / this.cell)));
    for (const i of list ?? []) {
      const s = this.solids[i]!;
      if (x < s.minX || x > s.maxX || z < s.minZ || z > s.maxZ) continue;
      if (body && (s.open || (s.range && !crosses(s.range, body)))) continue;
      let inside = false;
      for (const ring of s.rings) if (pointInRing(ring, x, z)) inside = !inside;
      if (inside) return s.id;
    }
    if (body) {
      for (const g of this.groups.values()) {
        const id = g.solidAt(x, z, body);
        if (id !== null) return id;
      }
    }
    return null;
  }

  /** Can a circle of this radius stand here? */
  isFree(x: number, z: number, radius: number, body?: Body): boolean {
    return this.distanceToWalls(x, z, radius, body) >= radius - EPS && this.solidAt(x, z, body) === null;
  }

  /**
   * Move a circle by (dx, dz), sliding along walls. The start must be free; the result always is.
   * Long moves are cut into sub-steps shorter than a quarter of the radius, so nothing can be tunnelled through.
   */
  move(x: number, z: number, dx: number, dz: number, radius: number, out: MoveResult = newMoveResult(), body?: Body): MoveResult {
    out.hit = false;
    out.blocked = false;
    out.nx = 0;
    out.nz = 0;
    const dist = Math.hypot(dx, dz);
    if (dist > 0) {
      const steps = Math.max(1, Math.ceil(dist / (radius * 0.25)));
      const sx = dx / steps;
      const sz = dz / steps;
      for (let s = 0; s < steps; s++) {
        const px = x;
        const pz = z;
        x += sx;
        z += sz;
        // Push out of the deepest wall, repeat. Converges in one pass on a flat wall, a few in a corner.
        for (let iter = 0; iter < 10; iter++) {
          const near = this.near;
          near.d2 = radius * radius;
          if (!this.nearest(x, z, radius, near, body)) break;
          const { cx, cz, d2: worstD2 } = near;
          let nx = x - cx;
          let nz = z - cz;
          let d = Math.hypot(nx, nz);
          if (d < 1e-9) {
            // Dead on the wall line: leave the way we came.
            nx = px - x;
            nz = pz - z;
            d = Math.hypot(nx, nz);
            if (d < 1e-9) break;
          }
          nx /= d;
          nz /= d;
          const push = radius - Math.sqrt(worstD2) + 1e-5;
          x += nx * push;
          z += nz * push;
          out.hit = true;
          out.nx = nx;
          out.nz = nz;
        }
        if (!this.isFree(x, z, radius, body)) {
          // A wedge or a gap narrower than the player. Stay at the last good spot.
          x = px;
          z = pz;
          out.hit = true;
          out.blocked = true;
          break;
        }
      }
    }
    out.x = x;
    out.z = z;
    return out;
  }

  /** The nearest free spot to a point, for spawns and teleports. Null if none within `maxSearch` meters. */
  nearestFree(x: number, z: number, radius: number, maxSearch = 300, body?: Body): { x: number; z: number } | null {
    return nearestSpot(x, z, maxSearch, (px, pz) => this.isFree(px, pz, radius, body));
  }

  // ---------- internals ----------

  /** The nearest wall closer than sqrt(near.d2), groups included. Fills `near` and returns true if there is one. */
  private nearest(x: number, z: number, r: number, near: { d2: number; cx: number; cz: number }, body?: Body): boolean {
    let found = false;
    this.eachWallNear(
      x,
      z,
      r,
      (i) => {
        const [cx, cz] = this.closest(i, x, z);
        const d2 = (x - cx) * (x - cx) + (z - cz) * (z - cz);
        if (d2 < near.d2) {
          near.d2 = d2;
          near.cx = cx;
          near.cz = cz;
          found = true;
        }
      },
      body,
    );
    if (body) for (const g of this.groups.values()) if (g.nearest(x, z, r, near, body)) found = true;
    return found;
  }

  /** Does wall i exist for this body? */
  private stands(i: number, body: Body): boolean {
    const range = this.segRange[i]!;
    const solid = this.segSolid[i]!;
    return !(range && !crosses(range, body)) && !(solid >= 0 && this.solids[solid]!.open);
  }

  private eachCell(minX: number, minZ: number, maxX: number, maxZ: number, fn: (k: number) => void): void {
    const c = this.cell;
    const x1 = Math.floor(maxX / c);
    const z1 = Math.floor(maxZ / c);
    for (let ix = Math.floor(minX / c); ix <= x1; ix++) for (let iz = Math.floor(minZ / c); iz <= z1; iz++) fn(key(ix, iz));
  }

  /** Each wall whose cell is within `r` of the point, once. Candidates only: the caller measures the distance. */
  private eachWallNear(x: number, z: number, r: number, fn: (i: number) => void, body?: Body): void {
    const c = this.cell;
    const x0 = Math.floor((x - r) / c);
    const x1 = Math.floor((x + r) / c);
    const z0 = Math.floor((z - r) / c);
    const z1 = Math.floor((z + r) / c);
    if (x0 === x1 && z0 === z1) {
      const list = this.segCells.get(key(x0, z0));
      if (list) for (const i of list) if (!body || this.stands(i, body)) fn(i);
      return;
    }
    if (++this.stampId === 0xffffffff) {
      this.stamp.fill(0);
      this.stampId = 1;
    }
    const id = this.stampId;
    for (let ix = x0; ix <= x1; ix++) {
      for (let iz = z0; iz <= z1; iz++) {
        const list = this.segCells.get(key(ix, iz));
        if (!list) continue;
        for (const i of list) {
          if (this.stamp[i] === id) continue;
          this.stamp[i] = id;
          if (!body || this.stands(i, body)) fn(i);
        }
      }
    }
  }

  private closest(i: number, x: number, z: number): [number, number] {
    const s = this.seg;
    const ax = s[i * 4]!;
    const az = s[i * 4 + 1]!;
    const ex = s[i * 4 + 2]! - ax;
    const ez = s[i * 4 + 3]! - az;
    let t = ((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez);
    t = t < 0 ? 0 : t > 1 ? 1 : t;
    return [ax + ex * t, az + ez * t];
  }

  private dist2(i: number, x: number, z: number): number {
    const [cx, cz] = this.closest(i, x, z);
    return (x - cx) * (x - cx) + (z - cz) * (z - cz);
  }
}

/**
 * The nearest spot to (x, z) that passes `ok`: the point itself, else the first hit on widening rings around it, walked
 * back toward the point as far as it still passes. Null if there is none within `maxSearch` meters. `ok` decides what
 * "can stand here" means: free of walls, free at the floor the body would stand on there, inside the world.
 */
export function nearestSpot(x: number, z: number, maxSearch: number, ok: (x: number, z: number) => boolean): { x: number; z: number } | null {
  if (ok(x, z)) return { x, z };
  for (let r = 0.25; r <= maxSearch; r = r * 1.25 + 0.1) {
    const n = Math.max(12, Math.min(96, Math.ceil((2 * Math.PI * r) / 0.75)));
    for (let i = 0; i < n; i++) {
      const a = (i / n) * 2 * Math.PI;
      const px = x + Math.sin(a) * r;
      const pz = z - Math.cos(a) * r;
      if (!ok(px, pz)) continue;
      let lo = 0;
      let hi = 1;
      for (let k = 0; k < 12; k++) {
        const mid = (lo + hi) / 2;
        if (ok(x + (px - x) * mid, z + (pz - z) * mid)) hi = mid;
        else lo = mid;
      }
      return { x: x + (px - x) * hi, z: z + (pz - z) * hi };
    }
  }
  return null;
}

export function newMoveResult(): MoveResult {
  return { x: 0, z: 0, hit: false, nx: 0, nz: 0, blocked: false };
}

function push(map: Map<number, number[]>, k: number, v: number): void {
  const list = map.get(k);
  if (list) list.push(v);
  else map.set(k, [v]);
}

/** Drop a repeated closing vertex and consecutive duplicates. */
function cleanRing(ring: XZ[]): XZ[] {
  const out: XZ[] = [];
  for (const p of ring) {
    const last = out[out.length - 1];
    if (!last || Math.abs(last[0] - p[0]) > 1e-9 || Math.abs(last[1] - p[1]) > 1e-9) out.push(p);
  }
  const first = out[0];
  const last = out[out.length - 1];
  if (out.length > 1 && first && last && Math.abs(first[0] - last[0]) < 1e-9 && Math.abs(first[1] - last[1]) < 1e-9) out.pop();
  return out;
}

function ringArea(ring: XZ[]): number {
  let a = 0;
  for (let i = 0; i < ring.length; i++) {
    const p = ring[i]!;
    const q = ring[(i + 1) % ring.length]!;
    a += p[0] * q[1] - q[0] * p[1];
  }
  return Math.abs(a) / 2;
}

export function pointInRing(ring: XZ[], x: number, z: number): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, zi] = ring[i]!;
    const [xj, zj] = ring[j]!;
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
}

/** Collision for a whole manifest: honours all three `collision` types. */
export function collisionFromBuildings(
  buildings: { id: string; footprint: Polygon[]; collision: { type: 'footprint' } | { type: 'polygons'; polygons: XZ[][] } | { type: 'none' } }[],
  world = new CollisionWorld(),
): CollisionWorld {
  for (const b of buildings) {
    if (b.collision.type === 'footprint') for (const poly of b.footprint) world.addPolygon(b.id, poly);
    else if (b.collision.type === 'polygons') for (const ring of b.collision.polygons) world.addRing(b.id, ring);
  }
  return world;
}
