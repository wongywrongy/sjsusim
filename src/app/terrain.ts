/**
 * STAND-IN GROUND. The Nature and ground track replaces this entry in systems.ts (the scene object is named
 * PLACEHOLDER.terrain). Walking does not depend on it: `groundAt` and collision come from world.ts.
 *
 * What it draws: the height grid as a chunked mesh, thinned to the quality level's triangle budget, with one painted
 * map over it: lawns, roads and footpaths from areas.json and paths.json as flat colours (about 0.6 m per pixel at
 * medium). No kerbs, no paving pattern, no grass blades: a readable map to walk on, nothing more.
 */
import { BufferAttribute, BufferGeometry, CanvasTexture, Group, LinearMipmapLinearFilter, Mesh, MeshStandardMaterial, RepeatWrapping, SRGBColorSpace } from 'three';
import type { AreaFeature, GameSystem, PathFeature, XZ } from '../../shared/types';
import { type AppContext, PLACEHOLDER } from './context';
import type { Heightfield } from './heightfield';

/** Quads per chunk side. Chunks let the renderer skip ground that is off screen. */
const CHUNK = 48;

const AREA_COLORS: Record<string, string> = {
  grass: '#5d7a3c', park: '#5d7a3c', garden: '#587a45', pitch: '#4f8046', playground: '#8a7f66', schoolyard: '#8f8c84',
  parking: '#5a5a5c', parking_space: '#5a5a5c', pedestrian: '#b3aca0', outdoor_seating: '#aaa294', pool: '#3f86a8', fountain: '#4a8fae',
  scree: '#8b8478', sports_centre: '#7d8a6d', bicycle_parking: '#8c8a86', scooter_parking: '#8c8a86', motorcycle_parking: '#6a6a6c',
};
/** Draw order: big soft things first, paving on top. */
const AREA_ORDER = ['park', 'grass', 'garden', 'sports_centre', 'pitch', 'schoolyard', 'playground', 'scree', 'parking', 'parking_space', 'pedestrian', 'outdoor_seating', 'bicycle_parking', 'scooter_parking', 'motorcycle_parking', 'pool', 'fountain'];
const ROAD_KINDS = new Set(['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'service', 'living_street', 'primary_link', 'secondary_link', 'tertiary_link']);
const WALK_KINDS = new Set(['footway', 'pedestrian', 'path', 'cycleway', 'steps', 'corridor', 'track']);

function stridedIndices(count: number, stride: number): number[] {
  const out: number[] = [];
  for (let i = 0; i < count - 1; i += stride) out.push(i);
  out.push(count - 1);
  return out;
}

export function terrainStride(hf: Heightfield, triangleBudget: number): number {
  const { width, depth, minY, maxY } = hf.meta;
  if (hf.isFlat || maxY - minY < 1e-6) return Math.max(1, Math.ceil(Math.max(width, depth) / 16)); // flat: a few big quads
  return Math.max(1, Math.ceil(Math.sqrt((2 * (width - 1) * (depth - 1)) / triangleBudget)));
}

function buildChunks(hf: Heightfield, stride: number, material: MeshStandardMaterial): { group: Group; triangles: number } {
  const { minX, minZ, cell } = hf.meta;
  const xs = stridedIndices(hf.meta.width, stride);
  const zs = stridedIndices(hf.meta.depth, stride);
  const spanX = hf.maxX - minX;
  const spanZ = hf.maxZ - minZ;
  const group = new Group();
  let triangles = 0;
  for (let cz = 0; cz < zs.length - 1; cz += CHUNK) {
    for (let cx = 0; cx < xs.length - 1; cx += CHUNK) {
      const nx = Math.min(CHUNK, xs.length - 1 - cx) + 1;
      const nz = Math.min(CHUNK, zs.length - 1 - cz) + 1;
      const pos = new Float32Array(nx * nz * 3);
      const nor = new Float32Array(nx * nz * 3);
      const uv = new Float32Array(nx * nz * 2);
      for (let j = 0; j < nz; j++) {
        for (let i = 0; i < nx; i++) {
          const ix = xs[cx + i]!;
          const iz = zs[cz + j]!;
          const k = j * nx + i;
          const x = minX + ix * cell;
          const z = minZ + iz * cell;
          pos[k * 3] = x;
          pos[k * 3 + 1] = hf.sample(ix, iz);
          pos[k * 3 + 2] = z;
          // Slope from neighbours one stride away, taken from the full grid so chunk edges match.
          const d = stride * cell;
          const sx = hf.sample(ix - stride, iz) - hf.sample(ix + stride, iz);
          const sz = hf.sample(ix, iz - stride) - hf.sample(ix, iz + stride);
          const len = Math.hypot(sx, 2 * d, sz);
          nor[k * 3] = sx / len;
          nor[k * 3 + 1] = (2 * d) / len;
          nor[k * 3 + 2] = sz / len;
          uv[k * 2] = (x - minX) / spanX;
          uv[k * 2 + 1] = (z - minZ) / spanZ;
        }
      }
      const idx = new Uint32Array((nx - 1) * (nz - 1) * 6);
      let t = 0;
      for (let j = 0; j < nz - 1; j++) {
        for (let i = 0; i < nx - 1; i++) {
          const a = j * nx + i;
          const b = a + 1;
          const c = a + nx;
          const d = c + 1;
          // Counter-clockwise seen from above (+Y), with z growing "down" the grid.
          idx[t++] = a;
          idx[t++] = c;
          idx[t++] = b;
          idx[t++] = b;
          idx[t++] = c;
          idx[t++] = d;
        }
      }
      const geo = new BufferGeometry();
      geo.setAttribute('position', new BufferAttribute(pos, 3));
      geo.setAttribute('normal', new BufferAttribute(nor, 3));
      geo.setAttribute('uv', new BufferAttribute(uv, 2));
      geo.setIndex(new BufferAttribute(idx, 1));
      geo.computeBoundingSphere();
      geo.computeBoundingBox();
      const mesh = new Mesh(geo, material);
      mesh.receiveShadow = true;
      mesh.matrixAutoUpdate = false;
      group.add(mesh);
      triangles += idx.length / 3;
    }
  }
  return { group, triangles };
}

/** Lawns, roads and paths as flat colour. Returns null where there is no 2D canvas (never in a browser). */
function paintGroundMap(hf: Heightfield, size: number, areas: AreaFeature[], paths: PathFeature[], grid: boolean): HTMLCanvasElement | null {
  const spanX = hf.maxX - hf.meta.minX;
  const spanZ = hf.maxZ - hf.meta.minZ;
  const scale = size / Math.max(spanX, spanZ);
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(4, Math.round(spanX * scale));
  canvas.height = Math.max(4, Math.round(spanZ * scale));
  const g = canvas.getContext('2d');
  if (!g) return null;
  const sx = canvas.width / spanX;
  const sz = canvas.height / spanZ;
  const X = (x: number) => (x - hf.meta.minX) * sx;
  const Z = (z: number) => (z - hf.meta.minZ) * sz;
  const trace = (ring: XZ[], close: boolean) => {
    ring.forEach(([x, z], i) => (i === 0 ? g.moveTo(X(x), Z(z)) : g.lineTo(X(x), Z(z))));
    if (close) g.closePath();
  };

  g.fillStyle = '#8d877b';
  g.fillRect(0, 0, canvas.width, canvas.height);

  if (grid) {
    // The no-data world: a 10 m grid with heavier 100 m lines, so there is something to judge speed and scale by.
    for (const [step, color, width] of [[10, 'rgba(255,255,255,0.10)', 1], [100, 'rgba(255,255,255,0.30)', 2]] as const) {
      g.strokeStyle = color;
      g.lineWidth = width;
      g.beginPath();
      for (let x = Math.ceil(hf.meta.minX / step) * step; x <= hf.maxX; x += step) {
        g.moveTo(X(x), 0);
        g.lineTo(X(x), canvas.height);
      }
      for (let z = Math.ceil(hf.meta.minZ / step) * step; z <= hf.maxZ; z += step) {
        g.moveTo(0, Z(z));
        g.lineTo(canvas.width, Z(z));
      }
      g.stroke();
    }
  }

  const byKind = new Map<string, AreaFeature[]>();
  for (const a of areas) {
    if (a.line || !AREA_COLORS[a.kind]) continue;
    const list = byKind.get(a.kind);
    if (list) list.push(a);
    else byKind.set(a.kind, [a]);
  }
  for (const kind of AREA_ORDER) {
    const list = byKind.get(kind);
    if (!list) continue;
    g.fillStyle = AREA_COLORS[kind]!;
    for (const a of list) {
      g.beginPath();
      trace(a.polygon.outer, true);
      for (const h of a.polygon.holes ?? []) trace(h, true);
      g.fill('evenodd');
    }
  }

  g.lineCap = 'round';
  g.lineJoin = 'round';
  const stroke = (kinds: Set<string>, color: string, extra: number) => {
    g.strokeStyle = color;
    for (const p of paths) {
      if (!kinds.has(p.kind) || p.points.length < 2) continue;
      g.lineWidth = Math.max(1, (p.width + extra) * sx);
      g.beginPath();
      trace(p.points, false);
      g.stroke();
    }
  };
  stroke(ROAD_KINDS, '#a8a49a', 3.6); // pavement either side of the carriageway
  stroke(ROAD_KINDS, '#4b4b4e', 0); // asphalt
  stroke(WALK_KINDS, '#b9b2a4', 0); // footpaths
  return canvas;
}

/** A small tiling noise for surface relief up close. Seeded, so it is the same every run. */
function noiseCanvas(size: number): HTMLCanvasElement {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const g = canvas.getContext('2d')!;
  const img = g.createImageData(size, size);
  let s = 1234567;
  const rnd = () => ((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296);
  const coarse = new Float32Array(64 * 64).map(() => rnd());
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const fx = (x / size) * 64;
      const fy = (y / size) * 64;
      const x0 = Math.floor(fx) % 64;
      const y0 = Math.floor(fy) % 64;
      const x1 = (x0 + 1) % 64;
      const y1 = (y0 + 1) % 64;
      const tx = fx - Math.floor(fx);
      const ty = fy - Math.floor(fy);
      const low = (coarse[y0 * 64 + x0]! * (1 - tx) + coarse[y0 * 64 + x1]! * tx) * (1 - ty) + (coarse[y1 * 64 + x0]! * (1 - tx) + coarse[y1 * 64 + x1]! * tx) * ty;
      const v = Math.round(255 * (0.55 * low + 0.45 * rnd()));
      const i = (y * size + x) * 4;
      img.data[i] = img.data[i + 1] = img.data[i + 2] = v;
      img.data[i + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0);
  return canvas;
}

export function createPlaceholderTerrain(): GameSystem {
  let group: Group | null = null;
  let material: MeshStandardMaterial | null = null;

  return {
    id: 'terrain-placeholder',

    async init(ctx) {
      const app = ctx as AppContext;
      const hf = app.world.heightfield;

      // Optional layers for the painted map. Missing files are fine; a broken one is a warning.
      const optional = async <T>(path: string): Promise<T[]> => {
        if (!app.world.hasData || !app.assets.has(path)) return [];
        try {
          const json = await app.assets.json<T[]>(path);
          if (!Array.isArray(json)) throw new Error('expected a JSON array');
          return json;
        } catch (e) {
          console.warn(`[terrain] ${path} skipped: ${(e as Error).message}`);
          return [];
        }
      };
      const [areas, paths] = await Promise.all([optional<AreaFeature>('data/areas.json'), optional<PathFeature>('data/paths.json')]);

      material = new MeshStandardMaterial({ color: 0xffffff, roughness: 0.94, metalness: 0 });
      const mapSize = Math.min(app.renderer.capabilities.maxTextureSize, app.settings.level === 'high' ? 4096 : app.settings.level === 'medium' ? 2048 : 1024);
      const painted = paintGroundMap(hf, mapSize, areas, paths, !app.world.hasData);
      if (painted) {
        const map = new CanvasTexture(painted);
        map.colorSpace = SRGBColorSpace;
        map.flipY = false;
        map.anisotropy = app.settings.anisotropy;
        map.minFilter = LinearMipmapLinearFilter;
        material.map = map;
      } else {
        material.color.set(0x8d877b);
      }
      const bump = new CanvasTexture(noiseCanvas(256));
      bump.wrapS = bump.wrapT = RepeatWrapping;
      bump.repeat.set((hf.maxX - hf.meta.minX) / 3, (hf.maxZ - hf.meta.minZ) / 3);
      bump.anisotropy = app.settings.anisotropy;
      material.bumpMap = bump;
      material.bumpScale = 0.6;

      const stride = terrainStride(hf, app.settings.terrainTriangles);
      const built = buildChunks(hf, stride, material);
      group = built.group;
      group.name = PLACEHOLDER.terrain;
      group.userData = { stride, triangles: built.triangles, chunks: group.children.length, source: hf.meta.source, areas: areas.length, paths: paths.length };
      ctx.scene.add(group);
    },

    dispose() {
      if (!group) return;
      group.removeFromParent();
      for (const child of group.children) (child as Mesh).geometry.dispose();
      material?.map?.dispose();
      material?.bumpMap?.dispose();
      material?.dispose();
      group = null;
      material = null;
    },
  };
}
