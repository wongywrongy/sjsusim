/**
 * The exposure meter: how many stops to open up or close down for what the camera looks at. Pure TypeScript.
 *
 * It sends two dozen rays through the height map (heightmap.ts) and estimates how bright each thing they meet is: sunlit
 * paving, a wall in shade, the sky. No pixels are read back from the graphics card, so it costs a few microseconds and
 * gives the same answer on every machine. It only corrects gently, by about a third of what it finds: shade should still
 * look like shade.
 */
import { luminance } from './atmosphere';
import type { Daylight } from './daylight';
import { type HeightMap, clearDistance, sampleGrid } from './heightmap';

/** Share of the difference that is corrected, and the limits, in stops. */
const SHARE = 0.36;
export const EV_LIMITS = [-0.3, 0.7] as const;
const RANGE = 260;
const COLUMNS = 6;
const ROWS = 4;

export interface MeterView {
  x: number;
  y: number;
  z: number;
  /** Unit vectors of the camera: where it looks, its right, its up. */
  forward: readonly [number, number, number];
  right: readonly [number, number, number];
  up: readonly [number, number, number];
  tanX: number;
  tanY: number;
}

/** Light on a surface times a middling reflectance. Same scale for everything, so only ratios count. */
const GROUND = 0.2;
const WALL = 0.4;

/** Stops of correction for this view, or null when the camera is inside something the map knows nothing about. */
export function meterView(m: HeightMap, d: Daylight, v: MeterView): number | null {
  if (sampleGrid(m, m.solid, v.x, v.z) > v.y + 0.3) return null;
  const sun = luminance(d.light.color);
  const level = luminance(d.level);
  const l = d.light.dir;
  const open = GROUND * (sun * Math.max(0, l.y) + level);
  const sky = d.wall.reduce((a, w) => a + luminance(w), 0) / 4 / (Math.PI / 2);
  let sum = 0;
  let weight = 0;
  for (let iy = 0; iy < ROWS; iy++) {
    for (let ix = 0; ix < COLUMNS; ix++) {
      const sx = ((ix + 0.5) / COLUMNS) * 2 - 1;
      const sy = ((iy + 0.5) / ROWS) * 2 - 1;
      let dx = v.forward[0] + v.right[0] * sx * v.tanX + v.up[0] * sy * v.tanY;
      let dy = v.forward[1] + v.right[1] * sx * v.tanX + v.up[1] * sy * v.tanY;
      let dz = v.forward[2] + v.right[2] * sx * v.tanX + v.up[2] * sy * v.tanY;
      const n = Math.hypot(dx, dy, dz);
      dx /= n;
      dy /= n;
      dz /= n;
      const t = clearDistance(m, v.x, v.y - 0.2, v.z, dx, dy, dz, RANGE, 0.6);
      let bright: number;
      let w = Math.exp(-1.2 * (sx * sx + sy * sy));
      if (t >= RANGE) {
        // The sky never tells the camera to close down much; it only says that this is not a dark place.
        bright = Math.min(sky, open);
        w *= 0.5;
      } else {
        // Step back to where the ray was still free, and find out whether it ran into a wall or onto the ground.
        const back = Math.max(0, t - Math.max(m.cell * 0.8, t * 0.05));
        const x = v.x + dx * back;
        const z = v.z + dz * back;
        const ground = sampleGrid(m, m.ground, x, z);
        const y = Math.max(ground + 0.3, v.y + dy * back);
        const wall = sampleGrid(m, m.solid, v.x + dx * t, v.z + dz * t) > sampleGrid(m, m.solid, x, z) + 1.2;
        const cover = 0.8 * sampleGrid(m, m.cover, x, z);
        const lit = l.y > 0.01 && clearDistance(m, x, y, z, l.x, l.y, l.z, 220, 0.8) >= 220 ? 1 - cover : 0;
        // How much sky is there: look up at 45 degrees along the four axes.
        let seen = 0;
        for (let k = 0; k < 4; k++) {
          const s = Math.SQRT1_2;
          const ax = k === 0 ? s : k === 1 ? -s : 0;
          const az = k === 2 ? s : k === 3 ? -s : 0;
          seen += Math.min(1, clearDistance(m, x, y, z, ax, s, az, 60, 1) / 60) / 4;
        }
        const fill = level * (0.15 + 0.85 * seen) * (1 - 0.6 * cover);
        if (wall) {
          const flat = Math.hypot(dx, dz) || 1;
          const toward = Math.max(0, -(dx * l.x + dz * l.z) / flat);
          bright = WALL * (sun * lit * toward + 0.6 * fill);
        } else bright = GROUND * (sun * lit * Math.max(0, l.y) + fill);
      }
      sum += w * Math.log2(Math.max(bright, 1e-5));
      weight += w;
    }
  }
  const ev = SHARE * (Math.log2(open) - 0.35 - sum / weight);
  // After dark the lamps make the light, and the map does not know how bright a place they light is.
  return Math.max(EV_LIMITS[0], Math.min(EV_LIMITS[1], ev)) * (1 - d.lamps);
}

/** Follows a wanted value the way an eye does: quickly at first, then slowly. */
export class Ease {
  value = 0;
  /** `seconds`: time after which about 63 % of a change has been made. */
  constructor(private readonly seconds: number) {}
  jump(to: number): void {
    this.value = to;
  }
  follow(to: number, dt: number): number {
    this.value += (to - this.value) * (1 - Math.exp(-dt / this.seconds));
    return this.value;
  }
}
