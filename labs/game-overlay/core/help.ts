/**
 * When the glass helps, and how: a glint in its rim, on the side to go to. It never says how good you are and never
 * shows a number. Pure, so the bots get exactly the help a player gets.
 */
import { type Pose, clamp, smooth, wrapPi } from './pose';

export class Help {
  /** 0..1 */
  strength = 0;
  /** Where on the rim: up is straight on, right is right, down is behind you. */
  x = 0;
  y = 1;
  /** Seconds spent where nothing fits, and seconds spent close by without finding the last step. */
  cold = 0;
  near = 0;

  reset(): void {
    this.strength = this.cold = this.near = 0;
  }

  step(dt: number, warm: number, place: Pose, patience: number, s: { x: number; z: number; yaw: number }): void {
    if (warm < 0.5) this.cold += dt;
    // Once the glass has begun to help it goes on: it only steps back while the drawing itself can lead.
    else if (this.cold < patience) this.cold = Math.max(0, this.cold - 0.5 * dt);
    this.near = clamp(this.near + (warm >= 0.5 ? dt : -2 * dt), 0, 60);
    const dx = place.x - s.x;
    const dz = place.z - s.z;
    const far = smooth(patience, patience + 6, this.cold) * (1 - smooth(0.5, 0.72, warm));
    const close = 0.8 * smooth(15, 23, this.near);
    const want = Math.max(far, close);
    this.strength += (want - this.strength) * (1 - Math.exp(-2.5 * dt));
    // To the place, and once there, to where to look.
    const rel = wrapPi((Math.hypot(dx, dz) < 1.8 ? place.yaw : Math.atan2(dx, -dz)) - s.yaw);
    const k = 1 - Math.exp(-8 * dt);
    this.x += (Math.sin(rel) - this.x) * k;
    this.y += (Math.cos(rel) - this.y) * k;
  }
}
