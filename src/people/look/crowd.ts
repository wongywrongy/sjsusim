/**
 * Draws the people in the new look, however many: one instanced mesh per body and level of detail, and two that only throw
 * shadows. It reads the same numbers about them as the crowd's own batch (crowd/view.ts), so whoever is in one or the other
 * moves, looks round, blinks and fades alike. Everybody keeps one look at every distance: nobody changes into somebody else.
 */
import { Frustum, Group, InstancedBufferAttribute, InstancedMesh, Matrix4, type PerspectiveCamera, Sphere, type Texture, Vector3 } from 'three';
import { shadowOnly } from '../../ride/rig';
import type { BodyModel } from '../assets';
import type { RoomLight } from '../room-light';
import { type CrowdUniforms, type LookMaterials, lookMaterials } from './material';
import type { Dressed, Wardrobe } from './wardrobe';

export interface NewModel extends BodyModel {
  next: Dressed;
  /** Multiplies the skin picture. */
  skin: readonly [number, number, number];
}
export const isNew = (m: BodyModel): m is NewModel => 'next' in m;

/** Most people in one level of detail, finest first, and most that throw a shadow. */
const MOST = [16, 96, 512, 512], CASTING = 160;
/** With all their triangles, at most this many at once, and up to how many meters. */
export const FINEST = 3, CLOSE = 2.6;

interface Layer { mesh: InstancedMesh; who: Float32Array; tag: InstancedBufferAttribute; most: number }

export class NewCrowd {
  readonly group = new Group();
  readonly textureMB: number;
  /** Of the last picture: how many people per level, and how many triangles they are together, shadows not counted. */
  readonly drawn = { people: 0, levels: [0, 0, 0, 0], triangles: 0, draws: 0 };
  /** People in full detail since the last picture: both views of the crowd ask before they give it. */
  full = 0;
  private readonly bodies = new Map<BodyModel, { lods: Layer[]; casts: Layer[] }>();
  private readonly materials: LookMaterials;
  private readonly level: Int8Array;
  private readonly cast: Int8Array;
  private readonly slot: Int16Array;
  private readonly at: Float32Array;
  private readonly model: (BodyModel | null)[];
  private view: unknown = null;

  constructor(private readonly wardrobe: Wardrobe, models: readonly NewModel[], people: Texture, poses: Texture, rows: number, rooms: RoomLight, n: number, smooth: boolean) {
    this.level = new Int8Array(n).fill(-1);
    this.cast = new Int8Array(n).fill(-1);
    this.slot = new Int16Array(n).fill(-1);
    this.at = new Float32Array(n * 16);
    this.model = new Array<BodyModel | null>(n).fill(null);
    const first = models[0]!;
    const uniforms: CrowdUniforms = {
      pePoses: { value: poses }, peRows: { value: rows }, pePeople: { value: people },
      liColors: { value: wardrobe.colors }, liReliefs: { value: wardrobe.reliefs }, liWeaves: { value: wardrobe.weaves }, liSkinTone: { value: new Vector3(...first.skin) },
    };
    this.materials = lookMaterials(uniforms, wardrobe.blink, smooth, { bones: { count: first.rig.fileBone.length, ...first.bones }, rooms });
    for (const m of new Set(models)) this.bodies.set(m, { lods: m.next.lods.map((_, k) => this.layer(m, k, false)), casts: m.next.casters.map((_, k) => this.layer(m, k, true)) });
    this.group.name = 'people:next';
    this.textureMB = wardrobe.textureBytes / 1e6;
  }

  private layer(m: NewModel, k: number, casts: boolean): Layer {
    const most = casts ? CASTING : MOST[k]!;
    const who = new Float32Array(most), tag = new InstancedBufferAttribute(who, 1);
    const g = (casts ? m.next.casters : m.next.lods)[k]!;
    g.setAttribute('_who', tag);
    const mesh = new InstancedMesh(g, casts ? shadowOnly() : this.materials.look, most);
    mesh.name = casts ? 'people:next-shadow' : `people:next-${k}`;
    mesh.count = 0;
    mesh.visible = false;
    mesh.castShadow = casts;
    mesh.receiveShadow = !casts;
    // Who is in the picture is decided per person, below. The people cast nothing, so whoever asks them is the camera;
    // the shadows are for everybody but the camera.
    if (casts) {
      mesh.customDepthMaterial = this.materials.shadow;
      mesh.intersectsFrustum = (f) => f !== this.view;
    } else mesh.intersectsFrustum = (f) => ((this.view = f), true);
    this.group.add(mesh);
    return { mesh, who, tag, most };
  }

  show(i: number, model: BodyModel, level: number): void {
    this.model[i] = model;
    this.level[i] = level;
  }
  hide(i: number): void {
    this.level[i] = this.cast[i] = this.slot[i] = -1;
  }
  shade(i: number, cast: number): void {
    this.cast[i] = cast;
  }
  place(i: number, m: Matrix4): void {
    m.toArray(this.at, i * 16);
    // Somebody who is moved after the lists were made (a driver, with the car) is not a picture late.
    const s = this.slot[i]!;
    if (s < 0 || this.level[i]! < 0) return;
    const { mesh } = this.bodies.get(this.model[i]!)!.lods[this.level[i]!]!;
    if (s < mesh.count) {
      m.toArray(mesh.instanceMatrix.array, s * 16);
      mesh.instanceMatrix.needsUpdate = true;
    }
  }

  /** Once per picture, when everybody has been placed. */
  flush(camera: PerspectiveCamera): void {
    P.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    F.setFromProjectionMatrix(P);
    const { level, cast, at, drawn } = this;
    for (const b of this.bodies.values()) for (const l of [...b.lods, ...b.casts]) l.mesh.count = 0;
    drawn.people = drawn.triangles = drawn.draws = 0;
    drawn.levels.fill(0);
    const put = (l: Layer, i: number): number => {
      const s = l.mesh.count;
      if (s >= l.most) return -1;
      const to = l.mesh.instanceMatrix.array, a = i * 16, b = s * 16;
      for (let k = 0; k < 16; k++) to[b + k] = at[a + k]!;
      l.who[s] = i;
      l.mesh.count = s + 1;
      return s;
    };
    for (let i = 0; i < level.length; i++) {
      this.slot[i] = -1;
      if (level[i]! < 0) continue;
      const b = this.bodies.get(this.model[i]!)!, k = level[i]!;
      if (cast[i]! >= 0) put(b.casts[cast[i]!]!, i);
      S.center.set(at[i * 16 + 12]!, at[i * 16 + 13]! + 0.9, at[i * 16 + 14]!);
      if (!F.intersectsSphere(S)) continue;
      this.slot[i] = put(b.lods[k]!, i);
      drawn.people++;
      drawn.levels[k]!++;
      drawn.triangles += this.model[i]!.lods[k]!.index!.count / 3;
    }
    for (const b of this.bodies.values())
      for (const l of [...b.lods, ...b.casts]) {
        const n = l.mesh.count;
        l.mesh.visible = n > 0;
        if (!n) continue;
        l.mesh.instanceMatrix.clearUpdateRanges();
        l.mesh.instanceMatrix.addUpdateRange(0, n * 16);
        l.mesh.instanceMatrix.needsUpdate = true;
        l.tag.clearUpdateRanges();
        l.tag.addUpdateRange(0, n);
        l.tag.needsUpdate = true;
        if (!l.mesh.castShadow) drawn.draws++;
      }
    this.full = 0;
  }

  dispose(): void {
    this.group.removeFromParent();
    for (const [m, b] of this.bodies) {
      for (const l of [...b.lods, ...b.casts]) (l.mesh.geometry.dispose(), l.mesh.dispose());
      void m;
    }
    this.materials.look.dispose();
    this.materials.shadow.dispose();
    this.wardrobe.dispose();
  }
}
const P = new Matrix4(), F = new Frustum(), S = new Sphere(new Vector3(), 1.35);
