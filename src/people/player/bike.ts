/** Where a bike wants its rider's hands, feet and hips. Reads the drawn bike (src/ride/rig.ts), so hands turn with the bars. */
import { Quaternion, Vector3 } from 'three';
import type { BikeRig } from '../../ride/rig';
import type { BikeHold } from './pose';

/** Bike frame at rest: x right, y up, -z forward. From src/ride/rider.ts. */
const GRIP = { x: 0.31, y: 1.18, z: -0.75 };
const HIPS = { y: 0.99, z: -0.25 };
/**
 * Seen from the saddle the eye is behind the rear axle, so that the bars show (src/ride/camera.ts). The body sits a
 * little behind the eye then, wherever that is, and its arms are longer than they are.
 */
const OWN = { y: 0.96, behind: 0.02 };

export class BikeSeat {
  private readonly points: { l: Vector3; r: Vector3 };
  private readonly v = new Vector3();

  constructor(private readonly rig: BikeRig) {
    this.points = { l: rig.onPart('front', -GRIP.x, GRIP.y, GRIP.z), r: rig.onPart('front', GRIP.x, GRIP.y, GRIP.z) };
  }

  /** `eye`: how far ahead of the rear axle the camera is, or null for the bike as others see it. After the bike has been drawn. Body space of the rider: x left, y up, z forward, origin under the rear axle. */
  hold(eye: number | null, crank: number): BikeHold {
    const at = (bone: string, p: Vector3): [number, number, number] => {
      const q = this.rig.partAt(bone, p, this.v);
      return [-q.x, q.y, -q.z];
    };
    const zero = new Vector3();
    return {
      hips: eye === null ? [0, HIPS.y, -HIPS.z] : [0, OWN.y, eye - OWN.behind],
      grips: { l: at('front', this.points.l), r: at('front', this.points.r) },
      pedals: { l: at('pedalL', zero), r: at('pedalR', zero) },
      toe: 0.12 + 0.12 * Math.sin(crank),
      bent: eye === null ? 0.5 : -0.06,
    };
  }

  /** Position and turn of the bike's frame in the world, for a body whose +z is the way ahead. */
  place(position: Vector3, turn: Quaternion): void {
    position.copy(this.rig.group.position);
    turn.copy(this.rig.group.quaternion).multiply(HALF);
  }
}
const HALF = new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), Math.PI);
