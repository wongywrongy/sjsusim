/**
 * One day of classes as a state machine. Pure: no DOM, no three.js, no clocks of its own. The browser game, the
 * simulated players and the test all run this same code.
 *
 *   ready -> walk -> stairs -> class -> walk -> ... -> over
 *
 *   walk     15 campus minutes to find the building and get in. The bell rings at zero, the clock runs on.
 *   stairs   in the right building: one flight per floor in the room number, clock still running
 *   class    seated. Whatever is left before the bell is yours: the map is on the desk until it rings (or until skip()).
 *
 * Feed it with step(dt, player, running); it returns what happened. The caller moves the player on "leave".
 */
import type { XZ } from '../../shared/types';
import type { PlayerState } from '../../src/player/state';
import { type Building, type Campus, type Door, STANDS } from './campus';
import { type ClassRow, type Day, RULES, flights, gradeFor } from './day';
import { type Nav, lengthOf } from './nav';

export type Phase = 'ready' | 'walk' | 'stairs' | 'class' | 'over';

export interface LegResult {
  row: ClassRow;
  /** Campus minutes left when you sat down; negative when late. */
  spare: number;
  missed: boolean;
  letter: string;
  points: number;
  /** The map stayed folded. */
  byHeart: boolean;
  coffee: boolean;
  /** Meters run, and the shortest way there was from where you started. */
  meters: number;
  best: number;
  /** Where you went, one point every 0.25 s, so it doubles as the ghost of a later try. */
  trail: XZ[];
  bestLine: XZ[];
}

export type RoundEvent =
  | { type: 'leave'; leg: number; door: Door | null }
  | { type: 'minute'; left: number }
  | { type: 'bell' }
  | { type: 'wrong'; building: Building; door: Door }
  | { type: 'enter'; door: Door; flights: number }
  | { type: 'floor'; floor: number }
  | { type: 'ordering' }
  | { type: 'coffee'; stand: number }
  | { type: 'seat'; result: LegResult }
  | { type: 'over' };

/** Seconds between two trail points. */
export const TRAIL_STEP = 0.25;
/** A door works from this far in front of the wall, and this far to each side of its middle. */
const DOOR_DEPTH = 0.75;
const DOOR_HALF = 1.25;
/** Seated for at least this long, even with no time to spare: long enough to see the grade and the better way. */
const SEAT_SECONDS = 3.4;

export class Round {
  phase: Phase = 'ready';
  leg = 0;
  /** Minutes since midnight, running. */
  clock: number;
  results: LegResult[] = [];
  /** Seconds of running left in the cup. */
  coffee = 0;
  /** 0..1 while you wait at a stand. */
  order = 0;
  orderingAt = -1;
  /** The floor you are on while climbing. */
  floor = 1;
  /** The door this leg started from; null for the first. */
  from: Door | null = null;

  private trail: XZ[] = [];
  private trailClock = 0;
  private meters = 0;
  private last: XZ | null = null;
  private mapUsed = false;
  private coffeeUsed = false;
  private bellRung = false;
  private entered: Door | null = null;
  private climb = 0;
  private climbed = 0;
  private seated = 0;
  private wrongAt = -1;
  private legStart: XZ;
  private best: { line: XZ[]; length: number; door: Door } | null = null;

  constructor(
    readonly day: Day,
    readonly campus: Campus,
    readonly nav: Nav,
  ) {
    this.clock = day.classes[0]!.start - RULES.passing;
    this.legStart = day.arrival.at;
  }

  get row(): ClassRow {
    return this.day.classes[Math.min(this.leg, this.day.classes.length - 1)]!;
  }

  get target(): Building {
    return this.campus.byCode.get(this.row.code)!;
  }

  /** Campus minutes until the bell; negative after it. */
  get left(): number {
    return this.row.start - this.clock;
  }

  /** Real seconds since this leg began. */
  get seconds(): number {
    return (RULES.passing - this.left) * RULES.minute;
  }

  /** How much faster than normal the player's body runs right now. */
  pace(running: boolean): number {
    return running && this.coffee > 0 ? RULES.coffee.boost : 1;
  }

  begin(): RoundEvent[] {
    if (this.phase !== 'ready') return [];
    return [this.startLeg(null)];
  }

  /** The map was unfolded. */
  useMap(): void {
    if (this.phase === 'walk') this.mapUsed = true;
  }

  get usedMap(): boolean {
    return this.mapUsed;
  }

  /** Stop studying the map and let the class begin. */
  skip(): void {
    if (this.phase === 'class' && this.seated > 0.6) this.seated = Infinity;
  }

  /** The shortest way for this leg from where it started. Computed once, on demand. */
  shortest(): { line: XZ[]; length: number; door: Door } {
    if (!this.best) {
      const doors = this.target.doors;
      const found = this.nav.search(this.legStart, doors.map((d): XZ => [d.outX, d.outZ]));
      const door = doors[found?.target ?? 0]!;
      const line = found?.line ?? [this.legStart, [door.outX, door.outZ]];
      this.best = { line, length: lengthOf(line), door };
    }
    return this.best;
  }

  step(dt: number, s: Pick<PlayerState, 'x' | 'z' | 'vx' | 'vz'>, running: boolean): RoundEvent[] {
    const out: RoundEvent[] = [];
    if (this.phase === 'ready' || this.phase === 'over') return out;

    if (this.phase === 'class') {
      this.seated += dt;
      const result = this.results.at(-1)!;
      const free = Math.max(SEAT_SECONDS, result.spare * RULES.minute);
      // Study time runs on the same clock: what you see is what you had left.
      this.clock = Math.min(Math.max(this.row.start, this.clock), this.clock + dt / RULES.minute);
      if (this.seated >= free) {
        if (this.leg === this.day.classes.length - 1) {
          this.phase = 'over';
          out.push({ type: 'over' });
        } else {
          this.clock = this.row.start + RULES.classLength;
          this.leg++;
          out.push(this.startLeg(this.entered));
        }
      }
      return out;
    }

    const before = Math.ceil(this.left - 1e-9);
    this.clock += dt / RULES.minute;
    const after = Math.ceil(this.left - 1e-9);
    if (after !== before && after >= 0) out.push({ type: 'minute', left: after });
    if (!this.bellRung && this.left <= 0) {
      this.bellRung = true;
      out.push({ type: 'bell' });
    }

    if (this.phase === 'stairs') {
      this.climb += dt / (running ? RULES.flightRun : RULES.flightWalk);
      const total = flights(this.row.floor);
      while (this.climbed < Math.min(total, Math.floor(this.climb + 1e-9))) {
        this.climbed++;
        this.floor += Math.sign(this.row.floor - 1);
        out.push({ type: 'floor', floor: this.floor });
      }
      // Half a second in the doorway of the room, so a ground-floor class still has an arrival.
      if (this.climb >= total + 0.35) out.push(this.sit(false));
      return out;
    }

    // ---------- walking ----------
    if (this.last) this.meters += Math.hypot(s.x - this.last[0], s.z - this.last[1]);
    this.last = [s.x, s.z];
    this.trailClock += dt;
    while (this.trailClock >= TRAIL_STEP) {
      this.trailClock -= TRAIL_STEP;
      this.trail.push([Math.round(s.x * 10) / 10, Math.round(s.z * 10) / 10]);
    }

    if (this.coffee > 0 && running && Math.hypot(s.vx, s.vz) > 1) this.coffee = Math.max(0, this.coffee - dt);
    this.stepCoffee(dt, s, out);

    const door = this.doorAt(s);
    if (door && door.code === this.row.code) {
      this.phase = 'stairs';
      this.entered = door;
      this.climb = this.climbed = 0;
      this.floor = 1;
      out.push({ type: 'enter', door, flights: flights(this.row.floor) });
    } else if (door) {
      if (this.wrongAt !== door.index) out.push({ type: 'wrong', building: this.campus.byCode.get(door.code)!, door });
      this.wrongAt = door.index;
    } else {
      if (this.wrongAt >= 0) {
        const d = this.campus.doors[this.wrongAt]!;
        if (Math.hypot(s.x - d.outX, s.z - d.outZ) > 2.5) this.wrongAt = -1;
      }
      if (this.left <= -RULES.giveUp) out.push(this.sit(true));
    }
    return out;
  }

  /** The door the player is pushing against, if any. */
  doorAt(s: Pick<PlayerState, 'x' | 'z' | 'vx' | 'vz'>): Door | null {
    for (const d of this.campus.doors) {
      const dx = s.x - d.x;
      const dz = s.z - d.z;
      if (Math.abs(dx) > 2 || Math.abs(dz) > 2) continue;
      const out = dx * d.nx + dz * d.nz;
      const along = Math.abs(dx * -d.nz + dz * d.nx);
      if (out > DOOR_DEPTH || out < 0 || along > DOOR_HALF) continue;
      // Walking past a door is not walking into it.
      if (s.vx * d.nx + s.vz * d.nz < -0.35 || out < 0.42) return d;
    }
    return null;
  }

  private stepCoffee(dt: number, s: Pick<PlayerState, 'x' | 'z'>, out: RoundEvent[]): void {
    const { reach, order, lasts } = RULES.coffee;
    let at = -1;
    if (this.coffee < lasts * 0.9) STANDS.forEach((stand, i) => Math.hypot(s.x - stand.at[0], s.z - stand.at[1]) < reach && (at = i));
    if (at !== this.orderingAt) {
      this.order = 0;
      this.orderingAt = at;
      if (at >= 0) out.push({ type: 'ordering' });
    }
    if (at < 0) return;
    this.order += dt / order;
    if (this.order >= 1) {
      this.coffee = lasts;
      this.coffeeUsed = true;
      this.order = 0;
      this.orderingAt = -1;
      out.push({ type: 'coffee', stand: at });
    }
  }

  private startLeg(door: Door | null): RoundEvent {
    this.phase = 'walk';
    this.from = door;
    this.legStart = door ? [door.outX, door.outZ] : this.day.arrival.at;
    this.trail = [];
    this.trailClock = 0;
    this.meters = 0;
    this.last = null;
    this.mapUsed = false;
    this.coffeeUsed = this.coffee > 0;
    this.bellRung = false;
    this.entered = null;
    this.wrongAt = door?.index ?? -1;
    this.best = null;
    this.order = 0;
    this.orderingAt = -1;
    return { type: 'leave', leg: this.leg, door };
  }

  private sit(missed: boolean): RoundEvent {
    const spare = missed ? -RULES.giveUp : this.left;
    const byHeart = !this.mapUsed && !missed;
    const { letter, points } = missed ? { letter: 'F', points: 0 } : gradeFor(spare, byHeart);
    const best = this.shortest();
    // A missed class still ends at its door, so the next one starts where the schedule expects.
    this.entered ??= best.door;
    if (!missed) this.trail.push([this.entered.x, this.entered.z]);
    const result: LegResult = { row: this.row, spare, missed, letter, points, byHeart: byHeart && spare >= 0, coffee: this.coffeeUsed, meters: this.meters, best: best.length, trail: this.trail, bestLine: best.line };
    this.results.push(result);
    this.phase = 'class';
    this.seated = 0;
    return { type: 'seat', result };
  }
}

export interface Report {
  gpa: number;
  onTime: number;
  /** Whole campus minutes left over, added up over the day. */
  spare: number;
  byHeart: number;
  meters: number;
}

export function reportOf(results: LegResult[]): Report {
  const n = Math.max(1, results.length);
  return {
    gpa: results.reduce((a, r) => a + r.points, 0) / n,
    onTime: results.filter((r) => r.spare >= 0).length,
    spare: results.reduce((a, r) => a + Math.max(0, Math.floor(r.spare + 1e-6)), 0),
    byHeart: results.filter((r) => r.byHeart).length,
    meters: results.reduce((a, r) => a + r.meters, 0),
  };
}

/** Is `a` a better day than `b`? Grades first, then minutes to spare. */
export function beats(a: Report, b: Report): boolean {
  return a.gpa > b.gpa + 1e-6 || (Math.abs(a.gpa - b.gpa) <= 1e-6 && a.spare > b.spare);
}
