/**
 * Puts a finer piece of ground into the campus mesh without moving anything around it (build-wear.ts).
 *
 * The shipped triangles are cut along the outline of the piece and stay exactly where they were outside it. The new triangles are
 * cut along the same outline and take the shipped height there. Corners that only one side has are added to the other, so that no
 * gap opens between them.
 */
import type { XZ } from '../../../shared/types';
import type { GroundChunk } from '../../../src/nature/ground/mesh';

/** Outline of a piece: outward unit normal and distance per side. */
export type Convex = [nx: number, nz: number, d: number][];

const EPS = 2e-4;

/** `grow`: this much larger on every side. */
export function convex(ring: XZ[], grow = 0): Convex {
  let area = 0;
  ring.forEach(([x, z], i) => {
    const [a, b] = ring[(i + 1) % ring.length]!;
    area += x * b - a * z;
  });
  const s = Math.sign(area);
  const sides = ring.map(([x, z], i): [number, number, number] => {
    const [a, b] = ring[(i + 1) % ring.length]!;
    const l = Math.hypot(a - x, b - z);
    const [nx, nz] = [(s * (b - z)) / l, (-s * (a - x)) / l];
    return [nx, nz, nx * x + nz * z + grow];
  });
  if (ring.some(([x, z]) => sides.some(([a, b, d]) => a * x + b * z > d - grow + 1e-6))) throw new Error('the outline of a piece must be convex');
  return sides;
}

/** x y z, normal x y z, edge weight. */
type Corner = [number, number, number, number, number, number, number];
export interface Tri {
  p: [Corner, Corner, Corner];
  surf: number;
  flags: number;
  tri: number;
}

export function triangles(c: GroundChunk): Tri[] {
  const at = (v: number): Corner => [c.positions[v * 3]!, c.positions[v * 3 + 1]!, c.positions[v * 3 + 2]!, c.normals[v * 4]!, c.normals[v * 4 + 1]!, c.normals[v * 4 + 2]!, c.surf[v * 4 + 1]!];
  return Array.from(c.triSurf, (tri, t) => {
    const [a, b, d] = [c.indices[t * 3]!, c.indices[t * 3 + 1]!, c.indices[t * 3 + 2]!];
    return { p: [at(a), at(b), at(d)], surf: c.surf[a * 4]!, flags: c.surf[a * 4 + 2]!, tri };
  });
}

const mix = (a: Corner, b: Corner, t: number): Corner => a.map((v, i) => v + (b[i]! - v) * t) as Corner;

/** Cuts along one side of an outline: what lies beyond it, and what does not. */
function split(poly: Corner[], [nx, nz, d]: Convex[number]): [Corner[], Corner[]] {
  const far = poly.map((p) => nx * p[0] + nz * p[2] - d).map((v) => (Math.abs(v) < EPS ? 0 : v));
  if (far.every((v) => v <= 0)) return [[], poly];
  if (far.every((v) => v >= 0)) return [poly, []];
  const out: Corner[] = [];
  const rest: Corner[] = [];
  poly.forEach((p, i) => {
    const j = (i + 1) % poly.length;
    if (far[i]! >= 0) out.push(p);
    if (far[i]! <= 0) rest.push(p);
    if (far[i]! * far[j]! < 0) {
      // from the same end whichever way round, so that both triangles of an edge get the same corner
      const [a, b, fa, fb] = far[i]! < 0 ? [p, poly[j]!, far[i]!, far[j]!] : [poly[j]!, p, far[j]!, far[i]!];
      const m = mix(a, b, fa / (fa - fb));
      out.push(m);
      rest.push(m);
    }
  });
  return [out, rest];
}

const fan = (poly: Corner[], t: Tri): Tri[] => {
  const out: Tri[] = [];
  for (let i = 1; i + 1 < poly.length; i++) out.push({ ...t, p: [poly[0]!, poly[i]!, poly[i + 1]!] });
  return out;
};

/** The parts of the triangles inside any of the pieces, and the parts outside all of them. Uncut triangles stay the same object. */
export function cut(tris: Tri[], pieces: Convex[]): { inside: Tri[]; outside: Tri[] } {
  const inside: Tri[] = [];
  const outside: Tri[] = [];
  for (const t of tris) {
    let rest: Corner[][] = [t.p];
    const got: Corner[][] = [];
    for (const piece of pieces) {
      const next: Corner[][] = [];
      for (const poly of rest) {
        const beyond: Corner[][] = [];
        let left = poly;
        for (const side of piece) {
          const [out, stay] = split(left, side);
          if (out.length > 2) beyond.push(out);
          left = stay;
          if (left.length < 3) break;
        }
        if (left.length < 3) next.push(poly);
        else {
          got.push(left);
          next.push(...beyond);
        }
      }
      rest = next;
    }
    if (!got.length) outside.push(t);
    else if (!rest.length && got.length === 1 && got[0] === t.p) inside.push(t);
    else {
      for (const g of got) inside.push(...fan(g, t));
      for (const r of rest) outside.push(...fan(r, t));
    }
  }
  return { inside, outside };
}

/** On the outline of the pieces taken together? */
export function onOutline(x: number, z: number, pieces: Convex[], tol = 0.004): boolean {
  let best = Infinity;
  for (const p of pieces) best = Math.min(best, Math.max(...p.map(([nx, nz, d]) => nx * x + nz * z - d)));
  return Math.abs(best) < tol;
}

/** Along the line of one side? The edge may run on past the corners of the piece. */
const alongSide = (a: Corner, b: Corner, pieces: Convex[]): boolean => pieces.some((p) => p.some(([nx, nz, d]) => Math.abs(nx * a[0] + nz * a[2] - d) < 0.004 && Math.abs(nx * b[0] + nz * b[2] - d) < 0.004));

/** Puts the corners on the outline on the grid of the file, so that both sides round the same way. */
export function settle(tris: Tri[], pieces: Convex[], snap: (p: Corner) => [number, number, number]): void {
  for (const t of tris) for (const p of t.p) if (onOutline(p[0], p[2], pieces)) [p[0], p[1], p[2]] = snap(p);
}

type Edge = [Corner, Corner, number];
const edgesOf = (tris: Tri[], pieces: Convex[]): Edge[] => {
  const out: Edge[] = [];
  for (const t of tris) {
    for (let k = 0; k < 3; k++) {
      const [a, b] = [t.p[k]!, t.p[(k + 1) % 3]!];
      if (Math.hypot(a[0] - b[0], a[2] - b[2]) > 1e-3 && alongSide(a, b, pieces)) out.push([a, b, t.surf]);
    }
  }
  return out;
};

class Bins<T> {
  private readonly m = new Map<string, T[]>();
  put(a: Corner, b: Corner, v: T): void {
    for (let i = Math.floor(Math.min(a[0], b[0]) - 0.01); i <= Math.floor(Math.max(a[0], b[0]) + 0.01); i++) {
      for (let j = Math.floor(Math.min(a[2], b[2]) - 0.01); j <= Math.floor(Math.max(a[2], b[2]) + 0.01); j++) {
        const l = this.m.get(`${i},${j}`);
        if (l) l.push(v);
        else this.m.set(`${i},${j}`, [v]);
      }
    }
  }
  at(x: number, z: number): T[] {
    return this.m.get(`${Math.floor(x)},${Math.floor(z)}`) ?? [];
  }
  between(a: Corner, b: Corner): Set<T> {
    const s = new Set<T>();
    for (let i = Math.floor(Math.min(a[0], b[0]) - 0.01); i <= Math.floor(Math.max(a[0], b[0]) + 0.01); i++) for (let j = Math.floor(Math.min(a[2], b[2]) - 0.01); j <= Math.floor(Math.max(a[2], b[2]) + 0.01); j++) for (const v of this.m.get(`${i},${j}`) ?? []) s.add(v);
    return s;
  }
}

/** Gives corners on the outline the height and the normal of the shipped edge they lie on. Returns the largest change in meters. */
export function meet(fresh: Tri[], old: Tri[], pieces: Convex[]): { most: number; alone: number } {
  const bins = new Bins<Edge>();
  for (const e of edgesOf(old, pieces)) bins.put(e[0], e[1], e);
  const ends = new Bins<Corner>();
  for (const t of old) for (const p of t.p) if (onOutline(p[0], p[2], pieces)) ends.put(p, p, p);
  const done = new Set<Corner>();
  let most = 0;
  let alone = 0;
  for (const t of fresh) {
    for (const p of t.p) {
      if (done.has(p) || !onOutline(p[0], p[2], pieces)) continue;
      done.add(p);
      let best: Corner | null = null;
      let score = Infinity;
      for (const [a, b, surf] of bins.at(p[0], p[2])) {
        const [dx, dz] = [b[0] - a[0], b[2] - a[2]];
        const s = ((p[0] - a[0]) * dx + (p[2] - a[2]) * dz) / (dx * dx + dz * dz);
        const l = Math.hypot(dx, dz);
        if (s * l < -0.03 || (s - 1) * l > 0.03 || Math.abs((p[0] - a[0]) * dz - (p[2] - a[2]) * dx) / l > 0.004) continue;
        const m = mix(a, b, Math.max(0, Math.min(1, s)));
        // several levels meet at a kerb: its own surface, the nearest one
        const v = Math.abs(m[1] - p[1]) + (surf === t.surf ? 0 : 0.05) + Math.max(0, -s * l, (s - 1) * l);
        if (v < score) [best, score] = [m, v];
      }
      if (!best || Math.abs(best[1] - p[1]) > 0.1) {
        alone++;
        continue;
      }
      most = Math.max(most, Math.abs(best[1] - p[1]));
      p[1] = best[1];
      if (t.flags === 0) for (let k = 3; k < 6; k++) p[k] = best[k]!;
      for (const e of ends.between(p, p)) if (Math.hypot(e[0] - p[0], e[2] - p[2]) < 0.009 && Math.abs(e[1] - p[1]) < 0.009) [p[0], p[1], p[2]] = e;
    }
  }
  return { most, alone };
}

/** Adds the corners of `from` to the edges of `to` that they lie on, or lie over or under by less than `reach` meters. */
export function share(to: Tri[], from: Tri[], pieces: Convex[], reach = 0.004): Tri[] {
  const bins = new Bins<Corner>();
  const seen = new Set<string>();
  for (const t of from) {
    for (const p of t.p) {
      if (!onOutline(p[0], p[2], pieces)) continue;
      const key = `${Math.round(p[0] * 500)},${Math.round(p[1] * 1000)},${Math.round(p[2] * 500)}`;
      if (seen.has(key)) continue;
      seen.add(key);
      bins.put(p, p, p);
    }
  }
  const out: Tri[] = [];
  for (const t of to) {
    let parts = [t];
    for (let k = 0; k < 3; k++) {
      const [a, b] = [t.p[k]!, t.p[(k + 1) % 3]!];
      if (!alongSide(a, b, pieces)) continue;
      const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]] as const;
      const l2 = d[0] ** 2 + d[1] ** 2 + d[2] ** 2;
      if (l2 < 1e-6) continue; // the mesh has triangles without area
      const l = Math.sqrt(l2);
      const on: [number, Corner][] = [];
      for (const p of bins.between(a, b)) {
        const s = ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1] + (p[2] - a[2]) * d[2]) / l2;
        if (s * l < 0.006 || (1 - s) * l < 0.006) continue;
        const off = Math.abs(p[1] - a[1] - s * d[1]);
        if (Math.hypot(p[0] - a[0] - s * d[0], p[2] - a[2] - s * d[2]) > 0.004 || off > reach) continue;
        const twin = on.findIndex((q) => Math.abs(q[0] - s) * l < 0.006);
        if (twin < 0) on.push([s, p]);
        else if (off < Math.abs(on[twin]![1][1] - a[1] - on[twin]![0] * d[1])) on[twin] = [s, p];
      }
      if (!on.length) continue;
      on.sort((x, y) => x[0] - y[0]);
      const next: Tri[] = [];
      for (const q of parts) {
        const i = q.p.findIndex((c, n) => c === a && q.p[(n + 1) % 3] === b);
        if (i < 0) {
          next.push(q);
          continue;
        }
        const c = q.p[(i + 2) % 3]!;
        let from0 = a;
        for (const [s, p] of on) {
          const m = mix(a, b, s);
          [m[0], m[1], m[2]] = [p[0], p[1], p[2]];
          next.push({ ...q, p: [from0, m, c] });
          from0 = m;
        }
        next.push({ ...q, p: [from0, b, c] });
      }
      parts = next;
    }
    out.push(...parts);
  }
  return out;
}

/** One chunk from triangles; `snap` puts a position on the pack grid. Triangles that vanish there are left out. */
export function chunkOf(like: GroundChunk, tris: Tri[], snap: (p: Corner) => [number, number, number]): GroundChunk {
  const verts = new Map<string, number>();
  const pos: number[] = [];
  const nrm: number[] = [];
  const surf: number[] = [];
  const idx: number[] = [];
  const tri: number[] = [];
  for (const t of tris) {
    const q = t.p.map((p) => {
      const [x, y, z] = snap(p);
      const l = Math.hypot(p[3], p[4], p[5]) || 1;
      const n = [3, 4, 5].map((k) => Math.round((p[k]! / l) * 127));
      const w = Math.round(p[6]);
      return { x, y, z, n, w, key: `${Math.round(x * 1000)},${Math.round(y * 1000)},${Math.round(z * 1000)},${n.join()},${w},${t.surf},${t.flags}` };
    });
    const [a, b, c] = q as [(typeof q)[0], (typeof q)[0], (typeof q)[0]];
    const cross = [(b.y - a.y) * (c.z - a.z) - (b.z - a.z) * (c.y - a.y), (b.z - a.z) * (c.x - a.x) - (b.x - a.x) * (c.z - a.z), (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)] as const;
    if (Math.hypot(...cross) < 1e-9) continue;
    for (const v of q) {
      let i = verts.get(v.key);
      if (i === undefined) {
        verts.set(v.key, (i = pos.length / 3));
        pos.push(v.x, v.y, v.z);
        nrm.push(v.n[0]!, v.n[1]!, v.n[2]!, 0);
        surf.push(t.surf, v.w, t.flags, 0);
      }
      idx.push(i);
    }
    tri.push(t.tri);
  }
  const min: [number, number, number] = [Infinity, Infinity, Infinity];
  const max: [number, number, number] = [-Infinity, -Infinity, -Infinity];
  pos.forEach((v, i) => {
    min[i % 3] = Math.min(min[i % 3]!, v);
    max[i % 3] = Math.max(max[i % 3]!, v);
  });
  return { ix: like.ix, iz: like.iz, min, max, positions: new Float32Array(pos), normals: new Int8Array(nrm), surf: new Uint8Array(surf), indices: new Uint32Array(idx), triSurf: new Uint8Array(tri) };
}

/** Edges on the outline that only one triangle has: places where a gap could show. */
export function openEdges(c: GroundChunk, pieces: Convex[]): { open: number; length: number; all: number } {
  const n = new Map<string, number>();
  const len = new Map<string, number>();
  const p = c.positions;
  const key = (v: number): string => `${Math.round(p[v * 3]! * 1000)},${Math.round(p[v * 3 + 1]! * 1000)},${Math.round(p[v * 3 + 2]! * 1000)}`;
  for (let t = 0; t < c.triSurf.length; t++) {
    for (let k = 0; k < 3; k++) {
      const [a, b] = [c.indices[t * 3 + k]!, c.indices[t * 3 + ((k + 1) % 3)]!];
      const [xa, za, xb, zb] = [p[a * 3]!, p[a * 3 + 2]!, p[b * 3]!, p[b * 3 + 2]!];
      if (!onOutline(xa, za, pieces, 0.008) || !onOutline(xb, zb, pieces, 0.008) || !onOutline((xa + xb) / 2, (za + zb) / 2, pieces, 0.008)) continue;
      const [ka, kb] = [key(a), key(b)];
      const e = ka < kb ? `${ka}|${kb}` : `${kb}|${ka}`;
      n.set(e, (n.get(e) ?? 0) + 1);
      len.set(e, Math.hypot(xa - xb, za - zb));
    }
  }
  let open = 0;
  let length = 0;
  for (const [e, k] of n) if (k === 1) [open, length] = [open + 1, length + len.get(e)!];
  return { open, length, all: n.size };
}
