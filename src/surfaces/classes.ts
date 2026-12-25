/**
 * WHAT A SURFACE IS MADE OF. One class per kind of wall or roof, found from the material's name, and the numbers the
 * shader reads for it. Plain data: no three.js here.
 *
 * A class says which layer of the detail texture gives the grain, how big it is in the world, and how the surface
 * ages: blotches, streaks under edges, dirt at the foot, joints, painted-over patches.
 */
import { PACK, type PackSetName } from './pack';

export const CLASSES = ['stucco', 'concrete', 'precast', 'panel', 'masonry', 'metal', 'rooftile', 'flatroof', 'stone', 'wood', 'mixed'] as const;
export type SurfaceClass = (typeof CLASSES)[number];

export interface ClassSpec {
  /** Which set of the texture gives normal, height and roughness. */
  set: PackSetName;
  /** Size of one repeat in meters; default: the set's own size (real scale). */
  meters?: number;
  /** Strength of the grain's relief, 0..1.5. */
  relief: number;
  /** How far the roughness swings around the material's own value. */
  rough: number;
  /** Darkening in the hollows of the grain. */
  hollow: number;
  /** Tone change over meters: 0.07 = up to about 7 % lighter or darker. */
  blotch: number;
  /** Streaks under copings, ledges and sills (where the building says where those are). */
  streak: number;
  /** Faint streaks on open wall, with no edge above. */
  weather: number;
  /** Dirt and splash at the foot of a wall. */
  foot: number;
  /** Joints: meters between them along the wall and up the wall (0 = none), and how dark they are. */
  joints: readonly [along: number, up: number, strength: number];
  /** Painted-over patches low on big walls, 0..1. */
  patch: number;
  /** How much of the set's own colour variation shows (high only; needs a colour layer). */
  colour: number;
}

/** First values, set by eye against photos of the campus. Walls there are painted and mostly clean: keep it quiet. */
export const SPECS: Readonly<Record<SurfaceClass, ClassSpec>> = {
  // Sand-finish stucco with control joints every 16 ft and at the floor lines.
  stucco: { set: 'stucco', relief: 0.9, rough: 0.5, hollow: 0.2, blotch: 0.07, streak: 0.12, weather: 0.025, foot: 0.6, joints: [4.88, 3.66, 0.24], patch: 0.6, colour: 0.5 },
  // Cast in place: sheets of formwork 8 ft by 4 ft.
  concrete: { set: 'concrete', relief: 0.8, rough: 0.5, hollow: 0.2, blotch: 0.1, streak: 0.16, weather: 0.035, foot: 0.6, joints: [2.44, 1.22, 0.28], patch: 0.25, colour: 0.7 },
  // Precast panels, sandblasted: wide joints with sealant.
  precast: { set: 'precast', relief: 0.8, rough: 0.5, hollow: 0.24, blotch: 0.07, streak: 0.14, weather: 0.03, foot: 0.55, joints: [3.05, 3.66, 0.5], patch: 0.1, colour: 0.6 },
  // Panels whose joints the model draws itself.
  panel: { set: 'precast', meters: 1.6, relief: 0.5, rough: 0.4, hollow: 0.14, blotch: 0.05, streak: 0.12, weather: 0.03, foot: 0.5, joints: [0, 0, 0], patch: 0, colour: 0.4 },
  // Brick and block that bring their own picture of the courses: only the grit of the faces is added.
  masonry: { set: 'concrete', meters: 0.9, relief: 0.55, rough: 0.5, hollow: 0.14, blotch: 0.08, streak: 0.08, weather: 0.03, foot: 0.5, joints: [0, 0, 0], patch: 0, colour: 0 },
  // Painted metal and trim.
  metal: { set: 'metal', relief: 0.4, rough: 0.5, hollow: 0.03, blotch: 0.03, streak: 0.07, weather: 0.02, foot: 0.16, joints: [0, 0, 0], patch: 0, colour: 0 },
  // Clay tile that brings its own picture.
  rooftile: { set: 'precast', meters: 1.0, relief: 0.6, rough: 0.5, hollow: 0.16, blotch: 0.12, streak: 0.06, weather: 0.03, foot: 0.2, joints: [0, 0, 0], patch: 0, colour: 0 },
  // Cap sheet and ballast.
  flatroof: { set: 'flatroof', relief: 1.0, rough: 0.5, hollow: 0.3, blotch: 0.14, streak: 0, weather: 0, foot: 0, joints: [0, 0, 0], patch: 0, colour: 0.6 },
  // Stone facing in slabs.
  stone: { set: 'precast', meters: 1.4, relief: 0.5, rough: 0.5, hollow: 0.12, blotch: 0.06, streak: 0.11, weather: 0.03, foot: 0.5, joints: [1.2, 0.6, 0.35], patch: 0, colour: 0.5 },
  wood: { set: 'wood', relief: 0.8, rough: 0.5, hollow: 0.2, blotch: 0.08, streak: 0.08, weather: 0.03, foot: 0.45, joints: [0, 0, 0], patch: 0, colour: 0 },
  // One picture for walls, signs and glass together (atlases, palettes): wear only, and the shader leaves the smooth parts alone.
  mixed: { set: 'metal', relief: 0.3, rough: 0.2, hollow: 0.03, blotch: 0.05, streak: 0.11, weather: 0.03, foot: 0.45, joints: [0, 0, 0], patch: 0, colour: 0 },
};

/** Names that the rules below would get wrong. Full material name, lower case. */
const TABLE: Readonly<Record<string, SurfaceClass | null>> = {
  garage_deck: 'concrete',
  garage_conc: 'concrete',
  garage_paint: 'mixed',
  statue_stand: 'concrete',
  statue_figures: null,
  statue_plaque: null,
  sweeney_panel: 'metal',
  sweeney_white: 'stucco',
  ec_tile: 'masonry',
  eng_tile: 'masonry',
  eng_tile_light: 'masonry',
  clark_tile: 'masonry',
  duncan_paving: 'concrete',
  ec_paving: 'concrete',
  rc_planks: 'wood',
};

/** In order: the first rule that matches wins. `null` = leave the material alone. */
const RULES: readonly (readonly [RegExp, SurfaceClass | null])[] = [
  [/glass|leaf|ivy|soil|water|lamp|solar|night|rooms|inside|figure|plaque|sign|letter|logo|emis/, null],
  [/atlas|palette|fitting|_far$/, 'mixed'],
  [/brick|block|cmu/, 'masonry'],
  [/stone|granite|marble|travertine/, 'stone'],
  [/wood|timber|plank|cedar|shingle/, 'wood'],
  [/roof_?tile|(^|_)tile|terra|clay/, 'rooftile'],
  [/roof|gravel|membrane|ballast/, 'flatroof'],
  [/precast/, 'precast'],
  [/panel|spandrel/, 'panel'],
  [/conc|cement|step|stair|paving|pave|deck|ramp|curb|slab/, 'concrete'],
  [/metal|steel|frame|rail|louver|louvre|trim|rib|screen|canopy|sheet|alum|gutter|pipe|door|mullion|fit$|paint/, 'metal'],
  [/stucco|plaster|wall|facing|cream|khaki|tan|white|ochre|salmon|pink|sage|taupe|maroon|grey|gray|brown|beige|buff|gold|navy|dark/, 'stucco'],
];

/** The facade kit's families (`facade:<family>`). Glass and the open decks of garages are left alone. */
const KIT: Readonly<Record<string, SurfaceClass | null>> = {
  brick: 'masonry', concrete: 'concrete', stucco: 'stucco', siding: 'wood', shingle: 'rooftile', tile: 'rooftile', gravel: 'flatroof', metal: 'metal', paint: 'metal', glass: null, void: null,
};

/**
 * Class of a material, from its name. Unknown names get 'mixed': wear, hardly any grain, and nothing on smooth or
 * metallic parts, which is safe on anything.
 */
export function classOf(name: string): SurfaceClass | null {
  const n = name.toLowerCase();
  if (n.startsWith('facade:')) return KIT[n.slice(7)] ?? null;
  if (Object.hasOwn(TABLE, n)) return TABLE[n] as SurfaceClass | null;
  for (const [rule, cls] of RULES) if (rule.test(n)) return cls;
  return 'mixed';
}

/** The four vectors the shader reads for a class (see chunks.ts for what each component is). */
export function classUniforms(cls: SurfaceClass, spec: ClassSpec = SPECS[cls]): [number[], number[], number[], number[]] {
  const set: { detail: number; colour: number; meters: number } = PACK.sets[spec.set];
  const colour = spec.colour > 0 ? set.colour : -1;
  return [
    [set.detail, 1 / (spec.meters ?? set.meters), spec.relief, spec.rough],
    [spec.hollow, spec.blotch, spec.streak, spec.foot],
    [spec.joints[0], spec.joints[1], spec.joints[2], spec.patch],
    [colour, colour < 0 ? 0 : spec.colour, 0, spec.weather],
  ];
}

/**
 * The direction of the street grid, from the outlines of the buildings: the angle (radians, in the x-z plane) that
 * most wall length runs along, between -45 and 45 degrees. The texture is laid along it, so walls on the grid get it
 * undistorted.
 */
export function gridAngle(outlines: Iterable<readonly (readonly [number, number])[]>): number {
  let sx = 0;
  let sy = 0;
  for (const ring of outlines) {
    for (let i = 0; i < ring.length; i++) {
      const a = ring[i] as readonly [number, number];
      const b = ring[(i + 1) % ring.length] as readonly [number, number];
      const dx = b[0] - a[0];
      const dz = b[1] - a[1];
      const len = Math.hypot(dx, dz);
      if (len < 2) continue;
      const t = 4 * Math.atan2(dz, dx);
      sx += len * Math.cos(t);
      sy += len * Math.sin(t);
    }
  }
  return sx === 0 && sy === 0 ? 0 : Math.atan2(sy, sx) / 4;
}
