/** One body drawn on its own, with a pose that is new every frame: the player, later the other players too. */
import { type BufferGeometry, DataTexture, FloatType, type Frustum, Group, Matrix4, Mesh, NearestFilter, Plane, RGBAFormat, type Texture, Vector3 } from 'three';
import { stack, type PersonModel } from './assets';
import { FILE_BONES, type PersonMaterials, type PersonUniforms, type Tints, personMaterials, personUniforms, writeTints } from './material';
import { B } from './bones';
import { shadowOnly } from '../ride/rig';

/** Through the body's own eyes nothing closer than this is drawn (COLOR in material.ts), meters. */
const LENS = Math.sqrt(0.035);
/** The skin is tested in patches of about this size, meters. */
const PATCH = 0.08;

/**
 * Finds out whether anything of a body can be on the screen, for one that is seen through its own eyes. Its triangles are
 * sorted into small patches; per patch and per bone that moves it there is a box in the frame of the resting body. A point of the skin
 * is a mix of where its bones put it, so if all boxes of a patch lie behind one edge of the view, or all within the bit in front
 * of the lens that the shader leaves out, none of the patch shows.
 */
export class Sight {
  /** Per box: its bone and six numbers. */
  private readonly bones: Uint8Array;
  private readonly boxes: Float32Array;
  /** Where each patch's boxes start. */
  private readonly starts: Uint16Array;
  /** Per bone: the six edges and the lens as the bone sees them. */
  private readonly edges = new Float32Array(FILE_BONES * 28);
  private readonly used: number[];

  constructor(g: BufferGeometry, { head, neck }: { head: number; neck: number }) {
    const [at, bone, weight] = [g.getAttribute('position'), g.getAttribute('_bones'), g.getAttribute('_weights')];
    const part = (i: number): number => {
      let sum = 0;
      for (let k = 0; k < 4; k++) sum += weight.getComponent(i, k) * (bone.getComponent(i, k) === head ? 1 : bone.getComponent(i, k) === neck ? 0.45 : 0);
      return sum;
    };
    const index = g.index!;
    const patches = new Map<string, Map<number, number[]>>();
    for (let t = 0; t < index.count; t += 3) {
      const v = [index.getX(t), index.getX(t + 1), index.getX(t + 2)];
      const heads = v.map(part);
      if (heads.every((h) => h > 0.12)) continue; // the shader leaves out the head and the neck
      const key = [0, 1, 2].map((c) => Math.floor(v.reduce((n, i) => n + at.getComponent(i, c), 0) / 3 / PATCH)).join();
      const boxes = patches.get(key) ?? patches.set(key, new Map()).get(key)!;
      v.forEach((i, n) => {
        const room = 0.005 + 0.2 * heads[n]!; // the head turns with the look, on top of the bones
        for (let k = 0; k < 4; k++) {
          if (weight.getComponent(i, k) <= 0) continue;
          const b = bone.getComponent(i, k);
          const box = boxes.get(b) ?? boxes.set(b, [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]).get(b)!;
          for (let c = 0; c < 3; c++) {
            box[c] = Math.min(box[c]!, at.getComponent(i, c) - room);
            box[c + 3] = Math.max(box[c + 3]!, at.getComponent(i, c) + room);
          }
        }
      });
    }
    const all = [...patches.values()].map((m) => [...m]);
    this.starts = new Uint16Array(all.length + 1);
    all.forEach((m, i) => (this.starts[i + 1] = this.starts[i]! + m.length));
    this.bones = Uint8Array.from(all.flat(), ([b]) => b);
    this.boxes = Float32Array.from(all.flat(2).flatMap((v) => (typeof v === 'number' ? [] : v)));
    this.used = [...new Set(this.bones)];
  }

  /** `planes` and `lens` in the body's frame; `pose` as in rig.write(). */
  sees(planes: readonly Plane[], lens: Vector3, pose: Float32Array): boolean {
    const { edges, bones, boxes, starts } = this;
    for (const b of this.used) {
      const p = b * 8;
      // the other way round: from the body's frame to the bone's
      const [qx, qy, qz, qw] = [-pose[p]!, -pose[p + 1]!, -pose[p + 2]!, pose[p + 3]!];
      const [mx, my, mz] = [pose[p + 4]!, pose[p + 5]!, pose[p + 6]!];
      for (let e = 0; e < 7; e++) {
        const n = e < 6 ? planes[e]!.normal : lens;
        const [x, y, z] = e < 6 ? [n.x, n.y, n.z] : [n.x - mx, n.y - my, n.z - mz];
        const [tx, ty, tz] = [2 * (qy * z - qz * y), 2 * (qz * x - qx * z), 2 * (qx * y - qy * x)];
        const o = b * 28 + e * 4;
        edges[o] = x + qw * tx + qy * tz - qz * ty;
        edges[o + 1] = y + qw * ty + qz * tx - qx * tz;
        edges[o + 2] = z + qw * tz + qx * ty - qy * tx;
        if (e < 6) edges[o + 3] = x * mx + y * my + z * mz + planes[e]!.constant;
      }
    }
    for (let i = 0; i + 1 < starts.length; i++) {
      const [from, to] = [starts[i]!, starts[i + 1]!];
      let hidden = false;
      for (let e = 0; e < 7 && !hidden; e++) {
        hidden = true;
        for (let j = from; j < to && hidden; j++) {
          const o = bones[j]! * 28 + e * 4;
          const q = j * 6;
          const [x, y, z] = [edges[o]!, edges[o + 1]!, edges[o + 2]!];
          if (e < 6) hidden = (x > 0 ? x * boxes[q + 3]! : x * boxes[q]!) + (y > 0 ? y * boxes[q + 4]! : y * boxes[q + 1]!) + (z > 0 ? z * boxes[q + 5]! : z * boxes[q + 2]!) + edges[o + 3]! < 0;
          else hidden = Math.hypot(Math.max(x - boxes[q]!, boxes[q + 3]! - x), Math.max(y - boxes[q + 1]!, boxes[q + 4]! - y), Math.max(z - boxes[q + 2]!, boxes[q + 5]! - z)) < LENS;
        }
      }
      if (!hidden) return true;
    }
    return false;
  }
}

/** Where the four sides of a view meet: the camera. */
export function apexOf(planes: readonly Plane[], out: Vector3): Vector3 {
  const [a, b, c] = [planes[0]!, planes[1]!, planes[2]!];
  ab.crossVectors(a.normal, b.normal);
  bc.crossVectors(b.normal, c.normal);
  ca.crossVectors(c.normal, a.normal);
  const d = a.normal.dot(bc);
  return out.set(0, 0, 0).addScaledVector(bc, -a.constant).addScaledVector(ca, -b.constant).addScaledVector(ab, -c.constant).divideScalar(d);
}
const [ab, bc, ca, lens] = [new Vector3(), new Vector3(), new Vector3(), new Vector3()];

const inverse = new Matrix4();
const edges = Array.from({ length: 6 }, () => new Plane());

export class Figure {
  readonly group = new Group();
  private readonly uniforms: PersonUniforms = personUniforms();
  private readonly materials: PersonMaterials;
  private readonly poses: DataTexture;
  private readonly data = new Float32Array(FILE_BONES * 8);
  private readonly body: Mesh;
  private readonly caster: Mesh;
  private readonly pictures: Texture[];
  /** What the camera sees through; the renderer passes the same object every frame. */
  private view: unknown = null;

  constructor(
    readonly model: PersonModel,
    tints: Tints,
    { skip = 0, detail = 0, anisotropy = 4 } = {},
  ) {
    this.poses = new DataTexture(this.data, FILE_BONES * 2, 1, RGBAFormat, FloatType);
    this.poses.minFilter = this.poses.magFilter = NearestFilter;
    this.pictures = [stack([model.color], skip, anisotropy), stack([model.relief], skip, anisotropy)];
    const u = this.uniforms;
    u.pePoses.value = this.poses;
    [u.peColors.value, u.peReliefs.value] = this.pictures as [Texture, Texture];
    this.setTints(tints);
    this.materials = personMaterials(u, model.bones);
    this.body = new Mesh(model.lods[detail], this.materials.look);
    this.body.receiveShadow = true;
    // Shadows need no eyelashes: a lighter body casts them, and the picture never pays for it.
    this.caster = new Mesh(model.lods[Math.min(model.lods.length - 1, detail + 1)], shadowOnly());
    this.caster.castShadow = true;
    this.caster.customDepthMaterial = this.materials.shadow;
    this.body.name = 'people:body';
    this.caster.name = 'people:body-shadow';
    this.group.add(this.body, this.caster);
    // Through the body's own eyes nothing of it shows most of the time, but its sphere is always around the camera.
    const sight = new Sight(model.lods[detail]!, model.bones);
    const whole = this.body.intersectsFrustum.bind(this.body);
    this.body.intersectsFrustum = (view) => {
      this.view = view; // the body casts nothing, so only the camera asks
      if (this.uniforms.peHeadless.value < 0.5) return whole(view);
      // The planes in the body's frame: a plane moves with the inverse of the matrix that moves points.
      inverse.copy(this.group.matrixWorld).invert();
      (view as Frustum).planes.forEach((p, i) => edges[i]!.copy(p).applyMatrix4(inverse));
      return sight.sees(edges, apexOf(edges, lens), this.data);
    };
    const lit = this.caster.intersectsFrustum.bind(this.caster);
    this.caster.intersectsFrustum = (view) => view !== this.view && lit(view);
    this.group.name = 'people:figure';
    this.group.rotation.order = 'YXZ';
  }

  setTints(t: Tints): void {
    const flat = new Float32Array(16);
    writeTints(flat, 0, 0, t);
    this.uniforms.peSolo.value.forEach((v, i) => v.fromArray(flat, i * 4));
  }

  /** Where the head looks on top of the pose, radians: left and down are positive. */
  look(yaw: number, pitch: number): void {
    const v = this.uniforms.peSolo.value[1]!;
    v.x = yaw;
    v.y = pitch;
  }

  /** 0 open .. 1 shut. */
  set eyelids(shut: number) {
    this.uniforms.peSolo.value[3]!.z = shut;
  }

  /** Not drawn while the camera is inside it. The shadow stays. */
  set shown(on: boolean) {
    this.body.visible = on;
  }

  set headless(on: boolean) {
    this.uniforms.peHeadless.value = on ? 1 : 0;
  }

  /** Take over the bones from the rig, after its last solve(). */
  draw(): void {
    const { rig } = this.model;
    rig.write(this.data, 0);
    const h = B.head! * 3;
    for (let k = 0; k < 3; k++) this.data[k * 8 + 7] = rig.p[h + k]!;
    this.poses.needsUpdate = true;
  }

  dispose(): void {
    this.group.removeFromParent();
    this.poses.dispose();
    this.materials.look.dispose();
    this.materials.shadow.dispose();
    for (const t of this.pictures) t.dispose();
    for (const g of this.model.lods) g.dispose();
  }
}
