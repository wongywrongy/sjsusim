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
import type { BodyModel } from '../assets';
import type { Motions } from '../motion';
import { type RoomLightSource, follow } from '../room-light';

import type { Actor, Life } from './life';
import type { Left } from './scene';
import { type Move, type MoveFile, lengthOf, strike } from './moves';
import { lean, tipAt } from './over';
import { Things } from './things';

export interface RoomShown {
  /** Triangles for everybody in the picture and what they carry. The nearest get what is left when all have the coarsest body. */
  triangles: number;
  /** Metres up to which anybody gets level 1, and level 2. */
  far: [number, number];
  /** Metres up to which nobody has the coarsest body, whatever is left. */
  near: number;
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
  /** Floor under what was left somewhere, and the light there. */
  private readonly under = new WeakMap<object, { y: number; zone: number }>();
  private time = 0;
  /** Who is near enough, nearest first; looked up a few times a second. */
  private readonly list: Actor[] = [];
  /** Which body somebody has, by the actor's slot, or -1; those nobody has. far and seen go by the slot too, the rest by the body. */
  private readonly place: Int32Array;
  private readonly spare: number[] = [];
  private readonly far: Float32Array;
  private readonly seen: Uint8Array;
  private readonly base: number;
  /** Whose room light is on: one building, maybe several plays in it. The numbers of its rooms' lights that can be seen. */
  private lit: Life | null = null;
  /** Things nobody here holds: for whoever has some (fun.ts). */
  extra: ((things: Things) => void) | null = null;
  private open: ReadonlySet<number> | null = null;
  /** By the actor's slot: which of `lives`. */
  private readonly home: Uint8Array;
  private readonly eye = new Vector3(1e9, 0, 0);

  constructor(
    /** All of them share the places, one after the other. More may come later. */
    private readonly lives: readonly Life[],
    private readonly crowd: CrowdView,
    private readonly file: MoveFile,
    private readonly shown: RoomShown,
    people: number,
    /** Bodies in the batch for them. More may be about: the farthest are not drawn. */
    private readonly places: number,
    /** Floors outdoors. */
    readonly query: WorldQuery,
    /** Slots there are, for everybody who may still come. */
    slots = 0,
  ) {
    this.base = people;
    this.names = Object.keys(file.moves);
    const all = lives.reduce((k, l) => Math.max(k, l.first + l.most), slots), n = places;
    this.home = new Uint8Array(all);
    this.place = new Int32Array(all).fill(-1);
    for (let i = n - 1; i >= 0; i--) this.spare.push(i);
    this.turn = new Int32Array(n).fill(-1);
    this.level = new Int8Array(n).fill(-1);
    this.cast = new Int8Array(n).fill(-1);
    this.yaw = new Float32Array(n);
    this.zone = new Float32Array(n);
    this.skin = new Float32Array(n);
    this.far = new Float32Array(all);
    this.seen = new Uint8Array(all);
    this.things = new Things(crowd.rooms, n);
  }

  /** Work out every move for every body, a little at a time. */
  async learn(motions: Motions, models: BodyModel[], breathe: () => Promise<void>): Promise<void> {
    for (const [i, m] of models.entries()) {
      const mine: Track[] = [];
      for (const name of this.names) {
        const move = own(this.file.moves[name]!, this.crowd.looks[i]!);
        const { frames, seconds } = lengthOf(motions, move);
        mine.push(this.crowd.book.keep(m.rig, frames, seconds, move.walk ? motions.clip(move.clip).stride[2] : 0, (t, pose) => {
          strike(motions, m.rig, move, t, pose);
          this.crowd.bodies[i]!.acting?.finish(pose, move, t);
        }, this.grips));
        await breathe();
      }
      this.tracks.push(mine);
    }
    // Those who only walk by can do all of it too.
    this.crowd.moves = (look, name) => (this.file.moves[name] ? { track: this.track(look, name), once: !!this.file.moves[name]!.once, shut: !!this.file.moves[name]!.shut } : null);
  }

  /** The building whose rooms are in the picture. */
  get building(): string | null {
    return this.lit?.scene.stage.building ?? null;
  }

  private track(look: number, move: string): Track {
    return this.tracks[look]![Math.max(0, this.names.indexOf(move))]!;
  }

  private hide(s: number): void {
    if (this.level[s]! < 0) return;
    this.level[s] = this.cast[s] = -1;
    this.crowd.hide(this.base + s);
  }
  private release(slot: number): void {
    const s = this.place[slot]!;
    if (s < 0) return;
    this.hide(s);
    this.turn[s] = this.place[slot] = -1;
    this.spare.push(s);
  }

  /** `roomsOf`: the light of the rooms, or null while they cannot be seen. */
  update(dt: number, alpha: number, camera: PerspectiveCamera, players: readonly { x: number; y: number; z: number }[], roomsOf: (life: Life) => { light: RoomLightSource; zones: ReadonlySet<number> } | null): void {
    const { lives, crowd, shown, list, drawn, things } = this;
    const { data } = crowd;
    this.time += dt;
    this.frame++;
    // There is one light for rooms: that of the nearest building one can see into.
    this.lit = this.open = null;
    let near = Infinity;
    for (const l of lives) {
      const { center, indoors } = l.scene.stage;
      const rooms = indoors ? roomsOf(l) : null;
      const d = center ? Math.hypot(center[0] - camera.position.x, center[1] - camera.position.z) : Infinity;
      if (!rooms || d >= near) continue;
      follow(crowd.rooms, rooms.light);
      [near, this.lit, this.open] = [d, l, rooms.zones];
    }
    P.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    F.setFromProjectionMatrix(P);
    const eye = camera.position;
    if (this.frame % 6 === 1 || Math.abs(eye.x - this.eye.x) + Math.abs(eye.z - this.eye.z) > 1) {
      this.eye.copy(eye);
      list.length = 0;
      lives.forEach((l, n) => {
        if (!l.awake && !l.shown) return;
        l.shown = l.awake;
        const { indoors, building, zones } = l.scene.stage;
        // Rooms nobody can look into just now hold nobody's place.
        const lit = !indoors || (building === this.lit?.scene.stage.building && (!zones || !this.open || [...zones].some((z) => this.open!.has(z))));
        for (const a of l.actors) {
          const d = (this.far[a.slot] = Math.sqrt((a.x - eye.x) ** 2 + (a.z - eye.z) ** 2));
          this.home[a.slot] = n;
          if (l.awake && a.here && a.act >= 0 && d < shown.people + 1 && (lit || !a.inside) && !(a.inside && Math.abs(a.y - eye.y) > 9)) list.push(a);
          else this.release(a.slot);
        }
      });
      list.sort((p, q) => this.far[p.slot]! - this.far[q.slot]!);
      while (list.length > this.places) this.release(list.pop()!.slot);
      for (const a of list) if (this.place[a.slot]! < 0) this.place[a.slot] = this.spare.pop()!;
    }
    const trianglesOf = (look: number, level: number) => crowd.bodies[look]!.model.lods[level]!.index!.count / 3;
    let spare = shown.triangles - things.drawn.triangles;
    S.radius = 1.1;
    for (const a of list) {
      const k = a.slot, s = this.place[k]!, d = (this.far[k] = Math.sqrt((a.x - eye.x) ** 2 + (a.z - eye.z) ** 2));
      S.center.set(a.x, a.y + 0.9, a.z);
      const there = a.here && (!a.inside || (this.lit !== null && this.open !== null && (this.turn[s] !== a.turn || this.zone[s]! <= 0 || this.open.has(this.zone[s]!)))) && d < shown.people && a.seen > 0;
      this.seen[k] = !there ? 2 : F.intersectsSphere(S) ? 1 : 0;
      if (this.seen[k] === 1) spare -= this.turn[s] === a.turn ? trianglesOf(crowd.look[this.base + s]!, 3) : 600;
    }
    drawn.people = list.length;
    drawn.inView = drawn.triangles = 0;
    things.begin();
    const ease = (t: number) => 1 - Math.exp(-dt / t);
    for (const a of list) {
      const s = this.place[a.slot]!, i = this.base + s, at = i * 16, d = this.far[a.slot]!, seen = this.seen[a.slot] === 1;
      if (this.seen[a.slot] === 2) {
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
      if (this.zone[s]! < 0 || (a.rest === 0 && (this.frame + s) % 24 === 0)) this.zone[s] = a.inside && this.lit ? this.lit.scene.stage.zoneAt(x, y + 0.9, z) || this.lit.scene.stage.lobby : 0;

      // Out of the picture nothing has to move, but it must be right again at once when it comes back.
      // A little slack, so that nobody changes to and fro.
      const now = this.level[s]!;
      const [d0, d1] = shown.far;
      let level = 3;
      // All their triangles only where enough is left for the others round the table.
      const most = trianglesOf(look, 0) - trianglesOf(look, 3);
      if (seen && spare > most * (now === 0 ? 2.6 : 3) && crowd.finest(i, d, now === 0)) {
        spare -= most;
        level = 0;
      } else if (seen)
        for (const k of [1, 2]) {
          const more = trianglesOf(look, k) - trianglesOf(look, 3), held = now >= 0 && now <= k;
          if (d > (k === 1 ? d0 : d1) * (held ? 1.15 : 1) || (more > spare + (held ? 5000 : 0) && !(k === 2 && d < shown.near))) continue;
          spare -= more;
          level = k;
          break;
        }
      if (level !== now) {
        crowd.show(i, level);
        this.level[s] = level;
      }
      const size = 0.975 + 0.05 * pick(a.who, 9);
      const h = Math.PI - a.heading;
      const [sn, c] = [Math.sin(h) * size, Math.cos(h) * size];
      M.set(c, 0, sn, x, 0, size, 0, y, -sn, 0, c, z, 0, 0, 0, 1);
      if (a.over?.tip) lean(M.elements, tipAt(a.over.t, a.over.long), a.over.tip[0], a.over.tip[1]);
      crowd.place(i, M);
      data[at + 15] = this.zone[s]!;
      // Hardly anybody sits with a backpack on, and nobody works in one.
      const { pack } = crowd.bodies[look]!.model;
      const off = a.put > 0.02 && pack && pick(a.who, 11) < 0.93;
      data[at + 7] = this.skin[s]! + (off || (pack && a.visit.wear) ? 4 : 0);
      data[at + 6] = Math.min(a.seen, Math.max(0, Math.min(1, (shown.people - d) / 4)));

      const step = level < 3 ? 1 : a.rest > 0 ? 3 : 2;
      if (!seen && this.frame % 16) continue;
      if (seen && (this.frame + s) % step === 0) this.pose(a, look, at);
      if (level < 3) {
        let turn = 0;
        const who = a.sees >= 0 ? players[a.sees] : undefined;
        const to = a.over?.tip ? null : a.hears ?? (this.file.moves[a.move]?.away ? null : a.gaze);
        if (to) turn = -wrap(Math.atan2(to[0] - x, -(to[1] - z)) - a.heading);
        else if (who && !a.over?.tip) turn = -wrap(Math.atan2(who.x - x, -(who.z - z)) - a.heading);
        this.yaw[s] = this.yaw[s]! + (Math.max(-1, Math.min(1, turn)) - this.yaw[s]!) * ease(0.25);
        data[at + 4] = Math.abs(this.yaw[s]!) < 1e-3 ? 0 : this.yaw[s]!;
        data[at + 14] = this.file.moves[a.move]!.shut ? 1 : d < 9 ? blinkAt(this.time, i) : 0;
      } else data[at + 4] = data[at + 14] = 0;
      const cast = !a.inside && d < 26 ? 1 : -1;
      if (cast >= 0 || cast !== this.cast[s]) crowd.shade(i, cast, M);
      this.cast[s] = cast;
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
      if (off && !a.visit.wear) this.setDown(a, data[at + 12]!);
    }
    for (const l of lives) if (l.awake && (!l.scene.stage.indoors || l.scene.stage.building === this.lit?.scene.stage.building)) this.leftovers(l, eye);
    this.extra?.(things);
    things.end();
    drawn.triangles += things.drawn.triangles;
    drawn.calls = things.drawn.calls;
  }

  /** The backpack of somebody on a seat: over the back of the chair, beside it, or under it. M is the person. */
  private setDown(a: Actor, color: number): void {
    const act = a.visit.acts[a.act]!;
    const t = pick(a.who, 12), side = pick(a.who, 13) < 0.5 ? -1 : 1, floor = -this.lift(a);
    const chair = act.lift < 0.05 && act.seat !== 'booth' && act.seat !== 'bench';
    if (act.seat === 'booth') T.makeRotationY(side * 0.3).setPosition(side * 0.37, 0.45, -0.04);
    else if (chair && t < 0.45) T.makeRotationY(Math.PI).setPosition(0, 0.34, -0.36);
    else if (chair && t < 0.65) T.makeRotationX(Math.PI / 2).setPosition(0, floor + 0.09, -0.22);
    else T.makeRotationZ(side * 0.12).multiply(W.makeRotationY((side * Math.PI) / 2)).setPosition(side * 0.35, floor, -0.02 + 0.12 * t);
    if (a.put < 0.995) {
      // On its way from the back to there: round the side, and turning as it goes.
      const k = a.put, high = this.crowd.bodies[this.crowd.look[this.base + this.place[a.slot]!]!]!.model.rig.leg / 0.9;
      T.decompose(V, Q, X);
      V.lerpVectors(X.set(0, 1.04 * high + floor * 0.5, -0.25), V, k);
      V.x += side * 0.3 * Math.sin(Math.PI * k);
      Q.slerp(R.identity(), 1 - k);
      T.compose(V, Q, ONE);
    }
    this.things.add('pack', W.multiplyMatrices(M, T), this.zone[this.place[a.slot]!]!, a.who, C.setHex(color).multiplyScalar(0.34));
  }

  private lift(a: Actor): number {
    return a.lift * a.put;
  }

  private round(a: Actor, t: Track, move: string): number {
    if (this.file.moves[move]?.once) return Math.min(0.999, Math.max(0, (this.lives[this.home[a.slot]!]!.now - a.changed) / t.seconds));
    return t.stride > 0 ? a.walked / t.stride : (this.lives[0]!.now + a.phase) / t.seconds;
  }

  private pose(a: Actor, look: number, at: number): void {
    const { data } = this.crowd;
    const t = this.track(look, a.move);
    const f = this.round(a, t, a.move);
    const k = (f - Math.floor(f)) * t.frames;
    const row = Math.min(t.frames - 1, Math.floor(k));
    if (a.mix > 0.985 || a.was === a.move) {
      data[at] = t.row + row;
      data[at + 1] = t.row + (this.file.moves[a.move]?.once ? Math.min(t.frames - 1, row + 1) : (row + 1) % t.frames);
      data[at + 2] = k - row;
      return;
    }
    const w = this.track(look, a.was);
    const g = this.round(a, w, a.was);
    data[at] = w.row + Math.min(w.frames - 1, Math.floor((g - Math.floor(g)) * w.frames));
    data[at + 1] = t.row + row;
    data[at + 2] = a.mix;
  }

  /** What they hold, and what lies in front of them. M is the person. */
  private carry(a: Actor, look: number, at: number): void {
    const { things, file } = this;
    const zone = this.zone[this.place[a.slot]!]!;
    const holds = file.moves[a.move]!.holds;
    const thing = a.thing ? file.things[a.thing] : undefined;
    const inHand = thing?.carry === 'hand' && a.put < 0.5;
    const { with: front } = file.moves[a.move]!;
    if (holds || inHand) this.hand(at);
    if (front && a.mix > 0.5) {
      const k = file.moves[a.move]!.seat ? 1 : this.crowd.bodies[look]!.model.rig.leg / 0.9;
      T.makeRotationX(((front.tilt ?? 0) * Math.PI) / 180).setPosition(front.at[0] * k, front.at[1] * k, front.at[2] * k);
      things.add(front.thing, W.multiplyMatrices(M, T), zone, a.who);
    }
    if (a.has) this.wear(a, a.has, look, zone);
    if (holds && a.mix > 0.5) {
      // Fingers end where the thing is: along the hand, on the side of the palm.
      const [x, y, z] = holds === 'phone' ? [0.1, 0.03, 0] : [0.09, 0.03, 0.02];
      if (holds === 'keys') {
        V.set(x, y, z).applyMatrix4(H);
        W.copy(M).setPosition(V);
      } else W.multiplyMatrices(H, T.compose(V.set(x, y, z), Q.identity(), ONE));
      things.add(holds, W, zone, a.who);
    }
    if (!thing) return;
    const [tx, ty, tz] = thing.table;
    if (inHand) {
      const down = a.thing === 'bag' ? -0.29 : a.thing === 'laptop' ? -0.1 : -0.075;
      V.set(0.085, 0.035, 0.0).applyMatrix4(H);
      T.copy(M).setPosition(V.x, V.y + down, V.z);
      things.add(a.thing === 'laptop' ? 'laptop_shut' : (thing.shape ?? a.thing!), T, zone, a.who);
      return;
    }
    const [cx, cy, cz] = thing.carry === 'hand' ? [tx, ty, tz] : thing.carry;
    // Shorter people carry it lower.
    const high = (thing.carry === 'hand' ? 1 : (this.crowd.bodies[look]!.model.rig.leg / 0.9)) * cy;
    const p = a.put;
    T.makeTranslation(cx + (tx - cx) * p, high + (ty - high) * p, cz + (tz - cz) * p);
    things.add(thing.shape ?? a.thing!, W.multiplyMatrices(M, T), zone, a.who);
  }

  /** On the chest, sitting or not. */
  private wear(a: Actor, name: string, look: number, zone: number): void {
    const w = this.file.things[name]?.worn;
    if (!w) return;
    const k = this.crowd.bodies[look]!.model.rig.leg / 0.9, p = a.put;
    T.makeTranslation(w.stand[0], w.stand[1] * k * (1 - p) + w.sit[1] * p, w.stand[2] * (1 - p) + w.sit[2] * p);
    W.multiplyMatrices(M, T);
    this.things.add(name, W, zone, a.who);
    if (w.over) this.things.add(w.over, W, zone, a.who);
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
  private leftovers(life: Life, eye: Vector3): void {
    const { scene, now } = life;
    for (const l of scene.left) {
      if (l.from > now) break;
      this.stands(life, l, eye);
    }
    for (const l of scene.loose?.(now) ?? []) this.stands(life, l, eye);
  }
  private stands(life: Life, l: Left, eye: Vector3): void {
    const { scene, now } = life;
    const { frame, lobby } = scene.stage;
    if (l.to < now) return;
    const [x, z] = frame.point(l.u, l.v);
    if (Math.hypot(x - eye.x, z - eye.z) > (this.file.things[l.thing]!.far ?? this.shown.things)) return;
    const h = Math.PI - (frame.bearing(l.yaw) * Math.PI) / 180;
    const [tx, ty, tz] = this.file.things[l.thing]!.table;
    let at = this.under.get(l);
    if (!at) {
      const y = scene.stage.level(l.u, l.v);
      this.under.set(l, (at = { y, zone: scene.stage.zoneAt(x, y + 0.9, z) || lobby }));
    }
    M.makeRotationY(h).setPosition(x, at.y + l.lift, z);
    T.makeTranslation(tx, ty, tz);
    this.things.add(this.file.things[l.thing]!.shape ?? l.thing, W.multiplyMatrices(M, T), at.zone, l.from | 0);
  }

  dispose(): void {
    this.things.dispose();
  }
}

const M = new Matrix4(), T = new Matrix4(), W = new Matrix4(), H = new Matrix4(), P = new Matrix4();
const F = new Frustum(), S = new Sphere(), V = new Vector3();

const C = new Color();
const Q = new Quaternion(), R = new Quaternion(), X = new Vector3(), ONE = new Vector3(1, 1, 1);

const wrap = (a: number) => a - Math.PI * 2 * Math.round(a / (Math.PI * 2));
