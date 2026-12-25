/**
 * One scripted ride, described in the query string, so a list of pictures needs no code:
 *
 *   route=seventh|carlos|lawn  from=METERS  pace=walk|run|ride|sprint      a pilot follows the real walk
 *   at=X,Z  yaw=DEG  v=M/S  foot=1                                         or start anywhere, by hand
 *   keys=w:0-9,d:1-2,space:1.5,r:0.3     which keys are down when, in seconds from the start (a single time is a tap)
 *   turn=0:0,1:90                        where the player looks beside `yaw`, degrees at times, in between it glides
 *   pitch=DEG  lead=SECONDS              look up or down; how long it runs before the (first) picture
 *   strip=N  every=STEPS  cols=N         N pictures, that many 1/60 s apart, on one sheet
 *   cam=first|chase|side|left|front|top|wheel|low
 *   time=HOURS  sway=0..1
 */
import type { PathFeature } from '../../shared/types';
import { type PlayerCommand, type PlayerState, emptyCommand } from '../../src/player/state';
import { Pilot, bearing } from './pilot';
import { routes } from './routes';

const DEG = Math.PI / 180;

export type Shot = Record<string, string | undefined>;

export const CAMERAS = {
  /** Meters to the right of the bike, above the ground, and ahead of it; then the point looked at, the same way. */
  chase: { from: [1.1, 1.9, -4.2], to: [0, 0.8, 1.2] },
  side: { from: [3.2, 1.0, 0.5], to: [0, 0.75, 0.5] },
  left: { from: [-3.2, 1.0, 0.5], to: [0, 0.75, 0.5] },
  front: { from: [0.9, 1.25, 4.4], to: [0, 0.75, 0.4] },
  top: { from: [0, 6, 0.3], to: [0, 0, 0.5] },
  wheel: { from: [1.15, 0.3, 1.3], to: [0, 0.22, 0.75] },
  low: { from: [2.6, 0.28, -0.6], to: [0, 0.4, 0.5] },
} as const;
export type CameraName = keyof typeof CAMERAS | 'first';

export interface Take {
  start: { x: number; z: number; yaw: number; speed: number; riding: boolean };
  /** What is pressed `t` seconds after the start. */
  command(s: PlayerState, t: number): PlayerCommand;
  /** `command` looks where the player would without the bike turning the view; the lab adds what the bike turned. */
  byHand: boolean;
  /** Times at which R is tapped. */
  toggles: number[];
  lead: number;
  strip: number;
  every: number;
  cols: number;
  camera: CameraName;
}

const number = (v: string | undefined, fallback: number) => (v === undefined || v === '' || !Number.isFinite(Number(v)) ? fallback : Number(v));

/** 'w:0-9,d:1-2' as a function: is this key down at time t? */
function readKeys(text: string): (key: string, t: number) => boolean {
  const spans = text.split(',').filter(Boolean).map((part) => {
    const [key, when = '0-999'] = part.split(':');
    const [a, b] = when.split('-').map(Number);
    return { key: key!.toLowerCase(), a: a!, b: b ?? a! + 0.05 };
  });
  return (key, t) => spans.some((s) => s.key === key && t >= s.a - 1e-6 && t < s.b);
}

function readTurn(text: string): (t: number) => number {
  const points = text.split(',').filter(Boolean).map((p) => p.split(':').map(Number) as [number, number]);
  return (t) => {
    if (!points.length) return 0;
    let last = points[0]!;
    for (const p of points) {
      if (p[0] > t) return last[1] + ((p[1] - last[1]) * Math.max(0, t - last[0])) / Math.max(1e-6, p[0] - last[0]);
      last = p;
    }
    return last[1];
  };
}

export function readTake(q: Shot, paths: PathFeature[]): Take {
  const pace = q.pace ?? 'ride';
  const riding = q.foot === undefined && (pace === 'ride' || pace === 'sprint');
  const run = pace === 'run' || pace === 'sprint';
  const pitch = number(q.pitch, -4);
  const down = readKeys(q.keys ?? (q.route ? '' : 'w:0-999'));
  const turn = readTurn(q.turn ?? '');
  const toggles = (q.keys ?? '').split(',').filter((k) => k.toLowerCase().startsWith('r:')).map((k) => Number(k.slice(2)));
  const camera = (q.cam ?? 'first') as CameraName;
  if (camera !== 'first' && !(camera in CAMERAS)) throw new Error(`cam=${camera}: use first, ${Object.keys(CAMERAS).join(', ')}`);
  const strip = number(q.strip, 1);
  const common = { toggles, lead: number(q.lead, 3), strip, every: number(q.every, 2), cols: number(q.cols, Math.ceil(Math.sqrt(strip))), camera };

  if (q.route) {
    const route = routes(paths).find((r) => r.id === q.route);
    if (!route) throw new Error(`route=${q.route}: use ${routes(paths).map((r) => r.id).join(', ')}`);
    const pilot = new Pilot(route.points, { run, pitch, loop: route.loop });
    const from = number(q.from, 0);
    const [x, z] = pilot.at(from);
    const [nx, nz] = pilot.at(from + 2);
    pilot.seek(from);
    return {
      ...common,
      byHand: false,
      start: { x, z, yaw: bearing(nx - x, nz - z), speed: number(q.v, { walk: 1.4, run: 6, ride: 8, sprint: 11 }[pace] ?? 8), riding },
      command: (s, t) => ({ ...pilot.command(s), jump: down('space', t) }),
    };
  }
  const [x = -22, z = 56] = (q.at ?? '-22,56').split(',').map(Number);
  const yaw = number(q.yaw, 20) * DEG;
  return {
    ...common,
    byHand: true,
    start: { x, z, yaw, speed: number(q.v, riding ? 8 : 0), riding },
    command: (_s, t) => ({
      ...emptyCommand(yaw + turn(t) * DEG, pitch * DEG),
      moveZ: (down('w', t) ? 1 : 0) - (down('s', t) ? 1 : 0),
      moveX: (down('d', t) ? 1 : 0) - (down('a', t) ? 1 : 0),
      run: run || down('shift', t),
      jump: down('space', t),
    }),
  };
}
