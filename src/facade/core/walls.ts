/**
 * Walls and what sits in them: the cut wall grid of each run, then the geometry of every
 * opening (recessed glass, frame, sill, mullions, doors), or its flush pane at lod 1.
 */
import { FACE_BOTTOM, FACE_FRONT, FACE_LEFT, FACE_RIGHT, FACE_TOP, boxL, makeFrame, quadL, type Frame, type MeshWriter, type PartBuf, type V3 } from './mesh';
import { WallPanel, type Rect } from './panel';
import type { BuildingPlan, Opening, Run, Volume } from './plan';
import type { DoorSpec, StyleSpec, WindowSpec } from './styles';

/**
 * How much is spent on openings and trim. 3 full; 2 no returns or sill boxes; 1 glass and thin bars;
 * 0 flush panes in a cut wall; -1 also without thin bands and pilasters, balconies reduced to a slab
 * and a panel; -2 also with the wall left whole behind the windows and their panes laid just in front
 * of it (doors are still cut).
 */
export type Detail = -2 | -1 | 0 | 1 | 2 | 3;

export interface EmitCtx {
  w: MeshWriter;
  plan: BuildingPlan;
  lod: 0 | 1 | 2;
  detail: Detail;
  /** See FacadeOptions.doorways. */
  doorways: 'leaf' | 'dark' | 'open';
  /** The wall material of the run being emitted, when a FacadeSpec side rule gave it its own. */
  wall?: string;
  /** How open balcony railings are drawn; without it, the form the detail level asks for (`naturalRail`). */
  rail?: 'pickets' | 'rails' | 'light' | 'bare';
}

/** The wall material of a run: its own (a FacadeSpec side rule) or the style's. */
export function runWall(spec: StyleSpec, run: Run): string {
  return run.wall ?? spec.wall;
}

/** A material on a run: whatever is made of the style's wall is made of the run's wall there. */
export function matOn(spec: StyleSpec, run: Run, mat: string): string {
  return run.wall !== null && mat === spec.wall ? run.wall : mat;
}

/**
 * How far a pane stands in front of a wall that was not cut for it (detail -2). Far too little to
 * keep the two apart in the depth buffer at a distance: the glass material carries a polygon offset
 * for that (see materials.ts).
 */
const PANE_OUT = 0.03;

/** Openings that are glass from edge to edge: the ones detail -2 lays over the wall instead of cutting. */
const isPane = (o: Opening): boolean => o.kind === 'window' || o.kind === 'balcony_door' || o.kind === 'storefront';

/** Side length of one room cell of the fake interior, in UV meters. See README: glass UVs. */
export const ROOM = 4;

const smooth = (a: number, b: number, x: number): number => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

export { topAt };

/** Where a wall begins: in the ground when it stands on it, else where the lower neighbour's roof is. */
export function wallFoot(vol: Volume, run: Run): number {
  return vol.ground && run.baseT < 0.05 ? Math.min(0, run.footT) : run.baseT;
}

/**
 * Ambient occlusion for the bottom of a box that now starts at `foot` under the ground, chosen so the
 * value at the ground line stays `aoGround` when it runs straight up to `aoTop` at `top`.
 */
export function footAo(aoGround: number, aoTop: number, foot: number, top: number): number {
  return foot < 0 && top > 0.5 ? Math.max(0.2, aoGround + ((aoTop - aoGround) * foot) / top) : aoGround;
}

export function runFrame(vol: Volume, run: Run): Frame {
  return makeFrame(run.ax, run.az, run.bx, run.bz, vol.y0, run.uOff, 0);
}

function topAt(run: Run, s: number): number {
  const p = run.top;
  for (let i = 0; i + 1 < p.length; i++) {
    const a = p[i] as { s: number; t: number };
    const b = p[i + 1] as { s: number; t: number };
    if (s <= b.s + 1e-6) {
      const k = b.s - a.s > 1e-9 ? (s - a.s) / (b.s - a.s) : 0;
      return a.t + (b.t - a.t) * Math.min(1, Math.max(0, k));
    }
  }
  return (p[p.length - 1] as { t: number }).t;
}

/** Wall material by height: plinth, wall, gable. */
function wallMaterial(spec: StyleSpec, vol: Volume, run: Run): (t: number) => string {
  const baseH = vol.ground && run.baseT < 0.05 ? spec.baseH : 0;
  const wall = runWall(spec, run);
  const base = matOn(spec, run, spec.baseMat);
  const gable = matOn(spec, run, spec.gableWall);
  return (t) => (t < baseH ? base : t > vol.H + 0.005 ? gable : wall);
}

/** Ambient occlusion on a wall: dark at the ground, under eaves and in inside corners. */
function wallAo(spec: StyleSpec, vol: Volume, run: Run, straightFoot = false): (s: number, t: number) => number {
  const grounded = vol.ground && run.baseT < 0.05;
  const overhang = vol.roof.kind !== 'flat' ? Math.max(spec.eave, 0.2) : spec.pent ? 0.4 : 0;
  const L = run.length;
  return (s, t) => {
    let a = 1;
    // Far away the part under the ground has no row of its own: its lowest point is shaded so that the
    // straight line up to the 1.7 m row passes the ground line as dark as it should be (or as near as 0 allows).
    if (grounded) a *= t < 0 && straightFoot ? Math.max(0, 0.6 + (0.4 * t) / 1.7) : 0.6 + 0.4 * smooth(0, 1.7, t);
    else if (run.baseT > 0.05) a *= 0.72 + 0.28 * smooth(0, 1.0, t - run.baseT);
    if (overhang > 0) a *= 0.7 + 0.3 * smooth(0, 0.5 + overhang, topAt(run, s) - t);
    if (run.turn0 < -0.3) a *= 0.76 + 0.24 * smooth(0, 1.3, s);
    if (run.turn1 < -0.3) a *= 0.76 + 0.24 * smooth(0, 1.3, L - s);
    return a;
  };
}

export function emitWalls(ctx: EmitCtx, vol: Volume): void {
  const { spec } = ctx.plan;
  for (const run of vol.runs) {
    if (run.hidden || run.length < 1e-3) continue;
    const f = runFrame(vol, run);
    const panel = new WallPanel(run.length, wallFoot(vol, run), run.top);
    const topMin = panel.tTopMin;
    if (vol.ground && run.baseT < 0.05) {
      // the ground line keeps its own row, so the part under the ground costs two triangles and the shading above it stays as it was
      if (ctx.lod < 2) panel.addLevel(0);
      if (spec.baseH > 0.02 && ctx.lod < 2) panel.addLevel(spec.baseH);
      panel.addLevel(1.7);
    } else if (run.baseT > 0.05) {
      panel.addLevel(run.baseT + 1.0);
    }
    if (vol.roof.kind !== 'flat' || spec.pent) panel.addLevel(topMin - 0.5 - spec.eave);
    if (ctx.lod < 2) for (const t of vol.floors) panel.addLevel(t);
    if (run.length > 3.2) {
      if (run.turn0 < -0.3) panel.addBreak(1.3);
      if (run.turn1 < -0.3) panel.addBreak(run.length - 1.3);
    }
    // The plan only keeps openings that fit, so addOpening accepts them all; the check stays as a guard.
    const cut: Opening[] = [];
    if (ctx.lod < 2) for (const o of run.openings) if ((ctx.detail <= -2 && isPane(o)) || panel.addOpening(o)) cut.push(o);
    let material = wallMaterial(spec, vol, run);
    if (ctx.lod === 2 && panel.tBottom < 0) {
      // without a row at the ground line the lowest band is judged where its part above the ground lies
      const above = material;
      const mid = Math.min(0.85, vol.H / 2);
      material = (t) => above(t < mid ? mid : t);
    }
    panel.emit(ctx.w, f, material, wallAo(spec, vol, run, ctx.lod === 2));
    if (run.wall !== null) ctx.wall = run.wall;
    for (const o of cut) emitOpening(ctx, f, o);
    delete ctx.wall;
  }
}

// ---------- glass ----------

/** UV of a glass point: meters, arranged so the shader can find the room behind the pane. */
export function glassUv(o: Opening): (s: number, t: number) => [number, number] {
  const u0 = ROOM * o.roomCol + ROOM / 2 - o.roomS;
  const v0 = ROOM * (o.roomRow + 1) - o.ceilT;
  return (s, t) => [u0 + s, v0 + t];
}

function glassQuad(part: PartBuf, f: Frame, r: Rect, d: number, uv: (s: number, t: number) => [number, number], aoLo = 0.92, aoHi = 0.7): void {
  const pts: [number, number, number][] = [[r.s0, r.t0, aoLo], [r.s1, r.t0, aoLo], [r.s1, r.t1, aoHi], [r.s0, r.t1, aoHi]];
  const i0 = part.vertexCount;
  for (const [s, t, ao] of pts) {
    const q = uv(s, t);
    part.v(f.ox + s * f.sx + d * f.dx, f.oy + t, f.oz + s * f.sz + d * f.dz, f.dx, 0, f.dz, q[0], q[1], ao);
  }
  part.tri(i0, i0 + 1, i0 + 2);
  part.tri(i0, i0 + 2, i0 + 3);
}

/** A flat quad whose texture runs sideways (u up the wall): sectional and roll-up doors, louvers. */
function ribbedQuad(part: PartBuf, f: Frame, r: Rect, d: number, scale: number, ao = 0.9): void {
  const pts: [number, number][] = [[r.s0, r.t0], [r.s1, r.t0], [r.s1, r.t1], [r.s0, r.t1]];
  const i0 = part.vertexCount;
  for (const [s, t] of pts) part.v(f.ox + s * f.sx + d * f.dx, f.oy + t, f.oz + s * f.sz + d * f.dz, f.dx, 0, f.dz, t * scale, s * scale, ao);
  part.tri(i0, i0 + 1, i0 + 2);
  part.tri(i0, i0 + 2, i0 + 3);
}

/** The four faces lining a recess, from the wall plane back to depth r. */
export function reveals(part: PartBuf, f: Frame, o: Rect, r: number, left: boolean, right: boolean, bottom: boolean, top = true): void {
  if (r < 0.005) return;
  if (top) quadL(part, f, [o.s0, o.t1, 0], [o.s1, o.t1, 0], [o.s1, o.t1, -r], [o.s0, o.t1, -r], [0, -1, 0], [0.82, 0.82, 0.5, 0.5]);
  if (bottom) quadL(part, f, [o.s0, o.t0, 0], [o.s1, o.t0, 0], [o.s1, o.t0, -r], [o.s0, o.t0, -r], [0, 1, 0], [0.95, 0.95, 0.72, 0.72]);
  if (left) quadL(part, f, [o.s0, o.t0, 0], [o.s0, o.t1, 0], [o.s0, o.t1, -r], [o.s0, o.t0, -r], [1, 0, 0], [0.9, 0.85, 0.55, 0.62]);
  if (right) quadL(part, f, [o.s1, o.t0, 0], [o.s1, o.t1, 0], [o.s1, o.t1, -r], [o.s1, o.t0, -r], [-1, 0, 0], [0.9, 0.85, 0.55, 0.62]);
}

/** A flat bar on the plane d, with optional returns back to the glass at depth `back`. */
function bar(part: PartBuf, f: Frame, s0: number, s1: number, t0: number, t1: number, d: number, back: number, returns: number): void {
  if (s1 - s0 < 1e-4 || t1 - t0 < 1e-4) return;
  boxL(part, f, s0, s1, t0, t1, back, d, FACE_FRONT | returns, 0.88, 0.8);
}

interface Glaze {
  r: number;
  fw: number;
  glass: string;
  frame: string;
  revealMat: string;
  /** Interior mullion centre lines. */
  cols: number[];
  /** Interior bar heights. */
  rows: number[];
  jambL: boolean;
  jambR: boolean;
  bottomReveal: boolean;
  uv: (s: number, t: number) => [number, number];
}

/** Recessed glass with frame, mullions and bars. */
function glazing(ctx: EmitCtx, f: Frame, o: Rect, g: Glaze): void {
  const { w, detail } = ctx;
  const r = g.r;
  reveals(w.part(g.revealMat), f, o, r, g.jambL, g.jambR, g.bottomReveal);
  glassQuad(w.part(g.glass), f, o, -r, g.uv);
  const fp = w.part(g.frame);
  const fd = detail >= 2 ? Math.min(0.05, Math.max(0.02, r * 0.55)) : 0.015;
  const d = -r + fd;
  const fw = g.fw;
  const mw = Math.max(0.04, fw * 0.8);
  const deep = detail >= 3;
  if (detail >= 2) {
    bar(fp, f, o.s0, o.s1, o.t1 - fw, o.t1, d, -r, deep ? FACE_BOTTOM : 0);
    bar(fp, f, o.s0, o.s1, o.t0, o.t0 + fw, d, -r, deep ? FACE_TOP : 0);
    if (g.jambL) bar(fp, f, o.s0, o.s0 + fw, o.t0 + fw, o.t1 - fw, d, -r, deep ? FACE_RIGHT : 0);
    if (g.jambR) bar(fp, f, o.s1 - fw, o.s1, o.t0 + fw, o.t1 - fw, d, -r, deep ? FACE_LEFT : 0);
  }
  const inset = detail >= 2 ? fw : 0;
  // A pane that continues into the next one carries half of the shared mullion on that side.
  if (!g.jambL) bar(fp, f, o.s0, o.s0 + mw * 0.75, o.t0 + inset, o.t1 - inset, d, -r, deep ? FACE_RIGHT : 0);
  if (!g.jambR) bar(fp, f, o.s1 - mw * 0.75, o.s1, o.t0 + inset, o.t1 - inset, d, -r, deep ? FACE_LEFT : 0);
  for (const c of g.cols) bar(fp, f, c - mw / 2, c + mw / 2, o.t0 + inset, o.t1 - inset, d, -r, deep ? FACE_LEFT | FACE_RIGHT : 0);
  for (const t of g.rows) bar(fp, f, o.s0 + inset, o.s1 - inset, t - mw / 2, t + mw / 2, d, -r, deep ? FACE_TOP | FACE_BOTTOM : 0);
}

function evenSplits(a: number, b: number, n: number): number[] {
  const out: number[] = [];
  for (let i = 1; i < n; i++) out.push(a + ((b - a) * i) / n);
  return out;
}

// ---------- openings ----------

export function emitOpening(ctx: EmitCtx, f: Frame, o: Opening): void {
  const { w, plan } = ctx;
  const spec = plan.spec;
  const flush = ctx.lod >= 1 || ctx.detail <= 0;
  const pd = ctx.detail <= -2 ? PANE_OUT : 0;
  const uv = glassUv(o);

  if (o.kind === 'garage_door' || o.kind === 'rollup') {
    const mat = o.kind === 'garage_door' ? 'garage_door' : 'rollup_door';
    const scale = o.kind === 'garage_door' ? 0.6 : 3.0;
    if (flush) {
      ribbedQuad(w.part(mat), f, o, 0, scale);
      return;
    }
    const r = o.kind === 'garage_door' ? 0.07 : 0.12;
    reveals(w.part(ctx.wall ?? spec.wall), f, o, r, true, true, false);
    ribbedQuad(w.part(mat), f, o, -r, scale, 0.85);
    if (ctx.detail >= 2) casing(w.part(o.kind === 'garage_door' ? spec.trim : 'door_metal'), f, o, 0.1, 0.022, false);
    return;
  }

  if (o.kind === 'door' && o.door) {
    emitDoor(ctx, f, o, o.door, uv);
    return;
  }

  if (o.kind === 'storefront') {
    const sf = spec.storefront;
    const glass = sf ? sf.glass : 'glass_store';
    if (flush) {
      glassQuad(w.part(glass), f, o, pd, uv, 0.95, 0.85);
      return;
    }
    const n = Math.max(1, Math.round((o.s1 - o.s0) / (sf ? sf.mullionEvery : 1.5)));
    const rows = o.t1 - o.t0 > 2.5 ? [o.t0 + (o.t1 - o.t0) * 0.78] : [];
    glazing(ctx, f, o, {
      r: o.recess ?? 0.1, fw: 0.06, glass, frame: sf ? sf.frame : 'frame_alu', revealMat: ctx.wall ?? spec.wall,
      cols: evenSplits(o.s0, o.s1, n), rows, jambL: o.jambL, jambR: o.jambR, bottomReveal: true, uv,
    });
    return;
  }

  // window or balcony door
  const ws = o.win as WindowSpec;
  if (flush) {
    glassQuad(w.part(ws.glass), f, o, pd, uv, 0.95, 0.85);
    return;
  }
  const width = o.s1 - o.s0;
  const nCols = ws.mode === 'ribbon' && o.kind === 'window' ? Math.max(1, Math.round(width / ws.colEvery)) : Math.max(1, ws.cols);
  const rows: number[] = [];
  if (ws.rows === 2) rows.push(o.t0 + (o.t1 - o.t0) * ws.rowSplit);
  else if (ws.rows > 2) rows.push(...evenSplits(o.t0, o.t1, ws.rows));
  const casingOut = ws.casing > 0 ? 0.022 : 0;
  glazing(ctx, f, o, {
    r: ws.reveal, fw: ws.frameW, glass: ws.glass, frame: ws.frame, revealMat: ws.casing > 0 ? spec.trim : (ctx.wall ?? spec.wall),
    cols: evenSplits(o.s0, o.s1, nCols), rows, jambL: o.jambL, jambR: o.jambR, bottomReveal: true, uv,
  });
  if (ctx.detail >= 2 && ws.casing > 0 && o.kind === 'window') casing(w.part(spec.trim), f, o, ws.casing, casingOut, true);
  if (ctx.detail >= 2 && ws.sillBox && o.kind === 'window') {
    const e = 0.06 + ws.casing;
    const out = 0.05 + casingOut;
    const faces = FACE_FRONT | FACE_TOP | FACE_BOTTOM | (o.jambL ? FACE_LEFT : 0) | (o.jambR ? FACE_RIGHT : 0);
    boxL(w.part(ws.sillMat === spec.wall ? (ctx.wall ?? spec.wall) : ws.sillMat), f, o.s0 - (o.jambL ? e : 0), o.s1 + (o.jambR ? e : 0), o.t0 - 0.07, o.t0, 0, out, ctx.detail >= 3 ? faces : FACE_FRONT | FACE_TOP, 0.7, 0.95);
  }
  if (ctx.detail >= 3 && ws.lintel > 0 && o.kind === 'window') {
    boxL(w.part(ws.sillMat), f, o.s0 - 0.12, o.s1 + 0.12, o.t1, o.t1 + ws.lintel, 0, 0.03, FACE_FRONT | FACE_TOP | FACE_BOTTOM | FACE_LEFT | FACE_RIGHT, 0.85, 0.95);
  }
}

/** Flat trim boards around an opening: two sides and a head (and optionally an apron under the sill). */
function casing(part: PartBuf, f: Frame, o: Rect, cw: number, out: number, apron: boolean): void {
  boxL(part, f, o.s0 - cw, o.s0, o.t0, o.t1, 0, out, FACE_FRONT | FACE_LEFT, 0.9, 0.9);
  boxL(part, f, o.s1, o.s1 + cw, o.t0, o.t1, 0, out, FACE_FRONT | FACE_RIGHT, 0.9, 0.9);
  boxL(part, f, o.s0 - cw - 0.02, o.s1 + cw + 0.02, o.t1, o.t1 + cw * 1.15, 0, out + 0.008, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.88, 0.92);
  if (apron) boxL(part, f, o.s0 - cw * 0.6, o.s1 + cw * 0.6, o.t0 - 0.07 - cw * 0.9, o.t0 - 0.07, 0, out, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_BOTTOM, 0.8, 0.8);
}

/** Width of the members of a door frame. */
const DOOR_FW = 0.06;

/** How a doorway divides into leaves, sidelights and a transom. */
function doorLayout(o: Opening, d: DoorSpec): { leavesW: number; l0: number; l1: number; dTop: number; hasTransom: boolean; hasSide: boolean } {
  const c = (o.s0 + o.s1) / 2;
  const leavesW = Math.min(d.w * d.leaves, o.s1 - o.s0);
  const l0 = c - leavesW / 2;
  const dTop = Math.min(o.t0 + d.h, o.t1);
  return { leavesW, l0, l1: c + leavesW / 2, dTop, hasTransom: o.t1 - dTop > 0.12, hasSide: l0 - o.s0 > 0.15 };
}

/** One closed door leaf in the coordinates of its wall. */
export interface LeafRect extends Rect {
  /** Plane of its back face (negative = behind the face of the wall). */
  d: number;
  /** The edge it hangs on: double doors meet in the middle, a single leaf hangs on its right. */
  hingeS: number;
}

export function leafRect(o: Opening, d: DoorSpec, i: number): LeafRect {
  const { leavesW, l0, dTop, hasTransom, hasSide } = doorLayout(o, d);
  const lw = leavesW / d.leaves;
  const s0 = l0 + lw * i + (i === 0 && !hasSide && o.jambL ? DOOR_FW : 0.006);
  const s1 = l0 + lw * (i + 1) - (i === d.leaves - 1 && !hasSide && o.jambR ? DOOR_FW : 0.006);
  return { s0, s1, t0: o.t0 + 0.012, t1: dTop - (hasTransom ? DOOR_FW / 2 : DOOR_FW), d: -d.recess, hingeS: d.leaves === 2 && i === 0 ? s0 : s1 };
}

/** The geometry of one closed leaf. `deep` adds the returns, the sunk panels and the handle. */
export function emitLeaf(w: MeshWriter, f: Frame, o: Opening, d: DoorSpec, i: number, uv: (s: number, t: number) => [number, number], deep: boolean): void {
  const { s0: a, s1: b, t0, t1 } = leafRect(o, d, i);
  const r = d.recess;
  const ret = (faces: number) => (deep ? faces : 0);
  if (d.glazed) {
    const st = 0.09;
    const lp = w.part(d.mat);
    glassQuad(w.part(d.glass), f, { s0: a + st, s1: b - st, t0: t0 + 0.22, t1: t1 - st }, -r, uv);
    const dl = -r + 0.035;
    bar(lp, f, a, a + st, t0, t1, dl, -r, ret(FACE_RIGHT | FACE_LEFT));
    bar(lp, f, b - st, b, t0, t1, dl, -r, ret(FACE_LEFT | FACE_RIGHT));
    bar(lp, f, a + st, b - st, t1 - st, t1, dl, -r, ret(FACE_BOTTOM));
    bar(lp, f, a + st, b - st, t0, t0 + 0.22, dl, -r, ret(FACE_TOP));
    if (deep) {
      // pull handle
      const hx = i === 0 && d.leaves === 2 ? b - st * 0.55 : a + st * 0.45;
      boxL(w.part('frame_alu'), f, hx - 0.012, hx + 0.012, t0 + 0.85, t0 + 1.25, dl, dl + 0.05, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.8, 0.8);
    }
  } else {
    panelDoor(w.part(d.mat), f, a, b, t0, t1, -r + 0.02, deep);
    if (deep) {
      const hx = i === 0 && d.leaves === 2 ? b - 0.09 : a + 0.09;
      boxL(w.part('frame_alu'), f, hx - 0.025, hx + 0.025, t0 + 0.95, t0 + 1.05, -r + 0.02, -r + 0.07, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.8, 0.8);
    }
  }
}

/** How far the dark lobby behind a doorway without a leaf goes in. */
const LOBBY_DEPTH = 0.9;

/** What shows through a doorway whose leaf is drawn elsewhere: a dark box a little way in. */
function darkLobby(w: MeshWriter, f: Frame, r: Rect, d: number): void {
  const part = w.part('doorway_dark');
  const back: Frame = { ...f, ox: f.ox + d * f.dx, oz: f.oz + d * f.dz };
  reveals(part, back, r, LOBBY_DEPTH, true, true, true, true);
  quadL(part, back, [r.s0, r.t0, -LOBBY_DEPTH], [r.s1, r.t0, -LOBBY_DEPTH], [r.s1, r.t1, -LOBBY_DEPTH], [r.s0, r.t1, -LOBBY_DEPTH], [0, 0, 1], 0.4);
}

function emitDoor(ctx: EmitCtx, f: Frame, o: Opening, d: DoorSpec, uv: (s: number, t: number) => [number, number]): void {
  const { w, plan } = ctx;
  const spec = plan.spec;
  const flush = ctx.lod >= 1 || ctx.detail <= 0;
  const { l0, l1, dTop, hasTransom, hasSide } = doorLayout(o, d);
  const leaf = ctx.doorways === 'leaf';
  // where the leaves stand, as one rectangle: what is left open when they are drawn elsewhere
  const first = leafRect(o, d, 0);
  const way: Rect = { s0: first.s0, s1: leafRect(o, d, d.leaves - 1).s1, t0: first.t0, t1: first.t1 };

  if (flush) {
    if (d.glazed && leaf) {
      glassQuad(w.part(d.glass), f, o, 0, uv, 0.95, 0.85);
    } else {
      if (leaf) quadL(w.part(d.mat), f, [l0, o.t0, 0], [l1, o.t0, 0], [l1, dTop, 0], [l0, dTop, 0], [0, 0, 1], 0.9);
      else if (ctx.doorways === 'dark') quadL(w.part('doorway_dark'), f, [l0, o.t0, 0], [l1, o.t0, 0], [l1, dTop, 0], [l0, dTop, 0], [0, 0, 1], 0.6);
      if (hasTransom) glassQuad(w.part(d.glass), f, { s0: o.s0, s1: o.s1, t0: dTop, t1: o.t1 }, 0, uv, 0.9, 0.85);
      if (hasSide) {
        glassQuad(w.part(d.glass), f, { s0: o.s0, s1: l0, t0: o.t0, t1: dTop }, 0, uv, 0.95, 0.9);
        glassQuad(w.part(d.glass), f, { s0: l1, s1: o.s1, t0: o.t0, t1: dTop }, 0, uv, 0.95, 0.9);
      }
    }
    return;
  }

  const r = d.recess;
  const deep = ctx.detail >= 3;
  reveals(w.part(ctx.wall ?? spec.wall), f, o, r, o.jambL, o.jambR, false);
  // threshold
  quadL(w.part('concrete'), f, [o.s0, o.t0 + 0.012, 0], [o.s1, o.t0 + 0.012, 0], [o.s1, o.t0 + 0.012, -r], [o.s0, o.t0 + 0.012, -r], [0, 1, 0], [0.85, 0.85, 0.6, 0.6]);

  const fp = w.part(d.frame);
  const fw = DOOR_FW;
  const fd = Math.min(0.05, Math.max(0.02, r * 0.4));
  const dPlane = -r + fd;
  const ret = (faces: number) => (deep ? faces : 0);
  const gp = w.part(d.glass);

  // head of the door frame, and the transom above it
  if (hasTransom) {
    glassQuad(gp, f, { s0: o.s0, s1: o.s1, t0: dTop, t1: o.t1 }, -r, uv, 0.85, 0.7);
    bar(fp, f, o.s0, o.s1, dTop - fw / 2, dTop + fw / 2, dPlane, -r, ret(FACE_TOP | FACE_BOTTOM));
    bar(fp, f, o.s0, o.s1, o.t1 - fw, o.t1, dPlane, -r, ret(FACE_BOTTOM));
    if (o.s1 - o.s0 > 2.2) for (const m of evenSplits(o.s0, o.s1, Math.round((o.s1 - o.s0) / 1.1))) bar(fp, f, m - 0.025, m + 0.025, dTop + fw / 2, o.t1 - fw, dPlane, -r, 0);
  } else {
    bar(fp, f, o.s0, o.s1, dTop - fw, dTop, dPlane, -r, ret(FACE_BOTTOM));
  }
  // sidelights
  if (hasSide) {
    glassQuad(gp, f, { s0: o.s0, s1: l0, t0: o.t0, t1: dTop }, -r, uv);
    glassQuad(gp, f, { s0: l1, s1: o.s1, t0: o.t0, t1: dTop }, -r, uv);
    bar(fp, f, l0 - fw, l0, o.t0, dTop, dPlane, -r, ret(FACE_LEFT));
    bar(fp, f, l1, l1 + fw, o.t0, dTop, dPlane, -r, ret(FACE_RIGHT));
    bar(fp, f, o.s0, l0 - fw, o.t0, o.t0 + 0.12, dPlane, -r, ret(FACE_TOP));
    bar(fp, f, l1 + fw, o.s1, o.t0, o.t0 + 0.12, dPlane, -r, ret(FACE_TOP));
  }
  if (o.jambL) bar(fp, f, o.s0, o.s0 + fw, o.t0, o.t1, dPlane, -r, ret(FACE_RIGHT));
  if (o.jambR) bar(fp, f, o.s1 - fw, o.s1, o.t0, o.t1, dPlane, -r, ret(FACE_LEFT));

  // the leaves are the one part of a doorway that can be left out and drawn (and swung) by someone else
  if (leaf) for (let i = 0; i < d.leaves; i++) emitLeaf(w, f, o, d, i, uv, deep);
  else if (ctx.doorways === 'dark') darkLobby(w, f, way, -r);

  if (ctx.detail >= 2 && d.surround > 0) {
    const sp = w.part(d.surroundMat);
    const sw = d.surround;
    const out = sw > 0.2 ? 0.06 : 0.024;
    boxL(sp, f, o.s0 - sw, o.s0, o.t0, o.t1, 0, out, FACE_FRONT | FACE_LEFT | FACE_RIGHT, 0.7, 0.92);
    boxL(sp, f, o.s1, o.s1 + sw, o.t0, o.t1, 0, out, FACE_FRONT | FACE_LEFT | FACE_RIGHT, 0.7, 0.92);
    boxL(sp, f, o.s0 - sw - 0.05, o.s1 + sw + 0.05, o.t1, o.t1 + sw * 1.1, 0, out + 0.03, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.85, 0.95);
  }
}

/** A solid door leaf: rails and stiles around two sunk panels (or one flat face at lower detail). */
function panelDoor(part: PartBuf, f: Frame, s0: number, s1: number, t0: number, t1: number, d: number, deep: boolean): void {
  if (!deep || s1 - s0 < 0.5 || t1 - t0 < 1.5) {
    quadL(part, f, [s0, t0, d], [s1, t0, d], [s1, t1, d], [s0, t1, d], [0, 0, 1], [0.8, 0.8, 0.9, 0.9]);
    return;
  }
  const st = 0.11;
  const mid = t0 + (t1 - t0) * 0.42;
  const sink = 0.018;
  const face = (a: number, b: number, c: number, e: number) => quadL(part, f, [a, c, d], [b, c, d], [b, e, d], [a, e, d], [0, 0, 1], 0.9);
  face(s0, s0 + st, t0, t1);
  face(s1 - st, s1, t0, t1);
  face(s0 + st, s1 - st, t0, t0 + 0.2);
  face(s0 + st, s1 - st, mid - st / 2, mid + st / 2);
  face(s0 + st, s1 - st, t1 - st, t1);
  for (const [a, b] of [[t0 + 0.2, mid - st / 2], [mid + st / 2, t1 - st]] as [number, number][]) {
    const r: Rect = { s0: s0 + st, s1: s1 - st, t0: a, t1: b };
    const p = (s: number, t: number, dd: number): V3 => [s, t, dd];
    quadL(part, f, p(r.s0, r.t0, d - sink), p(r.s1, r.t0, d - sink), p(r.s1, r.t1, d - sink), p(r.s0, r.t1, d - sink), [0, 0, 1], 0.72);
    quadL(part, f, p(r.s0, r.t1, d), p(r.s1, r.t1, d), p(r.s1, r.t1, d - sink), p(r.s0, r.t1, d - sink), [0, -1, 0], 0.6);
    quadL(part, f, p(r.s0, r.t0, d), p(r.s1, r.t0, d), p(r.s1, r.t0, d - sink), p(r.s0, r.t0, d - sink), [0, 1, 0], 0.8);
    quadL(part, f, p(r.s0, r.t0, d), p(r.s0, r.t1, d), p(r.s0, r.t1, d - sink), p(r.s0, r.t0, d - sink), [1, 0, 0], 0.7);
    quadL(part, f, p(r.s1, r.t0, d), p(r.s1, r.t1, d), p(r.s1, r.t1, d - sink), p(r.s1, r.t0, d - sink), [-1, 0, 0], 0.7);
  }
}
