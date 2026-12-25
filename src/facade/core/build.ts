/**
 * buildFacade: one manifest entry in, plain mesh arrays out. No three.js, no DOM.
 *
 * The plan is made once per call; the emitters only read it. At lod 0 the opening detail is
 * stepped down (full frames -> thin bars -> flush panes) until the building fits its triangle
 * budget, so a 28-storey tower and a bungalow both land inside their limits.
 */
import type { BuildingEntry, FacadeResult } from '../../../shared/types';
import { emitBalconies, emitCanopies, emitChimney, emitGableVents, emitMasts, emitPorch, emitRoofBox, emitRooftop } from './extras';
import { MeshWriter, type FinishedMesh } from './mesh';
import { planBuilding, type BuildingPlan, type FacadeOptions } from './plan';
import { emitRoof } from './roofs';
import { emitCanopyStructure, emitGarage } from './special';
import type { StyleKey } from './styles';
import { emitBands, emitCornerBoards, emitPilasters } from './trims';
import { emitWalls, type Detail, type EmitCtx } from './walls';

export interface FacadeStats {
  /** Preset the entry resolved to; null when the footprint was unusable and nothing was built. */
  style: StyleKey | null;
  /**
   * Detail the mesh ended at (see `Detail` in walls.ts): 3 full ... 0 flush panes, -1 no thin bands,
   * -2 window panes laid over an uncut wall. lod 0 starts at 3 and lod 1 at 0; lod 2 has no openings.
   */
  detail: Detail;
  /** Triangle budget of the preset at lod 0. */
  budget: number;
  /** Zero-area triangles removed. */
  dropped: number;
  /** Triangles found wound against their normals and turned round (slivers at spikes in an outline). */
  flipped: number;
  volumes: number;
}

export interface FacadeBuild extends FacadeResult {
  stats: FacadeStats;
}

function emit(plan: BuildingPlan, lod: 0 | 1 | 2, detail: Detail, doorways: EmitCtx['doorways']): FinishedMesh {
  const w = new MeshWriter();
  const ctx: EmitCtx = { w, plan, lod, detail, doorways };
  const key = plan.spec.key;
  plan.volumes.forEach((vol, i) => {
    if (vol.roofbox) emitRoofBox(ctx, vol);
    else if (key === 'parking_garage') emitGarage(ctx, vol, i);
    else if (key === 'canopy') emitCanopyStructure(ctx, vol);
    else {
      emitWalls(ctx, vol);
      emitRoof(ctx, vol);
      if (lod === 2) {
        // massing and roof only; an invented penthouse is massing
        emitRooftop(ctx, vol, i);
        return;
      }
      emitBands(ctx, vol);
      emitPilasters(ctx, vol);
      emitCornerBoards(ctx, vol);
      emitBalconies(ctx, vol);
      emitCanopies(ctx, vol);
      emitPorch(ctx, vol);
      emitChimney(ctx, vol);
      emitGableVents(ctx, vol);
      emitRooftop(ctx, vol, i);
    }
  });
  emitMasts(ctx);
  return w.finish();
}

/** Above this share of the lod 0 budget, a lod 1 mesh steps its detail down like lod 0 does. */
const LOD1_SHARE = 0.5;

/** Like buildFacade, plus what was decided along the way. */
export function buildFacadeDetailed(entry: BuildingEntry, opts: FacadeOptions): FacadeBuild {
  const lod: 0 | 1 | 2 = opts.lod === 1 ? 1 : opts.lod === 2 ? 2 : 0;
  const plan = planBuilding(entry, { ...opts, lod });
  if (!plan) return { parts: [], triangles: 0, stats: { style: null, detail: 0, budget: 0, dropped: 0, flipped: 0, volumes: 0 } };
  const budget = plan.spec.budget;
  const doorways = opts.doorways === 'dark' || opts.doorways === 'open' ? opts.doorways : 'leaf';
  let detail: Detail = lod === 0 ? 3 : 0;
  let mesh = emit(plan, lod, detail, doorways);
  while (lod === 0 && detail > -2 && mesh.triangles > budget) {
    detail = (detail - 1) as Detail;
    mesh = emit(plan, lod, detail, doorways);
  }
  // lod 1 is the mid-distance mesh: when it is still heavy, first the balconies give way, then the wall cuts
  while (lod === 1 && detail > -2 && mesh.triangles > budget * LOD1_SHARE) {
    detail = (detail - 1) as Detail;
    mesh = emit(plan, lod, detail, doorways);
  }
  return {
    parts: mesh.parts,
    triangles: mesh.triangles,
    stats: { style: plan.spec.key, detail, budget, dropped: mesh.dropped, flipped: mesh.flipped, volumes: plan.volumes.length },
  };
}

/** The contract in shared/types.ts (`BuildFacade`), with the optional street hint as an extra option. */
export function buildFacade(entry: BuildingEntry, opts: FacadeOptions): FacadeResult {
  const r = buildFacadeDetailed(entry, opts);
  return { parts: r.parts, triangles: r.triangles };
}
