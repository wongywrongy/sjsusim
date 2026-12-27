/** Draws the parked cars that have a new model (src/cars). The others are still drawn by draw.ts. */
import type { AppContext } from '../../app/context';
import type { CarType } from '../../cars/catalog';
import { loadCars } from '../../cars/index';
import { takeGarageLight } from '../../garage/index';
import type { Cars } from './draw';
import type { ParkedCar } from './layout';
import { sight, under } from './sight';

/** `all`: every parked car, for the size of the garages. */
export async function createFleet(ctx: AppContext, all: readonly ParkedCar[]): Promise<Cars> {
  const mine = all.filter((c) => c.car);
  const cars = await loadCars(ctx, [...new Set(mine.map((c) => c.car!.type as CarType))].sort(), (m) => void takeGarageLight(m));
  const far = sight(all, ctx.quality);
  const field = cars.field(mine.map((c) => c.car!), { place: (i, eye) => ({ reach: far(mine[i]!, eye), roofed: under(mine[i]!) }) });
  field.group.name = 'streets:newcars';
  return {
    group: field.group,
    get stats() { return field.numbers; },
    update: (eye) => field.update(eye),
    dispose: () => field.dispose(),
  };
}
