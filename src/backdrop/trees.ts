/**
 * Trees around the campus. Each one is a single card (2 triangles) with a picture of a crown that carries
 * surface directions, so sunlight falls on it like on a round crown. Seen from the side the card stands upright and
 * shows the trunk; from steep above it lies back and shows the crown from the top.
 */
import { InstancedBufferAttribute, InstancedBufferGeometry, BufferAttribute, Mesh, MeshLambertMaterial, type Texture } from 'three';
import { awayFrom, sectorOf } from './city';
import type { TreeRecords } from './data';
import { DEPTH_CLAMP, addHaze, hook } from './shader';
import type { Surface } from './surface';

export interface TreeChunk {
  mesh: Mesh<InstancedBufferGeometry, MeshLambertMaterial>;
  count: number;
  hull: Float32Array;
}

export function createTreeMaterial(atlas: Texture, smoothEdges: boolean, panorama: boolean): MeshLambertMaterial {
  const material = new MeshLambertMaterial({ color: 0xffffff, alphaTest: 0.45, alphaToCoverage: smoothEdges, fog: !panorama });
  material.name = 'backdrop:trees';
  const size = atlas.image as { width: number; height: number };
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uAtlas = { value: atlas };
    shader.vertexShader = hook(
      shader.vertexShader,
      'common',
      /* glsl */ `
      attribute vec4 aPlace;  // x, z, ground, height in decimeters
      attribute vec4 aLook;   // radius / 0.05 m, shape, lightness, warmth (bytes)
      varying vec2 vCell;
      flat varying vec4 vLook;
      flat varying vec3 vRight;
      flat varying vec3 vUp;
      flat varying vec3 vOut;
      `,
    );
    shader.vertexShader = hook(shader.vertexShader, 'beginnormal_vertex', 'objectNormal = vec3(0.0, 1.0, 0.0);');
    shader.vertexShader = hook(
      shader.vertexShader,
      'begin_vertex',
      /* glsl */ `
      {
        vec3 root = vec3(aPlace.x, aPlace.z, aPlace.y) * 0.1;
        float tall = aPlace.w * 0.1;
        float radius = aLook.x * 0.05;
        vec3 toEye = cameraPosition - (root + vec3(0.0, tall * 0.6, 0.0));
        float flatDist = max(length(toEye.xz), 0.01);
        vec3 side = vec3(toEye.z, 0.0, -toEye.x) / flatDist;
        vec3 outward = normalize(toEye);
        float steep = step(0.62, outward.y);
        // Mirror every other tree, so four pictures do for eight.
        float flip = fract(aPlace.x * 0.37 + aPlace.y * 0.71) < 0.5 ? -1.0 : 1.0;
        vec3 up = mix(vec3(0.0, 1.0, 0.0), cross(outward, side), steep);
        vec3 centre = root + vec3(0.0, tall * mix(0.5, 0.72, steep), 0.0);
        vec2 size = mix(vec2(radius, tall * 0.5), vec2(radius), steep);
        transformed = centre + side * position.x * size.x + up * position.y * size.y;
        vCell = vec2((aLook.y + position.x * flip * 0.498 + 0.5) * 0.25, 1.0 - (position.y * 0.249 + 0.25 + (1.0 - steep) * 0.5));
        vLook = aLook;
        vRight = side * flip;
        vUp = up;
        vOut = outward;
      }
      `,
    );
    shader.vertexShader = hook(shader.vertexShader, 'project_vertex', DEPTH_CLAMP);
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'common',
      'uniform sampler2D uAtlas;\nvarying vec2 vCell;\nflat varying vec4 vLook;\nflat varying vec3 vRight;\nflat varying vec3 vUp;\nflat varying vec3 vOut;\nvec4 bdLeaf;',
    );
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'color_fragment',
      /* glsl */ `
      bdLeaf = texture2D(uAtlas, vCell);
      {
        // Smaller mip levels thin out the leaves; give the cover back so far trees do not dissolve.
        vec2 texel = fwidth(vCell) * vec2(${size.width.toFixed(1)}, ${size.height.toFixed(1)});
        float level = max(0.0, log2(max(texel.x, texel.y)));
        diffuseColor.a = clamp(bdLeaf.a * (1.0 + 0.22 * level), 0.0, 1.0);
        float light = vLook.z / 63.0, warm = vLook.w / 255.0;
        vec3 leaf = mix(vec3(0.036, 0.056, 0.021), vec3(0.104, 0.124, 0.050), light);
        leaf = mix(leaf, leaf * vec3(1.40, 1.0, 0.62), warm * 0.8);
        leaf *= 0.35 + 1.25 * bdLeaf.b;
        float trunk = 1.0 - smoothstep(0.08, 0.14, bdLeaf.b);
        diffuseColor.rgb = mix(leaf, vec3(0.078, 0.064, 0.051), trunk);
      }
      `,
    );
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'normal_fragment_begin',
      /* glsl */ `
      {
        vec2 s = bdLeaf.rg * 2.0 - 1.0;
        vec3 world = vRight * s.x + vUp * s.y + vOut * sqrt(max(0.0, 1.0 - dot(s, s)));
        world = normalize(world + vec3(0.0, 0.45, 0.0)); // light seeps through a crown: soften toward the sky
        normal = normalize((viewMatrix * vec4(world, 0.0)).xyz);
        #if NUM_DIR_LIGHTS > 0
          normal = normalize(normal + directionalLights[0].direction * 0.35); // and toward the sun
        #endif
      }
      `,
    );
    addHaze(shader, panorama);
  };
  material.customProgramCacheKey = () => `backdrop:trees:${panorama}:${size.width}`;
  return material;
}

export interface TreeOptions {
  sectors: number;
  farFirst: boolean;
  /** Also draw the trees that stand on the campus terrain, past the edge of the map data. */
  rim: boolean;
}

export function buildTrees(records: TreeRecords, surface: Surface, material: MeshLambertMaterial, o: TreeOptions): TreeChunk[] {
  const { view, count } = records;
  const { open } = surface;
  const lists: { d: number; place: [number, number, number, number]; look: [number, number, number, number] }[][] = Array.from({ length: o.sectors }, () => []);
  for (let i = 0; i < count; i++) {
    const k = i * 8;
    const x = view.getInt16(k, true) / 10;
    const z = view.getInt16(k + 2, true) / 10;
    const mix = view.getUint8(k + 6);
    const d = awayFrom(open, x, z);
    if (d <= 0 && !o.rim) continue;
    lists[sectorOf(x, z, open, o.sectors)]!.push({
      d,
      place: [Math.round(x * 10), Math.round(z * 10), Math.round((surface.at(x, z) - 0.1) * 10), Math.round(view.getUint8(k + 4) * 1.5)],
      look: [view.getUint8(k + 5), mix & 3, mix >> 2, view.getUint8(k + 7)],
    });
  }
  const corners = new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3);
  const normal = new BufferAttribute(new Float32Array([0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0]), 3);
  const index = new BufferAttribute(new Uint16Array([0, 1, 2, 0, 2, 3]), 1);
  const out: TreeChunk[] = [];
  lists.forEach((list, s) => {
    if (!list.length) return;
    list.sort((a, b) => (o.farFirst ? b.d - a.d : a.d - b.d));
    const place = new Int16Array(list.length * 4);
    const look = new Uint8Array(list.length * 4);
    list.forEach((t, i) => {
      place.set(t.place, i * 4);
      look.set(t.look, i * 4);
    });
    const g = new InstancedBufferGeometry();
    g.setAttribute('position', corners);
    g.setAttribute('normal', normal);
    g.setIndex(index);
    g.setAttribute('aPlace', new InstancedBufferAttribute(place, 4));
    g.setAttribute('aLook', new InstancedBufferAttribute(look, 4));
    g.instanceCount = list.length;
    const mesh = new Mesh(g, material);
    mesh.name = `backdrop:trees:${s}`;
    mesh.frustumCulled = false;
    out.push({ mesh, count: list.length, hull: hullOf(place) });
  });
  return out;
}

function hullOf(place: Int16Array): Float32Array {
  const out: number[] = [];
  let lo = Infinity;
  let hi = -Infinity;
  for (let i = 0; i < place.length; i += 4) {
    lo = Math.min(lo, place[i + 2]!);
    hi = Math.max(hi, place[i + 2]! + place[i + 3]!);
  }
  for (let d = 0; d < 16; d++) {
    const c = Math.cos((d / 16) * Math.PI * 2);
    const s = Math.sin((d / 16) * Math.PI * 2);
    let best = -Infinity;
    let at = 0;
    for (let i = 0; i < place.length; i += 4) {
      const v = place[i]! * c + place[i + 1]! * s;
      if (v > best) {
        best = v;
        at = i;
      }
    }
    out.push(place[at]! / 10 + c * 6, lo / 10, place[at + 1]! / 10 + s * 6, place[at]! / 10 + c * 6, hi / 10, place[at + 1]! / 10 + s * 6);
  }
  return new Float32Array(out);
}
