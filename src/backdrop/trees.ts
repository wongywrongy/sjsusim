/**
 * Trees around the campus. Each one is a single card (2 triangles) with a picture of a crown that carries
 * surface directions, so sunlight falls on it like on a round crown. Seen from the side the card stands upright and
 * shows the trunk; from steep above it lies back and shows the crown from the top.
 */
import { BufferAttribute, BufferGeometry, MeshLambertMaterial, type Texture } from 'three';
import { awayFrom } from './city';
import type { TreeRecords } from './data';
import { DEPTH_CLAMP, addHaze, hook } from './shader';
import type { Surface } from './surface';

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
      attribute vec4 aLook;   // radius / 0.05 m, shape + 4 * lightness, height / 0.15 m, warmth (bytes)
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
        // The four vertices of a tree all lie at its foot, in decimeters. Their number says which corner they are.
        int k = gl_VertexID & 3;
        vec2 corner = vec2(k == 1 || k == 2 ? 1.0 : -1.0, k >= 2 ? 1.0 : -1.0);
        vec3 root = position * 0.1;
        float tall = aLook.z * 0.15;
        float radius = aLook.x * 0.05;
        float shape = mod(aLook.y, 4.0);
        vec3 toEye = cameraPosition - (root + vec3(0.0, tall * 0.6, 0.0));
        float flatDist = max(length(toEye.xz), 0.01);
        vec3 side = vec3(toEye.z, 0.0, -toEye.x) / flatDist;
        vec3 outward = normalize(toEye);
        float steep = step(0.62, outward.y);
        // Mirror every other tree, so four pictures do for eight.
        float flip = fract(position.x * 0.37 + position.z * 0.71) < 0.5 ? -1.0 : 1.0;
        vec3 up = mix(vec3(0.0, 1.0, 0.0), cross(outward, side), steep);
        vec3 centre = root + vec3(0.0, tall * mix(0.5, 0.72, steep), 0.0);
        vec2 size = mix(vec2(radius, tall * 0.5), vec2(radius), steep);
        transformed = (centre + side * corner.x * size.x + up * corner.y * size.y) * 10.0;
        vCell = vec2((shape + corner.x * flip * 0.498 + 0.5) * 0.25, 1.0 - (corner.y * 0.249 + 0.25 + (1.0 - steep) * 0.5));
        vLook = vec4(aLook.x, shape, floor(aLook.y * 0.25), aLook.w);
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
  farFirst: boolean;
  /** Also draw the trees that stand on the campus terrain, past the edge of the map data. */
  rim: boolean;
}

/** All trees as one list of cards, four vertices each. Positions are in decimeters. */
export function buildTrees(records: TreeRecords, surface: Surface, o: TreeOptions): { geometry: BufferGeometry; triangles: Uint32Array; count: number } {
  const { view } = records;
  const list: { d: number; x: number; z: number; k: number }[] = [];
  for (let i = 0; i < records.count; i++) {
    const k = i * 8;
    const x = view.getInt16(k, true) / 10;
    const z = view.getInt16(k + 2, true) / 10;
    const d = awayFrom(surface.open, x, z);
    if (d > 0 || o.rim) list.push({ d, x, z, k });
  }
  list.sort((a, b) => (o.farFirst ? b.d - a.d : a.d - b.d));
  const count = list.length;
  const place = new Int16Array(count * 16);
  const look = new Uint8Array(count * 16);
  const triangles = new Uint32Array(count * 6);
  list.forEach(({ x, z, k }, i) => {
    const y = Math.round((surface.at(x, z) - 0.1) * 10);
    for (let v = 0; v < 4; v++) {
      place.set([Math.round(x * 10), y, Math.round(z * 10), 0], (i * 4 + v) * 4);
      look.set([view.getUint8(k + 5), view.getUint8(k + 6), view.getUint8(k + 4), view.getUint8(k + 7)], (i * 4 + v) * 4);
    }
    triangles.set([0, 1, 2, 0, 2, 3].map((v) => i * 4 + v), i * 6);
  });
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new BufferAttribute(place, 4));
  geometry.setAttribute('aLook', new BufferAttribute(look, 4));
  return { geometry, triangles, count };
}
