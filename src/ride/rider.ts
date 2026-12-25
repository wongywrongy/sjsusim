/**
 * The rider's shadow. A bike whose shadow has nobody on it looks broken, and there is no body model yet, so this is a
 * dozen stretched shapes that only shadow maps see: hands on the grips, feet on the turning pedals. One draw per shadow
 * map, about 1,000 triangles. A body model that casts its own shadow replaces it: createRideSystem({ riderShadow: false }).
 */
import { DynamicDrawUsage, InstancedMesh, LatheGeometry, Matrix4, Quaternion, Sphere, Vector2, Vector3 } from 'three';
import { type BikeRig, shadowOnly } from './rig';

const Y = new Vector3(0, 1, 0);

/** Bike frame at rest: x right, y up, -z forward. Meters. */
const HIP = new Vector3(0.09, 0.99, -0.25);
const SHOULDER = new Vector3(0.18, 1.43, -0.37);
const GRIP = new Vector3(0.31, 1.18, -0.75);
const THIGH = 0.45;
const SHIN = 0.45;
const UPPER_ARM = 0.29;
const FOREARM = 0.29;

/** Third corner of a triangle with sides a and b on the base from p to q, on the side of `bend`. Straight if too short. */
export function joint(p: Vector3, q: Vector3, a: number, b: number, bend: Vector3, out: Vector3): Vector3 {
  const u = q.clone().sub(p);
  const d = Math.max(1e-6, Math.min(u.length(), (a + b) * 0.999));
  u.normalize();
  const along = (a * a - b * b + d * d) / (2 * d);
  const off = Math.sqrt(Math.max(0, a * a - along * along));
  const w = bend.clone().addScaledVector(u, -bend.dot(u)).normalize();
  return out.copy(p).addScaledVector(u, along).addScaledVector(w, off);
}

export class RiderShadow {
  readonly mesh: InstancedMesh;
  private readonly hands: [Vector3, Vector3];
  private readonly feet: [Vector3, Vector3];
  private n = 0;

  constructor(private readonly rig: BikeRig) {
    // One unit long along +Y, radius 1 in the middle, round at the ends.
    const profile = [0, 0.75, 1, 1, 0.75, 0].map((r, i) => new Vector2(r, [0, 0.05, 0.22, 0.78, 0.95, 1][i]));
    this.mesh = new InstancedMesh(new LatheGeometry(profile, 8), shadowOnly(), 13);
    this.mesh.name = 'ride:rider-shadow';
    this.mesh.instanceMatrix.setUsage(DynamicDrawUsage);
    this.mesh.castShadow = true;
    this.mesh.boundingSphere = new Sphere(new Vector3(0, 1, -0.45), 1.15);
    this.hands = [rig.onPart('front', -GRIP.x, GRIP.y, GRIP.z), rig.onPart('front', GRIP.x, GRIP.y, GRIP.z)];
    this.feet = [new Vector3(), new Vector3()];
    rig.group.add(this.mesh);
  }

  /** After rig.draw(). */
  draw(visible: boolean): void {
    this.mesh.visible = visible;
    if (!visible) return;
    this.n = 0;
    this.limb(new Vector3(0, 0.88, -0.24), new Vector3(0, 1.52, -0.38), 0.175, 0.12); // body
    this.limb(new Vector3(-0.21, 1.42, -0.37), new Vector3(0.21, 1.42, -0.37), 0.075, 0.085); // shoulders
    this.limb(new Vector3(0, 1.5, -0.4), new Vector3(0, 1.81, -0.45), 0.095, 0.12); // head and helmet
    for (const side of [0, 1] as const) {
      const s = side === 0 ? -1 : 1;
      const at = (v: Vector3) => new Vector3(s * v.x, v.y, v.z);
      const hand = this.rig.partAt('front', this.hands[side], new Vector3());
      const shoulder = at(SHOULDER);
      const elbow = joint(shoulder, hand, UPPER_ARM, FOREARM, new Vector3(s * 0.7, -1, 0.2), new Vector3());
      this.limb(shoulder, elbow, 0.05);
      this.limb(elbow, hand, 0.04);

      const pedal = this.rig.partAt(side === 0 ? 'pedalL' : 'pedalR', this.feet[side], new Vector3());
      const ankle = pedal.clone().add(new Vector3(0, 0.1, 0.07));
      const hip = at(HIP);
      const knee = joint(hip, ankle, THIGH, SHIN, new Vector3(0, 0.3, -1), new Vector3());
      this.limb(hip, knee, 0.085);
      this.limb(knee, ankle, 0.058);
      this.limb(ankle.add(new Vector3(0, -0.05, 0.05)), pedal.add(new Vector3(0, 0.03, -0.12)), 0.045);
    }
    this.mesh.count = this.n;
    this.mesh.instanceMatrix.needsUpdate = true;
  }

  private limb(a: Vector3, b: Vector3, rx: number, rz = rx): void {
    const d = b.clone().sub(a);
    const len = d.length();
    this.mesh.setMatrixAt(this.n++, new Matrix4().compose(a, new Quaternion().setFromUnitVectors(Y, d.normalize()), new Vector3(rx, len, rz)));
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.dispose();
  }
}
