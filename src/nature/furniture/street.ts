/**
 * The city's street things as furniture items: street lights on masts and parking meters, exactly where
 * the city's lists have them (public/data/points.json, made by pipeline/city_layers/). Pure: no three.js,
 * no models. The furniture system draws the items and adds the outline of each shaft to the collision world.
 *
 * A street light is one model (blender/nature/furniture/build_furniture.py, street_light): a mast with
 * its arm along the model's front and the middle of the lens at (0, MAST.height, MAST.arm). An item
 * stretches it to the light's own `height` and `arm` tags and turns the arm to its `bearing`, which in the
 * city data points at the roadway. So the lens is at
 *
 *     foot + arm along the bearing, at ground + height
 *
 * which is the point the Light track lights from (src/light/lamps.ts, cityLight). Height, arm and the
 * bearing of a light without one are worked out by that track's rules, so its glow sits on our lens.
 * These lights are not in `lampLights`: Light reads them from points.json itself.
 */
import type { PathFeature, PointFeature } from '../../../shared/types';
import { isStreetLight } from '../lamps';
import type { FurnitureItem } from './items';
import { toWorld } from './layout';

/** The size the street light model is built at: lens height and arm, m. furniture.json's "light" entry wins when it loads. */
export const MAST = { height: 9.6, arm: 2.4 };

/** What a light without the tag gets, and the least it may have: the Light track's numbers. */
const NO_TAG = { height: 8.6, arm: 1.9 };
const LEAST = { height: 4, arm: 0.3 };
/** The streets a thing without a bearing turns to: the Light track's list. */
const STREETS = new Set(['primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'secondary_link', 'primary_link']);
const DEG = 180 / Math.PI;

/** A light of the city on a mast with an arm: the same points the Light track takes for its street lights. */
export const isMast = (p: PointFeature): boolean => (p.kind === 'street_light' || p.kind === 'street_lamp') && isStreetLight(p);

const tag = (p: PointFeature, key: string, or: number): number => {
  const v = Number.parseFloat(p.tags?.[key] ?? '');
  return Number.isFinite(v) ? v : or;
};

/** Compass bearing from (x, z) to the nearest point of a street, 0 when there is no street. */
function towardStreet(x: number, z: number, streets: PathFeature[]): number {
  let a = 0;
  let best = Infinity;
  for (const s of streets) {
    for (let i = 0; i + 1 < s.points.length; i++) {
      const [ax, az] = s.points[i]!;
      const dx = s.points[i + 1]![0] - ax;
      const dz = s.points[i + 1]![1] - az;
      const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
      const vx = ax + t * dx - x;
      const vz = az + t * dz - z;
      if (vx * vx + vz * vz < best) {
        best = vx * vx + vz * vz;
        a = Math.atan2(vx, -vz);
      }
    }
  }
  return (((a * DEG) % 360) + 360) % 360;
}

/**
 * Every street light and parking meter of the list, sorted by id; `y` is 0 until the furniture system
 * stands them on the ground. A street light's front (its arm) points at the roadway. A parking meter's
 * front (its display) looks the other way, at the pavement. A meter with `meters=2` has two heads.
 */
export function streetItems(points: PointFeature[], paths: PathFeature[], mast: { height: number; arm: number } = MAST): FurnitureItem[] {
  const streets = paths.filter((p) => STREETS.has(p.kind)).sort((a, b) => b.width - a.width || (a.id < b.id ? -1 : 1));
  const toRoad = (p: PointFeature): number => {
    const b = tag(p, 'bearing', Number.NaN);
    return Number.isNaN(b) ? towardStreet(p.x, p.z, streets) : b;
  };
  const items: FurnitureItem[] = [];
  for (const p of points) {
    if (!Number.isFinite(p.x) || !Number.isFinite(p.z)) continue;
    if (isMast(p)) {
      const height = Math.max(LEAST.height, tag(p, 'height', NO_TAG.height));
      const arm = Math.max(LEAST.arm, tag(p, 'arm', NO_TAG.arm));
      items.push({ id: p.id, kind: 'street_light', x: p.x, z: p.z, y: 0, bearing: toRoad(p), scale: [1, height / mast.height, arm / mast.arm] });
    } else if (p.kind === 'parking_meter') {
      items.push({ id: p.id, kind: tag(p, 'meters', 1) >= 2 ? 'parking_meter_twin' : 'parking_meter', x: p.x, z: p.z, y: 0, bearing: (toRoad(p) + 180) % 360 });
    }
  }
  return items.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
}

/** Where the middle of a street light's lens is: world x and z, and its height above the foot of the mast. */
export function lensOf(item: FurnitureItem, mast: { height: number; arm: number } = MAST): { x: number; z: number; height: number } {
  const [x, z] = toWorld(item, 0, mast.arm * (item.scale?.[2] ?? 1));
  return { x, z, height: mast.height * (item.scale?.[1] ?? 1) };
}
