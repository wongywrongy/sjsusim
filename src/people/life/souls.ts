/**
 * Everybody near a player as one kind of person, whether they walk about campus (crowd/sim.ts) or have a day of their own
 * (life.ts): where they are, what one can ask of them, and their voice. Nothing is kept here but the way to find them again.
 */
import type { Crowd, Person, Someone } from '../crowd/sim';
import type { Actor, Life } from './life';
import type { Told } from './over';
import type { Speaker } from './speech';

export interface Soul {
  /** Stable while they are here. */
  id: string;
  who: number;
  x: number;
  y: number;
  z: number;
  heading: number;
  /** For what they are known (lines.json); those who only walk by are nobody in particular. */
  type: string;
  seated: boolean;
  /** Metres per second, along `heading`. */
  speed: number;
  /** Nobody has interrupted them just now. */
  free: boolean;
  speaker: Speaker;
  tell(told: Told): boolean;
}

/** The voice of somebody of the crowd. */
class Passer implements Speaker {
  hears: Speaker['hears'] = null;
  readonly put = 0;
  readonly turn = 1;
  constructor(readonly p: Person, private readonly floor: (p: Person) => number) {}
  get who(): number {
    return -1 - this.p.id;
  }
  get here(): boolean {
    return this.p.doing !== 'inside';
  }
  get x(): number {
    return this.p.x;
  }
  get z(): number {
    return this.p.z;
  }
  get px(): number {
    return this.p.px;
  }
  get pz(): number {
    return this.p.pz;
  }
  get y(): number {
    return this.floor(this.p);
  }
  get py(): number {
    return this.y;
  }
}

export class Souls {
  private readonly voices = new Map<number, Passer>();

  constructor(
    private readonly crowd: Crowd,
    private readonly lives: readonly Life[],
    private readonly floor: (p: Person) => number,
  ) {}

  private ofPerson(p: Person): Soul {
    let v = this.voices.get(p.id);
    if (!v) this.voices.set(p.id, (v = new Passer(p, this.floor)));
    return { id: `p${p.id}`, who: p.id, x: p.x, y: v.y, z: p.z, heading: p.heading, type: '', seated: false, speed: p.speed, free: !p.over, speaker: v, tell: (t) => this.crowd.interrupt(p, t) };
  }
  actor(l: Life, a: Actor): Soul {
    const act = a.visit.acts[a.act];
    return { id: `a${a.slot}:${a.turn}`, who: a.who, x: a.x, y: a.y, z: a.z, heading: a.heading, type: a.visit.type, seated: a.put > 0.5, speed: act?.how === 'walk' && !a.over ? a.visit.pace : 0, free: !a.over && act?.how !== 'down' && act?.how !== 'up', speaker: a, tell: (t) => l.interrupt(a, t) };
  }

  /** Nearest first. Indoors only those of the same building and floor, outdoors only those outdoors. */
  near(me: Someone, r: number): Soul[] {
    const out: { s: Soul; d: number }[] = [];
    const y = me.y ?? 0, building = me.room?.building ?? null;
    const far = (o: { x: number; z: number }) => Math.hypot(o.x - me.x, o.z - me.z);
    if (!building) for (const p of this.crowd.around(me.x, me.z, r)) {
      const h = this.floor(p);
      // Not drawn: too far off, or on a storey nobody has looked at.
      if (Number.isFinite(h) && Math.abs(h - y) < 2.5) out.push({ s: this.ofPerson(p), d: far(p) });
    }
    for (const l of this.lives) {
      if (!l.awake || (l.scene.stage.indoors && l.scene.stage.building !== building)) continue;
      for (const a of l.people) if (a.act >= 0 && a.seen > 0.9 && a.inside === (building !== null) && Math.abs(a.y - y) < (building ? 1.4 : 2.5) && far(a) < r) out.push({ s: this.actor(l, a), d: far(a) });
    }
    return out.sort((a, b) => a.d - b.d || (a.s.id < b.s.id ? -1 : 1)).map((o) => o.s);
  }

  /** The same one again, or null once they are gone. */
  find(id: string): Soul | null {
    if (id[0] === 'p') {
      const p = this.crowd.people[Number(id.slice(1))];
      return p && p.doing !== 'inside' ? this.ofPerson(p) : null;
    }
    const [slot, turn] = id.slice(1).split(':').map(Number);
    for (const l of this.lives) for (const a of l.people) if (a.slot === slot) return a.here && a.turn === turn ? this.actor(l, a) : null;
    return null;
  }
}
