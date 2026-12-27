/**
 * Who is out on campus and where they go. Plain data, stepped at 60 Hz, seeded: the same start gives the same day. It never
 * reads the camera or a clock. Everybody walks from one door to another along the walkways, keeps to the right, slows down
 * behind others, waits at signals and makes room for players. How many are out follows public/data/people/crowd.json.
 */
import { type Over, type Told, over } from '../life/over';
import type { Edge, WalkGraph } from './graph';

export interface CrowdPlan {
  /** People who belong to campus on a normal day. */
  population: number;
  /** [hour, share of them outside], in order. In between it is a straight line. */
  day: [number, number][];
  /** Class changes: around `at` (hours) as many more are out, for `minutes`. */
  rush: { at: number; minutes: number; more: number }[];
  /** Of ten people, how many stand somewhere instead of walking. */
  standing: number;
  /** Nobody stands around here: the statue, entrances of the world. */
  quiet: { x: number; z: number; r: number }[];
}

export type Doing = 'inside' | 'walk' | 'stand';

export interface Person {
  id: number;
  doing: Doing;
  /** Seeded number, 0 to 1, for looks and habits. */
  luck: number;
  /** m/s when nothing is in the way. */
  pace: number;
  /** Where to: index into `goals`. */
  goal: number;
  edge: number;
  /** 1 from a to b, -1 back. */
  dir: 1 | -1;
  /** Meters done on this edge, in the direction walked. */
  s: number;
  /** To the right of the middle line, in the direction walked: now, and as this person likes it (0..1 of the room there). */
  off: number;
  side: number;
  dodge: number;
  /** Seconds left: inside, at a light, or standing. */
  wait: number;
  speed: number;
  /** What others and lights allow, 0..1. */
  allow: number;
  x: number;
  z: number;
  px: number;
  pz: number;
  heading: number;
  /** Meters walked: the legs follow this. */
  walked: number;
  /** Index of the player this person looks at, or -1. */
  sees: number;
  /** 0..1: comes out of a door, goes in. */
  seen: number;
  /** Interrupted, and what the pace is multiplied by. */
  over: Over | null;
  hurry: number;
  /** Seconds left of that. */
  rush: number;
}

export interface Someone {
  x: number;
  y?: number;
  z: number;
  /** The building they are in, and the number of its light volume. */
  room?: { building: string; zone: number } | null;
}

/** What lights say at a crossing. */
export type MayCross = (junction: string, phase: number) => boolean;

const wrap = (a: number) => a - Math.PI * 2 * Math.round(a / (Math.PI * 2));
const NEAR = 70;

/** A small seeded generator (mulberry32). */
export class Dice {
  constructor(private a: number) {}
  next(): number {
    this.a = (this.a + 0x6d2b79f5) | 0;
    let t = Math.imul(this.a ^ (this.a >>> 15), 1 | this.a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
}

export class Crowd {
  readonly people: Person[] = [];
  private readonly goals: number[];
  private readonly ways: Int16Array[];
  /** How many of the goals are doors. */
  readonly doors: number;
  private readonly dice: Dice;
  private readonly p = new Float64Array(4);
  private readonly stands: number[];
  private near: Person[] = [];
  private tick = 0;
  private hour = Number.NaN;
  private out = 0;
  /** Where something is going on: people run there (gather), after the last of the doors in `goals`. */
  private site: { node: number; x: number; z: number; x2: number; z2: number } | null = null;
  private settled: Person[] = [];

  constructor(
    readonly graph: WalkGraph,
    /** Nodes people go to, and the way there from everywhere. */
    goals: readonly number[],
    ways: readonly Int16Array[],
    readonly plan: CrowdPlan,
    seed = 1,
  ) {
    this.goals = [...goals];
    this.ways = [...ways];
    this.doors = goals.length;
    this.dice = new Dice(seed);
    this.stands = graph.edges.flatMap((e, i) => (this.goodToStand(e) ? [i] : []));
    for (let id = 0; id < plan.population; id++) {
      const luck = this.dice.next();
      this.people.push({
        id, luck, doing: 'inside', pace: 1.12 + 0.42 * this.dice.next(), goal: 0, edge: 0, dir: 1, s: 0, off: 0, side: 0.35 + 0.6 * this.dice.next(), dodge: 0,
        wait: 0, speed: 0, allow: 1, x: 0, z: 0, px: 0, pz: 0, heading: 0, walked: this.dice.next() * 10, sees: -1, seen: 0, over: null, hurry: 1, rush: 0,
      });
    }
  }

  private goodToStand(e: Edge): boolean {
    if (e.shut || e.width < 2.4 || e.length < 7 || !['path', 'open'].includes(e.kind) || this.graph.isDoor[e.a] || this.graph.isDoor[e.b]) return false;
    // Near where people go anyway.
    const x = (this.graph.x[e.a]! + this.graph.x[e.b]!) / 2, z = (this.graph.z[e.a]! + this.graph.z[e.b]!) / 2;
    if (this.plan.quiet.some((q) => Math.hypot(q.x - x, q.z - z) < q.r + e.length / 2)) return false;
    return this.goals.some((g) => Math.hypot(this.graph.x[g]! - x, this.graph.z[g]! - z) < 70);
  }

  /** Share of the people who are out at an hour. */
  share(hour: number): number {
    const { day, rush } = this.plan;
    let i = 0;
    while (i < day.length - 1 && day[i + 1]![0] <= hour) i++;
    const [h0, v0] = day[i]!, [h1, v1] = day[Math.min(day.length - 1, i + 1)]!;
    let v = h1 > h0 ? v0 + ((v1 - v0) * (hour - h0)) / (h1 - h0) : v0;
    for (const r of rush) v += r.more * Math.max(0, 1 - (Math.abs(hour - r.at) * 60) / r.minutes);
    return Math.max(0, Math.min(1, v));
  }

  private wantedOut(p: Person): boolean {
    return p.id < this.out;
  }

  private walks(p: Person): boolean {
    return p.doing === 'walk';
  }

  private stands_(p: Person): boolean {
    return (p.id * 7) % 10 < this.plan.standing && this.stands.length > 0;
  }

  /** Everybody to where they could well be at this hour, at once: at the start, and when somebody jumps in time. */
  fill(hour: number): void {
    this.hour = hour;
    this.out = Math.round(this.share(hour) * this.people.length);
    this.site = null;
    this.settled = [];
    for (const p of this.people) {
      p.doing = 'inside';
      p.over = null;
      p.hurry = 1;
      p.seen = 0;
      p.wait = 5 + 60 * this.dice.next();
      if (!this.wantedOut(p)) continue;
      if (this.stands_(p)) this.stand(p);
      else {
        // Somewhere on the way from one door to another.
        this.leave(p);
        const steps = Math.floor(this.dice.next() * 14);
        for (let i = 0; i < steps && this.walks(p); i++) this.arrive(p);
        if (!this.walks(p)) this.leave(p);
        p.s = this.dice.next() * this.graph.edges[p.edge]!.length;
      }
      p.seen = 1;
      this.snap(p);
    }
  }

  private stand(p: Person): void {
    p.doing = 'stand';
    p.edge = this.stands[Math.floor(this.dice.next() * this.stands.length)]!;
    const e = this.graph.edges[p.edge]!;
    p.dir = this.dice.next() < 0.5 ? 1 : -1;
    p.s = 1.5 + this.dice.next() * (e.length - 3);
    p.off = this.room(e, p.dir)[1];
    p.wait = 60 + 240 * this.dice.next();
    p.speed = 0;
    this.graph.place(e, p.dir > 0 ? p.s : e.length - p.s, p.off * p.dir, this.p);
    // Turned toward the path, more or less.
    const along = Math.atan2(this.p[2]! * p.dir, -this.p[3]! * p.dir);
    p.heading = wrap(along - Math.PI / 2 + (this.dice.next() - 0.5) * 1.6);
  }

  /** Out of a door toward another one. */
  private leave(p: Person): void {
    const from = Math.floor(this.dice.next() * this.doors);
    p.goal = (from + 1 + Math.floor(this.dice.next() * (this.doors - 1))) % this.doors;
    const node = this.goals[from]!;
    const k = this.ways[p.goal]![node]!;
    if (k < 0) {
      p.doing = 'inside';
      p.wait = 1;
      return;
    }
    p.doing = 'walk';
    p.edge = k;
    const e = this.graph.edges[k]!;
    p.dir = e.a === node ? 1 : -1;
    p.s = 0;
    p.dodge = 0;
    p.allow = 1;
    p.speed = p.pace;
    p.off = this.lane(p, e);
  }

  /** At the end of an edge: on to the next, or in. */
  private arrive(p: Person): void {
    const e = this.graph.edges[p.edge]!;
    const node = p.dir > 0 ? e.b : e.a;
    if (node === this.goals[p.goal]) {
      if (p.goal >= this.doors) return this.settle(p);
      p.doing = 'inside';
      p.wait = 15 + 90 * this.dice.next();
      return;
    }
    const k = this.ways[p.goal]![node]!;
    if (k < 0) {
      p.doing = 'inside';
      p.wait = 5;
      return;
    }
    p.s = Math.max(0, p.s - e.length);
    p.edge = k;
    p.dir = this.graph.edges[k]!.a === node ? 1 : -1;
  }

  /** Free room on an edge, to the right in the direction walked. */
  private room(e: Edge, dir: 1 | -1): [number, number] {
    return dir > 0 ? [e.lo, e.hi] : [-e.hi, -e.lo];
  }

  /** Where this person likes to walk: in the right half. */
  private lane(p: Person, e: Edge): number {
    const [lo, hi] = this.room(e, p.dir);
    const mid = Math.max(lo, Math.min(hi, 0));
    return mid + (hi - mid) * p.side;
  }

  private snap(p: Person): void {
    const e = this.graph.edges[p.edge]!;
    if (p.doing === 'walk') p.off = this.lane(p, e);
    this.graph.place(e, p.dir > 0 ? p.s : e.length - p.s, p.off * p.dir, this.p);
    p.x = p.px = this.p[0]!;
    p.z = p.pz = this.p[1]!;
    if (p.doing === 'walk') p.heading = Math.atan2(this.p[2]! * p.dir, -this.p[3]! * p.dir);
  }

  step(dt: number, hour: number, players: readonly Someone[], mayCross: MayCross = () => true): void {
    this.tick++;
    const gone = Math.abs(hour - this.hour);
    if (!(Math.min(gone, 24 - gone) < 0.05)) this.fill(hour);
    this.hour = hour;
    if (this.tick % 60 === 0) this.out = Math.round(this.share(hour) * this.people.length);
    if (this.tick % 20 === 1) this.near = this.people.filter((p) => p.doing !== 'inside' && players.some((q) => (q.x - p.x) ** 2 + (q.z - p.z) ** 2 < NEAR * NEAR));

    for (const p of this.people) {
      p.px = p.x;
      p.pz = p.z;
      if (p.doing === 'inside') {
        p.wait -= dt;
        if (p.wait > 0 || !this.wantedOut(p)) continue;
        this.leave(p);
        p.seen = 0;
        this.snap(p);
        continue;
      }
      p.seen = Math.min(1, p.seen + dt / 0.6);
      if (p.rush > 0 && (p.rush -= dt) <= 0) p.hurry = 1;
      if (p.over) {
        this.held(p, dt, players);
        continue;
      }
      if (p.doing === 'stand') continue;
      this.walk(p, dt, mayCross);
    }
    for (let i = this.tick % 5; i < this.near.length; i += 5) this.mind(this.near[i]!, players);
  }

  private walk(p: Person, dt: number, mayCross: MayCross): void {
    const { graph } = this;
    let e = graph.edges[p.edge]!;
    // The last step before a crossing: wait for the light.
    let stop = 1;
    const left = e.length - p.s;
    // Through the door and gone.
    if (left < 0.7 && (p.dir > 0 ? e.b : e.a) === this.goals[p.goal]) p.seen = Math.min(p.seen, Math.max(0, left / 0.7));
    if (left < 0.9 && e.kind !== 'crossing') {
      const node = p.dir > 0 ? e.b : e.a;
      const k = node === this.goals[p.goal] ? -1 : this.ways[p.goal]![node]!;
      const n = k < 0 ? null : graph.edges[k]!;
      if (n && n.kind === 'crossing' && n.junction && n.phase >= 0 && !mayCross(n.junction, n.phase)) stop = 0;
    }
    if (p.goal >= this.doors && this.there(p)) return this.settle(p);
    const want = p.pace * p.hurry * Math.min(stop, p.allow);
    p.speed += (want - p.speed) * (1 - Math.exp(-dt / 0.25));
    if (p.speed < 0.02) p.speed = 0;
    // The body cuts corners on its way to this place: the place waits when it is too far ahead.
    graph.place(e, p.dir > 0 ? p.s : e.length - p.s, p.off * p.dir, this.p);
    const lag = Math.hypot(this.p[0]! - p.x, this.p[1]! - p.z);
    p.s += p.speed * dt * Math.max(0, Math.min(1, 1 - (lag - 0.45) / 0.5));
    if (p.s >= e.length) {
      const before = p.off;
      this.arrive(p);
      if (p.doing !== 'walk') return;
      e = graph.edges[p.edge]!;
      const [lo, hi] = this.room(e, p.dir);
      p.off = Math.max(lo, Math.min(hi, before));
    }
    const [lo, hi] = this.room(e, p.dir);
    const line = Math.max(lo, Math.min(hi, this.lane(p, e) + p.dodge));
    // Sideways never faster than a part of the way ahead: nobody glides.
    const most = (0.1 + 0.45 * p.speed) * dt;
    p.off += Math.max(-most, Math.min(most, line - p.off));
    graph.place(e, p.dir > 0 ? p.s : e.length - p.s, p.off * p.dir, this.p);
    const [gx, gz] = [this.p[0]! - p.x, this.p[1]! - p.z];
    const far = Math.hypot(gx, gz);
    const k = Math.min(1 - Math.exp(-dt / 0.22), (1.15 * Math.max(p.speed, 0.25) * dt) / Math.max(far, 1e-6));
    p.x += gx * k;
    p.z += gz * k;
    const [dx, dz] = [p.x - p.px, p.z - p.pz];
    const d = Math.hypot(dx, dz);
    p.walked += d;
    if (d > 0.15 * dt) p.heading = wrap(p.heading + wrap(Math.atan2(dx, -dz) - p.heading) * (1 - Math.exp(-dt / 0.14)));
  }

  /** Look around: who is in the way, and is a player there? */
  private mind(p: Person, players: readonly Someone[]): void {
    const [sin, cos] = [Math.sin(p.heading), Math.cos(p.heading)];
    p.sees = -1;
    for (let i = 0; i < players.length; i++) {
      const q = players[i]!;
      const [dx, dz] = [q.x - p.x, q.z - p.z];
      const d = Math.hypot(dx, dz);
      if (d < 3.6 && (dx * sin - dz * cos) / Math.max(d, 1e-3) > 0.1 && p.luck > 0.25) p.sees = i;
    }
    if (p.doing !== 'walk') return;
    let allow = 1, dodge = 0;
    const meet = (x: number, z: number, wide: number, facing: number, first: boolean) => {
      const [dx, dz] = [x - p.x, z - p.z];
      const ahead = dx * sin - dz * cos, right = dx * cos + dz * sin;
      if (ahead < -0.1 || ahead > 2.6 || Math.abs(right) > wide) return;
      if (facing > 0.4) {
        // The same way: stay behind.
        if (ahead > 0.15) allow = Math.min(allow, Math.max(0, (ahead - 0.65) / 0.9));
        return;
      }
      // Somebody who stands or comes the other way: pass on the side with more room, to the right if both will do.
      const e = this.graph.edges[p.edge]!;
      const [lo, hi] = this.room(e, p.dir);
      const need = wide + 0.05 - Math.abs(right);
      const goRight = right < 0.12 ? p.off + need <= hi + 0.05 || p.off - need < lo : p.off - need < lo - 0.05;
      dodge = (goRight ? 1 : -1) * (goRight ? right + wide : wide - right);
      if (ahead < 1.1 && !first) allow = Math.min(allow, ahead < 0.62 ? 0 : 0.45);
    };
    for (const q of players) meet(q.x, q.z, 0.85, -1, false);
    for (const q of this.near) {
      if (q === p || q.doing === 'inside') continue;
      const dx = q.x - p.x, dz = q.z - p.z;
      if (dx * dx + dz * dz > 7) continue;
      const facing = q.doing === 'walk' && q.speed > 0.2 ? sin * Math.sin(q.heading) + cos * Math.cos(q.heading) : -1;
      meet(q.x, q.z, 0.62, facing, p.id < q.id || q.doing === 'stand');
    }
    // Two who block each other for long: one of them goes. A player who stays in the way is walked around in the end.
    if (allow === 0) {
      p.wait += 5 / 60;
      const player = players.some((q) => Math.hypot(q.x - p.x, q.z - p.z) < 1.2);
      if (p.wait > (player ? 2.5 : 1.5) + p.luck * 2) allow = player ? 0.35 : 0.5;
    } else p.wait = Math.max(0, p.wait - 5 / 60);
    p.allow = allow;
    p.dodge += (dodge - p.dodge) * 0.35;
  }

  // ---------- something happens ----------

  /** Who is out there and near, for whoever wants something from them. */
  around(x: number, z: number, r: number): Person[] {
    return this.people.filter((p) => p.doing !== 'inside' && p.seen > 0.9 && (p.x - x) ** 2 + (p.z - z) ** 2 < r * r);
  }

  /** Stop, and do this for a moment. False: not now. */
  interrupt(p: Person, told: Told): boolean {
    if (p.over || p.doing === 'inside' || p.seen < 0.9) return false;
    p.over = over(told);
    return true;
  }
  private held(p: Person, dt: number, players: readonly Someone[]): void {
    const o = p.over!;
    o.t += dt;
    p.speed = 0;
    if (o.t >= o.long) {
      p.over = null;
      return;
    }
    if (o.look && !o.tip) p.heading = wrap(p.heading + wrap(Math.atan2(o.look[0] - p.x, -(o.look[1] - p.z)) - p.heading) * (1 - Math.exp(-dt / 0.18)));
    const q = o.sway ? players[0] : undefined;
    if (!q) return;
    // The same side as the player, every time, half a moment too late.
    const e = this.graph.edges[p.edge]!, [lo, hi] = this.room(e, p.dir);
    this.graph.place(e, p.dir > 0 ? p.s : e.length - p.s, 0, this.p);
    const [rx, rz] = [-this.p[3]! * p.dir, this.p[2]! * p.dir];
    const at = (p.x - this.p[0]!) * rx + (p.z - this.p[1]!) * rz, to = Math.max(lo, Math.min(hi, (q.x - this.p[0]!) * rx + (q.z - this.p[1]!) * rz));
    const by = Math.max(-1.1 * dt, Math.min(1.1 * dt, (to - at) * dt * 4));
    p.x += rx * by;
    p.z += rz * by;
    p.off = at + by;
    p.speed = Math.abs(by) / dt;
    p.walked += Math.abs(by);
    p.heading = wrap(p.heading + wrap(Math.atan2(q.x - p.x, -(q.z - p.z)) - p.heading) * (1 - Math.exp(-dt / 0.18)));
  }

  /** On to somewhere else from where they are now, turning round if that is shorter. */
  private send(p: Person, goal: number): void {
    const next = this.ways[goal]!, e = this.graph.edges[p.edge]!;
    const dir: 1 | -1 = next[e.a] === p.edge ? 1 : next[e.b] === p.edge ? -1 : p.dir;
    if (dir !== p.dir) {
      p.s = e.length - p.s;
      p.off = -p.off;
      p.dir = dir;
    }
    p.goal = goal;
    p.doing = 'walk';
    p.allow = 1;
    p.dodge = 0;
    p.wait = 0;
  }
  private there(p: Person): boolean {
    const { site } = this;
    if (!site) return false;
    const d = Math.hypot(p.x - site.x, p.z - site.z);
    // As near as they get, or right behind those who were faster.
    // Shoulder to shoulder, not inside each other.
    return d < 1.3 + 2.6 * p.luck || (d < 9 && p.allow < 0.3) || (d < 11 && this.settled.some((q) => (q.x - p.x) ** 2 + (q.z - p.z) ** 2 < 0.5));
  }
  private settle(p: Person): void {
    p.doing = 'stand';
    this.settled.push(p);
    p.speed = 0;
    p.hurry = 1;
    p.px = p.x;
    p.pz = p.z;
    if (this.site) p.heading = Math.atan2(this.site.x2 - p.x, -(this.site.z2 - p.z));
  }

  /** The nearest `most` people within `r` metres go to a node of the walkways, `hurry` times as fast as usual, and stand around x, z. */
  gather(node: number, x: number, z: number, r: number, most: number, hurry: number): number {
    this.disperse();
    const [nx, nz] = [this.graph.x[node]!, this.graph.z[node]!];
    this.site = { node, x: nx, z: nz, x2: x, z2: z };
    this.goals[this.doors] = node;
    this.ways[this.doors] = this.graph.routes(node);
    const list = this.around(nx, nz, r).filter((p) => !p.over && this.ways[this.doors]![this.graph.edges[p.edge]!.a]! >= 0);
    list.sort((a, b) => Math.hypot(a.x - nx, a.z - nz) - Math.hypot(b.x - nx, b.z - nz) || a.id - b.id);
    list.length = Math.min(list.length, most);
    for (const p of list) {
      this.send(p, this.doors);
      p.hurry = hurry;
      p.rush = 60;
    }
    return list.length;
  }
  /** One more out of a door, on the way to where people gather. */
  emerge(door: number, hurry: number): Person | null {
    if (!this.site) return null;
    const node = this.goals[door]!, k = this.ways[this.doors]![node]!;
    const p = this.people.find((q) => q.doing === 'inside');
    if (!p || k < 0) return null;
    p.doing = 'walk';
    p.goal = this.doors;
    p.edge = k;
    p.dir = this.graph.edges[k]!.a === node ? 1 : -1;
    p.s = p.dodge = p.seen = 0;
    p.allow = 1;
    p.speed = p.pace;
    p.hurry = hurry;
    p.rush = 60;
    this.snap(p);
    return p;
  }
  /** It is over: everybody goes on, in at that door or wherever they like. */
  disperse(door = -1): void {
    if (!this.site) return;
    this.site = null;
    this.settled = [];
    for (const p of this.people) {
      if (p.goal < this.doors) continue;
      if (p.doing === 'inside') {
        p.goal = 0;
        continue;
      }
      const e = this.graph.edges[p.edge]!;
      let to = door >= 0 ? door : (p.id * 31 + 7) % this.doors;
      for (let i = 0; i < this.doors && (this.ways[to]![e.a]! < 0 || this.ways[to]![e.b]! < 0); i++) to = (to + 1) % this.doors;
      this.send(p, to);
      p.hurry = 1;
      p.rush = 0;
    }
  }
  /** Everybody near runs for a while, wherever they were going. */
  hurry(x: number, z: number, r: number, by: number, seconds: number): void {
    for (const p of this.around(x, z, r)) {
      if (p.doing !== 'walk') continue;
      p.hurry = by;
      p.rush = seconds;
    }
  }
  /** Where a door is, by its place in the list of goals. */
  doorAt(i: number): { node: number; x: number; z: number } {
    const node = this.goals[i]!;
    return { node, x: this.graph.x[node]!, z: this.graph.z[node]! };
  }
  /** A place on the walkways `far` metres from a door, on the way to somewhere, or -1. */
  before(door: number, far: number): number {
    for (let k = 1; k < this.doors; k++) {
      const to = (door + k * 7) % this.doors;
      let node = this.goals[door]!;
      for (let i = 0; i < 30 && node !== this.goals[to]; i++) {
        const n = this.ways[to]![node]!;
        if (n < 0 || this.graph.edges[n]!.kind === 'crossing') break;
        const e = this.graph.edges[n]!;
        node = e.a === node ? e.b : e.a;
        if (!this.graph.isDoor[node] && Math.hypot(this.graph.x[node]! - this.graph.x[this.goals[door]!]!, this.graph.z[node]! - this.graph.z[this.goals[door]!]!) > far) return node;
      }
    }
    return -1;
  }

  /** Plain data, for a saved game or another player's screen. */
  save(): string {
    return JSON.stringify({ tick: this.tick, hour: this.hour, out: this.out, people: this.people });
  }
}
