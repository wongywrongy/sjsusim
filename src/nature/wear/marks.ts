/**
 * Marks and litter across campus (labs/nature/tools/campus_wear.py): the lists of the nine tiles round the eye as one mesh, one draw,
 * with the corner's material. Which ones they are changes as the player walks; one tile's worth is laid on the ground per frame.
 */
import { BufferAttribute, BufferGeometry, Mesh, type MeshStandardMaterial } from 'three';
import { decalGeometry, type DecalList } from './decals';
import { REGION } from './tiles';

/** campus.json (labs/nature/tools/campus-pack.mjs). */
export interface CampusIndex {
  tiles: string[];
  /** How many marks lie on each tile, in the order of marks.bin. */
  marks: number[];
  kinds: string[];
}

/** The lists of all tiles, from marks.bin inflated: nine bytes a mark, column by column. `turn`: the street grid's bearing in radians. */
export function readMarks(bytes: Uint8Array, index: CampusIndex, turn: number): Map<string, DecalList> {
  const n = index.marks.reduce((a, b) => a + b, 0);
  if (bytes.length !== n * 9) throw new Error(`${bytes.length} bytes for ${n} marks`);
  const col = (k: number, i: number): number => bytes[k * n + i]!;
  const [c, s] = [Math.cos(turn), Math.sin(turn)];
  const out = new Map<string, DecalList>();
  let at = 0;
  index.tiles.forEach((name, t) => {
    const list: DecalList = { kinds: index.kinds, kind: [], x: [], z: [], turn: [], size: [], tone: [], alpha: [] };
    const [i, j] = name.split('_').map(Number) as [number, number];
    for (const end = at + index.marks[t]!; at < end; at++) {
      const a = (REGION.a0 + i * REGION.tile) * 100 + col(1, at) + 256 * col(2, at);
      const b = (REGION.b0 + j * REGION.tile) * 100 + col(3, at) + 256 * col(4, at);
      list.kind.push(col(0, at));
      list.x.push(a * c + b * s);
      list.z.push(-a * s + b * c);
      list.turn.push(col(5, at) * 1.5 + (turn * 180) / Math.PI);
      list.size.push(col(6, at));
      list.tone.push(col(7, at));
      list.alpha.push(col(8, at));
    }
    out.set(name, list);
  });
  return out;
}

export interface CampusMarks {
  mesh: Mesh<BufferGeometry, MeshStandardMaterial>;
  /** The eye's place on the street grid. */
  update(a: number, b: number): void;
  dispose(): void;
}

const ATTRIBUTES = [['position', 3], ['normal', 3], ['uv', 2], ['color', 4]] as const;

export function createCampusMarks(lists: Map<string, DecalList>, heightAt: (x: number, z: number) => number, material: MeshStandardMaterial): CampusMarks {
  const mesh = new Mesh(new BufferGeometry(), material);
  mesh.name = 'nature:wear-marks';
  mesh.receiveShadow = true;
  mesh.renderOrder = 1;
  mesh.matrixAutoUpdate = false;
  mesh.frustumCulled = false; // it lies all round the eye
  mesh.visible = false;
  const parts = new Map<string, BufferGeometry>();
  let shown = '';

  const join = (all: BufferGeometry[]): BufferGeometry => {
    const g = new BufferGeometry();
    for (const [name, size] of ATTRIBUTES) {
      const data = new Float32Array(all.reduce((n, p) => n + p.getAttribute(name).count * size, 0));
      let at = 0;
      for (const p of all) {
        data.set(p.getAttribute(name).array as Float32Array, at);
        at += p.getAttribute(name).count * size;
      }
      g.setAttribute(name, new BufferAttribute(data, size));
    }
    const index = new Uint32Array(all.reduce((n, p) => n + p.index!.count, 0));
    let [at, base] = [0, 0];
    for (const p of all) {
      const from = p.index!.array;
      for (let i = 0; i < from.length; i++) index[at++] = from[i]! + base;
      base += p.getAttribute('position').count;
    }
    g.setIndex(new BufferAttribute(index, 1));
    return g;
  };

  return {
    mesh,
    update(a, b) {
      const [i, j] = [Math.floor((a - REGION.a0) / REGION.tile), Math.floor((b - REGION.b0) / REGION.tile)];
      const want: string[] = [];
      for (const [di, dj] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1]] as const) if (lists.get(`${i + di}_${j + dj}`)?.kind.length) want.push(`${i + di}_${j + dj}`);
      const key = want.join(' ');
      if (key === shown) return;
      const next = want.find((n) => !parts.has(n));
      if (next) {
        parts.set(next, decalGeometry(lists.get(next)!, heightAt));
        return;
      }
      shown = key;
      for (const n of [...parts.keys()]) if (!want.includes(n)) parts.delete(n);
      mesh.geometry.dispose();
      mesh.visible = want.length > 0;
      if (want.length) mesh.geometry = join(want.map((n) => parts.get(n)!));
    },
    dispose() {
      mesh.removeFromParent();
      mesh.geometry.dispose();
    },
  };
}
