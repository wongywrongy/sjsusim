/**
 * When an interior is loaded and when it is let go. Pure, so it can be tested without a browser.
 *
 *   far      nothing in memory
 *   loading  the player came near a door; files are on their way
 *   ready    in the world
 * Near means close to an outside door OR inside the building: a building can be 200 m long, so the middle of it can be
 * far from every door. Leaving takes a longer distance than arriving, so walking along the edge never flips it.
 */
import type { XZ } from '../../shared/types';
import { inRing } from './floors';

export const NEAR = 40;
export const FAR = 55;

export type Phase = 'far' | 'loading' | 'ready';
export type StreamEvent = 'load' | 'unload' | null;

export class Stream {
  phase: Phase = 'far';

  constructor(
    readonly doors: XZ[],
    readonly outline: XZ[],
    readonly near = NEAR,
    readonly far = FAR,
  ) {}

  /** Metres to the nearest door, 0 inside the building. */
  distance(x: number, z: number): number {
    if (inRing(this.outline, x, z)) return 0;
    let best = Infinity;
    for (const [dx, dz] of this.doors) best = Math.min(best, Math.hypot(dx - x, dz - z));
    return best;
  }

  /**
   * Call as often as you like. Returns what to do now; the caller reports back with loaded() or failed().
   * `inside`: known to be in the building. Upper floors can reach past the outline, which is the one on the ground.
   */
  update(x: number, z: number, inside = false): StreamEvent {
    const d = inside ? 0 : this.distance(x, z);
    if (this.phase === 'far' && d <= this.near) {
      this.phase = 'loading';
      return 'load';
    }
    if (this.phase !== 'far' && d > this.far) {
      this.phase = 'far';
      return 'unload';
    }
    return null;
  }

  loaded(): void {
    if (this.phase === 'loading') this.phase = 'ready';
  }

  failed(): void {
    this.phase = 'far';
  }
}
