/**
 * THE STUDENT UNION'S SOUTH ENTRANCE AND DINING TERRACE at final quality, from outside. Only while shared/corner.ts is on;
 * src/surfaces starts it then. Two things, loaded near the player as one zone and dropped after:
 *
 *   sheets   public/textures/detail/: board-marked and cast concrete, metal panels. The building's own
 *            materials wear them inside the corner's box
 *   model    public/models/landmarks/student_union_corner.glb with its bake: walls, stairs, rails, frames and parasols with real
 *            edges. It wraps the light model; what it cannot wrap is taken out of that while this is shown (`cuts`)
 *
 * Made by blender/detail/ and blender/landmarks/student_union/corner.mjs.
 */
import { type BufferGeometry, CompressedArrayTexture, type CompressedTexture, DataArrayTexture, Group, InstancedMesh, LinearFilter, LinearMipmapLinearFilter, type Material, Matrix4, Mesh, MeshStandardMaterial, NoColorSpace, type Object3D, RepeatWrapping, type Texture, Vector2, Vector4, type WebGLRenderer } from 'three';
import { CORNER } from '../../../shared/corner';
import type { GameContext } from '../../../shared/types';
import { cutBoxes } from '../../interiors/runtime/ground';
import type { CutBox } from '../../interiors/types';
import { prepareModel } from '../../light/models';
import { type ZoneFiles, addZone } from '../../stream/zones';
import { SHEETS, installExteriorChunks } from './shader';

const MODEL = 'models/landmarks/student_union_corner';
/** The building's grid: where its origin lies in the world, and how far it is turned (blender/landmarks/student_union/params.py). */
const AT = { x: 225.69, z: -139.98, cos: Math.cos((30.65 * Math.PI) / 180), sin: Math.sin((30.65 * Math.PI) / 180) };
const grid = (x: number, z: number): [number, number] => {
  const e = x - AT.x, n = AT.z - z;
  return [e * AT.cos + n * AT.sin, n * AT.cos - e * AT.sin];
};

interface Extras {
  cuts: CutBox[];
  /** x, y, z in the world, then turned by. */
  places: [number, number, number, number][];
}

const DEFINE: Record<string, string> = { su_concrete: 'CD_CONCRETE', su_panel: 'CD_PANEL', su_screen: 'CD_SCREEN', su_glass: 'CD_GLASS' };

/** Several pictures of one size and format as the layers of one. */
function stack(list: CompressedTexture[]): CompressedArrayTexture {
  const first = list[0]!;
  const levels = first.mipmaps!.map((m, i) => {
    const parts = list.map((t) => t.mipmaps![i]!.data as unknown as Uint8Array);
    const data = new Uint8Array(parts.reduce((n, p) => n + p.byteLength, 0));
    let at = 0;
    for (const p of parts) {
      data.set(new Uint8Array(p.buffer, p.byteOffset, p.byteLength), at);
      at += p.byteLength;
    }
    return { data, width: m.width, height: m.height };
  });
  const t = new CompressedArrayTexture(levels as never, levels[0]!.width, levels[0]!.height, list.length, first.format, first.type);
  for (const x of list) x.dispose();
  return t;
}

const HOLDER = `model:${CORNER.building}`;
/** A material that borrows everything from another one through its prototype (stream/fade.ts) stands for that one. */
function original(m: Material): Material {
  const p = Object.getPrototypeOf(m) as Material | null;
  return p && Object.hasOwn(p, 'uuid') ? original(p) : m;
}

const linear = (c: number): number => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);

export interface Exterior {
  /** Every few frames: looks for the light model, which comes and goes on its own. */
  tick(): void;
  dispose(): void;
}

export function startExterior(ctx: GameContext): Exterior {
  installExteriorChunks();
  const renderer: WebGLRenderer = ctx.renderer;
  const none = new DataArrayTexture(new Uint8Array(SHEETS.length * 2 * 4).fill(128), 1, 1, SHEETS.length * 2);
  none.needsUpdate = true;
  const uniforms = {
    cdMap: { value: none as Texture },
    cdMean: { value: SHEETS.map(() => new Vector4(1, 1, 1, 1)) },
    cdBox: { value: new Vector4(CORNER.minX, CORNER.minZ, CORNER.maxX, CORNER.maxZ) },
    cdGo: { value: new Vector2(0, CORNER.blend) },
  };
  const seen = new WeakSet<Material>();
  let sheets: Texture | null = null;
  let extras: Extras | null = null;
  let undo: (() => void)[] = [];
  let looked = new WeakSet<Object3D>();

  const patch = (m: Material, define: string, more: object = {}): void => {
    const before = m.onBeforeCompile;
    m.onBeforeCompile = (shader, r) => {
      before.call(m, shader, r);
      Object.assign(shader.uniforms, uniforms, more);
    };
    m.defines = { ...m.defines, CD_ON: '', [define]: '' };
    m.needsUpdate = true;
  };

  /** Through the one KTX2 loader that everybody shares. */
  const picture = async (files: ZoneFiles, path: string): Promise<CompressedTexture> => {
    const [data, { parsePicture }] = await Promise.all([files.buffer(path), import('../../app/gltf')]);
    return parsePicture(data, renderer);
  };
  const sharp = (t: Texture): Texture => {
    t.colorSpace = NoColorSpace;
    t.minFilter = LinearMipmapLinearFilter;
    t.magFilter = LinearFilter;
    t.anisotropy = Math.min(ctx.quality === 'low' ? 1 : 8, renderer.capabilities.getMaxAnisotropy());
    t.needsUpdate = true;
    return t;
  };

  async function load(files: ZoneFiles): Promise<Object3D> {
    // 1024 px at every quality: from 2 m and more the 2048 px files can't be told from them in the game.
    const [file, a, b, metas, ...layers] = await Promise.all([
      files.glb(`${MODEL}.glb`),
      picture(files, `${MODEL}_a.ktx2`),
      picture(files, `${MODEL}_b.ktx2`),
      Promise.all(SHEETS.map((s) => files.json<{ mean: number[] }>(`textures/detail/${s}.json`))),
      ...SHEETS.flatMap((s) => ['a', 'b'].map((side) => picture(files, `textures/detail/${s}_${side}.ktx2`))),
    ]);
    metas.forEach((m, i) => uniforms.cdMean.value[i]!.set(linear(m.mean[0]!), linear(m.mean[1]!), linear(m.mean[2]!), 1));
    sheets = sharp(stack(layers));
    sheets.wrapS = sheets.wrapT = RepeatWrapping;
    const light = sharp(a), own = sharp(b);
    light.channel = 1;
    const mat = new MeshStandardMaterial({ name: 'su_corner', vertexColors: true, aoMap: light });
    mat.userData.surface = false;
    patch(mat, 'CD_KIT', { cdOwn: { value: own } });
    // The stream counts and frees the pictures it finds on a material: show it those that only the shader knows.
    Object.assign(mat, { cdOwn: own, cdSheets: sheets });
    const shade = new MeshStandardMaterial({ name: 'su_corner_shade', colorWrite: false, depthWrite: false });
    shade.userData.surface = false;

    const root = new Group();
    root.name = 'su_corner';
    file.updateMatrixWorld(true);
    const data = file.getObjectByName('su_corner')!.userData as Extras;
    extras = data;
    const parts: Mesh[] = [];
    file.traverse((o) => void ((o as Mesh).isMesh && parts.push(o as Mesh)));
    const move = new Matrix4().makeTranslation(AT.x, 0, AT.z);
    for (const p of parts) {
      const name = p.name || p.parent?.name || '';
      const geometry = p.geometry as BufferGeometry;
      let made: Mesh;
      if (name === 'parasol') {
        const many = new InstancedMesh(geometry, mat, data.places.length);
        data.places.forEach(([x, y, z, turn], i) => many.setMatrixAt(i, new Matrix4().makeRotationY(-turn).setPosition(x, y, z).multiply(p.matrixWorld)));
        many.computeBoundingSphere();
        made = many;
      } else {
        made = new Mesh(geometry, name === 'shade' ? shade : mat);
        made.applyMatrix4(new Matrix4().multiplyMatrices(move, p.matrixWorld));
      }
      made.name = `su_corner_${name}`;
      made.castShadow = name === 'shade';
      made.receiveShadow = name !== 'shade';
      for (const old of [p.material].flat()) old.dispose();
      root.add(made);
    }
    prepareModel(root, 'su_corner');
    return root;
  }

  const tick = (): void => {
    for (const top of ctx.scene.children) {
      const model = top.name === HOLDER ? top : top.children.find((c) => c.name === HOLDER);
      model?.traverse((o) => {
        const mesh = o as Mesh;
        if (!mesh.isMesh) return;
        for (const worn of [mesh.material].flat()) {
          const m = original(worn);
          const define = DEFINE[m.name];
          if (!define || seen.has(m)) continue;
          seen.add(m);
          patch(m, define);
        }
        if (!extras || !uniforms.cdGo.value.x || looked.has(mesh)) return;
        looked.add(mesh);
        const back = cutBoxes(mesh, extras.cuts, grid);
        if (back) undo.push(back);
      });
    }
  };
  const free = (): void => {
    for (const f of undo.reverse()) f();
    undo = [];
    looked = new WeakSet();
    extras = null;
    uniforms.cdGo.value.x = 0;
    uniforms.cdMap.value = none;
    sheets?.dispose();
    sheets = null;
  };

  const layer = 1.4e6 * SHEETS.length * 2;
  const remove = addZone({
    id: 'corner:student_union',
    box: [167, -1, -126, 245, 9, -72],
    within: 45,
    bytes: 13e6 + layer,
    gain: 5,
    load,
    onShow: () => {
      if (sheets) uniforms.cdMap.value = sheets;
      uniforms.cdGo.value.x = 1;
      tick();
    },
    onFree: free,
  });

  return {
    tick,
    dispose() {
      remove();
      free();
      none.dispose();
    },
  };
}
