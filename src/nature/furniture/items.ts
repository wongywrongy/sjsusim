/**
 * Street furniture as plain data: what stands where. No three.js, no models.
 *
 * The list is what the game knows about furniture; the furniture system only draws it. Anything that
 * needs a bench to sit on or a rack to park at reads this list, with or without the GLBs loaded.
 */

/** Kinds placed from the map (points.json, areas.json), with models of our own. */
export const FURNITURE_KINDS = ['bench', 'picnic_table', 'lamp_post', 'bike_rack', 'waste_bin', 'bollard'] as const;
/**
 * Kinds of the campus props track: its models (public/models/landmarks/campus_props/) at the spots it
 * surveyed (public/models/nature/furniture/campus_props.json). A mapped waste bin is drawn as a `precast_bin`.
 */
export const PROP_KINDS = ['mall_lamp', 'mall_lamp_blue', 'plaza_lamp', 'globe_lamp', 'path_bollard_light', 'emergency_phone', 'precast_bin', 'recycling_bin', 'round_planter'] as const;
/**
 * The city's own street things, with models of our own, standing exactly where the city's lists have
 * them (street.ts): street lights on a mast with an arm over the roadway, and parking meters with one
 * head or two.
 */
export const STREET_KINDS = ['street_light', 'parking_meter', 'parking_meter_twin'] as const;
export type FurnitureKind = (typeof FURNITURE_KINDS)[number] | (typeof PROP_KINDS)[number] | (typeof STREET_KINDS)[number];
export const ALL_FURNITURE_KINDS: readonly FurnitureKind[] = [...FURNITURE_KINDS, ...PROP_KINDS, ...STREET_KINDS];

/** Tall lamps: they light the ground (lamps.ts) and their shadows are missed when they are gone. */
export const LAMP_KINDS: ReadonlySet<FurnitureKind> = new Set(['lamp_post', 'mall_lamp', 'mall_lamp_blue', 'plaza_lamp', 'globe_lamp']);

export interface FurnitureItem {
  /**
   * Stable across rebuilds of the data: the id in points.json ("n5681153706"), with ":<n>" added for
   * the hoops of one bike rack and for the bollards of one mapped row ("w690645211:3"); for a surveyed
   * spot the id the campus props track gave it ("chavez_w_03"); for a street light or a parking meter
   * the id of its point ("city-light-214680").
   */
  id: string;
  kind: FurnitureKind;
  /** World position of the middle of its footprint, in meters. */
  x: number;
  z: number;
  /** Height of the ground under it. 0 until the furniture system has stood it on the drawn ground. */
  y: number;
  /** Compass bearing its front faces, in degrees: 0 north (-Z), 90 east (+X). */
  bearing: number;
  /**
   * How much the model is stretched along its own side, height and front. Only a street light has it:
   * one model serves every height and arm length in the city's list ([1, 9.9 / 9.6, 1.8 / 2.4]).
   */
  scale?: [number, number, number];
}

/** Everything that is placed, sorted by id. Filled in place by the furniture system; empty until then. */
export const furnitureItems: FurnitureItem[] = [];
