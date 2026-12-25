/**
 * Lab only: takes the ground's triangles out of the buildings that have an inside. In the game this is the ground
 * track's job (it cuts the hole into its own mesh from interiors/index.json); see "Changes elsewhere" in the README.
 */
import type { BufferAttribute, Mesh, Object3D, Scene } from 'three';
import { PLACEHOLDER } from '../../src/app/context';
import { inRing } from '../../src/interiors/floors';
import type { InteriorIndexEntry } from '../../src/interiors/types';

export function cutGround(scene: Scene, buildings: InteriorIndexEntry[]): number {
  const roots: Object3D[] = [];
  scene.traverse((o) => {
    if (o.name === PLACEHOLDER.terrain || /^(ground|nature)/i.test(o.name)) roots.push(o);
  });
  let cut = 0;
  const done = new Set<Mesh>();
  for (const root of roots)
    root.traverse((o) => {
      const mesh = o as Mesh;
      const index = mesh.isMesh ? mesh.geometry.index : null;
      if (!index || done.has(mesh) || (mesh as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return;
      done.add(mesh);
      const pos = mesh.geometry.getAttribute('position');
      const keep: number[] = [];
      mesh.updateMatrixWorld(true);
      const m = mesh.matrixWorld.elements;
      const wx = (i: number) => pos.getX(i) * m[0]! + pos.getZ(i) * m[8]! + m[12]!;
      const wz = (i: number) => pos.getX(i) * m[2]! + pos.getZ(i) * m[10]! + m[14]!;
      let hit = false;
      for (let t = 0; t < index.count; t += 3) {
        const [a, b, c] = [index.getX(t), index.getX(t + 1), index.getX(t + 2)] as const;
        const x = (wx(a) + wx(b) + wx(c)) / 3;
        const z = (wz(a) + wz(b) + wz(c)) / 3;
        if (buildings.some((e) => Math.abs(e.outline[0]![0] - x) < 250 && Math.abs(e.outline[0]![1] - z) < 250 && inRing(e.outline, x, z))) {
          cut++;
          hit = true;
          continue;
        }
        keep.push(a, b, c);
      }
      if (hit) {
        const array = index.array.constructor as new (n: number[]) => BufferAttribute['array'];
        (index as BufferAttribute).array = new array(keep);
        (index as { count: number }).count = keep.length;
        index.needsUpdate = true;
        mesh.geometry.setDrawRange(0, keep.length);
      }
    });
  return cut;
}
