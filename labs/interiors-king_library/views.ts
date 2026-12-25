/** Places to look from, on the building's own grid: u, v, floor, direction counter-clockwise from +u (towards the campus), pitch. */
import type { View } from '../interiors/views';

const YAW = (-34.3 * Math.PI) / 180;
const FLOOR: Record<string, number> = { '1': -0.4, '2': 5.55, '3': 9.95, '4': 14.4, '5': 18.9, '6': 23.3, '7': 27.7, '8': 32.1 };

const at = (u: number, v: number, floor: string | number, yaw: number, pitch = 0, eye = 1.65): View => ({
  eye: [-160.46 + u * Math.cos(YAW) - v * Math.sin(YAW), (typeof floor === 'number' ? floor : FLOOR[floor]!) + eye, -27.2 - (u * Math.sin(YAW) + v * Math.cos(YAW))],
  look: [(((90 - yaw + 34.3) % 360) + 360) % 360, pitch],
});
const free = (v: View): View => ({ ...v, free: true });

export const VIEWS: Record<string, View> = {
  street: at(-58, -9, -0.6, 28, 6),
  city: at(-45.5, 1.0, '1', 4, 5),
  cityback: at(-34, -1.2, '1', 180, 4),
  spine: at(-26, -1.2, '1', 0, 3),
  desk: at(-8, 0.6, '1', -14, 2),
  atrium: at(-3, -3.8, '1', 24, 24),
  up: free(at(4.5, -3.2, '1', 40, 62)),
  escalator: at(-1.4, 1.6, '1', 22, 12),
  lifts: at(-2.2, 7.4, '1', 8, 4),
  stairs: at(-14.5, 8.0, '1', 22, 14),
  passage: at(19.5, -1.2, '1', 0, 1),
  campus: at(39.5, -2.2, '1', 6, 8),
  campusout: at(54, 2.6, -0.24, 190, 6),
  commons: at(27, -14.6, '1', -18, -2),
  periodicals: at(-14, -21, '1', -10, 0),
  children: at(-15.6, 26.5, '1', 172, 0),
  cafe: at(-25.6, -14.4, '1', 215, 0),
  circulation: at(18.4, 5.6, '1', 35, 0),
  browsing: at(28.4, 13.2, '1', 10, 0),
  gallery2: at(-5.6, -1.2, '2', 0, 10),
  end2: at(20, -1.4, '2', 180, 4),
  lounge2: at(-7.2, -1.2, '2', 180, -4),
  gallery3: at(5.2, -7.0, '3', 62, 6),
  lift3: at(1.4, 6.2, '3', 20, 0),
  down4: at(-5.0, -3.0, '4', 14, -28),
  windows4: at(-7, -15, '4', 200, 0),
  tables4: at(20, -13.2, '4', 192, -3),
  end4: at(16.3, -4.6, '4', 22, 2),
  void5: at(3.8, -1.2, '5', 0, 12),
  special5: at(3.0, -1.6, '5', 176, 0),
  stacks6: at(-12, -12.1, '6', 182, 0),
  stackaisle: at(-22.35, -13.4, '6', -90, 0),
  carrels6: at(-35.3, -23.9, '6', -14, -6),
  court6: at(3.2, -2.6, '6', 12, 6),
  bridge7: at(33.8, 2.4, '7', 200, 2),
  reading8: at(-8.6, 2.8, '8', 192, 8),
  reading8b: at(-36.6, -2.6, '8', 8, 10),
  stairs4: at(-9.6, 8.4, '4', 50, 6),
  stairs6: at(-3.6, 9.2, '6', 150, 0),
  underesc: at(13.4, 8.6, '1', 200, 24),
  esc3: at(17.6, 8.6, '3', 200, -14),
  services: at(20.4, -9.6, '1', 48, 14),
  step5: at(-30, -1.2, '5', 180, -4),
  study3: at(-22.0, 19.6, '3', 90, 0),
  corridor5: at(-24, -3.4, '5', 60, 0),
  lobbyup: at(-40.5, 4, '1', 75, 24),
  room6: at(-22.6, 17.2, '6', 60, 0),
};
