/**
 * Small things people carry and put down: trays, cups, bags, laptops, phones. All kinds are one instanced draw: the shapes
 * lie in one texture, cut into pieces of the same size, and an instance is one piece. Only the sculpture, which casts a
 * shadow, is a mesh of its own.
 */
import {
  BoxGeometry, BufferGeometry, CanvasTexture, CatmullRomCurve3, CircleGeometry, Color, ConeGeometry, CylinderGeometry, DataTexture, DynamicDrawUsage, Float32BufferAttribute, FloatType, Group, InstancedBufferAttribute, InstancedMesh, type Matrix4, MeshBasicMaterial, MeshStandardMaterial, Quaternion, SphereGeometry, TorusGeometry, TubeGeometry, Vector3,
} from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { type RoomLight, lightRooms } from '../room-light';

/** White takes the colour of the one thing; everything else stays as it is. */
function part(g: BufferGeometry, color: number, x: number, y: number, z: number, tilt = 0, turn = 0): BufferGeometry {
  g = g.index ? g.toNonIndexed() : g;
  g.deleteAttribute('uv');
  if (tilt) g.rotateX(tilt);
  if (turn) g.rotateY(turn);
  g.translate(x, y, z);
  const c = new Color(color), n = g.getAttribute('position').count;
  const a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) a.set([c.r, c.g, c.b], i * 3);
  g.setAttribute('color', new Float32BufferAttribute(a, 3));
  return g;
}
const box = (w: number, h: number, d: number) => new BoxGeometry(w, h, d);
const tubeOf = (pts: [number, number, number][], r: number, color: number) => part(new TubeGeometry(new CatmullRomCurve3(pts.map((p) => new Vector3(...p))), 7, r, 7), color, 0, 0, 0);
/** Letters of five rows, three wide: enough for a table at a distance. */
const LETTERS: Record<string, string> = { F: '111100110100100', R: '110101110101101', E: '111100110100111', O: '111101101101111', D: '110101101101110' };
function word(text: string, x: number, y: number, z: number, u: number, color: number): BufferGeometry[] {
  return [...text].flatMap((c, i) => [...LETTERS[c]!].flatMap((b, k) => (b === '1' ? [part(box(u * 2, u * 2, 0.006), color, x + (i * 4 + (k % 3)) * u * 2, y - Math.floor(k / 3) * u * 2 + u * 2, z)] : [])));
}
/** A bar from one point to another. */
function rod(a: readonly [number, number, number], b: readonly [number, number, number], r: number, color: number, n = 6): BufferGeometry {
  const from = new Vector3(...a), d = new Vector3(...b).sub(from), long = d.length();
  const g = new CylinderGeometry(r, r, long, n, 1, true).translate(0, long / 2, 0).applyQuaternion(new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), d.normalize()));
  return part(g, color, ...a);
}
const wheel = (r: number, x: number, z: number, tube: number, spokes: number): BufferGeometry[] => [
  part(new TorusGeometry(r - tube, tube, 5, 22).rotateY(Math.PI / 2), 0x1b1c1e, x, r, z), part(new TorusGeometry(r - tube * 2.4, tube * 0.5, 4, 22).rotateY(Math.PI / 2), 0xb9bdc1, x, r, z),
  ...Array.from({ length: spokes }, (_, i) => rod([x, r + Math.cos((i / spokes) * Math.PI) * (r - tube * 2), z + Math.sin((i / spokes) * Math.PI) * (r - tube * 2)], [x, r - Math.cos((i / spokes) * Math.PI) * (r - tube * 2), z - Math.sin((i / spokes) * Math.PI) * (r - tube * 2)], 0.0022, 0xc7ccd1, 3)),
];

/** A goose without its neck: that depends on its mood. */
const goose = [
  part(new SphereGeometry(0.15, 12, 9).scale(0.86, 0.8, 1.55), 0x8a7a66, 0, 0.36, -0.02), part(new SphereGeometry(0.12, 10, 7).scale(0.9, 0.85, 1.0), 0xd8ccb6, 0, 0.35, 0.13), part(new SphereGeometry(0.13, 10, 7).scale(0.28, 0.6, 1.5), 0x6d5f4e, 0.115, 0.4, -0.06), part(new SphereGeometry(0.13, 10, 7).scale(0.28, 0.6, 1.5), 0x6d5f4e, -0.115, 0.4, -0.06),
  part(new ConeGeometry(0.07, 0.17, 7).scale(1.1, 1, 0.45), 0x2b2925, 0, 0.4, -0.29, -Math.PI / 2 + 0.25), rod([0.05, 0.26, 0], [0.05, 0.02, 0.01], 0.011, 0x2b2925), rod([-0.05, 0.26, 0], [-0.05, 0.02, 0.01], 0.011, 0x2b2925), part(box(0.07, 0.012, 0.09), 0x2b2925, 0.05, 0.008, 0.035), part(box(0.07, 0.012, 0.09), 0x2b2925, -0.05, 0.008, 0.035),
];
/** Origin: on what it stands on, in the middle; for things in a hand: where the hand holds them. */
export const SHAPES: Record<string, () => BufferGeometry[]> = {
  tray: () => [
    part(box(0.42, 0.008, 0.3), 0x3a3230, 0, 0.004, 0),
    part(box(0.42, 0.014, 0.012), 0x463c39, 0, 0.011, 0.15), part(box(0.42, 0.014, 0.012), 0x463c39, 0, 0.011, -0.15),
    part(box(0.012, 0.014, 0.3), 0x463c39, 0.21, 0.011, 0), part(box(0.012, 0.014, 0.3), 0x463c39, -0.21, 0.011, 0),
    part(box(0.24, 0.002, 0.2), 0xd8cfb8, -0.04, 0.01, 0, 0, 0.12),
    part(new CylinderGeometry(0.078, 0.055, 0.05, 10), 0xffffff, -0.06, 0.034, 0.01),
    part(new CylinderGeometry(0.07, 0.07, 0.012, 10), 0xb06a2c, -0.06, 0.057, 0.01),
    part(box(0.05, 0.018, 0.04), 0x5c7f33, -0.075, 0.066, 0.02, 0.2, 0.5),
    part(new CylinderGeometry(0.041, 0.032, 0.125, 9), 0xffffff, 0.13, 0.07, 0.07),
    part(new CylinderGeometry(0.043, 0.043, 0.008, 9), 0xe8e6e0, 0.13, 0.136, 0.07),
  ],
  cup: () => [part(new CylinderGeometry(0.043, 0.032, 0.13, 9), 0xffffff, 0, 0.065, 0), part(new CylinderGeometry(0.045, 0.045, 0.012, 9), 0x2c2826, 0, 0.134, 0), part(new CylinderGeometry(0.0435, 0.039, 0.045, 9), 0x8a6b49, 0, 0.07, 0)],
  bag: () => [part(box(0.17, 0.21, 0.1), 0xffffff, 0, 0.125, 0), part(box(0.171, 0.02, 0.101), 0xcfc6b8, 0, 0.222, 0), part(box(0.05, 0.05, 0.006), 0xa8977c, 0, 0.255, 0.035), part(box(0.05, 0.05, 0.006), 0xa8977c, 0, 0.255, -0.035)],
  laptop: () => [part(box(0.31, 0.014, 0.215), 0xffffff, 0, 0.007, 0), part(box(0.27, 0.002, 0.1), 0x23262a, 0, 0.0155, 0.025), part(box(0.31, 0.205, 0.008), 0xffffff, 0, 0.108, 0.142, 0.32), part(box(0.29, 0.18, 0.002), 0x6f8fb0, 0, 0.11, 0.1365, 0.32)],
  // Rows of shoes, a price under each.
  laptop_shop: () => [
    part(box(0.31, 0.014, 0.215), 0xffffff, 0, 0.007, 0), part(box(0.27, 0.002, 0.1), 0x23262a, 0, 0.0155, 0.025), part(box(0.31, 0.205, 0.008), 0xffffff, 0, 0.108, 0.142, 0.32), part(box(0.29, 0.18, 0.002), 0xf6f6f4, 0, 0.11, 0.1365, 0.32), part(box(0.29, 0.022, 0.003), 0xe0662f, 0, 0.185, 0.1595, 0.32),
    ...[0, 1, 2, 3, 4, 5].map((i) => part(box(0.075, 0.05, 0.003), [0xc23b52, 0x3b6fc2, 0x2f8a5b, 0xd8a13a, 0x5a4a8a, 0x2b2e33][i]!, ((i % 3) - 1) * 0.092, 0.142 - Math.floor(i / 3) * 0.068, 0.1455 - Math.floor(i / 3) * 0.0225, 0.32)),
  ],
  laptop_shut: () => [part(box(0.018, 0.215, 0.31), 0xffffff, 0, 0, 0)],
  phone: () => [part(box(0.15, 0.009, 0.072), 0x17191c, 0, 0, 0), part(box(0.14, 0.002, 0.064), 0x9fb6cc, 0, 0.0055, 0)],
  // Set down on its bottom, straps to the back (-z).
  pack: () => [
    part(new RoundedBoxGeometry(0.29, 0.42, 0.15, 1, 0.045), 0xffffff, 0, 0.21, 0), part(box(0.21, 0.17, 0.045), 0xe2e2e2, 0, 0.13, 0.085),
    part(box(0.24, 0.006, 0.012), 0x3a3a3a, 0, 0.335, 0.076), part(box(0.05, 0.32, 0.014), 0x5a5a5a, 0.085, 0.21, -0.08), part(box(0.05, 0.32, 0.014), 0x5a5a5a, -0.085, 0.21, -0.08), part(box(0.07, 0.035, 0.01), 0x5a5a5a, 0, 0.43, -0.03),
  ],
  notebook: () => [part(box(0.15, 0.006, 0.21), 0x2b2f38, 0, 0, 0), part(box(0.142, 0.005, 0.2), 0xf3efe2, 0, 0.005, 0), part(box(0.1, 0.001, 0.004), 0x56607a, -0.01, 0.008, 0.06), part(box(0.1, 0.001, 0.004), 0x56607a, -0.01, 0.008, 0.035), part(box(0.07, 0.001, 0.004), 0x56607a, -0.02, 0.008, 0.01), part(new CylinderGeometry(0.007, 0.007, 0.148, 6).rotateZ(Math.PI / 2), 0x8d9096, 0, 0.004, 0.106)],
  pen: () => [part(new CylinderGeometry(0.005, 0.005, 0.13, 6), 0x1f3f8a, 0, 0, 0, 0.7), part(new ConeGeometry(0.005, 0.016, 6), 0xd8d8d8, 0, -0.056, -0.047, 0.7 + Math.PI)],
  // A phone held upright like a microphone.
  mic: () => [part(box(0.01, 0.072, 0.15), 0x17191c, 0, 0, 0.055), part(box(0.002, 0.064, 0.14), 0x9fb6cc, -0.006, 0, 0.055)],
  // Hangs from the fingers.
  keys: () => [
    part(new TorusGeometry(0.017, 0.0022, 5, 12), 0xc7ccd1, 0, -0.012, 0), part(box(0.03, 0.05, 0.012), 0x1b1c1f, 0.004, -0.052, 0.004), part(box(0.02, 0.012, 0.0125), 0xb23a34, 0.004, -0.045, 0.0045),
    part(box(0.009, 0.055, 0.002), 0xb9a062, -0.014, -0.052, -0.004), part(box(0.009, 0.05, 0.002), 0xc7ccd1, -0.02, -0.049, 0.007), part(box(0.026, 0.04, 0.003), 0x2f6fa8, 0.018, -0.05, -0.008),
  ],
  map: () => [part(box(0.21, 0.002, 0.3), 0xf2ecd8, -0.105, 0.006, 0, 0, 0), part(box(0.21, 0.002, 0.3), 0xe9e2cb, 0.105, 0.006, 0), part(box(0.13, 0.001, 0.09), 0x9cb98a, -0.11, 0.008, 0.06), part(box(0.1, 0.001, 0.05), 0xc78d6b, 0.1, 0.008, -0.05), part(box(0.38, 0.001, 0.012), 0xb9b2a0, 0, 0.0085, 0.0), part(box(0.012, 0.001, 0.26), 0xb9b2a0, 0.03, 0.0085, 0), part(new CylinderGeometry(0.01, 0.01, 0.002, 8), 0xc23b2f, 0.12, 0.009, 0.08)],
  // Feet at the origin, looks ahead (+z).
  gnome: () => [
    part(new CylinderGeometry(0.052, 0.07, 0.12, 12), 0x33567f, 0, 0.085, 0), part(new CylinderGeometry(0.066, 0.068, 0.018, 12), 0x3a2a1c, 0, 0.09, 0), part(box(0.022, 0.018, 0.006), 0xd8b44a, 0, 0.09, 0.068),
    part(new SphereGeometry(0.026, 8, 6).scale(1, 0.75, 1.5), 0x4a3423, 0.03, 0.018, 0.022), part(new SphereGeometry(0.026, 8, 6).scale(1, 0.75, 1.5), 0x4a3423, -0.03, 0.018, 0.022),
    part(new SphereGeometry(0.05, 12, 9), 0xd9a184, 0, 0.175, 0.004), part(new SphereGeometry(0.05, 10, 8).scale(1.02, 1.35, 0.7), 0xf1eee6, 0, 0.138, 0.034), part(new ConeGeometry(0.03, 0.06, 8), 0xf1eee6, 0, 0.07, 0.056, Math.PI),
    part(new SphereGeometry(0.013, 8, 6), 0xc9846a, 0, 0.176, 0.056), part(new SphereGeometry(0.0055, 6, 5), 0x1a1a1a, 0.018, 0.189, 0.049), part(new SphereGeometry(0.0055, 6, 5), 0x1a1a1a, -0.018, 0.189, 0.049),
    part(new ConeGeometry(0.057, 0.15, 12), 0xb02a26, 0, 0.268, -0.008, -0.12), part(new TorusGeometry(0.052, 0.009, 6, 14).rotateX(Math.PI / 2), 0x8d1f1c, 0, 0.197, 0.0),
    part(new CylinderGeometry(0.014, 0.017, 0.09, 7), 0x33567f, 0.062, 0.115, 0.018, -0.7), part(new CylinderGeometry(0.014, 0.017, 0.09, 7), 0x33567f, -0.062, 0.115, 0.018, -0.7), part(new SphereGeometry(0.014, 7, 5), 0xd9a184, 0.06, 0.084, 0.052), part(new SphereGeometry(0.014, 7, 5), 0xd9a184, -0.06, 0.084, 0.052),
  ],
  // A baby carrier: the seat of it in front of the chest, bands over the shoulders and round the waist. Same origin as who sits in it.
  carrier: () => [
    part(new CylinderGeometry(0.115, 0.085, 0.17, 12, 1, true, -Math.PI * 0.62, Math.PI * 1.24), 0x6e7566, 0, 0.055, -0.03), part(new CylinderGeometry(0.105, 0.075, 0.165, 12, 1, true, -Math.PI * 0.62, Math.PI * 1.24), 0x565c50, 0, 0.055, -0.03), part(new TorusGeometry(0.114, 0.009, 5, 16, Math.PI * 1.24).rotateZ(-Math.PI * 0.12).rotateX(Math.PI / 2), 0x3f443b, 0, 0.14, -0.03),
    part(box(0.05, 0.25, 0.02), 0x565c50, 0.108, 0.2, -0.055, -0.22), part(box(0.05, 0.25, 0.02), 0x565c50, -0.108, 0.2, -0.055, -0.22), part(box(0.3, 0.055, 0.02), 0x3f443b, 0, -0.02, -0.05),
  ],
  // Six feet of it, wedged between the jambs: a figure of bent tube in plaster and resin. It has elbows.
  sculpture: () => {
    const tube = (pts: [number, number, number][], r: number, color: number, n = 26) => part(new TubeGeometry(new CatmullRomCurve3(pts.map((p) => new Vector3(...p)), false, 'catmullrom', 0.35), n, r, 9), color, 0, 0, 0);
    const ball = (x: number, y: number, z: number, r: number, color: number) => part(new SphereGeometry(r, 14, 10), color, x, y, z);
    return [
      tube([[-0.93, 0.32, 0.1], [-0.55, 0.78, 0.02], [-0.1, 0.98, 0], [0.3, 1.2, 0.04], [0.62, 1.62, 0.02], [0.9, 1.78, -0.05]], 0.115, 0xe9e4d8, 34), ball(-0.93, 0.32, 0.1, 0.115, 0xe9e4d8), ball(0.9, 1.78, -0.05, 0.15, 0xe9e4d8),
      tube([[0.05, 1.02, 0.02], [0.22, 1.42, 0.38], [-0.08, 1.7, 0.62], [-0.42, 1.52, 0.7]], 0.066, 0xd8703a), ball(-0.42, 1.52, 0.7, 0.085, 0xd8703a), ball(0.2, 1.4, 0.37, 0.085, 0xe9e4d8),
      tube([[0.35, 1.22, 0.03], [0.6, 0.86, 0.34], [0.34, 0.44, 0.5], [0.24, 0.08, 0.46]], 0.075, 0x2f7f86), ball(0.6, 0.86, 0.34, 0.095, 0xe9e4d8), part(new SphereGeometry(0.11, 12, 8).scale(1.25, 0.6, 1.5), 0x2f7f86, 0.24, 0.06, 0.5),
      tube([[-0.5, 0.8, 0.02], [-0.62, 0.45, 0.42], [-0.42, 0.1, 0.5]], 0.07, 0xe9e4d8, 18), part(new SphereGeometry(0.1, 12, 8).scale(1.2, 0.6, 1.4), 0xe9e4d8, -0.4, 0.055, 0.53),
      part(new TorusGeometry(0.2, 0.035, 8, 22), 0xd8b44a, 0.76, 1.68, 0.05, 0.5, 0.9), part(box(0.16, 0.012, 0.11), 0xf4f2ea, -0.12, 0.86, 0.13, 1.1),
    ];
  },
  // A novel held open: the cover is on the far side, its title at the bottom. It is upside down.
  book: () => [
    part(box(0.135, 0.01, 0.2), 0x7a2430, -0.07, -0.004, 0, 0, 0), part(box(0.135, 0.01, 0.2), 0x7a2430, 0.07, -0.004, 0), part(box(0.022, 0.012, 0.2), 0x651c27, 0, -0.006, 0), part(box(0.126, 0.012, 0.188), 0xf1ead8, -0.067, 0.006, 0), part(box(0.126, 0.012, 0.188), 0xf1ead8, 0.067, 0.006, 0),
    part(box(0.095, 0.002, 0.03), 0xe6c983, 0.07, -0.01, 0.062), part(box(0.06, 0.002, 0.012), 0xe6c983, 0.07, -0.01, -0.07), part(box(0.07, 0.002, 0.06), 0xd9b7a0, 0.07, -0.01, -0.005),
  ],
  matcha: () => [part(new CylinderGeometry(0.041, 0.031, 0.13, 10), 0x9dbb6a, 0, 0.065, 0), part(new CylinderGeometry(0.042, 0.04, 0.035, 10), 0xeef0e2, 0, 0.115, 0), part(new CylinderGeometry(0.043, 0.043, 0.006, 10), 0xe6ebe6, 0, 0.134, 0), part(new CylinderGeometry(0.004, 0.004, 0.12, 5), 0x3e6b45, 0.008, 0.18, 0, 0.12)],
  // Three in a cardboard tray. One is from Monday.
  coffees: () => [
    part(box(0.2, 0.035, 0.2), 0xa99a80, 0, 0.018, 0), part(box(0.17, 0.004, 0.17), 0x8f816a, 0, 0.037, 0),
    ...([[-0.05, -0.05, 0xf4f1ea], [0.05, -0.05, 0xf4f1ea], [-0.05, 0.05, 0xc9b99a]] as const).flatMap(([x, z, c]) => [part(new CylinderGeometry(0.041, 0.031, 0.125, 9), c, x, 0.075, z), part(new CylinderGeometry(0.043, 0.043, 0.012, 9), 0x2c2826, x, 0.142, z), part(new CylinderGeometry(0.0415, 0.037, 0.04, 9), 0x8a6b49, x, 0.08, z)]),
  ],
  // A gallon of water, by its handle.
  jug: () => [part(new CylinderGeometry(0.075, 0.075, 0.19, 12), 0xa9c9da, 0, 0.095, 0), part(new CylinderGeometry(0.024, 0.075, 0.06, 12), 0xb9d4e2, 0, 0.22, 0), part(new CylinderGeometry(0.022, 0.022, 0.022, 9), 0x2559a0, 0, 0.26, 0), part(new TorusGeometry(0.045, 0.01, 6, 12, Math.PI * 1.1).rotateZ(-Math.PI * 0.45), 0xb9d4e2, 0.045, 0.215, 0), part(new CylinderGeometry(0.0765, 0.0765, 0.06, 12), 0xeef2f4, 0, 0.1, 0)],
  reader: () => [part(new RoundedBoxGeometry(0.075, 0.022, 0.13, 1, 0.008), 0xf2f3f4, 0, 0, 0), part(box(0.06, 0.002, 0.05), 0x20262c, 0, 0.0115, 0.03), part(box(0.05, 0.002, 0.045), 0xc3c8cc, 0, 0.0115, -0.032), part(box(0.054, 0.0015, 0.085), 0x2f7d5b, 0, -0.002, 0.082)],
  // Canvas, hangs at the hip by a long strap.
  tote: () => [part(box(0.06, 0.34, 0.32), 0xe8e0cb, 0, 0, 0), part(box(0.004, 0.11, 0.16), 0x2f3a35, 0.031, -0.01, 0), part(box(0.006, 0.42, 0.022), 0xd9cfb6, -0.03, 0.37, 0.05, -0.1), part(box(0.006, 0.42, 0.022), 0xd9cfb6, -0.03, 0.37, -0.05, 0.1)],
  // Along +z, held a little behind the middle.
  cue: () => [part(new CylinderGeometry(0.006, 0.011, 0.95, 7).rotateX(Math.PI / 2), 0xd9b27a, 0, 0, 0.36), part(new CylinderGeometry(0.011, 0.015, 0.5, 7).rotateX(Math.PI / 2), 0x3a1f1a, 0, 0, -0.36), part(new CylinderGeometry(0.0062, 0.0062, 0.02, 7).rotateX(Math.PI / 2), 0x3f78b0, 0, 0, 0.842)],
  cue_up: () => [part(new CylinderGeometry(0.006, 0.011, 0.95, 7), 0xd9b27a, 0, 0.975, 0), part(new CylinderGeometry(0.011, 0.015, 0.5, 7), 0x3a1f1a, 0, 0.25, 0), part(new CylinderGeometry(0.0062, 0.0062, 0.02, 7), 0x3f78b0, 0, 1.458, 0)],
  bowl_ball: () => [part(new SphereGeometry(0.108, 16, 11), 0xffffff, 0, 0, 0), ...([[0.018, 0.03], [-0.018, 0.03], [0, -0.012]] as const).map(([x, z]) => part(new CircleGeometry(0.011, 8).rotateX(-Math.PI / 2), 0x101010, x, 0.1065, z))],
  // Open, the reader at -z.
  newspaper: () => [
    part(box(0.29, 0.004, 0.4), 0xe7e2d4, -0.147, 0, 0, 0, 0.0), part(box(0.29, 0.004, 0.4), 0xe2ddce, 0.147, 0, 0), part(box(0.24, 0.001, 0.035), 0x2a2a2a, -0.147, -0.003, 0.165), part(box(0.24, 0.001, 0.035), 0x2a2a2a, 0.147, 0.003, 0.165),
    ...[-0.215, -0.147, -0.079, 0.079, 0.147, 0.215].map((x) => part(box(0.055, 0.007, 0.24), 0xb9b4a8, x, 0, -0.04)), part(box(0.11, 0.008, 0.09), 0x7d7a74, 0.18, 0, 0.07), part(box(0.11, 0.008, 0.09), 0x7d7a74, -0.11, 0, 0.07),
  ],
  // The kind that has a tray two. Its front is at -z.
  printer: () => [
    part(new RoundedBoxGeometry(0.62, 0.62, 0.6, 1, 0.02), 0xdedfdb, 0, 0.33, 0), part(box(0.58, 0.16, 0.54), 0x4a4e52, 0, 0.72, 0.02), part(new RoundedBoxGeometry(0.62, 0.16, 0.6, 1, 0.02), 0xe9e9e4, 0, 0.88, 0), part(box(0.6, 0.05, 0.5), 0xcfd0cb, 0, 0.985, 0.03),
    ...[0.12, 0.27, 0.42].map((y) => part(box(0.54, 0.125, 0.012), 0xc9cac5, 0, y, -0.302)), ...[0.15, 0.3, 0.45].map((y) => part(box(0.16, 0.022, 0.02), 0x5b5f63, 0, y, -0.309)),
    part(box(0.2, 0.012, 0.12), 0x23272b, -0.16, 0.968, -0.27, -0.5), part(box(0.1, 0.004, 0.06), 0xd8a02f, -0.18, 0.978, -0.275, -0.5), part(box(0.022, 0.016, 0.022), 0xd23a2c, -0.075, 0.975, -0.275, -0.5), part(box(0.21, 0.004, 0.17), 0xf6f5f0, 0.05, 0.655, -0.16, 0.12, 0.2), part(box(0.21, 0.004, 0.297), 0xf6f5f0, 0.42, 0.003, -0.35, 0, 0.7), part(box(0.21, 0.004, 0.297), 0xf1f0ea, -0.5, 0.003, -0.2, 0, -0.4),
    part(box(0.17, 0.12, 0.003), 0xf2dc6a, 0.17, 0.89, -0.302, 0, 0), part(box(0.12, 0.012, 0.004), 0x33302a, 0.17, 0.915, -0.304), part(box(0.1, 0.012, 0.004), 0x33302a, 0.17, 0.89, -0.304), part(box(0.11, 0.012, 0.004), 0x33302a, 0.17, 0.865, -0.304),
  ],
  // A board in the middle of a game. White is losing.
  chess: () => [
    part(box(0.44, 0.018, 0.44), 0x5a3a24, 0, 0.009, 0), part(box(0.4, 0.002, 0.4), 0xe6d3ae, 0, 0.019, 0),
    ...Array.from({ length: 32 }, (_, i) => part(new CircleGeometry(0.035, 4, Math.PI / 4).rotateX(-Math.PI / 2), 0x6f4a30, (Math.floor(i / 4) - 3.5) * 0.05, 0.0207, (((i % 4) * 2 + (Math.floor(i / 4) % 2)) - 3.5) * 0.05)),
    ...([[-3.5, -3.5, 0, 0.06], [-3.5, 0.5, 0, 0.085], [-2.5, -1.5, 0, 0.045], [-1.5, 1.5, 0, 0.045], [2.5, -2.5, 1, 0.045], [2.5, 1.5, 1, 0.045], [1.5, -0.5, 1, 0.065], [3.5, -3.5, 1, 0.06], [3.5, 0.5, 1, 0.085], [3.5, 3.5, 1, 0.06], [0.5, 2.5, 1, 0.045], [2.5, 3.5, 1, 0.045]] as const).flatMap(([a, b, c, h]) => [part(new CylinderGeometry(0.006, 0.016, h, 7), c ? 0x241c18 : 0xf0e6d0, a * 0.05, 0.02 + h / 2, b * 0.05), part(new SphereGeometry(0.0105, 6, 5), c ? 0x241c18 : 0xf0e6d0, a * 0.05, 0.02 + h, b * 0.05)]),
  ],
  // Round the shoulders and over the lap.
  blanket: () => [
    part(new CylinderGeometry(0.17, 0.33, 0.62, 14, 3, true, Math.PI * 0.6, Math.PI * 0.8 + 0.6).scale(1.25, 1, 0.95), 0xffffff, 0, 0.27, -0.02), part(new CylinderGeometry(0.2, 0.34, 0.6, 14, 2, true, Math.PI * 0.55, Math.PI * 0.9 + 0.6).scale(1.27, 1, 1.0), 0xe4e4e4, 0, 0.23, -0.03),
    part(new TorusGeometry(0.165, 0.045, 7, 18, Math.PI * 1.35).rotateZ(-Math.PI * 1.175 + Math.PI * 0.5).rotateX(-Math.PI / 2).scale(1.3, 1, 1.0), 0xf2f2f2, 0, 0.575, -0.02), part(new RoundedBoxGeometry(0.5, 0.05, 0.5, 2, 0.024), 0xf4f4f4, 0, -0.09, 0.27, 0.06), part(new RoundedBoxGeometry(0.52, 0.42, 0.05, 2, 0.024), 0xe9e9e9, 0, -0.31, 0.51, -0.08),
  ],
  // Looks ahead (+z), its wheels on the ground. It is yours.
  bike: () => {
    const [red, dark, steel] = [0xc23a2f, 0x1c1d20, 0xaeb3b8], hub: [number, number, number] = [0, 0.34, -0.5], front: [number, number, number] = [0, 0.34, 0.54], crank: [number, number, number] = [0, 0.29, -0.07], seat: [number, number, number] = [0, 0.82, -0.24], head: [number, number, number] = [0, 0.84, 0.31];
    return [
      ...wheel(0.34, 0, -0.5, 0.018, 7), ...wheel(0.34, 0, 0.54, 0.018, 7),
      rod(crank, [0, 0.74, 0.36], 0.018, red), rod(seat, head, 0.016, red), rod(crank, seat, 0.016, red), rod(hub, crank, 0.011, red), rod(hub, seat, 0.01, red), rod([0, 0.7, 0.375], [0, 0.93, 0.29], 0.019, red), rod(front, [0, 0.7, 0.375], 0.014, red),
      rod(seat, [0, 0.93, -0.275], 0.013, steel), part(new SphereGeometry(0.1, 9, 6).scale(0.75, 0.28, 1.35), dark, 0, 0.95, -0.28), rod([0, 0.93, 0.29], [0, 1.0, 0.34], 0.012, steel), rod([-0.27, 1.01, 0.29], [0.27, 1.01, 0.29], 0.012, dark), rod([0, 1.0, 0.34], [0, 1.01, 0.29], 0.012, steel),
      part(new CylinderGeometry(0.09, 0.09, 0.008, 14).rotateZ(Math.PI / 2), steel, -0.03, 0.29, -0.07), rod([-0.05, 0.29, -0.07], [-0.05, 0.14, 0.01], 0.008, steel), rod([0.05, 0.29, -0.07], [0.05, 0.44, -0.15], 0.008, steel), part(box(0.09, 0.018, 0.06), dark, -0.1, 0.14, 0.01), part(box(0.09, 0.018, 0.06), dark, 0.1, 0.44, -0.15),
      // The price.
      part(box(0.004, 0.11, 0.16), 0xf3e27a, 0.022, 0.72, 0.03), part(box(0.005, 0.02, 0.1), 0x1c1b17, 0.022, 0.74, 0.03), part(box(0.005, 0.014, 0.07), 0x1c1b17, 0.022, 0.705, 0.03),
    ];
  },
  // The machine at an officer's hip, a roll of tickets hanging out of it.
  sash: () => [part(new RoundedBoxGeometry(0.07, 0.17, 0.13, 1, 0.015), 0x24262a, 0, 0, 0), part(box(0.004, 0.05, 0.08), 0x8fb79a, 0.036, 0.035, 0), part(box(0.004, 0.24, 0.07), 0xf5dc55, 0.04, -0.17, 0, 0, 0)],
  ticket: () => [part(box(0.1, 0.006, 0.21), 0xf5dc55, 0, 0.0, 0, 0.5), part(box(0.075, 0.007, 0.02), 0x2a2822, 0, 0.034, -0.058, 0.5), part(box(0.075, 0.007, 0.008), 0x2a2822, 0, 0.004, 0, 0.5), part(box(0.075, 0.007, 0.008), 0x2a2822, 0, -0.014, 0.03, 0.5)],
  // A rental, on its stand, with more tickets than it is worth.
  scooter: () => [
    ...wheel(0.11, 0, -0.42, 0.02, 0), ...wheel(0.11, 0, 0.44, 0.02, 0), part(new CylinderGeometry(0.07, 0.07, 0.03, 10).rotateZ(Math.PI / 2), 0x3b3e42, 0, 0.11, -0.42), part(new CylinderGeometry(0.07, 0.07, 0.03, 10).rotateZ(Math.PI / 2), 0x3b3e42, 0, 0.11, 0.44),
    part(new RoundedBoxGeometry(0.16, 0.055, 0.66, 1, 0.02), 0x2f8f86, 0, 0.13, -0.04), part(box(0.13, 0.006, 0.58), 0x26282b, 0, 0.16, -0.04), rod([0, 0.13, 0.3], [0, 0.3, 0.4], 0.028, 0x2f8f86), rod([0, 0.16, 0.44], [0, 1.08, 0.34], 0.022, 0x2f8f86, 8), rod([-0.24, 1.08, 0.33], [0.24, 1.08, 0.33], 0.014, 0x26282b), part(box(0.07, 0.05, 0.05), 0x26282b, 0, 1.12, 0.33), rod([0.07, 0.12, -0.1], [0.17, 0.0, -0.13], 0.008, 0x8d9096),
    ...([[0.02, 0.9, 0.12], [-0.03, 0.72, -0.2], [0.03, 0.56, 0.25], [0, 0.98, -0.1], [-0.02, 0.4, 0.1]] as const).map(([x, y, a]) => part(box(0.1, 0.17, 0.004), 0xf5dc55, x, y, 0.385 + (1 - y) * 0.108, -0.1, a)), part(box(0.1, 0.004, 0.17), 0xf5dc55, 0.02, 0.168, -0.12, 0, 0.4),
  ],
  // Its handles where the hands are, the rest hangs down from there.
  jackhammer: () => [rod([-0.24, 0, 0], [0.24, 0, 0], 0.017, 0x1d1e20), part(box(0.1, 0.16, 0.1), 0xd8a02f, 0, -0.1, 0), part(new CylinderGeometry(0.06, 0.05, 0.4, 10), 0xd8a02f, 0, -0.38, 0), part(new CylinderGeometry(0.035, 0.035, 0.1, 8), 0x3b3d40, 0, -0.63, 0), rod([0, -0.66, 0], [0, -0.96, 0], 0.013, 0x8d9096), part(new ConeGeometry(0.02, 0.05, 6), 0x8d9096, 0, -0.98, 0, Math.PI)],
  // Eight corners, red, and nothing written on it: nobody has agreed on the word.
  paddle: () => [rod([0, -0.3, 0], [0, 0.55, 0], 0.012, 0xd9d2c0), part(new CylinderGeometry(0.23, 0.23, 0.012, 8).rotateY(Math.PI / 8).rotateX(Math.PI / 2), 0xeeeae0, 0, 0.74, 0), part(new CylinderGeometry(0.205, 0.205, 0.016, 8).rotateY(Math.PI / 8).rotateX(Math.PI / 2), 0xb3262e, 0, 0.74, 0), part(box(0.24, 0.045, 0.02), 0xeeeae0, 0, 0.74, 0)],
  // What all of it was about: a folding table, four boxes, one of them open.
  pizza_table: () => [
    part(box(1.8, 0.035, 0.76), 0xe4e3de, 0, 0.72, 0), part(box(1.76, 0.03, 0.72), 0xb9b8b3, 0, 0.69, 0), ...[-0.72, 0.72].flatMap((x) => [rod([x, 0, -0.3], [x, 0.69, -0.3], 0.016, 0x75797c), rod([x, 0, 0.3], [x, 0.69, 0.3], 0.016, 0x75797c), rod([x, 0.14, -0.3], [x, 0.14, 0.3], 0.012, 0x75797c)]),
    part(box(0.42, 0.05, 0.42), 0xc9a06a, -0.6, 0.765, 0.05), part(box(0.42, 0.05, 0.42), 0xd1a974, -0.58, 0.815, 0.03, 0, 0.12), part(box(0.42, 0.05, 0.42), 0xc9a06a, -0.61, 0.865, 0.05, 0, -0.08), part(box(0.24, 0.002, 0.24), 0xb3262e, -0.61, 0.891, 0.05, 0, -0.08),
    part(box(0.42, 0.03, 0.42), 0xc9a06a, 0.1, 0.755, 0.05), part(box(0.42, 0.42, 0.012), 0xd1a974, 0.1, 0.96, -0.2, -0.25), part(new CylinderGeometry(0.185, 0.185, 0.012, 16, 1, false, 0, Math.PI * 1.5), 0xd9a441, 0.1, 0.776, 0.05), ...[[0.0, 0.1], [0.17, -0.04], [0.04, -0.03], [0.18, 0.1]].map(([x, z]) => part(new CylinderGeometry(0.026, 0.026, 0.006, 8), 0xa8322a, x!, 0.785, z!)),
    // The sign.
    part(box(0.95, 0.34, 0.012), 0xf6f2e4, 0.0, 0.5, 0.39),
    ...word('FREE', -0.2, 0.575, 0.398, 0.0125, 0xb3262e), ...word('FOOD', -0.2, 0.42, 0.398, 0.0125, 0x1f4f8a),
  ],
  goose: () => [...goose, tubeOf([[0, 0.42, 0.2], [0, 0.56, 0.27], [0, 0.72, 0.26], [0, 0.83, 0.28]], 0.034, 0x24231f), part(new SphereGeometry(0.048, 9, 7).scale(0.9, 0.95, 1.25), 0x24231f, 0, 0.86, 0.3), part(new SphereGeometry(0.036, 8, 6).scale(1.36, 0.9, 0.7), 0xf0ece0, 0, 0.838, 0.29), part(new ConeGeometry(0.022, 0.075, 7), 0x17171a, 0, 0.855, 0.385, Math.PI / 2)],
  // The neck goes low and straight. It means it.
  goose_low: () => [...goose, tubeOf([[0, 0.42, 0.2], [0, 0.47, 0.32], [0, 0.43, 0.48], [0, 0.42, 0.6]], 0.034, 0x24231f), part(new SphereGeometry(0.048, 9, 7).scale(0.9, 0.9, 1.25), 0x24231f, 0, 0.425, 0.64), part(new SphereGeometry(0.036, 8, 6).scale(1.36, 0.9, 0.7), 0xf0ece0, 0, 0.405, 0.62), part(new ConeGeometry(0.02, 0.07, 7), 0x17171a, 0, 0.44, 0.72, Math.PI / 2 - 0.25), part(new ConeGeometry(0.018, 0.06, 7), 0x17171a, 0, 0.405, 0.715, Math.PI / 2 + 0.25)],
  squirrel: () => [
    part(new SphereGeometry(0.06, 9, 7).scale(0.85, 0.9, 1.6), 0x7d5a3c, 0, 0.085, 0), part(new SphereGeometry(0.045, 8, 6).scale(0.8, 0.7, 1.4), 0xd9c8ac, 0, 0.066, 0.01), part(new SphereGeometry(0.038, 8, 7).scale(0.9, 0.95, 1.2), 0x7d5a3c, 0, 0.14, 0.11), part(new ConeGeometry(0.012, 0.03, 5), 0x6b4a30, 0.02, 0.18, 0.095), part(new ConeGeometry(0.012, 0.03, 5), 0x6b4a30, -0.02, 0.18, 0.095),
    part(new SphereGeometry(0.007, 5, 4), 0x111111, 0.03, 0.148, 0.128), part(new SphereGeometry(0.007, 5, 4), 0x111111, -0.03, 0.148, 0.128), ...[[0.035, 0.07], [-0.035, 0.07], [0.04, -0.06], [-0.04, -0.06]].map(([x, z]) => rod([x!, 0.07, z!], [x!, 0, z! + 0.02], 0.012, 0x6b4a30, 5)),
    tubeOf([[0, 0.09, -0.09], [0, 0.14, -0.17], [0, 0.25, -0.17], [0, 0.31, -0.22]], 0.042, 0x9a7450),
  ],
  // Wrapped in foil below, about nine dollars above.
  burrito: () => [part(new CylinderGeometry(0.036, 0.036, 0.1, 9), 0xc9ced3, 0, -0.02, 0), part(new SphereGeometry(0.036, 9, 5), 0xb7bcc2, 0, -0.07, 0), part(new CylinderGeometry(0.031, 0.034, 0.07, 9), 0xe6cfa0, 0, 0.06, 0), part(new SphereGeometry(0.031, 8, 5).scale(1, 0.5, 1), 0x7a5a32, 0, 0.095, 0), part(box(0.02, 0.012, 0.02), 0x5c8a3a, 0.01, 0.106, 0), part(box(0.016, 0.012, 0.016), 0xb8412f, -0.012, 0.106, 0.008)],
  ringbox: () => [part(box(0.07, 0.03, 0.06), 0x7a1f2b, 0, 0, 0), part(box(0.07, 0.055, 0.012), 0x7a1f2b, 0, 0.038, -0.036, -0.35), part(box(0.055, 0.004, 0.045), 0xf0e8dc, 0, 0.016, 0), part(new TorusGeometry(0.013, 0.0032, 6, 14), 0xe0b84a, 0, 0.03, 0), part(new SphereGeometry(0.0075, 6, 5), 0xd8f1ff, 0, 0.047, 0)],
  // Twelve pages, rolled up. Late work is not accepted.
  syllabus: () => [part(new CylinderGeometry(0.024, 0.026, 0.33, 10, 1, true), 0xf7f5ee, 0, 0.12, 0), part(new CylinderGeometry(0.017, 0.019, 0.332, 9), 0xdedacb, 0, 0.12, 0), part(new CylinderGeometry(0.0265, 0.0268, 0.02, 10, 1, true), 0xb3262e, 0, 0.08, 0), ...[0.17, 0.195, 0.22, 0.245].map((y) => part(new CylinderGeometry(0.0262, 0.0264, 0.004, 10, 1, true, -0.7, 1.4), 0x4b5058, 0, y, 0))],
  // One small bird. They come in threes.
  bird: () => [part(new SphereGeometry(0.03, 8, 6).scale(0.85, 0.85, 1.3), 0xf2c230, 0, 0, 0), part(new SphereGeometry(0.02, 7, 5), 0xf2c230, 0, 0.022, 0.034), part(new ConeGeometry(0.008, 0.022, 5), 0xe07a1f, 0, 0.02, 0.06, Math.PI / 2), part(box(0.1, 0.004, 0.03), 0xd8a51f, 0, 0.012, -0.004), part(box(0.022, 0.004, 0.035), 0xd8a51f, 0, 0.006, -0.045), part(new SphereGeometry(0.004, 4, 3), 0x111111, 0.014, 0.028, 0.045), part(new SphereGeometry(0.004, 4, 3), 0x111111, -0.014, 0.028, 0.045)],
  bite: () => [part(new CylinderGeometry(0.03, 0.026, 0.1, 7), 0xcfa267, 0, 0, 0, Math.PI / 2), part(new CylinderGeometry(0.031, 0.03, 0.045, 7), 0xe9e6dc, 0, 0, -0.03, Math.PI / 2)],
};
const COLORS: Record<string, number[]> = {
  tray: [0xf1ede2, 0xd8c4a0, 0xe9e9e4, 0xc9d4cc, 0xe0b49c], cup: [0xf4f1ea, 0xf4f1ea, 0xd98f78, 0xa9c0b8], bag: [0x94744f, 0x94744f, 0xc9c0b0],
  laptop_shop: [0xc9cbcc, 0x5b6064],
  bowl_ball: [0x2b4fa0, 0xb3262e, 0x4a2a78, 0x1d6b52, 0x1f2125, 0xd6672a], blanket: [0xa5533f],
  laptop: [0xc9cbcc, 0x5b6064, 0xd9c3ae, 0x9aa0a5], laptop_shut: [0xc9cbcc, 0x5b6064, 0xd9c3ae, 0x9aa0a5],
};

/** Triangles in a piece, and texels in a row of the texture. Most shapes fill their pieces nearly to the end. */
const PIECE = 48;
const WIDE = 256;
/** Things of their own: too big, or with a shadow. */
const ALONE = ['sculpture'];
/** Pieces there is room for, per person drawn. */
const ROOM = 6;

/** All shapes one after the other. Two texels per corner: place and colour (sRGB, as one number), then the normal. */
export function packShapes(): { data: Float32Array; rows: number; pieces: Map<string, { first: number; n: number }> } {
  const pieces = new Map<string, { first: number; n: number }>();
  const list = Object.entries(SHAPES).filter(([k]) => !ALONE.includes(k)).map(([kind, make]) => ({ kind, g: mergeGeometries(make())! }));
  let all = 0;
  for (const { kind, g } of list) {
    const n = Math.ceil(g.getAttribute('position').count / (PIECE * 3));
    pieces.set(kind, { first: all, n });
    all += n;
  }
  const rows = Math.ceil((all * PIECE * 3 * 2) / WIDE);
  const data = new Float32Array(rows * WIDE * 4);
  const c = new Color();
  for (const { kind, g } of list) {
    const [p, m, k] = [g.getAttribute('position'), g.getAttribute('normal'), g.getAttribute('color')];
    let at = pieces.get(kind)!.first * PIECE * 3 * 8;
    // What is left of the last piece stays 0: triangles without a size.
    for (let i = 0; i < p.count; i++, at += 8) data.set([p.getX(i), p.getY(i), p.getZ(i), c.setRGB(k.getX(i), k.getY(i), k.getZ(i)).getHex(), m.getX(i), m.getY(i), m.getZ(i), 0], at);
    g.dispose();
  }
  return { data, rows, pieces };
}

const FETCH = /* glsl */ `
int at = ( int( piece + 0.5 ) * ${PIECE * 3} + int( position.x + 0.5 ) ) * 2;
vec4 shapeAt = texelFetch( shapes, ivec2( at % ${WIDE}, at / ${WIDE} ), 0 );
vec3 shapeNormal = texelFetch( shapes, ivec2( ( at + 1 ) % ${WIDE}, ( at + 1 ) / ${WIDE} ), 0 ).xyz;
int hex = int( shapeAt.w );
vec3 shapeColor = vec3( float( hex >> 16 ), float( ( hex >> 8 ) & 255 ), float( hex & 255 ) ) / 255.0;
shapeColor = mix( pow( shapeColor * 0.9478672986 + 0.0521327014, vec3( 2.4 ) ), shapeColor * 0.0773993808, vec3( lessThanEqual( shapeColor, vec3( 0.04045 ) ) ) );
`;

interface Batch {
  mesh: InstancedMesh;
  zone: InstancedBufferAttribute;
  /** Which piece, where the shapes are in pieces. */
  piece: InstancedBufferAttribute | null;
  n: number;
}

export class Things {
  readonly group = new Group();
  readonly drawn = { calls: 0, triangles: 0 };
  private readonly all: Batch;
  private readonly alone = new Map<string, Batch>();
  private readonly pieces: Map<string, { first: number; n: number }>;
  private readonly shapes: DataTexture;
  private readonly colors = new Map<string, Color[]>();
  private readonly floor: InstancedMesh;
  private readonly spots = { n: 0 };

  constructor(rooms: RoomLight, private readonly most: number) {
    const { data, rows, pieces } = packShapes();
    this.pieces = pieces;
    this.shapes = new DataTexture(data, WIDE, rows, undefined, FloatType);
    this.shapes.needsUpdate = true;
    for (const kind of Object.keys(SHAPES)) this.colors.set(kind, (COLORS[kind] ?? [0xffffff]).map((c) => new Color(c)));

    const corners = new BufferGeometry();
    corners.setAttribute('position', new Float32BufferAttribute(Float32Array.from({ length: PIECE * 9 }, (_, i) => (i % 3 ? 0 : i / 3)), 3));
    // Never read, but without it three shades flat.
    corners.setAttribute('normal', new Float32BufferAttribute(new Float32Array(PIECE * 9), 3));
    this.all = this.batch('all', corners, this.material(rooms, true), most * ROOM, true);
    const plain = this.material(rooms, false);
    for (const kind of ALONE) {
      const b = this.batch(kind, mergeGeometries(SHAPES[kind]!())!, plain, 2, false);
      b.mesh.castShadow = true;
      this.alone.set(kind, b);
    }
    // A soft dark spot where somebody meets the floor.
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const x = c.getContext('2d')!;
    const r = x.createRadialGradient(32, 32, 2, 32, 32, 31);
    r.addColorStop(0, 'rgba(0,0,0,0.92)');
    r.addColorStop(0.35, 'rgba(0,0,0,0.62)');
    r.addColorStop(0.65, 'rgba(0,0,0,0.2)');
    r.addColorStop(1, 'rgba(0,0,0,0)');
    x.fillStyle = r;
    x.fillRect(0, 0, 64, 64);
    const g = new CircleGeometry(0.42, 12).rotateX(-Math.PI / 2);
    this.floor = new InstancedMesh(g, new MeshBasicMaterial({ map: new CanvasTexture(c), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8, toneMapped: false, fog: false }), most);
    this.floor.name = 'people:floor-shade';
    this.floor.frustumCulled = false;
    this.floor.instanceMatrix.setUsage(DynamicDrawUsage);
    this.floor.renderOrder = 1;
    this.group.add(this.floor);
    this.group.name = 'people:things';
  }

  private material(rooms: RoomLight, packed: boolean): MeshStandardMaterial {
    const material = new MeshStandardMaterial({ vertexColors: !packed, roughness: 0.6, color: new Color(0.62, 0.62, 0.62) });
    material.name = packed ? 'people:things' : 'people:things-alone';
    material.onBeforeCompile = (s) => {
      const put = (find: string, code: string) => {
        if (!s.vertexShader.includes(find)) throw new Error(`people: three's shader has no ${find}`);
        s.vertexShader = s.vertexShader.replace(find, () => code);
      };
      if (packed) {
        s.uniforms.shapes = { value: this.shapes };
        put('#include <color_vertex>', `${FETCH}\n#include <color_vertex>\nvColor.rgb *= shapeColor;`);
        put('#include <beginnormal_vertex>', 'vec3 objectNormal = shapeNormal;');
        put('#include <begin_vertex>', 'vec3 transformed = shapeAt.xyz;');
      }
      put('void main() {', `attribute float zone;\n${packed ? 'attribute float piece;\nuniform highp sampler2D shapes;\n' : ''}void main() {`);
      lightRooms(s, rooms, 'zone');
    };
    material.customProgramCacheKey = () => material.name;
    return material;
  }

  private batch(name: string, g: BufferGeometry, material: MeshStandardMaterial, most: number, packed: boolean): Batch {
    const own = () => new InstancedBufferAttribute(new Float32Array(most), 1).setUsage(DynamicDrawUsage);
    const zone = own(), piece = packed ? own() : null;
    g.setAttribute('zone', zone);
    if (piece) g.setAttribute('piece', piece);
    const mesh = new InstancedMesh(g, material, most);
    mesh.name = `people:things-${name}`;
    mesh.instanceMatrix.setUsage(DynamicDrawUsage);
    mesh.setColorAt(0, new Color(1, 1, 1));
    mesh.instanceColor!.setUsage(DynamicDrawUsage);
    mesh.frustumCulled = false;
    mesh.count = 0;
    mesh.visible = false;
    this.group.add(mesh);
    return { mesh, zone, piece, n: 0 };
  }

  begin(): void {
    this.all.n = 0;
    for (const b of this.alone.values()) b.n = 0;
    this.spots.n = 0;
  }
  /** `color`: its own, not one of the usual ones. */
  add(kind: string, m: Matrix4, zone: number, who: number, color?: Color): void {
    const b = this.alone.get(kind) ?? this.all, p = this.pieces.get(kind), n = p?.n ?? 1;
    if ((b === this.all && !p) || b.n + n > b.zone.count) return;
    const colors = this.colors.get(kind)!, c = color ?? colors[who % colors.length]!;
    for (let i = 0; i < n; i++, b.n++) {
      b.mesh.setMatrixAt(b.n, m);
      b.mesh.setColorAt(b.n, c);
      b.zone.array[b.n] = zone;
      if (b.piece) b.piece.array[b.n] = p!.first + i;
    }
  }
  shade(m: Matrix4): void {
    if (this.spots.n < this.most) this.floor.setMatrixAt(this.spots.n++, m);
  }
  end(): void {
    const { drawn } = this;
    drawn.calls = drawn.triangles = 0;
    const send = (a: InstancedBufferAttribute, n: number) => {
      a.clearUpdateRanges();
      a.addUpdateRange(0, n * a.itemSize);
      a.needsUpdate = true;
    };
    const show = (mesh: InstancedMesh, n: number) => {
      mesh.count = n;
      mesh.visible = n > 0;
      if (!n) return;
      send(mesh.instanceMatrix, n);
      drawn.calls++;
      drawn.triangles += (n * (mesh.geometry.index?.count ?? mesh.geometry.getAttribute('position').count)) / 3;
    };
    for (const b of [this.all, ...this.alone.values()]) {
      show(b.mesh, b.n);
      if (!b.n) continue;
      send(b.zone, b.n);
      send(b.mesh.instanceColor!, b.n);
      if (b.piece) send(b.piece, b.n);
    }
    show(this.floor, this.spots.n);
  }

  dispose(): void {
    this.group.removeFromParent();
    this.shapes.dispose();
    for (const { mesh } of [this.all, ...this.alone.values()]) {
      mesh.geometry.dispose();
      (mesh.material as MeshStandardMaterial).dispose();
      mesh.dispose();
    }
    this.floor.geometry.dispose();
    const m = this.floor.material as MeshBasicMaterial;
    m.map!.dispose();
    m.dispose();
    this.floor.dispose();
  }
}
