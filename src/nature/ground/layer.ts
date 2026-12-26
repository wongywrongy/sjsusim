/**
 * A layer another track lays over the ground's own colour: the aerial photos (src/nature/photo/).
 * Tiny on purpose, like current.ts: importing it pulls in no shader or builder code.
 *
 *   setGroundLayer({ define: 'PHOTO_LAYER', uniforms, pars, main });   // one recompile
 *   setGroundLayer(null);                                              // and one to take it off
 *
 * All of the layer's code sits inside `#ifdef <define>`, so without a layer the ground's program is the
 * one it always was. It may be set before the ground exists.
 */
export interface GroundLayer {
  /** Name of the #define that switches the layer on. */
  define: string;
  uniforms: Record<string, { value: unknown }>;
  /** Fragment shader declarations: uniforms and functions. */
  pars: string;
  /**
   * Statements that run just before the ground hands over its colour. They may read vGPos (world position),
   * gId (surface id, see SURF), gWall, gFw and uGColor[gId], and change gAlbedo and gRough.
   */
  main: string;
  /** Statements that run once the light is summed up; they may change reflectedLight. */
  late?: string;
}

/** What ground materials read. `version` counts the changes, for the program cache. */
export const groundLayer: { layer: GroundLayer | null; version: number; materials: Set<() => void> } = { layer: null, version: 0, materials: new Set() };

/** Lay a layer over every ground material, or take it off with null. Each call costs one recompile. */
export function setGroundLayer(layer: GroundLayer | null): void {
  groundLayer.layer = layer;
  groundLayer.version++;
  for (const recompile of groundLayer.materials) recompile();
}

/**
 * A second layer, over the first: the wear of the one corner that is finished (src/nature/wear/). Set once, before the ground is
 * made, and only while the corner is on (shared/corner.ts). Without it nothing of it reaches the ground's program or its cache key.
 */
export const groundWear: { layer: GroundLayer | null } = { layer: null };

export function setGroundWear(layer: GroundLayer | null): void {
  groundWear.layer = layer;
  for (const recompile of groundLayer.materials) recompile();
}
