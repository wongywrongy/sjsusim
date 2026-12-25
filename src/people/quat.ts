/** Quaternions (x, y, z, w) and vectors in plain arrays, at an offset. No objects, so a crowd makes no garbage. */
export type Arr = Float32Array | Float64Array | number[];

export function mul(o: Arr, oi: number, a: Arr, ai: number, b: Arr, bi: number): void {
  const ax = a[ai]!, ay = a[ai + 1]!, az = a[ai + 2]!, aw = a[ai + 3]!;
  const bx = b[bi]!, by = b[bi + 1]!, bz = b[bi + 2]!, bw = b[bi + 3]!;
  o[oi] = aw * bx + ax * bw + ay * bz - az * by;
  o[oi + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[oi + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[oi + 3] = aw * bw - ax * bx - ay * by - az * bz;
}

/** conj(a) * b */
export function mulInv(o: Arr, oi: number, a: Arr, ai: number, b: Arr, bi: number): void {
  const ax = -a[ai]!, ay = -a[ai + 1]!, az = -a[ai + 2]!, aw = a[ai + 3]!;
  const bx = b[bi]!, by = b[bi + 1]!, bz = b[bi + 2]!, bw = b[bi + 3]!;
  o[oi] = aw * bx + ax * bw + ay * bz - az * by;
  o[oi + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[oi + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[oi + 3] = aw * bw - ax * bx - ay * by - az * bz;
}

export function normalize(q: Arr, i: number): void {
  const l = Math.hypot(q[i]!, q[i + 1]!, q[i + 2]!, q[i + 3]!) || 1;
  q[i]! /= l;
  q[i + 1]! /= l;
  q[i + 2]! /= l;
  q[i + 3]! /= l;
}

/** Shortest way from a to b, straight and then made unit again: right for the small steps between key pictures. */
export function nlerp(o: Arr, oi: number, a: Arr, ai: number, b: Arr, bi: number, t: number): void {
  const d = a[ai]! * b[bi]! + a[ai + 1]! * b[bi + 1]! + a[ai + 2]! * b[bi + 2]! + a[ai + 3]! * b[bi + 3]!;
  const u = 1 - t, v = d < 0 ? -t : t;
  for (let k = 0; k < 4; k++) o[oi + k] = a[ai + k]! * u + b[bi + k]! * v;
  normalize(o, oi);
}

/** v turned by q, into o. */
export function rotate(o: Arr, oi: number, q: Arr, qi: number, x: number, y: number, z: number): void {
  const qx = q[qi]!, qy = q[qi + 1]!, qz = q[qi + 2]!, qw = q[qi + 3]!;
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  o[oi] = x + qw * tx + qy * tz - qz * ty;
  o[oi + 1] = y + qw * ty + qz * tx - qx * tz;
  o[oi + 2] = z + qw * tz + qx * ty - qy * tx;
}

/** A turn about an axis (unit length), radians. */
export function axis(o: Arr, oi: number, x: number, y: number, z: number, angle: number): void {
  const s = Math.sin(angle / 2);
  o[oi] = x * s;
  o[oi + 1] = y * s;
  o[oi + 2] = z * s;
  o[oi + 3] = Math.cos(angle / 2);
}

/** The shortest turn that takes direction a to direction b (any length). */
export function between(o: Arr, oi: number, ax: number, ay: number, az: number, bx: number, by: number, bz: number): void {
  const la = Math.hypot(ax, ay, az) || 1, lb = Math.hypot(bx, by, bz) || 1;
  const d = (ax * bx + ay * by + az * bz) / (la * lb);
  if (d < -0.99999) return axis(o, oi, 1, 0, 0, Math.PI);
  o[oi] = (ay * bz - az * by) / (la * lb);
  o[oi + 1] = (az * bx - ax * bz) / (la * lb);
  o[oi + 2] = (ax * by - ay * bx) / (la * lb);
  o[oi + 3] = 1 + d;
  normalize(o, oi);
}

/** Orientation whose x axis runs along `a` and whose z axis leans toward `s`. */
export function frame(o: Arr, oi: number, a: Arr, s: Arr): void {
  let [x0, x1, x2] = [a[0]!, a[1]!, a[2]!];
  const l = Math.hypot(x0, x1, x2) || 1;
  x0 /= l, x1 /= l, x2 /= l;
  const d = s[0]! * x0 + s[1]! * x1 + s[2]! * x2;
  let [z0, z1, z2] = [s[0]! - d * x0, s[1]! - d * x1, s[2]! - d * x2];
  const m = Math.hypot(z0, z1, z2) || 1;
  z0 /= m, z1 /= m, z2 /= m;
  fromBasis(o, oi, x0, x1, x2, z1 * x2 - z2 * x1, z2 * x0 - z0 * x2, z0 * x1 - z1 * x0, z0, z1, z2);
}

/** From the three axes of a right-handed basis, x then y then z. */
export function fromBasis(o: Arr, oi: number, m00: number, m10: number, m20: number, m01: number, m11: number, m21: number, m02: number, m12: number, m22: number): void {
  const t = m00 + m11 + m22;
  let x: number, y: number, z: number, w: number;
  if (t > 0) {
    const s = 0.5 / Math.sqrt(t + 1);
    [w, x, y, z] = [0.25 / s, (m21 - m12) * s, (m02 - m20) * s, (m10 - m01) * s];
  } else if (m00 > m11 && m00 > m22) {
    const s = 2 * Math.sqrt(1 + m00 - m11 - m22);
    [w, x, y, z] = [(m21 - m12) / s, 0.25 * s, (m01 + m10) / s, (m02 + m20) / s];
  } else if (m11 > m22) {
    const s = 2 * Math.sqrt(1 + m11 - m00 - m22);
    [w, x, y, z] = [(m02 - m20) / s, (m01 + m10) / s, 0.25 * s, (m12 + m21) / s];
  } else {
    const s = 2 * Math.sqrt(1 + m22 - m00 - m11);
    [w, x, y, z] = [(m10 - m01) / s, (m02 + m20) / s, (m12 + m21) / s, 0.25 * s];
  }
  o[oi] = x;
  o[oi + 1] = y;
  o[oi + 2] = z;
  o[oi + 3] = w;
  normalize(o, oi);
}
