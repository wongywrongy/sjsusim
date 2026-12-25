/**
 * Two building types that are not walls with windows.
 *
 * Parking garage: open decks. Each run is a concrete grid of columns and spandrels around dark
 * openings; one long side carries sloped spandrels to suggest the ramp; stair towers stand on
 * two corners and rise above the top deck, which is parked on and lit by poles.
 *
 * Canopy (`building=roof`): a slab on posts.
 */
import { distToPolyEdges, miterDirs, pointInPoly, polyArea, triangulate, type P2 } from './geom';
import { FACE_ALL, FACE_FRONT, FACE_LEFT, FACE_RIGHT, FACE_SIDES, FACE_TOP, boxL, makeFrame, quadL, quadW, triL, triW, type Frame, type PartBuf } from './mesh';
import { WallPanel, type Rect } from './panel';
import type { DoorLink } from '../../../shared/types';
import { locateEntrance, locateLink, type BuildingPlan, type Opening, type Run, type Volume } from './plan';
import { emitFlatRoof } from './roofs';
import type { DoorSpec, WindowSpec } from './styles';
import { emitOpening, footAo, reveals, runFrame, wallFoot, type EmitCtx } from './walls';

// ---------- parking garage ----------

/** Column width, beam depth under each deck, depth of the openings, stair tower width, column projection. */
const CW = 0.6;
const BEAM = 0.55;
const R = 0.4;
const TW = 5.6;
const COL_OUT = 0.12;
/** Stair towers stand this far above the parapet. */
const TOWER_UP = 3.0;
/** A door of doors.json at least this wide is where cars drive in; a narrower one is for people. */
const DRIVE_MIN = 2.5;

const SLOT: WindowSpec = {
  mode: 'punched', width: 1.5, sill: 1.0, height: 1.4, minDrop: 0.6, reveal: 0.12, frameW: 0.05, cols: 1, colEvery: 1.3,
  rows: 2, rowSplit: 0.5, sillBox: false, lintel: 0, casing: 0, glass: 'glass_dark', frame: 'frame_alu', sillMat: 'concrete_light',
};

const TOWER_DOOR: DoorSpec = {
  w: 0.95, h: 2.1, leaves: 1, glazed: false, transom: 0, sidelight: 0, mat: 'door_metal', frame: 'door_metal', glass: 'glass_dark',
  recess: 0.1, canopy: 'none', surround: 0, surroundMat: 'concrete_light',
};

interface Tower {
  cx: number;
  cz: number;
  /** Unit direction of the run arriving at the corner, and of the run leaving it. */
  ax: number;
  az: number;
  bx: number;
  bz: number;
  inn: Run;
  out: Run;
}

/**
 * A way in that the data asks for (doors.json, or a FacadeSpec): a driveway, which is a bay open
 * down to the ground exactly as wide as the record says, or a door for people.
 */
interface Way {
  vol: Volume;
  run: Run;
  /** The clear opening along the run. */
  s0: number;
  s1: number;
  drive: boolean;
  link: DoorLink | null;
}

interface Layout {
  bays: Bay[];
  /** Doors for people on this run: in a stair tower, or in a solid stretch between the bays. */
  doors: Way[];
}

interface Site {
  vol: Volume;
  towers: Tower[];
  towerStart: Set<Run>;
  towerEnd: Set<Run>;
  rampRun: Run | null;
  rampFrom: number;
  rampTo: number;
  /** With no data: the run whose middle bay the cars drive in through. */
  entranceRun: Run | null;
  /** What the data asks for on this volume. */
  ways: Way[];
  /** The kit's own stair doors are there only when doors.json says nothing about this building. */
  ownDoors: boolean;
  layouts: Map<Run, Layout>;
}

type Bay = { s0: number; s1: number; way?: Way };

/** Half the solid wall kept on each side of a door for people that stands between the bays. */
const CORE = 0.5;

const TOLD = new WeakMap<BuildingPlan, { ways: Way[]; drives: number }>();

/** Every way in the data asks for, each on the wall it belongs to. `drives` counts the driveways among them. */
function toldWays(plan: BuildingPlan): { ways: Way[]; drives: number } {
  const known = TOLD.get(plan);
  if (known) return known;
  const ways: Way[] = [];
  let drives = 0;
  const add = (at: { vol: Volume; run: Run; s: number } | null, width: number, drive: boolean, link: DoorLink | null): void => {
    if (!at) return;
    const { vol, run } = at;
    if (!vol.ground || vol.roofbox || vol.floors.length < 2 || run.hidden || run.baseT >= 0.05) return;
    // a column stands on each side of a driveway, a strip of wall on each side of a door
    const edge = drive ? CW : CORE;
    const least = drive ? DRIVE_MIN : 0.85;
    if (run.length < least + 2 * edge) return;
    // it keeps its place: near an end of the wall it is narrowed, and moved only when it is at its narrowest
    const wide = Math.max(least, Math.min(width, 2 * Math.min(at.s - edge, run.length - edge - at.s)));
    const c = Math.min(run.length - edge - wide / 2, Math.max(edge + wide / 2, at.s));
    const s0 = c - wide / 2;
    const s1 = c + wide / 2;
    // each keeps half a column or a strip of wall to itself
    const pad = (d: boolean): number => (d ? CW / 2 : CORE);
    if (ways.some((w) => w.run === run && w.s0 - pad(w.drive) < s1 + pad(drive) - 1e-6 && w.s1 + pad(w.drive) > s0 - pad(drive) + 1e-6)) return;
    ways.push({ vol, run, s0, s1, drive, link });
    if (drive) drives++;
  };
  for (const c of plan.links) {
    const drive = c.width >= DRIVE_MIN;
    add(locateLink(plan, c), drive ? Math.min(c.width, 9) : Math.min(1.9, Math.max(0.85, c.width)), drive, c.link);
  }
  if (drives === 0) {
    // no driveway in doors.json: a FacadeSpec may list them
    const list = plan.hints?.entrances ?? [];
    const garage = list.filter((e) => e.kind === 'garage');
    for (const h of garage.length > 0 ? garage : list.slice(0, 1)) add(locateEntrance(plan, h), Math.min(9, Math.max(2.6, h.width)), true, null);
  }
  const told = { ways, drives };
  TOLD.set(plan, told);
  return told;
}

/**
 * The bays of one run and its doors for people. A driveway is a bay of its own, exactly where the
 * data has it; the stretches between are divided evenly, and one too short for a bay stays wall.
 */
function layoutOf(run: Run, site: Site): Layout {
  const known = site.layouts.get(run);
  if (known) return known;
  const L = run.length;
  const start = site.towerStart.has(run);
  const end = site.towerEnd.has(run);
  const lo = start ? TW : CW / 2;
  const hi = L - (end ? TW : CW / 2);
  const bays: Bay[] = [];
  const doors: Way[] = [];
  const floors = site.vol.floors;
  const walkIn = site.vol.ground && run.baseT < 0.05 && floors.length >= 2 && (floors[1] as number) > 2.6;
  const fill = (a: number, b: number): void => {
    const len = b - a;
    if (len < 3.2) return;
    const n = Math.max(1, Math.round(len / 8.4));
    const w = len / n;
    for (let i = 0; i < n; i++) bays.push({ s0: a + i * w, s1: a + (i + 1) * w });
  };
  const blocks: { b0: number; b1: number; way: Way }[] = [];
  const mine = site.ways.filter((w) => w.run === run).sort((p, q) => p.s0 - q.s0);
  for (const way of mine) {
    const half = (way.s1 - way.s0) / 2;
    let c = (way.s0 + way.s1) / 2;
    if (way.drive) {
      const b0 = way.s0 - CW / 2;
      const b1 = way.s1 + CW / 2;
      if (b0 < lo - 1e-6 || b1 > hi + 1e-6 || blocks.some((k) => k.b0 < b1 - 1e-6 && k.b1 > b0 + 1e-6)) continue;
      blocks.push({ b0, b1, way });
      continue;
    }
    if (!walkIn) continue;
    // a door in the wall of a stair tower stays where it is
    if ((start && c < TW) || (end && c > L - TW)) {
      const a = start && c < TW ? 0 : L - TW;
      if (TW < 2 * half + 1.0) continue;
      c = Math.min(a + TW - 0.5 - half, Math.max(a + 0.5 + half, c));
      if (!doors.some((d) => d.s0 < c + half + 0.3 && d.s1 > c - half - 0.3)) doors.push({ ...way, s0: c - half, s1: c + half });
      continue;
    }
    if (hi - lo < 2 * (half + CORE)) continue;
    c = Math.min(hi - half - CORE, Math.max(lo + half + CORE, c));
    const b0 = c - half - CORE;
    const b1 = c + half + CORE;
    if (blocks.some((k) => k.b0 < b1 - 1e-6 && k.b1 > b0 + 1e-6)) continue;
    blocks.push({ b0, b1, way: { ...way, s0: c - half, s1: c + half } });
  }
  blocks.sort((p, q) => p.b0 - q.b0);
  let cursor = lo;
  for (const k of blocks) {
    fill(cursor, k.b0);
    if (k.way.drive) bays.push({ s0: k.b0, s1: k.b1, way: k.way });
    else doors.push(k.way);
    cursor = k.b1;
  }
  fill(cursor, hi);
  // the kit's own door at the foot of the stair tower that starts this run
  const sc = TW / 2 - 0.2;
  if (site.ownDoors && walkIn && start && sc < L / 2) doors.push({ vol: site.vol, run, s0: sc - 0.475, s1: sc + 0.475, drive: false, link: null });
  doors.sort((p, q) => p.s0 - q.s0);
  const out = { bays, doors };
  site.layouts.set(run, out);
  return out;
}

function garageBays(run: Run, site: Site): Bay[] {
  return layoutOf(run, site).bays;
}

/** The longest unbroken row of plain bays on a run that a ramp can show in: [from, to) or null. */
function rampRoom(bays: readonly Bay[]): { from: number; to: number; length: number } | null {
  let best: { from: number; to: number; length: number } | null = null;
  let i = 0;
  while (i < bays.length) {
    if ((bays[i] as Bay).way) {
      i++;
      continue;
    }
    let j = i + 1;
    while (j < bays.length && !(bays[j] as Bay).way && Math.abs((bays[j] as Bay).s0 - (bays[j - 1] as Bay).s1) < 1e-6) j++;
    const n = j - i;
    const w = ((bays[j - 1] as Bay).s1 - (bays[i] as Bay).s0) / n;
    let got: { from: number; to: number; length: number } | null = null;
    if (n >= 4 && (n - 2) * w >= 30) got = { from: i + 1, to: j - 1, length: (n - 2) * w };
    else if (n >= 3 && n * w >= 30) got = { from: i, to: j, length: n * w };
    if (got && (!best || got.length > best.length + 0.01)) best = got;
    i = j;
  }
  return best;
}

/** Where the towers, the ramp and the way in go. Depends on the plan only, so every lod agrees. */
function garageSite(plan: BuildingPlan, vol: Volume): Site {
  const site: Site = {
    vol, towers: [], towerStart: new Set(), towerEnd: new Set(), rampRun: null, rampFrom: 0, rampTo: 0, entranceRun: null,
    ways: [], ownDoors: plan.links.length === 0, layouts: new Map(),
  };
  if (!vol.ground || vol.floors.length < 2) return site;
  const told = toldWays(plan);
  site.ways = told.ways.filter((w) => w.vol === vol);
  const outer = vol.runs.filter((r) => r.ring === 0);
  const n = outer.length;
  const usable = (r: Run) => !r.hidden && r.baseT < 0.05;
  // a stair tower does not stand where the cars drive in
  const driveIn = (r: Run, from: number, to: number): boolean => site.ways.some((w) => w.run === r && w.drive && w.s0 - CW / 2 < to && w.s1 + CW / 2 > from);

  if (vol.main && n >= 3) {
    const cands: { i: number; score: number }[] = [];
    for (let i = 0; i < n; i++) {
      const out = outer[i] as Run;
      const inn = outer[(i - 1 + n) % n] as Run;
      if (!usable(out) || !usable(inn)) continue;
      if (out.turn0 < 0.5 || out.length < 16 || inn.length < 16) continue;
      if (driveIn(out, 0, TW) || driveIn(inn, inn.length - TW, inn.length)) continue;
      cands.push({ i, score: Math.min(out.length, inn.length) });
    }
    cands.sort((a, b) => b.score - a.score || a.i - b.i);
    const picked: number[] = [];
    const first = cands[0];
    if (first) {
      picked.push(first.i);
      const c0 = outer[first.i] as Run;
      let far = -1;
      let farD = 35;
      for (const c of cands) {
        const r = outer[c.i] as Run;
        const d = Math.hypot(r.ax - c0.ax, r.az - c0.az);
        // not on a run that already carries the first tower
        const adjacent = c.i === (first.i + 1) % n || first.i === (c.i + 1) % n;
        if (!adjacent && d > farD + 0.01) {
          farD = d;
          far = c.i;
        }
      }
      if (far >= 0) picked.push(far);
    }
    for (const i of picked) {
      const out = outer[i] as Run;
      const inn = outer[(i - 1 + n) % n] as Run;
      site.towers.push({
        cx: out.ax, cz: out.az,
        ax: (inn.bx - inn.ax) / inn.length, az: (inn.bz - inn.az) / inn.length,
        bx: (out.bx - out.ax) / out.length, bz: (out.bz - out.az) / out.length,
        inn, out,
      });
      site.towerStart.add(out);
      site.towerEnd.add(inn);
    }
  }

  // The ramp shows on the longest side that has room for it: one without a way in, or failing
  // that the longest row of plain bays beside the ways in.
  if (vol.main) {
    const taken = (r: Run): boolean => site.ways.some((w) => w.run === r);
    let best: Run | null = null;
    for (const r of outer) if (usable(r) && !taken(r) && (!best || r.length > best.length + 0.01)) best = r;
    let room = best ? rampRoom(garageBays(best, site)) : null;
    if (!room && site.ways.length > 0) {
      best = null;
      for (const r of outer) {
        if (!usable(r)) continue;
        const here = rampRoom(garageBays(r, site));
        if (here && (!room || here.length > room.length + 0.01)) {
          room = here;
          best = r;
        }
      }
    }
    if (best && room) {
      site.rampRun = best;
      site.rampFrom = room.from;
      site.rampTo = room.to;
    }
  }

  // The way in. Where the data has driveways there are no others; else the cars drive in through
  // the middle bay of the street side, if that is not where the ramp shows.
  if (told.drives > 0) return site;
  const front = plan.frontRun;
  if (front && vol.runs.includes(front) && usable(front) && front !== site.rampRun && garageBays(front, site).length > 0) {
    site.entranceRun = front;
  } else {
    let e: Run | null = null;
    for (const r of outer) {
      if (!usable(r) || r === site.rampRun || garageBays(r, site).length === 0) continue;
      if (!e || r.length > e.length + 0.01) e = r;
    }
    site.entranceRun = e;
  }
  return site;
}

interface Void {
  r: Rect;
  /** UV cell: one per bay and level, so the shader can draw the deck, the far side and the lamps. */
  u0: number;
  uw: number;
  v0: number;
  vh: number;
  open: boolean;
}

function voidQuad(part: PartBuf, f: Frame, v: Void, d: number): void {
  const { r } = v;
  const pts: [number, number][] = [[r.s0, r.t0], [r.s1, r.t0], [r.s1, r.t1], [r.s0, r.t1]];
  const i0 = part.vertexCount;
  for (const [s, t] of pts) {
    part.v(f.ox + s * f.sx + d * f.dx, f.oy + t, f.oz + s * f.sz + d * f.dz, f.dx, 0, f.dz, v.u0 + s / v.uw, v.v0 + t / v.vh, t < r.t0 + 0.01 ? 0.9 : 0.6);
  }
  part.tri(i0, i0 + 1, i0 + 2);
  part.tri(i0, i0 + 2, i0 + 3);
}

function slotOpening(r: Rect, floor: number, col: number): Opening {
  return {
    ...r, kind: 'window', win: SLOT, door: null, jambL: true, jambR: true, floor, roomCol: col, roomRow: floor,
    ceilT: r.t1 + 0.3, roomS: (r.s0 + r.s1) / 2, balcony: false, main: false,
  };
}

/** The bay of this run the cars drive in through when no data says where, or -1. */
function entranceBayOf(run: Run, site: Site, bays: readonly Bay[]): number {
  if (run !== site.entranceRun || bays.length === 0) return -1;
  return Math.floor((bays.length - 1) / 2);
}

/**
 * A door for people: the kit's own at the foot of a stair tower, or one of doors.json where that
 * file has it. A record 1.5 m wide or more gets two leaves.
 */
function personDoor(way: Way, cell: number): Opening {
  const width = way.s1 - way.s0;
  const leaves = width >= 1.5 ? 2 : 1;
  const o = slotOpening({ s0: way.s0, s1: way.s1, t0: 0, t1: 2.1 }, 0, cell);
  o.kind = 'door';
  o.door = { ...TOWER_DOOR, w: width / leaves, leaves };
  o.win = null;
  if (way.link) {
    o.link = way.link;
    o.from = 'map';
  }
  return o;
}

export interface GarageDoorway {
  run: Run;
  s0: number;
  s1: number;
  /** The stair door; null for the driveway. */
  door: Opening | null;
  link: DoorLink | null;
}

/** The ways into one volume of a parking garage, as emitGarage builds them: per wall the driveways, then the doors. */
export function garageDoorways(plan: BuildingPlan, vol: Volume): GarageDoorway[] {
  const out: GarageDoorway[] = [];
  const floors = vol.floors;
  if (floors.length < 2) return out;
  const site = garageSite(plan, vol);
  for (const run of vol.runs) {
    if (run.hidden || run.length < 1e-3 || !vol.ground || run.baseT >= 0.05) continue;
    const { bays, doors } = layoutOf(run, site);
    const own = entranceBayOf(run, site, bays);
    bays.forEach((bay, bi) => {
      if (!bay.way && bi !== own) return;
      if (run === site.rampRun && bi >= site.rampFrom && bi < site.rampTo) return;
      const s0 = bay.s0 + CW / 2;
      const s1 = bay.s1 - CW / 2;
      const t0 = floors[0] as number;
      if (t0 >= run.baseT - 1e-6 && (floors[1] as number) - BEAM - t0 >= 0.5 && s1 - s0 >= 1.2) out.push({ run, s0, s1, door: null, link: bay.way?.link ?? null });
    });
    for (const way of doors) {
      const door = personDoor(way, 0);
      out.push({ run, s0: door.s0, s1: door.s1, door, link: way.link });
    }
  }
  return out;
}

/** The records of doors.json a garage could not take, and why. */
export function garageUnplaced(plan: BuildingPlan): { door: DoorLink; why: string }[] {
  const used = new Set<DoorLink>();
  for (const vol of plan.volumes) {
    if (vol.roofbox || !vol.ground) continue;
    for (const g of garageDoorways(plan, vol)) if (g.link) used.add(g.link);
  }
  const out: { door: DoorLink; why: string }[] = [];
  for (const c of plan.links) {
    if (used.has(c.link)) continue;
    out.push({ door: c.link, why: locateLink(plan, c) ? 'the garage wall there cannot take it: a stair tower, another way in or the end of the wall is in the way' : 'no wall within 3 m faces that way' });
  }
  return out;
}

export function emitGarage(ctx: EmitCtx, vol: Volume, index: number): void {
  const { w, plan, lod } = ctx;
  const spec = plan.spec;
  const site = garageSite(plan, vol);
  const floors = vol.floors;
  const nLevels = Math.max(0, floors.length - 1);
  const sp = Math.max(0.9, vol.H - vol.deckT);
  const wallPart = w.part(spec.wall);
  const voidPart = w.part('garage_void');
  const storey = nLevels > 0 ? ((floors[nLevels] as number) - (floors[0] as number)) / nLevels : 3.2;
  let cell = (plan.seed % 61) + index * 97;

  for (const run of vol.runs) {
    if (run.hidden || run.length < 1e-3) continue;
    const f = runFrame(vol, run);
    const L = run.length;
    const topT = Math.min(...run.top.map((p) => p.t));
    const grounded = vol.ground && run.baseT < 0.05;
    const panel = new WallPanel(L, wallFoot(vol, run), run.top);
    if (grounded) {
      panel.addLevel(0);
      panel.addLevel(1.7);
    }
    const lay = lod < 2 && nLevels > 0 ? layoutOf(run, site) : null;
    const bays = lay ? lay.bays : [];
    const isRamp = run === site.rampRun && bays.length > 0;
    const entranceBay = entranceBayOf(run, site, bays);
    const voids: Void[] = [];
    const slots: Opening[] = [];
    let ramp: Void | null = null;

    for (let k = 0; k < nLevels && bays.length > 0; k++) {
      const ft0 = floors[k] as number;
      const ft1 = floors[k + 1] as number;
      const low = k === 0 && grounded ? 0.9 : sp;
      for (let bi = 0; bi < bays.length; bi++) {
        cell++;
        if (isRamp && bi >= site.rampFrom && bi < site.rampTo) continue;
        const bay = bays[bi] as Bay;
        const open = k === 0 && grounded && (bi === entranceBay || bay.way !== undefined);
        const r: Rect = { s0: bay.s0 + CW / 2, s1: bay.s1 - CW / 2, t0: ft0 + (open ? 0 : low), t1: ft1 - BEAM };
        if (r.t0 < run.baseT - 1e-6 || r.t1 - r.t0 < 0.5 || r.s1 - r.s0 < 1.2) continue;
        if (!panel.addOpening(r)) continue;
        voids.push({ r, u0: cell - r.s0 / (r.s1 - r.s0), uw: r.s1 - r.s0, v0: k - ft0 / (ft1 - ft0), vh: ft1 - ft0, open });
      }
    }
    if (isRamp && nLevels > 0) {
      const r: Rect = {
        s0: (bays[site.rampFrom] as Bay).s0 + CW / 2, s1: (bays[site.rampTo - 1] as Bay).s1 - CW / 2,
        t0: (floors[0] as number) + (grounded ? 0.9 : sp), t1: (floors[nLevels] as number) - BEAM,
      };
      if (r.t0 >= run.baseT && r.t1 - r.t0 > 1.5 && panel.addOpening(r)) ramp = { r, u0: cell, uw: 8.4, v0: 0, vh: storey, open: false };
    }
    // doors for people, then the stair tower stretches: a slot of glass per level above a door or beside none
    if (lay) {
      for (const way of lay.doors) {
        const door = personDoor(way, cell);
        if (panel.addOpening(door)) slots.push(door);
      }
      for (const [has, sc, a] of [[site.towerStart.has(run), TW / 2 - 0.2, 0], [site.towerEnd.has(run), L - TW / 2 + 0.2, L - TW]] as [boolean, number, number][]) {
        if (!has) continue;
        const doorHere = lay.doors.some((d) => d.s1 > a && d.s0 < a + TW);
        for (let k = doorHere ? 1 : 0; k < nLevels; k++) {
          const ft0 = floors[k] as number;
          const ft1 = floors[k + 1] as number;
          const o = slotOpening({ s0: sc - 0.75, s1: sc + 0.75, t0: ft0 + 1.0, t1: ft1 - 0.6 }, k, cell + k);
          if (o.t1 - o.t0 > 0.8 && panel.addOpening(o)) slots.push(o);
        }
      }
    }

    const ao = (s: number, t: number): number => {
      let a = grounded ? 0.62 + 0.38 * Math.max(0, Math.min(1, t / 1.7)) : 1;
      if (run.turn0 < -0.3) a *= 0.8 + 0.2 * Math.min(1, s / 1.3);
      if (run.turn1 < -0.3) a *= 0.8 + 0.2 * Math.min(1, (L - s) / 1.3);
      return a;
    };
    panel.emit(w, f, () => spec.wall, ao);
    for (const o of slots) emitOpening(ctx, f, o);

    if (lod >= 1) {
      // flush: the dark panes fill the holes; the ramp keeps its sloped bands as flat strips
      for (const v of voids) voidQuad(voidPart, f, v, 0);
      if (ramp) {
        voidQuad(voidPart, f, ramp, 0);
        rampBands(wallPart, f, ramp.r, bays, site, floors, sp, 0.03, false);
      }
      continue;
    }

    for (const v of voids) {
      reveals(wallPart, f, v.r, R, true, true, !v.open);
      voidQuad(voidPart, f, v, -R);
      if (v.open) {
        // the driveway runs in over a flush apron
        quadL(w.part('roof_concrete'), f, [v.r.s0, 0.015, 0], [v.r.s1, 0.015, 0], [v.r.s1, 0.015, -R], [v.r.s0, 0.015, -R], [0, 1, 0], [0.9, 0.9, 0.55, 0.55]);
      }
    }
    if (ramp) {
      reveals(wallPart, f, ramp.r, R, true, true, true);
      voidQuad(voidPart, f, ramp, -R);
      rampBands(wallPart, f, ramp.r, bays, site, floors, sp, -0.04, true);
      for (let bi = site.rampFrom + 1; bi < site.rampTo; bi++) {
        const c = (bays[bi] as Bay).s0;
        boxL(wallPart, f, c - CW / 2, c + CW / 2, ramp.r.t0, ramp.r.t1, -R, 0, FACE_FRONT | FACE_LEFT | FACE_RIGHT, 0.8, 0.75);
      }
    }

    // columns standing proud of the spandrels on both sides of every bay, wrapped around outside corners
    if (bays.length > 0) {
      const lines: number[] = [];
      for (const b of bays) {
        if (lines.length === 0 || b.s0 - (lines[lines.length - 1] as number) > 1e-6) lines.push(b.s0);
        lines.push(b.s1);
      }
      for (let i = 0; i < lines.length; i++) {
        const c = lines[i] as number;
        let a = c - CW / 2;
        let b = c + CW / 2;
        let faces = FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP;
        if (i === 0 && a < 0.01) {
          a = 0;
          if (run.turn0 > 0.3) faces &= ~FACE_LEFT;
        }
        if (i === lines.length - 1 && b > L - 0.01) b = run.turn1 > 0.3 ? L + COL_OUT : L;
        const foot = wallFoot(vol, run);
        boxL(wallPart, f, a, b, foot, topT, 0, COL_OUT, faces, grounded ? footAo(0.62, 0.97, foot, topT) : 0.9, 0.97);
      }
    }
  }

  // ---- stair towers above the deck: part of the outline, so they are there at every lod ----
  const yTop = vol.y0 + vol.H;
  const yDeck = vol.y0 + vol.deckT;
  for (const t of site.towers) {
    const up = yTop + TOWER_UP;
    const c: P2 = [t.cx, t.cz];
    const p1: P2 = [c[0] - t.ax * TW, c[1] - t.az * TW];
    const p3: P2 = [c[0] + t.bx * TW, c[1] + t.bz * TW];
    const p2: P2 = [p1[0] + t.bx * TW, p1[1] + t.bz * TW];
    const fi = runFrame(vol, t.inn);
    const fo = runFrame(vol, t.out);
    quadL(wallPart, fi, [t.inn.length - TW, vol.H, 0], [t.inn.length, vol.H, 0], [t.inn.length, vol.H + TOWER_UP, 0], [t.inn.length - TW, vol.H + TOWER_UP, 0], [0, 0, 1], 1);
    quadL(wallPart, fo, [0, vol.H, 0], [TW, vol.H, 0], [TW, vol.H + TOWER_UP, 0], [0, vol.H + TOWER_UP, 0], [0, 0, 1], 1);
    quadW(wallPart, [p1[0], yDeck, p1[1]], [p2[0], yDeck, p2[1]], [p2[0], up, p2[1]], [p1[0], up, p1[1]], [-t.ax, 0, -t.az], [0.65, 0.65, 1, 1]);
    quadW(wallPart, [p2[0], yDeck, p2[1]], [p3[0], yDeck, p3[1]], [p3[0], up, p3[1]], [p2[0], up, p2[1]], [t.bx, 0, t.bz], [0.65, 0.65, 1, 1]);
    quadW(w.part('concrete_light'), [c[0], up, c[1]], [p1[0], up, p1[1]], [p2[0], up, p2[1]], [p3[0], up, p3[1]], [0, 1, 0], 1);
    if (lod === 0) {
      // the door out onto the deck
      const fd = makeFrame(p2[0], p2[1], p3[0], p3[1], yDeck, 0);
      const flip = fd.dx * t.bx + fd.dz * t.bz < 0;
      const ff = flip ? makeFrame(p3[0], p3[1], p2[0], p2[1], yDeck, 0) : fd;
      boxL(w.part('door_metal'), ff, TW / 2 - 0.47, TW / 2 + 0.47, 0.02, 2.1, 0, 0.035, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP, 0.7, 0.9);
    }
  }

  emitFlatRoof(ctx, vol);

  // ---- light poles on the top deck, unless lidar saw the real ones (those are the plan's masts) ----
  if (lod === 0 && vol.main && polyArea(vol.poly) > 1200 && plan.masts.length === 0) {
    const r = vol.roof.rect;
    const f = makeFrame(r.cx, r.cz, r.cx + r.ux, r.cz + r.uz, yDeck, 0);
    const rows = r.hv > 22 ? [-r.hv / 2, r.hv / 2] : [0];
    const pole = w.part('equip_dark');
    const lamp = w.part('equip');
    let count = 0;
    for (const v of rows) {
      const nAlong = Math.max(1, Math.floor((r.hu * 2 - 14) / 20) + 1);
      for (let i = 0; i < nAlong && count < 16; i++) {
        const u = nAlong === 1 ? 0 : -r.hu + 7 + ((r.hu * 2 - 14) * i) / (nAlong - 1);
        const x = f.ox + u * f.sx + v * f.dx;
        const z = f.oz + u * f.sz + v * f.dz;
        if (!pointInPoly(x, z, vol.poly) || distToPolyEdges(x, z, vol.poly) < 3) continue;
        if (site.towers.some((t) => Math.hypot(x - t.cx, z - t.cz) < TW * 1.7)) continue;
        boxL(pole, f, u - 0.3, u + 0.3, 0, 0.6, v - 0.3, v + 0.3, FACE_SIDES | FACE_TOP, 0.6, 0.85);
        boxL(pole, f, u - 0.07, u + 0.07, 0.6, 6.2, v - 0.07, v + 0.07, FACE_SIDES, 0.85, 1);
        boxL(lamp, f, u - 0.16, u + 0.16, 6.2, 6.34, v - 0.95, v + 0.95, FACE_ALL, 0.8, 1);
        count++;
      }
    }
  }
}

/**
 * The sloped spandrels of the ramp: one band per level, rising a storey over the length of the opening.
 * The opening cuts each band off at its top and bottom, so a band is split wherever one of its edges
 * meets them: every piece is then a flat quad, or a triangle where the band runs out.
 */
function rampBands(part: PartBuf, f: Frame, r: Rect, bays: Bay[], site: Site, floors: number[], sp: number, d: number, deep: boolean): void {
  const n = floors.length - 1;
  const span = r.s1 - r.s0;
  if (span < 1e-6) return;
  const clampT = (y: number): number => Math.max(r.t0, Math.min(r.t1, y));
  for (let k = 0; k < n; k++) {
    const y0 = floors[k] as number;
    const rise = (floors[k + 1] as number) - y0;
    const yAt = (s: number): number => y0 + (rise * (s - r.s0)) / span;
    for (let bi = site.rampFrom; bi < site.rampTo; bi++) {
      const bay = bays[bi] as Bay;
      const a = Math.max(r.s0, bay.s0 + CW / 2);
      const b = Math.min(r.s1, bay.s1 - CW / 2);
      if (b - a < 0.5) continue;
      const cuts = [a, b];
      if (rise > 1e-6) {
        for (const y of [r.t0 + BEAM, r.t1 + BEAM, r.t0 - sp, r.t1 - sp]) {
          const s = r.s0 + ((y - y0) * span) / rise;
          if (s > a + 0.02 && s < b - 0.02) cuts.push(s);
        }
        cuts.sort((p, q) => p - q);
      }
      for (let i = 0; i + 1 < cuts.length; i++) {
        const sa = cuts[i] as number;
        const sb = cuts[i + 1] as number;
        if (sb - sa < 0.02) continue;
        const la = clampT(yAt(sa) - BEAM);
        const lb = clampT(yAt(sb) - BEAM);
        const ha = clampT(yAt(sa) + sp);
        const hb = clampT(yAt(sb) + sp);
        const openA = ha - la > 1e-3;
        const openB = hb - lb > 1e-3;
        if (!openA && !openB) continue;
        if (openA && openB) quadL(part, f, [sa, la, d], [sb, lb, d], [sb, hb, d], [sa, ha, d], [0, 0, 1], [0.8, 0.8, 0.95, 0.95]);
        else if (openA) triL(part, f, [sa, la, d], [sb, lb, d], [sa, ha, d], [0, 0, 1], [0.8, 0.8, 0.95]);
        else triL(part, f, [sa, la, d], [sb, lb, d], [sb, hb, d], [0, 0, 1], [0.8, 0.8, 0.95]);
        if (!deep) continue;
        // top and underside, except where they lie in the head or the sill of the opening
        if (Math.min(ha, hb) < r.t1 - 1e-3) {
          const sl = (hb - ha) / (sb - sa);
          const nl = Math.hypot(1, sl);
          quadL(part, f, [sa, ha, d], [sb, hb, d], [sb, hb, -R], [sa, ha, -R], [-sl / nl, 1 / nl, 0], [0.95, 0.95, 0.7, 0.7]);
        }
        if (Math.max(la, lb) > r.t0 + 1e-3) {
          const sl = (lb - la) / (sb - sa);
          const nl = Math.hypot(1, sl);
          quadL(part, f, [sa, la, d], [sb, lb, d], [sb, lb, -R], [sa, la, -R], [sl / nl, -1 / nl, 0], [0.6, 0.6, 0.45, 0.45]);
        }
      }
    }
  }
}

// ---------- canopy ----------

export function emitCanopyStructure(ctx: EmitCtx, vol: Volume): void {
  const { w, plan, lod } = ctx;
  const spec = plan.spec;
  const H = vol.H;
  const th = Math.min(0.3, Math.max(0.08, H * 0.22));
  const yTop = vol.y0 + H;
  const yBot = yTop - th;
  const uvOff = (plan.seed % 83) * 0.29;
  const { points, tris } = triangulate(vol.poly);
  const top = w.part(spec.roofMat);
  const under = w.part(spec.soffitMat);
  const fascia = w.part(spec.wall);
  for (let i = 0; i + 2 < tris.length; i += 3) {
    const a = points[tris[i] as number] as P2;
    const b = points[tris[i + 1] as number] as P2;
    const c = points[tris[i + 2] as number] as P2;
    triW(top, [a[0], yTop, a[1]], [b[0], yTop, b[1]], [c[0], yTop, c[1]], [0, 1, 0], 1, uvOff);
    triW(under, [a[0], yBot, a[1]], [b[0], yBot, b[1]], [c[0], yBot, c[1]], [0, -1, 0], 0.55, uvOff);
  }
  for (const run of vol.runs) {
    if (run.length < 1e-3) continue;
    const f = runFrame(vol, run);
    quadL(fascia, f, [0, H - th, 0], [run.length, H - th, 0], [run.length, H, 0], [0, H, 0], [0, 0, 1], [0.85, 0.85, 1, 1]);
  }
  if (lod === 2 || H - th < 0.5) return;

  // posts: inside each outside corner, and along the long edges
  const ring = vol.rings[0] as P2[];
  const dirs = miterDirs(ring);
  const inset = 0.35;
  const half = 0.09;
  const spots: P2[] = [];
  const outerRuns = vol.runs.filter((r) => r.ring === 0);
  outerRuns.forEach((run, i) => {
    if (run.turn0 > 0.3) {
      const m = dirs[i] as [number, number];
      spots.push([run.ax - m[0] * inset, run.az - m[1] * inset]);
    }
    const extra = Math.floor(run.length / 6.5);
    for (let k = 1; k <= extra; k++) {
      const s = (run.length * k) / (extra + 1);
      spots.push([run.ax + ((run.bx - run.ax) * s) / run.length - run.nx * inset, run.az + ((run.bz - run.az) * s) / run.length - run.nz * inset]);
    }
  });
  const post = w.part('frame_alu');
  const r = vol.roof.rect;
  const f = makeFrame(0, 0, r.ux, r.uz, vol.y0, 0);
  const placed: P2[] = [];
  for (const p of spots) {
    if (placed.length >= 24) break;
    if (!pointInPoly(p[0], p[1], vol.poly)) continue;
    if (placed.some((q) => Math.hypot(q[0] - p[0], q[1] - p[1]) < 1.2)) continue;
    placed.push(p);
    const s = p[0] * f.sx + p[1] * f.sz;
    const d = p[0] * f.dx + p[1] * f.dz;
    boxL(post, f, s - half, s + half, 0, H - th, d - half, d + half, FACE_SIDES, 0.6, 0.75);
    if (lod === 0) boxL(w.part('concrete'), f, s - half * 1.8, s + half * 1.8, 0, 0.12, d - half * 1.8, d + half * 1.8, FACE_SIDES | FACE_TOP, 0.6, 0.8);
  }
}
