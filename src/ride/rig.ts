/**
 * Draws one bike from a BikePose. It knows nothing about players, keys or the camera, so ten bikes are ten rigs that
 * share one BikeModel (geometry, textures, programs).
 *
 *   const model = await loadBike(app);
 *   const rig = new BikeRig(model);   scene.add(rig.group);
 *   rig.draw(pose, view);             every frame
 *
 * Main pass: one draw for the bike, one empty one for its shadow caster, and at speed one for the blurred spokes.
 */
import {
  Bone, BufferAttribute, BufferGeometry, DetachedBindMode, DoubleSide, Euler, Group, InstancedMesh, Matrix4, type Material, MeshBasicMaterial, MeshLambertMaterial, type MeshStandardMaterial, NeverDepth, Object3D,
  Quaternion, Skeleton, SkinnedMesh, Sphere, Vector3,
} from 'three';
import type { AppContext } from '../app/context';
import { type BikePose, smooth } from './pose';
import { RIDE } from './tuning';

const L = RIDE.wheelbase;
const R = RIDE.wheelRadius;
const FILES = { full: 'models/ride/bike.glb', light: 'models/ride/bike_lod1.glb' };
const Y = new Vector3(0, 1, 0);
const clamp = (v: number, lo: number, hi: number) => (v < lo ? lo : v > hi ? hi : v);

/** Brake lever travel, radians. */
const SQUEEZE = 0.28;
/** Full model up to here, then the light one, then nothing. Meters from the camera. */
const NEAR = 28;
const FAR = 260;
/** Spokes become a blur between these speeds, m/s. */
const BLUR = [3.4, 5.2] as const;

// ---------- the model ----------

interface Look {
  geometry: BufferGeometry;
  material: MeshStandardMaterial;
}

/** One loaded bike, shared by every rig. */
export interface BikeModel {
  full: Look;
  light: Look | null;
  /** The bones at rest, to be copied, their order in the skin and the way back to the bike's frame. */
  frame: Bone;
  order: string[];
  inverses: Matrix4[];
  /** Full turn of the kickstand and of the needle in radians, and the speed at the end of the dial in m/s. */
  kickstandOpen: number;
  needleSweep: number;
  needleSpeed: number;
}

function readModel(scene: Object3D): { look: Look; skeleton: Skeleton; frame: Bone; extras: Record<string, unknown> } {
  let skin: SkinnedMesh | null = null;
  scene.traverse((o) => {
    if ((o as SkinnedMesh).isSkinnedMesh) skin = o as SkinnedMesh;
  });
  const found = skin as SkinnedMesh | null;
  const frame = found?.skeleton.bones.find((b) => b.name === 'frame');
  if (!found || !frame?.parent) throw new Error('the bike model has no skinned mesh with a "frame" bone');
  return { look: { geometry: found.geometry, material: found.material as MeshStandardMaterial }, skeleton: found.skeleton, frame, extras: frame.parent.userData };
}

export async function loadBike(app: AppContext): Promise<BikeModel> {
  const { parseGLB } = await import('../app/gltf');
  const load = async (path: string) => readModel(await parseGLB(await app.assets.buffer(path), app.renderer, ''));
  const light = app.assets.has(FILES.light)
    ? load(FILES.light).catch((e: unknown) => {
        console.warn('[ride] the light bike model could not be used:', e);
        return null;
      })
    : null;
  const full = await load(FILES.full);
  if (full.look.material.map) full.look.material.map.anisotropy = app.settings.anisotropy;
  const extra = (key: string, otherwise: number) => (typeof full.extras[key] === 'number' ? full.extras[key] : otherwise);
  full.frame.removeFromParent();
  return {
    full: full.look,
    light: (await light)?.look ?? null,
    frame: full.frame,
    order: full.skeleton.bones.map((b) => b.name),
    inverses: full.skeleton.boneInverses,
    kickstandOpen: extra('kickstandOpen', 1.44),
    needleSweep: extra('needleSweep', 4.36),
    needleSpeed: extra('needleMph', 30) * 0.44704,
  };
}

/** Free what the rigs share. After the last one is gone. */
export function disposeBike(model: BikeModel): void {
  for (const look of [model.full, model.light]) {
    if (!look) continue;
    const m = look.material;
    for (const t of new Set([m.map, m.normalMap, m.roughnessMap, m.metalnessMap, m.aoMap, m.emissiveMap])) t?.dispose();
    m.dispose();
    look.geometry.dispose();
  }
}

// ---------- shared odds and ends ----------

let casterOnly: MeshBasicMaterial | null = null;

/** For meshes that only shadow maps should see: in the picture every pixel is refused before it costs anything. */
export function shadowOnly(): Material {
  casterOnly ??= new MeshBasicMaterial({ colorWrite: false, depthWrite: false, depthFunc: NeverDepth });
  return casterOnly;
}

let ring: BufferGeometry | null = null;

/**
 * Spokes too fast to see: a flat ring, denser toward the hub, with 18 soft streaks. Twice as dense as 36 spokes of 2 mm
 * really are, because the true blur looks like a wheel without spokes. Its axis is +Y, like the wheel bones'.
 */
function spokeRing(): BufferGeometry {
  if (ring) return ring;
  const radii = [0.03, 0.05, 0.09, 0.16, 0.24, 0.302];
  const n = 36;
  const position: number[] = [];
  const normal: number[] = [];
  const color: number[] = [];
  const index: number[] = [];
  radii.forEach((r, k) => {
    for (let i = 0; i < n; i++) {
      const a = (i / n) * 2 * Math.PI;
      position.push(Math.cos(a) * r, 0, Math.sin(a) * r);
      normal.push(0, 1, 0);
      color.push(0.62, 0.63, 0.65, Math.min(0.42, 0.028 / r) * (i % 2 ? 0.5 : 1.5));
      if (k === 0) continue;
      const j = (i + 1) % n;
      const p = (k - 1) * n;
      const q = k * n;
      index.push(p + i, q + j, q + i, p + i, p + j, q + j);
    }
  });
  ring = new BufferGeometry();
  ring.setAttribute('position', new BufferAttribute(new Float32Array(position), 3));
  ring.setAttribute('normal', new BufferAttribute(new Float32Array(normal), 3));
  ring.setAttribute('color', new BufferAttribute(new Float32Array(color), 4));
  ring.setIndex(index);
  return ring;
}

// ---------- one bike ----------

export interface RigView {
  /** Meters from the camera. */
  distance: number;
  /** Seen from its own saddle, which would be in the way. */
  own: boolean;
  /** 0 off .. 1 on: headlight, tail light, dial. */
  lamps: number;
  /** Does the scene have reflections? Without them polished metal would be black. */
  reflections: boolean;
}

interface Joint {
  bone: Bone;
  rest: Quaternion;
}

const spin = new Quaternion();
const euler = new Euler(0, 0, 0, 'YXZ');

export class BikeRig {
  /** Put this in the scene. draw() decides where it stands. */
  readonly group = new Group();
  /** The bones live outside the scene, at the origin, so their matrices stay small numbers wherever the bike is. */
  private readonly root = new Object3D();
  private readonly joints = new Map<string, Joint>();
  private readonly full: SkinnedMesh;
  private readonly light: SkinnedMesh | null;
  /** This rig's own materials: another bike may have its lamps off. The textures are shared. */
  private readonly materials: { full: MeshStandardMaterial; light: MeshStandardMaterial | null; spokes: MeshLambertMaterial };
  private readonly spokes: InstancedMesh;

  constructor(private readonly model: BikeModel) {
    this.group.name = 'ride:bike';
    const frame = model.frame.clone(true);
    this.root.add(frame);
    frame.traverse((o) => {
      if (o instanceof Bone) this.joints.set(o.name, { bone: o, rest: o.quaternion.clone() });
    });
    const skeleton = new Skeleton(
      model.order.map((name) => this.joint(name).bone),
      model.inverses,
    );
    this.materials = {
      full: model.full.material.clone(),
      light: model.light?.material.clone() ?? null,
      spokes: new MeshLambertMaterial({ vertexColors: true, transparent: true, depthWrite: false, side: DoubleSide }),
    };
    const skin = (name: string, geometry: BufferGeometry, material: Material): SkinnedMesh => {
      const m = new SkinnedMesh(geometry, material);
      m.name = name;
      m.bindMode = DetachedBindMode;
      m.bind(skeleton, new Matrix4());
      m.boundingSphere = new Sphere(new Vector3(0, 0.62, -L / 2), 1.15);
      m.receiveShadow = true;
      this.group.add(m);
      return m;
    };
    this.full = skin('ride:bike-full', model.full.geometry, this.materials.full);
    this.light = model.light ? skin('ride:bike-light', model.light.geometry, shadowOnly()) : null;
    (this.light ?? this.full).castShadow = true;

    this.spokes = new InstancedMesh(spokeRing(), this.materials.spokes, 2);
    this.spokes.name = 'ride:spokes';
    this.spokes.boundingSphere = new Sphere(new Vector3(0, R, -L / 2), L / 2 + R);
    this.spokes.visible = false;
    this.group.add(this.spokes);
  }

  private joint(name: string): Joint {
    const j = this.joints.get(name);
    if (!j) throw new Error(`the bike model has no bone "${name}"`);
    return j;
  }

  /** Turn a part about its own axis, away from how it was modelled. */
  private turn(name: string, angle: number): void {
    const j = this.joint(name);
    j.bone.quaternion.copy(j.rest).multiply(spin.setFromAxisAngle(Y, angle));
  }

  /** A point of the bike at rest (x right, y up, -z forward), in the frame of the bone that carries it. */
  onPart(bone: string, x: number, y: number, z: number): Vector3 {
    return new Vector3(x, y, z).applyMatrix4(this.model.inverses[this.model.order.indexOf(bone)]!);
  }

  /** Where that point is now, in the frame of the bike. After draw(). */
  partAt(bone: string, local: Vector3, out: Vector3): Vector3 {
    return out.copy(local).applyMatrix4(this.joint(bone).bone.matrixWorld);
  }

  draw(p: BikePose, view: RigView): void {
    this.group.visible = view.distance < FAR;
    if (!this.group.visible) return;

    // The rear wheel turns about its axle, so its lowest point stays on the ground when the bike points up or down. The
    // simulation keeps the axles a wheelbase apart on the map; a stiff frame is shorter there on a slope, and both ends
    // share the difference.
    const climb = Math.asin(clamp((p.frontY - p.rearY) / L, -0.9, 0.9));
    const ahead = R * Math.sin(climb) + (L * (1 - Math.cos(climb))) / 2;
    this.group.position.set(p.x + Math.sin(p.heading) * ahead, p.rearY + R * (1 - Math.cos(climb)), p.z - Math.cos(p.heading) * ahead);
    this.group.quaternion.setFromEuler(euler.set(climb, -p.heading, -p.lean));

    const wheel = (p.rolled / R) % (2 * Math.PI);
    this.turn('front', p.steer);
    this.turn('wheelF', wheel);
    this.turn('wheelR', wheel);
    this.turn('crank', p.crank);
    this.turn('pedalL', -p.crank);
    this.turn('pedalR', -p.crank);
    this.turn('leverL', p.brake * SQUEEZE);
    this.turn('leverR', p.brake * SQUEEZE);
    this.turn('kickstand', p.kickstand * this.model.kickstandOpen);
    this.turn('needle', clamp(Math.abs(p.speed) / this.model.needleSpeed, 0, 1.02) * this.model.needleSweep);
    const blur = smooth(BLUR[0], BLUR[1], Math.abs(p.speed));
    this.joint('spokesF').bone.scale.setScalar(blur < 1 ? 1 : 0);
    this.joint('spokesR').bone.scale.setScalar(blur < 1 ? 1 : 0);
    this.joint('saddle').bone.scale.setScalar(view.own ? 0 : 1);
    this.root.updateMatrixWorld(true);

    const near = view.distance < NEAR || !this.light;
    this.full.visible = near;
    if (this.light) this.light.material = near ? shadowOnly() : this.materials.light!;
    this.spokes.visible = near && blur > 0;
    if (this.spokes.visible) {
      this.spokes.setMatrixAt(0, this.joint('wheelF').bone.matrixWorld);
      this.spokes.setMatrixAt(1, this.joint('wheelR').bone.matrixWorld);
      this.spokes.instanceMatrix.needsUpdate = true;
      this.materials.spokes.opacity = blur;
    }
    for (const m of [this.materials.full, this.materials.light]) {
      if (!m) continue;
      m.emissiveIntensity = 1.6 * view.lamps;
      m.metalness = view.reflections ? 1 : 0.35;
    }
  }

  dispose(): void {
    this.group.removeFromParent();
    this.full.skeleton.dispose();
    this.spokes.dispose();
    this.materials.full.dispose();
    this.materials.light?.dispose();
    this.materials.spokes.dispose();
  }
}
