/**
 * Lights of the city at night: street lamps past the campus terrain, and the red lamps on top of tall towers. One draw
 * call of points, and only after dusk. Points keep a size in pixels, so a street a kilometer away is still a string of
 * lights.
 */
import { AdditiveBlending, BufferAttribute, BufferGeometry, Points, PointsMaterial } from 'three';
import { awayFrom } from './city';
import type { BackdropData } from './data';
import { DEPTH_CLAMP, hook } from './shader';
import type { Surface } from './surface';

/** Lamp heads above the street, meters. */
const HEAD = 8.2;
/** Buildings at least this tall carry a red lamp. */
const BEACON = 55;

export function buildLamps(data: BackdropData, surface: Surface, uNight: { value: number }, viewport: { value: { y: number } }): Points<BufferGeometry, PointsMaterial> {
  const pos: number[] = [];
  const kind: number[] = [];
  for (let i = 0; i < data.lamps.length; i += 2) {
    const x = data.lamps[i]! / 10;
    const z = data.lamps[i + 1]! / 10;
    if (awayFrom(surface.open, x, z) <= 0) continue; // the light track's own lamps stand there
    pos.push(x, surface.at(x, z) + HEAD, z);
    // San Jose is halfway through replacing its old yellow lamps with white ones.
    kind.push(((Math.imul(data.lamps[i]! * 31 + data.lamps[i + 1]!, 2654435761) >>> 24) % 100) / 100);
  }
  for (const o of data.outlines) {
    if (o.top < BEACON) continue;
    let x = 0;
    let z = 0;
    const n = o.ring.length / 2;
    for (let i = 0; i < n; i++) {
      x += o.ring[i * 2]! / n;
      z += o.ring[i * 2 + 1]! / n;
    }
    pos.push(x, surface.at(x, z) + o.top + 2.5, z);
    kind.push(2);
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  g.setAttribute('aKind', new BufferAttribute(new Float32Array(kind), 1));
  const material = new PointsMaterial({ blending: AdditiveBlending, transparent: true, depthWrite: false, fog: false, sizeAttenuation: false });
  material.name = 'backdrop:lamps';
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uNight = uNight;
    shader.uniforms.uViewport = viewport;
    shader.vertexShader = hook(shader.vertexShader, 'common', 'attribute float aKind;\nuniform float uNight;\nuniform vec2 uViewport;\nvarying vec3 vGlow;');
    shader.vertexShader = shader.vertexShader.replace('gl_PointSize = size;', () => {
      return /* glsl */ `
      {
        float dist = max(1.0, -mvPosition.z);
        float focal = 0.5 * uViewport.y * projectionMatrix[1][1];  // pixels per radian
        float real = 1.5 * focal / dist;                            // lamp head and its glare: 1.5 m
        gl_PointSize = clamp(real, max(1.6, uViewport.y / 620.0), 9.0);
        vec3 tint = aKind > 1.5 ? vec3(1.0, 0.05, 0.03) : aKind < 0.45 ? vec3(1.0, 0.56, 0.2) : vec3(1.0, 0.86, 0.68);
        float left = exp(-dist / 6000.0);
        vGlow = tint * uNight * left * (0.35 + 0.65 * smoothstep(0.15, 1.2, real / gl_PointSize)) * 1.5;
      }`;
    });
    shader.vertexShader = hook(shader.vertexShader, 'project_vertex', DEPTH_CLAMP);
    shader.fragmentShader = hook(shader.fragmentShader, 'common', 'varying vec3 vGlow;');
    shader.fragmentShader = hook(
      shader.fragmentShader,
      'color_fragment',
      'vec2 q = gl_PointCoord * 2.0 - 1.0;\nfloat glow = max(0.0, 1.0 - dot(q, q));\ndiffuseColor.rgb = vGlow * glow * glow;',
    );
  };
  material.customProgramCacheKey = () => 'backdrop:lamps';
  const points = new Points(g, material);
  points.name = 'backdrop:lamps';
  points.frustumCulled = false;
  points.visible = false;
  points.renderOrder = -600;
  points.raycast = () => {};
  return points;
}
