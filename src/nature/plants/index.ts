/** Shrubs, hedges, ground cover and climbers. Being built: draws nothing yet. */
import { Group } from 'three';
import type { GameSystem } from '../../../shared/types';

export function createPlantSystem(): GameSystem & { readonly root: Group } {
  const root = new Group();
  root.name = 'plants';
  return { id: 'plants', root, init: async (ctx) => void ctx.scene.add(root), dispose: () => void root.removeFromParent() };
}
