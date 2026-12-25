/**
 * The ground outside the campus terrain: one mesh, one material.
 *
 * Far away the colour map says it all (aerial imagery with the streets painted in). Closer, a second texture holds the
 * distance to the nearest street edge, from which the shader draws carriageway, curb and sidewalk with sharp edges at
 * any distance, and the soft shade under trees and along walls. It is computed here, so it costs no download.
 *
 * The mesh starts exactly at the edge of the terrain grid, with a fine edge that follows that grid's last row, so the
 * two grounds meet without overlapping.
 */
import {
  BufferAttribute,
  BufferGeometry,
  ClampToEdgeWrapping,
  DataTexture,
  LinearFilter,
  LinearMipmapLinearFilter,
  Mesh,
  MeshLambertMaterial,
  RGFormat,
  type Texture,
  UnsignedByteType,
  Vector2,
  Vector4,
} from 'three';
import { awayFrom } from './city';
import type { BackdropData, Rect, Warp } from './data';
import { CANOPY, DEPTH_CLAMP, HASH, addHaze, hook } from './shader';
import type { Surface } from './surface';

/** Distances are stored from -RANGE (on the street) to +RANGE meters. */
const RANGE = 8;
/** How far the closing strip hangs down at the edge, where the other ground's streets lie 14 cm lower. */
const LIP = 0.6;

const warp = ([world, uv]: Warp, v: number): number => {
  for (let i = 0; i + 1 < world.length; i++) {
    if (v <= world[i + 1]! || i + 2 === world.length) return uv[i]! + ((v - world[i]!) / (world[i + 1]! - world[i]!)) * (uv[i + 1]! - uv[i]!);
  }
  return 1;
};

/** Two bytes per pixel: signed distance to the street edges, and how much light trees and walls leave. */
export function streetField(data: BackdropData, rect: Rect, cell: number): { data: Uint8Array; width: number; height: number } {
  const width = Math.ceil((rect.maxX - rect.minX) / cell);
  const height = Math.ceil((rect.maxZ - rect.minZ) / cell);
  const dist = new Float32Array(width * height).fill(RANGE);
  const light = new Float32Array(width * height).fill(1);

  /** Visit pixels within `reach` of a line: distance in meters. */
  const nearLine = (ax: number, az: number, bx: number, bz: number, reach: number, visit: (k: number, d: number) => void): void => {
    const dx = bx - ax;
    const dz = bz - az;
    const ll = dx * dx + dz * dz || 1;
    const x0 = Math.max(0, Math.floor((Math.min(ax, bx) - reach - rect.minX) / cell));
    const x1 = Math.min(width - 1, Math.ceil((Math.max(ax, bx) + reach - rect.minX) / cell));
    const z0 = Math.max(0, Math.floor((Math.min(az, bz) - reach - rect.minZ) / cell));
    const z1 = Math.min(height - 1, Math.ceil((Math.max(az, bz) + reach - rect.minZ) / cell));
    for (let iz = z0; iz <= z1; iz++) {
      const pz = rect.minZ + (iz + 0.5) * cell - az;
      for (let ix = x0; ix <= x1; ix++) {
        const px = rect.minX + (ix + 0.5) * cell - ax;
        let t = (px * dx + pz * dz) / ll;
        t = t < 0 ? 0 : t > 1 ? 1 : t;
        visit(iz * width + ix, Math.hypot(px - t * dx, pz - t * dz));
      }
    }
  };

  for (const s of data.streets) {
    const half = s.width / 2;
    for (let i = 0; i + 3 < s.points.length; i += 2) {
      nearLine(s.points[i]!, s.points[i + 1]!, s.points[i + 2]!, s.points[i + 3]!, half + RANGE, (k, d) => {
        if (d - half < dist[k]!) dist[k] = d - half;
      });
    }
  }
  const wall = (ax: number, az: number, bx: number, bz: number): void =>
    nearLine(ax, az, bx, bz, 4.5, (k, d) => {
      const v = 1 - 0.42 * Math.exp(-d / 1.5);
      if (v < light[k]!) light[k] = v;
    });
  for (const b of data.boxes) {
    if (awayFrom(rect, b.x, b.z) > 0) continue;
    const c = Math.cos(b.angle);
    const s = Math.sin(b.angle);
    const at = (u: number, v: number): [number, number] => [b.x + c * u - s * v, b.z + s * u + c * v];
    const q = [at(-b.halfL, b.halfW), at(b.halfL, b.halfW), at(b.halfL, -b.halfW), at(-b.halfL, -b.halfW)];
    for (let i = 0; i < 4; i++) wall(...q[i]!, ...q[(i + 1) % 4]!);
  }
  for (const o of data.outlines) {
    if (o.bottom > 0 || awayFrom(rect, o.ring[0]!, o.ring[1]!) > 0) continue;
    for (let i = 0; i < o.ring.length; i += 2) {
      const j = (i + 2) % o.ring.length;
      wall(o.ring[i]!, o.ring[i + 1]!, o.ring[j]!, o.ring[j + 1]!);
    }
  }
  const { view, count } = data.trees;
  for (let i = 0; i < count; i++) {
    const x = view.getInt16(i * 8, true) / 10;
    const z = view.getInt16(i * 8 + 2, true) / 10;
    if (awayFrom(rect, x, z) > 0) continue;
    const r = view.getUint8(i * 8 + 5) * 0.05;
    nearLine(x, z, x, z, r * 1.35, (k, d) => {
      const t = Math.min(1, d / (r * 1.35));
      light[k]! *= 1 - 0.46 * (1 - t * t) * (1 - t * t);
    });
  }

  const out = new Uint8Array(dist.length * 2);
  for (let i = 0; i < dist.length; i++) {
    out[i * 2] = Math.round((Math.max(-1, Math.min(1, dist[i]! / RANGE)) * 0.5 + 0.5) * 255);
    out[i * 2 + 1] = Math.round(Math.max(0.2, light[i]!) * 255);
  }
  return { data: out, width, height };
}

export interface GroundParts {
  mesh: Mesh<BufferGeometry, MeshLambertMaterial>;
  /** Painted lane lines near the edge, or null. */
  lines: Mesh<BufferGeometry, MeshLambertMaterial> | null;
  triangles: number;
  textureBytes: number;
}

export interface GroundOptions {
  /** Meters per pixel of the street texture, and how far it reaches past the campus terrain. */
  cell: number;
  reach: number;
  /** How closely the rim follows the campus terrain's edge, meters. */
  edge: number;
  anisotropy: number;
  lineReach: number;
  shadows: boolean;
  /** The light track's haze (shader.ts) instead of scene.fog. */
  panorama: boolean;
  uNight: { value: number };
  /** Drawing buffer size in pixels, for lines that never get thinner than one. */
  viewport: { value: Vector2 };
}

export function buildGround(data: BackdropData, surface: Surface, map: Texture, o: GroundOptions): GroundParts {
  const { meta } = data;
  const geometry = groundMesh(surface, meta.map, o.edge);

  const near = meta.streetsNear - 10;
  const { open } = surface;
  const r: Rect = {
    minX: Math.max(meta.inner[0] - near, open.minX - o.reach),
    minZ: Math.max(meta.inner[1] - near, open.minZ - o.reach),
    maxX: Math.min(meta.inner[2] + near, open.maxX + o.reach),
    maxZ: Math.min(meta.inner[3] + near, open.maxZ + o.reach),
  };
  const field = streetField(data, r, o.cell);
  const streets = new DataTexture(field.data, field.width, field.height, RGFormat, UnsignedByteType);
  streets.name = 'backdrop:streets';
  streets.minFilter = LinearMipmapLinearFilter;
  streets.magFilter = LinearFilter;
  streets.wrapS = streets.wrapT = ClampToEdgeWrapping;
  streets.generateMipmaps = true;
  streets.anisotropy = o.anisotropy;
  streets.unpackAlignment = 1;
  streets.needsUpdate = true;
  map.anisotropy = o.anisotropy;

  const material = new MeshLambertMaterial({ map, fog: !o.panorama });
  material.name = 'backdrop:ground';
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uStreets = { value: streets };
    shader.uniforms.uStreetRect = { value: new Vector4(r.minX, r.minZ, 1 / (field.width * o.cell), 1 / (field.height * o.cell)) };
    shader.uniforms.uOpen = { value: new Vector4(open.minX, open.minZ, open.maxX, open.maxZ) };
    shader.uniforms.uNight = o.uNight;
    shader.vertexShader = hook(shader.vertexShader, 'common', 'varying vec3 vPlace;');
    shader.vertexShader = hook(shader.vertexShader, 'project_vertex', `vPlace = position;\n${DEPTH_CLAMP}`);
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'common',
      `varying vec3 vPlace;\nuniform sampler2D uStreets;\nuniform vec4 uStreetRect;\nuniform vec4 uOpen;\nuniform float uNight;\nvec3 bdEye;\nfloat bdCover;\nvec3 bdLamp;\n${HASH}\n${CANOPY}`,
    );
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'map_fragment',
      /* glsl */ `
      {
        vec2 p = vPlace.xz;
        bdEye = cameraPosition - vPlace;
        float dist = length(bdEye);
        bdEye /= max(dist, 1e-3);
        bdLamp = vec3(0.0);
        float grain = max(fwidth(p.x), fwidth(p.y));
        float soft = clamp(1.0 - grain * 0.12, 0.0, 1.0);
        float fine = bdNoise(p * 1.7) * 0.5 + bdNoise(p * 0.31) * 0.5;
        vec3 broad = texture2D(map, vMapUv, 4.0).rgb;
        // Yards and lots: the picture is a blur from close by, so give it the texture of dry grass, soil and gravel.
        vec3 ground = diffuseColor.rgb * mix(1.0, 0.74 + 0.52 * fine, soft);
        ground *= mix(1.0, 0.86 + 0.28 * bdNoise(p * 0.085 + 7.0), clamp(1.6 - grain * 0.1, 0.0, 1.0));
        float away = length(max(max(uOpen.xy - p, p - uOpen.zw), 0.0));
        // Next to the campus terrain, yards take the colour they have there. Paved lots keep their own.
        float yard = (1.0 - smoothstep(20.0, 170.0, away)) * (1.0 - smoothstep(0.13, 0.21, dot(broad, vec3(0.2126, 0.7152, 0.0722))));
        ground = mix(ground, vec3(0.15, 0.15, 0.062) * (0.72 + 0.56 * fine), yard);
        float lit = 0.07;
        vec2 at = (p - uStreetRect.xy) * uStreetRect.zw;
        vec2 rim = min(at, 1.0 - at);
        float inside = smoothstep(0.0, 0.04, min(rim.x, rim.y));
        if (inside > 0.0) {
          vec2 field = texture2D(uStreets, at).rg;
          float d = (field.r - 0.5) * ${(RANGE * 2).toFixed(1)};
          float w = max(fwidth(d), 0.03) * 0.75;
          // Colours follow LOOKS in src/nature/ground/surfaces.ts.
          vec3 walk = vec3(0.32, 0.31, 0.285) * (0.93 + 0.14 * fine);
          if (grain < 0.3 && d > -0.5 && d < 3.5) {
            // Joints across the walk. Streets here run along one of two directions.
            const vec2 A = vec2(0.857167, -0.515038), B = vec2(0.515038, 0.857167);
            vec2 turn = abs(vec2(texture2D(uStreets, at + A * 1.5 * uStreetRect.zw).r, texture2D(uStreets, at + B * 1.5 * uStreetRect.zw).r) - field.r);
            float s = dot(p, turn.x < turn.y ? A : B) / 1.52;
            walk *= 1.0 - 0.3 * (1.0 - smoothstep(0.012, 0.03 + grain, abs(fract(s) - 0.5))) * (1.0 - smoothstep(0.1, 0.3, grain));
          }
          vec3 road = vec3(0.095, 0.095, 0.099) * (0.86 + 0.3 * bdNoise(p * 0.14) * soft + 0.12 * fine);
          // The campus terrain's asphalt mirrors some sky at low angles. And close by, stones show.
          float slope = 1.0 - abs(bdEye.y);
          road *= 1.0 + 0.34 * slope * slope * slope * (1.0 - smoothstep(60.0, 240.0, dist));
          if (grain < 0.12) road *= 1.0 + (1.0 - smoothstep(0.03, 0.12, grain)) * (0.16 * (bdNoise(p * 9.0) - 0.5) + 0.2 * (bdNoise(p * 41.0) - 0.5) + 0.3 * step(0.99, bdHash(floor(p * 33.0))));
          road *= mix(1.0, 0.82, smoothstep(-1.4, -0.1, d) * soft); // gutter
          float onWalk = smoothstep(-w, w, d) * (1.0 - smoothstep(2.9 - w, 2.9 + w, d));
          float onCurb = smoothstep(-0.02 - w, -0.02 + w, d) * (1.0 - smoothstep(0.17 - w, 0.17 + w, d));
          float onRoad = 1.0 - smoothstep(-w, w, d);
          vec3 c = mix(ground, walk, onWalk * 0.92);
          c = mix(c, vec3(0.42, 0.415, 0.39), onCurb);
          c = mix(c, road, onRoad);
          ground = mix(ground, c * field.g, inside);
          lit = mix(lit, 1.0 - smoothstep(-2.0, 13.0, d), inside);
        }
        diffuseColor.rgb = ground;
        // Street light: pools along the streets. Next to the light track's lamps they begin at an even, middling level.
        if (uNight > 0.02) bdLamp = ground * vec3(1.0, 0.82, 0.61) * uNight * lit * mix(0.16, 0.75 * smoothstep(0.3, 0.75, bdNoise(p * 0.055)), smoothstep(0.0, 60.0, away));
        vec4 canopy = bdCanopy(p, broad, bdEye, dist);
        bdCover = canopy.a;
        diffuseColor.rgb = mix(diffuseColor.rgb, canopy.rgb, canopy.a);
        bdLamp *= 1.0 - 0.85 * canopy.a;
      }
      `,
    );
    // Crowns seen from the side face the viewer more than the sky.
    shader.fragmentShader = hook(shader.fragmentShader, 'normal_fragment_begin', 'normal = normalize(mix(normal, normalize((viewMatrix * vec4(bdEye, 0.0)).xyz), 0.5 * bdCover));');
    shader.fragmentShader = hook(shader.fragmentShader, 'emissivemap_fragment', 'totalEmissiveRadiance += bdLamp;');
    addHaze(shader, o.panorama);
  };
  material.customProgramCacheKey = () => `backdrop:ground:${o.panorama}`;
  const mesh = new Mesh(geometry, material);
  mesh.name = 'backdrop:ground';
  mesh.receiveShadow = o.shadows;
  mesh.renderOrder = -800;
  mesh.frustumCulled = false;
  mesh.addEventListener('dispose', () => streets.dispose());

  const lines = buildLines(data, surface, o);
  const mapSize = (map.image as { width: number; height: number } | null) ?? { width: 0, height: 0 };
  return {
    mesh,
    lines,
    triangles: geometry.index!.count / 3,
    textureBytes: Math.round((mapSize.width * mapSize.height * 4 + field.data.length) * 1.333),
  };
}

type V3 = [number, number, number];

function groundMesh(surface: Surface, map: { x: Warp; z: Warp }, edge: number): BufferGeometry {
  const { xs, zs, y, open, rim } = surface;
  const nx = xs.length;
  const nz = zs.length;
  const pos: number[] = [];
  const uv: number[] = [];
  const nor: number[] = [];
  const idx: number[] = [];
  const height = (ix: number, iz: number) => y[Math.min(nz - 1, Math.max(0, iz)) * nx + Math.min(nx - 1, Math.max(0, ix))]!;
  const push = (x: number, h: number, z: number, n: V3): number => {
    pos.push(x, h, z);
    uv.push(warp(map.x, x), warp(map.z, z));
    nor.push(...n);
    return pos.length / 3 - 1;
  };
  const normalAt = (ix: number, iz: number): V3 => {
    const xa = Math.max(0, ix - 1);
    const xb = Math.min(nx - 1, ix + 1);
    const za = Math.max(0, iz - 1);
    const zb = Math.min(nz - 1, iz + 1);
    const gx = (height(xb, iz) - height(xa, iz)) / (xs[xb]! - xs[xa]!);
    const gz = (height(ix, zb) - height(ix, za)) / (zs[zb]! - zs[za]!);
    const l = Math.hypot(gx, 1, gz);
    return [-gx / l, 1 / l, -gz / l];
  };
  const id = new Int32Array(nx * nz).fill(-1);
  const vertex = (ix: number, iz: number): number => {
    const k = iz * nx + ix;
    if (id[k]! < 0) id[k] = push(xs[ix]!, y[k]!, zs[iz]!, normalAt(ix, iz));
    return id[k]!;
  };
  for (let iz = 0; iz + 1 < nz; iz++) {
    for (let ix = 0; ix + 1 < nx; ix++) {
      if (surface.isOpen(ix, iz)) continue;
      const a = vertex(ix, iz);
      const b = vertex(ix + 1, iz);
      const c = vertex(ix, iz + 1);
      const d = vertex(ix + 1, iz + 1);
      idx.push(a, c, b, b, c, d); // diagonal c-b, the same as Surface.at
    }
  }

  // The collar: on each side a row of fine vertices on the campus terrain's edge, stitched to the coarse grid lines.
  // Normals point straight up at the edge, so a street shades the same on both sides of it.
  const up: V3 = [0, 1, 0];
  const i0 = xs.indexOf(rim.minX);
  const i1 = xs.indexOf(rim.maxX);
  const j0 = zs.indexOf(rim.minZ);
  const j1 = zs.indexOf(rim.maxZ);
  const range = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, k) => from + k);
  const sides: { alongX: boolean; at: number; outer: [number, number][]; flip: boolean }[] = [
    { alongX: true, at: open.minZ, outer: range(i0, i1).map((i) => [i, j0]), flip: false },
    { alongX: true, at: open.maxZ, outer: range(i0, i1).map((i) => [i, j1]), flip: true },
    { alongX: false, at: open.minX, outer: range(j0, j1).map((j) => [i0, j]), flip: true },
    { alongX: false, at: open.maxX, outer: range(j0, j1).map((j) => [i1, j]), flip: false },
  ];
  for (const s of sides) {
    const from = s.alongX ? open.minX : open.minZ;
    const to = s.alongX ? open.maxX : open.maxZ;
    // The lip hides what is left between this edge and the campus terrain's own.
    const height = (t: number) => (s.alongX ? surface.at(t, s.at) : surface.at(s.at, t));
    const inner: { t: number; top: number; low: number }[] = [];
    for (const t of bends(height, from, to, 48, 3, edge)) {
      const x = s.alongX ? t : s.at;
      const z = s.alongX ? s.at : t;
      const h = surface.at(x, z);
      inner.push({ t, top: push(x, h, z, up), low: push(x, h - LIP, z, up) });
    }
    const outer = s.outer.map(([ix, iz]) => ({ t: s.alongX ? xs[ix]! : zs[iz]!, v: vertex(ix, iz) }));
    const tri = (a: number, b: number, c: number) => (s.flip ? idx.push(a, c, b) : idx.push(a, b, c));
    let a = 0;
    let b = 0;
    while (a + 1 < inner.length || b + 1 < outer.length) {
      // Move on along whichever row is behind.
      if (b + 1 >= outer.length || (a + 1 < inner.length && inner[a + 1]!.t <= outer[b + 1]!.t)) {
        tri(outer[b]!.v, inner[a]!.top, inner[a + 1]!.top);
        a++;
      } else {
        tri(outer[b]!.v, inner[a]!.top, outer[b + 1]!.v);
        b++;
      }
    }
    for (let k = 0; k + 1 < inner.length; k++) {
      const p = inner[k]!;
      const q = inner[k + 1]!;
      tri(p.top, p.low, q.top);
      tri(q.top, p.low, q.low);
    }
  }

  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  geometry.setAttribute('normal', new BufferAttribute(new Float32Array(nor), 3));
  geometry.setAttribute('uv', new BufferAttribute(new Float32Array(uv), 2));
  geometry.setIndex(pos.length / 3 < 65536 ? new BufferAttribute(new Uint16Array(idx), 1) : new BufferAttribute(new Uint32Array(idx), 1));
  return geometry;
}

/** The parts of a line, as start and end shares, that lie outside a rectangle. */
export function outside(r: Rect, ax: number, az: number, bx: number, bz: number): [number, number][] {
  let t0 = 0;
  let t1 = 1;
  for (const [p, q] of [[ax - bx, ax - r.minX], [bx - ax, r.maxX - ax], [az - bz, az - r.minZ], [bz - az, r.maxZ - az]] as const) {
    if (p === 0) {
      if (q < 0) return [[0, 1]];
    } else if (p < 0) t0 = Math.max(t0, q / p);
    else t1 = Math.min(t1, q / p);
  }
  if (t0 >= t1) return [[0, 1]];
  return ([[0, t0], [t1, 1]] as [number, number][]).filter(([a, b]) => b - a > 1e-6);
}

/** Where to cut a line so that its straight pieces stay close to the ground below (`within`, meters). */
export function bends(height: (t: number) => number, from: number, to: number, longest: number, shortest: number, within = 0.01): number[] {
  const out = [from];
  const cut = (a: number, b: number): void => {
    const ha = height(a);
    const hb = height(b);
    const off = [0.25, 0.5, 0.75].some((s) => Math.abs(height(a + (b - a) * s) - ha - (hb - ha) * s) > within);
    if (b - a > longest || (off && b - a > shortest)) {
      cut(a, (a + b) / 2);
      cut((a + b) / 2, b);
    } else out.push(b);
  };
  cut(from, to);
  return out;
}

/** Lane lines as thin quads that never get narrower than a pixel; they fade instead. */
function buildLines(data: BackdropData, surface: Surface, o: GroundOptions): GroundParts['lines'] {
  if (o.lineReach <= 0) return null;
  const pos: number[] = [];
  const side: number[] = [];
  const idx: number[] = [];
  const L = data.lines;
  for (let i = 0; i < L.length; i += 5) {
    const [ax, az, bx, bz, kind] = [L[i]!, L[i + 1]!, L[i + 2]!, L[i + 3]!, L[i + 4]!];
    if (awayFrom(surface.open, (ax + bx) / 2, (az + bz) / 2) > o.lineReach) continue;
    const len = Math.hypot(bx - ax, bz - az);
    const across = [-(bz - az) / len, (bx - ax) / len];
    const height = (t: number) => surface.at(ax + (bx - ax) * t, az + (bz - az) * t);
    for (const [from, to] of outside(surface.open, ax, az, bx, bz)) {
      let prev = -1;
      for (const t of bends(height, from, to, 28 / len, 3 / len)) {
        const x = ax + (bx - ax) * t;
        const z = az + (bz - az) * t;
        const h = height(t) + 0.02;
        const first = pos.length / 3;
        pos.push(x, h, z, x, h, z);
        side.push(across[0]!, across[1]!, t * len, kind, -across[0]!, -across[1]!, t * len, kind);
        if (prev >= 0) idx.push(prev, first, prev + 1, prev + 1, first, first + 1);
        prev = first;
      }
    }
  }
  if (!idx.length) return null;
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  g.setAttribute('aSide', new BufferAttribute(new Float32Array(side), 4));
  g.setIndex(pos.length / 3 < 65536 ? new BufferAttribute(new Uint16Array(idx), 1) : new BufferAttribute(new Uint32Array(idx), 1));
  const material = new MeshLambertMaterial({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -16, side: 2, fog: !o.panorama });
  material.name = 'backdrop:lines';
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uViewport = o.viewport;
    shader.vertexShader = hook(shader.vertexShader, 'common', 'attribute vec4 aSide;\nuniform vec2 uViewport;\nvarying float vAcross;\nflat varying float vKind;\nvarying float vAlong;\nvarying float vFade;');
    shader.vertexShader = hook(shader.vertexShader, 'beginnormal_vertex', 'objectNormal = vec3(0.0, 1.0, 0.0);');
    shader.vertexShader = hook(
      shader.vertexShader,
      'begin_vertex',
      /* glsl */ `
      {
        float dist = max(1.0, -(modelViewMatrix * vec4(position, 1.0)).z);
        float pixel = 2.0 * dist / (projectionMatrix[1][1] * uViewport.y);
        float real = aSide.w < 0.5 ? 0.17 : 0.06;       // half width: double yellow, white
        float drawn = max(real, pixel * 0.6);
        transformed.xz += aSide.xy * drawn;
        vFade = real / drawn;
        vAcross = gl_VertexID % 2 == 0 ? 1.0 : -1.0;
        vKind = aSide.w;
        vAlong = aSide.z;
      }
      `,
    );
    shader.fragmentShader = hook(shader.fragmentShader, 'common', 'varying float vAcross;\nflat varying float vKind;\nvarying float vAlong;\nvarying float vFade;');
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'color_fragment',
      /* glsl */ `
      {
        float a = vFade;
        if (vKind < 0.5) {
          diffuseColor.rgb = vec3(0.52, 0.34, 0.05);
          a *= mix(1.0, smoothstep(0.2, 0.32, abs(vAcross)), clamp(vFade * 2.0 - 1.0, 0.0, 1.0));
        } else {
          diffuseColor.rgb = vec3(0.55);
          float w = fwidth(vAlong) / 12.0;
          float s = fract(vAlong / 12.0);
          a *= mix(smoothstep(0.0, 0.01 + w, s) * (1.0 - smoothstep(0.25, 0.26 + w, s)), 0.25, clamp(w * 3.0, 0.0, 1.0));
        }
        diffuseColor.a = a * 0.8;
      }
      `,
    );
    addHaze(shader, o.panorama);
  };
  material.customProgramCacheKey = () => `backdrop:lines:${o.panorama}`;
  const mesh = new Mesh(g, material);
  mesh.name = 'backdrop:lines';
  mesh.frustumCulled = false;
  mesh.renderOrder = -700;
  return mesh;
}
