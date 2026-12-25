/** Works out the playing field off the main thread: about a second of geometry nobody should feel. */
import type { TerrainMeta } from '../../shared/types';
import { Heightfield } from '../app/heightfield';
import { checkManifest } from '../app/world';
import { type FieldData, buildField } from './field';
import type { CampusFiles } from './static';

/** Addresses of the files, null where there is none. */
export interface FieldRequest {
  files: Record<'manifest' | 'terrain' | 'terrainBin' | 'props' | 'structures' | 'paths' | 'points' | 'areas' | 'trees' | 'walk' | 'survey', string | null>;
  standing: CampusFiles['standing'];
  bounds: { minX: number; minZ: number; maxX: number; maxZ: number };
  cell: number;
}
export type FieldAnswer = { field: FieldData } | { error: string };

export async function makeField({ files: at, standing, bounds, cell }: FieldRequest): Promise<FieldData> {
  const get = async (url: string): Promise<Response> => {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
    return r;
  };
  const json = async <T>(url: string | null, none: T): Promise<T> => (url ? ((await (await get(url)).json()) as T) : none);
  if (!at.manifest || !at.terrain || !at.terrainBin || !at.walk) throw new Error('no campus data to play on');
  const [manifest, meta, bin, props, structures, paths, points, areas, trees, walk, survey] = await Promise.all([
    json<unknown>(at.manifest, null), json<TerrainMeta>(at.terrain, null as never), get(at.terrainBin).then((r) => r.arrayBuffer()), json<CampusFiles['props']>(at.props, []),
    json<CampusFiles['structures']>(at.structures, { version: 1, structures: [] } as never), json<CampusFiles['paths']>(at.paths, []), json<CampusFiles['points']>(at.points, []),
    json<CampusFiles['areas']>(at.areas, []), json<CampusFiles['trees']>(at.trees, []), json<CampusFiles['walk']>(at.walk, null as never), json<CampusFiles['survey']>(at.survey, null).catch(() => null),
  ]);
  const ground = Heightfield.fromFiles(meta, bin);
  const { graph: _g, collision: _c, ...field } = buildField({ buildings: checkManifest(manifest).manifest.buildings, props, structures, paths, points, areas, trees, walk, survey, standing }, { groundAt: ground.heightAt, bounds }, undefined, cell);
  return field;
}

if (typeof document === 'undefined' && typeof self !== 'undefined')
  self.onmessage = (e: MessageEvent<FieldRequest>) => {
    makeField(e.data).then(
      (field) => self.postMessage({ field } satisfies FieldAnswer),
      (err: unknown) => self.postMessage({ error: err instanceof Error ? err.message : String(err) } satisfies FieldAnswer),
    );
  };
