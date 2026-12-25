/**
 * Painted curbs: red where nobody may stop, yellow, green, white, blue. The lines are the city's own survey
 * (curb-paint.json, written by labs/streets/tools/fit_curbs.py). Each one runs along the outline the curb is drawn
 * from, so the paint covers its top and its face exactly.
 */
import type { XZ } from '../../shared/types';
import { CURB_WIDTH } from '../nature/ground/surfaces';
import lines from './curb-paint.json';
import { INK } from './paint';
import type { StreetSurface } from './surface';

const COLOR: Record<string, number> = { red: INK.red, yellow: INK.yellow, green: INK.green, white: INK.white, blue: INK.blue };
/** The survey and the drawn curb may lie this far apart, meters. */
const REACH = 1.5;
/** In front of the concrete, so the two never fight for the same pixel. */
const SKIN = 0.004;

export interface CurbPaint {
  positions: Float32Array;
  normals: Int8Array;
  ink: Uint8Array;
  indices: Uint16Array;
}

interface Ring {
  p: XZ[];
  /** Length up to each point; one more entry for the way back to the first. */
  s: number[];
}

function nearest(r: Ring, [x, z]: XZ): { d: number; s: number } {
  let best = { d: Infinity, s: 0 };
  for (let i = 0; i < r.p.length; i++) {
    const [ax, az] = r.p[i]!;
    const [bx, bz] = r.p[(i + 1) % r.p.length]!;
    const l2 = (bx - ax) ** 2 + (bz - az) ** 2;
    const t = l2 > 0 ? Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / l2)) : 0;
    const d = Math.hypot(ax + (bx - ax) * t - x, az + (bz - az) * t - z);
    if (d < best.d) best = { d, s: r.s[i]! + Math.sqrt(l2) * t };
  }
  return best;
}

/** The outline between two places on it, the short way round, with a point at least every meter. */
function along(r: Ring, a: number, b: number): XZ[] {
  const total = r.s[r.p.length]!;
  let d = b - a;
  if (d > total / 2) d -= total;
  if (d < -total / 2) d += total;
  const [from, len] = d >= 0 ? [a, d] : [b, -d];
  const stops = new Set<number>([0, len]);
  for (let k = 1; k < len; k++) stops.add(k);
  for (let i = 0; i < r.p.length; i++) {
    const at = (((r.s[i]! - from) % total) + total) % total;
    if (at > 0 && at < len) stops.add(at);
  }
  return [...stops].sort((x, y) => x - y).filter((v, i, all) => i === 0 || v - all[i - 1]! > 0.02).map((v) => {
    const s = (from + v) % total;
    let i = 0;
    while (i < r.p.length - 1 && r.s[i + 1]! <= s) i++;
    const [ax, az] = r.p[i]!;
    const [bx, bz] = r.p[(i + 1) % r.p.length]!;
    const t = (s - r.s[i]!) / (r.s[i + 1]! - r.s[i]! || 1);
    return [ax + (bx - ax) * t, az + (bz - az) * t];
  });
}

export function curbPaint(surface: StreetSurface, inside: (x: number, z: number) => boolean, heightAt: (x: number, z: number) => number): CurbPaint {
  const rings: Ring[] = surface.roads.flatMap((r) => [r.outer, ...(r.holes ?? [])]).map((p) => {
    const s = [0];
    for (let i = 0; i < p.length; i++) s.push(s[i]! + Math.hypot(p[(i + 1) % p.length]![0] - p[i]![0], p[(i + 1) % p.length]![1] - p[i]![1]));
    return { p, s };
  });
  const pos: number[] = [];
  const nor: number[] = [];
  const ink: number[] = [];
  const idx: number[] = [];
  for (const [color, line] of lines as unknown as [string, XZ[]][]) {
    const first = line[0]!;
    const last = line[line.length - 1]!;
    let ring: Ring | null = null;
    let d = REACH;
    for (const r of rings) {
      const e = Math.max(nearest(r, first).d, nearest(r, last).d);
      if (e < d) {
        d = e;
        ring = r;
      }
    }
    if (!ring) continue;
    const run = along(ring, nearest(ring, first).s, nearest(ring, last).s);
    const surveyed = line.reduce((n, p, i) => (i ? n + Math.hypot(p[0] - line[i - 1]![0], p[1] - line[i - 1]![1]) : 0), 0);
    const drawn = run.reduce((n, p, i) => (i ? n + Math.hypot(p[0] - run[i - 1]![0], p[1] - run[i - 1]![1]) : 0), 0);
    if (run.length < 2 || drawn > surveyed * 1.4 + 2 || drawn < surveyed * 0.5) continue;
    const base = pos.length / 3;
    run.forEach(([x, z], i) => {
      const a = run[Math.max(0, i - 1)]!;
      const b = run[Math.min(run.length - 1, i + 1)]!;
      const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      let nx = -(b[1] - a[1]) / l;
      let nz = (b[0] - a[0]) / l;
      // (nx, nz) looks at the street
      if (!inside(x + nx * 0.3, z + nz * 0.3)) {
        nx = -nx;
        nz = -nz;
      }
      const top = heightAt(x - nx * CURB_WIDTH * 0.5, z - nz * CURB_WIDTH * 0.5) + SKIN;
      const foot = Math.min(top, heightAt(x + nx * 0.08, z + nz * 0.08));
      const fx = x + nx * SKIN;
      const fz = z + nz * SKIN;
      pos.push(x - nx * CURB_WIDTH, top, z - nz * CURB_WIDTH, fx, top, fz, fx, top, fz, fx, foot, fz);
      const h = [Math.round(nx * 127), 0, Math.round(nz * 127), 0];
      nor.push(0, 127, 0, 0, 0, 127, 0, 0, ...h, ...h);
      for (let k = 0; k < 4; k++) ink.push(COLOR[color] ?? INK.white, 0, 0, 0);
    });
    for (let i = 0; i + 1 < run.length; i++) {
      const a = base + i * 4;
      const b = a + 4;
      // seen from the street: the run goes left to right or right to left
      const p = run[i]!;
      const q = run[i + 1]!;
      const l = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1;
      const street = inside((p[0] + q[0]) / 2 - ((q[1] - p[1]) / l) * 0.3, (p[1] + q[1]) / 2 + ((q[0] - p[0]) / l) * 0.3);
      for (const k of [0, 2]) idx.push(...(street ? [a + k, a + k + 1, b + k, b + k, a + k + 1, b + k + 1] : [a + k, b + k, a + k + 1, b + k, b + k + 1, a + k + 1]));
    }
  }
  return { positions: new Float32Array(pos), normals: new Int8Array(nor), ink: new Uint8Array(ink), indices: new Uint16Array(idx) };
}
