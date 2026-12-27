/** Draws the parked cars that have a new model (src/cars), and those a garage keeps itself. The others are still drawn by draw.ts. */
import type { AppContext } from '../../app/context';
import { loadCars } from '../../cars/index';
import { takeGarageLight } from '../../garage/index';
import type { Cars } from './draw';
import type { ParkedCar } from './layout';
import { openSky, sight, under } from './sight';

export interface Fleet extends Cars {
  /** Other cars, or more or fewer. */
  list(cars: readonly ParkedCar[]): void;
  /** These drove or switched a light. */
  moved(cars: readonly ParkedCar[]): void;
}

/** The drawn state follows the parked car, which is what others change. */
function follow(p: ParkedCar): void {
  const { x, y, z, yaw, slope } = p;
  Object.assign(p.car!, { x, y, z, yaw, slope, open: openSky(p) });
}

/** `shown`: the cars standing now. `all`: every car that was ever dealt, for the size of the garages. */
export async function createFleet(ctx: AppContext, shown: readonly ParkedCar[], all: readonly ParkedCar[]): Promise<Fleet> {
  const cars = await loadCars(ctx, undefined, (m) => void takeGarageLight(m));
  const far = sight(all, ctx.quality);
  let mine = shown.filter((c) => c.car);
  mine.forEach(follow);
  let index = new Map(mine.map((c, i) => [c, i]));
  const field = cars.field(mine.map((c) => c.car!), { place: (i, eye) => ({ reach: far(mine[i]!, eye), roofed: under(mine[i]!) }), room: Infinity });
  field.group.name = 'streets:newcars';
  return {
    group: field.group,
    get stats() { return field.numbers; },
    update: (eye) => field.update(eye),
    list(next) {
      mine = next.filter((c) => c.car);
      mine.forEach(follow);
      index = new Map(mine.map((c, i) => [c, i]));
      field.list(mine.map((c) => c.car!));
    },
    moved(list) {
      const which: number[] = [];
      for (const c of list) {
        const i = index.get(c);
        if (i !== undefined) follow(c), which.push(i);
      }
      field.moved(which);
    },
    dispose: () => field.dispose(),
  };
}
