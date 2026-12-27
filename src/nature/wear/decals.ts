/**
 * Marks and litter on the corner's paving: drains, covers, stains, gum, twigs, leaves. One mesh, one draw, laid on the drawn ground.
 * Where they lie is data (pipeline/wear/scatter.py), what they look like is the shared sheet (pipeline/wear/decals.py, atlas.json).
 */
import { BufferAttribute, BufferGeometry, Mesh, MeshStandardMaterial, Vector2, type Texture } from 'three';
import atlas from './atlas.json';

/** decals.json: one entry of every column is one decal. Centimeters, degrees, percent. */
export interface DecalList {
  kinds: string[];
  kind: number[];
  x: number[];
  z: number[];
  turn: number[];
  size: number[];
  tone: number[];
  alpha: number[];
}

const ITEMS = atlas.items as unknown as Record<string, [number, number, number, number, number]>;
/** Longer pieces are bent over the ground in steps of this many meters. */
const BEND = 0.45;
/** A corner of a decal this far off the slope under its middle lies past a wall and stays on the slope. Past a drop it would hang in the air, so that decal is left out. Meters. */
const BREAK = 0.03;
/** They fade out between these distances from the eye, in meters. */
export const SEEN = [36, 47] as const;
/** Meters over the ground. The depth offset does the rest. */
const LIFT = 0.003;

export function decalGeometry(list: DecalList, heightAt: (x: number, z: number) => number): BufferGeometry {
  const pos: number[] = [];
  const nrm: number[] = [];
  const uv: number[] = [];
  const col: number[] = [];
  const idx: number[] = [];
  for (let i = 0; i < list.kind.length; i++) {
    const name = list.kinds[list.kind[i]!]!;
    const item = ITEMS[name];
    if (!item) continue;
    const [cx, cy, cw, ch, width] = item;
    const w = (width * list.size[i]!) / 100;
    const d = (w * ch) / cw;
    const x = list.x[i]! / 100;
    const z = list.z[i]! / 100;
    const a = (list.turn[i]! * Math.PI) / 180;
    const [c, s] = [Math.cos(a), Math.sin(a)];
    const nu = Math.max(1, Math.ceil(w / BEND));
    const nv = Math.max(1, Math.ceil(d / BEND));
    const e = Math.min(0.1, d / 2);
    // the slope under it, for the light
    let nx = (heightAt(x - e, z) - heightAt(x + e, z)) / (2 * e);
    let nz = (heightAt(x, z - e) - heightAt(x, z + e)) / (2 * e);
    if (Math.hypot(nx, nz) > 0.3) nx = nz = 0;
    const l = Math.hypot(nx, 1, nz);
    const y = heightAt(x, z);
    // a dry leaf curls: one end stands up a few millimeters
    const curl = name.startsWith('leaf') || name === 'cup' ? 0.1 * w : 0;
    const first = pos.length / 3;
    let hangs = false;
    for (let v = 0; v <= nv; v++) {
      for (let u = 0; u <= nu; u++) {
        const p = (u / nu - 0.5) * w;
        const q = (v / nv - 0.5) * d;
        const px = x + p * c + q * s;
        const pz = z - p * s + q * c;
        const slope = y - nx * (px - x) - nz * (pz - z);
        const h = heightAt(px, pz);
        if (h < slope - BREAK) hangs = true;
        pos.push(px, (Math.abs(h - slope) > BREAK ? slope : h) + LIFT + curl * (u / nu), pz);
        nrm.push(nx / l, 1 / l, nz / l);
        uv.push((cx + (cw * u) / nu) / atlas.cells, (cy + (ch * v) / nv) / atlas.cells);
        const t = list.tone[i]! / 100;
        col.push(t, t, t, list.alpha[i]! / 100);
      }
    }
    if (hangs) {
      pos.length = nrm.length = first * 3;
      uv.length = first * 2;
      col.length = first * 4;
      continue;
    }
    for (let v = 0; v < nv; v++) {
      for (let u = 0; u < nu; u++) {
        const k = first + v * (nu + 1) + u;
        idx.push(k, k + nu + 1, k + 1, k + 1, k + nu + 1, k + nu + 2);
      }
    }
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  g.setAttribute('normal', new BufferAttribute(new Float32Array(nrm), 3));
  g.setAttribute('uv', new BufferAttribute(new Float32Array(uv), 2));
  g.setAttribute('color', new BufferAttribute(new Float32Array(col), 4));
  g.setIndex(pos.length / 3 > 65535 ? new BufferAttribute(new Uint32Array(idx), 1) : new BufferAttribute(new Uint16Array(idx), 1));
  g.computeBoundingSphere();
  return g;
}

/** `nrm`: normal x, normal y (up in the picture), roughness, metalness. */
export function createDecals(geometry: BufferGeometry, color: Texture, nrm: Texture): Mesh<BufferGeometry, MeshStandardMaterial> {
  const m = new MeshStandardMaterial({ map: color, normalMap: nrm, normalScale: new Vector2(1, -1), roughness: 1, metalness: 1, vertexColors: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -6 });
  m.name = 'nature:wear-decals';
  m.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader
      // small things leave the picture before their mesh ends (marks.ts)
      .replace('#include <map_fragment>', `#include <map_fragment>\ndiffuseColor.a *= 1.0 - smoothstep( ${SEEN[0].toFixed(1)}, ${SEEN[1].toFixed(1)}, length( vViewPosition ) );\nif ( diffuseColor.a < 0.004 ) discard;`)
      .replace('#include <roughnessmap_fragment>', 'vec4 wearN = texture2D( normalMap, vNormalMapUv );\nfloat roughnessFactor = wearN.b;')
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = wearN.a;')
      .replace('#include <normal_fragment_maps>', 'vec2 wearXy = ( wearN.rg * 2.0 - 1.0 ) * normalScale;\nnormal = normalize( tbn * vec3( wearXy, sqrt( max( 0.05, 1.0 - dot( wearXy, wearXy ) ) ) ) );');
  };
  const mesh = new Mesh(geometry, m);
  mesh.name = 'nature:wear-decals';
  mesh.receiveShadow = true;
  mesh.renderOrder = 1;
  mesh.matrixAutoUpdate = false;
  return mesh;
}
