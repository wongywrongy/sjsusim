/** Places to look from, on the building's own grid: u, v, floor height, direction counter-clockwise from +u (towards 9th Street), pitch. */
import type { View } from '../interiors/views';

const YAW = (30.7 * Math.PI) / 180;
const UP = 6.25;

const at = (u: number, v: number, floor: number, yaw: number, pitch = 0, eye = 1.65): View => ({
  eye: [286.42 + u * Math.cos(YAW) - v * Math.sin(YAW), floor + eye, -3.63 - (u * Math.sin(YAW) + v * Math.cos(YAW))],
  look: [(((90 - yaw - 30.7) % 360) + 360) % 360, pitch],
});
const free = (v: View): View => ({ ...v, free: true });

export const VIEWS: Record<string, View> = {
  terrace: at(-41, -27, UP, 30, 4),
  entry: at(-31.5, -16.2, UP, 8, 1),
  foyer: at(-25, -9, UP, 90, 1),
  bowl: at(-21.4, -3.6, UP, 6, 2),
  reveal: at(-24.6, -3.6, UP, 4, 1),
  aisle: at(21.39, -26.6, UP, 90, -4),
  row: at(9, -19, 3.2, 58, 2),
  court: at(-1, 0.85, 0.05, 0, 9),
  courtback: at(41, 0.85, 0.05, 180, 10),
  corner: at(6, 6, 0.05, 222, 10),
  roof: free(at(14, -4, 0.05, 40, 48)),
  north: at(30.24, 28.4, UP, -112, -4),
  east: at(45, -26, UP, 148, -2),
  arm: at(3, -30.8, UP, 0, 2),
  arm2: at(50, 32.4, UP, 180, 2),
  way: at(-9.5, -13.6, 0.05, 42, 6),
  hall: at(-18.6, -17.2, 0.05, -34, 0),
  lobby: at(-46, 12.6, 0.17, -20, 0),
  passage: at(-39.5, 14, 0.17, 0, 0),
  out: at(-24.4, -14.4, UP, 218, 0),
};
