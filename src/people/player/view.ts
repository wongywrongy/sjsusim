/**
 * The camera behind the player. It hangs over the right shoulder on an arm that gets shorter in front of anything solid,
 * at once, and longer again slowly. Numbers in, numbers out; walls are asked for through WorldQuery like for any body.
 */
import type { Mover, WorldQuery } from '../../../shared/types';

export const CHASE = {
  /** Meters behind the head, on foot and on the bike. */
  back: 2.7,
  bike: 3.9,
  /** Over the right shoulder, and above the point between the eyes. */
  side: 0.38,
  up: 0.12,
  /** What the camera needs around itself. The near plane is at 0.1 m. */
  room: 0.22,
  /** Nearer than this the body is in the way: it is not drawn then. */
  nearest: 0.55,
  longer: 0.35,
} as const;

export interface Eye {
  x: number;
  y: number;
  z: number;
}

export class ChaseView {
  private length = 0;
  private readonly m: Mover = { x: 0, y: 0, z: 0, radius: CHASE.room, height: CHASE.room * 2, stepUp: 0 };

  /** Start close, so that switching over is a move back and not a jump. */
  reset(): void {
    this.length = 0.6;
  }

  private free(q: WorldQuery, ground: (x: number, z: number) => number, x: number, y: number, z: number): boolean {
    const { m } = this;
    m.x = x;
    m.y = y - CHASE.room;
    m.z = z;
    return q.isFree(m) && ground(x, z) < y - CHASE.room;
  }

  /** `head`: between the player's eyes. Returns the distance to the camera. */
  update(dt: number, head: Eye, yaw: number, pitch: number, wanted: number, q: WorldQuery, ground: (x: number, z: number) => number, out: Eye): number {
    const [sy, cy, sp, cp] = [Math.sin(yaw), Math.cos(yaw), Math.sin(pitch), Math.cos(pitch)];
    // Sideways first: the shoulder itself may be at a wall.
    let side = 0;
    while (side < CHASE.side && this.free(q, ground, head.x + cy * (side + 0.05), head.y + CHASE.up, head.z + sy * (side + 0.05))) side += 0.05;
    const [px, py, pz] = [head.x + cy * side, head.y + CHASE.up, head.z + sy * side];
    const [dx, dy, dz] = [-sy * cp, -sp, cy * cp];
    let clear = 0;
    const step = 0.08;
    while (clear < wanted) {
      const d = Math.min(wanted, clear + step);
      if (!this.free(q, ground, px + dx * d, py + dy * d, pz + dz * d)) break;
      clear = d;
    }
    this.length = clear < this.length ? clear : this.length + (clear - this.length) * (1 - Math.exp(-dt / CHASE.longer));
    out.x = px + dx * this.length;
    out.y = py + dy * this.length;
    out.z = pz + dz * this.length;
    return this.length;
  }
}
