/**
 * Draws the parked cars: one BatchedMesh for every body at every level of detail, a second for the clear glass of the
 * nearest ones, and one instanced patch of shade under each. The shapes come from public/models/streets/cars.glb
 * (blender/streets/build_cars.py). Cars in a garage are drawn only where they can be seen.
 */
import { BatchedMesh, BufferAttribute, BufferGeometry, Color, DynamicDrawUsage, Group, InstancedMesh, Matrix4, type Mesh, type OrthographicCamera, PlaneGeometry, Quaternion, Vector3, Vector4 } from 'three';
import type { GameContext, QualityLevel } from '../../../shared/types';
import { fileUrl } from '../data';
import { type ParkedCar, SHAPES, SIZE } from './layout';
import { createCarMaterial, createContactMaterial, createPaneMaterial } from './material';

/** Meters up to which each level of detail is drawn; 0 leaves the level out. */
const REACH: Record<QualityLevel, [number, number, number, number]> = { low: [0, 5, 15, 90], medium: [0, 9, 28, 200], high: [9, 26, 80, 480] };
const PATCHES: Record<QualityLevel, [count: number, reach: number]> = { low: [24, 25], medium: [90, 60], high: [260, 130] };
/** A sun view wider than this has shadow dots the size of a hand and more. Meters. */
const WIDE = 100;
/** Feet to eye, and a slope's worth: cars this far below the eye are on its deck. */
const DECK: [number, number] = [-1.2, 3.3];
/** How far cars on the player's own deck and between the decks (from the street) are drawn, times REACH's scale. */
const ON_DECK = 85;

export interface CarStats {
  cars: number;
  shown: [number, number, number, number];
  bytes: number;
}

export interface Cars {
  group: Group;
  stats: CarStats;
  update(eye: Vector3): void;
  dispose(): void;
}

function plain(mesh: Mesh): BufferGeometry {
  const g = mesh.geometry;
  const [pos, nor, surf] = [g.getAttribute('position'), g.getAttribute('normal'), g.getAttribute('_surf')];
  const n = pos.count;
  const p = new Float32Array(n * 3);
  const m = new Int8Array(n * 4);
  const s = new Uint8Array(n * 4);
  for (let i = 0; i < n; i++) {
    p.set([pos.getX(i), pos.getY(i), pos.getZ(i)], i * 3);
    m.set([Math.round(nor.getX(i) * 127), Math.round(nor.getY(i) * 127), Math.round(nor.getZ(i) * 127)], i * 4);
    s.set([surf.getX(i), surf.getY(i)], i * 4);
  }
  const out = new BufferGeometry();
  out.setAttribute('position', new BufferAttribute(p, 3));
  out.setAttribute('normal', new BufferAttribute(m, 4, true));
  out.setAttribute('aSurf', new BufferAttribute(s, 4, false));
  out.setIndex(new BufferAttribute(Uint32Array.from(g.getIndex()!.array), 1));
  return out;
}

function batch(name: string, count: number, shapes: BufferGeometry[], material: ConstructorParameters<typeof BatchedMesh>[3]): { mesh: BatchedMesh; ids: number[]; bytes: number } {
  const v = shapes.reduce((n, g) => n + g.getAttribute('position').count, 0);
  const i = shapes.reduce((n, g) => n + g.getIndex()!.count, 0);
  const mesh = new BatchedMesh(count, v, i, material);
  mesh.name = name;
  mesh.sortObjects = false;
  mesh.receiveShadow = true;
  const ids = shapes.map((g) => mesh.addGeometry(g));
  return { mesh, ids, bytes: v * 20 + i * 4 };
}

export async function createCars(ctx: GameContext, cars: ParkedCar[]): Promise<Cars> {
  const [bytes, { parseGLB }] = await Promise.all([
    fetch(fileUrl(ctx, 'models/streets/cars.glb')).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(`cars.glb: HTTP ${r.status}`)))),
    import('../../app/gltf'),
  ]);
  const scene = await parseGLB(bytes, ctx.renderer, '');
  const reach = REACH[ctx.quality];
  const levels = [0, 1, 2, 3].filter((k) => reach[k]! > 0);
  const shapeOf = (name: string): BufferGeometry => {
    const m = scene.getObjectByName(name) as Mesh | undefined;
    if (!m?.geometry) throw new Error(`cars.glb has no "${name}"`);
    return plain(m);
  };
  const bodies = SHAPES.flatMap((s) => levels.map((k) => shapeOf(`${s}_${k}`)));
  const body = batch('streets:cars:bodies', cars.length, bodies, createCarMaterial(ctx.quality === 'high'));
  body.mesh.castShadow = true;
  /** Geometry of a shape at a level; -1 where this quality has no such level. */
  const idOf = SHAPES.map((_, s) => [0, 1, 2, 3].map((k) => (levels.includes(k) ? body.ids[s * levels.length + levels.indexOf(k)]! : -1)));
  const paneShapes = reach[0] ? SHAPES.map((s) => shapeOf(`${s}_glass`)) : [];
  const panes = paneShapes.length ? batch('streets:cars:glass', 48, paneShapes, createPaneMaterial()) : null;
  for (const g of [...bodies, ...paneShapes]) g.dispose();

  const group = new Group();
  group.name = 'streets:cars';
  group.add(body.mesh);
  if (panes) {
    panes.mesh.renderOrder = 3;
    group.add(panes.mesh);
  }
  const up = new Vector3(0, 1, 0);
  const color = new Color();
  const paint = new Vector4();
  const list = cars.map((c) => {
    const s = SHAPES.indexOf(c.shape);
    const normal = new Vector3(-c.slope[0], 1, -c.slope[1]).normalize();
    const turn = new Quaternion().setFromUnitVectors(up, normal).multiply(new Quaternion().setFromAxisAngle(up, c.yaw));
    const matrix = new Matrix4().compose(new Vector3(c.x, c.y, c.z), turn, new Vector3(1, 1, 1));
    const id = body.mesh.addInstance(idOf[s]![3]!);
    body.mesh.setMatrixAt(id, matrix);
    color.setHex(c.color);
    // under a deck a car sees the sky only through the open sides: the deeper in, the less
    const roof = c.garage && !c.garage.roof ? Math.round(8 * (0.74 - 0.44 * Math.exp(-Math.max(0, c.garage.edge) / 6))) : 0;
    body.mesh.setColorAt(id, paint.set(color.r, color.g, color.b, 2 * roof + (c.metallic ? 1 : 0) + Math.min(0.94, Math.max(0.03, c.dirt))));
    body.mesh.setVisibleAt(id, false);
    const [L, W] = SIZE[c.shape];
    const patch = new Matrix4().compose(new Vector3(c.x, c.y, c.z).addScaledVector(normal, 0.012), turn, new Vector3(W + 1.4, 1, L + 1.4));
    return { c, s, id, matrix, patch, paint: paint.clone(), level: -1, d: 0 };
  });
  body.mesh.computeBoundingSphere();
  const [most, patchReach] = PATCHES[ctx.quality];
  const square = new PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
  const shade = new InstancedMesh(square, createContactMaterial(), most);
  shade.name = 'streets:cars:contact';
  shade.instanceMatrix.setUsage(DynamicDrawUsage);
  shade.frustumCulled = false;
  shade.renderOrder = 2;
  shade.count = 0;
  group.add(shade);

  /** Box around each garage's cars: x, z and the roof's height. */
  const halls = new Map<string, [number, number, number, number, number]>();
  for (const { garage: g, x, y, z } of cars) {
    if (!g) continue;
    const b = halls.get(g.id) ?? [x, x, z, z, y];
    halls.set(g.id, [Math.min(b[0], x - 4), Math.max(b[1], x + 4), Math.min(b[2], z - 4), Math.max(b[3], z + 4), Math.max(b[4], y)]);
  }

  // Cars under a deck have no sun to keep off the ground: they stay out of the shadow passes.
  let roofed: typeof list = [];
  // In the shadow passes the nearest cars are drawn one level simpler: nobody can tell from the shadow.
  let near: typeof list = [];
  // In the wide views of the sun, where a car is a few dots, all of them are drawn as the simplest one.
  let detailed: typeof list = [];
  const plainPass = body.mesh.onBeforeShadow.bind(body.mesh);
  body.mesh.onBeforeShadow = (...args) => {
    const sun = args[3] as Partial<OrthographicCamera>;
    const wide = (sun.right ?? 0) - (sun.left ?? 0) > WIDE;
    const simpler = wide ? detailed : near;
    for (const p of simpler) body.mesh.setGeometryIdAt(p.id, idOf[p.s]![wide ? 3 : 1]!);
    for (const p of roofed) body.mesh.setVisibleAt(p.id, false);
    plainPass(...args);
    for (const p of roofed) body.mesh.setVisibleAt(p.id, true);
    for (const p of simpler) body.mesh.setGeometryIdAt(p.id, idOf[p.s]![p.level]!);
  };

  const paneIds: number[] = [];
  const seen = new Vector3(Infinity, 0, 0);
  const stats: CarStats = { cars: cars.length, shown: [0, 0, 0, 0], bytes: body.bytes + (panes?.bytes ?? 0) };
  return {
    group,
    stats,
    update(eye) {
      if (seen.distanceToSquared(eye) < 1) return;
      seen.copy(eye);
      stats.shown = [0, 0, 0, 0];
      near = [];
      detailed = [];
      roofed = [];
      const patches: typeof list = [];
      for (const p of list) {
        const { c } = p;
        const d = Math.hypot(c.x - eye.x, c.z - eye.z, eye.y - c.y - 1.2);
        p.d = d;
        let far = reach[3];
        if (c.garage) {
          const over = eye.y - c.y;
          const b = halls.get(c.garage.id)!;
          const within = eye.x > b[0] && eye.x < b[1] && eye.z > b[2] && eye.z < b[3] && eye.y < b[4] + 14;
          if (within) far = over > DECK[0] && over < DECK[1] ? Math.min(far, ON_DECK) : 0;
          else if (c.garage.roof) far = over > 0 || c.garage.edge < 5 ? far : 0;
          else far = c.garage.edge < 7 ? Math.min(far, ctx.quality === 'high' ? 160 : 95) : 0; // between two decks, from the street
        }
        let level = d > far ? -1 : reach[0] && d < reach[0] * (p.level === 0 ? 1.12 : 1) ? 0 : d < reach[1] * (p.level === 1 ? 1.08 : 1) ? 1 : d < reach[2] * (p.level === 2 ? 1.05 : 1) ? 2 : 3;
        if (level >= 0) {
          stats.shown[level as 0 | 1 | 2 | 3]++;
          if (level === 0) near.push(p);
          if (level < 3) detailed.push(p);
          if (c.garage && !c.garage.roof) roofed.push(p);
          if (d < patchReach) patches.push(p);
        }
        if (level === p.level) continue;
        if ((level < 0) !== (p.level < 0)) body.mesh.setVisibleAt(p.id, level >= 0);
        if (level >= 0) body.mesh.setGeometryIdAt(p.id, idOf[p.s]![level]!);
        p.level = level;
      }
      patches.sort((a, b) => a.d - b.d);
      shade.count = Math.min(most, patches.length);
      for (let i = 0; i < shade.count; i++) shade.setMatrixAt(i, patches[i]!.patch);
      shade.instanceMatrix.needsUpdate = true;
      if (panes) {
        for (const id of paneIds.splice(0)) panes.mesh.deleteInstance(id);
        // far ones first, so that a window seen through a window is there
        for (const p of near.sort((a, b) => b.d - a.d).slice(-48)) {
          const id = panes.mesh.addInstance(panes.ids[p.s]!);
          panes.mesh.setMatrixAt(id, p.matrix);
          panes.mesh.setColorAt(id, p.paint);
          paneIds.push(id);
        }
        panes.mesh.visible = paneIds.length > 0;
        if (paneIds.length) panes.mesh.computeBoundingSphere();
      }
    },
    dispose() {
      group.removeFromParent();
      body.mesh.dispose();
      (body.mesh.material as { dispose(): void }).dispose();
      if (panes) {
        panes.mesh.dispose();
        (panes.mesh.material as { dispose(): void }).dispose();
      }
      square.dispose();
      shade.dispose();
      (shade.material as { dispose(): void }).dispose();
    },
  };
}
