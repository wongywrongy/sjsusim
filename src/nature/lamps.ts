/**
 * Lamp positions as a plain list, for the Light track.
 *
 *   import { lampLights, loadLampLights } from '../nature';
 *   const lamps = await loadLampLights(ctx);      // [{ id, x, y, z, groundY, kind, height, foot }, ...]  (x, y, z) is the lamp head
 *
 * `lampLights` is one array that is filled in place, so a reference taken early sees the lamps once they
 * are loaded. It holds every tall lamp the furniture system draws, and nothing else:
 *   - the lamps mapped in public/data/points.json (kind "lamp_post"), without those mapped on the roof
 *     deck of a building and without city street lights on masts (isStreetLight);
 *   - the mall, plaza and globe lamps the campus props track surveyed (furniture/campus_props.json), each
 *     with the head height of its own model. A mall lamp's head hangs 0.66 m in front of its post.
 * The low lights of that survey (path bollard lights, the beacons of emergency phones) are in
 * `lowLampLights`: they glow, but as lamps of post height they would be far too bright on the ground.
 *
 * The loader needs only the data files, the head heights and `ctx.groundAt`: it does not wait for the
 * ground or the furniture system, so a system that starts before them (Light does) can await it. When the
 * furniture system later stands the posts on the drawn ground it corrects `y` and `groundY` in place
 * (by 0.14 m at most, for a lamp mapped inside a carriageway).
 *
 * This module imports no three.js and no builder code.
 */
import type { GameContext, PointFeature, Polygon } from '../../shared/types';
import { fetchJson, fetchList, hasFile, track } from './data';
import { lightOf, mappedPoints, PROPS_INDEX, surveyedItems, type PropsFile } from './furniture/fixed';
import { LAMP_KINDS } from './furniture/items';
import { currentGround } from './ground/current';

export interface LampLight {
  /** The lamp's id: in points.json ("n5681153706") or in the survey ("chavez_w_03"). The furniture item has the same id. */
  id: string;
  /** World position of the light source: the centre of the lamp head, in meters. */
  x: number;
  y: number;
  z: number;
  /** Ground height at the foot of the post. */
  groundY: number;
  /** The model that stands there: "lamp_post" for a mapped lamp, else the surveyed kind ("mall_lamp", "plaza_lamp", ...). */
  kind: string;
  /** Height of the light source above the foot of the post. */
  height: number;
  /** Where the post stands. Not under the light when the lamp head hangs on an arm. */
  foot: [number, number];
}

/** Head height above the ground in meters, from the lamp model. furniture.json's "light" entry wins when it loads. */
export const LAMP_HEAD_HEIGHT = 3.98;

/** Every tall lamp, sorted by id. Empty until loadLampLights() resolves. */
export const lampLights: LampLight[] = [];
/** Lights below head height (path bollard lights at 0.78 m, emergency phone beacons), sorted by id. Filled with `lampLights`. */
export const lowLampLights: LampLight[] = [];

/** Height of the light source of a mapped lamp post above its foot, as loaded. */
export let lampHeadHeight = LAMP_HEAD_HEIGHT;

const FURNITURE_JSON = 'models/nature/furniture/furniture.json';
const POINTS_JSON = 'data/points.json';

/**
 * A street light of the city: a tall mast with the lamp on an arm over the carriageway. Not one of the
 * post-top lamps along campus walks, so it gets no 4 m globe post and no entry in `lampLights`. City data
 * marks one with kind "street_light", with an `arm` length, with `lamp_mount` naming an arm or a bent or
 * high mast, or with a `height` of 6 m or more.
 */
export const isStreetLight = (p: PointFeature): boolean => {
  if (p.kind === 'street_light') return true;
  const t = p.tags ?? {};
  if (/bent_mast|high_mast|cantilever|arm|cobra|bracket/.test(t['lamp_mount'] ?? '')) return true;
  if (Number.parseFloat(t['arm'] ?? '') > 0) return true;
  const height = Number.parseFloat(t['height'] ?? '');
  return Number.isFinite(height) && height >= 6;
};

/** A post-top lamp along a walk: drawn as a lamp post and lit. */
export const isLamp = (p: PointFeature): boolean => (p.kind === 'street_lamp' || p.tags?.['highway'] === 'street_lamp') && !isStreetLight(p);

let pending: Promise<LampLight[]> | null = null;

const byId = (a: LampLight, b: LampLight): number => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);

/** Load once; later calls return the same promise. Never rejects: with no data the list stays empty. */
export function loadLampLights(ctx: GameContext): Promise<LampLight[]> {
  pending ??= track(
    ctx,
    (async () => {
      const [points, head, props] = await Promise.all([
        fetchList<PointFeature>(ctx, POINTS_JSON, 'nature'),
        hasFile(ctx, FURNITURE_JSON)
          ? fetchJson<{ models?: Record<string, { light?: number[] } | undefined> }>(ctx, FURNITURE_JSON)
              .then((j) => j.models?.['lamp_post']?.light?.[1])
              .catch(() => undefined)
          : Promise.resolve(undefined),
        hasFile(ctx, PROPS_INDEX) ? fetchJson<PropsFile>(ctx, PROPS_INDEX).catch(() => null) : Promise.resolve(null),
      ]);
      if (typeof head === 'number' && head > 1 && head < 15) lampHeadHeight = head;
      const surveyed = surveyedItems(props);
      const footprints: Polygon[] = (ctx.manifest?.buildings ?? []).flatMap((b) => b.footprint ?? []);
      const mapped = mappedPoints(points, surveyed, footprints, isLamp).points.filter((p) => isLamp(p) && Number.isFinite(p.x) && Number.isFinite(p.z));
      lampLights.length = 0;
      lowLampLights.length = 0;
      for (const p of mapped) lampLights.push({ id: p.id, x: p.x, y: 0, z: p.z, groundY: 0, kind: 'lamp_post', height: lampHeadHeight, foot: [p.x, p.z] });
      for (const it of surveyed) {
        const light = lightOf(it, props?.models?.[it.kind]);
        if (!light) continue;
        (LAMP_KINDS.has(it.kind) ? lampLights : lowLampLights).push({ id: it.id, x: light.x, y: 0, z: light.z, groundY: 0, kind: it.kind, height: light.height, foot: [it.x, it.z] });
      }
      lampLights.sort(byId);
      lowLampLights.sort(byId);
      groundLampLights(ctx);
      return lampLights;
    })(),
  );
  return pending;
}

/** Put every lamp on the ground as it is known now. Called again by the furniture system once the ground is drawn. */
export function groundLampLights(ctx: GameContext): void {
  const ground = currentGround();
  for (const list of [lampLights, lowLampLights]) {
    for (const l of list) {
      l.groundY = ground ? ground.heightAt(l.foot[0], l.foot[1]) : ctx.groundAt(l.foot[0], l.foot[1]);
      l.y = l.groundY + l.height;
    }
  }
}
