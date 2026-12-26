/**
 * THE BAKED SHEETS (public/textures/detail/, made by blender/detail/) on walls and roofs near the player: brick, roof tile,
 * stucco. Which material wears which is in dress.ts. Close up a sheet takes the place of the class's grain; from 45 to 70 m it
 * fades into what the wall was before, so a sheet is on the graphics card only while a building that wears it is near.
 *
 *   ?sheets=0                     without them, as before
 *   window.__sheets.on = false    the same while the game runs
 */
import { Box3, DataArrayTexture, LinearFilter, LinearMipmapLinearFilter, type MeshStandardMaterial, NoColorSpace, type Object3D, RepeatWrapping, type Texture, Vector2, Vector3, Vector4, type WebGLRenderer } from 'three';
import type { SurfaceClass } from './classes';
import { DRESS, SHEETS, type SheetName, type Wear } from './dress';
import { stack } from './stack';

export const FADE = { from: 45, to: 70 } as const;
/** Meters from the player to a building that wears a sheet: load it, free it. */
const NEAR = 95, FAR = 150;
const MB = (1024 * 1024 * 2 * 4) / 3 / 1e6;

interface Look {
  /** What the wall ages like (classes.ts). */
  cls: SurfaceClass;
  /** Relief, colour changes, wear, and how far roughness follows the sheet. */
  use: [number, number, number, number];
  /** How much of its shade. */
  shade: number;
  /** How much of the building's own colour it takes on; the rest is the sheet's. */
  own?: number;
  /** Pieces along and up the sheet; where pieces meet, as a share of one piece, in even and in odd courses from the top. */
  pieces?: [number, number, number, number];
  /** So many pieces along and up stay together; the next group comes from elsewhere on the sheet. */
  group?: [number, number];
  /** Joints this much lighter than the sheet and the building's colour make them. */
  joints?: number;
}
export const LOOKS: Record<SheetName, Look> = {
  brick: { cls: 'masonry', use: [1.5, 1, 0.5, 0.9], shade: 0.5, own: 1, pieces: [16, 48, 0.5, 0], group: [4, 12], joints: 1.7 },
  rooftile: { cls: 'rooftile', use: [1.1, 0.9, 0.6, 0.9], shade: 0.8, own: 0.5, pieces: [20, 16, 0.79, 0.79], group: [5, 4] },
};

const none = (() => {
  const t = new DataArrayTexture(new Uint8Array(8).fill(128), 1, 1, 2);
  t.needsUpdate = true;
  return t;
})();

class Sheet {
  readonly map = { value: none as Texture };
  /** How much of it shows, 0..1. */
  readonly go = { value: 0 };
  state: 'none' | 'loading' | 'here' | 'failed' = 'none';
  free(): void {
    if (this.map.value !== none) this.map.value.dispose();
    this.map.value = none;
    this.go.value = 0;
    this.state = 'none';
  }
}
const sheets = new Map<SheetName, Sheet>();
const sheetOf = (name: SheetName): Sheet => {
  let s = sheets.get(name);
  if (!s) sheets.set(name, (s = new Sheet()));
  return s;
};

export const control = { on: true, off: typeof location !== 'undefined' && new URLSearchParams(location.search).get('sheets') === '0' };

/** What the materials of a model wear, known by their names; null for a model that is not in the table. */
export function dressOf(names: ReadonlySet<string>): Readonly<Record<string, Wear>> | null {
  if (control.off) return null;
  for (const { all, materials } of Object.values(DRESS)) {
    if ([...names].every((n) => all.includes(n)) && Object.keys(materials).every((n) => names.has(n))) return materials;
  }
  return null;
}

/** Puts the sheet on a material that has the layer already (enrol.ts), before it is compiled. */
export function putOn(m: MeshStandardMaterial, wear: Wear): void {
  const s = sheetOf(wear.sheet), look = LOOKS[wear.sheet], sheet = SHEETS[wear.sheet];
  const k = sheet.mean, own = look.own ?? 1;
  const c = wear.colour ? wear.colour.map((v, i) => v * own + (k[i] as number) * (1 - own)) : [1, 1, 1];
  const uniforms = {
    sfSheet: s.map,
    sfGo: s.go,
    sfUse: { value: new Vector4(...look.use) },
    sfRepeat: { value: wear.repeat ? new Vector2(...wear.repeat) : new Vector2(1 / sheet.meters[0], 1 / sheet.meters[1]) },
    // Own colour over the sheet's average, so that the sheet in it averages the building's colour. a: the same for the shade.
    sfOwn: { value: new Vector4(...(c as [number, number, number]), 1 / sheet.shade) },
    sfMean: { value: new Vector4(1 / k[0], 1 / k[1], 1 / k[2], look.shade) },
    sfPieces: { value: new Vector4(...(look.pieces ?? [1, 1, 0, 0])) },
    sfGroup: { value: new Vector3(...(look.group ?? [1, 1]), look.joints ?? 1) },
  };
  const before = m.onBeforeCompile;
  m.onBeforeCompile = (shader, renderer) => {
    before.call(m, shader, renderer);
    Object.assign(shader.uniforms, uniforms);
  };
  m.defines = { ...m.defines, SF_SHEET: '', ...(wear.repeat ? { SF_COURSES: '' } : {}) };
  m.needsUpdate = true;
}

interface Worn {
  root: Object3D;
  box: Box3 | null;
  names: SheetName[];
}
const worn = new Set<Worn>();

/** Remember where a dressed model stands. */
export function wears(root: Object3D, wear: Readonly<Record<string, Wear>>): void {
  worn.add({ root, box: null, names: [...new Set(Object.values(wear).map((w) => w.sheet))] });
}

export interface SheetSource {
  renderer: WebGLRenderer;
  url(path: string): string;
  track<T>(load: Promise<T>): Promise<T>;
}

async function load(s: Sheet, name: SheetName, from: SheetSource): Promise<void> {
  s.state = 'loading';
  try {
    const { parsePicture } = await import('../app/gltf');
    const sides = await Promise.all(
      ['a', 'b'].map(async (side) => {
        const r = await fetch(from.url(`textures/detail/${name}_${side}.ktx2`));
        if (!r.ok) throw new Error(`${name}_${side}: ${r.status}`);
        return parsePicture(await r.arrayBuffer(), from.renderer);
      }),
    );
    const t = stack(sides);
    t.wrapS = t.wrapT = RepeatWrapping;
    t.colorSpace = NoColorSpace;
    t.minFilter = LinearMipmapLinearFilter;
    t.magFilter = LinearFilter;
    t.anisotropy = Math.min(8, from.renderer.capabilities.getMaxAnisotropy());
    t.needsUpdate = true;
    if ((s.state as string) !== 'loading') return t.dispose(); // let go of while it was on its way
    s.map.value = t;
    s.state = 'here';
  } catch (e) {
    s.state = 'failed';
    console.warn('[surfaces] a sheet did not load, the wall keeps its ordinary look:', e);
  }
}

/** Every few frames: load what is near, free what is far. */
export function tendSheets(eye: Vector3, from: SheetSource): void {
  const near = new Map<SheetName, number>();
  for (const w of worn) {
    if (!w.root.parent) {
      if (w.box) worn.delete(w); // it was in the scene and has been taken out
      continue;
    }
    w.box ??= new Box3().setFromObject(w.root);
    const d = w.box.distanceToPoint(eye);
    for (const n of w.names) near.set(n, Math.min(near.get(n) ?? Infinity, d));
  }
  for (const [n, d] of near) {
    const s = sheetOf(n);
    if (s.state === 'none' && d < NEAR && control.on) void from.track(load(s, n, from));
  }
  for (const [n, s] of sheets) if (s.state === 'here' && (near.get(n) ?? Infinity) > FAR) s.free();
}

/** Every frame: a sheet that has just come fades in over half a second. */
export function fadeSheets(dt: number): void {
  for (const s of sheets.values()) {
    const to = s.state === 'here' && control.on ? 1 : 0;
    s.go.value = !control.on ? 0 : Math.min(to, s.go.value + dt * 2);
  }
}

export function freeSheets(): void {
  for (const s of sheets.values()) s.free();
  worn.clear();
}

export const sheetStats = (): { sheets: string[]; sheetMB: number } => {
  const here = [...sheets].filter(([, s]) => s.state === 'here').map(([n]) => n);
  return { sheets: here, sheetMB: Math.round(here.length * MB * 10) / 10 };
};
