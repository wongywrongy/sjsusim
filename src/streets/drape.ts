/**
 * Lays flat shapes on the drawn ground: each shape is cut along the ground's own triangles, so it lies exactly in their
 * planes. Nothing floats, nothing sinks, and a small depth offset is all it takes to draw without flicker.
 * Pure: plain arrays in and out.
 */
import type { GroundMesh } from '../nature/ground/mesh';
import { SURF, type SurfId } from '../nature/ground/surfaces';
import { INK, type PaintShape } from './paint';

/** The drawn ground: `currentGround()` fits. Its triangle arrays are read directly, which does not build its query index. */
export interface DrapeGround {
  mesh: Pick<GroundMesh, 'chunks'>;
}

export interface DrapedChunk {
  key: string;
  positions: Float32Array;
  /** Signed bytes, normalized: x, y, z, 0. */
  normals: Int8Array;
  /** Bytes: what it is made of (INK), place across a soft strip 0..255 (128 = middle), strength 0..255, 0. */
  ink: Uint8Array;
  indices: Uint32Array;
  /** Where each ink starts in `indices`, in drawing order, and the end. */
  starts: number[];
}

/** Edge of one mesh, meters. */
const CHUNK = 220;
const ROAD: ReadonlySet<number> = new Set<SurfId>([SURF.road, SURF.parking]);
const MIN_AREA = 2e-4;

class Builder {
  pos: number[] = [];
  nrm: number[] = [];
  ink: number[] = [];
  idx: number[][] = Object.values(INK).map(() => []);
}

/** Part of a convex polygon on the inner side of the line a -> b; `flip` when the triangle runs clockwise. */
function clip(poly: number[], ax: number, az: number, bx: number, bz: number, flip: number): number[] {
  const out: number[] = [];
  const ex = (bx - ax) * flip;
  const ez = (bz - az) * flip;
  const n = poly.length / 2;
  let px = poly[2 * n - 2]!;
  let pz = poly[2 * n - 1]!;
  let pd = ex * (pz - az) - ez * (px - ax);
  for (let i = 0; i < n; i++) {
    const x = poly[2 * i]!;
    const z = poly[2 * i + 1]!;
    const d = ex * (z - az) - ez * (x - ax);
    if (d >= 0 !== pd >= 0) {
      const t = pd / (pd - d);
      out.push(px + (x - px) * t, pz + (z - pz) * t);
    }
    if (d >= 0) out.push(x, z);
    px = x;
    pz = z;
    pd = d;
  }
  return out;
}

export interface DrapeResult {
  chunks: DrapedChunk[];
  triangles: number;
  byInk: number[];
}

/** `work` is called now and then so a long job can give the browser a moment; it may return a promise. */
/**
 * The road triangles alone, in bins. The ground's own index answers for a whole box; a line of paint is long, thin and
 * diagonal, so walking only the bins it touches is some thirty times less work.
 */
class RoadIndex {
  private readonly tri: Float32Array;
  private readonly start: Uint32Array;
  private readonly list: Uint32Array;
  private readonly seen: Uint32Array;
  private stamp = 0;
  private readonly x0: number;
  private readonly z0: number;
  private readonly nx: number;
  private readonly nz: number;
  constructor(ground: DrapeGround, b: { minX: number; minZ: number; maxX: number; maxZ: number }) {
    const v: number[] = [];
    for (const c of ground.mesh.chunks) {
      for (let t = 0; t < c.triSurf.length; t++) {
        if (!ROAD.has(c.triSurf[t]!)) continue;
        for (let k = 0; k < 3; k++) {
          const i = c.indices[t * 3 + k]! * 3;
          v.push(c.positions[i]!, c.positions[i + 1]!, c.positions[i + 2]!);
        }
      }
    }
    this.tri = new Float32Array(v);
    this.x0 = b.minX;
    this.z0 = b.minZ;
    this.nx = Math.ceil((b.maxX - b.minX) / BIN) + 1;
    this.nz = Math.ceil((b.maxZ - b.minZ) / BIN) + 1;
    const n = v.length / 9;
    this.seen = new Uint32Array(n);
    const counts = new Uint32Array(this.nx * this.nz + 1);
    const visit = (emit: (bin: number, t: number) => void): void => {
      for (let t = 0; t < n; t++) {
        const o = t * 9;
        const T = this.tri;
        const i0 = Math.max(0, Math.floor((Math.min(T[o]!, T[o + 3]!, T[o + 6]!) - this.x0) / BIN));
        const i1 = Math.min(this.nx - 1, Math.floor((Math.max(T[o]!, T[o + 3]!, T[o + 6]!) - this.x0) / BIN));
        const j0 = Math.max(0, Math.floor((Math.min(T[o + 2]!, T[o + 5]!, T[o + 8]!) - this.z0) / BIN));
        const j1 = Math.min(this.nz - 1, Math.floor((Math.max(T[o + 2]!, T[o + 5]!, T[o + 8]!) - this.z0) / BIN));
        for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) emit(j * this.nx + i, t);
      }
    };
    visit((bin) => counts[bin + 1]!++);
    for (let i = 1; i < counts.length; i++) counts[i]! += counts[i - 1]!;
    this.start = counts;
    this.list = new Uint32Array(counts[counts.length - 1]!);
    const fill = counts.slice();
    visit((bin, t) => (this.list[fill[bin]!++] = t));
  }

  /** Every road triangle whose bin a convex ring touches, once each. */
  visit(ring: number[], call: (T: Float32Array, o: number) => void): void {
    const stamp = ++this.stamp;
    const n = ring.length / 2;
    let x0 = Infinity;
    let x1 = -Infinity;
    let z0 = Infinity;
    let z1 = -Infinity;
    for (let i = 0; i < n; i++) {
      x0 = Math.min(x0, ring[2 * i]!);
      x1 = Math.max(x1, ring[2 * i]!);
      z0 = Math.min(z0, ring[2 * i + 1]!);
      z1 = Math.max(z1, ring[2 * i + 1]!);
    }
    const j0 = Math.max(0, Math.floor((z0 - this.z0) / BIN));
    const j1 = Math.min(this.nz - 1, Math.floor((z1 - this.z0) / BIN));
    for (let j = j0; j <= j1; j++) {
      // the stretch of x that the ring covers inside this row of bins
      const lo = this.z0 + j * BIN;
      const hi = lo + BIN;
      let a = Infinity;
      let b = -Infinity;
      for (let i = 0; i < n; i++) {
        const k = (i + 1) % n;
        const px = ring[2 * i]!;
        const pz = ring[2 * i + 1]!;
        const qx = ring[2 * k]!;
        const qz = ring[2 * k + 1]!;
        if (Math.max(pz, qz) < lo || Math.min(pz, qz) > hi) continue;
        const f = (z: number): number => (qz === pz ? px : px + ((qx - px) * (Math.min(Math.max(z, Math.min(pz, qz)), Math.max(pz, qz)) - pz)) / (qz - pz));
        for (const x of qz === pz ? [px, qx] : [f(lo), f(hi)]) {
          if (x < a) a = x;
          if (x > b) b = x;
        }
      }
      if (a > b) continue;
      const i0 = Math.max(0, Math.floor((a - this.x0) / BIN));
      const i1 = Math.min(this.nx - 1, Math.floor((b - this.x0) / BIN));
      for (let i = i0; i <= i1; i++) {
        const bin = j * this.nx + i;
        for (let k = this.start[bin]!; k < this.start[bin + 1]!; k++) {
          const t = this.list[k]!;
          if (this.seen[t] === stamp) continue;
          this.seen[t] = stamp;
          call(this.tri, t * 9);
        }
      }
    }
  }
}
const BIN = 5;

export async function drape(shapes: PaintShape[], ground: DrapeGround, work: () => void | Promise<void> = () => {}): Promise<DrapeResult> {
  const builders = new Map<string, Builder>();
  const box = { minX: Infinity, minZ: Infinity, maxX: -Infinity, maxZ: -Infinity };
  for (const s of shapes) {
    for (const [x, z] of s.ring) {
      if (x < box.minX) box.minX = x;
      if (x > box.maxX) box.maxX = x;
      if (z < box.minZ) box.minZ = z;
      if (z > box.maxZ) box.maxZ = z;
    }
  }
  if (!shapes.length) return { chunks: [], triangles: 0, byInk: [] };
  const index = new RoadIndex(ground, box);
  await work();
  const byInk = Object.values(INK).map(() => 0);
  let count = 0;
  for (let s = 0; s < shapes.length; s++) {
    if ((s & 255) === 255) await work();
    const shape = shapes[s]!;
    const flat = shape.ring.flat();
    const { soft, ramp } = shape;
    index.visit(flat, (T, o) => {
      const t = { ax: T[o]!, ay: T[o + 1]!, az: T[o + 2]!, bx: T[o + 3]!, by: T[o + 4]!, bz: T[o + 5]!, cx: T[o + 6]!, cy: T[o + 7]!, cz: T[o + 8]! };
      const cross = (t.bx - t.ax) * (t.cz - t.az) - (t.bz - t.az) * (t.cx - t.ax);
      if (Math.abs(cross) < 1e-9) return;
      const flip = cross > 0 ? 1 : -1;
      let p = clip(flat, t.ax, t.az, t.bx, t.bz, flip);
      if (p.length < 6) return;
      p = clip(p, t.bx, t.bz, t.cx, t.cz, flip);
      if (p.length < 6) return;
      p = clip(p, t.cx, t.cz, t.ax, t.az, flip);
      const n = p.length / 2;
      if (n < 3) return;
      let area = 0;
      for (let i = 0; i < n; i++) {
        const k = (i + 1) % n;
        area += p[2 * i]! * p[2 * k + 1]! - p[2 * k]! * p[2 * i + 1]!;
      }
      if (Math.abs(area) < 2 * MIN_AREA) return;
      // plane through the triangle: y = ay + gx (x - ax) + gz (z - az)
      const uy = t.by - t.ay;
      const vy = t.cy - t.ay;
      const gx = (uy * (t.cz - t.az) - vy * (t.bz - t.az)) / cross;
      const gz = (vy * (t.bx - t.ax) - uy * (t.cx - t.ax)) / cross;
      const inv = 127 / Math.hypot(gx, 1, gz);
      const key = `${Math.floor((t.ax + t.bx + t.cx) / 3 / CHUNK)},${Math.floor((t.az + t.bz + t.cz) / 3 / CHUNK)}`;
      let b = builders.get(key);
      if (!b) builders.set(key, (b = new Builder()));
      const first = b.pos.length / 3;
      for (let i = 0; i < n; i++) {
        const x = p[2 * i]!;
        const z = p[2 * i + 1]!;
        b.pos.push(x, t.ay + gx * (x - t.ax) + gz * (z - t.az), z);
        b.nrm.push(Math.round(-gx * inv), Math.round(inv), Math.round(-gz * inv), 0);
        const u = soft ? ((x - soft[0]) * soft[2] + (z - soft[1]) * soft[3]) / soft[4] : 0;
        const k = ramp ? ((x - ramp[0]) * ramp[2] + (z - ramp[1]) * ramp[3]) / ramp[4] : 1;
        b.ink.push(shape.ink, Math.max(0, Math.min(255, Math.round(128 + u * 127))), Math.max(0, Math.min(255, Math.round(k * 255))), 0);
      }
      const list = b.idx[shape.ink]!;
      // in x and z a positive area runs clockwise seen from above: turn it so the face looks up
      for (let i = 1; i + 1 < n; i++) {
        if (area < 0) list.push(first, first + i, first + i + 1);
        else list.push(first, first + i + 1, first + i);
      }
      byInk[shape.ink]! += n - 2;
      count += n - 2;
    });
  }
  const chunks = [...builders].sort((a, b) => (a[0] < b[0] ? -1 : 1)).map(([key, b]) => ({
    key,
    positions: new Float32Array(b.pos),
    normals: new Int8Array(b.nrm),
    ink: new Uint8Array(b.ink),
    indices: new Uint32Array(b.idx.flat()),
    starts: b.idx.reduce((n, l) => [...n, n[n.length - 1]! + l.length], [0]),
  }));
  return { chunks, triangles: count, byInk };
}
