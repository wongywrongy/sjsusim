/** One body drawn on its own, with a pose that is new every frame: the player, later the other players too. */
import { DataTexture, FloatType, Group, Mesh, NearestFilter, RGBAFormat, type Texture } from 'three';
import { stack, type PersonModel } from './assets';
import { FILE_BONES, type PersonMaterials, type PersonUniforms, type Tints, personMaterials, personUniforms, writeTints } from './material';
import { B } from './bones';
import { shadowOnly } from '../ride/rig';

export class Figure {
  readonly group = new Group();
  private readonly uniforms: PersonUniforms = personUniforms();
  private readonly materials: PersonMaterials;
  private readonly poses: DataTexture;
  private readonly data = new Float32Array(FILE_BONES * 8);
  private readonly body: Mesh;
  private readonly caster: Mesh;
  private readonly pictures: Texture[];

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
