/**
 * Streets: what is painted on them, stands beside them and closes them off. Everything follows public/data/nav/.
 *
 *   createStreetsSystem()     the game system
 *   loadStreetSurface(ctx)    ./surface: the outline of the asphalt, for the ground system
 *   offStreet(surface)        ./surface: where a post or a tree goes that would stand in the road
 *   currentSignals()          ./signals: the state of every traffic light, as plain data
 *
 * Importing this file is cheap; the parts load when the system starts.
 */
import type { GameContext, GameSystem, XZ } from '../../shared/types';
import { track } from './data';
import type { Flat } from './flat';
import type { Item } from './furniture';
import type { Props } from './props';
import type { Signals } from './signals';

export type { CurbRamp, StreetSurface } from './surface';
export type { Light, SignalState, Walk } from './signals';

interface Shell {
  clock?: { tick: number; dt: number };
  world?: { collision?: { addRing?(id: string, ring: XZ[]): void } };
}

/** Radius of what stops a walker, meters. Plastic posts bend. */
const SOLID: Partial<Record<Item['kind'], number>> = { pole: 0.17, pedpole: 0.07, stop: 0.05, signpost: 0.05, hydrant: 0.17, bus: 0.05 };

export function createStreetsSystem(): GameSystem {
  let flat: Flat | null = null;
  let props: Props | null = null;
  let signals: Signals | null = null;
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
    const standing = await createProps(ctx, items, ctx.groundAt, signals);
    if (gone) return standing.dispose();
    props = standing;
    props.group.userData = props.stats;
    props.update(ctx.camera.position, ctx.time.night, seconds(ctx));
    ctx.scene.add(props.group);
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
    },
    dispose() {
      gone = true;
      flat?.dispose();
      props?.dispose();
      void import('./signals').then((m) => m.currentSignals() === signals && m.setCurrentSignals(null));
      flat = null;
      props = null;
    },
  };
}
