/**
 * Roofs.
 *
 * Flat: a deck set down behind a parapet, with the parapet's inner face and a coping on top.
 *
 * Pitched (gabled, hipped, shed, pyramidal): the roof is a height function over the ground plane,
 * defined from the ridge axis. The footprint triangulation is split along the folds of that
 * function and lifted onto it, and the walls rise to the same function (plan.ts), so the roof
 * closes on any footprint without a straight skeleton. Eaves are strips pushed out from each
 * edge and lifted the same way, with a soffit under them and a fascia on their outer edge.
 */
import { edgeNormal, miterDirs, offsetRing, triangulate, type P2 } from './geom';
import { quadW, triW, type V3 } from './mesh';
import type { Crease, Volume } from './plan';
import type { EmitCtx } from './walls';

type T2 = [P2, P2, P2];

function lexLess(a: P2, b: P2): boolean {
  return a[0] < b[0] || (a[0] === b[0] && a[1] < b[1]);
}

/** Point where segment pq crosses the line; computed from a canonical end so both neighbours agree bit for bit. */
function crossPoint(p: P2, dp: number, q: P2, dq: number): P2 {
  if (lexLess(q, p)) return crossPoint(q, dq, p, dp);
  const t = dp / (dp - dq);
  return [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t];
}

/** Split triangles along a line so no triangle straddles it. */
export function splitByLine(tris: T2[], c: Crease): T2[] {
  const out: T2[] = [];
  const side = (p: P2) => {
    const d = c.nx * p[0] + c.nz * p[1] - c.c;
    return Math.abs(d) < 1e-6 ? 0 : d;
  };
  for (const t of tris) {
    const d = [side(t[0]), side(t[1]), side(t[2])] as [number, number, number];
    const pos = d.filter((v) => v > 0).length;
    const neg = d.filter((v) => v < 0).length;
    if (pos === 0 || neg === 0) {
      out.push(t);
      continue;
    }
    const front: P2[] = [];
    const back: P2[] = [];
    for (let i = 0; i < 3; i++) {
      const p = t[i] as P2;
      const q = t[(i + 1) % 3] as P2;
      const dp = d[i] as number;
      const dq = d[(i + 1) % 3] as number;
      if (dp >= 0) front.push(p);
      if (dp <= 0) back.push(p);
      if ((dp > 0 && dq < 0) || (dp < 0 && dq > 0)) {
        const x = crossPoint(p, dp, q, dq);
        front.push(x);
        back.push(x);
      }
    }
    for (const poly of [front, back]) {
      for (let i = 1; i + 1 < poly.length; i++) out.push([poly[0] as P2, poly[i] as P2, poly[i + 1] as P2]);
    }
  }
  return out;
}

function splitAll(tris: T2[], creases: readonly Crease[]): T2[] {
  let cur = tris;
  for (const c of creases) cur = splitByLine(cur, c);
  return cur;
}

/** Parameters (0..1) where segment ab crosses a fold, sorted, with the two ends included. */
function segmentCuts(creases: readonly Crease[], a: P2, b: P2): number[] {
  const ts = [0, 1];
  for (const c of creases) {
    const da = c.nx * a[0] + c.nz * a[1] - c.c;
    const db = c.nx * b[0] + c.nz * b[1] - c.c;
    if ((da > 1e-7 && db < -1e-7) || (da < -1e-7 && db > 1e-7)) ts.push(da / (da - db));
  }
  ts.sort((p, q) => p - q);
  return ts.filter((t, i) => i === 0 || t - (ts[i - 1] as number) > 1e-6);
}

function polyTris(vol: Volume): T2[] {
  const { points, tris } = triangulate(vol.poly);
  const out: T2[] = [];
  for (let i = 0; i + 2 < tris.length; i += 3) out.push([points[tris[i] as number] as P2, points[tris[i + 1] as number] as P2, points[tris[i + 2] as number] as P2]);
  return out;
}

const UP: V3 = [0, 1, 0];
const DOWN: V3 = [0, -1, 0];

// ---------- flat ----------

export function emitFlatRoof(ctx: EmitCtx, vol: Volume): void {
  const { w, plan, lod } = ctx;
  const spec = plan.spec;
  const uvOff = (plan.seed % 97) * 0.37;
  const yTop = vol.y0 + vol.H;
  const parapet = vol.H - vol.deckT;
  const tris = polyTris(vol);
  const roofPart = w.part(spec.roofMat);

  if (vol.floating) {
    const under = w.part('concrete');
    for (const t of tris) triW(under, [t[0][0], vol.y0, t[0][1]], [t[1][0], vol.y0, t[1][1]], [t[2][0], vol.y0, t[2][1]], DOWN, 0.5, uvOff);
  }

  if (lod === 2 || parapet < 0.05) {
    for (const t of tris) triW(roofPart, [t[0][0], yTop, t[0][1]], [t[1][0], yTop, t[1][1]], [t[2][0], yTop, t[2][1]], UP, 1, uvOff);
    if (!(lod <= 1 && spec.pent) || vol.roofbox) return;
  } else {
    const yDeck = vol.y0 + vol.deckT;
    for (const t of tris) triW(roofPart, [t[0][0], yDeck, t[0][1]], [t[1][0], yDeck, t[1][1]], [t[2][0], yDeck, t[2][1]], UP, 0.96, uvOff);

    const T = Math.min(spec.parapetT, 0.45);
    const co = lod === 0 ? spec.copingOut : 0;
    const ch = lod === 0 ? spec.copingH : 0;
    const wallPart = w.part(spec.wall);
    const copingPart = w.part(lod === 0 ? spec.copingMat : spec.wall);
    vol.rings.forEach((ring, ri) => {
      const dirs = miterDirs(ring);
      const inner = offsetRing(ring, -T, dirs);
      const outerC = offsetRing(ring, co, dirs);
      const innerC = offsetRing(ring, -(T + co), dirs);
      const n = ring.length;
      for (let i = 0; i < n; i++) {
        const run = vol.runs.find((r) => r.ring === ri && r.edge === i);
        if (run && run.hidden) continue;
        const j = (i + 1) % n;
        const a = ring[i] as P2;
        const b = ring[j] as P2;
        const nn = edgeNormal(a, b);
        const inward: V3 = [-nn[0], 0, -nn[1]];
        const outward: V3 = [nn[0], 0, nn[1]];
        const ia = inner[i] as P2;
        const ib = inner[j] as P2;
        // inner face of the parapet
        quadW(wallPart, [ia[0], yDeck, ia[1]], [ib[0], yDeck, ib[1]], [ib[0], yTop, ib[1]], [ia[0], yTop, ia[1]], inward, [0.6, 0.6, 0.95, 0.95], uvOff);
        const oa = outerC[i] as P2;
        const ob = outerC[j] as P2;
        const ca = innerC[i] as P2;
        const cb = innerC[j] as P2;
        const yc = yTop + ch;
        // top of the coping (or just the wall head at lod 1)
        quadW(copingPart, [oa[0], yc, oa[1]], [ob[0], yc, ob[1]], [cb[0], yc, cb[1]], [ca[0], yc, ca[1]], UP, 1, uvOff);
        if (lod === 0 && ch > 0.005) {
          quadW(copingPart, [oa[0], yTop, oa[1]], [ob[0], yTop, ob[1]], [ob[0], yc, ob[1]], [oa[0], yc, oa[1]], outward, 0.92, uvOff);
          quadW(copingPart, [ca[0], yTop, ca[1]], [cb[0], yTop, cb[1]], [cb[0], yc, cb[1]], [ca[0], yc, ca[1]], inward, 0.9, uvOff);
          if (co > 0.004) {
            quadW(copingPart, [a[0], yTop, a[1]], [b[0], yTop, b[1]], [ob[0], yTop, ob[1]], [oa[0], yTop, oa[1]], DOWN, 0.6, uvOff);
            quadW(copingPart, [ia[0], yTop, ia[1]], [ib[0], yTop, ib[1]], [cb[0], yTop, cb[1]], [ca[0], yTop, ca[1]], DOWN, 0.6, uvOff);
          }
        }
      }
    });
  }

  // Clay tile skirt hung on the outside of the parapet.
  if (spec.pent && lod <= 1 && !vol.roofbox) {
    const p = spec.pent;
    const tile = w.part(p.mat);
    const under = w.part(spec.soffitMat);
    const ring = vol.rings[0] as P2[];
    const dirs = miterDirs(ring);
    const outer = offsetRing(ring, p.out, dirs);
    const n = ring.length;
    const y1 = yTop + 0.04;
    const y0 = yTop - p.drop;
    for (let i = 0; i < n; i++) {
      const run = vol.runs.find((r) => r.ring === 0 && r.edge === i);
      if (run && run.hidden) continue;
      const j = (i + 1) % n;
      const a = ring[i] as P2;
      const b = ring[j] as P2;
      const oa = outer[i] as P2;
      const ob = outer[j] as P2;
      const nn = edgeNormal(a, b);
      quadW(tile, [oa[0], y0, oa[1]], [ob[0], y0, ob[1]], [b[0], y1, b[1]], [a[0], y1, a[1]], UP, [0.95, 0.95, 1, 1], uvOff);
      quadW(under, [a[0], y0 - 0.02, a[1]], [b[0], y0 - 0.02, b[1]], [ob[0], y0 - 0.02, ob[1]], [oa[0], y0 - 0.02, oa[1]], DOWN, [0.5, 0.5, 0.7, 0.7], uvOff);
      quadW(tile, [oa[0], y0 - 0.02, oa[1]], [ob[0], y0 - 0.02, ob[1]], [ob[0], y0 + 0.05, ob[1]], [oa[0], y0 + 0.05, oa[1]], [nn[0], 0, nn[1]], 0.85, uvOff);
    }
  }
}

// ---------- pitched ----------

export function emitPitchedRoof(ctx: EmitCtx, vol: Volume): void {
  const { w, plan, lod } = ctx;
  const spec = plan.spec;
  const roof = vol.roof;
  const E = vol.y0 + vol.H;
  const uvOff = (plan.seed % 89) * 0.41;
  const yAt = (p: P2) => E + roof.hAt(p[0], p[1]);
  const top = w.part(spec.roofMat);
  const lift = (p: P2, dy = 0): V3 => [p[0], yAt(p) + dy, p[1]];

  for (const t of splitAll(polyTris(vol), roof.creases)) triW(top, lift(t[0]), lift(t[1]), lift(t[2]), UP, 1, uvOff);
  if (lod === 2) return;

  // ---- eaves ----
  const ring = vol.rings[0] as P2[];
  const n = ring.length;
  const { vx, vz } = roof.rect;
  const allEaves = roof.kind === 'hipped' || roof.kind === 'pyramidal';
  const over: number[] = [];
  const normals: [number, number][] = [];
  for (let i = 0; i < n; i++) {
    const nn = edgeNormal(ring[i] as P2, ring[(i + 1) % n] as P2);
    normals.push(nn);
    const acrossRidge = Math.abs(nn[0] * vx + nn[1] * vz);
    over.push(allEaves || acrossRidge > 0.7 ? spec.eave : spec.rake);
  }
  const strips: T2[] = [];
  const outerEdges: { a: P2; b: P2; n: [number, number] }[] = [];
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n;
    const a = ring[i] as P2;
    const b = ring[j] as P2;
    const nn = normals[i] as [number, number];
    const o = over[i] as number;
    if (o < 0.02) continue;
    const a2: P2 = [a[0] + nn[0] * o, a[1] + nn[1] * o];
    const b2: P2 = [b[0] + nn[0] * o, b[1] + nn[1] * o];
    strips.push([a, b, b2], [a, b2, a2]);
    outerEdges.push({ a: a2, b: b2, n: nn });
    // fill the outside corner at b with a kite up to the meeting point of the two eave lines
    const n1 = normals[j] as [number, number];
    const o1 = over[j] as number;
    const det = nn[0] * n1[1] - nn[1] * n1[0];
    const turn = -det; // > 0: outside corner
    if (turn > 0.2 && o1 >= 0.02) {
      const r0 = b[0] * nn[0] + b[1] * nn[1] + o;
      const r1 = b[0] * n1[0] + b[1] * n1[1] + o1;
      const cx = (r0 * n1[1] - r1 * nn[1]) / det;
      const cz = (nn[0] * r1 - n1[0] * r0) / det;
      const c: P2 = [cx, cz];
      const b3: P2 = [b[0] + n1[0] * o1, b[1] + n1[1] * o1];
      if (Math.hypot(cx - b[0], cz - b[1]) < (o + o1) * 3) {
        strips.push([b, b2, c], [b, c, b3]);
        outerEdges.push({ a: b2, b: c, n: nn }, { a: c, b: b3, n: n1 });
      }
    }
  }
  const stripTris = splitAll(strips, roof.creases);
  for (const t of stripTris) triW(top, lift(t[0]), lift(t[1]), lift(t[2]), UP, 1, uvOff);
  const thick = spec.roofThick;
  const soffit = w.part(spec.soffitMat);
  for (const t of stripTris) triW(soffit, lift(t[0], -thick), lift(t[1], -thick), lift(t[2], -thick), DOWN, 0.6, uvOff);
  const fascia = w.part(spec.trim);
  for (const e of outerEdges) {
    const cuts = segmentCuts(roof.creases, e.a, e.b);
    for (let k = 0; k + 1 < cuts.length; k++) {
      const t0 = cuts[k] as number;
      const t1 = cuts[k + 1] as number;
      const p: P2 = [e.a[0] + (e.b[0] - e.a[0]) * t0, e.a[1] + (e.b[1] - e.a[1]) * t0];
      const q: P2 = [e.a[0] + (e.b[0] - e.a[0]) * t1, e.a[1] + (e.b[1] - e.a[1]) * t1];
      quadW(fascia, lift(p, -thick), lift(q, -thick), lift(q), lift(p), [e.n[0], 0, e.n[1]], [0.8, 0.8, 0.95, 0.95], uvOff);
    }
  }
}

export function emitRoof(ctx: EmitCtx, vol: Volume): void {
  if (vol.roof.kind === 'flat') emitFlatRoof(ctx, vol);
  else emitPitchedRoof(ctx, vol);
}
