/** Every motion the crowd needs, worked out once per body and kept in one texture: a row per moment. */
import { DataTexture, DataUtils, HalfFloatType, NearestFilter, RGBAFormat } from 'three';
import { B } from '../bones';
import { FILE_BONES } from '../material';
import { type Motions, type Pose, newPose, sample } from '../motion';
import type { Rig } from '../rig';

export interface Track {
  row: number;
  frames: number;
  seconds: number;
  /** Meters per round for this body, 0 on the spot. */
  stride: number;
}

const ROWS = 1024;

export class PoseBook {
  readonly rows = ROWS;
  readonly texture: DataTexture;
  private readonly data: Uint16Array;
  private readonly width: number;
  private next = 0;
  private readonly one = new Uint16Array(FILE_BONES * 8);

  /** `total`: rows needed for everybody. The first rows hold the joints of every body at rest, for the shader. */
  constructor(total: number, bodies: readonly Rig[]) {
    total += bodies.length;
    const columns = Math.ceil(total / ROWS);
    this.width = columns * FILE_BONES * 2;
    this.data = new Uint16Array(this.width * ROWS * 4);
    this.texture = new DataTexture(this.data, this.width, ROWS, RGBAFormat, HalfFloatType);
    this.texture.minFilter = this.texture.magFilter = NearestFilter;
    this.texture.needsUpdate = true;
    for (const rig of bodies) {
      this.one.fill(0);
      rig.fileBone.forEach((b, f) => {
        for (let k = 0; k < 3; k++) this.one[f * 8 + 4 + k] = DataUtils.toHalfFloat(rig.rest[b * 3 + k]!);
      });
      this.data.set(this.one, this.next++ * this.width * 4);
    }
  }

  /** Calm motions need fewer pictures: they are mixed in between. */
  static frames(motions: Motions, clip: string): number {
    const c = motions.clip(clip);
    return c.stride[2] !== 0 ? c.frames : Math.max(8, Math.round(c.seconds * 6));
  }

  add(motions: Motions, rig: Rig, clip: string): Track {
    const c = motions.clip(clip);
    return this.keep(rig, PoseBook.frames(motions, clip), c.seconds, c.stride[2], (t, pose) => void rig.solve(sample(pose, c, t + c.plant)));
  }

  /** Any motion: `strike` leaves the rig as it is at a moment, 0 to 1. `grips`, if given, gets the right hand of every picture. */
  keep(rig: Rig, frames: number, seconds: number, stride: number, strike: (t: number, pose: Pose) => void, grips?: Float32Array[]): Track {
    const pose = newPose();
    const h = B.head! * 3, r = B.hand_r!;
    for (let f = 0; f < frames; f++) {
      strike(f / frames, pose);
      if (grips) grips[this.next + f] = Float32Array.of(rig.p[r * 3]!, rig.p[r * 3 + 1]!, rig.p[r * 3 + 2]!, rig.c[r * 4]!, rig.c[r * 4 + 1]!, rig.c[r * 4 + 2]!, rig.c[r * 4 + 3]!);
      rig.write(this.one, 0, DataUtils.toHalfFloat);
      for (let k = 0; k < 3; k++) this.one[k * 8 + 7] = DataUtils.toHalfFloat(rig.p[h + k]!);
      const row = this.next + f;
      this.data.set(this.one, ((row % ROWS) * this.width + Math.floor(row / ROWS) * FILE_BONES * 2) * 4);
    }
    const t: Track = { row: this.next, frames, seconds, stride: Math.abs(stride) * rig.leg };
    this.next += frames;
    this.texture.needsUpdate = true;
    return t;
  }
}
