/**
 * Street furniture as plain data: what stands where. No three.js, no models.
 *
 * The list is what the game knows about furniture; the furniture system only draws it. Anything that
 * needs a bench to sit on or a rack to park at reads this list, with or without the GLBs loaded.
 */

export const FURNITURE_KINDS = ['bench', 'picnic_table', 'lamp_post', 'bike_rack', 'waste_bin', 'bollard'] as const;
export type FurnitureKind = (typeof FURNITURE_KINDS)[number];

export interface FurnitureItem {
  /**
   * Stable across rebuilds of the data: the id in points.json ("n5681153706"), with ":<n>" added for
   * the hoops of one bike rack and for the bollards of one mapped row ("w690645211:3").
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
}

/** Everything that is placed, sorted by id. Filled in place by the furniture system; empty until then. */
export const furnitureItems: FurnitureItem[] = [];
