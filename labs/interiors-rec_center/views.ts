/** Places to look from, in the building's own grid: u toward the campus east side, v toward the paseo. */
import type { View } from '../interiors/views';

const T = (30.67 * Math.PI) / 180;
const [COS, SIN] = [Math.cos(T), Math.sin(T)];
export const [G, S] = [0.17, 5.65];

/** u, v, floor height; `yaw` counter-clockwise from +u (0 looks east along the gym, 90 at the paseo). */
export const rc = (u: number, v: number, h: number, yaw: number, pitch = 0, eye = 1.65): View => ({
  eye: [301.4 + u * COS - v * SIN, h + eye, 87.75 - (u * SIN + v * COS)],
  look: [(((90 - yaw - 30.67) % 360) + 360) % 360, pitch],
  free: true,
});

export const VIEWS: Record<string, View> = {
  outside: rc(-46, 44, 0, -48, 5),
  paseo: rc(8, 45, 0, -130, 4),
  doors: rc(-35.0, 30.2, 0.1, -42, 4),
  lobby: rc(-31.6, 27.0, G, -62, 5),
  glow: rc(-33.4, 25.6, G, 28, 6),
  gates: rc(-28.6, 24.0, G, -20, 6),
  stair: rc(-27.0, 13.0, G, 32, 9),
  fitness: rc(-24.5, 5.0, G, 12, 8),
  void: rc(-14.5, 26.5, S, -118, -8),
  climbing: rc(-37.5, 15.0, G, -140, 16),
  'climbing-wide': rc(-48.8, 14.8, G, -28, 12),
  'climbing-north': rc(-42.0, 10.5, G, 80, 7),
  lounge: rc(-32.0, 1.5, G, 128, 8),
  balcony: rc(-37.0, 9.0, S, 168, -6),
  gym: rc(3.6, 4.2, G, 27, 7),
  'gym-far': rc(55.0, 27.0, G, 204, 6),
  benches: rc(12.0, 26.0, G, 215, 1),
  corridor: rc(2.0, -1.3, G, 4, 3),
  track: rc(2.0, 31.9, S, 2, 1),
  'track-curve': rc(44.0, 31.6, S, -14, 0),
  'track-south': rc(30.0, 1.0, S, 168, 2),
  'track-end': rc(40.0, 31.8, S, 1, 2),
  east: rc(56.0, 26.0, S, -100, 2),
  court: rc(-31.0, -4.0, G, 232, 9),
  'court-goal': rc(-39.2, -20.0, G, 270, 4),
  machines: rc(-26.0, -3.0, G, -35, 3),
  pool: rc(-6.0, -10.0, G, -70, 3),
  cardio: rc(4.6, -4.2, S, -38, 2),
  'cardio-glass': rc(8.0, -18.4, S, -24, 0),
  curve: rc(-24.0, -16.0, S, -60, 1),
  studio: rc(-25.5, -5.4, S, -58, 2),
  bags: rc(-7.8, -5.6, S, 232, 3),
  bay: rc(-24.0, -34.0, S, 212, 1),
  multi: rc(50.0, -4.0, G, 238, 3),
  deck: rc(-6.0, -36.0, G, 84, 7),
  terrace: rc(-43.0, 19.4, S, 20, 2),
};
