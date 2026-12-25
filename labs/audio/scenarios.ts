/**
 * What the checks render and the lab can play: scripted minutes on campus and every layer on its own. A scenario is
 * plain data; `poseAt` turns it into where the listener is at a given second. No audio, no DOM.
 */
import type { MoverKind, MoverList } from '../../src/audio/mover-list';
import type { RideEventLike, RideLike } from '../../src/audio/ride';
import type { LayerId, Surface } from '../../src/audio/types';

type Leg = { to: readonly [x: number, z: number]; speed: number } | { wait: number; look?: number };

export interface Scenario {
  id: string;
  title: string;
  hours: number;
  seconds: number;
  start: readonly [x: number, z: number];
  /** Compass degrees at the start. */
  yaw: number;
  legs?: readonly Leg[];
  only?: readonly LayerId[];
  /** Overrides the ground, to hear one surface. */
  surface?: Surface;
  ride?: readonly RidePart[];
  planeAfter?: number;
  /** Only fountains, only pools...: one fixture kind by itself. */
  fixture?: string;
  /** Wind that does not change, 0 to 1, to hear the recording without the gusts. */
  wind?: number;
  /** Cars and people another system would drive. */
  movers?: readonly MoverPath[];
  note: string;
}

/** Something that drives or walks along straight lines at one speed. */
export interface MoverPath {
  id: string;
  kind: MoverKind;
  /** Seconds into the scenario. */
  at: number;
  speed: number;
  surface?: string;
  points: readonly (readonly [x: number, z: number])[];
}

/** One stretch of a scripted bike ride. Speed runs linearly from the last part's end speed to this one's. */
interface RidePart {
  seconds: number;
  speed: number;
  surface: string;
  pedalling?: number;
  braking?: number;
  /** Fired at the start of the part. */
  event?: Omit<RideEventLike, 'n'>;
}

export interface Pose {
  x: number;
  z: number;
  vx: number;
  vz: number;
  yaw: number;
  ride: RideLike | null;
  /** Speed on the bike. */
  speed: number;
}

const WALK = 2.4;
const RUN = 6;

export const WALKS: readonly Scenario[] = [
  {
    id: 'walk-lawn-1000',
    title: 'Tower Hall lawn, 10:00',
    hours: 10,
    seconds: 60,
    start: [-22, 56],
    yaw: 20,
    legs: [{ wait: 6 }, { to: [-30, 40], speed: WALK }, { to: [-38, 22], speed: WALK }, { wait: 5, look: 60 }, { to: [-60, 30], speed: WALK }, { to: [-50, 62], speed: WALK }, { to: [-25, 75], speed: WALK }, { to: [-13, 70], speed: WALK }, { wait: 30, look: 0 }],
    planeAfter: 22,
    note: 'Starts where the game starts, beside the fountain. Crosses the lawn, waits on the walk by the hall, returns to the fountain. A plane passes.',
  },
  {
    id: 'walk-corner-1700',
    title: 'Corner of 4th and San Fernando, 17:00',
    hours: 17,
    seconds: 60,
    start: [-203, -37],
    yaw: 300,
    legs: [{ to: [-222, -52], speed: WALK }, { to: [-234, -62], speed: WALK }, { wait: 22, look: 270 }, { to: [-226, -48], speed: WALK }, { to: [-214, -28], speed: WALK }, { to: [-200, -5], speed: WALK }, { wait: 30, look: 240 }],
    planeAfter: 999,
    note: 'From the library terrace to the corner, waits there for 22 s, then goes down 4th Street along the library.',
  },
  {
    id: 'walk-paseo-2100',
    title: '7th Street paseo, 21:00',
    hours: 21,
    seconds: 60,
    start: [62, -197],
    yaw: 145,
    legs: [{ to: [88, -159], speed: WALK }, { to: [116, -113], speed: WALK }, { wait: 14, look: 120 }, { to: [124, -97], speed: WALK }, { to: [140, -70], speed: WALK }, { wait: 30, look: 150 }],
    planeAfter: 999,
    note: 'From San Fernando Street into campus, past Clark Hall to the middle of the paseo.',
  },
];

const solo = (id: LayerId | string, layer: LayerId, title: string, hours: number, at: readonly [number, number], yaw: number, note: string, more: Partial<Scenario> = {}): Scenario => ({ id: `layer-${id}`, title, hours, seconds: 40, start: at, yaw, only: [layer], note, ...more });

export const LAYER_SCENES: readonly Scenario[] = [
  solo('city', 'city', 'The city, far off', 14, [-22, 56], 20, 'Tower lawn'),
  solo('avenue', 'avenue', 'Traffic wash', 17, [-234, -62], 270, 'Corner of 4th and San Fernando'),
  solo('passby', 'passby', 'Single vehicles', 17, [-234, -62], 270, 'Corner of 4th and San Fernando', { seconds: 60 }),
  solo('plane', 'plane', 'A jet landing', 12, [-22, 56], 200, 'Tower lawn, looking south-west', { planeAfter: 2 }),
  solo('wind', 'wind', 'Wind in the trees', 15, [5, -53], 0, 'Rose garden'),
  solo('birds', 'birds', 'Birds', 7.5, [5, -53], 0, 'Rose garden', { seconds: 60 }),
  solo('crickets', 'crickets', 'Crickets', 21, [-22, 56], 20, 'Tower lawn'),
  solo('people', 'people', 'People', 12, [187, -92], 0, 'Terrace of the Student Union'),
  solo('fountain', 'places', 'Fountain', 12, [-22, 62], 90, 'Fountain on the Tower lawn', { fixture: 'fountain' }),
  solo('pool', 'places', 'Pool', 14, [375, 28], 180, 'Edge of the 50 m pool', { fixture: 'pool' }),
  solo('air', 'places', 'Air handlers', 12, [-10, -20], 150, 'Behind Tower Hall', { fixture: 'air' }),
  solo('plant', 'places', 'Central plant', 12, [432, -70], 0, 'Beside the cogeneration plant', { fixture: 'plant' }),
  solo('movers', 'movers', 'Cars and people of other systems', 17, [-234, -62], 300, 'Corner of 4th and San Fernando. Two cars, a truck, a cart, a bike, a walker and a runner, moved by a script', {
    seconds: 40,
    movers: [
      { id: 'car:1', kind: 'car', at: 1, speed: 11, points: [[-287, -150], [-191, 40]] },
      { id: 'walker:1', kind: 'footsteps', at: 6, speed: 1.5, points: [[-226, -52], [-240, -62], [-249, -75]] },
      { id: 'truck:1', kind: 'truck', at: 12, speed: 9, points: [[-287, -150], [-191, 40]] },
      { id: 'bike:1', kind: 'bike', at: 20, speed: 5.5, surface: 'concrete', points: [[-262, -108], [-205, 8]] },
      { id: 'cart:1', kind: 'cart', at: 24, speed: 4.5, surface: 'concrete', points: [[-205, 0], [-250, -90]] },
      { id: 'runner:1', kind: 'footsteps', at: 27, speed: 5.5, points: [[-250, -90], [-212, -20]] },
      { id: 'car:2', kind: 'car', at: 29, speed: 13, points: [[-150, -118], [-330, -22]] },
    ],
  }),
  ...(['concrete', 'asphalt', 'paving', 'grass', 'dirt'] as const).map((surface) =>
    solo(`steps-${surface}`, 'steps', `Footsteps on ${surface}`, 12, [0, 0], 0, 'Stroll, walk, run', { surface, seconds: 20, legs: [{ to: [0, -7], speed: 1.2 }, { to: [0, -23], speed: WALK }, { wait: 1 }, { to: [0, -47], speed: RUN }, { wait: 9 }] }),
  ),
  solo('ride', 'ride', 'A bike ride', 15, [0, 0], 0, 'Mount, pedal and coast on concrete, bricks, asphalt, grass and earth, brake, hit a kerb, get off', {
    seconds: 44,
    ride: [
      { seconds: 1.5, speed: 0, surface: 'concrete', event: { kind: 'mount', strength: 0 } },
      { seconds: 5, speed: 7, surface: 'concrete', pedalling: 1 },
      { seconds: 4, speed: 8, surface: 'concrete', pedalling: 0.8 },
      { seconds: 4, speed: 6.5, surface: 'concrete', pedalling: 0 },
      { seconds: 5, speed: 6, surface: 'brick', pedalling: 0.7 },
      { seconds: 5, speed: 8, surface: 'asphalt', pedalling: 0.9, event: { kind: 'bump', strength: 2, wheel: 'front' } },
      { seconds: 0.2, speed: 8, surface: 'asphalt', event: { kind: 'bump', strength: 1.6, wheel: 'rear' } },
      { seconds: 3, speed: 7, surface: 'asphalt', event: { kind: 'hop', strength: 2 } },
      { seconds: 0.4, speed: 7, surface: 'asphalt', event: { kind: 'land', strength: 2.4, wheel: 'front' } },
      { seconds: 4, speed: 4, surface: 'grass', pedalling: 0.8 },
      { seconds: 4, speed: 5, surface: 'soil', pedalling: 0.9 },
      { seconds: 2.5, speed: 1, surface: 'concrete', braking: 1, event: { kind: 'skid', strength: 5 } },
      { seconds: 1, speed: 0, surface: 'concrete', braking: 0.4 },
      { seconds: 1.5, speed: 0, surface: 'concrete', event: { kind: 'crash', strength: 2.5 } },
      { seconds: 0.6, speed: 0, surface: 'concrete', event: { kind: 'scrape', strength: 1.5 } },
      { seconds: 2, speed: 0, surface: 'concrete', event: { kind: 'dismount', strength: 0 } },
    ],
  }),
];

/** Standing still at places all over campus, ambience only: is any of them much too loud or dead silent? */
export const PLACE_SCENES: readonly Scenario[] = (
  [
    ['lawn', 'Tower lawn', [-30, 40]],
    ['corner', 'Corner of 4th and San Fernando', [-234, -62]],
    ['paseo', 'Paseo by Clark Hall', [100, -140]],
    ['union', 'Terrace of the Student Union', [187, -92]],
    ['library', 'Library terrace', [-203, -37]],
    ['courtyard', 'Sweeney courtyard', [197, 144]],
    ['duncan', 'Duncan courtyard', [74, 315]],
    ['rose', 'Rose garden', [5, -53]],
    ['tenth', '10th Street kerb', [500, -75]],
    ['pool', 'Edge of the pool', [375, 28]],
    ['village', 'Between the Campus Village towers', [486, 40]],
    ['salvador', 'San Salvador Street', [100, 345]],
  ] as const
).flatMap(([id, title, at]) =>
  ([14, 21] as const).map((hours): Scenario => ({ id: `place-${id}-${hours}00`, title: `${title}, ${hours}:00`, hours, seconds: 24, start: at, yaw: 0, only: ['city', 'avenue', 'passby', 'wind', 'birds', 'crickets', 'people', 'places'], note: 'Standing still, no steps' })),
);

const AMBIENCE: readonly LayerId[] = ['city', 'avenue', 'passby', 'plane', 'wind', 'birds', 'crickets', 'people', 'places'];
/** The walks without footsteps, to measure how evenly the places blend into each other. */
export const AMBIENCE_SCENES: readonly Scenario[] = WALKS.map((w) => ({ ...w, id: w.id.replace('walk-', 'ambience-'), title: `${w.title}, no footsteps`, only: AMBIENCE }));

/** Everything that sustains, alone and long enough for a repeat to show. */
export const LOOP_SCENES: readonly Scenario[] = LAYER_SCENES.filter((s) => ['city', 'avenue', 'wind', 'crickets', 'people', 'fountain', 'pool', 'air', 'plant'].some((id) => s.id === `layer-${id}`)).map((s) => ({ ...s, id: s.id.replace('layer-', 'loop-'), title: `${s.title}, three minutes`, seconds: 180, wind: 0.3 }));

export const SCENARIOS: readonly Scenario[] = [...WALKS, ...AMBIENCE_SCENES, ...LAYER_SCENES, ...PLACE_SCENES];

const turn = (from: number, to: number, by: number): number => {
  let d = (to - from) % (2 * Math.PI);
  if (d > Math.PI) d -= 2 * Math.PI;
  if (d < -Math.PI) d += 2 * Math.PI;
  return from + Math.max(-by, Math.min(by, d));
};

/** Moves the cars and people of a scenario to where they are at `time`: adds them, moves them, removes them. */
export function moveMovers(paths: readonly MoverPath[], time: number, list: MoverList): void {
  for (const p of paths) {
    let left = (time - p.at) * p.speed;
    let at: { x: number; y: number; z: number; speed: number; surface?: string } | null = null;
    for (let i = 1; left >= 0 && i < p.points.length && !at; i++) {
      const [a, b] = [p.points[i - 1]!, p.points[i]!];
      const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (left <= length) at = { x: a[0] + ((b[0] - a[0]) * left) / length, y: 0, z: a[1] + ((b[1] - a[1]) * left) / length, speed: p.speed, surface: p.surface };
      else left -= length;
    }
    if (!at) list.remove(p.id);
    else if (list.items.has(p.id)) list.move(p.id, at);
    else list.add(p.id, p.kind, at);
  }
}

/** Steps through a scenario. Call `advance` with the time passed since the last call. */
export class Player {
  readonly pose: Pose;
  private leg = 0;
  private waited = 0;
  private wanted: number;
  private part = 0;
  private partTime = 0;
  private partSpeed = 0;
  private readonly bike: { surface: string; pedalling: number; braking: number; crank: number; frontAir: number; rearAir: number; events: RideEventLike[] } | null;

  constructor(private readonly scenario: Scenario) {
    this.wanted = (scenario.yaw * Math.PI) / 180;
    this.bike = scenario.ride ? { surface: scenario.ride[0]!.surface, pedalling: 0, braking: 0, crank: 0, frontAir: 0, rearAir: 0, events: [] } : null;
    this.pose = { x: scenario.start[0], z: scenario.start[1], vx: 0, vz: 0, yaw: this.wanted, ride: this.bike, speed: 0 };
    this.fire();
  }

  private fire(): void {
    const e = this.scenario.ride?.[this.part]?.event;
    if (e && this.bike) this.bike.events = [...this.bike.events.slice(-7), { ...e, n: (this.bike.events.at(-1)?.n ?? 0) + 1 }];
  }

  advance(dt: number): Pose {
    const p = this.pose;
    if (this.bike) {
      const parts = this.scenario.ride!;
      this.partTime += dt;
      while (this.part < parts.length - 1 && this.partTime >= parts[this.part]!.seconds) {
        this.partTime -= parts[this.part]!.seconds;
        this.partSpeed = parts[this.part]!.speed;
        this.part++;
        this.fire();
      }
      const now = parts[this.part]!;
      p.speed = this.partSpeed + (now.speed - this.partSpeed) * Math.min(1, this.partTime / now.seconds);
      this.bike.surface = now.surface;
      this.bike.pedalling = now.pedalling ?? 0;
      this.bike.braking = now.braking ?? 0;
      this.bike.crank += (this.bike.pedalling * p.speed * dt * 2 * Math.PI) / 5.4;
      p.vz = -p.speed;
      p.z += p.vz * dt;
      return p;
    }
    let left = dt;
    p.vx = 0;
    p.vz = 0;
    while (left > 1e-9) {
      const leg = this.scenario.legs?.[this.leg];
      if (!leg) break;
      if ('wait' in leg) {
        if (leg.look !== undefined) this.wanted = (leg.look * Math.PI) / 180;
        const use = Math.min(left, leg.wait - this.waited);
        this.waited += use;
        left -= use;
        if (this.waited >= leg.wait - 1e-9) {
          this.leg++;
          this.waited = 0;
        }
        continue;
      }
      const dx = leg.to[0] - p.x;
      const dz = leg.to[1] - p.z;
      const d = Math.hypot(dx, dz);
      const go = Math.min(d, leg.speed * left);
      if (d > 1e-6) {
        p.x += (dx / d) * go;
        p.z += (dz / d) * go;
        p.vx = (dx / d) * leg.speed;
        p.vz = (dz / d) * leg.speed;
        this.wanted = Math.atan2(dx, -dz);
      }
      left -= go / leg.speed;
      if (go >= d - 1e-6) this.leg++;
    }
    p.speed = Math.hypot(p.vx, p.vz);
    // Heads turn at up to 140 degrees a second.
    p.yaw = turn(p.yaw, this.wanted, 2.4 * dt);
    return p;
  }
}
