/**
 * Only the levels that can be seen from here are drawn. Every triangle of the garage belongs to a level (the one you stand on
 * to see it) or to none, like the fronts and whatever goes through several levels, and those are always drawn.
 *
 * The index list holds everything twice: first the whole model, for shadows, then what is in view right now. So a mesh stays
 * one draw call, and changing levels rewrites only the second half.
 */
import { BufferAttribute, type BufferGeometry, type InterleavedBufferAttribute, Matrix4, type Mesh, Vector3 } from 'three';
import { deckHeights, type GarageData, levelAt, toGrid } from './files';

export const ALWAYS = -1;
export const NEVER = -2;

type AnyAttribute = BufferAttribute | InterleavedBufferAttribute;

export class Layers {
  private readonly lists: Uint32Array[];
  private readonly always: Uint32Array;
  private readonly whole: number;
  private readonly index: BufferAttribute;
  private seen = -1;
  private count = 0;
  readonly triangles: number;

  /** `levels[i]`: where triangle i belongs. The list is put in that order. */
  constructor(private readonly geometry: BufferGeometry, levels: Int8Array, n: number) {
    const old = geometry.index!;
    const pick = (k: number) => {
      const out: number[] = [];
      for (let t = 0; t < levels.length; t++) if (levels[t] === k) out.push(old.getX(3 * t), old.getX(3 * t + 1), old.getX(3 * t + 2));
      return Uint32Array.from(out);
    };
    this.always = pick(ALWAYS);
    this.lists = Array.from({ length: n }, (_, k) => pick(k));
    this.whole = this.lists.reduce((a, l) => a + l.length, this.always.length);
    this.triangles = this.whole / 3;
    const big = geometry.getAttribute('position').count > 65535;
    this.index = new BufferAttribute(big ? new Uint32Array(this.whole * 2) : new Uint16Array(this.whole * 2), 1);
    this.fill(0, -1);
    // The renderer frees what hangs on the geometry when that goes. The old list hangs on as an attribute no shader asks for.
    if (!geometry.getAttribute('garageOldIndex')) geometry.setAttribute('garageOldIndex', old);
    geometry.setIndex(this.index);
    this.show((1 << n) - 1);
  }

  private fill(at: number, seen: number): number {
    const a = this.index.array as Uint16Array;
    a.set(this.always, at);
    let to = at + this.always.length;
    this.lists.forEach((l, k) => {
      if (!((seen >> k) & 1)) return;
      a.set(l, to);
      to += l.length;
    });
    return to - at;
  }

  /** One bit per level. */
  show(seen: number): void {
    if (seen === this.seen) return;
    this.seen = seen;
    this.count = this.fill(this.whole, seen);
    this.index.clearUpdateRanges();
    this.index.addUpdateRange(this.whole, Math.max(1, this.count));
    this.index.needsUpdate = true;
  }

  /** The part in view, for the picture. */
  readonly near = (): void => this.geometry.setDrawRange(this.whole, this.count);
  /** All of it, for shadows. */
  readonly all = (): void => this.geometry.setDrawRange(0, this.whole);
}

/** Position and normal of a vertex in the garage's grid. */
function reader(d: GarageData, mesh: Mesh): (i: number, p: Vector3, n: Vector3) => void {
  const m: Matrix4 = mesh.matrixWorld;
  const at = mesh.geometry.getAttribute('position') as AnyAttribute;
  const face = mesh.geometry.getAttribute('normal') as AnyAttribute;
  const [s, c] = [Math.sin(d.turn), Math.cos(d.turn)];
  return (i, p, n) => {
    p.fromBufferAttribute(at, i).applyMatrix4(m);
    p.set(...toGrid(d, p.x, p.y, p.z));
    n.fromBufferAttribute(face, i).transformDirection(m);
    n.set(n.x * s - n.z * c, -n.x * c - n.z * s, n.y);
  };
}

/** Which level each triangle of the building belongs to. `lamps`: the plain lamp boxes under the decks, which ours replace. */
export function levelsOf(d: GarageData, mesh: Mesh, lamps: boolean): Int8Array {
  const { index } = mesh.geometry;
  const read = reader(d, mesh);
  const out = new Int8Array(index!.count / 3);
  const [p, n, a, b] = [new Vector3(), new Vector3(), new Vector3(), new Vector3()];
  const [u0, u1, v0, v1] = d.bounds;
  const top = d.levels.length - 1;
  for (let t = 0; t < out.length; t++) {
    a.set(0, 0, 0);
    b.set(0, 0, 0);
    let [low, high] = [1e9, -1e9];
    for (let j = 0; j < 3; j++) {
      read(index!.getX(3 * t + j), p, n);
      a.add(p);
      b.add(n);
      low = Math.min(low, p.z);
      high = Math.max(high, p.z);
    }
    a.divideScalar(3).addScaledVector(b.normalize(), 0.25);
    const inside = a.x > u0 && a.x < u1 && a.y > v0 && a.y < v1;
    let k = inside ? levelAt(d, a.x, a.y, a.z) : ALWAYS;
    // Upright and taller than a storey: seen from more than one level.
    if (k >= 0 && Math.abs(b.z) < 0.5 && high - low > 3.4) k = ALWAYS;
    if (lamps && k >= 0 && k < top && inside) k = NEVER;
    out[t] = k;
  }
  return out;
}

/** How far the concrete under the decks is pulled toward grey. The model's cream belongs to the fronts in the sun. */
const GREY = 0.6;

/**
 * The model carries a guess of the shade under its decks in its colours (garage.py, `shade`). With real light that would count
 * twice, so it is taken out again. Returns the new colours; the caller swaps them in together with the light.
 */
export function withoutShade(d: GarageData, mesh: Mesh, far: boolean, concrete: boolean): Float32Array | null {
  const color = mesh.geometry.getAttribute('color') as AnyAttribute | undefined;
  if (!color) return null;
  const read = reader(d, mesh);
  const [flat, side] = far ? d.light.shade.far : d.light.shade.near;
  const [u0, u1, v0, v1] = d.bounds;
  const [p, n] = [new Vector3(), new Vector3()];
  const out = new Float32Array(color.count * 3);
  for (let i = 0; i < color.count; i++) {
    let [r, g, b] = [color.getX(i), color.getY(i), color.getZ(i)];
    read(i, p, n);
    const [u, v, z] = [p.x + n.x * 0.3, p.y + n.y * 0.3, p.z + n.z * 0.3];
    let depth = Math.min(u - u0, u1 - u, v - v0, v1 - v);
    const decks = deckHeights(d, Math.max(u0, Math.min(u1, p.x)), Math.max(v0, Math.min(v1, p.y)));
    const under = z < (decks[decks.length - 1] ?? -9) - 0.05;
    const level = Math.abs(n.z) > 0.5;
    if (under && (level || depth > 0)) {
      depth = level ? Math.max(depth, 0) + flat : depth + side;
      const k = 1 / ((0.24 + 0.58 * Math.exp(-depth / 3)) * (n.z < -0.5 ? 0.6 : 1));
      [r, g, b] = [r * k, g * k, b * k];
      if (concrete) {
        const l = 0.2126 * r + 0.7152 * g + 0.0722 * b;
        [r, g, b] = [r + (l - r) * GREY, g + (l - g) * GREY, b + (l - b) * GREY];
      }
    }
    out.set([Math.min(1, r), Math.min(1, g), Math.min(1, b)], i * 3);
  }
  return out;
}

/** Writes colours into the mesh and returns what was there. */
export function swapColors(mesh: Mesh, next: Float32Array): Float32Array {
  const color = mesh.geometry.getAttribute('color') as AnyAttribute;
  const was = new Float32Array(color.count * 3);
  for (let i = 0; i < color.count; i++) {
    was.set([color.getX(i), color.getY(i), color.getZ(i)], i * 3);
    color.setXYZ(i, next[i * 3]!, next[i * 3 + 1]!, next[i * 3 + 2]!);
  }
  if ((color as InterleavedBufferAttribute).isInterleavedBufferAttribute) (color as InterleavedBufferAttribute).data.needsUpdate = true;
  else (color as BufferAttribute).needsUpdate = true;
  return was;
}
