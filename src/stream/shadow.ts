/**
 * DOES GLASS CAST A SHADOW? Yes, unless the building's interior is loaded. The buildings are hollow: without anything
 * behind the windows a low sun would shine in at the front, out at the back, and leave bright patches in the shadow of
 * the building. With its rooms in place, the sun should come in, but only there: so everything else of the building then
 * casts from both sides, or the sun would pass through roofs that have no underside.
 *
 *   import { setGlassCasts } from '../stream/shadow';
 *   setGlassCasts('w25774831', false);   // the rooms can be seen
 *   setGlassCasts('w25774831', true);    // they are about to go
 *
 * Works for landmark GLBs and generated buildings alike, whether or not the building is loaded at that moment, before
 * and after the stream system starts. No imports.
 */

/**
 * version: counts up whenever a building or a model starts or stops throwing a shadow, or throws another one. The light redraws then.
 * eye: where the camera was when the light made its list of what to draw. Which version of a building casts is decided
 * from there, so that the answer stays the same until the list is done.
 * texel: meters per pixel of the square that is being listed or drawn.
 * listing: it is making that list right now, so a frustum that is asked about is the sun's, not the camera's.
 */
export const casters = { version: 0, eye: { x: 0, y: 0, z: 0 }, texel: 0, listing: false };

interface MaterialLike {
  name?: string;
  transparent?: boolean;
  /** MeshPhysicalMaterial. */
  transmission?: number;
}

interface MeshLike {
  name: string;
  material: MaterialLike | readonly MaterialLike[];
}

const GLASS = /glass/i;

const isGlass = (m: MaterialLike): boolean => m.transparent === true || (m.transmission ?? 0) > 0 || GLASS.test(m.name ?? '');

/** A mesh that is called glass, or is made of nothing but glass. */
export function isGlassMesh(mesh: MeshLike): boolean {
  const list = [mesh.material].flat() as MaterialLike[];
  return GLASS.test(mesh.name) || (list.length > 0 && list.every(isGlass));
}

/** Buildings whose glass lets the sun through. */
const clear = new Set<string>();
const listeners = new Set<(buildingId: string) => void>();

/** `buildingId` as in the manifest. */
export function setGlassCasts(buildingId: string, casts: boolean): void {
  if (clear.has(buildingId) !== casts) return;
  if (casts) clear.delete(buildingId);
  else clear.add(buildingId);
  for (const l of listeners) l(buildingId);
}

export const glassCasts = (buildingId: string): boolean => !clear.has(buildingId);

/** Everything casts, except the glass of a building that is open to the sun. */
export const castsShadow = (mesh: MeshLike, buildingId = ''): boolean => glassCasts(buildingId) || !isGlassMesh(mesh);

/** For whoever draws buildings: hears which one has changed. Returns the way out. */
export function watchGlass(listener: (buildingId: string) => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
