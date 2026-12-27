/**
 * Draws the people of a Crowd: one batch for the picture and one for shadows, whoever and however many they are. Only the
 * nearest are drawn, with less detail farther away. Reads the state, never changes it.
 */
import { BatchedMesh, DataTexture, FloatType, Group, Matrix4, NearestFilter, type PerspectiveCamera, RGBAFormat, type Texture, type Uint8BufferAttribute } from 'three';
import type { WorldQuery } from '../../../shared/types';
import { shadowOnly } from '../../ride/rig';
import { type BodyModel, type PersonModel, stack } from '../assets';
import { CLOSE, FINEST, NewCrowd, type NewModel, isNew } from '../look/crowd';
import { Acting } from '../look/motion';
import { WEAR } from '../look/recipe';
import type { Wardrobe } from '../look/wardrobe';
import { type LookPlan, type Wear, clothesOf, freeTop, pick } from '../clothes';
import { type PersonMaterials, type PersonUniforms, personMaterials, personUniforms, writeTints } from '../material';
import type { Motions } from '../motion';
import { blinkAt } from '../blink';
import { roomLight } from '../room-light';
import { PoseBook, type Track } from './bake';
import { lean, shareOf, tipAt } from '../life/over';
import type { Crowd, Person, Someone } from './sim';

export interface Shown {
  /** Most people drawn at once, and up to how far. */
  people: number;
  far: number;
  /** Meters up to which each level of detail is used; beyond the last one the coarsest. */
  levels: [number, number, number];
  /** Meters up to which people cast shadows. */
  shadow: number;
}

const STANDING = ['idle', 'idle_b', 'phone_talk', 'arms_folded', 'listen'];

export interface Body {
  model: BodyModel;
  /** Drawn in the new look (look/crowd.ts); how that body moves. */
  acting: Acting | null;
  walk: Track;
  stand: Track[];
  /** Geometry numbers in the batches. */
  levels: number[];
  shadows: number[];
}

export class CrowdView {
  readonly group = new Group();
  /** For the budget: triangles are of one pass, textures and shapes in MB. */
  readonly drawn = { people: 0, triangles: 0, shadows: 0, textureMB: 0, shapeMB: 0 };
  private readonly uniforms: PersonUniforms = personUniforms();
  private readonly materials: PersonMaterials;
  /** One batch for everybody. After the people of the Crowd come `guests` more places, for people who live inside (src/people/life). */
  private readonly batch: BatchedMesh;
  private readonly casters: BatchedMesh | null;
  /** Those in the new look, drawn apart. */
  readonly next: NewCrowd | null;
  readonly bodies: Body[] = [];
  /** Moves from moves.json, once somebody has worked them out (life/view.ts). */
  moves: ((look: number, name: string) => { track: Track; once: boolean; shut: boolean } | null) | null = null;
  readonly look: Uint8Array;
  readonly data: Float32Array;
  readonly rooms = roomLight();
  private readonly people: DataTexture;
  private readonly pictures: Texture[];
  readonly book: PoseBook;
  /** Per person: floor, eased; head turn; how much of a walker; level now. */
  private readonly y: Float32Array;
  private readonly yaw: Float32Array;
  private readonly go: Float32Array;
  private readonly level: Int8Array;
  private readonly cast: Int8Array;
  private near: { p: Person; d: number }[] = [];
  private frame = 0;
  private time = 0;

  constructor(
    private readonly crowd: Crowd,
    motions: Motions,
    models: BodyModel[],
    readonly looks: LookPlan[],
    private readonly shown: Shown,
    private readonly query: WorldQuery,
    private readonly groundAt: (x: number, z: number) => number,
    { skip = 0, anisotropy = 4, guests = 0, rows = 0, smooth = true, wardrobe = null as Wardrobe | null } = {},
  ) {
    const n = crowd.people.length + guests;
    this.look = new Uint8Array(n);
    this.y = new Float32Array(n).fill(Number.NaN);
    this.yaw = new Float32Array(n);
    this.go = new Float32Array(n);
    this.level = new Int8Array(n).fill(-1);
    this.cast = new Int8Array(n).fill(-1);
    this.data = new Float32Array(n * 16);
    this.people = new DataTexture(this.data, 4, n, RGBAFormat, FloatType);
    this.people.minFilter = this.people.magFilter = NearestFilter;
    const total = looks.reduce((s, l) => s + PoseBook.frames(motions, l.walk) + STANDING.reduce((k, c) => k + (l.next ? Acting.standFrames(motions, c) : PoseBook.frames(motions, c)), 0), 0);
    this.book = new PoseBook(total + rows, models.map((m) => m.rig));
    const old = models.filter((m): m is PersonModel => !isNew(m)), fresh = models.filter(isNew);
    this.pictures = !old.length ? [] : [stack(old.map((m) => m.color), skip, anisotropy), stack(old.map((m) => m.relief), skip, anisotropy)];
    const u = this.uniforms;
    u.pePoses.value = this.book.texture;
    u.peRows.value = this.book.rows;
    u.pePeople.value = this.people;
    [u.peColors.value = null, u.peReliefs.value = null] = this.pictures;
    this.materials = personMaterials(u, models[0]!.bones, guests ? this.rooms : null);

    // The finest level is for faces at arm's length: left out where nobody could tell.
    const first = shown.levels[0] > 0 ? 0 : 1;
    const all = old.flatMap((m) => m.lods.slice(first));
    const count = (gs: typeof all, k: 'v' | 'i') => gs.reduce((s, g) => s + (k === 'v' ? g.getAttribute('position').count : g.index!.count), 0);
    this.batch = new BatchedMesh(n, count(all, 'v'), count(all, 'i'), this.materials.look);
    const low = old.flatMap((m) => m.lods.slice(2));
    this.casters = shown.shadow > 0 ? new BatchedMesh(n, count(low, 'v'), count(low, 'i'), shadowOnly()) : null;
    old.forEach((m, layer) => {
      const part = m.lods[0]!.getAttribute('_part') as Uint8BufferAttribute;
      for (const g of m.lods) {
        const a = g.getAttribute('_part') as Uint8BufferAttribute;
        if (g === m.lods[0] || a !== part) for (let k = 0; k < a.count; k++) a.setZ(k, layer);
      }
    });
    this.next = fresh.length && wardrobe ? new NewCrowd(wardrobe, fresh, this.people, this.book.texture, this.book.rows, this.rooms, n, smooth) : null;
    if (this.next) this.group.add(this.next.group);
    models.forEach((model, i) => {
      if (isNew(model)) {
        const acting = new Acting(model.rig, motions, WEAR), { walk } = looks[i]!;
        this.bodies.push({
          model, acting, levels: [0, 1, 2, 3], shadows: [0, 1],
          walk: this.book.keep(model.rig, motions.clip(walk).frames, motions.clip(walk).seconds, motions.clip(walk).stride[2], (t) => void acting.play(walk, t + motions.clip(walk).plant, 0)),
          stand: STANDING.map((c) => this.book.keep(model.rig, Acting.standFrames(motions, c), acting.standSeconds(c), 0, (t) => void acting.standing(c, t))),
        });
        return;
      }
      const levels = model.lods.map((g, k) => (k < first ? -1 : this.batch.addGeometry(g)));
      const shadows = this.casters ? model.lods.slice(2).map((g) => this.casters!.addGeometry(g)) : [];
      this.bodies.push({ model, acting: null, walk: this.book.add(motions, model.rig, looks[i]!.walk), stand: STANDING.map((c) => this.book.add(motions, model.rig, c)), levels, shadows });
    });
    for (const m of [this.batch, this.casters]) {
      if (!m) continue;
      m.sortObjects = false;
      m.frustumCulled = false;
      m.perObjectFrustumCulled = true;
    }
    this.batch.receiveShadow = true;
    this.batch.name = 'people:crowd';
    if (this.casters) {
      this.casters.castShadow = true;
      this.casters.customDepthMaterial = this.materials.shadow;
      this.casters.name = 'people:crowd-shadow';
      // Only for the shadow passes. The people themselves cast nothing, so whoever asks them is the camera, and the
      // renderer passes the same object every frame.
      let view: unknown = null;
      this.batch.frustumCulled = this.casters.frustumCulled = true;
      this.batch.intersectsFrustum = (f) => ((view = f), true);
      this.casters.intersectsFrustum = (f) => f !== view;
      this.group.add(this.casters);
    }
    this.group.add(this.batch);

    const any = this.bodies.find((b) => !b.acting);
    if (any)
      for (let i = 0; i < n; i++) {
        this.batch.setVisibleAt(this.batch.addInstance(any.levels[3]!), false);
        if (this.casters) this.casters.setVisibleAt(this.casters.addInstance(any.shadows[1]!), false);
      }
    for (const p of crowd.people) this.dress(p.id, p.id);
    this.group.name = 'people:crowd';
    const bytes = (t: Texture) => (t.mipmaps?.length ? t.mipmaps : [t.image]).reduce((n: number, m) => n + ((m as { data?: ArrayBufferView }).data?.byteLength ?? 0), 0);
    this.drawn.textureMB = [...this.pictures, this.book.texture, this.people].reduce((n, t) => n + bytes(t), 0) / 1e6 + (this.next?.textureMB ?? 0);
    this.drawn.shapeMB = [this.batch, this.casters].reduce((n, m) => n + (m ? Object.values(m.geometry.attributes).reduce((k, a) => k + a.array.byteLength, 0) + (m.geometry.index?.array.byteLength ?? 0) : 0), 0) / 1e6;
  }

  /** Body, clothes and hair of person `id`, dealt at random, into place `i`. `wear`: what a job asks for. */
  dress(i: number, id: number, wear: Wear | null = null): void {
    this.hide(i);
    const { look, tints } = clothesOf(this.looks, id, wear);
    this.look[i] = look;
    writeTints(this.data, i * 16, look, tints);
  }

  /** Body of place `i` in the picture with this much detail, 0 finest; whoever draws it. */
  show(i: number, level: number): void {
    const b = this.bodies[this.look[i]!]!;
    if (b.acting) return this.next!.show(i, b.model, level);
    this.batch.setGeometryIdAt(i, b.levels[level]!);
    this.batch.setVisibleAt(i, true);
  }
  hide(i: number): void {
    this.next?.hide(i);
    if (i >= this.batch.instanceCount) return;
    this.batch.setVisibleAt(i, false);
    this.casters?.setVisibleAt(i, false);
  }
  place(i: number, m: Matrix4): void {
    if (this.bodies[this.look[i]!]!.acting) this.next!.place(i, m);
    else this.batch.setMatrixAt(i, m);
  }
  /** Throws a shadow: 0 fine, 1 coarse, -1 none. Call it after place(). */
  shade(i: number, cast: number, m: Matrix4): void {
    const b = this.bodies[this.look[i]!]!;
    if (!this.casters) return;
    if (b.acting) return this.next!.shade(i, cast);
    if (cast >= 0) {
      this.casters.setMatrixAt(i, m);
      this.casters.setGeometryIdAt(i, b.shadows[cast]!);
    }
    this.casters.setVisibleAt(i, cast >= 0);
  }
  /** The nearest few in the new look have all their triangles. `had`: this one has them already. */
  finest(i: number, d: number, had: boolean): boolean {
    const { next } = this;
    if (!next || !this.bodies[this.look[i]!]!.acting || d > CLOSE * (had ? 1.15 : 1) || next.full >= FINEST) return false;
    next.full++;
    return true;
  }
  /** Once per picture, after everybody has been placed. */
  flush(camera: PerspectiveCamera): void {
    this.next?.flush(camera);
  }

  /** The floor under somebody who is drawn, or NaN. */
  floorOf(p: Person): number {
    return this.y[p.id]!;
  }

  private moment(t: Track, round: number, at: number, k: number): number {
    const f = (round - Math.floor(round)) * t.frames;
    const a = Math.min(t.frames - 1, Math.floor(f));
    this.data[at + k] = t.row + a;
    return f - a;
  }

  /** Whoever comes into view wears a top that nobody else in view with the same face has on. They keep it. */
  private part(near: readonly { p: Person }[], was: readonly { p: Person }[]): void {
    if (!this.next) return;
    const { look, looks, data } = this, before = new Set(was.map((q) => q.p.id)), taken = new Map<number, Set<number>>();
    const mine = (i: number) => taken.get(look[i]!) ?? taken.set(look[i]!, new Set()).get(look[i]!)!;
    const fresh = near.filter(({ p }) => looks[look[p.id]!]!.next);
    for (const { p } of fresh) if (before.has(p.id)) mine(p.id).add(data[p.id * 16 + 8]!);
    for (const { p } of fresh) {
      if (before.has(p.id)) continue;
      const at = p.id * 16 + 8, set = mine(p.id);
      data[at] = freeTop(looks[look[p.id]!]!, p.id, data[at]!, set);
      set.add(data[at]!);
    }
  }

  update(dt: number, alpha: number, camera: Someone, players: readonly { x: number; y: number; z: number }[]): void {
    const { crowd, shown, data } = this;
    this.time += dt;
    // Who is near enough is looked up a few times a second.
    if (this.frame++ % 8 === 0) {
      const was = this.near;
      const near: { p: Person; d: number }[] = [];
      for (const p of crowd.people) {
        if (p.doing === 'inside') continue;
        const d = Math.hypot(p.x - camera.x, p.z - camera.z);
        if (d < shown.far) near.push({ p, d });
      }
      near.sort((a, b) => a.d - b.d);
      near.length = Math.min(near.length, shown.people);
      const keep = new Set(near.map((q) => q.p.id));
      for (const { p } of was)
        if (!keep.has(p.id)) {
          this.hide(p.id);
          this.level[p.id] = this.cast[p.id] = -1;
          this.y[p.id] = Number.NaN;
        }
      this.near = near;
      this.part(near, was);
    }
    this.drawn.people = this.near.length;
    this.drawn.triangles = this.drawn.shadows = 0;
    const ease = (t: number) => 1 - Math.exp(-dt / t);
    const finest = shown.levels[0] > 0 ? 0 : 1;
    for (const [rank, q] of this.near.entries()) {
      const { p } = q;
      const i = p.id;
      const x = p.px + (p.x - p.px) * alpha, z = p.pz + (p.z - p.pz) * alpha;
      q.d = Math.hypot(x - camera.x, z - camera.z);
      const body = this.bodies[this.look[i]!]!;

      // Floors far away are asked for less often.
      const known = Number.isFinite(this.y[i]!);
      if (!known || (this.frame + i) % (q.d < 20 ? 2 : 8) === 0) {
        foot.x = x;
        foot.z = z;
        foot.y = known ? this.y[i]! : this.groundAt(x, z) + 0.2;
        const floor = this.query.floorAt(foot);
        this.y[i] = known && Math.abs(floor - this.y[i]!) < 0.8 ? this.y[i]! + (floor - this.y[i]!) * Math.min(1, ease(0.09) * (q.d < 20 ? 2 : 8)) : floor;
      }

      const at = i * 16;
      const go = (this.go[i] = this.go[i]! + ((p.speed > 0.2 ? 1 : 0) - this.go[i]!) * ease(0.14));
      const still = body.stand[p.doing === 'stand' ? Math.floor(pick(i, 8) * 4.99) : 0]!;
      const breath = (this.time + i * 3.7) / still.seconds;
      // Whoever hurries runs.
      const pace = (p.hurry > 1.5 && p.speed > 2 && this.moves?.(this.look[i]!, 'run')?.track) || body.walk;
      const o = p.over && !p.over.sway ? this.moves?.(this.look[i]!, p.over.move) : null;
      const w = o ? shareOf(p.over!) : 0;
      if (o) {
        const f = o.once ? Math.min(0.999, p.over!.t / o.track.seconds) : p.over!.t / o.track.seconds;
        if (w > 0.985) {
          const t = this.moment(o.track, f, at, 0), a = data[at]!;
          data[at + 1] = a + 1 < o.track.row + o.track.frames ? a + 1 : o.once ? a : o.track.row;
          data[at + 2] = t;
        } else {
          this.moment(go > 0.5 ? pace : still, go > 0.5 ? p.walked / pace.stride : breath, at, 0);
          this.moment(o.track, f, at, 1);
          data[at + 2] = w;
        }
      } else if (go > 0.985) {
        const t = this.moment(pace, p.walked / pace.stride, at, 0);
        const a = data[at]!;
        data[at + 1] = a + 1 < pace.row + pace.frames ? a + 1 : pace.row;
        data[at + 2] = t;
      } else if (go < 0.015) {
        const t = this.moment(still, breath, at, 0);
        const a = data[at]!;
        data[at + 1] = a + 1 < still.row + still.frames ? a + 1 : still.row;
        data[at + 2] = t;
      } else {
        this.moment(pace, p.walked / pace.stride, at, 0);
        this.moment(still, breath, at, 1);
        data[at + 2] = 1 - go;
      }
      // Eyes meet the player's for a moment.
      let turn = 0;
      const who = p.sees >= 0 ? players[p.sees] : undefined;
      if (who && !p.over?.tip) turn = -wrap(Math.atan2(who.x - x, -(who.z - z)) - p.heading);
      this.yaw[i] = this.yaw[i]! + (Math.max(-1, Math.min(1, turn)) - this.yaw[i]!) * ease(0.25);
      data[at + 4] = Math.abs(this.yaw[i]!) < 1e-3 ? 0 : this.yaw[i]!;
      data[at + 6] = Math.min(p.seen, Math.max(0, Math.min(1, (shown.far - q.d) / 8)));
      data[at + 14] = o?.shut ? w : q.d < 9 ? blinkAt(this.time, i) : 0;

      const h = Math.PI - p.heading;
      const size = 0.975 + 0.05 * pick(i, 9);
      const [s, c] = [Math.sin(h) * size, Math.cos(h) * size];
      M.set(c, 0, s, x, 0, size, 0, this.y[i]!, -s, 0, c, z, 0, 0, 0, 1);
      if (p.over?.tip) lean(M.elements, tipAt(p.over.t, p.over.long), p.over.tip[0], p.over.tip[1]);
      this.place(i, M);
      const [l0, l1, l2] = shown.levels;
      // A little slack, so that nobody flickers between two levels.
      const slack = this.level[i]! < 0 ? 1 : 1.08;
      let level = q.d < l0 ? 0 : q.d < l1 ? 1 : q.d < l2 ? 2 : 3;
      if (this.level[i]! >= 0 && level > this.level[i]! && q.d < [l0, l1, l2][this.level[i]!]! * slack) level = this.level[i]!;
      // Where many stand together only the nearest are drawn in full.
      if (level === finest && rank >= (this.level[i] === finest ? FULL + 3 : FULL)) level++;
      if (this.finest(i, q.d, this.level[i] === 0)) level = 0;
      else if (level === 0 && body.acting) level = 1;
      if (level !== this.level[i]) {
        this.show(i, level);
        this.level[i] = level;
      }
      this.drawn.triangles += body.model.lods[level]!.index!.count / 3;
      const cast = q.d < shown.shadow ? (q.d < shown.shadow * 0.45 ? 0 : 1) : -1;
      if (cast >= 0) this.drawn.shadows += body.model.lods[cast + 2]!.index!.count / 3;
      if (cast >= 0 || cast !== this.cast[i]) this.shade(i, cast, M);
      this.cast[i] = cast;
    }
    this.people.needsUpdate = true;
  }

  /** Somebody else has written into `data`. */
  touch(): void {
    this.people.needsUpdate = true;
  }

  dispose(): void {
    this.group.removeFromParent();
    this.batch.dispose();
    this.casters?.dispose();
    this.next?.dispose();
    this.people.dispose();
    this.book.texture.dispose();
    this.materials.look.dispose();
    this.materials.shadow.dispose();
    for (const t of this.pictures) t.dispose();
  }
}

/** People drawn with the most detail there is. */
const FULL = 12;
const M = new Matrix4();
const foot = { x: 0, y: 0, z: 0, radius: 0.12, height: 1.6, stepUp: 0.45 };
const wrap = (a: number) => a - Math.PI * 2 * Math.round(a / (Math.PI * 2));
