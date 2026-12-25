/**
 * What the end looks like: the light rises into Tower Hall, the lamps nobody lit come on in a wave from there, and the
 * camera goes up for a few seconds to watch the ride draw itself again over the roofs. It only borrows the camera, frame
 * by frame: the player stands where they stood, and every frame starts from the camera the player has anyway.
 */
import { Matrix4, type PerspectiveCamera, Quaternion, Vector3 } from 'three';
import type { XZ } from '../../../shared/types';
import { smooth } from './glow';

/** Seconds: the look back, up, the watching, and down again. */
const HOLD = 1.3;
const UP = 2.8;
const WATCH = 7.2;
const DOWN = 1.7;
export const FLIGHT = HOLD + UP + WATCH + DOWN;

export class Finale {
  /** Seconds since the end of the run; negative: none. */
  private t = -1;
  private flies = false;
  private readonly eye = new Vector3();
  private readonly turn = new Quaternion();
  private back = 0;

  start(points: XZ[], tower: Vector3, flies: boolean): void {
    this.t = 0;
    this.flies = flies;
    this.back = HOLD + UP + WATCH;
    // From behind the tower, looking over it at the whole ride.
    let [x, z] = [0, 0];
    for (const p of points) [x, z] = [x + p[0] / points.length, z + p[1] / points.length];
    const d = new Vector3(tower.x - x, 0, tower.z - z).normalize();
    this.eye.set(tower.x + d.x * 105, tower.y + 92, tower.z + d.z * 105);
    const at = new Vector3(tower.x * 0.35 + x * 0.65, tower.y - 22, tower.z * 0.35 + z * 0.65);
    this.turn.setFromRotationMatrix(new Matrix4().lookAt(this.eye, at, new Vector3(0, 1, 0)));
  }

  get running(): boolean {
    return this.t >= 0;
  }
  get flying(): boolean {
    return this.t >= 0 && this.flies;
  }
  /** Still something to skip: not once it is on its way down. */
  get skippable(): boolean {
    return this.flying && this.t < this.back;
  }
  /** Enough seen: straight back down. */
  skip(): void {
    if (this.flying) this.back = Math.min(this.back, Math.max(this.t, HOLD));
  }

  /** How far up the camera is, 0..1, and how much of the ride is drawn again, 0..1 (null: all of it, on the ground). */
  update(dt: number, camera: PerspectiveCamera): { up: number; drawn: number | null } {
    if (this.t < 0) return { up: 0, drawn: null };
    this.t += dt;
    if (this.t > (this.flies ? this.back + DOWN : 6)) {
      this.t = -1;
      return { up: 0, drawn: null };
    }
    if (!this.flies) return { up: 0, drawn: null };
    const up = smooth((this.t - HOLD) / UP) * (1 - smooth((this.t - this.back) / DOWN));
    camera.position.lerp(this.eye, up);
    camera.quaternion.slerp(this.turn, up);
    camera.updateMatrixWorld();
    return { up, drawn: this.t < HOLD + UP * 0.6 ? 0 : smooth((this.t - HOLD - UP * 0.6) / (WATCH * 0.75)) };
  }

  stop(): void {
    this.t = -1;
  }
}
