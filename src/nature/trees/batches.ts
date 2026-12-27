/**
 * What the graphics card is given: one instanced mesh per model and level, one for all distant trees, one for all
 * shadows, and two small data textures that hold every tree and every model. A tree's place, size and color are written
 * once; per frame only short lists of tree numbers change.
 */
import {
  BufferAttribute, type BufferGeometry, DataTexture, DynamicDrawUsage, FloatType, InstancedBufferAttribute, InstancedBufferGeometry, type Material, Mesh, NearestFilter, RGBAFormat,
} from 'three';
import { pictureCorners, type TreeManifest } from './assets';
import type { InstanceList } from './lod';
import type { Kind, PlacedTree } from './placement';

/** How dull the leaves are. Magnolia and oak leaves are waxy, elm and redwood are not. */
const ROUGHNESS: Record<Kind, number> = {
  plane: 0.62, elm: 0.68, mulberry: 0.6, oak: 0.55, magnolia: 0.5, crape: 0.55, pistache: 0.6, redwood: 0.72, cedar: 0.75, cypress: 0.8, fan_palm: 0.55, date_palm: 0.55, clump_palm: 0.58,
};
/** Color of a species next to its leaf pictures: brightness, warmth (units of 13 % and 16 %, see material.ts). */
const LOOK: Partial<Record<Kind, readonly [number, number]>> = { plane: [-0.4, -0.3], mulberry: [-0.2, 0] };
const PALMS = new Set<Kind>(['fan_palm', 'date_palm', 'clump_palm']);

function table(data: Float32Array, width: number, height: number, name: string): DataTexture {
  const t = new DataTexture(data, width, height, RGBAFormat, FloatType);
  t.name = name;
  t.minFilter = t.magFilter = NearestFilter;
  t.generateMipmaps = false;
  t.needsUpdate = true;
  return t;
}

/** Lean (two lengths of -8..8 m) and bare height (steps of 0.25 m) in one number, for trLean and trBare in material.ts. */
function packLean([x, z]: readonly [number, number], bare: number): number {
  const q = (v: number) => Math.min(1023, Math.max(0, Math.round((v + 8) * 64)));
  return Math.min(15, Math.ceil(bare * 4)) * 1048576 + q(x) * 1024 + q(z);
}

/** Four texels per tree, 256 trees per row: place and turn; stretch; thickness, lean and size; color, wind phase, model. */
export function treeTexels(trees: readonly PlacedTree[], manifest: TreeManifest): DataTexture {
  const rows = Math.max(1, Math.ceil(trees.length / 256));
  const d = new Float32Array(1024 * rows * 4);
  trees.forEach((t, i) => {
    const v = manifest.variants[t.variant]!;
    const [shade, warmth] = (v.view ? undefined : LOOK[v.kind]) ?? [0, 0]; // new kind: the pictures have the right color
    d.set([
      t.x, t.y, t.z, t.yaw,
      t.fit.side, t.fit.trunk, t.fit.crown, t.fit.leaf,
      t.fit.girth, packLean(t.lean, t.bare), t.height, t.radius,
      t.shade + shade, t.warmth + warmth, t.phase, t.variant,
    ], i * 16);
  });
  return table(d, 1024, rows, 'trees:places');
}

/** Eight texels per model: size; the three picture frames; the corners of its pictures; its layers and look; its other bark. */
export function variantTexels(manifest: TreeManifest): DataTexture {
  const wide = manifest.views ? 12 : 8; // four more for trees of the new kind
  const d = new Float32Array(wide * manifest.variants.length * 4);
  const leaves = manifest.leaf.sheets.length;
  manifest.variants.forEach((v, i) => {
    const { level, raised } = pictureCorners(v, manifest);
    const palm = v.view?.palm;
    const row = [
      [v.height, v.radius, v.base, palm?.strip ?? 0.13],
      ...v.far.map((f) => [...f, 0]),
      [...level, manifest.far.width / 2048],
      [...raised, palm?.cut[1] ?? 0],
      [v.leaf, leaves + v.bark, ROUGHNESS[v.kind], PALMS.has(v.kind) ? 1 : 0],
      [leaves + v.bark2, v.leaf2 ?? v.leaf, ...(v.limits ?? [-1, -1])],
    ];
    if (v.view) {
      const [[w = 1, low = 0, high = 1] = [], [w2 = 1, low2 = 0, high2 = 1] = []] = v.view.windows;
      row.push([w, low, high, v.view.layer], [w2, low2, high2, v.view.half / w], [palm?.cut[0] ?? 0, ...(v.look?.tone ?? [1, 1, 1])], [...(v.look?.gain ?? [1, 1]), (v.look?.green ?? 0.1) * (v.look?.blooms ? -1 : 1), palm?.neck ?? 0]);
    }
    d.set(row.flat(), i * wide * 4);
  });
  return table(d, wide, manifest.variants.length, 'trees:models');
}

/** A mesh drawn once per entry of its list. */
export class Batch {
  readonly mesh: Mesh<InstancedBufferGeometry>;
  private readonly slots: InstancedBufferAttribute;
  private seen = -1;
  readonly trianglesEach: number;

  constructor(shape: BufferGeometry, material: Material, readonly list: InstanceList, room: number, name: string) {
    const g = new InstancedBufferGeometry();
    for (const [key, a] of Object.entries(shape.attributes)) g.setAttribute(key, a);
    g.setIndex(shape.index);
    this.slots = new InstancedBufferAttribute(new Uint32Array(Math.max(1, room)), 1);
    this.slots.setUsage(DynamicDrawUsage);
    g.setAttribute('aTree', this.slots);
    g.instanceCount = 0;
    this.trianglesEach = (shape.index ? shape.index.count : shape.getAttribute('position').count) / 3;
    this.mesh = new Mesh(g, material);
    this.mesh.name = name;
    this.mesh.frustumCulled = false; // the list holds only trees in view
    this.mesh.matrixAutoUpdate = false;
    this.mesh.visible = false;
  }

  /** Copy the list to the graphics card if it changed. */
  sync(): void {
    const n = this.list.count;
    if (this.seen !== this.list.version) {
      this.seen = this.list.version;
      (this.slots.array as Uint32Array).set(this.list.data.subarray(0, n));
      this.slots.clearUpdateRanges();
      this.slots.addUpdateRange(0, n);
      this.slots.needsUpdate = n > 0;
      this.mesh.geometry.instanceCount = n;
      this.mesh.visible = n > 0;
    }
  }
  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
  }
}

/** The card for distant trees and shadows: foot, bottom of the crown, top. Placed in the vertex shader. */
export function cardShape(): BufferGeometry {
  const g = new InstancedBufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array([-1, 0, 0, 1, 0, 0, -1, 1, 0, 1, 1, 0, -1, 2, 0, 1, 2, 0]), 3));
  g.setIndex([0, 1, 2, 2, 1, 3, 2, 3, 4, 4, 3, 5]);
  return g;
}

/** The card for distant trees of the new kind: a narrow strip for the trunk, a wide one for the crown. */
export function viewShape(): BufferGeometry {
  const g = new InstancedBufferGeometry();
  // x: side, y: 0 foot, 1 under the crown, 2 top; z: 1 = as wide as the trunk
  g.setAttribute('position', new BufferAttribute(new Float32Array([-1, 0, 1, 1, 0, 1, -1, 1, 1, 1, 1, 1, -1, 1, 0, 1, 1, 0, -1, 2, 0, 1, 2, 0]), 3));
  g.setIndex([0, 1, 2, 2, 1, 3, 4, 5, 6, 6, 5, 7]);
  return g;
}
