/**
 * A lawn far away from the campus with every built tree on a plot of its own, a person-high marker beside each, and
 * streets of trees at real spacing. Made up: real trees stand only where trees.json says.
 */
import { CanvasTexture, CapsuleGeometry, Group, Mesh, MeshStandardMaterial, PlaneGeometry, RepeatWrapping, SphereGeometry, SRGBColorSpace } from 'three';
import type { GameSystem, TreeRecord } from '../../shared/types';
import type { AppContext } from '../../src/app/context';
import type { TreeVariant } from '../../src/nature/trees';
import { fitTo, type PlacedTree, placeTrees } from '../../src/nature/trees/placement';
import { seedAt, unit } from '../../src/nature/util/hash';

export const PLOT = { x: 2000, z: 2000, step: 60 };
export const ROWS = { x: 2000, z: 2500, step: 400, spacing: 8, length: 24, width: 15 };
/** Streets to look down: species as in trees.json, height, crown radius. */
export const STREETS: { species: string; height: number; radius: number }[] = [
  { species: 'plane', height: 13, radius: 4.2 },
  { species: 'palm_fan', height: 12, radius: 2.4 },
  { species: 'elm', height: 11, radius: 4 },
  { species: 'redwood', height: 24, radius: 3.6 },
];

/** Every model at its own size on its plot, then the streets. */
export function gardenTrees(variants: readonly TreeVariant[]): PlacedTree[] {
  const plots = variants.map((v, i): PlacedTree => {
    const { base, ...fit } = fitTo(v, v.height, v.radius);
    return { record: i, variant: i, x: PLOT.x + i * PLOT.step, y: 0, z: PLOT.z, yaw: 0.4, height: v.height, radius: v.radius, base, fit, lean: [0, 0], bare: 0, shade: 0, warmth: 0, phase: 0.3 };
  });
  const records: TreeRecord[] = [];
  STREETS.forEach((s, k) => {
    for (let i = 0; i < ROWS.length; i++) {
      for (const side of [-1, 1]) {
        const x = ROWS.x + k * ROWS.step + (side * ROWS.width) / 2;
        const z = ROWS.z - i * ROWS.spacing;
        const own = (n: number) => 1 + 0.12 * (unit(seedAt(x, z, n)) * 2 - 1);
        records.push({ x, y: 0, z, height: s.height * own(91), crownRadius: s.radius * own(92), species: s.species, source: 'osm' });
      }
    }
  });
  return [...plots, ...placeTrees(records, variants).trees];
}

/** Flat ground, lawn color, and the markers: 1.8 m, head and body. */
export function createGarden(count: () => number): GameSystem {
  const root = new Group();
  return {
    id: 'garden',
    init(ctx) {
      (ctx as AppContext).world.groundAt = () => 0;
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = 256;
      const c = canvas.getContext('2d')!;
      const im = c.createImageData(256, 256);
      for (let i = 0; i < 65536; i++) {
        const n = 0.8 + 0.4 * unit(seedAt(i % 256, i >> 8, 5));
        im.data.set([86 * n, 98 * n, 52 * n, 255], i * 4);
      }
      c.putImageData(im, 0, 0);
      const map = new CanvasTexture(canvas);
      map.colorSpace = SRGBColorSpace;
      map.wrapS = map.wrapT = RepeatWrapping;
      map.repeat.set(2000, 1000);
      const ground = new Mesh(new PlaneGeometry(4000, 2000), new MeshStandardMaterial({ map, roughness: 1 }));
      ground.rotation.x = -Math.PI / 2;
      ground.position.set(3000, 0, 2200);
      ground.receiveShadow = true;
      root.add(ground);
      const skin = new MeshStandardMaterial({ color: 0x9a9a9a, roughness: 0.8 });
      const body = new CapsuleGeometry(0.21, 1.1, 4, 16);
      const head = new SphereGeometry(0.115, 16, 12);
      const stand = (x: number, z: number) => {
        const b = new Mesh(body, skin);
        b.position.set(x, 0.76, z);
        const h = new Mesh(head, skin);
        h.position.set(x, 1.685, z);
        for (const m of [b, h]) {
          m.castShadow = m.receiveShadow = true;
          root.add(m);
        }
      };
      for (let i = 0; i < count(); i++) stand(PLOT.x + i * PLOT.step + 1.6, PLOT.z + 1.2);
      STREETS.forEach((_, k) => stand(ROWS.x + k * ROWS.step - 1.5, ROWS.z - 26));
      ctx.scene.add(root);
    },
    dispose: () => root.removeFromParent(),
  };
}
