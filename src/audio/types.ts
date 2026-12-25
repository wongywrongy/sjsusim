/** Shared shapes of the sound track. No imports, no DOM. */

/** What a shoe or a wheel meets. */
export type Surface = 'concrete' | 'asphalt' | 'paving' | 'grass' | 'dirt';
export const SURFACES: readonly Surface[] = ['concrete', 'asphalt', 'paving', 'grass', 'dirt'];

/** Volume groups: one slider each in a menu. */
export type SoundGroup = 'ambience' | 'places' | 'steps' | 'ride' | 'ui';
export const GROUPS: readonly SoundGroup[] = ['ambience', 'places', 'steps', 'ride', 'ui'];

/** Everything the engine is told each update. World frame: meters, +X east, -Z north, yaw 0 = north, clockwise. */
export interface Frame {
  x: number;
  y: number;
  z: number;
  vx: number;
  vy: number;
  vz: number;
  yaw: number;
  /** Local solar time, [0, 24). */
  hours: number;
  /** Ground height under the player. */
  ground: number;
  /** Feet on the ground. False while jumping, falling or flying: no steps then. */
  grounded: boolean;
  /** Wind now at the player, 0 still .. about 1. */
  wind: number;
}

export const emptyFrame = (): Frame => ({ x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, yaw: 0, hours: 12, ground: 0, grounded: true, wind: 0.25 });

/** Parts of the soundscape that can be rendered or muted on their own. */
export type LayerId = 'city' | 'avenue' | 'passby' | 'plane' | 'wind' | 'birds' | 'crickets' | 'people' | 'places' | 'movers' | 'steps' | 'ride';
export const LAYERS: readonly LayerId[] = ['city', 'avenue', 'passby', 'plane', 'wind', 'birds', 'crickets', 'people', 'places', 'movers', 'steps', 'ride'];

/** One line per scheduled sound, for the checks: they look for clicks exactly here. */
export interface SoundEvent {
  /** Context time of the start and the end. */
  start: number;
  end: number;
  layer: LayerId | 'ui';
  sound: string;
  /** Fade in and out at the ends, seconds. */
  fade: number;
  /** For takes: which one. */
  take?: number;
}
export type SoundLog = (event: SoundEvent) => void;

// ---------- the sound table (sounds.gen.ts, written by labs/audio/tools/build_sounds.py) ----------

export interface Take {
  /** Seconds into the file, and length. */
  at: number;
  dur: number;
  /** Vehicles: the moment of closest approach, seconds after `at`. */
  peak?: number;
  /** What it is: "house finch", "van". */
  label?: string;
  /** Which entry of `credits` it comes from. */
  credit: number;
}

export interface SoundCredit {
  title: string;
  author: string;
  license: 'CC0 1.0' | 'Public domain' | 'Synthesized';
  url: string;
  /** What was done to it. */
  edit: string;
}

export interface SoundDef {
  /** Relative to public/. */
  file: string;
  bytes: number;
  seconds: number;
  sampleRate: number;
  /** A texture is sustained by the crossfading player; takes are one-shots cut from one file. */
  kind: 'texture' | 'takes';
  /** Seconds from the start of the file to its first sound; undoes the delay some MP3 decoders add. */
  onset: number;
  /** Integrated loudness (texture) or loudest 0.4 s (takes), and sample peak. Engine gains assume these. */
  lufs: number;
  peakDb: number;
  /** One line: what it is and where it is used. */
  use: string;
  takes?: Take[];
  credits: SoundCredit[];
}
