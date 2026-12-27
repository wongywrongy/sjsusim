/**
 * Streets: what is painted on them, stands beside them and closes them off. Everything follows public/data/nav/.
 *
 *   createStreetsSystem()     the game system
 *   loadStreetSurface(ctx)    ./surface: the outline of the asphalt, for the ground system
 *   offStreet(surface)        ./surface: where a post or a tree goes that would stand in the road
 *   currentSignals()          ./signals: the state of every traffic light, as plain data
 *   currentCars()             the parked cars as plain data, ids after their parking space
 *
 * Importing this file is cheap; the parts load when the system starts.
 */
import type { GameContext, GameSystem, XZ } from '../../shared/types';
import { type ParkedCar, carHeight, carOutline } from './cars/layout';
import type { AppContext } from '../app/context';
import type { Cars } from './cars/draw';
import { hasFile, loadExits, loadPoints, track } from './data';
import type { Flat } from './flat';
import type { Item } from './furniture';
import type { Props } from './props';
import type { Signals } from './signals';

export type { CurbRamp, StreetSurface } from './surface';
export type { Light, SignalState, Walk } from './signals';
export type { ParkedCar } from './cars/layout';

let standing: readonly ParkedCar[] = [];
/** Every parked car of the running game. Empty until the streets are up. */
export const currentCars = (): readonly ParkedCar[] => standing;

interface Walls {
  addRing?(id: string, ring: XZ[], range?: { lo: number; hi: number } | null): void;
  isFree?(x: number, z: number, r: number): boolean;
  solidAt?(x: number, z: number): string | null;
  group?(name: string): Walls;
}
interface Shell {
  clock?: { tick: number; dt: number };
  world?: { collision?: Walls };
}

/** Radius of what stops a walker, meters. Plastic posts bend. */
const SOLID: Partial<Record<Item['kind'], number>> = { pole: 0.17, pedpole: 0.07, stop: 0.05, signpost: 0.05, hydrant: 0.17, bus: 0.05 };

export function createStreetsSystem(): GameSystem {
  let flat: Flat | null = null;
  let props: Props | null = null;
  let signals: Signals | null = null;
  let cars: Cars[] = [];
  let gone = false;
  const seconds = (ctx: GameContext): number => {
    const c = (ctx as Shell).clock;
    return c ? c.tick * c.dt : 0;
  };

  async function start(ctx: GameContext): Promise<void> {
    const { createFlat, planStreets } = await import('./flat');
    const plan = await planStreets(ctx);
    const painted = await createFlat(ctx, plan);
    if (gone) return painted?.dispose();
    if (painted) {
      flat = painted;
      flat.update(ctx.camera.position);
      flat.group.userData = flat.stats;
      ctx.scene.add(flat.group);
    }
    const [{ streetFurniture }, { createProps }, { insideOf }, { Signals, setCurrentSignals }, { default: busStops }] = await Promise.all([
      import('./furniture'), import('./props'), import('./paint'), import('./signals'), import('./bus-stops.json'),
    ]);
    const items = streetFurniture({ ...plan, busStops, inside: insideOf(plan.surface) });
    signals = new Signals(plan.roads, seconds(ctx));
    setCurrentSignals(signals);
    const collision = (ctx as Shell).world?.collision;
    for (const i of items) {
      const r = SOLID[i.kind];
      if (r) collision?.addRing?.(`streets:${i.id}`, Array.from({ length: 6 }, (_, k): XZ => [i.x + r * Math.cos((k * Math.PI) / 3), i.z + r * Math.sin((k * Math.PI) / 3)]));
    }
    // where the streets leave the map
    const { closedEnds } = await import('./ends');
    const ends = closedEnds({ exits: await loadExits(ctx).catch(() => []), paths: plan.paths, inside: insideOf(plan.surface), solid: (x, z) => !!collision?.solidAt?.(x, z) });
    items.push(...ends.items);
    for (const w of ends.walls) collision?.addRing?.(`streets:${w.id}`, w.ring);
    const posts = await createProps(ctx, items, ctx.groundAt, signals);
    if (gone) return posts.dispose();
    props = posts;
    props.group.userData = props.stats;
    props.update(ctx.camera.position, ctx.time.night, seconds(ctx));
    ctx.scene.add(props.group);

    if (!hasFile(ctx, 'models/streets/cars.glb')) return;
    const [{ parkedCars }, { createFleet }, { default: curbPaint }, { default: garages }, points] = await Promise.all([
      import('./cars/layout'), import('./cars/fleet'), import('./curb-paint.json'), import('./garage-spots.json'), loadPoints(ctx),
    ]);
    const spots = (kind: Item['kind']): XZ[] => items.filter((i) => i.kind === kind).map((i): XZ => [i.x, i.z]);
    const parked = parkedCars({
      roads: plan.roads, walk: plan.walk, inside: insideOf(plan.surface), heightAt: ctx.groundAt, free: (x, z, r) => collision?.isFree?.(x, z, r) ?? true,
      hydrants: spots('hydrant'), busStops: spots('bus'), meters: points.filter((p) => p.kind === 'parking_meter').map((p): XZ => [p.x, p.z]),
      closed: ends.lines, curbPaint: curbPaint as [string, XZ[]][], garages: garages as Record<string, number[][]>,
    });
    // cars on a deck stop only who stands there; the building around them is somebody else's outline
    const decks = collision?.group?.('streets:garages');
    for (const c of parked) (c.garage ? decks : collision)?.addRing?.(`streets:${c.id}`, carOutline(c), carHeight(c));
    standing = parked;
    // the simple shapes from before are only loaded while some kind of car still needs them
    const simple = parked.some((c) => !c.car) ? [import('./cars/draw').then((d) => d.createCars(ctx, parked))] : [];
    await Promise.all([...simple, createFleet(ctx as AppContext, parked)].map(async (made) => {
      const drawn = await made;
      if (gone) return drawn.dispose();
      cars.push(drawn);
      Object.defineProperty(drawn.group.userData, 'stats', { get: () => drawn.stats, enumerable: true });
      drawn.update(ctx.camera.position);
      ctx.scene.add(drawn.group);
    }));
  }

  return {
    id: 'streets',
    init(ctx) {
      // The player does not wait for paint and posts: they appear a moment later. Screenshots do wait.
      void track(ctx, start(ctx).catch((e) => console.error('[streets] not everything is there:', e)));
    },
    step(dt) {
      signals?.step(dt);
    },
    update(_dt, ctx) {
      flat?.update(ctx.camera.position);
      props?.update(ctx.camera.position, ctx.time.night, seconds(ctx));
      for (const c of cars) c.update(ctx.camera.position);
    },
    dispose() {
      gone = true;
      flat?.dispose();
      props?.dispose();
      if (cars.length) standing = [];
      for (const c of cars.splice(0)) c.dispose();
      void import('./signals').then((m) => m.currentSignals() === signals && m.setCurrentSignals(null));
      flat = null;
      props = null;
    },
  };
}
