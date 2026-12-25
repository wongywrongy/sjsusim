/**
 * The plates: where each picture was taken from, how much of it the glass shows, and what happened there.
 * A plate stores no lines. The lines are drawn from the campus as it is when the game starts, so they stay true while
 * buildings get better.
 */
import { DEG, type Pose, basis } from './pose';
import { type Picture, type Stroke, spread, traceStrokes } from './trace';
import { type Drawing, makeDrawing } from './align';

export type Scene = 'tower' | 'street' | 'gym' | 'car' | 'door' | 'podium' | 'quiet';

export interface PlateSpec {
  id: string;
  year: number;
  pose: Pose;
  /** Only the line against the sky. */
  skyline?: boolean;
  /** Convex outline of the glass that is left, in fractions of the plate (-1..1). A corner piece, a broken shard. */
  piece?: [number, number][];
  /** Buildings the picture leaves out, by manifest ID: they came later. */
  without?: string[];
  /** Seconds of looking in the wrong place before the glass starts to help. */
  patience: number;
  /** What the opened past draws around the player. */
  scene: Scene;
  /** Two short lines, shown one after the other. Every word is sourced in NOTES.md. */
  story: string[];
  /** No chime, no gold, no praise. */
  solemn?: boolean;
}

const at = (x: number, z: number, yaw: number, pitch: number): Pose => ({ x, z, yaw: yaw * DEG, pitch: pitch * DEG });

/** Building IDs used by the stories. */
export const ID = {
  tower: 'w25774628',
  clark: 'w411542659',
  union: 'w25774831',
  king: 'w25774796',
  gym: 'w649334874',
  eventCenter: 'w25774723',
  recCenter: 'w1078136775',
  wellness: 'w411545037',
  villageA: 'w25774741',
  villageB: 'w25774742',
  village2: 'w594034896',
} as const;

const DISC: [number, number][] = Array.from({ length: 20 }, (_, i) => [0.44 * Math.cos((i / 20) * 2 * Math.PI) - 0.14, 0.62 * Math.sin((i / 20) * 2 * Math.PI) + 0.12]);

/**
 * In the order they are played. One walk: around Tower Hall's lawn, past the gymnasium, along the old street and back to
 * Tower Hall from the other side. Every next place is close enough to the last that something in it can be recognized.
 */
export const PLATES: PlateSpec[] = [
  {
    // Everything on the glass, straight ahead, a few steps away.
    id: 'tower',
    year: 1963,
    pose: at(-34, 62, 8, 10),
    patience: 9,
    scene: 'tower',
    story: ['1963. The college planned to tear this tower down.', 'Students and alumni protested. It stayed.'],
  },
  {
    // A round piece, and it is behind you.
    id: 'car',
    year: 1970,
    pose: at(-24.5, 79, 164, 5),
    piece: DISC,
    patience: 12,
    scene: 'car',
    story: ['February 1970. Students and faculty buried a brand-new car, to protest what cars did to the air.', 'Two months later came the first Earth Day. Gaylord Nelson, who called for it, had studied here.'],
  },
  {
    // Only the skyline: a long low roof, and what stands behind it. Walk around, look back.
    id: 'gym',
    year: 1942,
    pose: at(33.5, 197.5, 296, 6),
    skyline: true,
    patience: 12,
    scene: 'gym',
    solemn: true,
    story: [
      'May 1942. More than two thousand people of Japanese descent were ordered to register in this gymnasium.',
      'One line for each of them. From here they were sent to the camps.',
    ],
  },
  {
    // The whole street, as it was: what was built after 1994 is not in the drawing.
    id: 'street',
    year: 1994,
    pose: at(68, 172, 55, 4),
    without: [ID.recCenter, ID.village2, ID.villageB, ID.villageA, ID.wellness],
    patience: 14,
    scene: 'street',
    story: ['You are standing in San Carlos Street.', 'In 1994 the traffic stopped here, and two halves became one campus.'],
  },
  {
    // A shard.
    id: 'door',
    year: 1951,
    pose: at(123, 123.5, 242, 7),
    piece: [
      [-0.62, 0.86],
      [0.22, 0.6],
      [0.5, -0.2],
      [0.12, -0.62],
      [-0.5, -0.3],
    ],
    patience: 14,
    scene: 'door',
    story: ['1951. An organizer named Fred Ross came to speak on campus. A student, Herman Gallegos, asked him to work in East San Jos\u00e9.', 'The next year Ross knocked on a door there. C\u00e9sar Ch\u00e1vez lived behind it.'],
  },
  {
    // Tower Hall again, from the other side of the lawn. In 1968 there was only sky to the right of it.
    id: 'podium',
    year: 1968,
    pose: at(74, -29, 262, 6),
    without: [ID.king],
    patience: 14,
    scene: 'podium',
    solemn: true,
    story: [
      'October 16, 1968. Two students of this college, Tommie Smith and John Carlos, raised their fists on the Olympic podium in Mexico City.',
      'Their monument stands on this lawn. The second step is empty.',
      'Peter Norman, who stood there beside them, asked to be left out, so that you could stand in his place.',
    ],
  },
];

// ---------- from a picture to the lines on the glass ----------

/** Cut strokes to a convex outline given in fractions of the plate. */
export function cutTo(strokes: Stroke[], piece: [number, number][], pic: Pick<Picture, 'tanX' | 'tanY' | 'eye' | 'yaw' | 'pitch'>): Stroke[] {
  const poly = piece.map(([a, b]) => [a * pic.tanX, b * pic.tanY] as [number, number]);
  let area = 0;
  for (let i = 0; i < poly.length; i++) {
    const [ax, ay] = poly[i]!;
    const [bx, by] = poly[(i + 1) % poly.length]!;
    area += ax * by - bx * ay;
  }
  if (area < 0) poly.reverse();
  const { f } = basis(pic.yaw, pic.pitch);
  const inv = (s: Stroke, k: number) => 1 / ((s.p[k * 3]! - pic.eye.x) * f[0] + (s.p[k * 3 + 1]! - pic.eye.y) * f[1] + (s.p[k * 3 + 2]! - pic.eye.z) * f[2]);
  const out: Stroke[] = [];
  for (const s of strokes) {
    let cur: Stroke | null = null;
    const n = s.uv.length / 2;
    for (let k = 0; k + 1 < n; k++) {
      const a0 = s.uv[k * 2]!;
      const b0 = s.uv[k * 2 + 1]!;
      const da = s.uv[k * 2 + 2]! - a0;
      const db = s.uv[k * 2 + 3]! - b0;
      let t0 = 0;
      let t1 = 1;
      for (let i = 0; i < poly.length && t0 < t1; i++) {
        const [ax, ay] = poly[i]!;
        const [bx, by] = poly[(i + 1) % poly.length]!;
        const nx = -(by - ay);
        const ny = bx - ax;
        const d = nx * (a0 - ax) + ny * (b0 - ay);
        const v = nx * da + ny * db;
        if (Math.abs(v) < 1e-12) {
          if (d < 0) t0 = 2;
        } else if (v > 0) t0 = Math.max(t0, -d / v);
        else t1 = Math.min(t1, -d / v);
      }
      if (t0 >= t1) {
        cur = null;
        continue;
      }
      const w0 = inv(s, k);
      const w1 = inv(s, k + 1);
      const point = (t: number): [number, number, number] => {
        const w = (t * w1) / ((1 - t) * w0 + t * w1);
        const j = k * 3;
        return [s.p[j]! + (s.p[j + 3]! - s.p[j]!) * w, s.p[j + 1]! + (s.p[j + 4]! - s.p[j + 1]!) * w, s.p[j + 2]! + (s.p[j + 5]! - s.p[j + 2]!) * w];
      };
      if (!cur || t0 > 0) {
        cur = { uv: [a0 + da * t0, b0 + db * t0], p: point(t0), kind: s.kind, length: 0 };
        out.push(cur);
      }
      cur.uv.push(a0 + da * t1, b0 + db * t1);
      cur.p.push(...point(t1));
      cur.length += Math.hypot(da, db) * (t1 - t0);
      if (t1 < 1) cur = null;
    }
  }
  return out;
}

/** Lines stop a little before the ground edge of the glass. */
const SHEET: [number, number][] = [[-0.965, -0.95], [0.965, -0.95], [0.965, 0.95], [-0.965, 0.95]];

export function strokesFor(spec: Pick<PlateSpec, 'skyline' | 'piece'>, pic: Picture): Stroke[] {
  let s = traceStrokes(pic, { minLength: spec.piece ? 0.012 : 0.018 });
  if (spec.skyline) s = s.filter((k) => k.kind === 'sky');
  s = cutTo(s, SHEET, pic);
  if (spec.piece) s = cutTo(s, spec.piece, pic);
  const shortest = spec.piece ? 0.012 : 0.02;
  s = s.filter((k) => k.length > shortest);
  return spread(s, spec.piece ? 0.011 : 0.016).slice(0, 110);
}

export function drawingFor(spec: PlateSpec, pic: Picture): Drawing {
  return makeDrawing(spec.pose, pic.eye, strokesFor(spec, pic));
}
