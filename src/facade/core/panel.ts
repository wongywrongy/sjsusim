/**
 * One straight run of wall as a grid cut around its openings.
 *
 * The wall is a stack of horizontal lines; each line has break points wherever an opening
 * that touches it starts or ends. Between two lines, the solid stretches are "zipped" into
 * triangles from the breaks below to the breaks above. Every opening corner is therefore a
 * real vertex shared by its neighbours: no T-junctions, no cracks, and the glass (or the
 * lod 1 flush pane) fills the hole exactly. The same vertices carry the ambient occlusion.
 *
 * The top may be a sloped profile (a gable); the last band is zipped up to it.
 */
import { tooThin, type Frame, type MeshWriter, type PartBuf } from './mesh';

export interface Rect {
  s0: number;
  s1: number;
  t0: number;
  t1: number;
}

export interface ProfilePoint {
  s: number;
  t: number;
}

const EPS = 1e-4;

/** Is the wall triangle a, b, c (in s and t) worth making? Same test as MeshWriter.finish(), which would drop it. */
function solid(area2: number, as: number, at: number, bs: number, bt: number, cs: number, ct: number): boolean {
  if (!(area2 > 0)) return false;
  const edge2 = Math.max((bs - as) ** 2 + (bt - at) ** 2, (cs - as) ** 2 + (ct - at) ** 2, (cs - bs) ** 2 + (ct - bt) ** 2);
  return !tooThin(area2 * area2, edge2);
}

/** Sorted unique values; anything within EPS of an earlier value is merged into it. */
function uniqueSorted(values: number[]): number[] {
  values.sort((a, b) => a - b);
  const out: number[] = [];
  for (const v of values) {
    if (out.length === 0 || v - (out[out.length - 1] as number) > EPS) out.push(v);
  }
  return out;
}

/** Index of the representative nearest to v (list is sorted, v is within EPS of one of them). */
function indexOfNear(list: readonly number[], v: number): number {
  let lo = 0;
  let hi = list.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if ((list[mid] as number) < v - EPS) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

export class WallPanel {
  readonly length: number;
  readonly tBottom: number;
  /** Top edge, s ascending from 0 to length. Two points when the top is level. */
  readonly top: ProfilePoint[];
  private readonly levels: number[] = [];
  private readonly breaks: number[] = [];
  readonly openings: Rect[] = [];

  constructor(length: number, tBottom: number, top: ProfilePoint[] | number) {
    this.length = length;
    this.tBottom = tBottom;
    this.top = typeof top === 'number' ? [{ s: 0, t: top }, { s: length, t: top }] : top;
  }

  get tTopMin(): number {
    let m = Infinity;
    for (const p of this.top) if (p.t < m) m = p.t;
    return m;
  }

  /** An extra horizontal line: a floor line, a material change, a row for ambient occlusion. */
  addLevel(t: number): void {
    this.levels.push(t);
  }

  /** An extra vertical break on every line. */
  addBreak(s: number): void {
    this.breaks.push(s);
  }

  /** Cut a rectangular hole. Returns false (and cuts nothing) when it does not fit in the wall. */
  addOpening(r: Rect): boolean {
    const top = this.tTopMin;
    if (r.s0 < -EPS || r.s1 > this.length + EPS || r.t0 < this.tBottom - EPS || r.t1 > top + EPS) return false;
    if (r.s1 - r.s0 < 0.02 || r.t1 - r.t0 < 0.02) return false;
    this.openings.push({ s0: Math.max(0, r.s0), s1: Math.min(this.length, r.s1), t0: Math.max(this.tBottom, r.t0), t1: Math.min(top, r.t1) });
    return true;
  }

  /**
   * Emit the solid part of the wall.
   * @param materialAt material key for the band whose mid height is t
   * @param aoAt ambient occlusion at a wall point
   */
  emit(w: MeshWriter, f: Frame, materialAt: (t: number) => string, aoAt: (s: number, t: number) => number): void {
    const L = this.length;
    if (L < 1e-4) return;
    const tTop = this.tTopMin;
    let flatTop = true;
    for (const p of this.top) if (Math.abs(p.t - tTop) > EPS) flatTop = false;
    if (tTop - this.tBottom < 1e-4 && flatTop) return;

    // ---- horizontal lines ----
    const tv: number[] = [this.tBottom, tTop];
    for (const t of this.levels) if (t > this.tBottom + EPS && t < tTop - EPS) tv.push(t);
    for (const o of this.openings) tv.push(o.t0, o.t1);
    const ts = uniqueSorted(tv);

    // ---- break points per line ----
    const lineS: number[][] = [];
    for (const t of ts) {
      const sv: number[] = [0, L];
      for (const b of this.breaks) if (b > EPS && b < L - EPS) sv.push(b);
      for (const o of this.openings) if (o.t0 <= t + EPS && o.t1 >= t - EPS) sv.push(o.s0, o.s1);
      lineS.push(uniqueSorted(sv));
    }

    // ---- vertices, created on demand per (line, material) ----
    const cache = new Map<PartBuf, (number[] | undefined)[]>();
    const nx = f.dx;
    const nz = f.dz;
    const vertsOf = (part: PartBuf, line: number): number[] => {
      let perLine = cache.get(part);
      if (!perLine) {
        perLine = [];
        cache.set(part, perLine);
      }
      let v = perLine[line];
      if (!v) {
        v = [];
        const t = ts[line] as number;
        for (const s of lineS[line] as number[]) {
          v.push(part.v(f.ox + s * f.sx, f.oy + t, f.oz + s * f.sz, nx, 0, nz, f.uOff + s, f.vOff + t, aoAt(s, t)));
        }
        perLine[line] = v;
      }
      return v;
    };

    const zip = (part: PartBuf, lowS: readonly number[], lowT: readonly number[], lowV: readonly number[], l0: number, l1: number,
      upS: readonly number[], upT: readonly number[], upV: readonly number[], u0: number, u1: number): void => {
      let i = l0;
      let j = u0;
      while (i < l1 || j < u1) {
        // candidate (low i, low i+1, up j) and candidate (low i, up j+1, up j); twice the signed area of each
        const areaLow = i < l1
          ? ((lowS[i + 1] as number) - (lowS[i] as number)) * ((upT[j] as number) - (lowT[i] as number))
            - ((lowT[i + 1] as number) - (lowT[i] as number)) * ((upS[j] as number) - (lowS[i] as number))
          : -1;
        const areaUp = j < u1
          ? ((upS[j + 1] as number) - (lowS[i] as number)) * ((upT[j] as number) - (lowT[i] as number))
            - ((upT[j + 1] as number) - (lowT[i] as number)) * ((upS[j] as number) - (lowS[i] as number))
          : -1;
        const okLow = i < l1 && solid(areaLow, lowS[i] as number, lowT[i] as number, lowS[i + 1] as number, lowT[i + 1] as number, upS[j] as number, upT[j] as number);
        const okUp = j < u1 && solid(areaUp, lowS[i] as number, lowT[i] as number, upS[j + 1] as number, upT[j + 1] as number, upS[j] as number, upT[j] as number);
        let advanceLow: boolean;
        if (i >= l1) advanceLow = false;
        else if (j >= u1) advanceLow = true;
        else {
          advanceLow = (lowS[i + 1] as number) <= (upS[j + 1] as number);
          // Where the sloped top meets the line below (a gable's eave corner) the default pick is a
          // zero-area triangle; take the other side first so the rest fans to the apex without T-junctions.
          if (advanceLow && !okLow) advanceLow = false;
          else if (!advanceLow && !okUp && okLow) advanceLow = true;
        }
        if (advanceLow) {
          if (okLow) part.tri(lowV[i] as number, lowV[i + 1] as number, upV[j] as number);
          i++;
        } else {
          if (okUp) part.tri(lowV[i] as number, upV[j + 1] as number, upV[j] as number);
          j++;
        }
      }
    };

    // ---- bands between level lines ----
    for (let k = 0; k + 1 < ts.length; k++) {
      const t0 = ts[k] as number;
      const t1 = ts[k + 1] as number;
      const part = w.part(materialAt((t0 + t1) / 2));
      const lowS = lineS[k] as number[];
      const upS = lineS[k + 1] as number[];
      const lowV = vertsOf(part, k);
      const upV = vertsOf(part, k + 1);
      const lowT = lowS.map(() => t0);
      const upT = upS.map(() => t1);
      const cover = this.openings.filter((o) => o.t0 <= t0 + EPS && o.t1 >= t1 - EPS).sort((a, b) => a.s0 - b.s0);
      let cursor = 0;
      const stretch = (sa: number, sb: number) => {
        if (sb - sa < EPS) return;
        zip(part, lowS, lowT, lowV, indexOfNear(lowS, sa), indexOfNear(lowS, sb), upS, upT, upV, indexOfNear(upS, sa), indexOfNear(upS, sb));
      };
      for (const o of cover) {
        if (o.s0 > cursor) stretch(cursor, o.s0);
        if (o.s1 > cursor) cursor = o.s1;
      }
      stretch(cursor, L);
    }

    // ---- the sloped top, if any ----
    if (!flatTop) {
      const k = ts.length - 1;
      const part = w.part(materialAt(tTop + 0.01));
      const lowS = lineS[k] as number[];
      const lowV = vertsOf(part, k);
      const lowT = lowS.map(() => tTop);
      const prof = this.top;
      const upS = prof.map((p) => p.s);
      const upT = prof.map((p) => p.t);
      const upV = prof.map((p) => part.v(f.ox + p.s * f.sx, f.oy + p.t, f.oz + p.s * f.sz, nx, 0, nz, f.uOff + p.s, f.vOff + p.t, aoAt(p.s, p.t)));
      zip(part, lowS, lowT, lowV, 0, lowS.length - 1, upS, upT, upV, 0, upS.length - 1);
    }
  }
}
