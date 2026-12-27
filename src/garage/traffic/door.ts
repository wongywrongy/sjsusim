/** How far the driver's door of a parked car may open: up to the car beside it, a column or a wall. Pure. */
import type { CarType } from '../../cars/catalog';
import type { Parked } from './sim';
import { type Box, type Ways, boxAt, meet, sizeOf } from './ways';

/** The driver's door of each type: its hinge [left, ahead] from the middle between the axles, and how far it reaches back from there (door_L in public/models/cars, checked by door.test.ts). */
export const DOORS: Record<CarType, readonly [left: number, ahead: number, long: number]> = {
  compact_sedan: [0.745, 0.877, 1.05],
  midsize_sedan: [0.775, 0.94, 1.07],
  hot_hatch: [0.777, 0.762, 0.98],
  compact_crossover: [0.77, 0.835, 1.02],
  boxy_suv: [0.843, 0.96, 0.97],
  pickup: [0.86, 1.337, 0.94],
  minivan: [0.85, 1.06, 0.99],
  electric_sedan: [0.79, 1.004, 0.95],
  electric_crossover: [0.8, 1.023, 1.03],
  sport_sedan: [0.79, 0.777, 1.06],
  rear_drive_coupe: [0.76, 0.695, 1.45],
  muscle_coupe: [0.81, 0.95, 1.47],
  mid_engine: [0.8, 0.653, 1.09],
  tuner_coupe: [0.7, 0.797, 1.17],
  first_car: [0.695, 0.815, 0.81],
};
/** A whole turn, radians (DOOR_OPEN in src/cars); how far people open it at most; from the hinge to the outside; what stays free. */
const TURN = 1.1, WIDE = 0.85, OUT = 0.15, FREE = 0.05;
/** Behind the door, where one stands to get out: from the middle between the axles. */
export const beside = (type: CarType): number => DOORS[type][1] - DOORS[type][2] - 0.24;

/** The door of a car that stands at `p`, open by a share of a whole turn. */
export function doorBox(p: Pick<Parked, 'u' | 'v' | 'a' | 'stay'>, open: number, free = 0): Box {
  const [left, ahead, long] = DOORS[p.stay.type], size = sizeOf(p.stay.type), t = open * TURN, x = size.base / 2 + ahead, a = p.a - t;
  const at = (along: number, side: number): [number, number] => [p.u + Math.cos(p.a) * along - Math.sin(p.a) * side, p.v + Math.sin(p.a) * along + Math.cos(p.a) * side];
  // straight back from the hinge, and turned outward
  const [hu, hv] = at(x, left), mid = -long / 2, out = OUT / 2;
  return { u: hu + Math.cos(a) * mid - Math.sin(a) * out, v: hv + Math.sin(a) * mid + Math.cos(a) * out, l: long / 2 + free, w: OUT / 2 + free, a };
}
/** Cars and their mirrors, columns and walls around a parked car. */
export function around(ways: Ways, p: Parked, parked: Iterable<Parked>): Box[] {
  const list = ways.solid[p.bay.level]!.filter((o) => Math.hypot(o.u - p.u, o.v - p.v) < 6 + o.l + o.w);
  for (const q of parked) {
    if (q === p || q.bay.level !== p.bay.level || Math.hypot(q.u - p.u, q.v - p.v) > 9) continue;
    const size = sizeOf(q.stay.type), [c, s] = [Math.cos(q.a), Math.sin(q.a)], x = size.base / 2 + DOORS[q.stay.type][1] - 0.12;
    list.push({ ...boxAt(q.u, q.v, q.a, size), cut: false });
    for (const side of [1, -1]) list.push({ u: q.u + c * x - s * side * (size.width / 2 + 0.1), v: q.v + s * x + c * side * (size.width / 2 + 0.1), l: 0.12, w: 0.12, a: q.a });
  }
  return list;
}
/** As a share of a whole turn, 0 if there is no room at all. */
export function doorRoom(ways: Ways, p: Parked, parked: Iterable<Parked>): number {
  const list = around(ways, p, parked);
  let open = 0;
  for (let t = 0.05; t <= WIDE + 1e-9; t += 0.05) {
    const box = doorBox(p, t, FREE);
    if (list.some((o) => meet(box, o))) break;
    open = t;
  }
  return open;
}
