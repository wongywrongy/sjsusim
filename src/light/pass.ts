/** One full-screen triangle with a fragment shader: the unit all of the light's own GPU work is made of. */
import { BufferAttribute, BufferGeometry, type IUniform, Mesh, NoBlending, OrthographicCamera, ShaderMaterial, type WebGLRenderer, type WebGLRenderTarget } from 'three';

export function fullScreenTriangle(): BufferGeometry {
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  g.setAttribute('uv', new BufferAttribute(new Float32Array([0, 0, 2, 0, 0, 2]), 2));
  return g;
}

const triangle = fullScreenTriangle();
const camera = new OrthographicCamera(-1, 1, 1, -1, 0, 1);

export class Pass<U extends Record<string, IUniform> = Record<string, IUniform>> {
  readonly material: ShaderMaterial;
  readonly uniforms: U;
  private readonly mesh: Mesh;

  constructor(name: string, fragmentShader: string, uniforms: U, defines: Record<string, string | number> = {}, toScreen = false) {
    this.uniforms = uniforms;
    this.material = new ShaderMaterial({
      name: `light:${name}`,
      uniforms, defines, fragmentShader,
      vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4( position.xy, 0.0, 1.0 ); }',
      depthTest: false, depthWrite: false, blending: NoBlending, toneMapped: toScreen,
    });
    this.mesh = new Mesh(triangle, this.material);
    this.mesh.frustumCulled = false;
  }

  /** Draw into a target (or a layer of a 3D target), or to the screen with null. Restores the previous target. */
  render(renderer: WebGLRenderer, target: WebGLRenderTarget | null, layer = 0): void {
    const before = renderer.getRenderTarget();
    const autoClear = renderer.autoClear;
    renderer.autoClear = false; // every pixel is written
    renderer.setRenderTarget(target, layer);
    renderer.render(this.mesh, camera);
    renderer.setRenderTarget(before);
    renderer.autoClear = autoClear;
  }

  dispose(): void {
    this.material.dispose();
  }
}
