/**
 * Where the doors are, as data.
 *
 * buildFacade draws a building from a plan; these functions read the same plan and return its
 * entrances as DoorLink records (the shape of public/data/nav/doors.json), so the walk graph, an
 * interior and the facade all mean the same doorway. Call them with the options buildFacade gets
 * (`seed`, `frontDir`, `doors`) and the answers match the mesh.
 *
 * Plain TypeScript, no three.js, no DOM.
 */
import type { BuildingEntry, DoorLink, MeshPart, XYZ, XZ } from '../../../shared/types';
import { MeshWriter } from './mesh';
import { planBuilding, type BuildingPlan, type FacadeOptions, type Opening, type Run, type Volume } from './plan';
import { garageDoorways, garageUnplaced } from './special';
import { emitLeaf, glassUv, leafRect, runFrame } from './walls';

/** The options that decide where doors go: everything buildFacade takes except the lod. */
export type DoorOptions = Omit<FacadeOptions, 'lod' | 'doorways'>;

export interface DoorReport {
  /** Every way in that the mesh has, in a stable order. */
  doors: DoorLink[];
  /** Records passed in as `doors` that no wall could take, and why. */
  unplaced: { door: DoorLink; why: string }[];
}

interface Doorway {
  vol: Volume;
  run: Run;
  s0: number;
  s1: number;
  /** The door opening with its leaves; null for a driveway or a vehicle door. */
  door: Opening | null;
  link: DoorLink | null;
  spec: boolean;
  /** Clear width: the leaves of a door, the whole opening of a driveway. */
  width: number;
}

const round = (v: number, digits: number): number => {
  const k = 10 ** digits;
  return Math.round(v * k) / k + 0;
};

function leavesWidth(o: Opening): number {
  const d = o.door;
  return d ? Math.min(d.w * d.leaves, o.s1 - o.s0) : o.s1 - o.s0;
}

/** Every doorway of the plan: by volume, then wall, then left to right. */
function doorways(plan: BuildingPlan): Doorway[] {
  const out: Doorway[] = [];
  const key = plan.spec.key;
  if (key === 'canopy') return out;
  for (const vol of plan.volumes) {
    if (vol.roofbox || !vol.ground) continue;
    if (key === 'parking_garage') {
      for (const g of garageDoorways(plan, vol)) {
        out.push({ vol, run: g.run, s0: g.s0, s1: g.s1, door: g.door, link: g.link, spec: false, width: g.door ? leavesWidth(g.door) : g.s1 - g.s0 });
      }
      continue;
    }
    for (const run of vol.runs) {
      if (run.hidden) continue;
      const here: Doorway[] = [];
      for (const o of run.openings) {
        if (o.floor !== 0) continue;
        const person = o.kind === 'door' && o.door !== null;
        // a vehicle door counts as an entrance only when the data asked for one there
        const asked = (o.kind === 'rollup' || o.kind === 'garage_door') && o.from !== undefined;
        if (!person && !asked) continue;
        here.push({ vol, run, s0: o.s0, s1: o.s1, door: person ? o : null, link: o.link ?? null, spec: o.from === 'spec', width: leavesWidth(o) });
      }
      here.sort((a, b) => a.s0 - b.s0);
      out.push(...here);
    }
  }
  return out;
}

function plansFor(entry: BuildingEntry, opts: DoorOptions): BuildingPlan | null {
  return planBuilding(entry, { ...opts, lod: 0 });
}

function linkOf(plan: BuildingPlan, w: Doorway, own: string): DoorLink {
  const id = String(plan.entry.id ?? '');
  const ax = Number(plan.entry.anchor?.[0]) || 0;
  const az = Number(plan.entry.anchor?.[2]) || 0;
  const { run } = w;
  const ux = (run.bx - run.ax) / run.length;
  const uz = (run.bz - run.az) / run.length;
  const mid = (w.s0 + w.s1) / 2;
  // a wall facing the bearing b has the outward normal (sin b, -cos b)
  const bearing = ((Math.atan2(run.nx, -run.nz) * 180) / Math.PI + 360) % 360;
  const photo = plan.entry.facade?.confidence === 'photo';
  return {
    id: w.link ? w.link.id : own,
    building: id,
    x: round(ax + run.ax + ux * mid, 3),
    z: round(az + run.az + uz * mid, 3),
    bearingDeg: round(bearing, 1) % 360,
    width: round(w.width, 2),
    source: w.link ? w.link.source : w.spec && photo ? 'photo' : 'guess',
  };
}

function idsOf(plan: BuildingPlan, ways: readonly Doorway[]): DoorLink[] {
  const id = String(plan.entry.id ?? '');
  // the kit's own doors count past the ids doors.json has taken
  const taken = new Set(plan.links.map((c) => c.link.id));
  let n = 0;
  return ways.map((w) => {
    if (w.link) return linkOf(plan, w, w.link.id);
    let own = `${id}:${n++}`;
    while (taken.has(own)) own = `${id}:${n++}`;
    return linkOf(plan, w, own);
  });
}

/**
 * The entrances of a building, with what could not be placed. Positions are world coordinates on
 * the outline, in the middle of the doorway; the bearing is the way you face walking out.
 *
 * Ids: a door that came in through `opts.doors` keeps its id. The others are "<building id>:<n>",
 * n counting from 0 by volume, wall and position along the wall, and skipping ids `opts.doors` uses.
 */
export function facadeDoorsDetailed(entry: BuildingEntry, opts: DoorOptions = {}): DoorReport {
  const plan = plansFor(entry, opts);
  if (!plan) return { doors: [], unplaced: [] };
  const ways = doorways(plan);
  const doors = idsOf(plan, ways);
  const unplaced = [...plan.unplaced];
  if (plan.spec.key === 'parking_garage') unplaced.push(...garageUnplaced(plan));
  else if (plan.spec.key === 'canopy') for (const c of plan.links) unplaced.push({ door: c.link, why: 'a canopy has no walls' });
  return { doors, unplaced };
}

/** The entrances of a building as DoorLink records. See facadeDoorsDetailed. */
export function facadeDoors(entry: BuildingEntry, opts: DoorOptions = {}): DoorLink[] {
  return facadeDoorsDetailed(entry, opts).doors;
}

/** One door leaf as its own mesh, so it can be hidden or swung. */
export interface DoorLeaf {
  /** Id of the doorway (the DoorLink id), and which of its leaves this is, counted left to right from outside. */
  door: string;
  leaf: number;
  /** Foot of the hinge line, relative to the entry's anchor like the facade mesh. */
  hinge: XYZ;
  /** Unit vectors on the ground: from the hinge along the closed leaf, and out of the building. */
  along: XZ;
  out: XZ;
  width: number;
  height: number;
  /** The closed leaf. Positions are relative to the hinge foot, so a rotation about +Y there swings it. */
  parts: MeshPart[];
  triangles: number;
}

/**
 * The door leaves of a building, each as a mesh of its own. Build the building with
 * `doorways: 'dark'` (or 'open') and these fill the gaps exactly.
 */
export function doorLeaves(entry: BuildingEntry, opts: DoorOptions = {}): DoorLeaf[] {
  const plan = plansFor(entry, opts);
  if (!plan) return [];
  const ways = doorways(plan);
  const ids = idsOf(plan, ways);
  const out: DoorLeaf[] = [];
  ways.forEach((w, k) => {
    const o = w.door;
    const d = o?.door;
    if (!o || !d) return;
    const f = runFrame(w.vol, w.run);
    for (let i = 0; i < d.leaves; i++) {
      const r = leafRect(o, d, i);
      if (r.s1 - r.s0 < 0.2 || r.t1 - r.t0 < 0.5) continue;
      const writer = new MeshWriter();
      emitLeaf(writer, f, o, d, i, glassUv(o), true);
      const mesh = writer.finish();
      const hx = f.ox + r.hingeS * f.sx + r.d * f.dx;
      const hy = f.oy + r.t0;
      const hz = f.oz + r.hingeS * f.sz + r.d * f.dz;
      for (const p of mesh.parts) {
        for (let v = 0; v < p.positions.length; v += 3) {
          p.positions[v] = (p.positions[v] as number) - hx;
          p.positions[v + 1] = (p.positions[v + 1] as number) - hy;
          p.positions[v + 2] = (p.positions[v + 2] as number) - hz;
        }
      }
      const dir = r.hingeS === r.s0 ? 1 : -1;
      out.push({
        door: (ids[k] as DoorLink).id, leaf: i, hinge: [hx, hy, hz], along: [f.sx * dir + 0, f.sz * dir + 0], out: [f.dx, f.dz],
        width: r.s1 - r.s0, height: r.t1 - r.t0, parts: mesh.parts, triangles: mesh.triangles,
      });
    }
  });
  return out;
}

/**
 * doors.json grouped by building, ready for `buildFacade(entry, { doors: map.get(entry.id) })`.
 * Takes the file as parsed: a list of records, or an object with the list under `doors`.
 * Anything that is not a record with a building id is skipped.
 */
export function doorsByBuilding(file: unknown): Map<string, DoorLink[]> {
  const out = new Map<string, DoorLink[]>();
  const list: unknown = Array.isArray(file) ? file : file && typeof file === 'object' ? (file as { doors?: unknown }).doors : null;
  if (!Array.isArray(list)) return out;
  for (const raw of list as unknown[]) {
    if (!raw || typeof raw !== 'object') continue;
    const d = raw as DoorLink;
    if (typeof d.building !== 'string' || d.building.length === 0) continue;
    let group = out.get(d.building);
    if (!group) out.set(d.building, (group = []));
    group.push(d);
  }
  return out;
}

/**
 * The entrances of every generated building of a manifest: entries with a hand-made model are
 * skipped (their doors come from the model). `fronts` is what streetHints() returns and `doors`
 * what doorsByBuilding() returns; pass the ones the buildings are drawn with.
 */
export function manifestDoors(
  entries: readonly BuildingEntry[],
  hints: { fronts?: ReadonlyMap<string, XZ>; doors?: ReadonlyMap<string, readonly DoorLink[]> } = {},
): DoorLink[] {
  const out: DoorLink[] = [];
  for (const e of entries) {
    if (e.model?.path) continue;
    const opts: DoorOptions = {};
    const front = hints.fronts?.get(e.id);
    const doors = hints.doors?.get(e.id);
    if (front) opts.frontDir = front;
    if (doors) opts.doors = doors;
    out.push(...facadeDoors(e, opts));
  }
  return out;
}
