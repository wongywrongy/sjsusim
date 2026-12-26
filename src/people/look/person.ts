/** One new person, drawn on their own: one mesh for the picture and a lighter one that throws the shadow. */
import { DataTexture, FloatType, Group, Mesh, NearestFilter, RGBAFormat } from 'three';
import { shadowOnly } from '../../ride/rig';
import type { Motions } from '../motion';
import type { Rig } from '../rig';
import { type LookMaterials, lookMaterials, type LookUniforms, lookUniforms, tint } from './material';
import { Acting } from './motion';
import { type Recipe, WEAR } from './recipe';
import type { Dressed, Wardrobe } from './wardrobe';

export class Person {
  readonly group = new Group();
  readonly rig: Rig;
  readonly acting: Acting;
  readonly body: Mesh;
  readonly caster: Mesh;
  readonly dressed: Dressed;
  private readonly uniforms: LookUniforms = lookUniforms();
  private readonly materials: LookMaterials;
  private readonly data: Float32Array;
  private readonly poses: DataTexture;

  constructor(wardrobe: Wardrobe, readonly recipe: Recipe, motions: Motions, { smooth = true } = {}) {
    this.rig = wardrobe.rig();
    this.acting = new Acting(this.rig, motions, WEAR);
    this.dressed = wardrobe.dress(recipe.pieces);
    const bones = this.rig.fileBone.length;
    this.data = new Float32Array(bones * 8);
    this.poses = new DataTexture(this.data, bones * 2, 1, RGBAFormat, FloatType);
    this.poses.minFilter = this.poses.magFilter = NearestFilter;
    const u = this.uniforms;
    u.liPoses.value = this.poses;
    u.liColors.value = wardrobe.colors;
    u.liReliefs.value = wardrobe.reliefs;
    u.liWeaves.value = wardrobe.weaves;
    const t = u.liTints.value;
    t[0]!.fromArray(recipe.skin);
    [recipe.top, recipe.bottom, recipe.bag, recipe.hair].forEach((c, i) => tint(t[i + 1]!, c));
    this.materials = lookMaterials(u, wardrobe.blink, smooth);
    this.body = new Mesh(this.dressed.lods[0], this.materials.look);
    this.body.receiveShadow = true;
    this.caster = new Mesh(this.dressed.casters[0], shadowOnly());
    this.caster.castShadow = true;
    this.caster.customDepthMaterial = this.materials.shadow;
    this.body.name = 'people:next';
    this.caster.name = 'people:next-shadow';
    this.group.name = 'people:person';
    this.group.add(this.body, this.caster);
  }

  /** 0 finest .. 3. */
  set version(k: number) {
    this.body.geometry = this.dressed.lods[k]!;
    this.caster.geometry = this.dressed.casters[k < 2 ? 0 : 1];
  }
  /** 0 open .. 1 shut. */
  set eyelids(shut: number) {
    this.uniforms.liShut.value = shut;
  }

  /** `yaw`, `pitch`: where the head looks on top of the motion, radians, left and down are positive. */
  act(clip: string, round: number, seconds: number, yaw = 0, pitch = 0): void {
    this.acting.play(clip, round, seconds);
    this.acting.look(yaw, pitch);
    this.rig.write(this.data, 0);
    this.poses.needsUpdate = true;
  }

  dispose(): void {
    this.group.removeFromParent();
    this.poses.dispose();
    this.materials.look.dispose();
    this.materials.shadow.dispose();
    for (const g of [...this.dressed.lods, ...this.dressed.casters]) g.dispose();
  }
}
