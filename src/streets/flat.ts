/** The street markings in the scene: laid out from the nav data, draped on the drawn ground, one mesh per 220 m square. */
import { Box3, BufferAttribute, BufferGeometry, Group, Mesh, Sphere, Vector3 } from 'three';
import type { AreaFeature, GameContext, PathFeature, RoadGraph, WalkGraph, XZ } from '../../shared/types';
import { currentGround, whenGround } from '../nature/ground/current';
import type { GroundQuery } from '../nature/ground/query';
import { loadAreas, loadPaths, loadRoads, loadWalk } from './data';
import { drape } from './drape';
import { INK, type PaintShape, insideOf, paintStreets } from './paint';
import { curbPaint } from './curbpaint';
import { type CurbLines, MEASURED, type StreetSurface, curbLines, streetSurface } from './surface';

export interface FlatStats {
  shapes: number;
  triangles: number;
  bytes: number;
  buildMs: number;
}

export interface Flat {
  group: Group;
  stats: FlatStats;
  /** Leave out what can't be seen from where the eye is. */
  update(eye: Vector3): void;
  dispose(): void;
}

/** Beyond this, only paint is drawn: no gutters, tire marks or covers. Meters. */
const DETAIL = 130;
const FAR = 650;
/**
 * Paint lies flat, so what is left of it on the screen shrinks with the square of the distance and grows with the height of
 * the eye above it: a 3 m bar of a crosswalk is a fifth of a pixel high at 180 m for someone on foot, and at 650 m from a roof.
 */
export const paintReach = (above: number): number => Math.min(FAR, 140 * Math.sqrt(Math.max(1.65, above)));
/** The curb paint is cut into squares of this size. Meters. */
const CURB_CELL = 110;

const at = new Vector3();
const rest = (): Promise<void> => new Promise((r) => setTimeout(r));

/** Everything worked out from the data, before anything is drawn. */
export interface Plan {
  roads: RoadGraph;
  walk: WalkGraph;
  paths: PathFeature[];
  curbs: CurbLines;
  surface: StreetSurface;
  shapes: PaintShape[];
  /** Middle lines of the buffers beside bike tracks. */
  buffers: XZ[][];
}

export async function planStreets(ctx: GameContext): Promise<Plan> {
  const [roads, walk, paths, areas] = await Promise.all([loadRoads(ctx), loadWalk(ctx), loadPaths(ctx), loadAreas(ctx)]);
  const surface = streetSurface(roads, paths, MEASURED);
  await rest();
  const curbs = curbLines(roads, paths, MEASURED);
  const buffers: XZ[][] = [];
  const shapes = paintStreets({ roads, walk, paths, curbs, surface, schools: schools(areas), plain: ctx.quality === 'low', buffers });
  await rest();
  return { roads, walk, paths, curbs, surface, shapes, buffers };
}

/** The drawn ground once all of it is there, or null when the shell's stand-in is what lies there (?without=nature). */
async function drawnGround(ctx: GameContext): Promise<GroundQuery | null> {
  let there = currentGround();
  // its last chunks may arrive after the player can walk; a missing ground system never answers
  for (let waited = 0; !there && waited < 60 && !ctx.scene.getObjectByName('placeholder:terrain'); waited++) {
    there = await Promise.race([whenGround(), new Promise<null>((r) => setTimeout(() => r(null), 500))]);
  }
  if (!there) console.warn('[streets] no drawn ground to paint on');
  return there;
}

export async function createFlat(ctx: GameContext, { shapes, surface }: Plan): Promise<Flat | null> {
  const ground = await drawnGround(ctx);
  if (!ground) return null;
  let spent = 0;
  // a few milliseconds at a time: the player may already be walking
  let since = performance.now();
  const laid = await drape(shapes, ground, async () => {
    const t = performance.now();
    if (t - since < 6) return;
    spent += t - since;
    await rest();
    since = performance.now();
  });
  // three.js and the shader are only needed once there is something to draw
  const { createStreetMaterial } = await import('./material');
  const material = createStreetMaterial();
  const group = new Group();
  group.name = 'streets:flat';
  const parts: { mesh: Mesh; box: Box3; detail: number; end: number }[] = [];
  let bytes = 0;
  for (const c of laid.chunks) {
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(c.positions, 3));
    g.setAttribute('normal', new BufferAttribute(c.normals, 4, true));
    g.setAttribute('aInk', new BufferAttribute(c.ink, 4, false));
    const index = c.positions.length / 3 <= 65535 ? new Uint16Array(c.indices) : c.indices;
    g.setIndex(new BufferAttribute(index, 1));
    g.computeBoundingBox();
    g.boundingSphere = g.boundingBox!.getBoundingSphere(new Sphere());
    const mesh = new Mesh(g, material);
    mesh.name = `streets:flat:${c.key}`;
    mesh.receiveShadow = true;
    mesh.castShadow = false;
    mesh.matrixAutoUpdate = false;
    mesh.renderOrder = 1;
    group.add(mesh);
    parts.push({ mesh, box: g.boundingBox!, detail: c.starts[INK.green]!, end: c.indices.length });
    bytes += c.positions.byteLength + c.normals.byteLength + c.ink.byteLength + index.byteLength;
  }
  await rest();
  const c = curbPaint(surface, insideOf(surface), (x, z) => ground.heightAt(x, z));
  const cells = new Map<string, number[]>();
  for (let i = 0; i < c.indices.length; i += 3) {
    const v = c.indices[i]! * 3;
    const key = `${Math.floor(c.positions[v]! / CURB_CELL)}_${Math.floor(c.positions[v + 2]! / CURB_CELL)}`;
    (cells.get(key) ?? cells.set(key, []).get(key)!).push(c.indices[i]!, c.indices[i + 1]!, c.indices[i + 2]!);
  }
  const [cp, cn, ci] = [new BufferAttribute(c.positions, 3), new BufferAttribute(c.normals, 4, true), new BufferAttribute(c.ink, 4, false)];
  for (const [key, index] of cells) {
    const g = new BufferGeometry();
    g.setAttribute('position', cp);
    g.setAttribute('normal', cn);
    g.setAttribute('aInk', ci);
    g.setIndex(new BufferAttribute(new Uint32Array(index), 1));
    g.boundingBox = new Box3();
    for (const i of index) g.boundingBox.expandByPoint(at.fromBufferAttribute(cp, i));
    g.boundingSphere = g.boundingBox!.getBoundingSphere(new Sphere());
    const mesh = new Mesh(g, material);
    mesh.name = `streets:flat:curbs:${key}`;
    mesh.receiveShadow = true;
    mesh.matrixAutoUpdate = false;
    mesh.renderOrder = 1;
    group.add(mesh);
    parts.push({ mesh, box: g.boundingBox!, detail: 0, end: index.length });
  }
  bytes += c.positions.byteLength + c.normals.byteLength + c.ink.byteLength + c.indices.byteLength;
  group.matrixAutoUpdate = false;
  return {
    group,
    stats: { shapes: shapes.length, triangles: laid.triangles + c.indices.length / 3, bytes, buildMs: Math.round(spent) },
    update(eye) {
      for (const p of parts) {
        const d = p.box.distanceToPoint(eye);
        p.mesh.visible = d < paintReach(eye.y - p.box.min.y);
        const start = d > DETAIL ? p.detail : 0;
        const range = p.mesh.geometry.drawRange;
        if (range.start !== start) p.mesh.geometry.setDrawRange(start, p.end - start);
      }
    },
    dispose() {
      group.removeFromParent();
      for (const p of parts) p.mesh.geometry.dispose();
      material.dispose();
    },
  };
}

/** The middle of every school yard on the map: crosswalks near a school for children are yellow. */
function schools(areas: AreaFeature[]): [number, number][] {
  return areas
    .filter((a) => a.kind === 'school_grounds' || a.kind === 'schoolyard')
    .map((a) => {
      const r = a.polygon.outer;
      return [r.reduce((n, p) => n + p[0], 0) / r.length, r.reduce((n, p) => n + p[1], 0) / r.length];
    });
}
