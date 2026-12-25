/**
 * Every number that shapes how the bike rides, in real units (meters, seconds, kilograms, watts). Pure data.
 * README.md says what to change for which feel.
 */
import { PLAYER } from '../player/state';

const DEG = Math.PI / 180;

export const RIDE = {
  // ---------- the bike ----------
  /** Axle to axle. The rear axle is straight below the rider's eyes, at the player's own position. */
  wheelbase: 1.08,
  wheelRadius: 0.34,
  /** Collision circle at each axle. The same as a walker's, so wherever you can walk you can ride, and get off. */
  bodyRadius: PLAYER.radius,
  /** Collision circle between the axles: frame and legs. */
  middleRadius: 0.25,
  /** Rider and bike. */
  mass: 92,
  gravity: 9.81,

  // ---------- pedals ----------
  /** Best acceleration from a standstill, m/s2. */
  startAccel: 3.1,
  /**
   * Power against speed: `burst` watts up to `from` m/s (standing on the pedals), easing to `steady` at `to` m/s.
   * `steady` sets the top speed: 215 W holds 8.0 m/s on concrete, 520 W holds 11.1.
   */
  cruise: { burst: 880, steady: 215, from: 5.4, to: 8 },
  sprint: { burst: 1080, steady: 520, from: 7, to: 11 },
  /** Air drag: half density times drag area, kg/m. An upright rider. */
  airDrag: 0.5 * 1.2 * 0.55,
  /** Meters per turn of the cranks, cruising and sprinting (hub gear). Looks and sound only. */
  development: 5.4,
  sprintDevelopment: 6.9,

  // ---------- brakes and going backwards ----------
  brake: 5.6,
  /** Pushing back with the feet: top speed and acceleration. */
  paddleSpeed: 1.1,
  paddleAccel: 2.4,
  /** Hold brake this long at a standstill before the bike goes backwards. */
  paddleDelay: 0.22,

  // ---------- steering ----------
  /** Hardest carve, as sideways g on good pavement. 0.75 is a 37 degree lean. */
  carve: 0.75,
  /** Tightest turn radius when slow, m. */
  minRadius: 1.5,
  /** Turning on the spot with a foot down, rad/s. Fades out by `pivotUntil` m/s. */
  pivot: 2.1,
  pivotUntil: 2.4,
  /** How quickly the bike answers the steering, 1/s: light when slow, weighty when fast. */
  answerSlow: 15,
  answerFast: 9,
  /** The bike turns toward the view: rad/s per radian of difference, and how far ahead it anticipates, s. */
  follow: 3.6,
  followLead: 0.13,
  maxLean: 40 * DEG,

  // ---------- ground ----------
  /** Highest single step the wheels take. More is a wall. */
  maxStep: 0.26,
  /** Height the rider can heave the bike over in one go before giving up and hopping off, m. */
  maxLift: 0.42,
  /** Speed while heaving it over, m/s. */
  crawl: 0.9,
  /** Share of a wheel's hit against an edge that is lost, on top of the climb itself. */
  hitLoss: 0.12,
  /** How fast a wheel takes on the ground's upward speed, s. Longer: flatter pops off curbs. */
  popTime: 0.1,
  /** Tires and knees keep the wheels down over crests up to this many m/s2. */
  stick: 45,
  /** Bunny hop: upward speed of the front and rear wheel. Clears about 0.27 m. */
  hopFront: 2.5,
  hopRear: 2.25,
  /** Rolling down a flight of stairs is held to this speed. */
  stairSpeed: 3.2,
  /** Speed at the foot of a flight of stairs when the rider steps off to walk up. */
  stepOffSpeed: 2.6,
  /** Pedalling against something that will not give for this long: hop off. Only where walking gets further. */
  giveUp: 0.45,
  /** The same with walls around the bike, in a place too narrow to turn it. */
  jammed: 0.8,

  // ---------- walls ----------
  /** Head-on: this share of the lost speed comes back, up to `maxBounce` m/s. */
  bounce: 0.1,
  maxBounce: 0.7,
  /** Scraping along a wall slows the bike by this much, m/s2. */
  scrape: 1.6,

  // ---------- getting off ----------
  /** Running out the speed after hopping off, m/s2. */
  runOut: 7,

  /** Nothing goes faster than this, whatever the hill. */
  maxSpeed: 17,
} as const;

/** Rolling and grip by surface. `roll` is the rolling resistance coefficient, `grip` scales carving, braking and pedalling. */
export interface SurfaceFeel {
  roll: number;
  grip: number;
  /** 0 smooth .. 1 rough: how much the bars shake, and a loudness hint for rolling sound. */
  rough: number;
  /** Distance between joints that tick under the wheels, m. 0: none. */
  joints: number;
}

export type SurfaceId = 'concrete' | 'plates' | 'brick' | 'asphalt' | 'grass' | 'soil' | 'mulch' | 'court' | 'steps' | 'water';

export const SURFACES: Record<SurfaceId, SurfaceFeel> = {
  concrete: { roll: 0.006, grip: 1, rough: 0.12, joints: 1.5 },
  plates: { roll: 0.0065, grip: 1, rough: 0.16, joints: 3 },
  brick: { roll: 0.012, grip: 0.94, rough: 0.6, joints: 0.2 },
  asphalt: { roll: 0.0075, grip: 1, rough: 0.25, joints: 0 },
  court: { roll: 0.007, grip: 1, rough: 0.08, joints: 0 },
  steps: { roll: 0.01, grip: 0.9, rough: 0.3, joints: 0 },
  soil: { roll: 0.05, grip: 0.72, rough: 0.45, joints: 0 },
  grass: { roll: 0.14, grip: 0.62, rough: 0.5, joints: 0 },
  mulch: { roll: 0.22, grip: 0.5, rough: 0.7, joints: 0 },
  water: { roll: 0.16, grip: 0.6, rough: 0.2, joints: 0 },
};
