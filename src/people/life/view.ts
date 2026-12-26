/**
 * Draws the people of a Life: they take places in the crowd's own batch, so they cost no draw of their own, only their
 * trays, cups and the shade under their feet do. Detail goes by rank among those in the picture, so a full room costs
 * hardly more than a half full one. Reads the state, never changes it.
 */
import { Color, Frustum, Matrix4, type PerspectiveCamera, Quaternion, Sphere, Vector3 } from 'three';
import type { WorldQuery } from '../../../shared/types';
import { blinkAt } from '../blink';
import { pick } from '../clothes';
import type { CrowdView } from '../crowd/view';
import type { Track } from '../crowd/bake';
import type { PersonModel } from '../assets';
import type { Motions } from '../motion';
import { type RoomLightSource, follow } from '../room-light';

import type { Actor, Life } from './life';
import { type Move, type MoveFile, lengthOf, strike } from './moves';
import { Things } from './things';

export interface RoomShown {
  /** Triangles for everybody in the picture and what they carry. The nearest get what is left when all have the coarsest body. */
  triangles: number;
  /** Metres up to which anybody gets level 1, and level 2. */
  far: [number, number];
  /** Metres up to which people indoors and their things are drawn. */
  people: number;
  things: number;
}

export const rowsOf = (motions: Motions, file: MoveFile, looks: readonly { walk: string }[]): number => looks.reduce((n, l) => n + Object.values(file.moves).reduce((k, m) => k + lengthOf(motions, own(m, l)).frames, 0), 0);
/** Everybody walks their own way, with or without a tray. */
const own = (m: Move, look: { walk: string }): Move => (m.walk ? { ...m, clip: look.walk } : m);

export class LifeView {
  readonly things: Things;
  readonly drawn = { people: 0, inView: 0, triangles: 0, calls: 0 };
  private readonly names: string[];
  private readonly tracks: Track[][] = [];
  private readonly grips: Float32Array[] = [];
  private readonly turn: Int32Array;
  private readonly level: Int8Array;
  private readonly cast: Int8Array;
  private readonly yaw: Float32Array;
  private readonly zone: Float32Array;
  private readonly skin: Float32Array;
  private frame = 0;
  private time = 0;
  /** Who is near enough, nearest first; looked up a few times a second. */
  private readonly list: Actor[] = [];
  private readonly far: Float32Array;
  private readonly seen: Uint8Array;
  private readonly base: number;
  private readonly eye = new Vector3(1e9, 0, 0);

  constructor(
    private readonly life: Life,
    private readonly crowd: CrowdView,
    private readonly file: MoveFile,
    private readonly shown: RoomShown,
    people: number,
    /** Floors outdoors. */
    readonly query: WorldQuery,
  ) {
    this.base = people;
    this.names = Object.keys(file.moves);
    const n = life.most;
    this.turn = new Int32Array(n).fill(-1);
    this.level = new Int8Array(n).fill(-1);
    this.cast = new Int8Array(n).fill(-1);
    this.yaw = new Float32Array(n);
    this.zone = new Float32Array(n);
    this.skin = new Float32Array(n);
    this.far = new Float32Array(n);
    this.seen = new Uint8Array(n);
    this.things = new Things(crowd.rooms, n);
  }

  /** Work out every move for every body, a little at a time. */
  async learn(motions: Motions, models: PersonModel[], breathe: () => Promise<void>): Promise<void> {
    for (const [i, m] of models.entries()) {
      const mine: Track[] = [];
      for (const name of this.names) {
        const move = own(this.file.moves[name]!, this.crowd.looks[i]!);
        const { frames, seconds } = lengthOf(motions, move);
        mine.push(this.crowd.book.keep(m.rig, frames, seconds, move.walk ? motions.clip(move.clip).stride[2] : 0, (t, pose) => strike(motions, m.rig, move, t, pose), this.grips));
        await breathe();
      }
      this.tracks.push(mine);
    }
  }

  private track(look: number, move: string): Track {
    return this.tracks[look]![Math.max(0, this.names.indexOf(move))]!;
  }

  private hide(slot: number): void {
    if (this.level[slot]! < 0) return;
    this.level[slot] = this.cast[slot] = -1;
    this.crowd.batch.setVisibleAt(this.base + slot, false);
    this.crowd.casters?.setVisibleAt(this.base + slot, false);
  }

  /** `rooms`: the light of the rooms, or null while they cannot be seen. */
  update(dt: number, alpha: number, camera: PerspectiveCamera, players: readonly { x: number; y: number; z: number }[], rooms: RoomLightSource | null): void {
    const { life, crowd, shown, list, drawn, things } = this;
    const { data, batch, casters } = crowd;
    this.time += dt;
    this.frame++;
    if (rooms) follow(crowd.rooms, rooms);
    P.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    F.setFromProjectionMatrix(P);
    const eye = camera.position;
    if (this.frame % 6 === 1 || Math.abs(eye.x - this.eye.x) + Math.abs(eye.z - this.eye.z) > 1) {
      this.eye.copy(eye);
      list.length = 0;
      for (const a of life.actors) {
        const d = (this.far[a.slot] = Math.sqrt((a.x - eye.x) ** 2 + (a.z - eye.z) ** 2));
        if (a.here && d < shown.people + 1) list.push(a);
        else this.hide(a.slot);
      }
      list.sort((p, q) => this.far[p.slot]! - this.far[q.slot]!);
    }
    const trianglesOf = (look: number, level: number) => crowd.bodies[look]!.model.lods[level]!.index!.count / 3;
    let spare = shown.triangles - things.drawn.triangles;
    S.radius = 1.1;
    for (const a of list) {
      const s = a.slot, d = (this.far[s] = Math.sqrt((a.x - eye.x) ** 2 + (a.z - eye.z) ** 2));
      S.center.set(a.x, a.y + 0.9, a.z);
      const there = a.here && life.actors[s] === a && (!a.inside || rooms !== null) && d < shown.people && a.seen > 0;
      this.seen[s] = !there ? 2 : F.intersectsSphere(S) ? 1 : 0;
      if (this.seen[s] === 1) spare -= this.turn[s] === a.turn ? trianglesOf(crowd.look[this.base + s]!, 3) : 600;
    }
    drawn.people = list.length;
    drawn.inView = drawn.triangles = 0;
    things.begin();
    const ease = (t: number) => 1 - Math.exp(-dt / t);
    for (const a of list) {
      const s = a.slot, i = this.base + s, at = i * 16, d = this.far[s]!, seen = this.seen[s] === 1;
      if (this.seen[s] === 2) {
        this.hide(s);
        continue;
      }
      const x = a.px + (a.x - a.px) * alpha, y = a.py + (a.y - a.py) * alpha, z = a.pz + (a.z - a.pz) * alpha;
      if (this.turn[s] !== a.turn) {
        // The place had somebody else's body.
        this.hide(s);
        this.turn[s] = a.turn;
        crowd.dress(i, a.visit.dress, a.visit.wear);
        this.skin[s] = data[at + 7]!;
        this.yaw[s] = 0;
        this.zone[s] = -1;
      }
      const look = crowd.look[i]!;
      if (this.zone[s]! < 0 || (a.rest === 0 && (this.frame + s) % 24 === 0)) this.zone[s] = a.inside ? this.zoneAt(x, y, z) : 0;

      // Out of the picture nothing has to move, but it must be right again at once when it comes back.
      // A little slack, so that nobody changes to and fro.
      const now = this.level[s]!;
      const [d0, d1] = shown.far;
      let level = 3;
      if (seen)
        for (const k of [1, 2]) {
          const more = trianglesOf(look, k) - trianglesOf(look, 3), held = now >= 0 && now <= k;
          if (d > (k === 1 ? d0 : d1) * (held ? 1.15 : 1) || more > spare + (held ? 5000 : 0)) continue;
          spare -= more;
          level = k;
          break;
        }
      if (level !== now) {
        batch.setGeometryIdAt(i, crowd.bodies[look]!.levels[level]!);
        if (now < 0) batch.setVisibleAt(i, true);
        this.level[s] = level;
      }
      const size = 0.975 + 0.05 * pick(a.who, 9);
      const h = Math.PI - a.heading;
      const [sn, c] = [Math.sin(h) * size, Math.cos(h) * size];
      M.set(c, 0, sn, x, 0, size, 0, y, -sn, 0, c, z, 0, 0, 0, 1);
      batch.setMatrixAt(i, M);
      data[at + 15] = this.zone[s]!;
      // Hardly anybody sits with a backpack on.
      const off = a.put > 0.5 && crowd.bodies[look]!.model.pack && pick(a.who, 11) < 0.93;
      data[at + 7] = this.skin[s]! + (off ? 4 : 0);
      data[at + 6] = Math.min(a.seen, Math.max(0, Math.min(1, (shown.people - d) / 4)));

      const step = level < 3 ? 1 : a.rest > 0 ? 3 : 2;
      if (!seen && this.frame % 16) continue;
      if (seen && (this.frame + s) % step === 0) this.pose(a, look, at);
      if (level < 3) {
        let turn = 0;
        const who = a.sees >= 0 ? players[a.sees] : undefined;
        if (who) turn = -wrap(Math.atan2(who.x - x, -(who.z - z)) - a.heading);
        this.yaw[s] = this.yaw[s]! + (Math.max(-1, Math.min(1, turn)) - this.yaw[s]!) * ease(0.25);
        data[at + 4] = Math.abs(this.yaw[s]!) < 1e-3 ? 0 : this.yaw[s]!;
        data[at + 14] = a.move === 'sleep' ? 1 : d < 9 ? blinkAt(this.time, i) : 0;
      } else data[at + 4] = data[at + 14] = 0;
      if (casters) {
        const cast = !a.inside && d < 26 ? 1 : -1;
        if (cast >= 0) casters.setMatrixAt(i, M);
        if (cast !== this.cast[s]) {
          if (cast >= 0) casters.setGeometryIdAt(i, crowd.bodies[look]!.shadows[1]!);
          casters.setVisibleAt(i, cast >= 0);
          this.cast[s] = cast;
        }
      }
      if (!seen) continue;
      drawn.inView++;
      drawn.triangles += crowd.bodies[look]!.model.lods[level]!.index!.count / 3;
      if (a.inside && d < shown.things + 6) {
        // On a seat most of the shade is under the chair already.
        T.makeTranslation(x, y - this.lift(a) + 0.012, z);
        things.shade(T);
      }
      if (d >= shown.things) continue;
      this.carry(a, look, at);
      if (off) this.setDown(a, data[at + 12]!);
    }
    if (rooms) this.leftovers(eye);
    things.end();
    drawn.triangles += things.drawn.triangles;
    drawn.calls = things.drawn.calls;
  }

  /** The backpack of somebody on a seat: over the back of the chair, beside it, or under it. M is the person. */
  private setDown(a: Actor, color: number): void {
    const act = a.visit.acts[a.act]!;
    const t = pick(a.who, 12), side = pick(a.who, 13) < 0.5 ? -1 : 1, floor = -this.lift(a);
    const chair = act.lift < 0.05 && act.seat !== 'booth';
    if (act.seat === 'booth') T.makeRotationY(side * 0.3).setPosition(side * 0.37, 0.45, -0.04);
    else if (chair && t < 0.45) T.makeRotationY(Math.PI).setPosition(0, 0.34, -0.36);
    else if (chair && t < 0.65) T.makeRotationX(Math.PI / 2).setPosition(0, floor + 0.09, -0.22);
    else T.makeRotationZ(side * 0.12).multiply(W.makeRotationY((side * Math.PI) / 2)).setPosition(side * 0.35, floor, -0.02 + 0.12 * t);
    this.things.add('pack', W.multiplyMatrices(M, T), this.zone[a.slot]!, a.who, C.setHex(color).multiplyScalar(0.34));
  }

  private lift(a: Actor): number {
    return a.lift * a.put;
  }

  private zoneAt(x: number, y: number, z: number): number {
    const { space } = this.life.scene;
    const room = space.roomAt(x, y + 0.9, z);
    // In a doorway: the room they come from or go to will do.
    return room ? space.data.zones.findIndex((o) => o.id === room.zone) + 1 : this.zoneOf;
  }
  private get zoneOf(): number {
    const { space, file, placeId } = this.life.scene;
    const room = space.data.rooms.find((r) => r.id === file.places[placeId]!.rooms[0]);
    return space.data.zones.findIndex((o) => o.id === room?.zone) + 1;
  }

  private round(a: Actor, t: Track): number {
    return t.stride > 0 ? a.walked / t.stride : (this.life.now + a.phase) / t.seconds;
  }

  private pose(a: Actor, look: number, at: number): void {
    const { data } = this.crowd;
    const t = this.track(look, a.move);
    const f = this.round(a, t);
    const k = (f - Math.floor(f)) * t.frames;
    const row = Math.min(t.frames - 1, Math.floor(k));
    if (a.mix > 0.985 || a.was === a.move) {
      data[at] = t.row + row;
      data[at + 1] = t.row + ((row + 1) % t.frames);
      data[at + 2] = k - row;
      return;
    }
    const w = this.track(look, a.was);
    const g = this.round(a, w);
    data[at] = w.row + Math.min(w.frames - 1, Math.floor((g - Math.floor(g)) * w.frames));
    data[at + 1] = t.row + row;
    data[at + 2] = a.mix;
  }

  /** What they hold, and what lies in front of them. M is the person. */
  private carry(a: Actor, look: number, at: number): void {
    const { things, file } = this;
    const zone = this.zone[a.slot]!;
    const holds = file.moves[a.move]!.holds;
    const thing = a.thing ? file.things[a.thing] : undefined;
    const inHand = thing?.carry === 'hand' && a.put < 0.5;
    if (holds || inHand) this.hand(at);
    if (holds && a.mix > 0.5) {
      // Fingers end where the thing is: along the hand, on the side of the palm.
      const [x, y, z] = holds === 'phone' ? [0.1, 0.03, 0] : [0.09, 0.03, 0.02];
      T.compose(V.set(x, y, z), Q.identity(), ONE);
      things.add(holds, W.multiplyMatrices(H, T), zone, a.who);
    }
    if (!thing) return;
    const [tx, ty, tz] = thing.table;
    if (inHand) {
      const down = a.thing === 'bag' ? -0.29 : a.thing === 'laptop' ? -0.1 : -0.075;
      V.set(0.085, 0.035, 0.0).applyMatrix4(H);
      T.copy(M).setPosition(V.x, V.y + down, V.z);
      things.add(a.thing === 'laptop' ? 'laptop_shut' : a.thing!, T, zone, a.who);
      return;
    }
    const [cx, cy, cz] = thing.carry === 'hand' ? [tx, ty, tz] : thing.carry;
    // Shorter people carry it lower.
    const high = (thing.carry === 'hand' ? 1 : (this.crowd.bodies[look]!.model.rig.leg / 0.9)) * cy;
    const p = a.put;
    T.makeTranslation(cx + (tx - cx) * p, high + (ty - high) * p, cz + (tz - cz) * p);
    things.add(a.thing!, W.multiplyMatrices(M, T), zone, a.who);
  }

  /** Where the right hand is in the pose that is drawn, as a matrix in the world. */
  private hand(at: number): void {
    const { data } = this.crowd;
    const a = this.grips[data[at]!], b = this.grips[data[at + 1]!], t = data[at + 2]!;
    if (!a || !b) return void H.copy(M);
    let dot = 0;
    for (let k = 3; k < 7; k++) dot += a[k]! * b[k]!;
    const s = dot < 0 ? -t : t;
    Q.set(a[3]! * (1 - t) + b[3]! * s, a[4]! * (1 - t) + b[4]! * s, a[5]! * (1 - t) + b[5]! * s, a[6]! * (1 - t) + b[6]! * s).normalize();
    T.compose(V.set(a[0]! + (b[0]! - a[0]!) * t, a[1]! + (b[1]! - a[1]!) * t, a[2]! + (b[2]! - a[2]!) * t), Q, ONE);
    H.multiplyMatrices(M, T);
  }

  /** Trays nobody has cleared away yet. */
  private leftovers(eye: Vector3): void {
    const { scene, now } = this.life;
    const { frame } = scene.space;
    for (const l of scene.left) {
      if (l.from > now) break;
      if (l.to < now) continue;
      const [x, z] = frame.point(l.u, l.v);
      if (Math.hypot(x - eye.x, z - eye.z) > this.shown.things) continue;
      const h = Math.PI - (frame.bearing(l.yaw) * Math.PI) / 180;
      const [tx, ty, tz] = this.file.things[l.thing]!.table;
      const y = scene.map.floor[scene.map.cell(l.u, l.v)] ?? 0;
      M.makeRotationY(h).setPosition(x, y + l.lift, z);
      T.makeTranslation(tx, ty, tz);
      this.things.add(l.thing, W.multiplyMatrices(M, T), this.zoneOf, l.from | 0);
    }
  }

  dispose(): void {
    this.things.dispose();
  }
}

const M = new Matrix4(), T = new Matrix4(), W = new Matrix4(), H = new Matrix4(), P = new Matrix4();
const F = new Frustum(), S = new Sphere(), V = new Vector3();

const C = new Color();
const Q = new Quaternion(), ONE = new Vector3(1, 1, 1);

const wrap = (a: number) => a - Math.PI * 2 * Math.round(a / (Math.PI * 2));
