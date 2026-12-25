/**
 * Ground surface classes and how each one looks. Pure data, no three.js.
 *
 * Every point of the world belongs to exactly one class (see partition.ts), so
 * surfaces never overlap and never z-fight.
 */

export const SURF = {
  /** Planting bed under trees and shrubs: bark mulch and leaf litter. The fill inside campus. */
  base: 0,
  lawn: 1,
  /** Cast concrete walk. */
  concrete: 2,
  /** Concrete laid as large scored plates: the pedestrian malls. */
  plates: 3,
  /** Brick pavers. */
  pavers: 4,
  /** Asphalt at walking level: cycle tracks, asphalt paths. */
  asphalt: 5,
  /** Street carriageway, lowered below the sidewalk. */
  road: 6,
  /** Parking lot and service lane asphalt, at carriageway level. */
  parking: 7,
  /** Concrete curb top, at sidewalk level. */
  curb: 8,
  /** Ground under a building footprint. Hidden by the building; closes arcades and porches. */
  slab: 9,
  /** Sports court. */
  court: 10,
  /** Fountain basin or pool. */
  water: 11,
  /** Planted garden bed. */
  garden: 12,
  /** Bare compacted earth. */
  soil: 13,
  /** Area taken by a flight of steps; the steps mesh fills it. */
  steps: 14,
  /** Fill outside campus where nothing is mapped: private lots, mostly paved. */
  urban: 15,
  /** Fill inside mapped residential blocks: dry yard grass, no blades. */
  yard: 16,
  /** Mulch ring or pit around a tree trunk. */
  treeWell: 17,
} as const;

export type SurfName = keyof typeof SURF;
export type SurfId = (typeof SURF)[SurfName];
export const SURF_COUNT = 18;
export const SURF_NAMES: SurfName[] = Object.keys(SURF).sort((a, b) => SURF[a as SurfName] - SURF[b as SurfName]) as SurfName[];

/** Texture array layers, in the order the ground material loads them. */
export const TEX = { grass: 0, concrete: 1, pavers: 2, asphalt: 3, mulch: 4, soil: 5 } as const;
export const TEX_NAMES = ['grass', 'concrete', 'pavers', 'asphalt', 'mulch', 'soil'] as const;

/** Bits of the per-vertex flag value. */
export const FLAG = {
  /** Break tiling by blending two rotated samples. For surfaces with no structure. */
  stochastic: 1,
  /** Draw scored joints every `joint` meters. */
  joints: 2,
  /** Lawn: soil shows through at the edge, dry patches. */
  lawn: 4,
  /** Glossy and dark: water. */
  water: 8,
  /** Vertical face (curb or step riser): uv is (along, up). */
  wall: 16,
} as const;

export type RGB = [number, number, number];

export interface SurfaceLook {
  layer: number;
  /** Meters covered by one repeat of the texture: the real size of the photographed patch. */
  tile: number;
  /**
   * The colour this surface has from a distance: linear albedo. The texture is divided by its own mean
   * colour and multiplied by this, so it only supplies the pattern, never the overall colour.
   */
  color: RGB;
  flags: number;
  /** Meters above (+) or below (-) the terrain. */
  yOffset: number;
  /** Spacing of scored joints in meters, when FLAG.joints is set. */
  joint: number;
  /** Roughness at the smoothest and at the roughest value of the roughness map. */
  rough: [number, number];
  /** How much of the texture's contrast is kept, 0..1. */
  contrast: number;
  /** True when a player walks here at carriageway level (for the height query). */
  walkable: boolean;
}

/** How far the carriageway sits below the sidewalk. A US curb reveal is 5 to 6 inches. */
export const CURB_DROP = 0.14;
export const CURB_WIDTH = 0.15;

/** Real size in meters of each texture layer's photographed patch (ground.json repeats these). */
const TILE = { grass: 1.4, concrete: 2.0, pavers: 1.98, asphalt: 4.04, mulch: 2.0, soil: 2.0 } as const;
/**
 * Paving slabs lay the concrete texture down this small: its brush lines, 12 mm apart at the photographed size, come
 * out 3.7 mm apart, which is a broom finish. The ground material hides the repeat (own start and direction per slab).
 */
const BROOM_TILE = 0.62;

/**
 * The paving of the 7th Street paseo (El Paseo de Cesar E. Chavez) between its two cross rows of palms, measured on the
 * 2026 city aerial (6 cm per pixel) with .tmp/nature/paseo/measure*.py: the layout, no pixels.
 * A field of square slabs set on their corners, a small tile let in at every second crossing both ways, and a grey
 * band all round in which the palms stand. Drawn by the ground material on the `plates` surface inside this box,
 * until the paseo gets a surface id of its own.
 */
export const PASEO_7TH = {
  /** Middle of the diamond field, world meters (x, z). */
  center: [147.28, -50.43] as [number, number],
  /** Compass bearing of its long axis in degrees; the joints run 45 degrees to either side of it. */
  bearing: 329.19,
  /** Half the field across (15 half diagonals) and along (88 half diagonals), meters. */
  halfWidth: 7.572,
  halfLength: 44.42,
  /** Width of the band round the field, meters. 3.3 to 3.7 on the aerial; its own joints are not measured. */
  border: 3.3,
  /** Distance between parallel joints: the side of a slab. Corner to corner it is 2.019 m. */
  pitch: 1.4277,
  /** Where the joints lie at the centre, in pitches along the two joint directions; tiles sit where both counts are even. */
  phase: [0.25, 0.25] as [number, number],
  /** Side of the inlaid tile, meters (0.36 to 0.42 on the aerial and a photo). */
  inlay: 0.39,
} as const;

const look = (layer: number, tile: number, color: RGB, flags = 0, yOffset = 0, joint = 0, rough: [number, number] = [0.72, 0.96], contrast = 1): SurfaceLook => ({
  layer,
  tile,
  color,
  flags,
  yOffset,
  joint,
  rough,
  contrast,
  walkable: true,
});

/**
 * Mown, watered lawn seen from standing height. The grass blades take their colour from this too.
 * Darker and greyer than a first guess: under the Light track's sun the earlier (0.068, 0.132, 0.028) glowed.
 */
export const LAWN_COLOR: RGB = [0.056, 0.094, 0.03];
/** Earth at a lawn's cut edge and between thin blades. */
export const LAWN_SOIL_COLOR: RGB = [0.105, 0.078, 0.05];

const MATT: [number, number] = [0.86, 1.0];

export const LOOKS: Record<SurfId, SurfaceLook> = {
  [SURF.base]: look(TEX.mulch, TILE.mulch, [0.1, 0.066, 0.042], FLAG.stochastic, 0, 0, MATT),
  [SURF.lawn]: look(TEX.grass, TILE.grass, LAWN_COLOR, FLAG.stochastic | FLAG.lawn, 0, 0, [0.78, 0.98]),
  [SURF.concrete]: look(TEX.concrete, BROOM_TILE, [0.34, 0.33, 0.3], FLAG.joints, 0, 1.5, [0.7, 0.95], 0.75),
  [SURF.plates]: look(TEX.concrete, BROOM_TILE, [0.38, 0.365, 0.33], FLAG.joints, 0, 3.0, [0.7, 0.95], 0.75),
  [SURF.pavers]: look(TEX.pavers, TILE.pavers, [0.25, 0.118, 0.085], 0, 0, 0, [0.62, 0.94]),
  [SURF.asphalt]: look(TEX.asphalt, TILE.asphalt, [0.15, 0.15, 0.15], FLAG.stochastic, 0, 0, [0.78, 0.97]),
  [SURF.road]: look(TEX.asphalt, TILE.asphalt, [0.092, 0.092, 0.097], FLAG.stochastic, -CURB_DROP, 0, [0.74, 0.97]),
  [SURF.parking]: look(TEX.asphalt, TILE.asphalt, [0.115, 0.115, 0.115], FLAG.stochastic, -CURB_DROP, 0, [0.78, 0.97]),
  [SURF.curb]: look(TEX.concrete, TILE.concrete, [0.4, 0.4, 0.38], 0, 0, 0, [0.7, 0.95], 0.6),
  [SURF.slab]: look(TEX.concrete, TILE.concrete, [0.3, 0.3, 0.29], 0, 0, 0, [0.7, 0.95], 0.6),
  [SURF.court]: look(TEX.asphalt, TILE.asphalt, [0.085, 0.2, 0.125], 0, 0, 0, [0.7, 0.9], 0.35),
  [SURF.water]: look(TEX.concrete, TILE.concrete, [0.02, 0.07, 0.09], FLAG.water, -0.1, 0, [0.08, 0.12], 0),
  [SURF.garden]: look(TEX.mulch, TILE.mulch, [0.08, 0.062, 0.04], FLAG.stochastic, 0, 0, MATT),
  [SURF.soil]: look(TEX.soil, TILE.soil, [0.19, 0.14, 0.09], FLAG.stochastic, 0, 0, MATT),
  [SURF.steps]: look(TEX.concrete, TILE.concrete, [0.36, 0.35, 0.32], 0, 0, 0, [0.7, 0.95], 0.6),
  [SURF.urban]: look(TEX.concrete, BROOM_TILE, [0.27, 0.27, 0.26], FLAG.joints, 0, 3.0, [0.7, 0.95], 0.6),
  // the lawn's green, texture and patches (no edge band, no blades: only SURF.lawn has those)
  [SURF.yard]: look(TEX.grass, TILE.grass, LAWN_COLOR, FLAG.stochastic | FLAG.lawn, 0, 0, [0.78, 0.98]),
  [SURF.treeWell]: look(TEX.mulch, TILE.mulch, [0.09, 0.06, 0.04], FLAG.stochastic, 0, 0, MATT),
};
