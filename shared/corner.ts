/**
 * The one corner that gets final quality first: the Student Union's south entrance, dining terrace and food court, and the
 * ground outside. Everything made for it asks here, so it shows nowhere else until the owner approves the look.
 *
 * Off by default while the performance work is being measured; `?corner=1` turns it on, `?corner=0` off.
 */
export const CORNER = {
  building: 'w25774831',
  /** World meters. */
  minX: 165, maxX: 255, minZ: -155, maxZ: -70,
  /** Over this many meters at the border, corner looks blend into the ordinary ones. */
  blend: 6,
} as const;

const ON_BY_DEFAULT = false;

export const cornerOn: boolean = (() => {
  const v = typeof location === 'undefined' ? null : new URLSearchParams(location.search).get('corner');
  return v === null ? ON_BY_DEFAULT : v !== '0';
})();

/** 1 inside, 0 outside, a ramp of `blend` meters at the border. 0 everywhere while the corner is off. */
export function cornerWeight(x: number, z: number): number {
  if (!cornerOn) return 0;
  const inside = Math.min(x - CORNER.minX, CORNER.maxX - x, z - CORNER.minZ, CORNER.maxZ - z);
  return Math.max(0, Math.min(1, inside / CORNER.blend));
}
