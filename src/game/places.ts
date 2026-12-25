import type { XZ } from '../../shared/types';

/**
 * What Dusk Run knows about this campus, as data: the quarters by the ids of their buildings, where the light is taken
 * and where it is brought. No lamp positions and no counts; those come from the map (field.ts).
 */
export interface Places {
  quarters: { id: string; name: string; buildings: string[] }[];
  /** Lamps this close to one of a quarter's buildings belong to it, m. */
  reach: number;
  /** Share of a quarter's lamps that must burn. Under 1, so nobody hunts for the last one and a good rider can choose. */
  share: number;
  /** The light is taken from the lamp nearest to this point. */
  home: XZ;
  goal: { building: string; name: string; front: XZ; /** Where the light rises to in the end: x, height above ground, z. */ top: [number, number, number] };
}

export const PLACES: Places = {
  // The core of campus: a loop of four to six minutes. The housing blocks and the Business Tower in the east are left
  // for a longer run; their lamps play all the same.
  quarters: [
    { id: 'washington-square', name: 'Washington Square', buildings: ['w25774768', 'w467837309'] },
    { id: 'king-library', name: 'King Library', buildings: ['w25774796', 'w25774784'] },
    { id: 'clark-hall', name: 'Clark Hall', buildings: ['w411542659', 'w25774774', 'w25774770'] },
    { id: 'engineering', name: 'Engineering', buildings: ['r22601'] },
    { id: 'student-union', name: 'Student Union', buildings: ['w25774831'] },
    { id: 'event-center', name: 'Event Center', buildings: ['w25774723', 'w973338163'] },
    { id: 'duncan-hall', name: 'Duncan Hall', buildings: ['w25774763', 'w1078071070', 'w25774678'] },
    { id: 'spartan-complex', name: 'Spartan Complex', buildings: ['r7974256', 'r22496'] },
    { id: 'dwight-bentel', name: 'Dwight Bentel Hall', buildings: ['w25774674', 'w25774647', 'w25774806'] },
  ],
  reach: 30,
  share: 0.22,
  // On Tower Lawn, straight ahead of where a new player starts; and the lawn front of the tower.
  home: [-12, 32],
  goal: { building: 'w25774628', name: 'Tower Hall', front: [-34, 2], top: [-23, 24, -6] },
};
