/**
 * Class change: everybody else is walking too. Pure TypeScript; scene.ts draws them.
 *
 * They go from door to door along the mapped paths and take their seats one by one, so the paths empty as the bell comes
 * closer. That is the game's oldest clock: when you are the only one left outside, you are late.
 * They are mood and a clock, not an obstacle course: somebody who never dodges bumps into about one person per class and
 * loses 0.3 s, whichever way they go.
 */
import type { WorldQuery, XZ } from '../../shared/types';
import type { Campus, Door } from './campus';
import type { Random } from './day';
import { type PathGraph, lengthOf } from './nav';

/** One way somebody may walk, from door to door. */
export interface CrowdRoute {
  line: XZ[];
  /** Distance along the line at each point. */
  at: number[];
  length: number;
  /** Door it starts from. */
  from: number;
}

/**
 * The only place where the crowd's routes come from. Now: the footpaths of paths.json between my own list of doors.
 * Once public/data/nav/ exists, walk its walk.json between the doors of doors.json here and nothing else changes.
 */
export function crowdRoutes(campus: Campus, graph: PathGraph, random: Random, tries: number): CrowdRoute[] {
  const out: CrowdRoute[] = [];
  for (let i = 0; i < tries; i++) {
    const a = campus.doors[Math.floor(random() * campus.doors.length)]!;
    const b = campus.doors[Math.floor(random() * campus.doors.length)]!;
    if (a.code === b.code || Math.hypot(a.x - b.x, a.z - b.z) > 240) continue;
    const line = graph.route([a.outX, a.outZ], [b.outX, b.outZ]);
    if (!line) continue;
    const length = lengthOf(line);
    if (length < 40 || length > 270) continue;
    const at = [0];
    for (let k = 1; k < line.length; k++) at.push(at[k - 1]! + Math.hypot(line[k]![0] - line[k - 1]![0], line[k]![1] - line[k - 1]![1]));
    out.push({ line, at, length, from: a.index });
  }
  return out;
}

/** Plain data: it survives JSON, and scene.ts only reads it. */
export interface Walker {
  /** Stays the same all day; it also picks the clothes. */
  id: number;
  x: number;
  y: number;
  z: number;
  /** Where they were a step ago; drawing goes between the two. */
  fromX: number;
  fromZ: number;
  yaw: number;
  /** Meters walked, for the swing of the legs. */
  stride: number;
  moving: boolean;
  visible: boolean;
  /** 0..1, how hard somebody just ran into them. */
  jolt: number;
  /** Index into the routes, or -1: not out right now. */
  way: number;
  along: number;
  speed: number;
  delay: number;
  side: number;
  dodge: number;
}

/** Shoulders, not an umbrella: people squeeze past each other and past corners. */
const BODY = { radius: 0.25, height: 1.75, stepUp: 0.35 };

export class Crowd {
  readonly walkers: Walker[] = [];
  private cooldown = 0;

  constructor(
    size: number,
    private readonly query: WorldQuery,
    readonly routes: CrowdRoute[],
  ) {
    for (let id = 0; id < size; id++) this.walkers.push({ id, x: 0, y: 0, z: 0, fromX: 0, fromZ: 0, yaw: 0, stride: 0, moving: false, visible: false, jolt: 0, way: -1, along: 0, speed: 2, delay: 0, side: 1, dodge: 0 });
  }

  /** The bell for the end of class: everybody sets off. Most of them are near `route`, where the player will be. */
  begin(route: XZ[], door: Door | null, random: Random): void {
    const { routes } = this;
    if (!routes.length) return;
    const all = routes.map((_, i) => i);
    const near = all.filter((i) => routes[i]!.line.some((p) => route.some((q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < 40)));
    const sameDoor = door ? all.filter((i) => routes[i]!.from === door.index) : [];
    this.walkers.forEach((w, i) => {
      const pool = i < 14 && sameDoor.length ? sameDoor : random() < 0.85 && near.length ? near : all;
      w.way = pool[Math.floor(random() * pool.length)]!;
      const way = routes[w.way]!;
      w.speed = 1.8 + random() * 0.8;
      w.side = (random() < 0.8 ? 1 : -1) * (0.4 + random() * 1.5);
      w.dodge = w.jolt = 0;
      w.along = 0;
      if (pool === sameDoor) {
        // Out of your own class, right behind you.
        w.delay = 0.4 + random() * 9;
        w.speed = Math.max(w.speed, way.length / (62 - w.delay));
      } else if (i % 9 === 0) {
        // The ones who are nearly late, like you: they come running when everybody else is inside.
        w.speed = 4.2 + random() * 1.2;
        w.delay = Math.max(20, 62 + random() * 14 - way.length / w.speed);
      } else {
        // In their seats between 22 and 60 seconds from now, wherever that puts them on their way at this moment.
        const arrive = 22 + random() * 38;
        const travel = way.length / w.speed;
        w.delay = Math.max(0, arrive - travel);
        w.along = Math.max(0, way.length - w.speed * arrive);
      }
      w.visible = false;
      w.stride = random() * 3;
    });
  }

  clear(): void {
    for (const w of this.walkers) {
      w.way = -1;
      w.visible = false;
    }
  }

  /** Move everybody. Returns the walker the player ran into, if any. */
  step(dt: number, px: number, pz: number, vx: number, vz: number): Walker | null {
    let bumped: Walker | null = null;
    this.cooldown -= dt;
    const speed = Math.hypot(vx, vz);
    for (const w of this.walkers) {
      const way = this.routes[w.way];
      if (!way) continue;
      if (w.delay > 0) {
        w.delay -= dt;
        continue;
      }
      if (w.jolt > 0) w.jolt = Math.max(0, w.jolt - dt * 1.6);
      const go = w.speed * (w.jolt > 0.4 ? 0.15 : 1) * dt;
      w.along += go;
      w.stride += go;
      if (w.along >= way.length) {
        w.way = -1;
        w.visible = false;
        continue;
      }
      let k = 1;
      while (k < way.at.length - 1 && way.at[k]! < w.along) k++;
      const a = way.line[k - 1]!;
      const b = way.line[k]!;
      const seg = Math.max(0.01, way.at[k]! - way.at[k - 1]!);
      const t = (w.along - way.at[k - 1]!) / seg;
      const ux = (b[0] - a[0]) / seg;
      const uz = (b[1] - a[1]) / seg;
      // Keep to one side of the path, closing in at the doors.
      const taper = Math.min(1, w.along / 5, (way.length - w.along) / 5);
      const cx = a[0] + (b[0] - a[0]) * t;
      const cz = a[1] + (b[1] - a[1]) * t;
      let off = (w.side + w.dodge) * taper;
      if (!this.query.isFree({ ...BODY, x: cx - uz * off, y: w.y, z: cz + ux * off })) off = 0;
      const tx = cx - uz * off;
      const tz = cz + ux * off;
      const ease = w.visible ? 1 - Math.exp(-6 * dt) : 1;
      w.fromX = w.visible ? w.x : tx;
      w.fromZ = w.visible ? w.z : tz;
      w.x += (tx - w.x) * ease;
      w.z += (tz - w.z) * ease;
      w.y = this.query.floorAt({ ...BODY, x: w.x, y: w.y, z: w.z });
      const yaw = Math.atan2(ux, -uz);
      w.yaw += Math.atan2(Math.sin(yaw - w.yaw), Math.cos(yaw - w.yaw)) * (1 - Math.exp(-7 * dt));
      w.moving = true;
      w.visible = true;

      const dx = w.x - px;
      const dz = w.z - pz;
      const d = Math.hypot(dx, dz);
      if (d < 3.2 && speed > 1) {
        // They see you coming and lean out of the way, not always far enough.
        const across = dx * -uz + dz * ux;
        w.dodge += (Math.sign(across || 1) * 0.55 - w.dodge) * (1 - Math.exp(-4 * dt));
        if (d < 0.62 && this.cooldown <= 0 && speed > 3 && dx * vx + dz * vz > 0) {
          this.cooldown = 0.9;
          w.jolt = 1;
          bumped = w;
        }
      } else w.dodge *= Math.exp(-1.2 * dt);
    }
    return bumped;
  }

  /** People close enough to hear. */
  countNear(x: number, z: number, r: number): number {
    let n = 0;
    for (const w of this.walkers) if (w.visible && Math.hypot(w.x - x, w.z - z) < r) n++;
    return n;
  }
}
