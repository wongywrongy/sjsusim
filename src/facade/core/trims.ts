/**
 * Horizontal bands swept around a volume (floor lines, sun shades, cornices, water tables) with
 * mitered corners, plus pilasters and corner boards. Bands stop at any opening they would cross.
 */
import { miterDirs, type P2 } from './geom';
import { FACE_FRONT, FACE_LEFT, FACE_RIGHT, FACE_TOP, boxL, quadL, type PartBuf } from './mesh';
import type { Run, Volume } from './plan';
import type { BeltSpec } from './styles';
import { footAo, matOn, runFrame, topAt, wallFoot, type EmitCtx } from './walls';

/** One band from t0 to t1, standing `out` proud of the wall, around every ring of the volume. */
export function sweepBand(ctx: EmitCtx, vol: Volume, t0: number, t1: number, out: number, mat: string, pad = 0.02): void {
  if (t1 - t0 < 0.01 || out < 0.004) return;
  const miters = vol.rings.map((r) => miterDirs(r));
  for (const run of vol.runs) {
    if (run.hidden || run.length < 0.05) continue;
    if (run.baseT > t0 + 0.01) continue;
    const part = ctx.w.part(matOn(ctx.plan.spec, run, mat));
    const topMin = Math.min(...run.top.map((p) => p.t));
    if (t1 > topMin + 0.3) continue;
    const ring = vol.rings[run.ring] as P2[];
    const m = miters[run.ring] as [number, number][];
    const f = runFrame(vol, run);
    const m0 = m[run.edge] as [number, number];
    const m1 = m[(run.edge + 1) % ring.length] as [number, number];
    // miter points in the run's own coordinates
    const startS = out * (m0[0] * f.sx + m0[1] * f.sz);
    const startD = out * (m0[0] * f.dx + m0[1] * f.dz);
    const endS = run.length + out * (m1[0] * f.sx + m1[1] * f.sz);
    const endD = out * (m1[0] * f.dx + m1[1] * f.dz);

    // stretches of the run not interrupted by an opening
    const gaps: [number, number][] = [];
    for (const o of run.openings) {
      if (o.t0 < t1 + 0.01 && o.t1 > t0 - 0.01) {
        const extra = o.door ? o.door.surround : 0;
        gaps.push([o.s0 - pad - extra, o.s1 + pad + extra]);
      }
    }
    gaps.sort((a, b) => a[0] - b[0]);
    const segs: [number, number][] = [];
    let cursor = 0;
    for (const g of gaps) {
      if (g[0] > cursor + 0.05) segs.push([cursor, Math.min(g[0], run.length)]);
      cursor = Math.max(cursor, g[1]);
    }
    if (cursor < run.length - 0.05) segs.push([cursor, run.length]);

    for (const [a, b] of segs) {
      const atStart = a <= 1e-6;
      const atEnd = b >= run.length - 1e-6;
      const sa = atStart ? startS : a;
      const da = atStart ? startD : out;
      const sb = atEnd ? endS : b;
      const db = atEnd ? endD : out;
      if (sb - sa < 0.01) continue;
      quadL(part, f, [sa, t0, da], [sb, t0, db], [sb, t1, db], [sa, t1, da], [0, 0, 1], [0.86, 0.86, 0.96, 0.96]);
      quadL(part, f, [a, t1, 0], [b, t1, 0], [sb, t1, db], [sa, t1, da], [0, 1, 0], [0.8, 0.8, 1, 1]);
      quadL(part, f, [a, t0, 0], [b, t0, 0], [sb, t0, db], [sa, t0, da], [0, -1, 0], [0.5, 0.5, 0.7, 0.7]);
      if (!atStart) quadL(part, f, [a, t0, 0], [a, t0, out], [a, t1, out], [a, t1, 0], [-1, 0, 0], 0.85);
      if (!atEnd) quadL(part, f, [b, t0, 0], [b, t0, out], [b, t1, out], [b, t1, 0], [1, 0, 0], 0.85);
    }
  }
}

/** Storey lines that carry a belt, per the spec's rule. */
function beltLines(vol: Volume, at: BeltSpec['at']): number[] {
  const n = vol.floors.length - 1;
  const out: number[] = [];
  for (let i = 1; i <= n; i++) {
    if (at === 'all' || (at === 'first' && i === 1) || (at === 'firstAndTop' && (i === 1 || i === n))) out.push(vol.floors[i] as number);
  }
  return out;
}

export function emitBands(ctx: EmitCtx, vol: Volume): void {
  const spec = ctx.plan.spec;
  const flat = vol.roof.kind === 'flat';
  const n = vol.floors.length - 1;
  // Sun shades change the outline, so they stay at lod 1; the thin bands are lod 0 only.
  if (spec.eyebrow && n >= 1 && ctx.lod <= 1 && ctx.detail > -2) {
    const e = spec.eyebrow;
    const ws = spec.win;
    for (let i = 0; i < n; i++) {
      const ft0 = vol.floors[i] as number;
      const ft1 = vol.floors[i + 1] as number;
      const sill = Math.max(ws.sill, i === 0 && vol.ground ? spec.baseH + 0.12 : 0);
      const head = Math.min(ft0 + sill + ws.height, ft1 - ws.minDrop);
      if (head - ft0 < 1.2) continue;
      sweepBand(ctx, vol, head + 0.02, head + 0.02 + e.h, e.out, e.mat, 0.6);
    }
  }
  if (ctx.lod !== 0 || ctx.detail <= -1) return;
  if (spec.belt && n >= 1) {
    const b = spec.belt;
    for (const t of beltLines(vol, b.at)) {
      if (!flat && t >= vol.H - 0.05) continue;
      sweepBand(ctx, vol, t - b.h * 0.6, t + b.h * 0.4, b.out, b.mat);
    }
  }
  if (spec.cornice) {
    const c = spec.cornice;
    const top = flat ? vol.H - 0.06 : vol.H;
    // On a flat roof the band must clear the window heads of the top storey, or it would be cut at every bay.
    const lastTop = vol.floors.length > 0 ? (vol.floors[vol.floors.length - 1] as number) : top;
    if (!flat || top - c.h >= lastTop - spec.win.minDrop + 0.05) sweepBand(ctx, vol, top - c.h, top, c.out, c.mat);
  }
  if (spec.waterTable && vol.ground && spec.baseH > 0.05) {
    const wt = spec.waterTable;
    sweepBand(ctx, vol, spec.baseH - 0.02, spec.baseH - 0.02 + wt.h, wt.out, wt.mat);
  }
}

export function emitPilasters(ctx: EmitCtx, vol: Volume): void {
  const p = ctx.plan.spec.pilaster;
  if (!p || ctx.lod !== 0 || ctx.detail <= -1) return;
  for (const run of vol.runs) {
    if (run.hidden || run.pilasters.length === 0) continue;
    const part = ctx.w.part(matOn(ctx.plan.spec, run, p.mat));
    const f = runFrame(vol, run);
    const top = Math.min(...run.top.map((q) => q.t));
    for (const s of run.pilasters) {
      const foot = wallFoot(vol, run);
      boxL(part, f, s - p.w / 2, s + p.w / 2, foot, top, 0, p.out, FACE_FRONT | FACE_LEFT | FACE_RIGHT | FACE_TOP, run.baseT < 0.05 && vol.ground ? footAo(0.62, 0.97, foot, top) : 0.85, 0.97);
    }
  }
}

/** Vertical trim boards on the outside corners of a wood house. */
export function emitCornerBoards(ctx: EmitCtx, vol: Volume): void {
  const cb = ctx.plan.spec.cornerBoards;
  if (cb <= 0 || ctx.lod !== 0 || ctx.detail < 2) return;
  const spec = ctx.plan.spec;
  const part: PartBuf = ctx.w.part(spec.trim);
  const out = 0.022;
  const base = vol.ground ? spec.baseH : 0;
  const board = (run: Run, atEnd: boolean) => {
    if (run.hidden || run.length < cb * 2.5) return;
    const f = runFrame(vol, run);
    const t0 = Math.max(base, run.baseT);
    const t1 = topAt(run, atEnd ? run.length : 0);
    if (t1 - t0 < 0.3) return;
    if (atEnd) boxL(part, f, run.length - cb, run.length + out, t0, t1, 0, out, FACE_FRONT | FACE_LEFT | FACE_RIGHT, 0.75, 0.9);
    else boxL(part, f, 0, cb, t0, t1, 0, out, FACE_FRONT | FACE_RIGHT, 0.75, 0.9);
  };
  for (const run of vol.runs) {
    if (run.turn1 > 0.3) board(run, true);
    if (run.turn0 > 0.3) board(run, false);
  }
}
