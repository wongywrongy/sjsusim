/**
 * From BodyState to where every bone of the player's body is. The gaits come from the clips; everything that depends on
 * the world (ground under each foot, a door, a lamp, the bike) is reached for with two-bone limbs.
 * Body space: feet at the origin, +z forward, +x left. World heading h: forward is (sin h, 0, -cos h).
 */
import { ARMS, type Motions, type Pose, copyPose, mix, newPose, sample } from '../motion';
import { B } from '../bones';
import { type Arr, axis, mul } from '../quat';
import type { Rig } from '../rig';
import { BAR, FLAT, RELAXED, curl, handFrame } from '../hands';
import { type BodyState, GAITS, gaitAt } from './state';

type P3 = [number, number, number];

/** Where the bike wants the rider, in body space of the bike: see `riderFrame` in ../player/bike.ts. */
export interface BikeHold {
  hips: P3;
  grips: { l: P3; r: P3 };
  pedals: { l: P3; r: P3 };
  /** Radians the pedals point down at the toes. */
  toe: number;
  /** Lean of the back, radians from upright. Negative: seen from the saddle. */
  bent: number;
}

export interface PoseView {
  /** Radians: where the player looks, relative to the body, and up. */
  yaw: number;
  pitch: number;
  /** Seen through the body's own eyes. */
  own: boolean;
  /** Height of the floor at a point of the world, near the body. */
  floor(x: number, z: number): number;
  /** The body in the world. */
  x: number;
  y: number;
  z: number;
  bike: BikeHold | null;
}

const spin = new Float64Array(4);
const ease = (dt: number, time: number) => 1 - Math.exp(-dt / time);
const smooth = (t: number) => t * t * (3 - 2 * t);

export class BodyPoser {
  readonly pose = newPose();
  private readonly a = newPose();
  private readonly b = newPose();
  private readonly ride = newPose();
  /** Ground under each foot against the ground under the body, eased, and how far the hips give way to it. */
  private readonly under = { l: 0, r: 0 };
  private sink = 0;

  constructor(
    private readonly motions: Motions,
    readonly rig: Rig,
  ) {}

  /** Turn a bone about its own axes: spine, neck and hips stand like the world at rest, so this reads as left/right and nodding. */
  private bend(pose: Pose, bone: string, x: number, y: number, z: number, angle: number): void {
    const i = B[bone]! * 4;
    axis(spin, 0, x, y, z, angle);
    mul(pose.q as Arr, i, pose.q as Arr, i, spin, 0);
  }

  private legs(b: BodyState): void {
    const { pose, a, motions } = this;
    const c = (n: string) => motions.clip(n);
    sample(pose, c('idle'), b.age / c('idle').seconds);
    const moving = smooth(Math.max(0, Math.min(1, (b.speed - 0.12) / 0.9)));
    if (moving > 0) {
      const { i, t } = gaitAt(b.speed);
      const [p, q] = [c(GAITS[i]!.clip), c(GAITS[i + 1]!.clip)];
      sample(a, p, b.round + p.plant);
      if (t > 0) mix(a, a, sample(this.b, q, b.round + q.plant), t);
      mix(pose, pose, a, moving);
    } else if (b.turning > 0.01) {
      const w = c('walk_easy');
      mix(pose, pose, sample(a, w, b.round + w.plant), 0.35 * b.turning);
    }
    if (b.air > 0) {
      const j = c('jump_air');
      mix(pose, pose, sample(a, j, 0.1 + b.air * 0.5), smooth(Math.min(1, b.air / 0.22)) * 0.85);
    }
  }

  private afoot(b: BodyState, v: PoseView, dt: number): void {
    const { pose, rig } = this;
    this.legs(b);
    // Legs that go sideways turn the hips; the back turns the chest to the front again.
    if (Math.abs(b.lead) > 1e-3) {
      const i = B.pelvis! * 4;
      axis(spin, 0, 0, 1, 0, -b.lead);
      mul(pose.q as Arr, i, spin, 0, pose.q as Arr, i);
      for (const n of ['spine_01', 'spine_02', 'spine_03']) this.bend(pose, n, 0, 1, 0, b.lead / 3);
    }
    // Knees give way after a landing, more after a long fall.
    const soft = b.landed < 0.6 ? Math.min(0.2, 0.03 + 0.022 * b.impact) * Math.sin(Math.PI * Math.min(1, b.landed / 0.42)) * (b.landed < 0.42 ? 1 : 0) : 0;
    rig.solve(pose);

    // Each foot stands on the ground that is under it: stairs, curbs, slopes.
    const theta = Math.PI - b.heading;
    const [sin, cos] = [Math.sin(theta), Math.cos(theta)];
    const feet = { l: rig.at('foot_l'), r: rig.at('foot_r') };
    const toes = { l: rig.at('ball_l'), r: rig.at('ball_r') };
    const inAir = b.air > 0;
    for (const s of ['l', 'r'] as const) {
      const [x, , z] = [(feet[s][0] + toes[s][0]) / 2, 0, (feet[s][2] + toes[s][2]) / 2];
      const g = inAir ? 0 : v.floor(v.x + x * cos + z * sin, v.z - x * sin + z * cos) - v.y;
      const to = Math.abs(g) > 0.5 ? 0 : g;
      this.under[s] += (to - this.under[s]) * ease(dt, inAir ? 0.12 : 0.045);
    }
    this.sink += (Math.min(0, this.under.l, this.under.r) - this.sink) * ease(dt, 0.07);
    const drop = this.sink - soft;
    const needed = Math.abs(this.under.l) > 0.004 || Math.abs(this.under.r) > 0.004 || drop < -0.004;
    if (needed) {
      pose.hips[1] = pose.hips[1]! + drop / rig.leg;
      rig.solve(pose);
      for (const s of ['l', 'r'] as const) rig.reach(pose, `foot_${s}`, feet[s][0], feet[s][1] + this.under[s], feet[s][2]);
    }
  }

  private arms(b: BodyState, v: PoseView): void {
    const { pose, rig } = this;
    if (v.own) {
      // Running, the hands come up far enough to be seen at the lower edge of the view.
      const up = smooth(Math.max(0, Math.min(1, (b.speed - 2.6) / 2.6)));
      if (up > 0) {
        rig.solve(pose);
        for (const s of ['l', 'r'] as const) {
          const [x, y, z] = rig.at(`hand_${s}`);
          // Most at the front of the swing, nothing behind the back.
          const front = up * Math.max(0, Math.min(1, (z + 0.12) / 0.3));
          rig.reach(pose, `hand_${s}`, x + (s === 'l' ? 0.03 : -0.03) * front, y + 0.13 * front, z + 0.17 * front);
        }
      }
    }
    const h = b.hand;
    if (!h || h.amount <= 0) return;
    const t = smooth(h.amount);
    rig.solve(pose);
    const theta = Math.PI - b.heading;
    const [dx, dy, dz] = [h.x - v.x, h.y - v.y, h.z - v.z];
    let to: P3 = [dx * Math.cos(theta) - dz * Math.sin(theta), dy, dx * Math.sin(theta) + dz * Math.cos(theta)];
    const top = rig.at(`upperarm_${h.side}`);
    const d: P3 = [to[0] - top[0], to[1] - top[1], to[2] - top[2]];
    const far = Math.hypot(...d);
    // Farther than the arm is long: point at it, elbow not quite straight.
    const long = h.use === 'lamp' ? 0.5 : 0.52;
    if (far > long) to = [top[0] + (d[0] / far) * long, top[1] + (d[1] / far) * long, top[2] + (d[2] / far) * long];
    const out = h.side === 'l' ? 1 : -1;
    rig.reach(pose, `hand_${h.side}`, to[0], to[1], to[2], t, [out * 0.55, -1, -0.25]);
    rig.solve(pose);
    if (h.use === 'door') {
      // Palm against the leaf, fingers up.
      rig.aim(pose, `hand_${h.side}`, handFrame([0, 0.92, 0.4], [-out, 0, 0.1]), t);
      curl(pose, h.side, FLAT, t);
    } else {
      rig.aim(pose, `hand_${h.side}`, handFrame([d[0] / far, d[1] / far, d[2] / far], [-out * 0.35, 1, 0]), t);
      curl(pose, h.side, RELAXED, t);
    }
  }

  private saddle(b: BodyState, k: BikeHold): Pose {
    const { rig, motions } = this;
    const pose = this.ride;
    const idle = motions.clip('idle');
    sample(pose, idle, 0);
    // The hips stand straight here; the clip's weight shift and arm swing have no place on a bike.
    for (let i = 0; i < 4; i++) pose.q[B.pelvis! * 4 + i] = i === 3 ? 1 : 0;
    for (const n of ['spine_01', 'spine_02', 'spine_03', 'neck_01', 'head']) for (let i = 0; i < 4; i++) pose.q[B[n]! * 4 + i] = i === 3 ? 1 : 0;
    const joint = (rig.rest[B.thigh_l! * 3 + 1]! + rig.rest[B.thigh_r! * 3 + 1]!) / 2;
    const jz = (rig.rest[B.thigh_l! * 3 + 2]! + rig.rest[B.thigh_r! * 3 + 2]!) / 2;
    pose.hips[0] = 0;
    pose.hips[1] = (k.hips[1] - joint) / rig.leg;
    pose.hips[2] = (k.hips[2] - jz) / rig.leg;
    this.bend(pose, 'pelvis', 1, 0, 0, k.bent * 0.4);
    this.bend(pose, 'spine_01', 1, 0, 0, k.bent * 0.2);
    this.bend(pose, 'spine_02', 1, 0, 0, k.bent * 0.2);
    this.bend(pose, 'spine_03', 1, 0, 0, k.bent * 0.2);
    this.bend(pose, 'neck_01', 1, 0, 0, -k.bent * 0.35);
    this.bend(pose, 'head', 1, 0, 0, -k.bent * 0.4);
    rig.solve(pose);
    for (const s of ['l', 'r'] as const) {
      const out = s === 'l' ? 1 : -1;
      const [px, py, pz] = k.pedals[s];
      // The ball of the foot is on the pedal, the heel behind it and higher when the toes point down.
      const sole = 0.075;
      const back = 0.125;
      rig.reach(pose, `foot_${s}`, px, py + sole + back * Math.sin(k.toe) + 0.02, pz - back * Math.cos(k.toe), 1, [out * 0.12, 0.35, 1]);
      const [gx, gy, gz] = k.grips[s];
      // The wrist is a hand's width behind the grip.
      const wrist: P3 = [gx + out * 0.012, gy + 0.045, gz - 0.085];
      const top = rig.at(`upperarm_${s}`);
      const span = Math.hypot(wrist[0] - top[0], wrist[1] - top[1], wrist[2] - top[2]);
      const [e, w] = [B[`lowerarm_${s}`]!, B[`hand_${s}`]!];
      const arm = (i: number, j: number) => Math.hypot(rig.rest[i * 3]! - rig.rest[j * 3]!, rig.rest[i * 3 + 1]! - rig.rest[j * 3 + 1]!, rig.rest[i * 3 + 2]! - rig.rest[j * 3 + 2]!);
      const own = arm(e, B[`upperarm_${s}`]!) + arm(w, e);
      const more = Math.max(0, Math.min(0.42, span / 0.985 - own));
      // The upper arm is nearly out of the picture: it takes most of what is missing.
      rig.stretch[e] = 1 + (more * 0.68) / arm(e, B[`upperarm_${s}`]!);
      rig.stretch[w] = 1 + (more * 0.32) / arm(w, e);
      if (more > 0) rig.solve(pose);
      rig.reach(pose, `hand_${s}`, wrist[0], wrist[1], wrist[2], 1, [out * 0.7, -1, -0.2]);
      curl(pose, s, BAR);
    }
    rig.solve(pose);
    for (const s of ['l', 'r'] as const) {
      const out = s === 'l' ? 1 : -1;
      rig.aim(pose, `hand_${s}`, handFrame([0, -0.35, 1], [-out, 0.05, 0]));
      axis(spin, 0, 1, 0, 0, k.toe);
      rig.aim(pose, `foot_${s}`, [...spin]);
      rig.aim(pose, `ball_${s}`, [...spin]);
    }
    void b;
    return pose;
  }

  /** Leaves the rig solved: draw it straight after. */
  update(b: BodyState, v: PoseView, dt: number): Rig {
    const { rig, pose } = this;
    rig.stretch.fill(1);
    const r = v.bike ? smooth(b.riding) : 0;
    if (r < 1) {
      this.afoot(b, v, dt);
      this.arms(b, v);
    }
    if (r > 0) {
      this.saddle(b, v.bike!);
      if (r < 1) {
        const long = rig.stretch.slice();
        mix(pose, pose, this.ride, r);
        // Half way up, one leg swings over the frame.
        rig.stretch.set(long.map((x) => 1 + (x - 1) * r));
        rig.solve(pose);
        axis(spin, 0, 0, 0, 1, -0.7 * Math.sin(Math.PI * r));
        rig.turn(pose, 'thigh_r', [...spin]);
      } else copyPose(pose, this.ride);
    }
    void ARMS;
    return rig.solve(pose);
  }
}
