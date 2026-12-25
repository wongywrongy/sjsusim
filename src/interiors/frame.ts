/** Building grid <-> world. Pure. Same maths as blender/interiors/kit/frame.py. */
import type { XZ } from '../../shared/types';
import type { UV } from './types';

const DEG = Math.PI / 180;

export class Frame {
  readonly cos: number;
  readonly sin: number;

  constructor(
    readonly x: number,
    readonly z: number,
    readonly yawDeg: number,
  ) {
    this.cos = Math.cos(yawDeg * DEG);
    this.sin = Math.sin(yawDeg * DEG);
  }

  /** Grid point to world x, z. */
  point(u: number, v: number): XZ {
    return [this.x + u * this.cos - v * this.sin, this.z - (u * this.sin + v * this.cos)];
  }

  /** Grid direction to world direction. */
  dir(du: number, dv: number): XZ {
    return [du * this.cos - dv * this.sin, -(du * this.sin + dv * this.cos)];
  }

  /** World x, z to grid. */
  grid(x: number, z: number): UV {
    const e = x - this.x;
    const n = -(z - this.z);
    return [e * this.cos + n * this.sin, -e * this.sin + n * this.cos];
  }

  ring(ring: UV[]): XZ[] {
    return ring.map(([u, v]) => this.point(u, v));
  }

  /** Radians to rotate an object about +Y so that grid yaw `deg` (counter-clockwise from +u) lands right in the world. */
  yaw(deg: number): number {
    return (deg + this.yawDeg) * DEG;
  }

  /** Compass bearing (0 = north, 90 = east) of a grid yaw. */
  bearing(deg: number): number {
    return (((90 - deg - this.yawDeg) % 360) + 360) % 360;
  }
}

/** A point given in an item's own axes (x where it faces, y to its left) placed at (u, v) with a yaw. */
export function place(u: number, v: number, yawDeg: number, x: number, y: number): UV {
  const c = Math.cos(yawDeg * DEG);
  const s = Math.sin(yawDeg * DEG);
  return [u + x * c - y * s, v + x * s + y * c];
}
