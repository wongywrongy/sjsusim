/**
 * The bark under the plants: a sheet just above the ground, in chunks. The file says how much bark there is at every
 * half-meter corner; the material breaks its edge up. Each corner also knows how much low cover grows there (painted
 * green where the cover itself is too far away to be drawn) and how dark it is under the shrubs.
 */
import { BufferAttribute, BufferGeometry, DynamicDrawUsage, type Material, Mesh } from 'three';
import { CLIMBER, KINDS, type PlantFile, type PlantTable } from './data';

/** Cells along one side of a chunk. */
const SIDE = 32;
const LIFT = 0.014;
/** A cell that spans a curb or a step is left out. */
const STEP = 0.16;

interface Chunk {
  x: number;
  z: number;
  /** Per corner: share, green, shade. (SIDE + 1)^2 of each. */
  share: Uint8Array;
  green: Uint8Array;
  shade: Uint8Array;
  built: { position: Float32Array; look: Uint8Array; index: Uint16Array; y0: number; y1: number } | null;
}

/** Rows like "a12b3": letters a..j = 0..9, followed by how many. */
export function decodeRow(row: string, out: Uint8Array): void {
  let at = 0;
  for (const m of row.matchAll(/([a-j])(\d*)/g)) {
    const v = m[1]!.charCodeAt(0) - 97;
    const n = m[2] ? Number(m[2]) : 1;
    if (v) out.fill(v, at, at + n);
    at += n;
  }
}

export class BarkSheet {
  readonly mesh: Mesh<BufferGeometry>;
  triangles = 0;
  private readonly chunks: Chunk[] = [];
  private readonly size: number;
  private around: { chunk: Chunk; base: number }[] = [];
  private at: [number, number] = [Number.NaN, 0];
  private seen = '';

  constructor(file: PlantFile['mulch'], plants: PlantTable, material: Material, private readonly reach: number, private readonly heightAt: (x: number, z: number) => number) {
    const { cell, minX, minZ, rows } = file;
    this.size = cell * SIDE;
    const wide = 4096;
    const grid = rows.map((r) => {
      const row = new Uint8Array(wide);
      decodeRow(r, row);
      return row;
    });
    const n = SIDE + 1;
    const byPlace = new Map<string, Chunk>();
    for (let j = 0; j * SIDE < rows.length; j++) {
      for (let i = 0; i * SIDE < wide; i++) {
        const share = new Uint8Array(n * n);
        let any = 0;
        for (let b = 0; b < n; b++) {
          const row = grid[j * SIDE + b];
          if (row) for (let a = 0; a < n; a++) any |= share[b * n + a] = row[i * SIDE + a] ?? 0;
        }
        if (!any) continue;
        const c: Chunk = { x: minX + i * this.size, z: minZ + j * this.size, share, green: new Uint8Array(n * n), shade: new Uint8Array(n * n), built: null };
        this.chunks.push(c);
        byPlace.set(`${i},${j}`, c);
      }
    }
    // What grows over each corner
    const low = KINDS.map((k) => k === 'cover' || k === 'ivy');
    for (let p = 0; p < plants.count; p++) {
      const kind = plants.kind[p]!;
      if (kind === CLIMBER) continue;
      const x = (plants.x[p]! - minX) / cell;
      const z = (plants.z[p]! - minZ) / cell;
      const r = (low[kind] ? 0.75 : 0.65) * Math.min(2, plants.w[p]!) / cell;
      for (let b = Math.ceil(z - r); b <= z + r; b++) {
        for (let a = Math.ceil(x - r); a <= x + r; a++) {
          const v = 255 * Math.min(1, 1.5 * (1 - Math.hypot(a - x, b - z) / r));
          if (v <= 0) continue;
          // corners on a border belong to two or four chunks
          for (const j of b % SIDE === 0 ? [b / SIDE, b / SIDE - 1] : [Math.floor(b / SIDE)]) {
            for (const i of a % SIDE === 0 ? [a / SIDE, a / SIDE - 1] : [Math.floor(a / SIDE)]) {
              const c = byPlace.get(`${i},${j}`);
              if (!c) continue;
              const k = (b - j * SIDE) * n + (a - i * SIDE);
              const to = low[kind] ? c.green : c.shade;
              to[k] = Math.max(to[k]!, v);
              if (low[kind]) c.shade[k] = Math.max(c.shade[k]!, v * 0.5);
            }
          }
        }
      }
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array(3), 3));
    g.setAttribute('aBark', new BufferAttribute(new Uint8Array(4), 4, true));
    g.setIndex(new BufferAttribute(new Uint32Array(3), 1));
    this.mesh = new Mesh(g, material);
    this.mesh.name = 'plants:bark';
    this.mesh.frustumCulled = false;
    this.mesh.matrixAutoUpdate = false;
    this.mesh.receiveShadow = true;
    this.mesh.visible = false;
  }

  /** Forget the heights: the ground has changed. */
  reset(): void {
    for (const c of this.chunks) c.built = null;
    this.at[0] = Number.NaN;
  }

  private build(c: Chunk): NonNullable<Chunk['built']> {
    const n = SIDE + 1;
    const step = this.size / SIDE;
    const of = new Int32Array(n * n).fill(-1);
    const position: number[] = [];
    const look: number[] = [];
    const index: number[] = [];
    let y0 = Infinity;
    let y1 = -Infinity;
    const corner = (a: number, b: number): number => {
      const k = b * n + a;
      if (of[k]! < 0) {
        of[k] = position.length / 3;
        const x = c.x + a * step;
        const z = c.z + b * step;
        const y = this.heightAt(x, z) + LIFT;
        y0 = Math.min(y0, y);
        y1 = Math.max(y1, y);
        position.push(x, y, z);
        look.push(Math.round((c.share[k]! / 9) * 255), c.green[k]!, c.shade[k]!, 0);
      }
      return of[k]!;
    };
    for (let b = 0; b < SIDE; b++) {
      for (let a = 0; a < SIDE; a++) {
        const k = b * n + a;
        // under a third everywhere nothing would show
        if (Math.max(c.share[k]!, c.share[k + 1]!, c.share[k + n]!, c.share[k + n + 1]!) < 3) continue;
        const q = [corner(a, b), corner(a + 1, b), corner(a, b + 1), corner(a + 1, b + 1)] as const;
        const y = q.map((v) => position[v * 3 + 1]!);
        if (Math.max(...y) - Math.min(...y) > STEP) continue;
        index.push(q[0], q[2], q[1], q[1], q[2], q[3]);
      }
    }
    return (c.built = { position: Float32Array.from(position), look: Uint8Array.from(look), index: Uint16Array.from(index), y0, y1 });
  }

  private distance(c: Chunk, x: number, z: number): number {
    const h = this.size / 2;
    return Math.hypot(Math.max(0, Math.abs(c.x + h - x) - h), Math.max(0, Math.abs(c.z + h - z) - h));
  }

  /** Build what is missing around a place, for at most `ms` milliseconds. True when nothing is missing. */
  prepare(x: number, z: number, ms: number): boolean {
    const until = performance.now() + ms;
    for (const c of this.chunks) {
      if (c.built || this.distance(c, x, z) > this.reach + 14) continue;
      if (performance.now() > until) return false;
      this.build(c);
    }
    return true;
  }

  /** The chunks in reach go into one buffer, now and then; the ones in view into the index, whenever that changes. */
  update(eye: readonly [number, number, number], planes: ArrayLike<number>): void {
    const g = this.mesh.geometry;
    if (!(Math.hypot(eye[0] - this.at[0], eye[2] - this.at[1]) < 8)) {
      if (!this.prepare(eye[0], eye[2], 3)) {
        if (this.around.length === 0) return;
      } else {
        this.at = [eye[0], eye[2]];
        const list = this.chunks.filter((c) => c.built && c.built.index.length > 0 && this.distance(c, eye[0], eye[2]) < this.reach + 8);
        const total = list.reduce((s, c) => s + c.built!.position.length / 3, 0);
        const room = g.getAttribute('position').count;
        if (total > room) {
          // attributes cannot grow: start again with some to spare
          g.dispose();
          const more = Math.ceil(total * 1.3);
          g.setAttribute('position', new BufferAttribute(new Float32Array(more * 3), 3).setUsage(DynamicDrawUsage));
          g.setAttribute('aBark', new BufferAttribute(new Uint8Array(more * 4), 4, true).setUsage(DynamicDrawUsage));
        }
        const position = g.getAttribute('position') as BufferAttribute;
        const look = g.getAttribute('aBark') as BufferAttribute;
        let base = 0;
        this.around = list.map((chunk) => {
          const b = chunk.built!;
          position.array.set(b.position, base * 3);
          look.array.set(b.look, base * 4);
          const one = { chunk, base };
          base += b.position.length / 3;
          return one;
        });
        for (const [a, size] of [[position, 3], [look, 4]] as const) {
          a.clearUpdateRanges();
          a.addUpdateRange(0, base * size);
          a.needsUpdate = base > 0;
        }
        this.seen = '';
      }
    }
    const h = this.size / 2;
    const show = this.around.filter(({ chunk: c }) => {
      const b = c.built;
      if (!b || this.distance(c, eye[0], eye[2]) > this.reach) return false;
      for (let p = 0; p < 24; p += 4) {
        const nx = planes[p]!, ny = planes[p + 1]!, nz = planes[p + 2]!;
        if (nx * (c.x + h) + ny * ((b.y0 + b.y1) / 2) + nz * (c.z + h) + planes[p + 3]! + (Math.abs(nx) + Math.abs(nz)) * h + (Math.abs(ny) * (b.y1 - b.y0)) / 2 < 0) return false;
      }
      return true;
    });
    const key = show.map((s) => s.base).join();
    if (key === this.seen) return;
    this.seen = key;
    const total = show.reduce((s, { chunk }) => s + chunk.built!.index.length, 0);
    let index = g.index!;
    if (total > index.count) {
      g.dispose();
      g.setIndex((index = new BufferAttribute(new Uint32Array(Math.ceil(total * 1.4)), 1).setUsage(DynamicDrawUsage)));
    }
    let to = 0;
    for (const { chunk, base } of show) for (const v of chunk.built!.index) index.array[to++] = v + base;
    index.clearUpdateRanges();
    index.addUpdateRange(0, to);
    index.needsUpdate = to > 0;
    g.setDrawRange(0, to);
    this.triangles = to / 3;
    this.mesh.visible = to > 0;
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
  }
}
