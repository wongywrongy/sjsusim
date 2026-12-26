/** Walls 10 m wide, one per sheet, to look for tiling: /labs/detail/?sheets=brick,stucco&sun=35 (degrees from the wall). Trim, windows, doors and vents are shown once.
 *  /labs/detail/?compare=rooftile&old=/.tmp/detail/old/ : another version (left) beside the current sheet (right), at 3 m (top) and 15 m. */
import { DirectionalLight, HemisphereLight, LinearFilter, LinearMipmapLinearFilter, Mesh, MeshStandardMaterial, NoColorSpace, PerspectiveCamera, PlaneGeometry, RepeatWrapping, Scene, SRGBColorSpace, type Texture, Vector3, WebGLRenderer } from 'three';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';

const ask = new URLSearchParams(location.search);
const names = (ask.get('sheets') ?? 'brick,stucco,board,precast,panel,rooftile').split(',');
const renderer = new WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(innerWidth, innerHeight);
document.body.append(renderer.domElement);
const loader = new KTX2Loader().detectSupport(renderer);
const base = `${import.meta.env.BASE_URL}textures/detail/`;

type Info = { meters: [number, number]; rects?: object };
async function sheet(from: string, name: string) {
  const [info, color, rest] = await Promise.all([fetch(`${from}${name}.json`).then((r) => r.json() as Promise<Info>), loader.loadAsync(`${from}${name}_a.ktx2`), loader.loadAsync(`${from}${name}_b.ktx2`)]);
  for (const t of [color, rest] as Texture[]) {
    t.wrapS = t.wrapT = RepeatWrapping;
    t.minFilter = LinearMipmapLinearFilter;
    t.magFilter = LinearFilter;
    t.anisotropy = 8;
    t.colorSpace = t === color ? SRGBColorSpace : NoColorSpace;
    t.needsUpdate = true;
  }
  return { info, color, rest };
}

/** A flat piece wearing the sheet, leaning back by `lean` radians. */
function wall({ info, color, rest }: Awaited<ReturnType<typeof sheet>>, w: number, h: number, lean = 0) {
  const g = new PlaneGeometry(w, h);
  const uv = g.getAttribute('uv');
  for (let k = 0; k < uv.count; k++) uv.setXY(k, uv.getX(k) * (info.rects ? 1 : w / info.meters[0]), -uv.getY(k) * (info.rects ? 1 : h / info.meters[1]));
  const m = new MeshStandardMaterial({ map: color, normalMap: rest });
  m.onBeforeCompile = (s) => {
    s.uniforms.up = { value: new Vector3(0, Math.cos(lean), -Math.sin(lean)) };
    // The second picture holds normal x y (V up), roughness, shade.
    s.fragmentShader = s.fragmentShader
      .replace('void main() {', 'uniform vec3 up;\nvoid main() {')
      .replace('#include <normal_fragment_maps>', 'vec4 sheet = texture2D( normalMap, vNormalMapUv ); vec2 lie = sheet.xy * 2.0 - 1.0; normal = normalize( normal * sqrt( max( 0.01, 1.0 - dot( lie, lie ) ) ) + ( viewMatrix * vec4( vec3( lie.x, 0.0, 0.0 ) + up * lie.y, 0.0 ) ).xyz );')
      .replace('#include <lights_physical_fragment>', 'roughnessFactor = sheet.z; diffuseColor.rgb *= sheet.w; diffuseColor.a = 1.0;\n#include <lights_physical_fragment>');
  };
  const mesh = new Mesh(g, m);
  mesh.rotation.x = -lean;
  return mesh;
}

const scene = new Scene();
const sun = new DirectionalLight(0xfff2e0, 3);
const a = (Number(ask.get('sun') ?? 35) * Math.PI) / 180;
sun.position.set(-Math.cos(a), 0.7, Math.sin(a));
scene.add(sun, new HemisphereLight(0xcfe0ff, 0x8a8378, 1.2));

const one = ask.get('compare');
if (one) {
  const lean = one === 'rooftile' ? (65 * Math.PI) / 180 : 0; // a roof of 25 degrees
  const pair = await Promise.all([ask.get('old') ?? base, base].map((from) => sheet(from, one)));
  const [w, h] = [innerWidth / 2, innerHeight / 2];
  const camera = new PerspectiveCamera(40, w / h, 0.1, 200);
  renderer.setScissorTest(true);
  pair.forEach((s, i) => {
    const mesh = wall(s, 60, lean ? 14 : 30, lean);
    scene.add(mesh);
    [3, 15].forEach((far, j) => {
      // A roof is looked at from a little above its slope, a wall from the front and somewhat aside.
      const at = lean ? new Vector3(0, 0.62, 0.78) : new Vector3(0.45, 0, 0.9);
      camera.position.copy(at.normalize().multiplyScalar(far));
      camera.lookAt(0, 0, 0);
      renderer.setViewport(i * w, (1 - j) * h, w - 2, h - 2);
      renderer.setScissor(i * w, (1 - j) * h, w - 2, h - 2);
      renderer.render(scene, camera);
      renderer.render(scene, camera);
    });
    scene.remove(mesh);
  });
} else {
  const across = names.length > 1 ? 2 : 1;
  const rows = Math.ceil(names.length / across);
  const camera = new PerspectiveCamera(40, innerWidth / innerHeight, 0.1, 200);
  camera.position.z = Math.max((rows * 5.4) / 2 / Math.tan(0.349), (across * 10.4) / 2 / Math.tan(0.349) / camera.aspect);
  await Promise.all(
    names.map(async (name, i) => {
      const s = await sheet(base, name);
      const mesh = wall(s, s.info.rects ? Math.min(10, (5 * s.info.meters[0]) / s.info.meters[1]) : 10, 5);
      mesh.position.set(((i % across) - (across - 1) / 2) * 10.4, ((rows - 1) / 2 - Math.floor(i / across)) * 5.4, 0);
      scene.add(mesh);
    }),
  );
  renderer.render(scene, camera);
  renderer.render(scene, camera);
}
(window as unknown as { __ready: boolean }).__ready = true;
