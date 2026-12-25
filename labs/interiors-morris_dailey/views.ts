/** Places to look from, in the building's own grid: u toward the stage, v toward house left. */
import type { View } from '../interiors/views';

const T = (31.0374 * Math.PI) / 180;
const COS = Math.cos(T);
const SIN = Math.sin(T);
const AX = -0.89;

/** u, v, floor height; `yaw` counter-clockwise from +u (0 looks at the stage, 90 at the north windows). */
export const md = (u: number, v: number, h: number, yaw: number, pitch = 0, eye = 1.65): View => ({
  eye: [0.76 + u * COS - v * SIN, h + eye, -1.29 - (u * SIN + v * COS)],
  look: [(((90 - yaw - 31.0374) % 360) + 360) % 360, pitch],
  free: true,
});

export const VIEWS: Record<string, View> = {
  outside: md(-27.5, AX + 2.4, 0.21, -9, 9),
  portal: md(-24.5, AX, 0.4, 0, 5),
  lobby: md(-18.3, AX, 1.11, 0, 2),
  'lobby-back': md(-10.3, AX - 1.2, 1.11, 172, 4),
  stairs: md(-11.0, -3.4, 1.11, 132, 10),
  foyer: md(-10.6, 4.6, 5.39, 205, 0),
  rear: md(-8.8, AX, 1.11, 0, 3),
  aisle: md(-1.0, AX - 5.85, 0.6, 5, 4),
  hall: md(0.6, AX + 1.2, 1.2, 0, 7),
  windows: md(6, -8.5, 0.3, 74, 12),
  'windows-south': md(11, 7.5, 0.21, 252, 14),
  ceiling: md(15.2, AX, 0.21, 168, 26),
  balcony: md(-8.7, AX + 3, 5.39, -3, -6),
  'balcony-side': md(-2.6, -12.4, 4.39, 38, 2),
  stage: md(18.2, AX + 1.4, 1.36, 176, 4),
  'stage-close': md(13.9, AX - 1, 0.21, 10, 8),
  ramp: md(13.8, 3.2, 0.21, 40, 2),
  seats: md(9.6, AX - 5.9, 0.21, 165, -12),
  // roughly where the three public photos were taken (they are only looked at, in refs/)
  'photo-north': md(-2.5, -5.5, 1.11, 38, 9),
  'photo-south': md(1.5, 9.5, 0.4, -52, 14),
  'photo-stage': md(-6.5, 2.5, 1.11, -6, 6),
};
