/**
 * Landmark lab: one landmark GLB by itself under sun and sky, in three.js, from the viewpoints of its preview stills.
 * It loads the file the way the game does (meshopt geometry, WebP textures) and reports what the file costs.
 *
 * URL parameters (all optional, so a screenshot can be repeated exactly):
 *   model=tower_hall        file name under public/models/landmarks/ (default tower_hall)
 *   lod=0|1                 the full model or its far stand-in (<model>_lod1.glb)
 *   view=front_lawn|nw_classic|tower_west|gable_front|southwest|south_flank|north_side|east_rear|tower_top|entrance|
 *        aerial_sw|aerial_ne
 *   eye=u,v,h&target=u,v,h&lens=28   a camera of your own, in the building's grid (u = grid east, v = grid north, meters)
 *   grid=31.0374            compass turn of the grid, degrees (Tower Hall's; 0 = u east, v north)
 *   sun=232,38              compass bearing and elevation of the sun
 *   uv2=1                   a checker on the second UV set (the lightmap unwrap) instead of the materials
 *   wire=1                  wireframe
 *   hide=glass,door_        hide objects whose name contains one of these
 *   hud=0                   no text
 *
 * For tools/qa/shots.mjs the page defines window.__shot(query): a new view (or another file) without a reload.
 * window.__stats: draw calls, triangles, textures, bytes, object names. window.__ready: true once a frame is drawn.
 */
import {
  ACESFilmicToneMapping, CanvasTexture, Color, DirectionalLight, HemisphereLight, type Material, Mesh, MeshBasicMaterial,
  MeshStandardMaterial, NearestFilter, type Object3D, PCFShadowMap, PerspectiveCamera, PlaneGeometry, PMREMGenerator,
  RepeatWrapping, Scene, SRGBColorSpace, type Texture, Vector3, WebGLRenderer,
} from 'three';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Sky } from 'three/addons/objects/Sky.js';

declare global {
  interface Window {
    __ready: boolean;
    __stats: Record<string, unknown>;
    __shot?: (query: Record<string, string>) => Promise<void>;
  }
}

type View = { eye: [number, number, number]; target: [number, number, number]; lens: number };

/** The cameras of blender/landmarks/tower_hall/th_preview.py: eye and target as (u, v, height), lens in mm (36 mm film). */
const VIEWS: Record<string, View> = {
  front_lawn: { eye: [-74, 3, 1.7], target: [-19, 3, 10.5], lens: 24 },
  nw_classic: { eye: [-58, 50, 1.7], target: [-15, 6, 10.5], lens: 28 },
  tower_west: { eye: [-60, 16.8, 1.7], target: [-22, 16.8, 14.5], lens: 35 },
  gable_front: { eye: [-47, -0.9, 1.7], target: [-19, -0.9, 6], lens: 30 },
  southwest: { eye: [-52, -42, 1.7], target: [-10, -2, 8], lens: 28 },
  south_flank: { eye: [6, -64, 1.7], target: [3, -12, 7], lens: 24 },
  north_side: { eye: [-8, 68, 1.7], target: [-6, 14, 9], lens: 24 },
  east_rear: { eye: [74, -2, 1.7], target: [20, -1, 7], lens: 24 },
  tower_top: { eye: [-52, 42, 12], target: [-18.5, 17.2, 21.5], lens: 70 },
  entrance: { eye: [-29.5, -3.6, 1.7], target: [-19.5, -0.9, 3.1], lens: 28 },
  aerial_sw: { eye: [-62, -52, 46], target: [0, 0, 6], lens: 30 },
  aerial_ne: { eye: [62, 56, 46], target: [2, 0, 6], lens: 30 },
};

const canvas = document.getElementById('view') as HTMLCanvasElement;
const hud = document.getElementById('hud') as HTMLDivElement;
const renderer = new WebGLRenderer({ canvas, antialias: true });
renderer.outputColorSpace = SRGBColorSpace;
renderer.toneMapping = ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.55;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = PCFShadowMap;

const scene = new Scene();
const camera = new PerspectiveCamera(40, 1, 0.3, 2000);
const sky = new Sky();
sky.scale.setScalar(5000);
scene.add(sky);
const hemi = new HemisphereLight(new Color('#bcd3ee'), new Color('#6d6a55'), 0.9);
scene.add(hemi);
const sun = new DirectionalLight(new Color('#fff2dc'), 3.2);
sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.03;
Object.assign(sun.shadow.camera, { left: -60, right: 60, top: 60, bottom: -60, near: 1, far: 400 });
scene.add(sun, sun.target);
const lawn = new Mesh(new PlaneGeometry(1200, 1200), new MeshStandardMaterial({ color: new Color('#74804f'), roughness: 1 }));
lawn.rotation.x = -Math.PI / 2;
lawn.position.y = -0.02;
lawn.receiveShadow = true;
scene.add(lawn);

const pmrem = new PMREMGenerator(renderer);
let env: Texture | null = null;
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
let model: Object3D | null = null;
let loaded = '';
let bytes = 0;

const nums = (text: string | undefined, n: number): number[] | null => {
  const v = (text ?? '').split(',').map(Number);
  return v.length === n && v.every(Number.isFinite) ? v : null;
};

/** Grid (u, v, height) to the model's own axes: +X east, +Y up, -Z north. */
function local(p: number[], gridDeg: number): Vector3 {
  const t = (gridDeg * Math.PI) / 180;
  const [u, v, h] = [p[0] ?? 0, p[1] ?? 0, p[2] ?? 0];
  return new Vector3(u * Math.cos(t) - v * Math.sin(t), h, -(u * Math.sin(t) + v * Math.cos(t)));
}

function setSun(bearing: number, elevation: number): void {
  const b = (bearing * Math.PI) / 180;
  const e = (elevation * Math.PI) / 180;
  const dir = new Vector3(Math.sin(b) * Math.cos(e), Math.sin(e), -Math.cos(b) * Math.cos(e));
  sun.position.copy(dir).multiplyScalar(200);
  const u = sky.material.uniforms;
  u['sunPosition']?.value.copy(dir);
  if (u['turbidity']) u['turbidity'].value = 3;
  if (u['rayleigh']) u['rayleigh'].value = 1.1;
  if (u['mieCoefficient']) u['mieCoefficient'].value = 0.004;
  if (u['mieDirectionalG']) u['mieDirectionalG'].value = 0.8;
  env?.dispose();
  const only = new Scene();
  const copy = new Sky();
  copy.scale.setScalar(5000);
  for (const [k, x] of Object.entries(u)) if (copy.material.uniforms[k]) copy.material.uniforms[k].value = x.value;
  only.add(copy);
  env = pmrem.fromScene(only, 0, 1, 6000).texture;
  scene.environment = env;
  scene.environmentIntensity = 0.35;
}

function checker(): CanvasTexture {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d')!;
  for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) {
    g.fillStyle = (x + y) % 2 ? '#d9d2c4' : `hsl(${(x * 45 + y * 20) % 360} 45% 45%)`;
    g.fillRect(x * 8, y * 8, 8, 8);
  }
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  t.magFilter = NearestFilter;
  t.wrapS = t.wrapT = RepeatWrapping;
  t.repeat.set(16, 16);
  t.channel = 1;
  return t;
}

async function load(name: string, lod: number): Promise<void> {
  const url = `/models/landmarks/${name}${lod ? '_lod1' : ''}.glb`;
  if (url === loaded) return;
  const data = await (await fetch(url)).arrayBuffer();
  const gltf = await loader.parseAsync(data, '/models/landmarks/');
  if (model) scene.remove(model);
  model = gltf.scene;
  loaded = url;
  bytes = data.byteLength;
  scene.add(model);
}

async function show(q: URLSearchParams): Promise<void> {
  window.__ready = false;
  const name = q.get('model') || 'tower_hall';
  const lod = Number(q.get('lod') || 0) ? 1 : 0;
  await load(name, lod);
  const grid = Number(q.get('grid') ?? 31.0374);
  const pick = VIEWS[q.get('view') || 'front_lawn'] ?? VIEWS['front_lawn']!;
  const eye = nums(q.get('eye') ?? undefined, 3) ?? pick.eye;
  const target = nums(q.get('target') ?? undefined, 3) ?? pick.target;
  const lens = Number(q.get('lens')) || pick.lens;
  const s = nums(q.get('sun') ?? undefined, 2) ?? [232, 38];
  setSun(s[0]!, s[1]!);

  const hide = (q.get('hide') || '').split(',').filter(Boolean);
  const uv2 = q.get('uv2') === '1' ? new MeshBasicMaterial({ map: checker() }) : null;
  const wire = q.get('wire') === '1';
  const names: string[] = [];
  const textures = new Set<Texture>();
  model!.traverse((o) => {
    if (!(o instanceof Mesh)) return;
    names.push(o.name);
    o.visible = !hide.some((h) => o.name.includes(h));
    const original = (o.userData['original'] ??= o.material) as Material | Material[];
    for (const m of Array.isArray(original) ? original : [original]) {
      const std = m as MeshStandardMaterial;
      for (const t of [std.map, std.normalMap, std.roughnessMap, std.metalnessMap, std.aoMap]) if (t) textures.add(t);
      std.wireframe = wire;
    }
    o.material = uv2 && o.geometry.getAttribute('uv1') ? uv2 : original;
    const glass = /glass/i.test(o.name);
    o.castShadow = !glass;
    o.receiveShadow = true;
  });

  const resize = (): void => {
    const [w, h] = [window.innerWidth, window.innerHeight];
    renderer.setPixelRatio(1);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = (2 * Math.atan((18 / lens) * (h / w)) * 180) / Math.PI;
    camera.updateProjectionMatrix();
  };
  resize();
  window.onresize = () => { resize(); renderer.render(scene, camera); };
  camera.position.copy(local(eye, grid));
  camera.lookAt(local(target, grid));

  renderer.info.autoReset = false;
  for (let i = 0; i < 3; i++) {
    renderer.info.reset();
    renderer.render(scene, camera);
    await new Promise(requestAnimationFrame);
  }
  const { calls, triangles } = renderer.info.render;
  let modelTriangles = 0;
  let draws = 0;
  model!.traverse((o) => {
    if (!(o instanceof Mesh)) return;
    draws += 1;
    const g = o.geometry;
    modelTriangles += (g.index ? g.index.count : g.getAttribute('position').count) / 3;
  });
  window.__stats = {
    file: loaded, bytes, megabytes: +(bytes / 1048576).toFixed(2), modelDraws: draws, modelTriangles, textures: textures.size,
    frameCalls: calls, frameTriangles: triangles, objects: names.sort(),
  };
  hud.textContent = q.get('hud') === '0' ? '' : `${loaded}   ${(bytes / 1048576).toFixed(2)} MB   ${modelTriangles.toLocaleString('en')} triangles   ${draws} draws   ${textures.size} textures\nview ${q.get('view') || 'front_lawn'}   sun ${s[0]},${s[1]}${uv2 ? '   second UV set' : ''}`;
  window.__ready = true;
}

window.__stats = {};
window.__shot = (query) => show(new URLSearchParams(query));
await show(new URLSearchParams(location.search));
