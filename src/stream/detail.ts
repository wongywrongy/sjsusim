/**
 * The shared detail layer on walls (src/surfaces) changes a material's program. That track looks for new materials in the
 * scene, but by then ours are compiled, and every program would be built a second time at its first draw, up to a second
 * and a half each on a slow machine. So the layer goes on here, before anything is compiled.
 */
import type { Material, Object3D } from 'three';
import { enrol, enrolModel, shared } from '../surfaces/enrol';

export interface Detail {
  model(root: Object3D): void;
  material(m: Material): void;
}

export const NO_DETAIL: Detail = { model: () => {}, material: () => {} };

/** `on`: false where that track stays off as well, at low and when it is left out of the game. */
export function createDetail(quality: string, on: boolean): Detail {
  if (!on || quality === 'low') return NO_DETAIL;
  shared.high = quality === 'high'; // as its own start sets it, which may come after the first models
  return { model: (root) => void enrolModel(root), material: (m) => void enrol(m) };
}
