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
  'atrium-low': su(37.6, -12.6, LO, 105, 8),
  'atrium-low-n': su(33.2, 3.9, LO, -70, 8),
  'atrium-up': su(42.6, 5.2, UP, -125, -12),
  'atrium-bridge': su(26.9, -9, G, 12, -2),
  'stair-n': su(30.2, -0.6, G, -8, 4),
  'stair-low': su(28.2, 0.6, LO, -14, 6),
  'ring-low': su(42.3, 3.2, LO, -92, 0),
  'gallery-n': su(27, 5.4, G, -6, 0),
};
