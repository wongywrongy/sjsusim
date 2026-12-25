/**
 * One body: turns a pose into where every bone is, lets hands and feet reach for a point, and writes what the graphics
 * card needs. Body space: feet at the origin, +y up, +z the way they face, +x their left. No three.js.
 */
import { B, BONES, COUNT, PARENT, type RestJoints, legOf, restFrames } from './bones';
import type { Pose } from './motion';
import { type Arr, between, mul, mulInv, normalize, rotate } from './quat';

/** Numbers per bone in the texture: a turn (4), then where that turn puts the origin (3), and one spare. */
export const TEXELS = 2;

export interface JointFile {
  name: string;
  parent: number;
  head: [number, number, number];
  tail: [number, number, number];
}

const t1 = new Float64Array(4), t2 = new Float64Array(4), t3 = new Float64Array(4), v = new Float64Array(3);

export class Rig {
  readonly joints: RestJoints;
  /** Hip joints above the ground at rest, meters. */
  readonly leg: number;
  /** Eyes above the ground at rest. */
  readonly eye: number;
  readonly rest = new Float32Array(COUNT * 3);
  private readonly frames: Float32Array;
  /** After solve(): the frame of every bone in body space, and its joint. */
  readonly c = new Float64Array(COUNT * 4);
  readonly p = new Float64Array(COUNT * 3);
  private readonly d = new Float64Array(COUNT * 4);
  /** How much longer than modeled the way from the bone above to this one is. 1 except for arms that have to reach the bars. */
  readonly stretch = new Float32Array(COUNT).fill(1);
  /** glTF bone numbers of the model, in the order of BONES. */
  readonly fileBone: Uint8Array;

  constructor(file: readonly JointFile[]) {
    this.joints = Object.fromEntries(file.map((j) => [j.name, { head: j.head, tail: j.tail }]));
    this.frames = restFrames(this.joints);
    this.leg = legOf(this.joints);
    BONES.forEach((n, i) => this.rest.set(this.joints[n]!.head, i * 3));
    const head = this.joints.head!;
    this.eye = head.head[1] + (head.tail[1] - head.head[1]) * 0.42;
    // A model bone that is not in the shared skeleton (Root) moves with the hips.
    this.fileBone = Uint8Array.from(file, (j) => Math.max(0, BONES.indexOf(j.name)));
  }

  /** Forward: from the pose to every joint. */
  solve(pose: Pose): this {
    const { c, d, p, rest, frames } = this;
    for (let i = 0; i < COUNT; i++) {
      const up = PARENT[i]!;
      if (up < 0) {
        for (let k = 0; k < 4; k++) c[i * 4 + k] = pose.q[i * 4 + k]!;
        for (let k = 0; k < 3; k++) p[i * 3 + k] = rest[i * 3 + k]! + pose.hips[k]! * this.leg;
      } else {
        mul(c, i * 4, c, up * 4, pose.q as Arr, i * 4);
        const long = this.stretch[i]!;
        rotate(v, 0, d, up * 4, rest[i * 3]! - rest[up * 3]!, rest[i * 3 + 1]! - rest[up * 3 + 1]!, rest[i * 3 + 2]! - rest[up * 3 + 2]!);
        for (let k = 0; k < 3; k++) p[i * 3 + k] = p[up * 3 + k]! + v[k]! * long;
      }
      // Turn since rest: the frame now, times the frame at rest backward.
      t1[0] = -frames[i * 4]!;
      t1[1] = -frames[i * 4 + 1]!;
      t1[2] = -frames[i * 4 + 2]!;
      t1[3] = frames[i * 4 + 3]!;
      mul(d, i * 4, c, i * 4, t1, 0);
      normalize(d, i * 4);
    }
    return this;
  }

  /**
   * Bend a limb so that its end sits at a point. Changes the pose; solve() again afterwards (or let `reach` be the last
   * and call solve once). `pull` (body space) is where the knee or elbow should go; without it, it bends as it did.
   * `amount` 0 to 1 moves only part of the way.
   */
  reach(pose: Pose, end: 'hand_l' | 'hand_r' | 'foot_l' | 'foot_r', x: number, y: number, z: number, amount = 1, pull?: readonly [number, number, number]): void {
    const { p, c } = this;
    const e = B[end]!, mid = PARENT[e]!, top = PARENT[mid]!;
    const A = [p[top * 3]!, p[top * 3 + 1]!, p[top * 3 + 2]!] as const;
    const M = [p[mid * 3]!, p[mid * 3 + 1]!, p[mid * 3 + 2]!] as const;
    const E = [p[e * 3]!, p[e * 3 + 1]!, p[e * 3 + 2]!] as const;
    const T = [E[0] + (x - E[0]) * amount, E[1] + (y - E[1]) * amount, E[2] + (z - E[2]) * amount] as const;
    const l1 = Math.hypot(M[0] - A[0], M[1] - A[1], M[2] - A[2]), l2 = Math.hypot(E[0] - M[0], E[1] - M[1], E[2] - M[2]);
    let [dx, dy, dz] = [T[0] - A[0], T[1] - A[1], T[2] - A[2]];
    const far = Math.hypot(dx, dy, dz) || 1e-6;
    const dist = Math.max(Math.abs(l1 - l2) + 1e-3, Math.min((l1 + l2) * 0.9985, far));
    dx /= far, dy /= far, dz /= far;
    const along = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist);
    const out = Math.sqrt(Math.max(0, l1 * l1 - along * along));
    let [bx, by, bz] = pull ? [pull[0], pull[1], pull[2]] : [M[0] - A[0], M[1] - A[1], M[2] - A[2]];
    const s = bx * dx + by * dy + bz * dz;
    bx -= s * dx, by -= s * dy, bz -= s * dz;
    let bl = Math.hypot(bx, by, bz);
    if (bl < 1e-5) {
      // Dead straight: a knee goes forward, an elbow back.
      [bx, by, bz] = end.startsWith('foot') ? [0, 0, 1] : [0, 0, -1];
      const q = bx * dx + by * dy + bz * dz;
      bx -= q * dx, by -= q * dy, bz -= q * dz;
      bl = Math.hypot(bx, by, bz) || 1;
    }
    const N = [A[0] + dx * along + (bx / bl) * out, A[1] + dy * along + (by / bl) * out, A[2] + dz * along + (bz / bl) * out] as const;
    const G = [A[0] + dx * dist, A[1] + dy * dist, A[2] + dz * dist] as const;
    // Turn the upper part, then the lower one; what hangs on them keeps the direction it had.
    between(t1, 0, M[0] - A[0], M[1] - A[1], M[2] - A[2], N[0] - A[0], N[1] - A[1], N[2] - A[2]);
    mul(t2, 0, t1, 0, c, top * 4);
    rotate(v, 0, t1, 0, E[0] - M[0], E[1] - M[1], E[2] - M[2]);
    between(t3, 0, v[0]!, v[1]!, v[2]!, G[0] - N[0], G[1] - N[1], G[2] - N[2]);
    mul(t1, 0, t3, 0, t1, 0);
    mul(t3, 0, t1, 0, c, mid * 4);
    const up = PARENT[top]!;
    mulInv(pose.q as Arr, top * 4, c, up * 4, t2, 0);
    mulInv(pose.q as Arr, mid * 4, t2, 0, t3, 0);
    mulInv(pose.q as Arr, e * 4, t3, 0, c, e * 4);
  }

  /** Give a bone a frame in body space. Changes the pose; needs solve() before and after. */
  aim(pose: Pose, bone: string, q: Arr, amount = 1): void {
    const i = B[bone]!, up = PARENT[i]!;
    const { c } = this;
    let dot = 0;
    for (let k = 0; k < 4; k++) dot += c[i * 4 + k]! * q[k]!;
    for (let k = 0; k < 4; k++) t1[k] = c[i * 4 + k]! * (1 - amount) + q[k]! * (dot < 0 ? -amount : amount);
    normalize(t1, 0);
    if (up < 0) for (let k = 0; k < 4; k++) pose.q[i * 4 + k] = t1[k]!;
    else mulInv(pose.q as Arr, i * 4, c, up * 4, t1, 0);
  }

  /** Turn a bone, and all that hangs on it, by a turn given in body space. */
  turn(pose: Pose, bone: string, q: Arr): void {
    const i = B[bone]!, up = PARENT[i]!;
    mul(t1, 0, q, 0, this.c, i * 4);
    if (up < 0) for (let k = 0; k < 4; k++) pose.q[i * 4 + k] = t1[k]!;
    else mulInv(pose.q as Arr, i * 4, this.c, up * 4, t1, 0);
  }

  at(bone: string): [number, number, number] {
    const i = B[bone]! * 3;
    return [this.p[i]!, this.p[i + 1]!, this.p[i + 2]!];
  }

  /** Where a point that belongs to a bone (rest pose, body space) is now. */
  point(out: Arr, bone: string, x: number, y: number, z: number): void {
    const i = B[bone]!;
    rotate(out, 0, this.d, i * 4, x - this.rest[i * 3]!, y - this.rest[i * 3 + 1]!, z - this.rest[i * 3 + 2]!);
    for (let k = 0; k < 3; k++) out[k] = out[k]! + this.p[i * 3 + k]!;
  }

  /** For the shader: 8 numbers per bone of the model file. */
  write(out: Float32Array | Uint16Array, at: number, pack: (x: number) => number = (x) => x): void {
    const { d, p, rest, fileBone } = this;
    for (let f = 0; f < fileBone.length; f++) {
      const i = fileBone[f]!;
      rotate(v, 0, d, i * 4, rest[i * 3]!, rest[i * 3 + 1]!, rest[i * 3 + 2]!);
      const o = at + f * 8;
      for (let k = 0; k < 4; k++) out[o + k] = pack(d[i * 4 + k]!);
      for (let k = 0; k < 3; k++) out[o + 4 + k] = pack(p[i * 3 + k]! - v[k]!);
      out[o + 7] = 0;
    }
  }
}
