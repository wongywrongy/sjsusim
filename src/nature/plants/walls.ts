/**
 * The low concrete seat walls beside lawns and beds (SeatWall in data.ts), one mesh. Blocks of about three meters with
 * a finger's gap, soft edges, darker where they meet the ground. Their outlines for the player are in plants_solid.json.
 */
import { BufferAttribute, BufferGeometry, type CompressedTexture, Mesh, MeshStandardMaterial, type WebGLProgramParametersWithUniforms } from 'three';
import type { SeatWall } from './data';

const BLOCK = 3.05;
const GAP = 0.014;
const EDGE = 0.022;
/** How deep a wall goes below the lowest ground beside it. */
const ROOT = 0.25;

/** Section of a step, `w` wide and `h` high, from the ground on the walkway's side over the top to the other side: [across, up, shade]. */
function section(w: number, h: number, back: number): [number, number, number][] {
  return [
    [0, -ROOT, 0.35], [0, 0, 0.42], [0, 0.05, 0.72], [0, 0.2, 1], [0, h - EDGE, 1], [EDGE, h, 1.06], [w - EDGE, h, 1.04], [w, h - EDGE, 1], [w, Math.max(back + 0.12, 0.13), 0.9], [w, back, 0.45], [w, back - ROOT, 0.35],
  ];
}

export function wallGeometry(walls: readonly SeatWall[], heightAt: (x: number, z: number) => number): BufferGeometry {
  const pos: number[] = [], nor: number[] = [], uv: number[] = [], shade: number[] = [], index: number[] = [];
  const quad = (c: number[][], n: readonly number[], t: number[][], s: number[]) => {
    const at = pos.length / 3;
    for (let i = 0; i < 4; i++) {
      pos.push(...c[i]!);
      nor.push(...n);
      uv.push(...t[i]!);
      shade.push(s[i]!);
    }
    index.push(at, at + 2, at + 1, at, at + 3, at + 2);
  };
  for (const wall of walls) {
    const [[x0, z0], [x1, z1]] = wall.line;
    const L = Math.hypot(x1 - x0, z1 - z0);
    const u = [(x1 - x0) / L, (z1 - z0) / L] as const;
    const v = [-u[1], u[0]] as const;
    const n = Math.max(1, Math.round(L / BLOCK));
    let across = 0;
    wall.steps.forEach(([w, h], step) => {
      const last = step === wall.steps.length - 1;
      const s = section(w, h, last ? 0 : wall.steps[step + 1]![1] - 0.02 > h ? h - 0.06 : 0);
      for (let b = 0; b < n; b++) {
        const a0 = (L * b) / n + (b ? GAP / 2 : 0);
        const a1 = (L * (b + 1)) / n - (b < n - 1 ? GAP / 2 : 0);
        const point = (a: number, k: number): number[] => {
          const [q, y] = s[k]!;
          const x = x0 + u[0] * a + v[0] * (across + q), z = z0 + u[1] * a + v[1] * (across + q);
          // level across, along the ground lengthwise
          const g = heightAt(x0 + u[0] * a + v[0] * across, z0 + u[1] * a + v[1] * across);
          return [x, g + y, z];
        };
        let run = 0;
        for (let k = 0; k + 1 < s.length; k++) {
          const dq = s[k + 1]![0] - s[k]![0], dy = s[k + 1]![1] - s[k]![1];
          const len = Math.hypot(dq, dy);
          if (len < 1e-4) continue;
          const nq = -dy / len, ny = dq / len;
          const shift = b * 0.37 + step * 0.61;
          quad([point(a0, k), point(a1, k), point(a1, k + 1), point(a0, k + 1)], [v[0] * nq, ny, v[1] * nq], [[a0 + shift, run], [a1 + shift, run], [a1 + shift, run + len], [a0 + shift, run + len]], [s[k]![2], s[k]![2], s[k + 1]![2], s[k + 1]![2]]);
          run += len;
        }
        for (const [a, way] of [[a0, -1], [a1, 1]] as const) {
          const open = (b === 0 && way < 0) || (b === n - 1 && way > 0) ? 1 : 0.3;
          const at = pos.length / 3;
          s.forEach((c, k) => {
            pos.push(...point(a, k));
            nor.push(u[0] * way, 0, u[1] * way);
            uv.push(c[0], c[1]);
            shade.push(c[2] * open);
          });
          for (let k = 1; k + 1 < s.length; k++) index.push(...(way > 0 ? [at, at + k, at + k + 1] : [at, at + k + 1, at + k]));
        }
      }
      across += w;
    });
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  g.setAttribute('normal', new BufferAttribute(new Float32Array(nor), 3));
  g.setAttribute('uv', new BufferAttribute(new Float32Array(uv), 2));
  g.setAttribute('aShade', new BufferAttribute(new Float32Array(shade), 1));
  g.setIndex(index);
  g.computeBoundingSphere();
  return g;
}

/** Cream concrete: the brushed concrete of the ground without its color, with clouds, faint runs of dirt and a rough face. */
function wallMaterial(picture: CompressedTexture): MeshStandardMaterial {
  const m = new MeshStandardMaterial({ roughness: 0.9, metalness: 0 });
  m.name = 'plants:walls';
  m.onBeforeCompile = (shader: WebGLProgramParametersWithUniforms) => {
    shader.uniforms.uWall = { value: picture };
    shader.vertexShader = shader.vertexShader
      .replace('#include <clipping_planes_pars_vertex>', '#include <clipping_planes_pars_vertex>\nattribute float aShade;\nvarying vec3 vWall;')
      .replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\nvWall = vec3( uv, aShade );');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <clipping_planes_pars_fragment>', '#include <clipping_planes_pars_fragment>\nuniform mediump sampler2D uWall;\nvarying vec3 vWall;\nfloat wallRough;')
      .replace('#include <map_fragment>', /* glsl */ `
	{
		// the picture is brushed one way: twice, crossed and askew, only its grain is left; blurred, only its clouds
		float fine = 0.5 * ( texture( uWall, mat2( 0.79, 0.61, - 0.61, 0.79 ) * vWall.xy * 1.3 ).a + texture( uWall, mat2( - 0.57, 0.82, - 0.82, - 0.57 ) * vWall.xy * 1.7 + 0.3 ).a );
		float wide = textureLod( uWall, vWall.xy * vec2( 0.21, 0.27 ) + 0.4, 5.0 ).a;
		float run = textureLod( uWall, vec2( vWall.x * 0.9, vWall.y * 0.04 + 0.7 ), 3.0 ).a;
		wallRough = fine;
		float l = mix( 1.0, fine / 0.36, 0.40 ) * mix( 1.0, wide / 0.36, 0.60 ) * mix( 1.0, run / 0.36, 0.22 );
		diffuseColor.rgb = vec3( 0.56, 0.485, 0.385 ) * l * vWall.z;
	}`)
      .replace('#include <normal_fragment_maps>', /* glsl */ `
	{
		vec3 p0 = dFdx( - vViewPosition ), p1 = dFdy( - vViewPosition );
		vec3 r0 = cross( p1, normal ), r1 = cross( normal, p0 );
		float det = dot( p0, r0 );
		vec3 g = sign( det ) * ( dFdx( wallRough ) * r0 + dFdy( wallRough ) * r1 ) * 0.006;
		normal = normalize( abs( det ) * normal - g );
	}`);
  };
  m.customProgramCacheKey = () => 'plants-walls';
  return m;
}

export function createWalls(walls: readonly SeatWall[], picture: CompressedTexture, heightAt: (x: number, z: number) => number): { mesh: Mesh; triangles: number; stand(): void; dispose(): void } {
  const material = wallMaterial(picture);
  const mesh = new Mesh(wallGeometry(walls, heightAt), material);
  mesh.name = 'plants:walls';
  mesh.castShadow = mesh.receiveShadow = true;
  mesh.matrixAutoUpdate = false;
  return {
    mesh,
    triangles: mesh.geometry.index!.count / 3,
    /** Again on ground that has changed. */
    stand() {
      mesh.geometry.dispose();
      mesh.geometry = wallGeometry(walls, heightAt);
    },
    dispose() {
      mesh.geometry.dispose();
      material.dispose();
    },
  };
}
