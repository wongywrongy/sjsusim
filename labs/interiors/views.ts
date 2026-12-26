/** Places to look from. `eye` is the camera in the world; `look` is bearing and pitch in degrees. */
export interface View {
  eye: [number, number, number];
  look: [number, number];
  /** The camera stays exactly here instead of on the player's eyes. */
  free?: boolean;
  /** Lens of a reference photo in pixels: size, focal length, principal point. */
  lens?: { w: number; h: number; f: number; cx: number; cy: number };
}

const COS = Math.cos((30.65 * Math.PI) / 180);
const SIN = Math.sin((30.65 * Math.PI) / 180);

/** From the Student Union's own grid: u, v, floor height; `yaw` counter-clockwise from +u. */
export const su = (u: number, v: number, h: number, yaw: number, pitch = 0, eye = 1.7): View => ({
  eye: [225.69 + u * COS - v * SIN, h + eye, -139.98 - (u * SIN + v * COS)],
  look: [(((90 - yaw - 30.65) % 360) + 360) % 360, pitch],
});

const LO = -4.1;
const G = 0.36;
const UP = 4.7;

export const VIEWS: Record<string, View> = {
  // cameras solved from two public photos; the photos themselves are in refs/ and are only looked at
  'photo-07': { eye: [259.1, 1.91, -164.0], look: [199.75, -0.7], lens: { w: 1410, h: 1410, f: 845, cx: 887, cy: 573 } },
  'photo-vertical': { eye: [256.2, 1.7, -163.2], look: [149.35, 2.1], lens: { w: 1280, h: 1707, f: 1460, cx: 594, cy: 842 } },
  atrium: su(43.2, -14.5, G, 118, -4),
  'atrium-low': su(42.6, -14.0, LO, 128, 6),
  'atrium-low-n': su(33.2, 3.9, LO, -70, 8),
  'atrium-up': su(42.6, 5.2, UP, -125, -12),
  'atrium-bridge': su(26.9, -9, G, 12, -2),
  'stair-n': su(30.2, -0.6, G, -8, 4),
  'stair-low': su(28.2, 0.6, LO, -14, 6),
  'ring-low': su(42.3, 3.2, LO, -92, 0),
  'gallery-n': su(27, 5.4, G, -6, 0),
  // the way through the building
  'street-south': su(-4.6, -27.5, G, 90, 2),
  'south-in': su(-4.6, -20.6, G, 84, 1),
  info: { ...su(3.5, -20.6, G, 100, 0), free: true },
  'link-north': su(-3.4, 6.4, G, -100, 4),
  'link-stair': su(-9.6, -11.5, G, 200, 6),
  'link-up': su(4.6, 8.4, UP, -120, -6),
  drop: su(-12.5, -1.0, G, 182, -5),
  square: su(-24.5, -2.0, -0.45, 172, 0),
  'square-counters': su(-52, 5.4, -0.45, 80, 0),
  'square-west': su(-66, 2.0, -0.45, -22, 0),
  market: su(-64.0, 15.0, -0.45, 160, 0),
  'west-in': su(-95.6, -4.1, -0.93, 0, 1),
  corridor: su(7.2, -19.6, G, 0, 0),
  'corridor-e': su(43.5, -19.2, G, 180, 0),
  study: su(8.0, 0.4, G, -78, -2),
  north: su(3.4, 4.6, G, 0, 0),
  bookstore: su(54.6, -20.2, G, 74, 4),
  'bookstore-in': su(55.7, -14.4, G, 95, 2),
  'bookstore-stair': su(57.9, 18.6, G, 218, 6),
  'bookstore-desk': su(50.5, 20.4, G, 88, 0),
  textbooks: su(44.0, 14.6, LO, 10, 4),
  'east-lobby': su(72.6, -18.2, G, 4, 0),
  'east-in': su(98.2, -19.4, G, 178, 0),
  'upper-s': su(7.0, -19.4, UP, 0, 0),
  'east-way': su(75.0, -19.0, G, 180, 0),
  // lower level
  bowling: su(28.6, -24.6, LO, 165, 3),
  lanes: su(16.0, -21.9, LO, 92, 3),
  'bowling-seats': su(17.2, -19.3, LO, -128, 0),
  'bowling-west': su(16.4, -20.6, LO, 137, 5),
  snack: su(31.2, -23.5, LO, -4, 0),
  'snack-corner': su(39.4, -21.6, LO, -84, -2),
  billiards: su(56.9, -26.5, LO, 178, 2),
  'billiards-north': su(53.0, -28.3, LO, 80, 4),
  coffee: su(57.8, -12.0, LO, 195, 0),
  'coffee-in': su(44.5, -6.0, LO, -35, 0),
  // ballroom side of the upper level
  foyer: su(-22.5, -10.6, UP, 172, 0),
  'foyer-w': su(-94.5, -4.0, UP, -6, 0),
  ballroom: su(-30.0, 8.0, UP, 178, 2),
  'ballroom-w': su(-66.0, 9.6, UP, 0, 2),
  'ballroom-seats': su(-49.0, 1.4, UP, 155, 0),
  'ballroom-in': su(-50.5, -8.6, UP, 90, 2),
  meeting: su(6.9, 1.4, UP, -35, 0),
  // up the open stair and along the foyer from the link
  'link-west': su(-13.4, -11.0, UP, 176, 0),
};
