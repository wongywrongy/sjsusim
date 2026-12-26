/**
 * Draws the people of a Crowd: one batch for the picture and one for shadows, whoever and however many they are. Only the
 * nearest are drawn, with less detail farther away. Reads the state, never changes it.
 */
import { BatchedMesh, DataTexture, FloatType, Group, Matrix4, NearestFilter, RGBAFormat, type Texture } from 'three';
import type { WorldQuery } from '../../../shared/types';
import { shadowOnly } from '../../ride/rig';
import { type PersonModel, stack } from '../assets';
import { type PersonMaterials, type PersonUniforms, type Tints, personMaterials, personUniforms, writeTints } from '../material';
import type { Motions } from '../motion';
import { blinkAt } from '../blink';
import { PoseBook, type Track } from './bake';
import type { Crowd, Person, Someone } from './sim';

export interface LookPlan {
  id: string;
  share: number;
  walk: string;
  top: string[];
  bottom: string[];
  shoes: string[];
  hair: string[];
  plain: string[];
  under: string[];
}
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

interface Body {
  model: PersonModel;
  walk: Track;
  stand: Track[];
  /** Geometry numbers in the batches. */
  levels: number[];
  shadows: number[];
}

/** One number from 0 to 1 per person and question. */
const pick = (id: number, k: number): number => {
  const h = Math.sin(id * 78.233 + k * 37.719 + 4.1) * 43758.5453;
  return h - Math.floor(h);
};
const hex = (list: string[], t: number) => parseInt(list[Math.min(list.length - 1, Math.floor(t * list.length))]!, 16);

export class CrowdView {
  readonly group = new Group();
  /** For the budget: triangles are of one pass, textures and shapes in MB. */
  readonly drawn = { people: 0, triangles: 0, shadows: 0, textureMB: 0, shapeMB: 0 };
  private readonly uniforms: PersonUniforms = personUniforms();
  private readonly materials: PersonMaterials;
  private readonly batch: BatchedMesh;
  private readonly casters: BatchedMesh | null;
  private readonly bodies: Body[] = [];
  private readonly look: Uint8Array;
  private readonly data: Float32Array;
  private readonly people: DataTexture;
  private readonly pictures: Texture[];
  private readonly book: PoseBook;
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
    models: PersonModel[],
    looks: LookPlan[],
    private readonly shown: Shown,
    private readonly query: WorldQuery,
    private readonly groundAt: (x: number, z: number) => number,
    { skip = 0, anisotropy = 4 } = {},
  ) {
    const n = crowd.people.length;
    this.look = new Uint8Array(n);
    this.y = new Float32Array(n).fill(Number.NaN);
    this.yaw = new Float32Array(n);
    this.go = new Float32Array(n);
    this.level = new Int8Array(n).fill(-1);
    this.cast = new Int8Array(n).fill(-1);
    this.data = new Float32Array(n * 16);
    this.people = new DataTexture(this.data, 4, n, RGBAFormat, FloatType);
    this.people.minFilter = this.people.magFilter = NearestFilter;
    const total = looks.reduce((s, l) => s + PoseBook.frames(motions, l.walk) + STANDING.reduce((k, c) => k + PoseBook.frames(motions, c), 0), 0);
    this.book = new PoseBook(total);
    this.pictures = [stack(models.map((m) => m.color), skip, anisotropy), stack(models.map((m) => m.relief), skip, anisotropy)];
    const u = this.uniforms;
    u.pePoses.value = this.book.texture;
    u.peRows.value = this.book.rows;
    u.pePeople.value = this.people;
    [u.peColors.value, u.peReliefs.value] = this.pictures as [Texture, Texture];
    this.materials = personMaterials(u, models[0]!.bones);

    // The finest level is for faces at arm's length: left out where nobody could tell.
    const first = shown.levels[0] > 0 ? 0 : 1;
    const all = models.flatMap((m) => m.lods.slice(first));
    const count = (gs: typeof all, k: 'v' | 'i') => gs.reduce((s, g) => s + (k === 'v' ? g.getAttribute('position').count : g.index!.count), 0);
    this.batch = new BatchedMesh(n, count(all, 'v'), count(all, 'i'), this.materials.look);
    const low = models.flatMap((m) => m.lods.slice(2));
    this.casters = shown.shadow > 0 ? new BatchedMesh(n, count(low, 'v'), count(low, 'i'), shadowOnly()) : null;
    models.forEach((model, i) => {
      const levels = model.lods.map((g, k) => (k < first ? -1 : this.batch.addGeometry(g)));
      const shadows = this.casters ? model.lods.slice(2).map((g) => this.casters!.addGeometry(g)) : [];
      this.bodies.push({ model, walk: this.book.add(motions, model.rig, looks[i]!.walk), stand: STANDING.map((c) => this.book.add(motions, model.rig, c)), levels, shadows });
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

    const sum = looks.reduce((s, l) => s + l.share, 0);
    for (const p of crowd.people) {
      let t = pick(p.id, 0) * sum, k = 0;
      while (k < looks.length - 1 && (t -= looks[k]!.share) > 0) k++;
      this.look[p.id] = k;
      const l = looks[k]!;
      const tints: Tints = { top: hex(l.top, pick(p.id, 1)), bottom: hex(l.bottom, pick(p.id, 2)), shoes: hex(l.shoes, pick(p.id, 3)), hair: hex(l.hair, pick(p.id, 4)), plain: hex(l.plain, pick(p.id, 5)), under: hex(l.under, pick(p.id, 6)), skin: 0.84 + 0.2 * pick(p.id, 7) };
      writeTints(this.data, p.id * 16, k, tints);
      const b = this.bodies[k]!;
      this.batch.setVisibleAt(this.batch.addInstance(b.levels[3]!), false);
      if (this.casters) this.casters.setVisibleAt(this.casters.addInstance(b.shadows[1]!), false);
    }
    this.group.name = 'people:crowd';
    const bytes = (t: Texture) => (t.mipmaps?.length ? t.mipmaps : [t.image]).reduce((n: number, m) => n + ((m as { data?: ArrayBufferView }).data?.byteLength ?? 0), 0);
    this.drawn.textureMB = [...this.pictures, this.book.texture, this.people].reduce((n, t) => n + bytes(t), 0) / 1e6;
    this.drawn.shapeMB = [this.batch, this.casters].reduce((n, m) => n + (m ? Object.values(m.geometry.attributes).reduce((k, a) => k + a.array.byteLength, 0) + (m.geometry.index?.array.byteLength ?? 0) : 0), 0) / 1e6;
  }

  private moment(t: Track, round: number, at: number, k: number): number {
    const f = (round - Math.floor(round)) * t.frames;
    const a = Math.min(t.frames - 1, Math.floor(f));
    this.data[at + k] = t.row + a;
    return f - a;
  }

  update(dt: number, alpha: number, camera: Someone, players: readonly { x: number; y: number; z: number }[]): void {
    const { crowd, shown, data, batch, casters } = this;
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
          batch.setVisibleAt(p.id, false);
          casters?.setVisibleAt(p.id, false);
          this.level[p.id] = this.cast[p.id] = -1;
          this.y[p.id] = Number.NaN;
        }
      this.near = near;
    }
    this.drawn.people = this.near.length;
    this.drawn.triangles = this.drawn.shadows = 0;
    const ease = (t: number) => 1 - Math.exp(-dt / t);
    for (const q of this.near) {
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
      if (go > 0.985) {
        const t = this.moment(body.walk, p.walked / body.walk.stride, at, 0);
        const a = data[at]!;
        data[at + 1] = a + 1 < body.walk.row + body.walk.frames ? a + 1 : body.walk.row;
        data[at + 2] = t;
      } else if (go < 0.015) {
        const t = this.moment(still, breath, at, 0);
        const a = data[at]!;
        data[at + 1] = a + 1 < still.row + still.frames ? a + 1 : still.row;
        data[at + 2] = t;
      } else {
        this.moment(body.walk, p.walked / body.walk.stride, at, 0);
        this.moment(still, breath, at, 1);
        data[at + 2] = 1 - go;
      }
      // Eyes meet the player's for a moment.
      let turn = 0;
      const who = p.sees >= 0 ? players[p.sees] : undefined;
      if (who) turn = -wrap(Math.atan2(who.x - x, -(who.z - z)) - p.heading);
      this.yaw[i] = this.yaw[i]! + (Math.max(-1, Math.min(1, turn)) - this.yaw[i]!) * ease(0.25);
      data[at + 4] = Math.abs(this.yaw[i]!) < 1e-3 ? 0 : this.yaw[i]!;
      data[at + 6] = Math.min(p.seen, Math.max(0, Math.min(1, (shown.far - q.d) / 8)));
      data[at + 14] = q.d < 9 ? blinkAt(this.time, i) : 0;

      const h = Math.PI - p.heading;
      const size = 0.975 + 0.05 * pick(i, 9);
      const [s, c] = [Math.sin(h) * size, Math.cos(h) * size];
      M.set(c, 0, s, x, 0, size, 0, this.y[i]!, -s, 0, c, z, 0, 0, 0, 1);
      batch.setMatrixAt(i, M);
      const [l0, l1, l2] = shown.levels;
      // A little slack, so that nobody flickers between two levels.
      const slack = this.level[i]! < 0 ? 1 : 1.08;
      let level = q.d < l0 ? 0 : q.d < l1 ? 1 : q.d < l2 ? 2 : 3;
      if (this.level[i]! >= 0 && level > this.level[i]! && q.d < [l0, l1, l2][this.level[i]!]! * slack) level = this.level[i]!;
      if (level !== this.level[i]) {
        batch.setGeometryIdAt(i, body.levels[level]!);
        if (this.level[i]! < 0) batch.setVisibleAt(i, true);
        this.level[i] = level;
      }
      this.drawn.triangles += body.model.lods[level]!.index!.count / 3;
      if (casters) {
        const cast = q.d < shown.shadow ? (q.d < shown.shadow * 0.45 ? 0 : 1) : -1;
        if (cast >= 0) {
          casters.setMatrixAt(i, M);
          this.drawn.shadows += body.model.lods[cast + 2]!.index!.count / 3;
        }
        if (cast !== this.cast[i]) {
          if (cast >= 0) casters.setGeometryIdAt(i, body.shadows[cast]!);
          casters.setVisibleAt(i, cast >= 0);
          this.cast[i] = cast;
        }
      }
    }
    this.people.needsUpdate = true;
  }

  dispose(): void {
    this.group.removeFromParent();
    this.batch.dispose();
    this.casters?.dispose();
    this.people.dispose();
    this.book.texture.dispose();
    this.materials.look.dispose();
    this.materials.shadow.dispose();
    for (const t of this.pictures) t.dispose();
  }
}

const M = new Matrix4();
const foot = { x: 0, y: 0, z: 0, radius: 0.12, height: 1.6, stepUp: 0.45 };
const wrap = (a: number) => a - Math.PI * 2 * Math.round(a / (Math.PI * 2));
