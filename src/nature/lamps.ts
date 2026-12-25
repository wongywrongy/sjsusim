/**
 * Lamp post positions as a plain list, for the Light track.
 *
 *   import { lampLights, loadLampLights } from '../nature';
 *   const lamps = await loadLampLights(ctx);      // [{ id, x, y, z, groundY }, ...]  y is the lamp head
 *
 * `lampLights` is one array that is filled in place, so a reference taken early sees the lamps once they
 * are loaded. The loader needs only public/data/points.json, the head height from furniture.json and
 * `ctx.groundAt`: it does not wait for the ground or the furniture system, so a system that starts before
 * them (Light does) can await it. When the furniture system later stands the posts on the drawn ground it
 * corrects `y` and `groundY` in place (by 0.14 m at most, for a lamp mapped inside a carriageway).
 *
 * This module imports no three.js and no builder code.
 */
import type { GameContext, PointFeature } from '../../shared/types';
import { fetchJson, fetchList, hasFile, track } from './data';
import { currentGround } from './ground/current';

export interface LampLight {
  /** The lamp's id in points.json ("n5681153706"). */
  id: string;
  /** World position of the light source: the centre of the lamp head, in meters. */
  x: number;
  y: number;
  z: number;
  /** Ground height at the foot of the post. */
  groundY: number;
}

/** Head height above the ground in meters, from the lamp model. furniture.json's "light" entry wins when it loads. */
export const LAMP_HEAD_HEIGHT = 3.98;

/** Every lamp post, sorted by id. Empty until loadLampLights() resolves. */
export const lampLights: LampLight[] = [];

/** Height of the light source above the foot of the post, as loaded. */
export let lampHeadHeight = LAMP_HEAD_HEIGHT;

const FURNITURE_JSON = 'models/nature/furniture/furniture.json';
const POINTS_JSON = 'data/points.json';

export const isLamp = (p: PointFeature): boolean => p.kind === 'street_lamp' || p.tags?.highway === 'street_lamp';

let pending: Promise<LampLight[]> | null = null;

/** Load once; later calls return the same promise. Never rejects: with no data the list stays empty. */
export function loadLampLights(ctx: GameContext): Promise<LampLight[]> {
  pending ??= track(
    ctx,
    (async () => {
      const [points, head] = await Promise.all([
        fetchList<PointFeature>(ctx, POINTS_JSON, 'nature'),
        hasFile(ctx, FURNITURE_JSON)
          ? fetchJson<{ models?: Record<string, { light?: number[] } | undefined> }>(ctx, FURNITURE_JSON)
              .then((j) => j.models?.['lamp_post']?.light?.[1])
              .catch(() => undefined)
          : Promise.resolve(undefined),
      ]);
      if (typeof head === 'number' && head > 1 && head < 15) lampHeadHeight = head;
      const lamps = points
        .filter((p) => isLamp(p) && Number.isFinite(p.x) && Number.isFinite(p.z))
        .sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
      lampLights.length = 0;
      for (const p of lamps) lampLights.push({ id: p.id, x: p.x, y: 0, z: p.z, groundY: 0 });
      groundLampLights(ctx);
      return lampLights;
    })(),
  );
  return pending;
}

/** Put every lamp on the ground as it is known now. Called again by the furniture system once the ground is drawn. */
export function groundLampLights(ctx: GameContext): void {
  const ground = currentGround();
  for (const l of lampLights) {
    l.groundY = ground ? ground.heightAt(l.x, l.z) : ctx.groundAt(l.x, l.z);
    l.y = l.groundY + lampHeadHeight;
  }
}
