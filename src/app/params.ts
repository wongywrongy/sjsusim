/**
 * URL parameters for repeatable views. Pure: no DOM.
 *
 *   ?pos=x,z            stand on the ground at (x, z)
 *   ?pos=x,y,z          camera (eye) position. If y is more than 0.5 m above standing eye height there, the camera
 *                       flies and stays exactly at (x, y, z); otherwise the player stands on the ground at (x, z).
 *   ?look=yaw,pitch     degrees. Yaw is a compass bearing: 0 north (-Z), 90 east (+X). Pitch: 0 level, -90 straight down.
 *   ?time=13.5          local solar time in hours, 0..24
 *   ?quality=low|medium|high|max   max is medium with sharper textures and more detail further out, for strong laptops
 *   ?fly=1              start in free flight even at ground level
 *   ?flat=1             ignore public/data and run on the flat plane (tests the no-data path)
 *   ?ui=0               hide the start overlay and the debug readout (credits stay). This is also what automation
 *                       gets by default (navigator.webdriver, i.e. tools/shot.mjs); ?ui=1 forces the overlay on there.
 *   ?debug=1            show position, heading and render counts; F toggles flight, P prints a view URL
 *   ?without=light,trees   leave parts of the game out: light, nature, stream, trees, people, game (the slot names in
 *                       systems.ts). A part with a stand-in runs that instead; the others are simply not there.
 *   ?bench=1            the benchmark (src/bench): a fixed route, then a result. ?bench=10 goes round ten times. It sets
 *                       the time of day, hides the menus and takes medium unless `quality` says otherwise
 */
import type { QualityLevel } from '../../shared/types';
import type { Preset } from './textures';

export interface ViewParams {
  /** Camera position if given. y is null for the two-number form. */
  pos: { x: number; y: number | null; z: number } | null;
  /** Degrees. */
  look: { yaw: number; pitch: number } | null;
  time: number | null;
  quality: QualityLevel | null;
  /** `?quality=max`: quality is then medium. */
  preset: Preset | null;
  fly: boolean;
  flat: boolean;
  /** `auto` = on for people, off under automation. */
  ui: 'auto' | 'on' | 'off';
  debug: boolean;
  /** Names from `?without=`, lower case. Which names exist is up to the system list, not to this file. */
  without: string[];
  /** Rounds of the benchmark's route, 0 = the normal game. */
  bench: number;
  /** Human-readable complaints about values that were ignored. */
  problems: string[];
}

const numbers = (raw: string): number[] | null => {
  const parts = raw.split(',').map((p) => p.trim());
  if (parts.some((p) => p === '')) return null;
  const out = parts.map(Number);
  return out.every(Number.isFinite) ? out : null;
};

const flag = (q: URLSearchParams, name: string, fallback: boolean): boolean => {
  const v = q.get(name);
  if (v === null) return fallback;
  return !(v === '0' || v === 'false' || v === 'off' || v === 'no');
};

export function parseParams(search: string): ViewParams {
  const q = new URLSearchParams(search);
  const out: ViewParams = { pos: null, look: null, time: null, quality: null, preset: null, fly: flag(q, 'fly', false), flat: flag(q, 'flat', false), ui: q.has('ui') ? (flag(q, 'ui', true) ? 'on' : 'off') : 'auto', debug: flag(q, 'debug', false), without: [], bench: 0, problems: [] };
  out.without = [...new Set((q.getAll('without').join(',')).split(',').map((s) => s.trim().toLowerCase()).filter(Boolean))];

  const pos = q.get('pos');
  if (pos !== null) {
    const n = numbers(pos);
    if (n && n.length === 3) out.pos = { x: n[0]!, y: n[1]!, z: n[2]! };
    else if (n && n.length === 2) out.pos = { x: n[0]!, y: null, z: n[1]! };
    else out.problems.push(`pos="${pos}" ignored: expected x,y,z or x,z in meters`);
  }

  const look = q.get('look');
  if (look !== null) {
    const n = numbers(look);
    if (n && (n.length === 1 || n.length === 2)) out.look = { yaw: n[0]!, pitch: Math.max(-90, Math.min(90, n[1] ?? 0)) };
    else out.problems.push(`look="${look}" ignored: expected yawDeg,pitchDeg`);
  }

  const time = q.get('time');
  if (time !== null) {
    const t = Number(time);
    if (time.trim() !== '' && Number.isFinite(t) && t >= 0 && t <= 24) out.time = t % 24;
    else out.problems.push(`time="${time}" ignored: expected hours from 0 to 24`);
  }

  const quality = q.get('quality');
  if (quality !== null) {
    if (quality === 'low' || quality === 'medium' || quality === 'high') out.quality = quality;
    else if (quality === 'max') [out.quality, out.preset] = ['medium', 'max'];
    else out.problems.push(`quality="${quality}" ignored: expected low, medium, high or max`);
  }

  const bench = q.get('bench');
  if (bench !== null && bench !== '0') {
    const n = Number(bench || 1);
    if (Number.isInteger(n) && n > 0 && n <= 60) Object.assign(out, { bench: n, ui: 'off', time: 15.5, quality: out.quality ?? 'medium' });
    else out.problems.push(`bench="${bench}" ignored: expected a number of rounds from 1 to 60`);
  }
  return out;
}

/**
 * A view with its gaps filled from another, field by field. A position brings its own fly flag along.
 * This is how the URL sits on top of a lab's `view` option, at start and for every later goto().
 */
export function mergeView(view: ViewParams, under: ViewParams | null): ViewParams {
  if (!under) return view;
  const out: ViewParams = { ...view };
  if (!out.pos && under.pos) {
    out.pos = under.pos;
    out.fly = view.fly || under.fly;
  }
  out.look ??= under.look;
  out.time ??= under.time;
  if (!out.quality) [out.quality, out.preset] = [under.quality, under.preset];
  return out;
}

const round = (v: number, digits: number) => {
  const s = v.toFixed(digits);
  return s.includes('.') ? s.replace(/\.?0+$/, '') : s;
};

/** The query string that reproduces a view. Angles in radians in, degrees out. */
export function formatView(eye: { x: number; y: number; z: number }, yaw: number, pitch: number, hours: number, quality?: QualityLevel | Preset): string {
  let yawDeg = ((yaw * 180) / Math.PI) % 360;
  if (yawDeg < 0) yawDeg += 360;
  const parts = [
    `pos=${round(eye.x, 2)},${round(eye.y, 2)},${round(eye.z, 2)}`,
    `look=${round(yawDeg, 1)},${round((pitch * 180) / Math.PI, 1)}`,
    `time=${round(hours, 2)}`,
  ];
  if (quality) parts.push(`quality=${quality}`);
  return `?${parts.join('&')}`;
}
