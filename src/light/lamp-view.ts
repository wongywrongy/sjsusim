/**
 * What you see of the lamps: posts near the player, and a glow around every lit lamp as far as the eye reaches.
 * Three draw calls: post-top lanterns, street lamps, glows.
 */
import {
  BufferAttribute, BufferGeometry, Color, CustomBlending, DataTexture, DynamicDrawUsage, FloatType, Group, InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, Matrix4, Mesh, MeshDepthMaterial,
  MeshStandardMaterial, NearestFilter, OneFactor, OneMinusSrcColorFactor, RGBAFormat, ShaderMaterial, Vector3, type PerspectiveCamera,
} from 'three';
import { SHARED_GLSL, sharedUniforms } from './chunks';
import { type Lamp, type LampTable, PATH_LAMP, STREET_LAMP, LAMP_CELL } from './lamps';
import { U, samplers, setU, shared } from './uniforms';

/** Upload the lamp lists and point the shaders at them. Before the first material is built. */
export function shareLampTable(t: LampTable): DataTexture {
  const tex = new DataTexture(t.data, t.width, t.height, RGBAFormat, FloatType);
  tex.minFilter = tex.magFilter = NearestFilter;
  tex.name = 'light:lamps';
  tex.needsUpdate = true;
  samplers.lcLamp.value = shared(tex);
  setU(U.LAMPS, t.minX, t.minZ, 1 / LAMP_CELL, t.columns);
  setU(U.LAMPS2, t.rows, t.listRow, t.reachRow, 0);
  return tex;
}

// ---------- shapes ----------

interface Shape {
  p: number[];
  n: number[];
  /** 1 on the parts that shine. */
  g: number[];
}

/** A lathe with flat ends: rings of (radius, height), `sides` around, smooth. */
function lathe(s: Shape, rings: [r: number, y: number, glow: number][], sides: number, cx = 0, cz = 0): void {
  for (let k = 0; k + 1 < rings.length; k++) {
    const [r0, y0, g0] = rings[k]!;
    const [r1, y1] = rings[k + 1]!;
    const slope = Math.atan2(r0 - r1, y1 - y0);
    for (let i = 0; i < sides; i++) {
      const a = (i / sides) * Math.PI * 2;
      const b = ((i + 1) / sides) * Math.PI * 2;
      const v = (r: number, y: number, t: number) => {
        s.p.push(cx + Math.cos(t) * r, y, cz + Math.sin(t) * r);
        s.n.push(Math.cos(t) * Math.cos(slope), Math.sin(slope), Math.sin(t) * Math.cos(slope));
        s.g.push(g0);
      };
      if (r0 > 0) {
        v(r0, y0, a);
        v(r1, y1, b);
        v(r0, y0, b);
      }
      if (r1 > 0) {
        v(r0, y0, a);
        v(r1, y1, a);
        v(r1, y1, b);
      }
    }
  }
}
/** A box between two points along x, for the arm and the lamp head of street lamps. */
function bar(s: Shape, x0: number, x1: number, y0: number, y1: number, half: number, h: number, glowBelow = 0): void {
  const c = (x: number, y: number, z: number) => [x, y, z] as const;
  const quad = (a: readonly number[], b: readonly number[], d: readonly number[], e: readonly number[], n: number[], g: number) => {
    for (const q of [a, b, d, a, d, e]) {
      s.p.push(q[0]!, q[1]!, q[2]!);
      s.n.push(...n);
      s.g.push(g);
    }
  };
  quad(c(x0, y0 + h, half), c(x1, y1 + h, half), c(x1, y1 + h, -half), c(x0, y0 + h, -half), [0, 1, 0], 0);
  quad(c(x0, y0, -half), c(x1, y1, -half), c(x1, y1, half), c(x0, y0, half), [0, -1, 0], glowBelow);
  quad(c(x0, y0, half), c(x1, y1, half), c(x1, y1 + h, half), c(x0, y0 + h, half), [0, 0, 1], 0);
  quad(c(x0, y0 + h, -half), c(x1, y1 + h, -half), c(x1, y1, -half), c(x0, y0, -half), [0, 0, -1], 0);
}
function geometry(s: Shape): BufferGeometry {
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(s.p), 3));
  g.setAttribute('normal', new BufferAttribute(new Float32Array(s.n), 3));
  g.setAttribute('glow', new BufferAttribute(new Float32Array(s.g), 1));
  return g;
}

/** Dark post-top lantern, about 4.4 m: plain, like the ones on campus, no maker's pattern. */
function pathPost(sides: number): BufferGeometry {
  const s: Shape = { p: [], n: [], g: [] };
  const h = PATH_LAMP.height;
  lathe(s, [[0.15, 0, 0], [0.13, 0.42, 0], [0.055, 0.6, 0], [0.045, h - 0.34, 0], [0.13, h - 0.26, 0]], sides);
  lathe(s, [[0.13, h - 0.26, 1], [0.19, h + 0.2, 1]], sides + 1);
  lathe(s, [[0.27, h + 0.2, 0], [0.16, h + 0.3, 0], [0, h + 0.36, 0]], sides + 1);
  return geometry(s);
}
/**
 * Plain steel pole with an arm toward +x and a flat lamp head. The light sits over (arm, 0). Stretched per lamp to its own
 * height and arm; the pole itself keeps its thickness (POLE_GLSL).
 */
function streetPost(sides: number): BufferGeometry {
  const s: Shape = { p: [], n: [], g: [] };
  const h = STREET_LAMP.height;
  lathe(s, [[0.11, 0, 0], [0.065, h + 0.02, 0]], sides);
  bar(s, 0, STREET_LAMP.arm - 0.3, h - 0.05, h + 0.12, 0.035, 0.07);
  bar(s, STREET_LAMP.arm - 0.34, STREET_LAMP.arm + 0.34, h + 0.08, h + 0.08, 0.15, 0.09, 1);
  return geometry(s);
}

/** Undo the stretch along the arm for the vertices of the pole. */
const POLE_GLSL = `
#ifdef USE_INSTANCING
	if ( length( position.xz ) < 0.12 ) transformed.x /= max( 0.05, length( instanceMatrix[ 0 ].xyz ) );
#endif
`;

const GLOW_VERTEX = /* glsl */ `
attribute vec4 lamp;  // position of the light, size
attribute vec3 tint;
varying vec2 vAt;
varying vec3 vTint;
varying vec3 vWorld;
uniform vec2 pixels;  // drawing height in pixels, cotangent of half the view angle
void main() {
	vec4 p = viewMatrix * vec4( lamp.xyz, 1.0 );
	float d = max( 0.5, - p.z );
	// Never smaller than a few pixels: a far lamp gets dimmer, not flickering.
	float perPixel = 2.0 * d / ( pixels.x * pixels.y );
	float size = max( lamp.w, perPixel * 2.6 );
	vTint = tint * min( 1.0, lamp.w * lamp.w / ( size * size ) * 2.5 );
	vAt = position.xy;
	vWorld = lamp.xyz - cameraPosition;
	p.xy += position.xy * size;
	p.z += min( 0.35, d * 0.3 );  // in front of the lantern it belongs to
	gl_Position = projectionMatrix * p;
}`;
const GLOW_FRAGMENT = /* glsl */ `
#include <common>
varying vec2 vAt;
varying vec3 vTint;
varying vec3 vWorld;
${SHARED_GLSL}
void main() {
	float r = length( vAt );
	if ( r >= 1.0 ) discard;
	float s = 1.0 - r;
	// A bright core and a wide faint skirt, as a lens and slightly hazy air draw it. Laid over the picture like a second
	// exposure (screen blending), so that the core stays white and the skirt keeps the lamp's color.
	float a = 1.1 * exp( - r * r * 70.0 ) + 0.075 * s * s * s;
	vec3 t = exp( - lcU[ LC_U_HAZE ].rgb * length( vWorld ) );
	gl_FragColor = vec4( vTint * a * t * lcU[ LC_U_NIGHT ].y, 1.0 );
	#ifndef TONE_MAPPING
		if ( lcU[ LC_U_NIGHT ].w > 0.0 ) gl_FragColor.rgb *= lcU[ LC_U_NIGHT ].w;
	#endif
	#include <colorspace_fragment>
}`;

export interface LampViewOptions {
  /** Posts are drawn this far from the player, m. */
  reach: number;
  /** At most this many. */
  most: number;
  sides: number;
  shadows: boolean;
  /** Pixels per side of a shadow tile. */
  tile: number;
}

export class LampView {
  readonly group = new Group();
  private readonly paths: InstancedMesh;
  private readonly streets: InstancedMesh;
  private readonly glow: Mesh<InstancedBufferGeometry, ShaderMaterial>;
  private readonly material: MeshStandardMaterial;
  private readonly depth = new MeshDepthMaterial();
  private readonly from = new Vector3(Number.NaN, 0, 0);
  /** Lamps whose post somebody else draws. */
  private readonly skip = new Set<string>();

  constructor(private readonly lamps: Lamp[], private readonly options: LampViewOptions) {
    this.group.name = 'light:lamps';
    this.material = new MeshStandardMaterial({ color: new Color(0.035, 0.04, 0.038), roughness: 0.55, metalness: 0.35 });
    this.material.name = 'light:lamp-post';
    this.material.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float glow;\nvarying float vGlow;').replace('#include <begin_vertex>', `#include <begin_vertex>\nvGlow = glow;\n${POLE_GLSL}`);
      s.fragmentShader = s.fragmentShader
        .replace('#include <common>', '#include <common>\nvarying float vGlow;')
        .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb = mix( diffuseColor.rgb, vec3( 0.62, 0.6, 0.55 ), step( 0.5, vGlow ) );')
        .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += step( 0.5, vGlow ) * vec3( 5.2, 4.0, 2.8 ) * lcU[ LC_U_NIGHT ].y;');
    };
    // A post is thinner than a shadow texel a few steps away and its shadow would break into dashes: in the shadow map
    // it is at least one texel thick.
    this.depth.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader.replace(
        '#include <begin_vertex>',
        `vec3 transformed = position;
        ${POLE_GLSL}
        float lcTexel = 2.0 / ( length( vec3( projectionMatrix[ 0 ][ 0 ], projectionMatrix[ 1 ][ 0 ], projectionMatrix[ 2 ][ 0 ] ) ) * ${options.tile}.0 );
        transformed += normalize( normal ) * clamp( 0.62 * lcTexel - 0.045, 0.0, 0.2 );`,
      );
    };
    const make = (g: BufferGeometry, name: string) => {
      const m = new InstancedMesh(g, this.material, options.most);
      m.name = name;
      m.count = 0;
      m.frustumCulled = false;
      m.castShadow = options.shadows;
      m.customDepthMaterial = this.depth;
      m.receiveShadow = true;
      m.instanceMatrix.setUsage(DynamicDrawUsage);
      return m;
    };
    this.paths = make(pathPost(options.sides), 'light:lamp-posts');
    this.streets = make(streetPost(options.sides), 'light:street-lamps');

    const g = new InstancedBufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    const at = new Float32Array(lamps.length * 4);
    const tint = new Float32Array(lamps.length * 3);
    lamps.forEach((l, i) => {
      const [wide, bright] = l.kind === 'path' ? [1.5, 1] : l.kind === 'street' ? [1.9, 1.25] : l.kind === 'door' ? [0.5, 0.7] : [0, 0];
      at.set([l.x, l.y, l.z, wide], i * 4);
      tint.set(l.color.map((c) => c * bright), i * 3);
    });
    g.setAttribute('lamp', new InstancedBufferAttribute(at, 4));
    g.setAttribute('tint', new InstancedBufferAttribute(tint, 3));
    g.instanceCount = lamps.length;
    this.glow = new Mesh(g, new ShaderMaterial({
      name: 'light:lamp-glow', uniforms: { ...sharedUniforms(), pixels: { value: [1080, 1.57] } }, vertexShader: GLOW_VERTEX, fragmentShader: GLOW_FRAGMENT,
      blending: CustomBlending, blendSrc: OneFactor, blendDst: OneMinusSrcColorFactor, transparent: true, depthWrite: false, toneMapped: false,
    }));
    this.glow.name = 'light:lamp-glow';
    this.glow.frustumCulled = false;
    this.glow.visible = false;
    this.glow.renderOrder = 50;
    this.glow.raycast = () => {};
    this.group.add(this.paths, this.streets, this.glow);
  }

  /** These posts are in the scene already (the furniture system draws the mapped ones). */
  drawnElsewhere(ids: Iterable<string>): void {
    for (const id of ids) this.skip.add(id);
    this.from.x = Number.NaN;
  }

  update(camera: PerspectiveCamera, level: number, height: number): void {
    this.glow.visible = level > 0.002 && this.lamps.length > 0;
    const px = this.glow.material.uniforms.pixels!.value as number[];
    px[0] = height;
    px[1] = camera.projectionMatrix.elements[5]!;
    const p = camera.position;
    if (Math.hypot(p.x - this.from.x, p.z - this.from.z) < 8) return;
    this.from.copy(p);
    const near = this.lamps
      .filter((l) => (l.kind === 'path' || l.kind === 'street') && !this.skip.has(l.id))
      .map((l) => ({ l, d: Math.hypot(l.foot[0] - p.x, l.foot[1] - p.z) * (l.kind === 'street' ? 0.6 : 1) }))
      .filter((q) => q.d < this.options.reach)
      .sort((a, b) => a.d - b.d)
      .slice(0, this.options.most);
    const m = new Matrix4();
    const size = new Vector3();
    this.paths.count = this.streets.count = 0;
    for (const { l } of near) {
      const mesh = l.kind === 'path' ? this.paths : this.streets;
      if (l.kind === 'street') {
        const [ax, az] = [l.x - l.foot[0], l.z - l.foot[1]];
        m.makeRotationY(Math.atan2(-az, ax)).scale(size.set(Math.hypot(ax, az) / STREET_LAMP.arm, (l.y - l.groundY) / STREET_LAMP.height, 1));
      } else m.identity();
      m.setPosition(l.foot[0], l.groundY, l.foot[1]);
      mesh.setMatrixAt(mesh.count++, m);
    }
    for (const mesh of [this.paths, this.streets]) {
      mesh.visible = mesh.count > 0;
      mesh.instanceMatrix.needsUpdate = true;
    }
  }

  get triangles(): number {
    const per = (m: InstancedMesh) => (m.geometry.getAttribute('position').count / 3) * m.count;
    return per(this.paths) + per(this.streets) + (this.glow.visible ? 2 * this.lamps.length : 0);
  }

  dispose(): void {
    this.group.removeFromParent();
    for (const m of [this.paths, this.streets]) {
      m.geometry.dispose();
      m.dispose();
    }
    this.material.dispose();
    this.depth.dispose();
    this.glow.geometry.dispose();
    this.glow.material.dispose();
  }
}
