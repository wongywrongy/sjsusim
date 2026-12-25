/** Kept for lab pages that import it: the interiors system now opens the ground by itself (src/interiors/runtime/ground.ts). */
import type { Scene } from 'three';
import type { InteriorIndexEntry } from '../../src/interiors/types';

export function cutGround(_scene: Scene, _buildings: InteriorIndexEntry[]): number {
  return 0;
}
