/** How far a parked car can be seen from here, before any distance rule of its model: cars in a garage hide behind walls and decks. */
import type { QualityLevel } from '../../../shared/types';
import type { ParkedCar } from './layout';

/** Feet to eye, and a slope's worth: cars this far below the eye are on its deck. */
const DECK: [number, number] = [-1.2, 3.3];
/** How far cars on the player's own deck are drawn. Meters. */
const ON_DECK = 85;

export const under = (c: ParkedCar): boolean => !!c.garage && !c.garage.roof;
/** Share of the open sky over a car: under a deck it sees it only through the open sides, the deeper in, the less. */
export const openSky = (c: Pick<ParkedCar, 'garage'>): number => (c.garage && !c.garage.roof ? 0.26 + 0.44 * Math.exp(-Math.max(0, c.garage.edge) / 6) : 1);

/** Meters up to which the car is worth drawing; 0: hidden. */
export function sight(cars: readonly ParkedCar[], quality: QualityLevel): (c: ParkedCar, eye: { x: number; y: number; z: number }) => number {
  /** Box around each garage's cars: x, z and the roof's height. */
  const halls = new Map<string, [number, number, number, number, number]>();
  for (const { garage: g, x, y, z } of cars) {
    if (!g) continue;
    const b = halls.get(g.id) ?? [x, x, z, z, y];
    halls.set(g.id, [Math.min(b[0], x - 4), Math.max(b[1], x + 4), Math.min(b[2], z - 4), Math.max(b[3], z + 4), Math.max(b[4], y)]);
  }
  return (c, eye) => {
    if (!c.garage) return Infinity;
    const over = eye.y - c.y;
    const b = halls.get(c.garage.id);
    if (b && eye.x > b[0] && eye.x < b[1] && eye.z > b[2] && eye.z < b[3] && eye.y < b[4] + 14) return over > DECK[0] && over < DECK[1] ? ON_DECK : 0;
    if (c.garage.roof) return over > 0 || c.garage.edge < 5 ? Infinity : 0;
    return c.garage.edge < 7 ? (quality === 'high' ? 160 : 95) : 0; // between two decks, from the street
  };
}
