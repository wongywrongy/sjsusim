/** Who is made of what: plain data. How somebody looks says nothing about how they are; names, jobs and moods live elsewhere. */
import type { Wear } from './motion';

/** Pieces that together make one person; each is a set of names in pieces.json. */
export interface Recipe {
  id: string;
  pieces: readonly string[];
  /** Colours as on a screen, 0xrrggbb. Folds, seams, dirt and stitches come from the sheets. */
  top: number;
  bottom: number;
  bag: number;
  hair: number;
  /** Multiplies the skin picture. */
  skin: readonly [number, number, number];
}

export const WEAR: Wear = { hip: 0.272, lap: 0.128, heel: [0.112, 0, -0.055], toe: [0.108, 0.006, 0.205] };

export const STUDENT: Recipe = {
  id: 'student',
  pieces: ['head', 'hands', 'eyes', 'lashes', 'hair', 'hoodie', 'hood', 'jeans', 'socks', 'shoes', 'bag'],
  top: 0x788778, bottom: 0x404f69, bag: 0x404145, hair: 0x271d18,
  skin: [0.95, 0.99, 1.08],
};
export const RECIPES: Readonly<Record<string, Recipe>> = { student: STUDENT };
