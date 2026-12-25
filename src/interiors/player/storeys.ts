/**
 * Storeys: the whole extension the 2.5D world needs so that anybody can walk into buildings.
 *
 * Moving about asks two things: how high is the floor here, and which walls are in the way. In a building both depend on
 * the body: the floor is the highest one it could step on from where it is, and the walls are the ones that cross it. So
 * every question carries the body (a Mover: position, radius, height, step), and nothing is remembered between two
 * questions. The player is one body among many.
 *
 *   world.floors          who knows about floors (the interiors). Missing or not near: outdoors, exactly as before.
 *   createWorldQuery()    ctx.query: floorAt, move, isFree for any Mover
 *   playerView(world, s)  the world as the player's movement modes know it (groundAt, collision), seen from the storey
 *                         the player stands on. walk, fly and the ride modes run on it unchanged.
 *
 * Pure TypeScript, no three.js. floors.patch in this folder is the exact change to src/player and src/app;
 * `installStoreys` does the same from outside through registerMode() until that is applied.
 */
import type { Mover, WorldQuery } from '../../../shared/types';
import { type PlayerWorld, getMode, registerMode } from '../../player/sim';
import { PLAYER } from '../../player/state';
import { type CollisionWorld as PlainCollision } from '../../player/collision';
import { type Body, CollisionWorld, type MoveResult, newMoveResult } from './collision';

export interface FloorSource {
  /** Is there a building with floors at this point or right beside it? Everywhere else the outdoor world answers alone. */
  near(x: number, z: number): boolean;
  /** Height of the highest floor at (x, z) that is not above `top`. Null: no floor here, the outdoor ground counts. */
  floorAt(x: number, z: number, top: number): number | null;
  /** Height of one step if that floor is a stair, else 0. */
  riserAt(x: number, z: number, top: number): number;
}

/** What the questions below need to know about the world. PlayerWorld has it. */
export interface StoreyWorld {
  groundAt(x: number, z: number): number;
  collision: CollisionWorld;
  floors?: FloorSource;
}

/** The highest floor or ground a body could stand on at (x, z) when its feet are at `y`. */
export function floorUnder(world: StoreyWorld, x: number, z: number, y: number, stepUp: number): number {
  return world.floors?.floorAt(x, z, y + stepUp) ?? world.groundAt(x, z);
}

/**
 * Slide a body along the walls that cross it. `body.y` is the floor it stands on, not its feet: a jump never opens a
 * gap. One rule for changing height on the way (steps, stairs, ramps): the end must also be free at its own floor and
 * be a step this body can climb, or it stays where it was. So "free where you stand" holds at every height.
 */
export function moveOnStorey(world: StoreyWorld, x: number, z: number, dx: number, dz: number, radius: number, body: Body, feet: number, out: MoveResult): MoveResult {
  const level = body.y;
  world.collision.move(x, z, dx, dz, radius, out, body);
  const next = floorUnder(world, out.x, out.z, feet, body.stepUp);
  if (next !== level) {
    body.y = next;
    if (!world.collision.isFree(out.x, out.z, radius, body) || (world.floors?.riserAt(out.x, out.z, feet + body.stepUp) ?? 0) > body.stepUp) {
      out.x = x;
      out.z = z;
      out.hit = out.blocked = true;
    }
    body.y = level;
  }
  return out;
}

// ---------- ctx.query ----------

const MIN_RADIUS = 0.05;
const clamp = (v: number, lo: number, hi: number) => (v < lo ? lo : v > hi ? hi : v);

/**
 * World questions for any body: the player, later a person, a cart, a car. `world.floors`, `world.collision` and
 * `world.groundAt` are read on every call, so interiors may come and go.
 */
export function createWorldQuery(world: StoreyWorld & Pick<PlayerWorld, 'bounds'>): WorldQuery {
  // Filled at the start of each call and done with at its end.
  const slide = newMoveResult();
  const body: Body = { y: 0, height: 0, stepUp: 0 };
  const fill = (m: Mover): Body | undefined => {
    if (!world.floors?.near(m.x, m.z)) return undefined;
    body.y = floorUnder(world, m.x, m.z, m.y, m.stepUp);
    body.height = m.height;
    body.stepUp = m.stepUp;
    return body;
  };
  return {
    floorAt: (m) => (world.floors?.near(m.x, m.z) ? floorUnder(world, m.x, m.z, m.y, m.stepUp) : world.groundAt(m.x, m.z)),

    move(m, dx, dz) {
      const b = world.bounds;
      const tx = clamp(m.x + dx, b.minX, b.maxX);
      const tz = clamp(m.z + dz, b.minZ, b.maxZ);
      const edge = tx !== m.x + dx || tz !== m.z + dz;
      const radius = Math.max(MIN_RADIUS, m.radius);
      const at = fill(m);
      if (at) moveOnStorey(world, m.x, m.z, tx - m.x, tz - m.z, radius, at, m.y, slide);
      else world.collision.move(m.x, m.z, tx - m.x, tz - m.z, radius, slide);
      return { x: slide.x, z: slide.z, hit: slide.hit || edge };
    },

    isFree(m) {
      const b = world.bounds;
      return m.x >= b.minX && m.x <= b.maxX && m.z >= b.minZ && m.z <= b.maxZ && world.collision.isFree(m.x, m.z, Math.max(MIN_RADIUS, m.radius), fill(m));
    },
  };
}

// ---------- the player's modes ----------

type Feet = { x: number; y: number; z: number };

/** CollisionWorld's queries for the player on one storey. Each player state has its own, so several can take turns. */
class PlayerView implements PlayerWorld {
  readonly collision: PlainCollision;
  /** Feet at the start of the step. */
  feet = 0;
  readonly body: Body = { y: 0, height: PLAYER.height, stepUp: PLAYER.stepUp };
  /** Always the world this view was last asked for. */
  world!: StoreyWorld & Pick<PlayerWorld, 'bounds'>;

  constructor() {
    this.collision = this as unknown as PlainCollision;
  }

  from(world: StoreyWorld & Pick<PlayerWorld, 'bounds'>, s: Feet): this {
    this.world = world;
    this.feet = s.y;
    this.body.y = floorUnder(world, s.x, s.z, s.y, this.body.stepUp);
    return this;
  }

  get bounds() {
    return this.world.bounds;
  }

  groundAt = (x: number, z: number): number => floorUnder(this.world, x, z, this.feet, this.body.stepUp);

  move(x: number, z: number, dx: number, dz: number, radius: number, out: MoveResult = newMoveResult()): MoveResult {
    return moveOnStorey(this.world, x, z, dx, dz, radius, this.body, this.feet, out);
  }

  isFree(x: number, z: number, radius: number): boolean {
    const level = this.body.y;
    this.body.y = this.groundAt(x, z);
    const free = this.world.collision.isFree(x, z, radius, this.body);
    this.body.y = level;
    return free;
  }

  nearestFree(x: number, z: number, radius: number, maxSearch = 300): { x: number; z: number } | null {
    return this.world.collision.nearestFree(x, z, radius, maxSearch, this.body);
  }

  distanceToWalls(x: number, z: number, maxDist: number): number {
    return this.world.collision.distanceToWalls(x, z, maxDist, this.body);
  }

  solidAt(x: number, z: number): string | null {
    return this.world.collision.solidAt(x, z, this.body);
  }
}

const views = new WeakMap<object, PlayerView>();

/** The world for one step of this player state. Away from every loaded interior that is the outdoor world itself. */
export function playerView(world: PlayerWorld, s: Feet): PlayerWorld {
  const w = world as unknown as StoreyWorld & Pick<PlayerWorld, 'bounds'>;
  if (!w.floors?.near(s.x, s.z)) return world;
  let view = views.get(s);
  if (!view) views.set(s, (view = new PlayerView()));
  return view.from(w, s);
}

// ---------- until floors.patch is applied ----------

/** Copy an outdoor collision world, whatever other tracks have added to it, into one that knows storeys. */
export function withStoreys(plain: PlainCollision): CollisionWorld {
  if (typeof (plain as unknown as { group?: unknown }).group === 'function') return plain as unknown as CollisionWorld;
  type Solid = { id: string; rings: [number, number][][] };
  const from = plain as unknown as { seg: number[]; solids: Solid[]; cell: number };
  const out = new CollisionWorld(from.cell);
  const edges = new Set<string>();
  const name = (a: readonly number[], b: readonly number[]) => `${a[0]},${a[1]},${b[0]},${b[1]}`;
  for (const s of from.solids) {
    out.addPolygon(s.id, { outer: s.rings[0]!, holes: s.rings.slice(1) });
    for (const ring of s.rings) ring.forEach((p, i) => edges.add(name(p, ring[(i + 1) % ring.length]!)));
  }
  for (let i = 0; i < from.seg.length; i += 4) {
    const a: [number, number] = [from.seg[i]!, from.seg[i + 1]!];
    const b: [number, number] = [from.seg[i + 2]!, from.seg[i + 3]!];
    if (!edges.has(name(a, b))) out.addWall(a, b);
  }
  return out;
}

/**
 * Give a running game storeys. Does nothing but add to `world.floors` once the player code knows about it; before that it
 * also swaps `world.collision` for the version that knows heights and wraps the movement modes that exist.
 * Returns the collision world to add interior walls to.
 */
export function installStoreys(world: PlayerWorld, floors: FloorSource, modes = ['walk', 'fly', 'ride', 'runout']): CollisionWorld {
  const w = world as unknown as StoreyWorld;
  // floors.patch applied: the world has a stack of floors, interiors are one source among others.
  const stack = w.floors as { add?: (f: FloorSource) => void } | undefined;
  if (typeof stack?.add === 'function') {
    stack.add(floors);
    return w.collision;
  }
  w.floors = floors;
  if (typeof (world.collision as unknown as { group?: unknown }).group === 'function') return w.collision;
  w.collision = withStoreys(world.collision);
  for (const id of modes) {
    const mode = getMode(id);
    if (!mode) continue;
    const enter = mode.enter;
    registerMode({
      id,
      step: (s, cmd, at, dt) => mode.step(s, cmd, playerView(at, s), dt),
      ...(enter ? { enter: (s, at) => enter.call(mode, s, playerView(at, s)) } : {}),
    });
  }
  return w.collision;
}
