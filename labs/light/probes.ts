/** Test balls and cards that stand in front of the camera: known materials make mistakes in the light easy to see. */
import { BoxGeometry, Color, Group, Mesh, MeshPhysicalMaterial, MeshStandardMaterial, SphereGeometry } from 'three';
import type { GameSystem } from '../../shared/types';

export function createProbes(): GameSystem {
  const group = new Group();
  group.name = 'light-lab:probes';
  const ball = new SphereGeometry(0.4, 48, 32);
  const card = new BoxGeometry(0.8, 1.6, 0.1);
  const m = (color: [number, number, number], roughness: number, metalness: number) => new MeshStandardMaterial({ color: new Color(...color), roughness, metalness });
  const items: [Mesh, number, number][] = [
    [new Mesh(ball, m([0.8, 0.8, 0.8], 1, 0)), -2.4, 0.4],
    [new Mesh(ball, m([0.18, 0.18, 0.18], 0.8, 0)), -1.4, 0.4],
    [new Mesh(ball, m([0.95, 0.95, 0.95], 0.02, 1)), -0.4, 0.4],
    [new Mesh(ball, m([1, 0.76, 0.34], 0.3, 1)), 0.6, 0.4],
    [new Mesh(ball, new MeshPhysicalMaterial({ color: new Color(0.5, 0.02, 0.02), roughness: 0.4, clearcoat: 1, clearcoatRoughness: 0.03 })), 1.6, 0.4],
    [new Mesh(card, m([0.75, 0.72, 0.66], 0.9, 0)), 2.7, 0.8],
    [new Mesh(card, m([0.03, 0.035, 0.04], 0.04, 0)), 3.7, 0.8],
  ];
  for (const [mesh, x, y] of items) {
    mesh.position.set(x, y, 0);
    mesh.castShadow = mesh.receiveShadow = true;
    group.add(mesh);
  }
  return {
    id: 'light-lab-probes',
    init(ctx) {
      ctx.scene.add(group);
    },
    update(_dt, ctx) {
      const { camera } = ctx;
      const e = camera.matrixWorld.elements;
      const fx = -e[8]!;
      const fz = -e[10]!;
      const len = Math.hypot(fx, fz) || 1;
      const x = camera.position.x + (fx / len) * 6.5;
      const z = camera.position.z + (fz / len) * 6.5;
      group.position.set(x, ctx.groundAt(x, z), z);
      group.rotation.y = Math.atan2(-fx, -fz);
    },
  };
}
