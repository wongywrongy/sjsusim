/**
 * Buildings with windows, trees and ground for the dusk. Stand-ins: the facade kit and the nature track replace them.
 *
 * Every wall carries its own bay count and floor count, so windows are drawn in the shader and cost no geometry. Which
 * of them burn is one number per building (`wake`, 0..1) in a small texture: windows come on from the bottom up.
 */
import { BufferAttribute, BufferGeometry, Color, ConeGeometry, CylinderGeometry, DataTexture, DoubleSide, DynamicDrawUsage, FloatType, Group, IcosahedronGeometry, InstancedMesh, Matrix4, Mesh, MeshLambertMaterial, type MeshStandardMaterial, PlaneGeometry, Quaternion, RGBAFormat, Vector3 } from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { BuildingEntry, GameSystem, TreeRecord } from '../../../shared/types';
import { addEntry, placeholderMaterial } from '../../../src/app/buildings';
import { type AppContext, PLACEHOLDER } from '../../../src/app/context';
import { MeshBuilder } from '../../../src/app/extrude';
import type { Field } from '../core/campus';
import { dress } from './look';

const TILE = 192;
const GARAGES = new Set(['w25774762', 'w25774765']);

/** Slots of the wake texture. 0 = the city around campus, 1 = Tower Hall, 2 = campus buildings without lamps, 3.. = blocks. */
export const SLOT = { city: 0, tower: 1, rest: 2, blocks: 3 };

export class Wake {
  readonly data: Float32Array;
  readonly texture: DataTexture;
  constructor(blocks: number) {
    this.data = new Float32Array((SLOT.blocks + blocks) * 4);
    this.texture = new DataTexture(this.data, SLOT.blocks + blocks, 1, RGBAFormat, FloatType);
    this.set(SLOT.city, 0.62);
  }
  /** `flash` = a short surge of light when a building comes on. `all` = 1 leaves no window dark. */
  set(slot: number, wake: number, flash = 0, all = 0): void {
    const d = this.data;
    const i = slot * 4;
    if (d[i] === wake && d[i + 1] === flash && d[i + 2] === all) return;
    d[i] = wake;
    d[i + 1] = flash;
    d[i + 2] = all;
    this.texture.needsUpdate = true;
  }
}

const WINDOWS = {
  key: 'windows',
  vertexHead: 'attribute vec4 aWall; attribute vec4 aHome; varying vec4 vWall; varying vec4 vHome;',
  vertexBody: 'vWall = aWall; vHome = aHome;',
  fragmentHead: 'uniform sampler2D wakeOf; varying vec4 vWall; varying vec4 vHome;',
  fragmentBody: /* glsl */ `
  if (vWall.y > 0.0) {
    // Plaster: a little weather, and a line at every floor.
    vec2 on2 = vec2(vWall.x + vHome.w * 40.0, vDusk.y);
    diffuseColor.rgb *= 0.90 + 0.13 * dNoise(on2 * vec2(0.45, 0.22)) + 0.07 * dNoise(on2 * 5.0);
  }
  if (vWall.y > 1.8) {
    // vWall: meters along the wall, wall length, garage, ground height. vHome: base y, top y, slot, seed.
    float tall = vHome.y - vHome.x;
    float seed = vHome.w;
    vec4 st = texelFetch(wakeOf, ivec2(int(vHome.z + 0.5), 0), 0);
    float floorH = 3.6 + 0.5 * fract(seed * 7.0);
    float floors = max(1.0, floor(tall / floorH + 0.25));
    floorH = tall / floors;
    float bays = max(1.0, floor(vWall.y / (2.6 + 1.3 * seed)));
    float bayW = vWall.y / bays;
    vec2 g = vec2(vWall.x / bayW, (vDusk.y - vHome.x) / floorH);
    vec2 id = floor(g);
    vec2 f = g - id;
    vec2 aa = max(fwidth(g), vec2(1e-4));
    float blur = clamp(max(aa.x, aa.y) * 1.5 - 0.35, 0.0, 1.0);
    vec2 half2 = vWall.z > 0.5 ? vec2(0.5, 0.24) : vec2(0.27 + 0.1 * fract(seed * 13.0), 0.27);
    vec2 q = abs(f - vec2(0.5, 0.55)) - half2;
    float win = clamp(0.5 - q.x / aa.x, 0.0, 1.0) * clamp(0.5 - q.y / aa.y, 0.0, 1.0);
    if (vWall.z > 0.5) win = clamp(0.5 - q.y / aa.y, 0.0, 1.0);
    win = mix(win, 4.0 * half2.x * half2.y, blur);
    // Two windows share a room, so they come on together.
    float pair = bays > 2.5 ? 2.0 : 1.0;
    vec2 room = vec2(floor(id.x / pair), id.y);
    vec2 salt = room + vec2(floor(seed * 911.0) + floor(vWall.y * 3.0), floor(seed * 577.0));
    float n1 = dHash(salt);
    float n2 = dHash(salt + 41.0);
    float n3 = dHash(salt + 97.0);
    float turn = 0.70 * (id.y + 0.5) / floors + 0.30 * n1;
    float on = smoothstep(turn - 0.02, turn + 0.02, st.r * 1.04) * step(n2, max(st.b, vWall.z > 0.5 ? 1.0 : 0.78));
    on = mix(on, clamp(st.r, 0.0, 1.0) * 0.7, blur * 0.7);
    // A burning lamp wakes the windows around it at once, low ones first: the light field at the foot of the window.
    vec2 foot = vDusk.xz - vec2(duskN.z, -duskN.x) * (f.x - 0.5) * bayW + duskN.xz * 0.9;
    float lit = texture2D(dLight, (foot - dBox.xy) * dBox.zw).z;
    float need = 0.10 + 0.13 * id.y + 0.12 * n1;
    on = max(on, smoothstep(need, need + 0.05, lit) * step(n2, 0.90) * step(0.5, 1.0 - vWall.z));
    vec3 warm = mix(vec3(1.0, 0.50, 0.17), vec3(1.0, 0.72, 0.39), n3);
    warm = mix(warm, vec3(0.48, 0.62, 0.80), step(0.94, n3) * (1.0 - st.b));
    float inside = 0.62;
    float frame = 0.0;
    vec3 look = normalize(vDusk - cameraPosition);
    if (vWall.z > 0.5) {
      warm = vec3(0.92, 0.80, 0.62) * 0.24;
    } else if (blur < 0.95) {
      // The room behind the glass: follow the eye to the wall, floor or ceiling it would hit.
      vec3 size = vec3(bayW * pair, floorH, 4.2 + 3.0 * n2);
      vec3 o = vec3((mod(id.x, pair) + f.x) * bayW, f.y * floorH, 0.0);
      vec3 d = vec3(dot(look.xz, vec2(duskN.z, -duskN.x)), look.y, max(0.02, -dot(look, duskN)));
      d.xy += vec2(1e-4);
      vec3 far = (vec3(d.x > 0.0 ? size.x : 0.0, d.y > 0.0 ? size.y : 0.0, size.z) - o) / d;
      float t = min(far.x, min(far.y, far.z));
      vec3 hit = o + d * t;
      float deep = hit.z / size.z;
      float seen;
      if (t == far.z) {
        // Back wall: a door, some shelves.
        vec2 b = vec2(hit.x / size.x, hit.y / size.y);
        float shelf = step(0.5, dHash(floor(vec2(b.x * 5.0, b.y * 6.0)) + salt)) * step(0.42, n1);
        float door = step(abs(b.x - 0.25 - 0.5 * n3), 0.10) * step(b.y, 0.72);
        seen = 0.62 - 0.22 * shelf - 0.30 * door + 0.16 * b.y;
      } else if (t == far.y) {
        vec2 c = abs(fract(vec2(hit.x / 1.6, hit.z / 2.1)) - 0.5);
        seen = d.y > 0.0 ? 0.52 + 1.5 * step(c.x, 0.30) * step(c.y, 0.13) : 0.24;
      } else seen = 0.44;
      seen *= 1.0 - 0.45 * deep;
      // Some have the blinds down.
      float drop = dHash(id + salt * 3.0);
      float wy = (f.y - 0.55) / half2.y * 0.5 + 0.5;
      float blind = step(drop, 0.42) * step(1.0 - (0.35 + 1.5 * drop), wy);
      seen = mix(seen, 0.40 + 0.10 * step(0.5, fract(f.y * floorH * 9.0)) * (1.0 - blur), blind);
      // Frame and mullions, dark against the light.
      vec2 m = f * vec2(bayW, floorH);
      vec2 w = vec2(half2.x * bayW, half2.y * floorH);
      vec2 e = abs(m - vec2(0.5 * bayW, 0.55 * floorH));
      vec2 pw = aa * vec2(bayW, floorH);
      float bar = max(1.0 - smoothstep(0.028, 0.028 + pw.x, e.x), 1.0 - smoothstep(0.022, 0.022 + pw.y, abs(m.y - (0.55 + 0.36 * half2.y) * floorH)));
      bar = max(bar, smoothstep(-0.055 - pw.x, -0.055, e.x - w.x));
      bar = max(bar, smoothstep(-0.055 - pw.y, -0.055, e.y - w.y));
      inside = mix(seen * (1.0 - 0.86 * bar), 0.52, blur);
      inside *= 0.85 + 0.4 * n1;
      frame = bar * (1.0 - blur);
    }
    // From afar a window is a point of light, not a room.
    inside *= mix(1.0, 2.3, smoothstep(50.0, 220.0, length(vDusk - cameraPosition)));
    // Dark glass still mirrors the evening.
    vec3 mirror = duskSky(normalize(reflect(look, duskN) + vec3(0.0, 0.12, 0.0)));
    float graze = 0.16 + 0.84 * pow(max(0.0, 1.0 - abs(dot(look, duskN))), 4.0);
    diffuseColor.rgb = mix(diffuseColor.rgb, mix(vec3(0.018, 0.021, 0.028), vec3(0.085, 0.08, 0.075), frame), win);
    totalEmissiveRadiance += win * (mirror * graze * (1.0 - 0.8 * on) * (1.0 - frame) * 0.85 + warm * inside * on * (1.0 + 1.6 * st.g));
    // A little of it spills on the wall around the window, and a sill catches it.
    float spill = exp(-length(max(q, 0.0) * vec2(bayW, floorH)) * 3.2) * (1.0 - win) * on * (1.0 - blur);
    totalEmissiveRadiance += diffuseColor.rgb * warm * spill * 0.30;
    float line = 1.0 - smoothstep(0.03, 0.03 + aa.y * floorH, abs(f.y * floorH - 0.12));
    diffuseColor.rgb *= 1.0 - 0.22 * line * (1.0 - blur) * step(0.5, id.y);
  }`,
};

/** Extruded footprints, like the shell's stand-ins, plus what the windows need to know. */
export function createCity(field: Field, wake: Wake): GameSystem {
  return {
    id: 'buildings-dusk',
    init(ctx) {
      const app = ctx as AppContext;
      const slotOf = new Map<string, number>();
      field.blocks.forEach((b, i) => b.ids.forEach((id) => (b.quarter || !slotOf.has(id)) && slotOf.set(id, SLOT.blocks + i)));
      slotOf.set(field.tower.id, SLOT.tower);
      const material = dress(placeholderMaterial(), { ...WINDOWS, climb: 5.5, uniforms: { wakeOf: { value: wake.texture } } });
      const tiles = new Map<string, { b: MeshBuilder; wall: number[]; home: number[] }>();
      for (const e of app.manifest.buildings) {
        if (e.model?.path) continue;
        const key = `${Math.floor(e.anchor[0] / TILE)},${Math.floor(e.anchor[2] / TILE)}`;
        let t = tiles.get(key);
        if (!t) tiles.set(key, (t = { b: new MeshBuilder(), wall: [], home: [] }));
        const from = t.b.vertexCount;
        addEntry(t.b, e);
        describe(t, from, e, slotOf.get(e.id) ?? (e.campus ? SLOT.rest : SLOT.city));
      }
      const group = new Group();
      group.name = PLACEHOLDER.buildings;
      for (const t of tiles.values()) {
        if (t.b.triangleCount === 0) continue;
        const geo = new BufferGeometry();
        geo.setAttribute('position', new BufferAttribute(new Float32Array(t.b.positions), 3));
        geo.setAttribute('normal', new BufferAttribute(new Float32Array(t.b.normals), 3));
        geo.setAttribute('color', new BufferAttribute(new Float32Array(t.b.colors), 3));
        geo.setAttribute('aWall', new BufferAttribute(new Float32Array(t.wall), 4));
        geo.setAttribute('aHome', new BufferAttribute(new Float32Array(t.home), 4));
        geo.setIndex(new BufferAttribute(new Uint32Array(t.b.indices), 1));
        geo.computeBoundingSphere();
        const mesh = new Mesh(geo, material);
        mesh.matrixAutoUpdate = false;
        group.add(mesh);
      }
      ctx.scene.add(group);
    },
  };
}

function seedOf(id: string): number {
  let h = 2166136261;
  for (let i = 0; i < id.length; i++) h = Math.imul(h ^ id.charCodeAt(i), 16777619);
  return ((h >>> 0) % 9973) / 9973;
}

/** Walls come out of extrudePolygon as quads (a-low, b-low, b-high, a-high); caps have vertical normals. */
function describe(t: { b: MeshBuilder; wall: number[]; home: number[] }, from: number, e: BuildingEntry, slot: number): void {
  const { positions: p, normals: n } = t.b;
  const seed = seedOf(e.id);
  const garage = GARAGES.has(e.id) || e.kind === 'parking' ? 1 : 0;
  // Sheds, canopies and garden garages have no windows worth lighting.
  const plain = e.kind === 'garage' || e.kind === 'garages' || e.kind === 'roof' || e.height < 3.2;
  for (let v = from; v < t.b.vertexCount; ) {
    if (n[v * 3 + 1] === 0 && !plain) {
      const len = Math.hypot(p[(v + 1) * 3]! - p[v * 3]!, p[(v + 1) * 3 + 2]! - p[v * 3 + 2]!);
      const top = p[(v + 2) * 3 + 1]!;
      const low = Math.max(e.baseY, p[v * 3 + 1]!);
      for (const u of [0, len, len, 0]) {
        t.wall.push(u, len, garage, e.baseY);
        t.home.push(low, top, slot, seed);
      }
      v += 4;
    } else {
      t.wall.push(0, 0, 0, e.baseY);
      t.home.push(e.baseY, e.baseY + e.height, slot, seed);
      v++;
    }
  }
}

/** Paving joints and a little grain on the painted ground, laid out on the campus grid. They sell the speed. */
export function dressGround(material: MeshStandardMaterial): void {
  material.bumpMap = null;
  dress(material, {
    key: 'ground',
    fragmentBody: /* glsl */ `
    {
      float grey = min(diffuseColor.r, min(diffuseColor.g, diffuseColor.b));
      float paved = smoothstep(0.24, 0.34, grey);
      float green = clamp((diffuseColor.g - max(diffuseColor.r, diffuseColor.b)) * 9.0, 0.0, 1.0);
      vec2 g = mat2(0.5075, 0.8616, -0.8616, 0.5075) * vDusk.xz;
      float away = length(vDusk - cameraPosition);
      float fine = 1.0 - smoothstep(18.0, 55.0, away);
      vec2 tile = g / vec2(1.5, 1.5);
      vec2 jw = fwidth(tile) + 0.012;
      vec2 j = smoothstep(vec2(0.0), jw, abs(fract(tile) - 0.5) * 2.0 - (1.0 - 2.0 * jw));
      float joint = max(j.x, j.y);
      vec2 big = g / 6.0;
      vec2 bw = fwidth(big) + 0.008;
      vec2 k = smoothstep(vec2(0.0), bw, abs(fract(big) - 0.5) * 2.0 - (1.0 - 2.0 * bw));
      float tone = dHash(floor(tile + 0.5)) * 0.13 + dHash(floor(big + 0.5) + 9.0) * 0.14 - 0.12;
      diffuseColor.rgb *= 1.0 + paved * (tone - joint * 0.26 - max(k.x, k.y) * 0.22) * mix(0.35, 1.0, fine);
      float blades = dNoise(vDusk.xz * 9.0) * 0.5 + dNoise(vDusk.xz * 2.1) * 0.5;
      diffuseColor.rgb *= 1.0 + green * (blades - 0.5) * 0.75 * mix(0.3, 1.0, fine);
      float grit = dNoise(vDusk.xz * 14.0) - 0.5;
      diffuseColor.rgb *= 1.0 + (1.0 - green) * grit * 0.16 * fine;
      // Asphalt is dark but holds a little of the evening sky, so a street never reads as a hole in the ground.
      float road = (1.0 - smoothstep(0.10, 0.16, grey)) * (1.0 - green);
      vec3 toEye = normalize(cameraPosition - vDusk);
      vec3 sheen = duskSky(normalize(vec3(-toEye.x, max(0.06, toEye.y), -toEye.z)));
      diffuseColor.rgb = mix(diffuseColor.rgb, max(diffuseColor.rgb, vec3(0.088, 0.087, 0.096)), road);
      totalEmissiveRadiance += road * sheen * (0.030 + 0.30 * pow(max(0.0, 1.0 - toEye.y), 5.0)) * (0.8 + 0.4 * dNoise(vDusk.xz * 0.35));
    }`,
  });
}

// ---------- trees ----------

function paint(g: BufferGeometry, c: Color): BufferGeometry {
  const n = g.getAttribute('position').count;
  const a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) a.set([c.r, c.g, c.b], i * 3);
  g.setAttribute('color', new BufferAttribute(a, 3));
  g.deleteAttribute('uv');
  return g.index ? g.toNonIndexed() : g;
}

/** Unit trees: 1 m tall, crown radius 1 m, scaled per tree. */
function broadleaf(): BufferGeometry {
  const parts: BufferGeometry[] = [paint(new CylinderGeometry(0.045, 0.075, 0.5, 5, 1, true).translate(0, 0.25, 0), new Color(0.16, 0.12, 0.09))];
  for (const [x, y, z, r, h] of [[0.02, 0.74, 0, 0.72, 0.25], [0.42, 0.57, 0.3, 0.56, 0.2], [-0.42, 0.6, -0.16, 0.58, 0.21], [-0.02, 0.55, -0.46, 0.5, 0.18]] as const) {
    const g = new IcosahedronGeometry(1, 1);
    const p = g.getAttribute('position');
    const n = g.getAttribute('normal');
    for (let i = 0; i < p.count; i++) {
      const [px, py, pz] = [p.getX(i), p.getY(i), p.getZ(i)];
      const s = 1 + 0.15 * Math.sin(px * 5.1 + py * 3.7 + x * 9) * Math.cos(pz * 4.3 + z * 5);
      p.setXYZ(i, px * s * r + x, py * s * h + y, pz * s * r + z);
      // Shaded like one soft volume, not like facets.
      const l = Math.hypot(px / r, py / h, pz / r);
      n.setXYZ(i, px / r / l, py / h / l, pz / r / l);
    }
    parts.push(paint(g, new Color(0.1, 0.17, 0.07)));
  }
  return mergeGeometries(parts)!;
}

function conifer(): BufferGeometry {
  const parts = [paint(new CylinderGeometry(0.03, 0.06, 0.3, 5, 1, true).translate(0, 0.12, 0), new Color(0.2, 0.12, 0.08))];
  for (const [y, r] of [[0.32, 1], [0.52, 0.75], [0.72, 0.5], [0.88, 0.27]] as const) parts.push(paint(new ConeGeometry(r, 0.34, 7, 1, true).translate(0, y, 0), new Color(0.06, 0.13, 0.07)));
  return mergeGeometries(parts)!;
}

function palm(): BufferGeometry {
  const parts = [paint(new CylinderGeometry(0.08, 0.13, 0.95, 5, 1, true).translate(0, 0.475, 0), new Color(0.24, 0.19, 0.14))];
  for (let k = 0; k < 9; k++) {
    const g = new PlaneGeometry(0.5, 1.15, 1, 3);
    const p = g.getAttribute('position');
    for (let i = 0; i < p.count; i++) {
      const out = p.getY(i) + 0.575;
      const w = p.getX(i) * (1 - Math.abs(out / 1.15 - 0.45) * 1.2);
      p.setXYZ(i, w, 0.95 + (0.075 * out - 0.1 * out * out) * 0.9, out);
    }
    g.rotateY((k / 9) * Math.PI * 2);
    g.computeVertexNormals();
    parts.push(paint(g, new Color(0.11, 0.17, 0.08)));
  }
  return mergeGeometries(parts)!;
}

function onRun(field: Field, x: number, z: number): boolean {
  return field.runs.some(({ line: r }) =>
    r.some(([bx, bz], i) => {
      if (i === 0) return false;
      const [ax, az] = r[i - 1]!;
      const [dx, dz] = [bx - ax, bz - az];
      const k = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
      return Math.hypot(x - ax - dx * k, z - az - dz * k) < 1.5;
    }),
  );
}

const PALMS = new Set(['palm_fan', 'palm_date']);
const CONES = new Set(['redwood', 'cypress', 'conifer', 'eucalyptus']);

/** Leaf material. `ragged` eats holes into the rim of a crown, so it reads as leaves against the sky and not as a ball. */
function leaves(ragged: boolean): MeshLambertMaterial {
  return dress(new MeshLambertMaterial({ vertexColors: true, side: DoubleSide }), {
    key: ragged ? 'leaves' : 'fronds',
    climb: 9,
    fragmentBody: /* glsl */ `
    {
      float rim = 1.0 - abs(dot(normalize(vDusk - cameraPosition), duskN));
      // Never between the camera and the rider: what comes too close dissolves.
      float close = length(vDusk - cameraPosition);
      if (close < 6.6 && fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) > smoothstep(4.4, 6.6, close)) discard;
      vec3 an = abs(duskN);
      vec2 lp = (an.y > 0.62 ? vDusk.xz : an.x > an.z ? vDusk.zy : vDusk.xy) * 2.4;
      float leaf = dNoise(lp * 1.7) * 0.55 + dNoise(lp * 5.6 + 3.0) * 0.45;
      ${ragged ? 'if (diffuseColor.g > diffuseColor.r * 1.05 && leaf < (rim * rim - 0.30) * (1.0 - smoothstep(60.0, 140.0, close))) discard;' : ''}
      diffuseColor.rgb *= 0.45 + 1.15 * leaf;
    }`,
  });
}

export function createTrees(field: Field): GameSystem {
  return {
    id: 'trees-dusk',
    async init(ctx) {
      const app = ctx as AppContext;
      if (!app.assets.has('data/trees.json')) return;
      const all = await app.assets.json<TreeRecord[]>('data/trees.json');
      // Only where the game is played: every tree near some lamp.
      // Trunks have no walls yet, so none may stand where people ride.
      const near = all.filter((t) => field.lamps.some((l) => Math.abs(l.x - t.x) < 62 && Math.abs(l.z - t.z) < 62) && app.world.collision.solidAt(t.x, t.z) === null && !onRun(field, t.x, t.z));
      const kinds = [
        { geo: broadleaf(), material: leaves(true), list: near.filter((t) => !PALMS.has(t.species ?? '') && !CONES.has(t.species ?? '')) },
        { geo: conifer(), material: leaves(true), list: near.filter((t) => CONES.has(t.species ?? '')) },
        { geo: palm(), material: leaves(false), list: near.filter((t) => PALMS.has(t.species ?? '')) },
      ];
      const m = new Matrix4();
      const q = new Quaternion();
      const up = new Vector3(0, 1, 0);
      const tint = new Color();
      // One instanced mesh per kind and per piece of campus, so what is off screen is skipped.
      const pieces = kinds.flatMap(({ geo, material, list }) => {
        const cells = new Map<string, TreeRecord[]>();
        for (const t of list) {
          const key = `${Math.floor(t.x / 170)},${Math.floor(t.z / 170)}`;
          const cell = cells.get(key);
          if (cell) cell.push(t);
          else cells.set(key, [t]);
        }
        return [...cells.values()].map((cell) => ({ geo, material, list: cell }));
      });
      for (const { geo, material, list } of pieces) {
        const mesh = new InstancedMesh(geo, material, list.length);
        list.forEach((t, i) => {
          const spin = ((t.x * 12.9898 + t.z * 78.233) % 6.283) * 1.7;
          const tall = Math.min(34, t.height);
          const wide = Math.max(0.9, Math.min(8, t.crownRadius));
          m.compose(new Vector3(t.x, app.groundAt(t.x, t.z) - 0.05, t.z), q.setFromAxisAngle(up, spin), new Vector3(wide, tall, wide));
          mesh.setMatrixAt(i, m);
          const v = 0.8 + 0.4 * Math.abs(Math.sin(t.x * 3.1 + t.z));
          mesh.setColorAt(i, tint.setRGB(v, v * (0.92 + 0.1 * Math.sin(t.z)), v * 0.9));
        });
        mesh.instanceMatrix.setUsage(DynamicDrawUsage);
        mesh.name = 'dusk:trees';
        mesh.computeBoundingSphere();
        ctx.scene.add(mesh);
      }
    },
  };
}
