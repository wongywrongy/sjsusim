/**
 * Streets: what is painted on them, stands beside them and closes them off. Everything follows public/data/nav/.
 *
 *   createStreetsSystem()     the game system
 *   loadStreetSurface(ctx)    ./surface: the outline of the asphalt, for the ground system
 *   offStreet(surface)        ./surface: where a post or a tree goes that would stand in the road
 *   currentSignals()          ./signals: the state of every traffic light, as plain data
 *   currentCars()             the parked cars as plain data, ids after their parking space
 *   hostCars(guests)          a building that keeps its own cars, parked and driving; the streets only draw them
 *
 * Importing this file is cheap; the parts load when the system starts.
 */
import type { GameContext, GameSystem, XZ } from '../../shared/types';
import { type ParkedCar, carHeight, carOutline } from './cars/layout';
import type { AppContext } from '../app/context';
import type { Cars } from './cars/draw';
import type { Fleet } from './cars/fleet';
import { hasFile, loadExits, loadPoints, track } from './data';
import type { Flat } from './flat';
import type { Item } from './furniture';
import type { Props } from './props';
import type { Signals } from './signals';

export type { CurbRamp, StreetSurface } from './surface';
export type { Light, SignalState, Walk } from './signals';
export type { ParkedCar } from './cars/layout';

/** Cars that somebody else keeps, drawn together with the parked ones. Every one of them needs `car` (cars/layout: dealLook). */
export interface Guests {
  /** The garage they live in: the streets then deal no cars of their own there, and nothing stops a walker at these. */
  readonly building: string;
  readonly cars: readonly ParkedCar[];
  /** Goes up when a car comes, goes or is parked. */
  readonly version: number;
  /** Drove or switched a light since the last frame, a dozen at most; changed in place. */
  readonly moved: readonly ParkedCar[];
}

/** Every car the streets dealt, also those of a building that keeps its own now. */
let dealt: readonly ParkedCar[] = [];
const hosts: { guests: Guests; version: number }[] = [];
let standing: readonly ParkedCar[] = [];
let known = true;
/** Every parked car of the running game. Empty until the streets are up. A new list whenever a car came or went. */
export function currentCars(): readonly ParkedCar[] {
  for (const h of hosts) if (h.version !== h.guests.version) known = false;
  if (!known) {
    known = true;
    for (const h of hosts) h.version = h.guests.version;
    const away = new Set(hosts.map((h) => h.guests.building));
    const own = hosts.length ? dealt.filter((c) => !c.garage || !away.has(c.garage.id)) : dealt;
    standing = hosts.length ? own.concat(...hosts.map((h) => h.guests.cars)) : own;
  }
  return standing;
}
/** The running streets keep what stops a walker in a garage in step with who keeps its cars. */
let solidDeck: ((building: string) => void) | null = null;

/** From now on `guests` says which cars are in its building. Returns how to stop. */
export function hostCars(guests: Guests): () => void {
  const h = { guests, version: guests.version };
  hosts.push(h);
  known = false;
  solidDeck?.(guests.building);
  return () => {
    if (!hosts.includes(h)) return;
    hosts.splice(hosts.indexOf(h), 1);
    known = false;
    solidDeck?.(guests.building);
  };
}

interface Walls {
  addRing?(id: string, ring: XZ[], range?: { lo: number; hi: number } | null): void;
  isFree?(x: number, z: number, r: number): boolean;
  solidAt?(x: number, z: number): string | null;
  group?(name: string): Walls;
  removeGroup?(name: string): void;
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
  let fleet: Fleet | null = null;
  let drawn: readonly ParkedCar[] = [];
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
    for (const c of parked) if (!c.garage) collision?.addRing?.(`streets:${c.id}`, carOutline(c), carHeight(c));
    // cars on a deck stop only who stands there; the building around them is somebody else's outline
    solidDeck = (building) => {
      const name = `streets:garage:${building}`;
      collision?.removeGroup?.(name);
      if (hosts.some((h) => h.guests.building === building)) return;
      const deck = collision?.group?.(name);
      for (const c of parked) if (c.garage?.id === building) deck?.addRing?.(`streets:${c.id}`, carOutline(c), carHeight(c));
    };
    for (const id of new Set(parked.flatMap((c) => (c.garage ? [c.garage.id] : [])))) solidDeck(id);
    dealt = parked;
    known = false;
    drawn = currentCars();
    // the simple shapes from before are only loaded while some kind of car still needs them
    const simple = parked.some((c) => !c.car) ? [import('./cars/draw').then((d) => d.createCars(ctx, parked))] : [];
    const added = (c: Cars): void => {
      if (gone) return c.dispose();
      cars.push(c);
      Object.defineProperty(c.group.userData, 'stats', { get: () => c.stats, enumerable: true });
      c.update(ctx.camera.position);
      ctx.scene.add(c.group);
    };
    await Promise.all([...simple.map(async (made) => added(await made)), createFleet(ctx as AppContext, drawn, parked).then((f) => (added(f), gone || (fleet = f)))]);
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
      if (fleet) {
        const now = currentCars();
        if (now !== drawn) (drawn = now), fleet.list(now);
        for (const h of hosts) fleet.moved(h.guests.moved);
      }
      for (const c of cars) c.update(ctx.camera.position);
    },
    dispose() {
      gone = true;
      flat?.dispose();
      props?.dispose();
      if (cars.length) (dealt = []), (known = false), (solidDeck = null);
      fleet = null;
      for (const c of cars.splice(0)) c.dispose();
      void import('./signals').then((m) => m.currentSignals() === signals && m.setCurrentSignals(null));
      flat = null;
      props = null;
    },
  };
}
