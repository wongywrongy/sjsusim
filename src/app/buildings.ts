/**
 * STAND-IN BUILDINGS. The Facade kit replaces this entry in systems.ts (the scene object is named
 * PLACEHOLDER.buildings). It draws every manifest entry that has no hand-made model as a flat-roofed extrusion of its
 * footprint (or of its building:part volumes), in the colour of its wall material. No windows, no doors, no pitched
 * roofs. Everything is merged into a few meshes by map tile so the draw-call count stays small.
 */
import { BufferAttribute, BufferGeometry, Color, Group, Mesh, MeshStandardMaterial, SRGBColorSpace } from 'three';
import type { BuildingEntry, GameSystem } from '../../shared/types';
import { type AppContext, PLACEHOLDER } from './context';
import { MeshBuilder, type RGB, entryVolumes, extrudePolygon, lowestAlong } from './extrude';

/** Meters. Buildings are merged per tile so the renderer can skip tiles that are off screen. */
const TILE = 192;

// sRGB, by material key from the manifest. Unknown keys fall back on the first entry.
const WALL: Record<string, RGB> = {
  default: [0.74, 0.71, 0.65],
  concrete: [0.64, 0.63, 0.6],
  stucco_cream: [0.86, 0.8, 0.66],
  stucco_white: [0.87, 0.86, 0.82],
  stucco_tan: [0.76, 0.66, 0.52],
  brick_red: [0.56, 0.28, 0.21],
  glass: [0.4, 0.5, 0.56],
  wood_siding: [0.68, 0.61, 0.5],
  metal_panel: [0.6, 0.63, 0.66],
  stone: [0.62, 0.59, 0.53],
  sandstone: [0.78, 0.68, 0.5],
};
const ROOF: Record<string, RGB> = {
  default: [0.5, 0.48, 0.45],
  roof_gravel: [0.55, 0.53, 0.5],
  roof_metal: [0.5, 0.53, 0.56],
  roof_membrane: [0.78, 0.78, 0.76],
  roof_concrete: [0.6, 0.6, 0.58],
  roof_shingle: [0.36, 0.31, 0.28],
  roof_glass: [0.45, 0.58, 0.64],
  roof_tile: [0.62, 0.34, 0.24],
};

const scratch = new Color();
function linear(srgb: RGB, gain: number): RGB {
  scratch.setRGB(Math.min(1, srgb[0] * gain), Math.min(1, srgb[1] * gain), Math.min(1, srgb[2] * gain), SRGBColorSpace);
  return [scratch.r, scratch.g, scratch.b];
}

/** A stable number in [0, 1) from an id, for a little brightness variation between neighbours. */
function hash01(id: string): number {
  let h = 2166136261;
  for (let i = 0; i < id.length; i++) h = Math.imul(h ^ id.charCodeAt(i), 16777619);
  return (h >>> 0) / 4294967296;
}

/** Walls reach this far below the lowest ground along their outline. */
const BELOW_GROUND = 0.3;

/**
 * Add one entry's boxes. With `groundAt`, walls are carried down to the ground wherever it falls away below the
 * entry's base (a sunken plaza, a ramp, a hillside), so no building shows a gap under its walls.
 */
export function addEntry(out: MeshBuilder, e: BuildingEntry, groundAt?: (x: number, z: number) => number): void {
  const gain = 0.93 + 0.14 * hash01(e.id);
  const wall = linear(WALL[e.material?.wall] ?? WALL.default!, gain);
  const roof = linear(ROOF[e.material?.roof] ?? ROOF.default!, gain);
  for (const v of entryVolumes(e)) {
    let y0 = v.y0;
    if (groundAt && !v.floating) {
      for (const ring of [v.polygon.outer, ...(v.polygon.holes ?? [])]) y0 = Math.min(y0, lowestAlong(ring, groundAt) - BELOW_GROUND);
    }
    extrudePolygon(out, v.polygon, y0, v.y1, wall, roof, v.floating);
  }
}

export function toMesh(b: MeshBuilder, material: MeshStandardMaterial): Mesh {
  const geo = new BufferGeometry();
  geo.setAttribute('position', new BufferAttribute(new Float32Array(b.positions), 3));
  geo.setAttribute('normal', new BufferAttribute(new Float32Array(b.normals), 3));
  geo.setAttribute('color', new BufferAttribute(new Float32Array(b.colors), 3));
  geo.setIndex(new BufferAttribute(b.vertexCount > 65535 ? new Uint32Array(b.indices) : new Uint16Array(b.indices), 1));
  geo.computeBoundingSphere();
  geo.computeBoundingBox();
  const mesh = new Mesh(geo, material);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  mesh.matrixAutoUpdate = false;
  return mesh;
}

export function placeholderMaterial(): MeshStandardMaterial {
  return new MeshStandardMaterial({ vertexColors: true, roughness: 0.88, metalness: 0 });
}

export function createPlaceholderBuildings(): GameSystem {
  let group: Group | null = null;
  let material: MeshStandardMaterial | null = null;

  return {
    id: 'buildings-placeholder',

    init(ctx) {
      const app = ctx as AppContext;
      material = placeholderMaterial();
      group = new Group();
      group.name = PLACEHOLDER.buildings;
      const tiles = new Map<string, MeshBuilder>();
      let count = 0;
      for (const e of app.manifest.buildings) {
        // The rule: an entry with a model is drawn from its GLB (models.ts), never generated.
        if (e.model?.path) continue;
        const key = `${Math.floor(e.anchor[0] / TILE)},${Math.floor(e.anchor[2] / TILE)}`;
        let b = tiles.get(key);
        if (!b) tiles.set(key, (b = new MeshBuilder()));
        addEntry(b, e, app.groundAt);
        count++;
      }
      let triangles = 0;
      for (const b of tiles.values()) {
        if (b.triangleCount === 0) continue;
        triangles += b.triangleCount;
        group.add(toMesh(b, material));
      }
      group.userData = { buildings: count, triangles, meshes: group.children.length };
      ctx.scene.add(group);
    },

    dispose() {
      if (!group) return;
      group.removeFromParent();
      for (const child of group.children) (child as Mesh).geometry.dispose();
      material?.dispose();
      group = null;
      material = null;
    },
  };
}
