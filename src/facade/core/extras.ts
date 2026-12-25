/**
 * Things attached to the mass: balconies, entrance canopies, storefront awnings, the porch and
 * steps of a house, chimneys, gable vents, and the gear on a flat roof.
 */
import { distToPolyEdges, pointInPoly, polyArea, triangulate, type P2 } from './geom';
import {
  FACE_ALL, FACE_BACK, FACE_BOTTOM, FACE_FRONT, FACE_LEFT, FACE_RIGHT, FACE_SIDES, FACE_TOP, boxL, makeFrame, quadL, triL, triW, type Frame, type PartBuf,
} from './mesh';
import type { BuildingPlan, Opening, Run, Volume } from './plan';
import { Rng } from './rng';
import { matOn, runFrame, topAt, type EmitCtx } from './walls';

const NO_BACK = FACE_ALL & ~FACE_BACK;

/** Upright prism with n sides around (s, d) in a frame; smooth side normals so 8 sides read as round. */
function cylinderL(part: PartBuf, f: Frame, s: number, d: number, t0: number, t1: number, r: number, sides: number, aoLo = 0.8, aoHi = 1, cap = true, under = false): void {
  const ring: number[] = [];
  for (let i = 0; i < sides; i++) {
    const a = (i / sides) * Math.PI * 2;
    const cs = Math.cos(a);
    const sn = Math.sin(a);
    const ls = s + cs * r;
    const ld = d + sn * r;
    const x = f.ox + ls * f.sx + ld * f.dx;
    const z = f.oz + ls * f.sz + ld * f.dz;
    const nx = cs * f.sx + sn * f.dx;
    const nz = cs * f.sz + sn * f.dz;
    ring.push(part.v(x, f.oy + t0, z, nx, 0, nz, f.uOff + (i / sides) * r * 6.28, t0, aoLo), part.v(x, f.oy + t1, z, nx, 0, nz, f.uOff + (i / sides) * r * 6.28, t1, aoHi));
  }
  for (let i = 0; i < sides; i++) {
    const j = (i + 1) % sides;
    const a0 = ring[i * 2] as number;
    const a1 = ring[i * 2 + 1] as number;
    const b0 = ring[j * 2] as number;
    const b1 = ring[j * 2 + 1] as number;
    // Angle increases from s toward d; s x t = d, so that order is clockwise seen from above: (a0, a1, b1) faces out.
    part.tri(a0, a1, b1);
    part.tri(a0, b1, b0);
  }
  if (under) {
    // the underside, for a cap wider than what carries it
    const c = part.v(f.ox + s * f.sx + d * f.dx, f.oy + t0, f.oz + s * f.sz + d * f.dz, 0, -1, 0, f.uOff + s, d, aoLo);
    const low: number[] = [];
    for (let i = 0; i < sides; i++) {
      const a = (i / sides) * Math.PI * 2;
      const ls = s + Math.cos(a) * r;
      const ld = d + Math.sin(a) * r;
      low.push(part.v(f.ox + ls * f.sx + ld * f.dx, f.oy + t0, f.oz + ls * f.sz + ld * f.dz, 0, -1, 0, f.uOff + ls, ld, aoLo));
    }
    for (let i = 0; i < sides; i++) part.tri(c, low[i] as number, low[(i + 1) % sides] as number);
  }
  if (cap) {
    const c = part.v(f.ox + s * f.sx + d * f.dx, f.oy + t1, f.oz + s * f.sz + d * f.dz, 0, 1, 0, f.uOff + s, d, aoHi);
    const top: number[] = [];
    for (let i = 0; i < sides; i++) {
      const a = (i / sides) * Math.PI * 2;
      const ls = s + Math.cos(a) * r;
      const ld = d + Math.sin(a) * r;
      top.push(part.v(f.ox + ls * f.sx + ld * f.dx, f.oy + t1, f.oz + ls * f.sz + ld * f.dz, 0, 1, 0, f.uOff + ls, ld, aoHi));
    }
    for (let i = 0; i < sides; i++) part.tri(c, top[(i + 1) % sides] as number, top[i] as number);
  }
}

// ---------- balconies ----------

/**
 * How an open railing is drawn. What a balcony costs decides, not only the detail level: a tower
 * with four hundred balconies cannot afford pickets, and drawn as closed panels (which is what this
 * used to fall back on) the balconies turn into rows of crates. So every form stays see-through.
 */
export type RailForm = 'pickets' | 'rails' | 'light' | 'bare';
/** From the richest to the lightest. */
export const RAIL_FORMS: readonly RailForm[] = ['pickets', 'rails', 'light', 'bare'];
/** Triangles of one balcony in each form, slab included. Pickets grow with the balcony's width (this is a 2.4 m one); the others are exact. */
export const RAIL_COST: Record<RailForm, number> = { pickets: 230, rails: 86, light: 50, bare: 32 };

/** Balconies with an open railing on this building; 0 when it has none or a spec made them solid. */
export function openBalconies(plan: BuildingPlan): number {
  const b = plan.spec.balcony;
  if (!b || b.solid) return 0;
  let n = 0;
  for (const v of plan.volumes) for (const run of v.runs) if (!run.hidden) for (const o of run.openings) if (o.balcony) n++;
  return n;
}

/** The form a detail level asks for, as long as the railings stay a modest share of the building's triangles. */
export function naturalRail(plan: BuildingPlan, detail: number): RailForm {
  const n = openBalconies(plan);
  const budget = plan.spec.budget;
  if (detail >= 3 && n * RAIL_COST.pickets <= budget * 0.25) return 'pickets';
  if (detail >= 2 && n * RAIL_COST.rails <= budget * 0.4) return 'rails';
  if (detail >= 0 && n * RAIL_COST.light <= budget * 0.4) return 'light';
  return 'bare';
}

const SLAB = 0.14;
const RAIL_H = 1.05;

export function emitBalconies(ctx: EmitCtx, vol: Volume): void {
  const b = ctx.plan.spec.balcony;
  if (!b || ctx.lod === 2) return;
  const { w } = ctx;
  const simple = ctx.lod === 1 || ctx.detail <= 1;
  const minimal = ctx.detail <= -1;
  const form = b.solid ? null : (ctx.rail ?? naturalRail(ctx.plan, ctx.detail));
  const h = RAIL_H;
  // a bar as a strip: a box so thin that only the two faces one looks at are drawn
  const ACROSS = FACE_FRONT | FACE_BACK;
  const ALONG = FACE_LEFT | FACE_RIGHT;
  for (const run of vol.runs) {
    if (run.hidden) continue;
    const f = runFrame(vol, run);
    for (const o of run.openings) {
      if (!o.balcony) continue;
      const s0 = Math.max(0.08, o.s0 - 0.3);
      const s1 = Math.min(run.length - 0.08, o.s1 + 0.3);
      const D = b.depth;
      const top = o.t0 - 0.01;

      if (b.solid) {
        // a parapet of the wall's material, asked for by a spec
        const p = w.part(matOn(ctx.plan.spec, run, b.mat));
        if (minimal) {
          boxL(w.part(b.slabMat), f, s0, s1, top - SLAB, top, 0, D, FACE_FRONT | FACE_BOTTOM | FACE_LEFT | FACE_RIGHT, 0.55, 0.85);
          boxL(p, f, s0, s1, top, top + h, 0, D, FACE_FRONT | FACE_LEFT | FACE_RIGHT, 0.8, 0.97);
          continue;
        }
        boxL(w.part(b.slabMat), f, s0, s1, top - SLAB, top, 0, D, NO_BACK, 0.55, 0.85);
        boxL(p, f, s0, s1, top, top + h, D - 0.1, D, simple ? FACE_FRONT | FACE_BACK | FACE_TOP : FACE_ALL & ~FACE_BOTTOM, 0.8, 0.97);
        boxL(p, f, s0, s0 + 0.1, top, top + h, 0, D - 0.1, FACE_LEFT | FACE_RIGHT | FACE_TOP, 0.75, 0.95);
        boxL(p, f, s1 - 0.1, s1, top, top + h, 0, D - 0.1, FACE_LEFT | FACE_RIGHT | FACE_TOP, 0.75, 0.95);
        continue;
      }

      // ---- a thin slab and an open railing ----
      // far away and on the heaviest blocks the slab goes without its top, which only a bird sees
      const far = ctx.lod === 1 && minimal;
      boxL(w.part(b.slabMat), f, s0, s1, top - SLAB, top, 0, D, far ? NO_BACK & ~FACE_TOP : NO_BACK, 0.55, 0.85);
      const p = w.part(b.railMat);
      // one bar around the three open sides, seen from both sides or from outside only
      const bar = (t0: number, t1: number, th: number, both: boolean): void => {
        boxL(p, f, s0, s1, t0, t1, D - th, D, both ? ACROSS : FACE_FRONT, 0.85, 0.9);
        boxL(p, f, s0, s0 + th, t0, t1, 0, D - th, both ? ALONG : FACE_LEFT, 0.85, 0.9);
        boxL(p, f, s1 - th, s1, t0, t1, 0, D - th, both ? ALONG : FACE_RIGHT, 0.85, 0.9);
      };
      if (ctx.lod === 1) {
        // from far away: the slab and the handrail, a little heavier than it is so that it does not flicker away
        bar(top + h - 0.09, top + h, 0.05, !far);
        continue;
      }
      if (form === 'bare') {
        bar(top + h - 0.06, top + h, 0.04, true);
        bar(top + 0.08, top + 0.12, 0.04, false);
        for (const s of [s0, s1 - 0.04]) boxL(p, f, s, s + 0.04, top, top + h - 0.06, D - 0.04, D, FACE_FRONT, 0.85, 0.9);
        continue;
      }
      if (form === 'light') {
        bar(top + h - 0.06, top + h, 0.04, true);
        bar(top + 0.08, top + 0.12, 0.04, true);
        for (let k = 1; k <= 2; k++) {
          const t = top + 0.12 + ((h - 0.18) * k) / 3;
          boxL(p, f, s0, s1, t, t + 0.03, D - 0.03, D - 0.01, ACROSS, 0.85, 0.9);
        }
        boxL(p, f, s0, s0 + 0.04, top, top + h - 0.06, D - 0.04, D, FACE_FRONT | FACE_LEFT, 0.85, 0.9);
        boxL(p, f, s1 - 0.04, s1, top, top + h - 0.06, D - 0.04, D, FACE_FRONT | FACE_RIGHT, 0.85, 0.9);
        continue;
      }
      for (const [t0, t1] of [[top + h - 0.05, top + h], [top + 0.07, top + 0.11]] as [number, number][]) {
        boxL(p, f, s0, s1, t0, t1, D - 0.05, D, FACE_FRONT | FACE_BACK | FACE_TOP | FACE_BOTTOM, 0.85, 0.9);
        boxL(p, f, s0, s0 + 0.05, t0, t1, 0, D - 0.05, FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.85, 0.9);
        boxL(p, f, s1 - 0.05, s1, t0, t1, 0, D - 0.05, FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.85, 0.9);
      }
      if (form === 'pickets') {
        const nFront = Math.max(2, Math.round((s1 - s0) / 0.13));
        for (let i = 0; i <= nFront; i++) {
          const s = s0 + ((s1 - s0 - 0.02) * i) / nFront;
          boxL(p, f, s, s + 0.02, top + 0.11, top + h - 0.05, D - 0.035, D - 0.015, FACE_FRONT | FACE_BACK, 0.85, 0.9);
        }
        const nSide = Math.max(1, Math.round(D / 0.13));
        for (let i = 1; i < nSide; i++) {
          const d = (D * i) / nSide;
          boxL(p, f, s0 + 0.015, s0 + 0.035, top + 0.11, top + h - 0.05, d - 0.01, d + 0.01, FACE_LEFT | FACE_RIGHT, 0.85, 0.9);
          boxL(p, f, s1 - 0.035, s1 - 0.015, top + 0.11, top + h - 0.05, d - 0.01, d + 0.01, FACE_LEFT | FACE_RIGHT, 0.85, 0.9);
        }
      } else {
        // three more rails instead of pickets, carried by a post at each outer corner
        for (const s of [s0 + 0.005, s1 - 0.045]) boxL(p, f, s, s + 0.04, top, top + h - 0.05, D - 0.045, D - 0.005, FACE_SIDES, 0.85, 0.9);
        for (let k = 1; k <= 3; k++) {
          const t = top + 0.11 + ((h - 0.16) * k) / 4;
          boxL(p, f, s0, s1, t, t + 0.025, D - 0.035, D - 0.015, FACE_FRONT | FACE_BACK, 0.85, 0.9);
        }
      }
    }
  }
}

// ---------- entrance canopies and awnings ----------

export function emitCanopies(ctx: EmitCtx, vol: Volume): void {
  if (ctx.lod === 2) return;
  const { w, plan } = ctx;
  const spec = plan.spec;
  for (const run of vol.runs) {
    if (run.hidden) continue;
    const f = runFrame(vol, run);
    for (const o of run.openings) {
      if (!o.main || !o.door || o.door.canopy !== 'slab') continue;
      const deepStyle = spec.key === 'apartment' ? 1.2 : spec.key === 'highrise' ? 3.0 : 2.4;
      const s0 = Math.max(0.1, o.s0 - 0.6);
      const s1 = Math.min(run.length - 0.1, o.s1 + 0.6);
      const t0 = o.t1 + 0.12;
      boxL(w.part('concrete_light'), f, s0, s1, t0, t0 + 0.2, 0, deepStyle, NO_BACK, 0.5, 0.95);
      if (deepStyle >= 2 && ctx.lod === 0) {
        const post = w.part('concrete');
        const d0 = deepStyle - 0.4;
        boxL(post, f, s0 + 0.15, s0 + 0.4, 0, t0, d0, d0 + 0.25, FACE_SIDES, 0.6, 0.8);
        boxL(post, f, s1 - 0.4, s1 - 0.15, 0, t0, d0, d0 + 0.25, FACE_SIDES, 0.6, 0.8);
      }
    }
    // fabric awnings over storefront bays
    const sf = spec.storefront;
    if (run.storefront && sf && new Rng(plan.seed ^ 0x51a7).chance(sf.awning)) {
      const cloth = w.part(sf.awningMat);
      for (const bay of run.bays) {
        let head = 0;
        for (const o of run.openings) if (o.floor === 0 && o.s0 >= bay.s0 - 0.01 && o.s1 <= bay.s1 + 0.01 && (o.kind === 'storefront' || o.kind === 'door')) head = Math.max(head, o.t1);
        if (head < 1.8) continue;
        const a = bay.s0 + 0.1;
        const b = bay.s1 - 0.1;
        const D = 1.15;
        const hi = head + 0.62;
        const lo = head + 0.14;
        const len = Math.hypot(D, hi - lo);
        quadL(cloth, f, [a, hi, 0.02], [b, hi, 0.02], [b, lo, D], [a, lo, D], [0, D / len, (hi - lo) / len], [0.9, 0.9, 1, 1]);
        quadL(cloth, f, [a, lo - 0.2, D], [b, lo - 0.2, D], [b, lo, D], [a, lo, D], [0, 0, 1], 0.9);
        if (ctx.lod === 0) {
          quadL(cloth, f, [a, hi - 0.02, 0.02], [b, hi - 0.02, 0.02], [b, lo - 0.02, D], [a, lo - 0.02, D], [0, -D / len, -(hi - lo) / len], 0.5);
          // the two ends
          for (const [s, nrm] of [[a, -1], [b, 1]] as [number, number][]) triL(cloth, f, [s, hi, 0.02], [s, lo, D], [s, lo - 0.2, D], [nrm, 0, 0], 0.8);
        }
      }
    }
  }
}

// ---------- house: porch, steps, chimney, gable vent ----------

function steps(ctx: EmitCtx, f: Frame, sc: number, width: number, d0: number, height: number, mat: string): void {
  const n = Math.max(1, Math.ceil(height / 0.185));
  const rise = height / n;
  const tread = 0.29;
  const part = ctx.w.part(mat);
  for (let k = 1; k < n; k++) {
    const top = height - k * rise;
    boxL(part, f, sc - width / 2, sc + width / 2, 0, top, d0 + (k - 1) * tread, d0 + k * tread, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP, 0.6, 0.9);
  }
}

export function emitPorch(ctx: EmitCtx, vol: Volume): void {
  const { w, plan } = ctx;
  const spec = plan.spec;
  if (ctx.lod === 2 || spec.key !== 'house' || !vol.main) return;
  const run = plan.frontRun;
  if (!run || !vol.runs.includes(run)) return;
  const door = run.openings.find((o) => o.main && o.kind === 'door');
  if (!door) return;
  const f = runFrame(vol, run);
  const floorT = door.t0;
  const dc = (door.s0 + door.s1) / 2;
  const porch = spec.porch;
  const L = run.length;
  const stepW = Math.min(1.5, (door.s1 - door.s0) + 0.5);

  if (!porch || L < 2.6 || floorT < 0.12) {
    // a stoop: landing and steps
    if (floorT >= 0.12) {
      boxL(w.part('concrete'), f, dc - 0.75, dc + 0.75, 0, floorT, 0, 0.95, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP, 0.6, 0.9);
      steps(ctx, f, dc, 1.3, 0.95, floorT, 'concrete');
    }
    return;
  }

  // span along the run: covers the door, a share of the front
  const span = Math.max(Math.min(L, 2.4), L * porch.cover);
  let s0 = Math.min(Math.max(0, dc - span / 2), L - span);
  if (porch.cover >= 0.99) s0 = 0;
  const s1 = Math.min(L, s0 + span);
  const D = porch.depth;
  const firstTop = vol.floors.length > 1 ? (vol.floors[1] as number) : vol.H;
  const roofBack = Math.min(firstTop - 0.02, topAt(run, (s0 + s1) / 2) - 0.25, floorT + 2.95);
  if (roofBack - floorT < 2.25) return;
  const drop = 0.28;
  const over = 0.28;
  const slope = drop / (D + over);
  const beamTop = roofBack - slope * D - 0.1;
  const simple = ctx.lod === 1;

  // deck on a closed base
  boxL(w.part(spec.baseMat), f, s0, s1, 0, floorT - 0.04, 0, D, FACE_FRONT | FACE_LEFT | FACE_RIGHT, 0.6, 0.85);
  boxL(w.part(porch.floorMat), f, s0 - 0.03, s1 + 0.03, floorT - 0.04, floorT, 0, D + 0.04, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.7, 0.8);
  if (!simple) steps(ctx, f, Math.min(Math.max(dc, s0 + stepW / 2), s1 - stepW / 2), stepW, D + 0.04, floorT, 'concrete');

  // roof slab: shed, falling away from the house
  const roofPart = w.part(spec.roofMat);
  const rs0 = s0 - over;
  const rs1 = s1 + over;
  const front = D + over;
  const yb = roofBack;
  const yf = roofBack - drop;
  const th = 0.11;
  const nlen = Math.hypot(1, slope);
  quadL(roofPart, f, [rs0, yb, 0], [rs1, yb, 0], [rs1, yf, front], [rs0, yf, front], [0, 1 / nlen, slope / nlen], 1);
  const tr = w.part(spec.trim);
  quadL(tr, f, [rs0, yb - th, 0], [rs1, yb - th, 0], [rs1, yf - th, front], [rs0, yf - th, front], [0, -1 / nlen, -slope / nlen], [0.5, 0.5, 0.65, 0.65]);
  quadL(tr, f, [rs0, yf - th, front], [rs1, yf - th, front], [rs1, yf, front], [rs0, yf, front], [0, 0, 1], 0.9);
  quadL(tr, f, [rs0, yb - th, 0], [rs0, yf - th, front], [rs0, yf, front], [rs0, yb, 0], [-1, 0, 0], 0.9);
  quadL(tr, f, [rs1, yb - th, 0], [rs1, yf - th, front], [rs1, yf, front], [rs1, yb, 0], [1, 0, 0], 0.9);

  // beam and posts
  const pw = 0.15;
  const beamH = 0.2;
  boxL(tr, f, s0, s1, beamTop - beamH, beamTop, D - pw - 0.03, D - 0.03, FACE_FRONT | FACE_BACK | FACE_BOTTOM | FACE_LEFT | FACE_RIGHT, 0.7, 0.75);
  const posts: number[] = [s0 + 0.04, s1 - pw - 0.04];
  const sStep = Math.min(Math.max(dc, s0 + stepW / 2), s1 - stepW / 2);
  for (const c of [sStep - stepW / 2 - pw - 0.05, sStep + stepW / 2 + 0.05]) {
    if (c > s0 + 0.9 && c < s1 - pw - 0.9) posts.push(c);
  }
  posts.sort((a, b) => a - b);
  const pp = w.part(porch.postMat);
  for (const c of posts) boxL(pp, f, c, c + pw, floorT, beamTop - beamH, D - pw - 0.03, D - 0.03, FACE_SIDES, 0.75, 0.8);
  if (simple) return;
  boxL(tr, f, s0 + 0.04, s0 + 0.04 + pw, beamTop - beamH, beamTop, 0, D - pw - 0.03, FACE_LEFT | FACE_RIGHT | FACE_BOTTOM, 0.7, 0.75);
  boxL(tr, f, s1 - pw - 0.04, s1 - 0.04, beamTop - beamH, beamTop, 0, D - pw - 0.03, FACE_LEFT | FACE_RIGHT | FACE_BOTTOM, 0.7, 0.75);

  // railing between posts, open at the steps
  if (porch.railing && ctx.detail >= 2) {
    const rail = (a: number, b: number) => {
      if (b - a < 0.35) return;
      boxL(tr, f, a, b, floorT + 0.82, floorT + 0.88, D - 0.13, D - 0.07, FACE_FRONT | FACE_BACK | FACE_TOP | FACE_BOTTOM, 0.85, 0.9);
      boxL(tr, f, a, b, floorT + 0.1, floorT + 0.15, D - 0.125, D - 0.075, FACE_FRONT | FACE_BACK | FACE_TOP, 0.8, 0.85);
      if (ctx.detail >= 3) {
        const n = Math.max(1, Math.round((b - a) / 0.15));
        for (let i = 1; i < n; i++) {
          const s = a + ((b - a) * i) / n;
          boxL(tr, f, s - 0.015, s + 0.015, floorT + 0.15, floorT + 0.82, D - 0.115, D - 0.085, FACE_FRONT | FACE_BACK, 0.8, 0.88);
        }
      }
    };
    for (let i = 0; i + 1 < posts.length; i++) {
      const a = (posts[i] as number) + pw;
      const b = posts[i + 1] as number;
      const mid = (a + b) / 2;
      if (Math.abs(mid - sStep) < stepW / 2) continue; // the way in
      rail(a, b);
    }
    // returns to the house at each end
    for (const s of [s0 + 0.04 + pw / 2, s1 - 0.04 - pw / 2]) {
      boxL(tr, f, s - 0.03, s + 0.03, floorT + 0.82, floorT + 0.88, 0.02, D - pw - 0.03, FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.85, 0.9);
      boxL(tr, f, s - 0.025, s + 0.025, floorT + 0.1, floorT + 0.15, 0.02, D - pw - 0.03, FACE_LEFT | FACE_RIGHT | FACE_TOP, 0.8, 0.85);
      if (ctx.detail >= 3) {
        const n = Math.max(1, Math.round((D - pw) / 0.15));
        for (let i = 1; i < n; i++) {
          const d = ((D - pw - 0.03) * i) / n;
          boxL(tr, f, s - 0.015, s + 0.015, floorT + 0.15, floorT + 0.82, d - 0.015, d + 0.015, FACE_LEFT | FACE_RIGHT, 0.8, 0.88);
        }
      }
    }
  }
}

function overlapsOpening(run: Run, s0: number, s1: number): boolean {
  return run.openings.some((o: Opening) => o.s0 < s1 + 0.15 && o.s1 > s0 - 0.15);
}

export function emitChimney(ctx: EmitCtx, vol: Volume): void {
  const { w, plan } = ctx;
  const spec = plan.spec;
  if (!spec.chimney || ctx.lod === 2 || !vol.main || vol.roof.kind === 'flat') return;
  const rng = plan.rng.fork('chimney');
  const cands = vol.runs.filter((r) => r.ring === 0 && r.facing === 'side' && !r.hidden && r.length > 4.5);
  if (cands.length === 0) return;
  cands.sort((a, b) => b.length - a.length || a.edge - b.edge);
  const run = cands[rng.int(0, Math.min(1, cands.length - 1))] as Run;
  const wdt = 0.95;
  // a clear stretch of wall: try bay lines first, then a few fixed fractions
  const tries = [...run.bays.slice(1).map((b) => b.s0), run.length * 0.4, run.length * 0.6, run.length * 0.5];
  const sc = tries.find((s) => s > 1.2 && s < run.length - 1.2 && !overlapsOpening(run, s - wdt / 2, s + wdt / 2));
  if (sc === undefined) return;
  const f = runFrame(vol, run);
  const wallTop = topAt(run, sc);
  const top = Math.max(wallTop + 0.9, vol.H + vol.roof.rise * 0.75 + 0.5);
  const mat = rng.chance(0.75) ? 'brick_red' : spec.wall.startsWith('stucco') ? spec.wall : 'brick_brown';
  const p = w.part(mat);
  boxL(p, f, sc - wdt / 2, sc + wdt / 2, 0, wallTop, 0, 0.38, FACE_FRONT | FACE_LEFT | FACE_RIGHT, 0.62, 0.9);
  boxL(p, f, sc - wdt * 0.36, sc + wdt * 0.36, wallTop, top, -0.18, 0.38, FACE_SIDES, 0.85, 1);
  boxL(w.part('concrete'), f, sc - wdt * 0.36 - 0.04, sc + wdt * 0.36 + 0.04, top, top + 0.08, -0.22, 0.42, FACE_ALL, 0.9, 1);
  // shoulders where the stack narrows
  quadL(p, f, [sc - wdt / 2, wallTop, 0], [sc + wdt / 2, wallTop, 0], [sc + wdt / 2, wallTop, 0.38], [sc - wdt / 2, wallTop, 0.38], [0, 1, 0], 0.85);
}

/** Louvered vent high in each gable. */
export function emitGableVents(ctx: EmitCtx, vol: Volume): void {
  const { w, plan } = ctx;
  if (ctx.lod !== 0 || ctx.detail < 2 || vol.roof.kind !== 'gabled' || vol.roof.rise < 1.5) return;
  const spec = plan.spec;
  for (const run of vol.runs) {
    if (run.hidden || run.top.length !== 3) continue;
    const peak = run.top[1] as { s: number; t: number };
    const eave = Math.min((run.top[0] as { t: number }).t, (run.top[2] as { t: number }).t);
    if (peak.t - eave < 1.5) continue;
    const f = runFrame(vol, run);
    const hw = 0.28;
    const t1 = peak.t - 0.55;
    const t0 = t1 - 0.6;
    if (t0 < eave + 0.2) continue;
    // stays inside the gable: the wall is at least this wide at the vent's top
    const slope = (peak.t - eave) / Math.max(0.5, Math.min(peak.s, run.length - peak.s));
    if ((peak.t - t1) / slope < hw + 0.12) continue;
    const i0 = w.part('louver').vertexCount;
    void i0;
    boxL(w.part(spec.trim), f, peak.s - hw - 0.07, peak.s + hw + 0.07, t0 - 0.07, t1 + 0.07, 0, 0.025, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.85, 0.9);
    const lv = w.part('louver');
    const base = lv.vertexCount;
    const d = 0.03;
    const pts: [number, number][] = [[peak.s - hw, t0], [peak.s + hw, t0], [peak.s + hw, t1], [peak.s - hw, t1]];
    for (const [s, t] of pts) lv.v(f.ox + s * f.sx + d * f.dx, f.oy + t, f.oz + s * f.sz + d * f.dz, f.dx, 0, f.dz, t * 4, s * 4, 0.7);
    lv.tri(base, base + 1, base + 2);
    lv.tri(base, base + 2, base + 3);
  }
}

// ---------- what lidar measured on the roof ----------

/** A measured box on a roof: plant room, lift overrun, stair head. Small ones read as equipment. */
export function emitRoofBox(ctx: EmitCtx, vol: Volume): void {
  const { w, plan } = ctx;
  const small = polyArea(vol.poly) < 22;
  const wall = w.part(small ? 'equip' : plan.spec.wall);
  for (const run of vol.runs) {
    if (run.hidden || run.length < 1e-3 || vol.H - run.baseT < 0.02) continue;
    const f = runFrame(vol, run);
    quadL(wall, f, [0, run.baseT, 0], [run.length, run.baseT, 0], [run.length, vol.H, 0], [0, vol.H, 0], [0, 0, 1], [0.62, 0.62, 0.97, 0.97]);
  }
  const lid = w.part(small ? 'equip' : plan.spec.roofMat);
  const y = vol.y0 + vol.H;
  const { points, tris } = triangulate(vol.poly);
  for (let i = 0; i + 2 < tris.length; i += 3) {
    const a = points[tris[i] as number] as P2;
    const b = points[tris[i + 1] as number] as P2;
    const c = points[tris[i + 2] as number] as P2;
    triW(lid, [a[0], y, a[1]], [b[0], y, b[1]], [c[0], y, c[1]], [0, 1, 0], 1, (plan.seed % 97) * 0.37);
  }
}

/** Light poles and antennas: thin, so they are left out at lod 2. */
export function emitMasts(ctx: EmitCtx): void {
  const { w, plan, lod } = ctx;
  if (lod === 2 || plan.masts.length === 0) return;
  const main = plan.volumes.find((v) => v.main) ?? plan.volumes[0];
  if (!main) return;
  const r = main.roof.rect;
  const f = makeFrame(0, 0, r.ux, r.uz, 0, 0);
  const lamps = plan.spec.key === 'parking_garage';
  const pole = w.part('equip_dark');
  for (const m of plan.masts) {
    const s = m.x * f.sx + m.z * f.sz;
    const d = m.x * f.dx + m.z * f.dz;
    const foot = lod === 0 ? 0.6 : 0;
    if (lod === 0) boxL(pole, f, s - 0.3, s + 0.3, m.y0, m.y0 + foot, d - 0.3, d + 0.3, FACE_SIDES | FACE_TOP, 0.6, 0.85);
    boxL(pole, f, s - 0.08, s + 0.08, m.y0 + foot, m.y0 + m.h, d - 0.08, d + 0.08, FACE_SIDES | FACE_TOP, 0.85, 1);
    if (lamps && lod === 0) boxL(w.part('equip'), f, s - 0.16, s + 0.16, m.y0 + m.h, m.y0 + m.h + 0.14, d - 0.95, d + 0.95, FACE_ALL, 0.8, 1);
  }
}

// ---------- rooftop equipment ----------

interface Slot {
  u0: number;
  u1: number;
  v0: number;
  v1: number;
}

export function emitRooftop(ctx: EmitCtx, vol: Volume, index: number): void {
  const { w, plan } = ctx;
  const spec = plan.spec;
  if (vol.roof.kind !== 'flat') return;
  // far away only the penthouse is left: it is part of the outline against the sky
  if (ctx.lod === 2 ? !spec.penthouse : spec.equipment <= 0 && !spec.penthouse) return;
  const area = polyArea(vol.poly);
  if (area < 40) return;
  const rng = plan.rng.fork(`rooftop${index}`);
  const r = vol.roof.rect;
  const f = makeFrame(r.cx, r.cz, r.cx + r.ux, r.cz + r.uz, vol.y0 + vol.deckT, 0);
  // Frame: s runs along the rectangle's long side, d along its short side.
  const margin = Math.min(spec.parapetT, 0.45) + 1.3;
  const placed: Slot[] = [];
  const above = plan.volumes.filter((o) => o !== vol && o.y0 > vol.y0 + vol.deckT - 1.0);
  const world = (u: number, v: number): [number, number] => [f.ox + u * f.sx + v * f.dx, f.oz + u * f.sz + v * f.dz];

  const fits = (u: number, v: number, hw: number, hd: number, clear: number): boolean => {
    for (const [du, dv] of [[0, 0], [-hw, -hd], [hw, -hd], [hw, hd], [-hw, hd]] as [number, number][]) {
      const p = world(u + du, v + dv);
      if (!pointInPoly(p[0], p[1], vol.poly)) return false;
      if (distToPolyEdges(p[0], p[1], vol.poly) < clear) return false;
      for (const o of above) if (pointInPoly(p[0], p[1], o.poly) || distToPolyEdges(p[0], p[1], o.poly) < 0.8) return false;
    }
    for (const s of placed) if (u - hw < s.u1 + 0.5 && u + hw > s.u0 - 0.5 && v - hd < s.v1 + 0.5 && v + hd > s.v0 - 0.5) return false;
    return true;
  };
  const place = (wd: number, dp: number, tries: number, spread = 1): { u: number; v: number } | null => {
    const hw = wd / 2;
    const hd = dp / 2;
    const ru = (r.hu - hw - margin) * spread;
    const rv = (r.hv - hd - margin) * spread;
    if (ru <= 0 || rv <= 0) return null;
    for (let k = 0; k < tries; k++) {
      const u = rng.range(-ru, ru);
      const v = rng.range(-rv, rv);
      if (fits(u, v, hw, hd, margin)) {
        placed.push({ u0: u - hw, u1: u + hw, v0: v - hd, v1: v + hd });
        return { u, v };
      }
    }
    return null;
  };

  // ---- mechanical penthouse: only where nothing was measured (lidar roof boxes are in the plan as volumes) ----
  if (spec.penthouse && area > 350 && !plan.measured && !plan.volumes.some((v) => v.roofbox)) {
    const wd = Math.min(14, Math.max(4, r.hu * rng.range(0.3, 0.5)));
    const dp = Math.min(8, Math.max(3, r.hv * rng.range(0.4, 0.6)));
    const h = rng.range(2.8, 3.8);
    const at = place(wd, dp, 40, 0.6) ?? place(wd * 0.7, dp * 0.7, 40, 0.9);
    if (at) {
      const s = placed[placed.length - 1] as Slot;
      const wallMat = spec.wall;
      if (ctx.lod === 2) {
        boxL(w.part(wallMat), f, s.u0, s.u1, 0, h + 0.1, s.v0, s.v1, FACE_SIDES, 0.6, 0.95);
        boxL(w.part(spec.copingMat), f, s.u0, s.u1, h, h + 0.1, s.v0, s.v1, FACE_TOP, 0.9, 1);
        return;
      }
      boxL(w.part(wallMat), f, s.u0, s.u1, 0, h, s.v0, s.v1, FACE_SIDES, 0.6, 0.95);
      boxL(w.part(spec.copingMat), f, s.u0 - 0.05, s.u1 + 0.05, h, h + 0.1, s.v0 - 0.05, s.v1 + 0.05, FACE_ALL, 0.9, 1);
      if (ctx.lod === 0) {
        // a door and a louvre bank, standing just proud of the wall
        boxL(w.part('door_metal'), f, s.u0 + 0.5, s.u0 + 1.4, 0.05, 2.1, s.v1, s.v1 + 0.03, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP, 0.7, 0.9);
        const lw = Math.min(2.4, (s.u1 - s.u0) * 0.4);
        boxL(w.part('louver'), f, s.u1 - 0.5 - lw, s.u1 - 0.5, h * 0.3, h * 0.75, s.v1, s.v1 + 0.04, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.75, 0.85);
        boxL(w.part('louver'), f, s.u0 + 0.6, s.u0 + 0.6 + lw, h * 0.3, h * 0.75, s.v0 - 0.04, s.v0, FACE_BACK | FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.75, 0.85);
      }
    }
  }
  if (ctx.lod !== 0 || spec.equipment <= 0) return;

  // ---- units, fans, vents, ducts ----
  const count = Math.min(14, Math.round((area / 150) * spec.equipment * rng.range(0.7, 1.3)));
  const equip = w.part('equip');
  const dark = w.part('equip_dark');
  for (let i = 0; i < count; i++) {
    const kind = rng.weighted([['hvac', 0.42], ['vent', 0.24], ['fan', 0.16], ['duct', 0.12], ['skylight', 0.06]] as const);
    if (kind === 'hvac') {
      const wd = rng.range(1.6, 3.2);
      const dp = rng.range(1.2, 2.1);
      const h = rng.range(1.0, 1.7);
      if (!place(wd, dp, 14)) continue;
      const s = placed[placed.length - 1] as Slot;
      boxL(dark, f, s.u0 + 0.06, s.u1 - 0.06, 0, 0.22, s.v0 + 0.06, s.v1 - 0.06, FACE_SIDES, 0.55, 0.7);
      boxL(equip, f, s.u0, s.u1, 0.22, h, s.v0, s.v1, FACE_ALL, 0.75, 1);
      const fans = wd > 2.3 ? 2 : 1;
      for (let k = 0; k < fans; k++) cylinderL(dark, f, s.u0 + (wd * (k + 0.5)) / fans, (s.v0 + s.v1) / 2, h, h + 0.1, Math.min(0.42, dp * 0.3), 8, 0.7, 0.8);
      boxL(w.part('louver'), f, s.u0 + 0.15, s.u1 - 0.15, 0.4, h - 0.15, s.v1, s.v1 + 0.025, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP | FACE_BOTTOM, 0.7, 0.8);
    } else if (kind === 'vent') {
      if (!place(0.9, 0.9, 10)) continue;
      const s = placed[placed.length - 1] as Slot;
      const n = rng.int(1, 3);
      for (let k = 0; k < n; k++) {
        const pr = rng.range(0.06, 0.11);
        const ph = rng.range(0.5, 1.0);
        const u = s.u0 + 0.2 + k * 0.28;
        const v = (s.v0 + s.v1) / 2 + (k % 2) * 0.2;
        cylinderL(equip, f, u, v, 0, ph, pr, 6, 0.6, 0.95, false);
        cylinderL(dark, f, u, v, ph, ph + 0.07, pr * 1.9, 6, 0.8, 0.9);
      }
    } else if (kind === 'fan') {
      if (!place(1.0, 1.0, 10)) continue;
      const s = placed[placed.length - 1] as Slot;
      const u = (s.u0 + s.u1) / 2;
      const v = (s.v0 + s.v1) / 2;
      boxL(dark, f, u - 0.4, u + 0.4, 0, 0.2, v - 0.4, v + 0.4, FACE_SIDES | FACE_TOP, 0.55, 0.8);
      cylinderL(equip, f, u, v, 0.2, 0.5, 0.3, 8, 0.75, 0.95, false);
      cylinderL(equip, f, u, v, 0.5, 0.62, 0.43, 8, 0.85, 1, true, true);
    } else if (kind === 'duct') {
      const len = rng.range(3, 7);
      const along = rng.chance(0.6);
      if (!place(along ? len : 0.6, along ? 0.6 : len, 10)) continue;
      const s = placed[placed.length - 1] as Slot;
      boxL(equip, f, s.u0, s.u1, 0.3, 0.78, s.v0, s.v1, FACE_ALL, 0.7, 1);
      if (along) {
        boxL(dark, f, s.u0 + 0.3, s.u0 + 0.45, 0, 0.3, s.v0 + 0.05, s.v1 - 0.05, FACE_SIDES, 0.5, 0.6);
        boxL(dark, f, s.u1 - 0.45, s.u1 - 0.3, 0, 0.3, s.v0 + 0.05, s.v1 - 0.05, FACE_SIDES, 0.5, 0.6);
      } else {
        boxL(dark, f, s.u0 + 0.05, s.u1 - 0.05, 0, 0.3, s.v0 + 0.3, s.v0 + 0.45, FACE_SIDES, 0.5, 0.6);
        boxL(dark, f, s.u0 + 0.05, s.u1 - 0.05, 0, 0.3, s.v1 - 0.45, s.v1 - 0.3, FACE_SIDES, 0.5, 0.6);
      }
    } else {
      if (!place(1.3, 2.5, 10)) continue;
      const s = placed[placed.length - 1] as Slot;
      boxL(w.part('frame_alu'), f, s.u0, s.u1, 0, 0.28, s.v0, s.v1, FACE_SIDES, 0.6, 0.9);
      quadL(w.part('roof_glass'), f, [s.u0, 0.28, s.v0], [s.u1, 0.28, s.v0], [s.u1, 0.28, s.v1], [s.u0, 0.28, s.v1], [0, 1, 0], 1);
    }
  }
}
