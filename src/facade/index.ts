/**
 * Facade kit: procedural buildings from manifest entries.
 *
 * This entry point is plain TypeScript (no three.js, no DOM) and runs in Node and in the browser.
 * The three.js side lives in `./three` (adapter, batches, GameSystem) and `./materials`.
 * See README.md in this folder.
 */
export { buildFacade, buildFacadeDetailed, type FacadeBuild, type FacadeStats } from './core/build';
export { FOOT_DEPTH, FOOT_MARGIN, type FacadeOptions } from './core/plan';
export { doorLeaves, doorsByBuilding, facadeDoors, facadeDoorsDetailed, manifestDoors, type DoorLeaf, type DoorOptions, type DoorReport } from './core/doors';
export { STYLE_KEYS, freeWall, resolveStyleKey, type StyleKey } from './core/styles';
export { roofColorsFrom, sameWallPairs, wallColors, wallNeighbours, type WallColorOptions, type WallNeighbours } from './core/variety';
export { MATERIALS, materialDef, type Family, type MaterialDef } from './core/palette';
export { ROOM } from './core/walls';
