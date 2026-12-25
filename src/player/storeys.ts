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
 * Pure TypeScript, no three.js.
 */
import { type Body, type CollisionWorld, type MoveResult, nearestSpot, newMoveResult } from './collision';
import type { PlayerWorld } from './sim';
import { PLAYER } from './state';

export interface FloorSource {
  /** Is there a building with floors at this point or right beside it? Everywhere else the outdoor world answers alone. */
  near(x: number, z: number): boolean;
  /** Height of the highest floor at (x, z) that is not above `top`. Null: no floor here, the outdoor ground counts. */
  floorAt(x: number, z: number, top: number): number | null;
  /** Height of one step if that floor is a stair, else 0. */
  riserAt(x: number, z: number, top: number): number;
}

/**
 * Several sources as one: `world.floors` is one of these, interiors and outdoor terraces each add their own. The highest
 * floor within reach counts.
 */
export class FloorStack implements FloorSource {
  private readonly list: FloorSource[] = [];

  add(source: FloorSource): void {
    if (!this.list.includes(source)) this.list.push(source);
  }

  remove(source: FloorSource): void {
    const i = this.list.indexOf(source);
    if (i >= 0) this.list.splice(i, 1);
  }

  near(x: number, z: number): boolean {
    for (const s of this.list) if (s.near(x, z)) return true;
    return false;
  }

  floorAt(x: number, z: number, top: number): number | null {
    let best: number | null = null;
    for (const s of this.list) {
      const h = s.near(x, z) ? s.floorAt(x, z, top) : null;
      if (h !== null && (best === null || h > best)) best = h;
    }
    return best;
  }

  riserAt(x: number, z: number, top: number): number {
    const h = this.floorAt(x, z, top);
    if (h !== null) for (const s of this.list) if (s.near(x, z) && s.floorAt(x, z, top) === h) return s.riserAt(x, z, top);
    return 0;
  }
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

/** Going up by less than this is walking along a stair, not climbing it: the rounding of a slope's own arithmetic. */
const LEVEL = 1e-6;

/**
 * Slide a body along the walls that cross it. `body.y` is the floor it stands on, not its feet: a jump never opens a
 * gap. One rule for changing height on the way (steps, stairs, ramps): the end must also be free at its own floor, and
 * going UP it must be a step this body can climb, or it stays where it was. So "free where you stand" holds at every
 * height. Down and along are never a matter of step height: a body that got onto seats too tall for it (a jump lifts it
 * the last step onto any floor) walks off them again instead of standing there for good.
 */
export function moveOnStorey(world: StoreyWorld, x: number, z: number, dx: number, dz: number, radius: number, body: Body, feet: number, out: MoveResult): MoveResult {
  const level = body.y;
  world.collision.move(x, z, dx, dz, radius, out, body);
  const next = floorUnder(world, out.x, out.z, feet, body.stepUp);
  if (next !== level) {
    body.y = next;
    if (!world.collision.isFree(out.x, out.z, radius, body) || (next > level + LEVEL && (world.floors?.riserAt(out.x, out.z, feet + body.stepUp) ?? 0) > body.stepUp)) {
      out.x = x;
      out.z = z;
      out.hit = out.blocked = true;
    }
    body.y = level;
  }
  return out;
}

// ---------- the player's modes ----------

type Feet = { x: number; y: number; z: number };

/** CollisionWorld's queries for the player on one storey. Each player state has its own, so several can take turns. */
class PlayerView implements PlayerWorld {
  readonly collision: CollisionWorld;
  /** Feet at the start of the step. */
  feet = 0;
  readonly body: Body = { y: 0, height: PLAYER.height, stepUp: PLAYER.stepUp };
  /** Always the world this view was last asked for. */
  world!: StoreyWorld & Pick<PlayerWorld, 'bounds'>;

  constructor() {
    this.collision = this as unknown as CollisionWorld;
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

  /** The nearest spot where the player could stand, each spot judged at the floor the player would have there. */
  nearestFree(x: number, z: number, radius: number, maxSearch = 300): { x: number; z: number } | null {
    return nearestSpot(x, z, maxSearch, (px, pz) => this.isFree(px, pz, radius));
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
  if (!world.floors?.near(s.x, s.z)) return world;
  let view = views.get(s);
  if (!view) views.set(s, (view = new PlayerView()));
  return view.from(world, s);
}
