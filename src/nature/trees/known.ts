/**
 * Trees whose species can be told from photographs (looked at, not used), for records of trees.json that only say
 * "broadleaf". Nothing is added or moved here: an entry names the species of the mapped tree that stands within 2.5 m.
 * As soon as trees.json names a species itself, that wins and the entry can go.
 */
import type { Kind } from './placement';

export const KNOWN_TREES: readonly { x: number; z: number; kind: Kind; why: string }[] = [
  { x: -43.1, z: 34.1, kind: 'date_palm', why: 'one of the two Canary Island date palms beside the brick walk to Tower Hall; both 19.3 m high and 4 m wide in the lidar, the same distance from the walk' },
  { x: -50.5, z: 22.0, kind: 'date_palm', why: 'the other one' },
  { x: -21.5, z: 20.2, kind: 'clump_palm', why: 'Mediterranean fan palms south of the portal' },
  { x: -22.4, z: 17.6, kind: 'clump_palm', why: 'the same clump' },
  { x: -26.0, z: 8.5, kind: 'clump_palm', why: 'Mediterranean fan palms north of the portal' },
  { x: -29.5, z: 10.5, kind: 'clump_palm', why: 'the same clump' },
  { x: 24.0, z: 24.5, kind: 'cedar', why: 'the big layered cedar at the south end of Tower Hall' },
  { x: 28.4, z: 26.5, kind: 'cedar', why: 'its top, which the lidar split off' },
  { x: -36.0, z: -23.6, kind: 'cedar', why: 'layered cedar north of the tower' },
  { x: -83.6, z: 14.5, kind: 'cedar', why: 'cedar on the lawn west of the tower' },
  { x: 5.3, z: 23.0, kind: 'cypress', why: 'the dark upright junipers beside the south wing; a cypress comes closest' },
];
