/** Floodlights on facades, by building. Plain data: another building is another entry. Heights are above the ground there. */
export interface Flood {
  id: string;
  at: [x: number, height: number, z: number];
  toward: [x: number, height: number, z: number];
  strength: number;
  radius: number;
  /** Cosine of the half angle at which the beam ends. It is brightest in the middle and fades all the way out to here. */
  edge: number;
}

export const FLOODS: Flood[] = [
  // Tower Hall: two on the entrance front, one up the front of the tower, one on the roof beside it for the side toward the lawn.
  { id: 'w25774628:flood:1', at: [-24.9, 0.3, 6.8], toward: [-18.4, 5.2, 4.6], strength: 105, radius: 24, edge: 0.3 },
  { id: 'w25774628:flood:2', at: [-16.4, 0.3, 21.2], toward: [-11.6, 5.2, 15.4], strength: 105, radius: 24, edge: 0.3 },
  { id: 'w25774628:flood:3', at: [-35.4, 0.3, 0.9], toward: [-27.4, 11.5, -4.0], strength: 300, radius: 32, edge: 0.3 },
  { id: 'w25774628:flood:4', at: [-18.2, 11.6, 1.2], toward: [-21.3, 18, -4.2], strength: 95, radius: 18, edge: 0.45 },
];
