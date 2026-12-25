/** Road markings system. (Stub; filled in next.) */
import type { GameSystem } from '../../../shared/types';
import type { GroundClip } from '../ground/view';

export interface MarkingsSystemOptions {
  /** Paint only what lies inside this circle (the lab). */
  clip?: GroundClip | null;
}

export function createMarkingsSystem(_options: MarkingsSystemOptions = {}): GameSystem {
  return { id: 'nature-markings', init() {} };
}
