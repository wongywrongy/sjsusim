/**
 * Characters out on campus: small scenes at benches, doors and on terraces, for people of a type. A scene names sites,
 * the parts in it with their marks, and what each part does when. New life is a new entry in
 * public/data/people/characters.json, never code. Who plays is anybody of that type whose day has room for it, looks
 * are dealt elsewhere. The outcome is the same list of visits as in a building (scene.ts). Pure and seeded.
 *
 * Marks are [right, out, turn]: metres to the right and away from the site as seen by somebody who stands at it and faces
 * the way it faces, and degrees turned to the right from there. In the open [u, v] is [x, -z].
 */
import { Frame } from '../../interiors/frame';
import type { UV } from '../../interiors/types';
import { between, chance, word } from './chance';
import type { ClubFile } from './clubs';
import type { Days } from './day';
import { type Act, EASE, type Outdoors, type Outside, type Play, type Stage, type Visit } from './scene';
import type { Wear } from '../clothes';
import type { Mix } from './zones';

type Mark = [right: number, out: number, turn?: number];
export interface Site {
  x: number;
  z: number;
  /** Compass bearing it faces. */
  bearing: number;
  /** A door (data/nav/doors.json) that something is stuck in: everybody else takes another one. */
  stuck?: string;
}
export interface PartStep {
  moves: Mix;
  /** Over to another mark first. */
  at?: Mark;
  /** Seconds, or up to so many seconds after the scene began. */
  for?: [number, number];
  until?: number;
  /** Turned to another part, or to a mark. On a seat only the head goes there. */
  look?: string | Mark;
  /** By turns: the first move in the list is the one who talks. */
  turns?: boolean;
  say?: string;
  /** Walks over to `at` like this instead of a step or two. */
  gait?: string;
}
export interface Part {
  /** Types that play it, one of them per person. */
  only: string[];
  /** Talks like this type here, whatever they study. */
  as?: string;
  /** Here all day, so in nobody's plan. */
  staff?: boolean;
  /** What the job asks for: colours of the shirt; and worn all the time. */
  wear?: Wear;
  has?: string;
  /** One person per mark. */
  marks: Mark[];
  seat?: boolean;
  /** Marks passed on the way from the walkway, the last one first. */
  via?: Mark[];
  chance?: number;
  /** Metres they are seen coming and going, for those of whom there are many. Else all the way. */
  most?: number;
  /** Seconds after the scene began. */
  late?: [number, number];
  steps: PartStep[];
  /** Goes in at the door of the site in the end, or by way of a mark. */
  goesIn?: boolean | Mark;
}
export interface Sketch {
  id: string;
  sites: string[];
  /** Either at these hours, or again and again: minutes between the end of one and the start of the next. */
  starts?: number[];
  hours?: [number, number];
  every?: [number, number];
  parts: Record<string, Part>;
  /** They all turn to a player who comes this close, metres. */
  aim?: number;
}
/** What a type does in a line, at a table and so on (`say` in zones.json), what they wear, how they walk outdoors. */
export type Habits = Record<string, { has?: string; gait?: string; moves?: Record<string, Mix> }>;
export interface CharacterFile {
  version: number;
  clubs?: ClubFile;
  sites: Record<string, Site>;
  scenes: Sketch[];
  /** Always there: a thing at a mark, `up` over the ground. */
  props: { thing: string; site: string; mark: Mark; up: number }[];
  habits: Habits;
}

const DEG = Math.PI / 180;
const DOWN = 1.9, UP = 1.7;
/** Where one stands before a bench, and the middle of its seat. */
const FRONT = 0.62;
const K = Object.fromEntries(['every', 'site', 'who', 'late', 'part', 'long', 'from', 'goal', 'lean', 'go'].map((k) => [k, word(`cast ${k}`)])) as Record<string, number>;

/** A mark in the world: x, z, bearing. */
export function markAt(s: Site, [right, out, turn = 0]: Mark): [number, number, number] {
  const [sin, cos] = [Math.sin(s.bearing * DEG), Math.cos(s.bearing * DEG)];
  return [s.x + sin * out + cos * right, s.z - cos * out + sin * right, (s.bearing + turn + 360) % 360];
}
const yawOf = (bearing: number) => 90 - bearing;
/** Several of one kind on their feet: they come one after the other. */
const p1 = (p: Part) => !p.seat && p.marks.length > 1;

/** Where people stand for a while, x and z: nobody else may walk there (keepClear in trails.ts). */
export function spotsOf(f: CharacterFile): [number, number][] {
  return f.scenes.flatMap((s) => s.sites.flatMap((id) => Object.values(s.parts).flatMap((p) => p.marks.map((m) => markAt(f.sites[id]!, p.seat ? [m[0], FRONT] : m).slice(0, 2) as [number, number]))));
}

/** What is wrong with the file, in words. */
export function checkCharacters(f: CharacterFile, moves: Record<string, { seat?: boolean }>, things: readonly string[], types: readonly string[]): string[] {
  const bad: string[] = [];
  const known = (at: string, m: Mix) => {
    for (const k of Object.keys(m)) if (!moves[k]) bad.push(`${at}: no move "${k}"`);
  };
  const type = (at: string, t: string) => {
    if (t !== 'student' && !types.includes(t)) bad.push(`${at}: no type "${t}"`);
  };
  const ids = new Set<string>();
  for (const s of f.scenes) {
    if (ids.has(s.id)) bad.push(`${s.id}: used twice`);
    ids.add(s.id);
    if (!s.sites.length) bad.push(`${s.id}: nowhere`);
    for (const o of s.sites) if (!f.sites[o]) bad.push(`${s.id}: no site "${o}"`);
    if (!s.starts && !(s.hours && s.every)) bad.push(`${s.id}: needs starts, or hours and every`);
    for (const [name, p] of Object.entries(s.parts)) {
      const at = `${s.id}.${name}`;
      if (!p.marks.length || !p.steps.length) bad.push(`${at}: needs marks and steps`);
      for (const t of p.only) type(at, t);
      if (p.as) type(at, p.as);
      if (p.has && !things.includes(p.has)) bad.push(`${at}: no thing "${p.has}"`);
      for (const q of p.steps) {
        known(at, q.moves);
        if (q.gait) known(at, { [q.gait]: 1 });
        for (const m of Object.keys(q.moves)) if (moves[m] && !!moves[m]!.seat !== !!p.seat) bad.push(`${at}: "${m}" does not go with ${p.seat ? 'a seat' : 'standing'}`);
        if (!q.for && q.until === undefined) bad.push(`${at}: a step needs for or until`);
        if (typeof q.look === 'string' && !s.parts[q.look]) bad.push(`${at}: no part "${q.look}"`);
      }
    }
  }
  for (const p of f.props) {
    if (!f.sites[p.site]) bad.push(`${p.thing}: no site "${p.site}"`);
    if (!things.includes(p.thing)) bad.push(`no thing "${p.thing}"`);
  }
  for (const [t, h] of Object.entries(f.habits)) {
    type('habits', t);
    if (h.has && !things.includes(h.has)) bad.push(`${t}: no thing "${h.has}"`);
    if (h.gait) known(t, { [h.gait]: 1 });
    for (const m of Object.values(h.moves ?? {})) known(t, m);
  }
  return bad;
}

/** Floors and free places outdoors. */
export interface Ground {
  floorAt(x: number, z: number, y: number): number;
  free(x: number, z: number): boolean;
}

export class Cast implements Play {
  readonly visits: Visit[] = [];
  readonly left: Play['left'] = [];
  readonly stage: Stage;
  /** Sites where something stands on a mark: left out. */
  readonly blocked: string[] = [];
  /** When whom is taken. */
  private readonly booked = new Map<number, [number, number][]>();
  private readonly byType = new Map<string, number[]>();

  constructor(
    private readonly file: CharacterFile,
    private readonly days: Days,
    private readonly outdoors: Outdoors | null,
    ground: Ground | null,
    /** Buildings with zones: who is there cannot be here. */
    private readonly rooms: ReadonlySet<string>,
  ) {
    const level = (u: number, v: number) => ground?.floorAt(u, -v, Number.NaN) ?? 0;
    this.stage = {
      frame: new Frame(0, 0, 0), center: null, indoors: false, lobby: 0, zoneAt: () => 0, level,
      floorAt: (x, z, y) => ground?.floorAt(x, z, y) ?? y,
      way: (a) => a.path ?? [a.u0, -a.v0, a.u, -a.v],
    };
    for (let who = 0; who < days.people; who++) {
      const t = days.typeOf(who), list = this.byType.get(t);
      if (list) list.push(who);
      else this.byType.set(t, [who]);
    }
    if (ground) this.look(ground);
    for (const p of file.props) {
      const s = file.sites[p.site]!;
      const [x, z, b] = markAt(s, p.mark);
      this.left.push({ u: x, v: -z, yaw: yawOf(b), lift: p.up, thing: p.thing, from: 0, to: 86400 });
    }
  }

  private look(ground: Ground): void {
    for (const s of this.file.scenes)
      for (const id of s.sites) {
        const o = this.file.sites[id]!;
        const marks = Object.values(s.parts).flatMap((p) => [...(p.seat ? p.marks.map((m): Mark => [m[0], FRONT]) : p.marks), ...(p.via ?? [])]);
        if (marks.some((m) => !ground.free(...(markAt(o, m).slice(0, 2) as [number, number])))) this.blocked.push(`${s.id}@${id}`);
      }
  }

  async play(rest: () => Promise<void> = async () => {}): Promise<void> {
    const { seed } = this.days.file;
    const day = this.days.day;
    for (const s of this.file.scenes) {
      const sites = s.sites.filter((o) => !this.blocked.includes(`${s.id}@${o}`));
      if (!sites.length) continue;
      const key = word(s.id) + day * 7919;
      // Never twice in a row at one place, and somewhere else tomorrow.
      const first = Math.floor(chance(seed, key, K.site!) * sites.length);
      if (s.starts) for (const [n, h] of s.starts.entries()) this.run(s, sites[(first + n) % sites.length]!, h * 3600, key + n * 31);
      else
        for (let t = s.hours![0] * 3600 + 60 * between(s.every!, chance(seed, key, K.every!)), n = 0; t < s.hours![1] * 3600; n++) {
          const end = this.run(s, sites[(first + n) % sites.length]!, t, key + n * 31);
          t = end + 60 * between(s.every!, chance(seed, key, K.every! + n + 1));
          if (n % 8 === 0) await rest();
        }
      await rest();
    }
    this.visits.sort((a, b) => a.acts[0]!.t0 - b.acts[0]!.t0 || a.id - b.id);
  }

  /** Somebody of these types with nothing else to do between two times. */
  private find(types: readonly string[], from: number, to: number, key: number): number | null {
    const { days } = this;
    const list = types.flatMap((t) => this.byType.get(t) ?? []);
    let best: number | null = null, most = -1;
    // Many are free: a look at some of them will do.
    const tries = Math.min(list.length, 60);
    const first = Math.floor(chance(days.file.seed, key, K.who!) * list.length);
    for (let i = 0; i < tries; i++) {
      const who = list[(first + i * 37) % list.length]!;
      if (this.booked.get(who)?.some(([a, b]) => a < to && b > from)) continue;
      const blocks = days.plan(who).filter((b) => b.from < to && b.to > from);
      if (blocks.some((b) => b.place >= 0 && this.rooms.has(days.places[b.place]!.building))) continue;
      const idle = blocks.some((b) => b.what === 'out' || b.what === 'errand') ? 2 : blocks.some((b) => b.what === 'class') ? 0 : 1;
      if (idle > most) [best, most] = [who, idle];
      if (most === 2) break;
    }
    return best;
  }

  /** The ones with good aim: they turn to whoever comes by. */
  notice(_t: number, players: readonly { x: number; z: number }[]): { zone: string; x: number; z: number } | null {
    for (const s of this.file.scenes) {
      if (!s.aim) continue;
      const o = this.file.sites[s.sites[0]!]!;
      for (const p of players) if (Math.hypot(p.x - o.x, p.z - o.z) < s.aim) return { zone: s.id, x: p.x, z: p.z };
    }
    return null;
  }

  /** Plays a scene once. Returns when it is over. */
  private run(s: Sketch, where: string, start: number, key: number): number {
    const { days } = this;
    const { seed } = days.file;
    const site = this.file.sites[where]!;
    const long = (st: PartStep, i: number, name: string) => between(st.for!, chance(seed, key, K.long! + i + word(name)));
    const parts = Object.entries(s.parts).filter(([name, p]) => p.chance === undefined || chance(seed, key, K.part! + word(name)) < p.chance);
    const list = parts.flatMap(([name, p]) => p.marks.map((mark, n) => ({ name, p, mark, n })));
    // Everybody or nobody.
    const cast: number[] = [];
    for (const [i, q] of list.entries()) {
      if (q.p.staff) {
        cast.push(days.people + 30000 + ((word(s.id) + i) % 4000));
        continue;
      }
      const who = this.find(q.p.only, start - 700, start + 1500, key * 17 + i);
      if (who === null) {
        for (const w of cast) this.booked.get(w)?.pop();
        return start;
      }
      cast.push(who);
      const mine = this.booked.get(who) ?? [];
      mine.push([start - 700, start + 1500]);
      this.booked.set(who, mine);
    }
    let over = start;
    const party = 1e6 + this.visits.length;
    // Whoever stands closest to the site comes first and goes in first: nobody walks through those who are there already.
    const order = list.map((_, i) => i).sort((a, b) => Math.hypot(list[a]!.mark[0], list[a]!.mark[1]) - Math.hypot(list[b]!.mark[0], list[b]!.mark[1]) || a - b);
    const comes = list.map(({ name, p, n }) => between(p.late ?? [0, 0], chance(seed, key + n * 7, K.late! + word(name))));
    for (const name of new Set(list.map((q) => q.name))) {
      const mine = order.filter((i) => list[i]!.name === name);
      const sorted = mine.map((i) => comes[i]!).sort((a, b) => a - b);
      mine.forEach((i, k) => (comes[i] = k ? Math.max(sorted[k]!, comes[mine[k - 1]!]! + (p1(list[i]!.p) ? 2.2 : 0)) : sorted[k]!));
    }
    let door = 0;
    for (const i of order) {
      const { name, p, mark, n } = list[i]!;
      const who = cast[i]!;
      const type = p.as ?? days.typeOf(who), habit = this.file.habits[type];
      // The slow ones keep to the edge, the fast ones pass on the inside: nobody walks through somebody they overtake.
      const pace = days.paceOf(who), lean = 0.95 - (1.9 * (pace - 1.12)) / 0.42 + (chance(seed, who, K.lean!) - 0.5) * 0.1;
      const [mx, mz, bearing] = markAt(site, mark);
      const [x, z] = p.seat ? markAt(site, [mark[0], FRONT]) : [mx, mz];
      const at: UV = [x, -z], seat: UV = [mx, -mz];
      const acts: Act[] = [];
      const has = p.has ?? habit?.has ?? null;
      const add = (a: Omit<Act, 'lift' | 'thing'>) => void acts.push({ lift: 0, thing: null, ...(has ? { has } : {}), ...a });
      // To the mark, by way of others where the straight way would go through something.
      const via = (p.via ?? []).flatMap((m) => markAt(site, m).slice(0, 2));
      const lead = via.length ? [...via, x, z] : [x, z];
      const spot: [number, number] = [lead[0]!, lead[1]!];
      let inside = 0;
      for (let k = 2; k < lead.length; k += 2) inside += Math.hypot(lead[k]! - lead[k - 2]!, lead[k + 1]! - lead[k - 1]!);
      const place = (at: number, what: string): Outside => {
        const b = days.at(who, at).block.place;
        return { place: b >= 0 ? b : Math.floor(chance(seed, who, K[what]!) * days.places.length), door: '', spot, ...(p.most ? { most: p.most } : {}) };
      };
      const meters = (o: Outside) => Math.min(o.most ?? Infinity, this.outdoors?.meters(o) ?? 0);
      const from = place(start, 'from');
      const come = start + comes[i]!;
      const walk = (meters(from) + inside) / pace + EASE;
      const gait = habit?.gait ? { gait: habit.gait } : {};
      add({ t0: come - walk, t1: come, how: 'walk', u: at[0], v: at[1], yaw: yawOf(bearing), u0: at[0], v0: at[1], from, path: lead, ...gait });
      let t = come;
      if (p.seat) {
        add({ t0: t, t1: t + DOWN, how: 'down', u: seat[0], v: seat[1], yaw: yawOf(bearing), u0: at[0], v0: at[1], seat: 'bench' });
        t += DOWN;
      }
      let here = p.seat ? seat : at;
      p.steps.forEach((q, k) => {
        const end = q.until !== undefined ? start + q.until : t + long(q, k, q.turns ? '' : name);
        if (end <= t) return;
        const old = here;
        if (q.at) {
          const [nx, nz] = markAt(site, q.at);
          here = [nx, -nz];
        }
        let yaw = yawOf(bearing), look: UV | undefined;
        if (q.look) {
          const other = typeof q.look === 'string' ? s.parts[q.look]!.marks[0]! : q.look;
          const [lx, lz] = markAt(site, other);
          look = [lx, -lz];
          if (!p.seat) yaw = Math.atan2(look[1] - here[1], look[0] - here[0]) / DEG;
        }
        if (q.at) {
          const until = t + Math.hypot(here[0] - old[0], here[1] - old[1]) / (q.gait ? pace : 0.7) + EASE;
          add({ t0: t, t1: until, how: q.gait ? 'walk' : 'step', u: here[0], v: here[1], yaw, u0: old[0], v0: old[1], ...(q.gait ? { gait: q.gait, path: [old[0], -old[1], here[0], -here[1]], ...(q.say ? { say: q.say } : {}) } : {}) });
          t = until;
        }
        add({ t0: t, t1: Math.max(end, t + 1), how: 'stay', u: here[0], v: here[1], yaw, u0: here[0], v0: here[1], moves: q.moves, ...(p.seat ? { seat: 'bench' } : {}), ...(look ? { look } : {}), ...(q.turns ? { turns: true } : {}), ...(q.say ? { say: q.say } : {}) });
        t = Math.max(end, t + 1);
      });
      // Not all of them turn on their heel at once.
      let slow = 2.4 * chance(seed, key + n * 7, K.go! + word(name));
      if (p.goesIn) {
        slow = Math.max(slow, door - t);
        door = t + slow + 1.5;
      }
      acts[acts.length - 1]!.t1 += slow;
      t += slow;
      if (p.seat) {
        add({ t0: t, t1: t + UP, how: 'up', u: at[0], v: at[1], yaw: yawOf(bearing), u0: seat[0], v0: seat[1], seat: 'bench' });
        t += UP;
      }
      over = Math.max(over, t);
      const back: number[] = [];
      for (let k = lead.length - 2; k >= 0; k -= 2) back.push(lead[k]!, lead[k + 1]!);
      if (p.goesIn) {
        const [dx, dz] = p.goesIn === true ? [site.x, site.z] : markAt(site, p.goesIn);
        const far = Math.hypot(dx - here[0], dz + here[1]);
        add({ t0: t, t1: t + far / pace + EASE, how: 'walk', u: dx, v: -dz, yaw: yawOf(site.bearing + 180), u0: here[0], v0: here[1], path: [here[0], -here[1], dx, dz], to: { place: -1, door: '' } });
      } else {
        const to = place(t + 900, 'goal');
        // On from wherever they are now.
        if (!p.seat && Math.hypot(here[0] - at[0], here[1] - at[1]) > 0.05) {
          to.spot = [here[0], -here[1]];
          add({ t0: t, t1: t + meters(to) / pace + EASE, how: 'walk', u: here[0], v: here[1], yaw: yawOf(bearing), u0: here[0], v0: here[1], path: [here[0], -here[1]], to, ...gait });
        } else add({ t0: t, t1: t + (meters(to) + inside) / pace + EASE, how: 'walk', u: spot[0], v: -spot[1], yaw: yawOf(bearing), u0: at[0], v0: at[1], path: back, to, ...gait });
      }
      const all = acts[acts.length - 1]!.t1;
      const mine = this.booked.get(who);
      if (mine) mine[mine.length - 1] = [acts[0]!.t0, all];
      this.visits.push({
        id: 1e6 + this.visits.length, who, zone: s.id, role: name, type, party, nth: i, of: Math.max(2, list.filter((o) => o.p.steps.some((k) => k.turns)).length), pace, lean, wear: p.wear ?? null, acts, end: 'done', dress: 0,
        among: [{ key: `scene:${s.id}:${key}`, from: come, to: t }],
      });
    }
    return over;
  }
}
