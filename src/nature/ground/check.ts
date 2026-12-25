/**
 * Checks on a built ground mesh that need no GPU: plan area, and edges that are not shared.
 * Used by the unit tests and by labs/nature/tools/ground-report.ts.
 */
import { NOT_WALKABLE, type GroundMesh } from './mesh';

const q = (v: number): number => Math.round(v * 2000); // 0.5 mm
const key = (x: number, z: number): string => `${q(x)},${q(z)}`;

/** Sum of the plan-view areas of the walkable triangles, per surface id and in total. */
export function planArea(mesh: GroundMesh): { total: number; bySurf: Float64Array } {
  const bySurf = new Float64Array(256);
  let total = 0;
  for (const c of mesh.chunks) {
    const p = c.positions;
    for (let t = 0; t < c.indices.length; t += 3) {
      const s = c.triSurf[t / 3]!;
      if (s === NOT_WALKABLE) continue;
      const a = c.indices[t]! * 3;
      const b = c.indices[t + 1]! * 3;
      const d = c.indices[t + 2]! * 3;
      const area = Math.abs((p[b]! - p[a]!) * (p[d + 2]! - p[a + 2]!) - (p[b + 2]! - p[a + 2]!) * (p[d]! - p[a]!)) / 2;
      bySurf[s]! += area;
      total += area;
    }
  }
  return { total, bySurf };
}

export interface OpenEdge {
  ax: number;
  az: number;
  bx: number;
  bz: number;
  surf: number;
}

/**
 * Edges of walkable triangles with no triangle on the other side, not counting the outer border
 * of the mesh. Seen from above the ground must be watertight, so every such edge is a gap or a
 * T-junction: a place where a hairline crack can show.
 */
export function openEdges(mesh: GroundMesh): OpenEdge[] {
  // Treads replace the ground under a flight of steps and do not share its vertices; skirts
  // close that seam. Edges on a flight are left out.
  const onFlight = (x: number, z: number): boolean => {
    for (const f of mesh.flights) {
      const half = f.width / 2 + 0.03;
      for (let i = 1; i < f.points.length; i++) {
        const a = f.points[i - 1]!;
        const b = f.points[i]!;
        const dx = b[0] - a[0];
        const dz = b[1] - a[1];
        const len = Math.hypot(dx, dz);
        if (len < 1e-6) continue;
        const t = ((x - a[0]) * dx + (z - a[1]) * dz) / len;
        const d = Math.abs((x - a[0]) * dz - (z - a[1]) * dx) / len;
        if (t >= -0.03 && t <= len + 0.03 && d <= half) return true;
      }
    }
    return false;
  };
  const edges = new Map<string, OpenEdge[]>();
  for (const c of mesh.chunks) {
    const p = c.positions;
    for (let t = 0; t < c.indices.length; t += 3) {
      const s = c.triSurf[t / 3]!;
      if (s === NOT_WALKABLE) continue;
      for (let k = 0; k < 3; k++) {
        const a = c.indices[t + k]! * 3;
        const b = c.indices[t + ((k + 1) % 3)]! * 3;
        const e = { ax: p[a]!, az: p[a + 2]!, bx: p[b]!, bz: p[b + 2]!, surf: s };
        const id = `${key(e.ax, e.az)}>${key(e.bx, e.bz)}`;
        const list = edges.get(id);
        if (list) list.push(e);
        else edges.set(id, [e]);
      }
    }
  }
  const { minX, minZ, maxX, maxZ } = mesh.bounds;
  const EPS = 2e-3;
  const border = (e: OpenEdge): boolean =>
    (Math.abs(e.ax - minX) < EPS && Math.abs(e.bx - minX) < EPS) ||
    (Math.abs(e.ax - maxX) < EPS && Math.abs(e.bx - maxX) < EPS) ||
    (Math.abs(e.az - minZ) < EPS && Math.abs(e.bz - minZ) < EPS) ||
    (Math.abs(e.az - maxZ) < EPS && Math.abs(e.bz - maxZ) < EPS);
  const open: OpenEdge[] = [];
  for (const [id, list] of edges) {
    const [from, to] = id.split('>') as [string, string];
    const back = edges.get(`${to}>${from}`);
    const missing = list.length - (back ? back.length : 0);
    if (missing <= 0) continue;
    for (let i = 0; i < missing; i++) {
      const e = list[i]!;
      if (!border(e) && !(onFlight(e.ax, e.az) && onFlight(e.bx, e.bz))) open.push(e);
    }
  }
  return open;
}
