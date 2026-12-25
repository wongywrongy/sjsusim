/**
 * Footprint polygons to plain triangle arrays: vertical walls plus a flat cap. Pure TypeScript (no three.js).
 * This is the stand-in building generator until the facade kit takes over.
 *
 * Vertices are written directly in the world frame (x east, y up, z south), so there is no 2D-shape-to-3D step
 * that could mirror north and south. Ring winding is measured, not assumed.
 */
import earcut from 'earcut';
import type { Polygon, XZ } from '../../shared/types';

export type RGB = [r: number, g: number, b: number];

/** A growing triangle soup with per-vertex colour. */
export class MeshBuilder {
  positions: number[] = [];
  normals: number[] = [];
  colors: number[] = [];
  indices: number[] = [];

  get vertexCount(): number {
    return this.positions.length / 3;
  }

  get triangleCount(): number {
    return this.indices.length / 3;
  }

  vertex(x: number, y: number, z: number, nx: number, ny: number, nz: number, c: RGB): number {
    this.positions.push(x, y, z);
    this.normals.push(nx, ny, nz);
    this.colors.push(c[0], c[1], c[2]);
    return this.positions.length / 3 - 1;
  }

  /** World-space bounding box of everything added so far. */
  bounds(): { min: [number, number, number]; max: [number, number, number] } {
    const min: [number, number, number] = [Infinity, Infinity, Infinity];
    const max: [number, number, number] = [-Infinity, -Infinity, -Infinity];
    const p = this.positions;
    for (let i = 0; i < p.length; i += 3) {
      for (let k = 0; k < 3; k++) {
        const v = p[i + k]!;
        if (v < min[k]!) min[k] = v;
        if (v > max[k]!) max[k] = v;
      }
    }
    return { min, max };
  }
}

/** Twice the signed area in map view (east right, north up). Positive = counter-clockwise seen from above. */
export function signedAreaMap(ring: XZ[]): number {
  let a = 0;
  for (let i = 0; i < ring.length; i++) {
    const p = ring[i]!;
    const q = ring[(i + 1) % ring.length]!;
    a += p[0] * -q[1] - q[0] * -p[1];
  }
  return a;
}

export function polygonArea(polygon: Polygon): number {
  let a = Math.abs(signedAreaMap(polygon.outer)) / 2;
  for (const h of polygon.holes ?? []) a -= Math.abs(signedAreaMap(h)) / 2;
  return a;
}

function dedupe(ring: XZ[]): XZ[] {
  const out: XZ[] = [];
  for (const p of ring) {
    const last = out[out.length - 1];
    if (!last || Math.abs(last[0] - p[0]) > 1e-6 || Math.abs(last[1] - p[1]) > 1e-6) out.push(p);
  }
  const first = out[0];
  const last = out[out.length - 1];
  if (out.length > 1 && first && last && Math.abs(first[0] - last[0]) < 1e-6 && Math.abs(first[1] - last[1]) < 1e-6) out.pop();
  return out;
}

/**
 * Add a prism: walls from y0 to y1 around every ring, and a flat cap at y1. Courtyards (holes) get walls that face
 * into the courtyard and no cap. `bottom` adds a downward cap at y0, for parts that start above the ground.
 */
export function extrudePolygon(out: MeshBuilder, polygon: Polygon, y0: number, y1: number, wall: RGB, roof: RGB, bottom = false): void {
  const outer = dedupe(polygon.outer);
  if (outer.length < 3 || !(y1 > y0)) return;
  const holes = (polygon.holes ?? []).map(dedupe).filter((h) => h.length >= 3);

  // Walls. For a ring that runs counter-clockwise in map view the outside is on the right of travel: (-dz, 0, dx).
  const walls = (ring: XZ[], solidOnLeft: boolean) => {
    const n = ring.length;
    for (let i = 0; i < n; i++) {
      const a = solidOnLeft ? ring[i]! : ring[(i + 1) % n]!;
      const b = solidOnLeft ? ring[(i + 1) % n]! : ring[i]!;
      const dx = b[0] - a[0];
      const dz = b[1] - a[1];
      const len = Math.hypot(dx, dz);
      if (len < 1e-6) continue;
      const nx = -dz / len;
      const nz = dx / len;
      const v0 = out.vertex(a[0], y0, a[1], nx, 0, nz, wall);
      const v1 = out.vertex(b[0], y0, b[1], nx, 0, nz, wall);
      const v2 = out.vertex(b[0], y1, b[1], nx, 0, nz, wall);
      const v3 = out.vertex(a[0], y1, a[1], nx, 0, nz, wall);
      out.indices.push(v0, v1, v2, v0, v2, v3);
    }
  };
  walls(outer, signedAreaMap(outer) > 0);
  // A hole is a void: the solid is on the outside, so its walls face inward. Same rule, opposite sense.
  for (const h of holes) walls(h, signedAreaMap(h) < 0);

  // Caps.
  const flat: number[] = [];
  const holeStarts: number[] = [];
  for (const p of outer) flat.push(p[0], p[1]);
  for (const h of holes) {
    holeStarts.push(flat.length / 2);
    for (const p of h) flat.push(p[0], p[1]);
  }
  const tris = earcut(flat, holeStarts.length ? holeStarts : undefined, 2);
  const cap = (y: number, ny: number, color: RGB) => {
    const base = out.vertexCount;
    for (let i = 0; i < flat.length; i += 2) out.vertex(flat[i]!, y, flat[i + 1]!, 0, ny, 0, color);
    for (let i = 0; i < tris.length; i += 3) {
      const a = tris[i]!;
      const b = tris[i + 1]!;
      const c = tris[i + 2]!;
      // Geometric normal's Y sign: positive when the triangle runs clockwise in the (x, z) plane.
      const cross = (flat[b * 2]! - flat[a * 2]!) * (flat[c * 2 + 1]! - flat[a * 2 + 1]!) - (flat[b * 2 + 1]! - flat[a * 2 + 1]!) * (flat[c * 2]! - flat[a * 2]!);
      const facesUp = cross < 0;
      if (facesUp === ny > 0) out.indices.push(base + a, base + b, base + c);
      else out.indices.push(base + a, base + c, base + b);
    }
  };
  cap(y1, 1, roof);
  if (bottom) cap(y0, -1, wall);
}

// ---------- which volumes stand in for a building ----------

export interface Volume {
  polygon: Polygon;
  /** World Y of the bottom and top. */
  y0: number;
  y1: number;
  /** The volume starts above the ground, so it needs an underside. */
  floating: boolean;
}

/** Walls start this far below baseY so nothing shows under them on a slope. */
export const SKIRT = 1.5;

/** The lowest ground along a ring, looked at about every `step` meters and at every corner. */
export function lowestAlong(ring: XZ[], groundAt: (x: number, z: number) => number, step = 2): number {
  let low = Infinity;
  for (let i = 0; i < ring.length; i++) {
    const p = ring[i]!;
    const q = ring[(i + 1) % ring.length]!;
    const n = Math.max(1, Math.ceil(Math.hypot(q[0] - p[0], q[1] - p[1]) / step));
    for (let k = 0; k < n; k++) low = Math.min(low, groundAt(p[0] + ((q[0] - p[0]) * k) / n, p[1] + ((q[1] - p[1]) * k) / n));
  }
  return low;
}

/**
 * The boxes to draw for one manifest entry: its footprint up to `height`, or its `parts` where the entry has them.
 * Parts are `building:part` volumes measured from baseY. If they cover most of the footprint they replace it
 * (Tower Hall is a tower on low wings, not one tall slab); if they cover only some, the footprint stays underneath.
 */
export function entryVolumes(e: { footprint: Polygon[]; baseY: number; height: number; heightSource?: string; parts?: { footprint: Polygon; minHeight: number; height: number }[] }): Volume[] {
  const out: Volume[] = [];
  const parts = (e.parts ?? []).filter((p) => p.height > p.minHeight + 0.05);
  const whole = (height: number) => {
    for (const polygon of e.footprint) out.push({ polygon, y0: e.baseY - SKIRT, y1: e.baseY + height, floating: false });
  };
  if (parts.length === 0) {
    whole(e.height);
    return out;
  }
  let footArea = 0;
  for (const p of e.footprint) footArea += polygonArea(p);
  let partArea = 0;
  for (const p of parts) if (p.minHeight < 0.5) partArea += polygonArea(p.footprint);
  if (partArea < 0.8 * footArea) {
    // When the entry's own height was only borrowed from its tallest part, the body is as tall as the lowest part.
    const borrowed = e.heightSource === 'building:part';
    whole(borrowed ? Math.max(3, Math.min(...parts.map((p) => p.height))) : e.height);
  }
  for (const p of parts) {
    const floating = p.minHeight > 0.05;
    out.push({ polygon: p.footprint, y0: floating ? e.baseY + p.minHeight : e.baseY - SKIRT, y1: e.baseY + p.height, floating });
  }
  return out;
}
