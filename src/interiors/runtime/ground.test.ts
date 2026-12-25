import { BufferAttribute, BufferGeometry, Mesh, MeshBasicMaterial, PlaneGeometry } from 'three';
import { expect, it } from 'vitest';
import type { XZ } from '../../../shared/types';
import { cutBoxes, cutGround } from './ground';

/** Area seen from above of what is drawn, edge pieces included. */
function area(mesh: Mesh): number {
  let sum = 0;
  for (const m of [mesh, ...(mesh.children as Mesh[])]) {
    const p = m.geometry.getAttribute('position');
    const index = m.geometry.index;
    const n = Math.min(index ? index.count : p.count, m.geometry.drawRange.count);
    for (let k = 0; k < n; k += 3) {
      const [a, b, c] = [0, 1, 2].map((q) => (index ? index.getX(k + q) : k + q)) as [number, number, number];
      // facing up counts as positive, so a turned piece shows
      sum += ((p.getZ(b) - p.getZ(a)) * (p.getX(c) - p.getX(a)) - (p.getX(b) - p.getX(a)) * (p.getZ(c) - p.getZ(a))) / 2;
    }
  }
  return sum;
}

function ground(cells: number): Mesh {
  const g = new PlaneGeometry(20, 20, cells, cells).rotateX(-Math.PI / 2);
  g.setAttribute('aSurf', new BufferAttribute(new Uint8Array(g.getAttribute('position').count * 4).fill(7), 4));
  return new Mesh(g, new MeshBasicMaterial());
}

const L: XZ[] = [[-3, -3], [4, -3], [4, 0], [0, 0], [0, 5], [-3, 5]]; // 7 x 3 and 3 x 5
const SQUARE: XZ[] = [[2, -6], [7, -6], [7, -1], [2, -1]]; // 25, of which 2 x 2 lie in L

it('cuts an outline out of large and small triangles', () => {
  for (const cells of [1, 3, 20]) {
    const mesh = ground(cells);
    const back = cutGround(mesh, L)!;
    expect(area(mesh)).toBeCloseTo(400 - 36, 3);
    const surf = (mesh.children[0] as Mesh | undefined)?.geometry.getAttribute('aSurf');
    if (surf) expect(new Set(surf.array)).toEqual(new Set([7]));
    back();
    expect(area(mesh)).toBeCloseTo(400, 6);
    expect(mesh.children).toHaveLength(0);
  }
});

it('two buildings can cut the same triangles, in any order', () => {
  const mesh = ground(3);
  const was = [...mesh.geometry.index!.array];
  const a = cutGround(mesh, L)!;
  const b = cutGround(mesh, SQUARE)!;
  expect(area(mesh)).toBeCloseTo(400 - 36 - 25 + 4, 3);
  a();
  expect(area(mesh)).toBeCloseTo(400 - 25, 3);
  b();
  expect([...mesh.geometry.index!.array]).toEqual(was);
  expect(mesh.geometry.drawRange.count).toBe(Infinity);
});

it('leaves ground elsewhere and other draw ranges alone', () => {
  expect(cutGround(ground(3), [[50, 50], [60, 50], [60, 60]])).toBeNull();
  const g = new BufferGeometry().copy(ground(3).geometry);
  g.setDrawRange(0, 6);
  expect(cutGround(new Mesh(g), L)).toBeNull();
});

it('takes whole triangles out of an outside model', () => {
  const mesh = ground(20);
  const back = cutBoxes(mesh, [[0.9, 0.9, -1, 3.1, 3.1, 1]], (x, z) => [x, -z])!;
  expect(area(mesh)).toBeCloseTo(400 - 4, 6);
  back();
  expect(area(mesh)).toBeCloseTo(400, 6);
});

it('cuts a doorway through a wall that is two large triangles', () => {
  const wall = new Mesh(new PlaneGeometry(20, 10), new MeshBasicMaterial()); // upright, at z = 0
  wall.position.set(0, 5, 0);
  const front = (m: Mesh) => {
    let sum = 0;
    for (const o of [m, ...(m.children as Mesh[])]) {
      const p = o.geometry.getAttribute('position');
      const index = o.geometry.index;
      const n = Math.min(index ? index.count : p.count, o.geometry.drawRange.count);
      for (let k = 0; k < n; k += 3) {
        const [a, b, c] = [0, 1, 2].map((q) => (index ? index.getX(k + q) : k + q)) as [number, number, number];
        sum += ((p.getX(b) - p.getX(a)) * (p.getY(c) - p.getY(a)) - (p.getY(b) - p.getY(a)) * (p.getX(c) - p.getX(a))) / 2;
      }
    }
    return sum;
  };
  const back = cutBoxes(wall, [], (x, z) => [x, -z], [[-1, -0.5, 0, 1, 0.5, 2.1]])!;
  expect(front(wall)).toBeCloseTo(200 - 4.2, 3);
  back();
  expect(front(wall)).toBeCloseTo(200, 6);
  expect(cutBoxes(wall, [], (x, z) => [x, -z], [[-1, 2, 0, 1, 3, 2.1]])).toBeNull();
});
