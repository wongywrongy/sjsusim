/**
 * Simulated players. They press the same buttons a person does (a PlayerCommand per tick) and go through the real
 * player step, so walls, corners and acceleration cost them what they cost you.
 *
 *   regular    has walked the campus for a year: the shortest way, over the grass, at a run
 *   coffee     the same person, who also stops at a stand when it pays off
 *   pavement   a first-week student: reads the map standing still, then follows the mapped paths
 *   lost       runs toward where the building must be, sees 30 m, tries openings, doubles back, until a door shows up
 *   stroller   the regular's route, but never runs
 */
import type { XZ } from '../../shared/types';
import { type PlayerWorld, stepPlayer } from '../../src/player/sim';
import { FIXED_DT, type PlayerCommand, type PlayerState, createPlayerState, emptyCommand, wrapAngle } from '../../src/player/state';
import { type Campus, STANDS } from './campus';
import { type Day, RULES, type Random, seeded } from './day';
import { type Nav, type PathGraph, lengthOf } from './nav';
import { Round } from './round';

export type BotKind = 'regular' | 'coffee' | 'pavement' | 'lost' | 'stroller';
export const BOTS: BotKind[] = ['regular', 'coffee', 'pavement', 'lost', 'stroller'];

/** Radians per second. A quick flick with a mouse is faster, but nobody turns on a dime while running. */
const TURN = 5.5;

export class Bot {
  private leg = -1;
  private wait = 0;
  private line: XZ[] = [];
  private next = 0;
  private stand: XZ | null = null;
  private seen = false;
  /** Seconds of pushing without moving, then seconds left of stepping aside, and to which side. */
  private caught = 0;
  private aside = 0;
  private side = 1;
  /** Where the lost one is heading right now, for how long already, and the places already tried. */
  private spot: XZ | null = null;
  private spotAge = 0;
  private readonly visits = new Map<string, number>();
  private readonly random: Random;

  constructor(
    readonly kind: BotKind,
    readonly round: Round,
    readonly campus: Campus,
    readonly nav: Nav,
    readonly graph: PathGraph,
  ) {
    this.random = seeded(`${kind} ${round.day.key}`);
  }

  command(s: PlayerState, dt: number): PlayerCommand {
    const cmd = emptyCommand(s.yaw, 0);
    const r = this.round;
    if (r.phase === 'class') r.skip();
    if (r.phase === 'stairs') cmd.run = this.kind !== 'stroller';
    if (r.phase !== 'walk') return cmd;
    if (r.leg !== this.leg) this.plan(s);
    this.wait -= dt;
    if (this.wait > 0) return cmd;
    cmd.run = this.kind !== 'stroller';

    if (this.stand) {
      const [x, z] = this.stand;
      if (r.coffee > 0) {
        this.stand = null;
        this.setLine(this.shortest(s));
      } else if (Math.hypot(x - s.x, z - s.z) < RULES.coffee.reach - 0.6) return cmd;
    }

    const goal = this.kind === 'lost' && !this.seen ? this.feel(s) : this.follow(s);
    const want = Math.atan2(goal[0] - s.x, -(goal[1] - s.z));
    const turn = wrapAngle(want - s.yaw);
    cmd.yaw = s.yaw + Math.max(-TURN * dt, Math.min(TURN * dt, turn));
    // Nobody sprints sideways: slow down through a sharp turn.
    cmd.moveZ = Math.abs(turn) > 1.2 ? 0.25 : 1;
    // Caught on a pillar: step aside like anybody would, to the other side the next time.
    this.caught = Math.hypot(s.vx, s.vz) < 0.6 ? this.caught + dt : 0;
    if (this.caught > 0.5) {
      this.caught = 0;
      this.aside = 0.4;
      this.side = -this.side;
    }
    if (this.aside > 0) {
      this.aside -= dt;
      if (this.aside <= 0 && this.kind !== 'lost') this.setLine(this.stand ? (this.nav.search([s.x, s.z], [this.stand])?.line ?? [this.stand]) : this.shortest(s));
      cmd.moveX = this.side;
      cmd.moveZ = -0.3;
    }
    return cmd;
  }

  // ---------- planning ----------

  private plan(s: PlayerState): void {
    const r = this.round;
    this.leg = r.leg;
    this.stand = null;
    this.seen = false;
    this.caught = this.aside = 0;
    this.spot = null;
    this.visits.clear();
    if (this.kind === 'pavement') {
      // Unfold the map, find yourself, find the building: four to seven seconds.
      this.wait = 4 + this.random() * 3;
      r.useMap();
      const doors = r.target.doors;
      const lines = doors.map((d) => this.graph.route([s.x, s.z], [d.outX, d.outZ])).filter((l) => l !== null);
      lines.sort((a, b) => lengthOf(a) - lengthOf(b));
      this.setLine(lines[0] ?? this.shortest(s));
    } else if (this.kind === 'lost') {
      this.wait = 3 + this.random() * 2;
      r.useMap();
    } else {
      this.wait = 0.5 + this.random() * 0.4;
      const direct = this.shortest(s);
      this.setLine(direct);
      if (this.kind === 'coffee' && r.coffee < 8) this.considerCoffee(s, lengthOf(direct));
    }
  }

  private shortest(s: PlayerState): XZ[] {
    const doors = this.round.target.doors;
    return this.nav.search([s.x, s.z], doors.map((d): XZ => [d.outX, d.outZ]))?.line ?? [[s.x, s.z]];
  }

  /** A cup is worth it if the detour costs less than it gives back over this leg and the next. */
  private considerCoffee(s: PlayerState, direct: number): void {
    const { boost, order, lasts } = RULES.coffee;
    const left = this.round.left * RULES.minute;
    let gain = 2;
    for (const stand of STANDS) {
      const to = this.nav.search([s.x, s.z], [stand.at]);
      const on = this.nav.search(stand.at, this.round.target.doors.map((d): XZ => [d.outX, d.outZ]));
      if (!to || !on) continue;
      const now = (to.length + on.length / boost) / 6 + order + 2;
      const unused = Math.max(0, lasts - on.length / 6 / boost);
      const later = this.round.leg < this.round.day.classes.length - 1 ? unused * (boost - 1) * 0.9 : 0;
      const g = direct / 6 + later - now;
      if (now < left - 8 && g > gain) {
        gain = g;
        this.stand = stand.at;
        this.setLine(to.line);
      }
    }
  }

  private setLine(line: XZ[]): void {
    this.line = line;
    this.next = Math.min(1, line.length - 1);
  }

  // ---------- moving ----------

  /** Run along the planned line, looking a few meters ahead; at the end, into the door. */
  private follow(s: PlayerState): XZ {
    const door = this.round.target.doors.map((d) => ({ d, m: Math.hypot(d.outX - s.x, d.outZ - s.z) })).sort((a, b) => a.m - b.m)[0]!;
    if (door.m < 1.6 && !this.stand) return [door.d.x - door.d.nx, door.d.z - door.d.nz];
    while (this.next < this.line.length - 1) {
      const p = this.line[this.next]!;
      const near = Math.hypot(p[0] - s.x, p[1] - s.z);
      const q = this.line[this.next + 1]!;
      if (near < 0.9 || (near < 5 && this.nav.clear(s.x, s.z, q[0], q[1], 0.4))) this.next++;
      else break;
    }
    return this.line[this.next] ?? [s.x, s.z];
  }

  /** No plan: of the open directions in sight, take the one that ends nearest to the building, less often if tried before. */
  private feel(s: PlayerState): XZ {
    const b = this.round.target;
    for (const d of b.doors) {
      if (Math.hypot(d.outX - s.x, d.outZ - s.z) < 32 && this.nav.clear(s.x, s.z, d.outX, d.outZ, 0.36)) {
        this.seen = true;
        this.setLine([[s.x, s.z], [d.outX, d.outZ]]);
        return this.follow(s);
      }
    }
    const cell = (x: number, z: number) => `${Math.round(x / 9)},${Math.round(z / 9)}`;
    this.spotAge += FIXED_DT;
    if (this.spot && this.spotAge < 6 && Math.hypot(this.spot[0] - s.x, this.spot[1] - s.z) > 1.5) return this.spot;
    const here = cell(s.x, s.z);
    this.visits.set(here, (this.visits.get(here) ?? 0) + 1);
    let bestCost = Infinity;
    for (let k = 0; k < 32; k++) {
      const a = (k / 32) * 2 * Math.PI;
      let free = 0;
      while (free < 30 && this.nav.world.isFree(s.x + Math.sin(a) * (free + 0.6), s.z - Math.cos(a) * (free + 0.6), 0.45)) free += 0.6;
      for (const reach of [free * 0.55, free - 0.6]) {
        if (reach < 2) continue;
        const x = s.x + Math.sin(a) * reach;
        const z = s.z - Math.cos(a) * reach;
        const cost = Math.hypot(b.x - x, b.z - z) + 16 * (this.visits.get(cell(x, z)) ?? 0) + this.random() * 5;
        if (cost < bestCost) {
          bestCost = cost;
          this.spot = [x, z];
        }
      }
    }
    this.spotAge = 0;
    return this.spot ?? [b.x, b.z];
  }
}

/** Play a whole day without a browser. */
export function playDay(day: Day, kind: BotKind, world: PlayerWorld, campus: Campus, nav: Nav, graph: PathGraph): Round {
  const round = new Round(day, campus, nav);
  const bot = new Bot(kind, round, campus, nav, graph);
  const s = createPlayerState({ x: day.arrival.at[0], z: day.arrival.at[1], yaw: (day.arrival.yaw * Math.PI) / 180 });
  round.begin();
  // Five classes can't take longer than five full periods plus the give-up time and the seats between them.
  for (let tick = 0; tick < 60 * 700 && round.phase !== 'over'; tick++) {
    const cmd = bot.command(s, FIXED_DT);
    if (round.phase === 'walk') stepPlayer(s, cmd, world, FIXED_DT * round.pace(cmd.run));
    for (const e of round.step(FIXED_DT, s, cmd.run)) {
      if (e.type === 'leave' && e.door) {
        s.x = e.door.outX;
        s.z = e.door.outZ;
        s.vx = s.vz = 0;
        s.yaw = Math.atan2(e.door.nx, -e.door.nz);
      }
    }
  }
  return round;
}
