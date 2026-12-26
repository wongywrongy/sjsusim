/**
 * From frame times to the result: averages, the worst 1%, which part of the computer is the limit, and the text to copy.
 * Pure: no DOM, no clock.
 */
import { typical } from '../app/resolution';

/** The frames of one leg, one entry per frame. NaN in `gpu`: no answer for that frame. */
export interface Frames {
  /** Which leg of the route, and which round. */
  leg: string;
  lap: number;
  /** Milliseconds from this frame to the next. Hitches are in here, nothing is left out. */
  ms: ArrayLike<number>;
  /** Main thread time of the frame. */
  cpu: ArrayLike<number>;
  gpu: ArrayLike<number>;
  draws: ArrayLike<number>;
  triangles: ArrayLike<number>;
  textureMB: number;
  geometryMB: number;
}

export interface Summary {
  frames: number;
  seconds: number;
  /** Frames divided by seconds. */
  fps: number;
  /** Mean of the slowest 1% of frame times, in ms, and the same as frames a second. */
  worstMs: number;
  worstFps: number;
  longestMs: number;
  /** Mean frame time without the slowest 5%: what the computer does when nothing special happens. */
  steadyMs: number;
  /** Means. `gpu` is null where the browser has no timer. */
  cpu: number;
  gpu: number | null;
  draws: number;
  mostDraws: number;
  triangles: number;
  mostTriangles: number;
  /** The highest of the legs. */
  textureMB: number;
  geometryMB: number;
}

const mean = (a: readonly number[]): number => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0);
const most = (a: readonly number[]): number => a.reduce((x, y) => Math.max(x, y), 0);

export function worst(ms: readonly number[]): number {
  const sorted = [...ms].sort((a, b) => b - a);
  return mean(sorted.slice(0, Math.max(1, Math.ceil(sorted.length / 100))));
}

/** A GPU timer that answers for fewer frames than this share of them says nothing about the run. */
const ANSWERS = 0.5;

export function summarize(parts: readonly Frames[]): Summary {
  const all = (key: 'ms' | 'cpu' | 'gpu' | 'draws' | 'triangles'): number[] => parts.flatMap((p) => Array.from(p[key]));
  const ms = all('ms');
  const gpu = all('gpu').filter((v) => Number.isFinite(v));
  const total = ms.reduce((a, b) => a + b, 0);
  const worstMs = worst(ms);
  const draws = all('draws');
  const triangles = all('triangles');
  return {
    frames: ms.length,
    seconds: total / 1000,
    fps: total > 0 ? (ms.length * 1000) / total : 0,
    worstMs,
    worstFps: worstMs > 0 ? 1000 / worstMs : 0,
    longestMs: most(ms),
    steadyMs: typical(ms),
    cpu: mean(all('cpu')),
    gpu: gpu.length >= ms.length * ANSWERS && most(gpu) > 0 ? mean(gpu) : null,
    draws: mean(draws),
    mostDraws: most(draws),
    triangles: mean(triangles),
    mostTriangles: most(triangles),
    textureMB: most(parts.map((p) => p.textureMB)),
    geometryMB: most(parts.map((p) => p.geometryMB)),
  };
}

/** Mean of the quicker half of the gaps, without the very quickest: right even where the clock only has whole milliseconds, or half the frames came late. */
export function typicalGap(gaps: readonly number[]): number | null {
  const sorted = [...gaps].sort((a, b) => a - b);
  const part = sorted.slice(Math.floor(sorted.length / 10), Math.ceil(sorted.length / 2));
  return part.length >= 5 ? mean(part) : null;
}
/**
 * The screen's beat: what was measured before the game started, unless the frames of the run came quicker. A page that is
 * still busy with loading makes the screen look slower than it is.
 */
export function beatOf(measured: number | null, run: readonly number[]): number {
  const quick = typicalGap(run) ?? 1000 / 60;
  return measured === null || quick < measured * 0.95 ? quick : measured;
}

export type Limit = 'cpu' | 'gpu' | 'screen' | 'unclear';
export interface Verdict {
  limit: Limit;
  /** One plain sentence, then what decided it. */
  says: string;
  why: string;
}
type Load = Pick<Summary, 'steadyMs' | 'cpu' | 'gpu' | 'worstMs'>;

const ms = (v: number): string => `${v.toFixed(1)} ms`;
/** Up to this many times the screen's beat counts as keeping up with it. */
const ON_BEAT = 1.05;
/** A quarter of the pixels has to save at least this share of the frame time before pixels are the limit. */
const GAIN = 0.1;

/**
 * Which part is the limit. The evidence is the frame time at full and at half resolution: a quarter of the pixels is less
 * work for the GPU and the same work for the CPU. So if the CPU's own time fell as well, something else on the computer
 * was in the way, and what the CPU saved is not put down to the pixels. `beat`: milliseconds between two pictures of the screen.
 */
export function judge(beat: number, full: Load, half: Load): Verdict {
  const hz = Math.round(1000 / beat);
  const keeps = (l: Load) => l.steadyMs <= beat * ON_BEAT;
  const work = `At full resolution a frame takes ${ms(full.cpu)} of CPU${full.gpu === null ? ' (GPU time is not available)' : ` and ${ms(full.gpu)} of GPU`}`;
  if (keeps(full) && keeps(half)) {
    const hitches = full.worstMs > beat * 1.5 ? ' The slowest 1% of frames are single hitches, not a steady limit.' : '';
    const saver = hz <= 40 ? ' A browser also holds pages at this rate in a power saving mode.' : '';
    return { limit: 'screen', says: `Neither CPU nor GPU is the limit: the screen's refresh rate is, ${hz} a second.`, why: `Frames keep up with the screen at both resolutions. ${work}, of the ${ms(beat)} there are.${hitches}${saver}` };
  }
  const times = `${ms(full.steadyMs)} at full resolution and ${ms(half.steadyMs)} at half`;
  const saved = full.steadyMs - half.steadyMs;
  const faster = keeps(half) || saved / full.steadyMs >= GAIN;
  const byCpu = faster && full.cpu - half.cpu > saved / 2;
  if (faster && !byCpu) {
    return { limit: 'gpu', says: 'The GPU is the limit.', why: `Fewer pixels make frames faster: ${times}. ${work}.` };
  }
  const pixels = byCpu ? `Frames take ${times}, but the CPU was quicker by about as much in the second part, and it has the same work in both` : `Fewer pixels hardly help: frames take ${times}`;
  if (full.gpu !== null && full.gpu > full.cpu && full.gpu >= full.steadyMs * 0.8) {
    return { limit: 'gpu', says: 'The GPU is the limit, but because of the shapes it draws, not the pixels.', why: `${pixels}, and the GPU is busy nearly all of that time. ${work}.` };
  }
  const idle = full.cpu < full.steadyMs * 0.6;
  if (byCpu && full.gpu === null) {
    return { limit: 'unclear', says: 'It is not clear whether the CPU or the GPU is the limit.', why: `${pixels}. Close other programs and repeat. ${work}.` };
  }
  if (idle && full.gpu === null) {
    return { limit: 'unclear', says: 'It is not clear whether the CPU or the GPU is the limit.', why: `${pixels}. The game\u2019s own code takes only ${ms(full.cpu)} of that, and this browser has no GPU timer to tell where the rest goes. Chrome may have one.` };
  }
  const rest = idle ? ' The game\u2019s own code takes only part of that time; the rest is probably the browser passing the drawing on, which a page cannot time.' : '';
  return { limit: 'cpu', says: 'The CPU is the limit.', why: `${pixels}. ${work}.${rest}` };
}

export interface Setup {
  /** Written out, local time. */
  date: string;
  quality: string;
  textureLimitMB: number;
  /** Pixels the 3D picture is drawn with, measured while drawing. */
  drawn: { full: string; half: string };
  window: string;
  screen: string;
  browser: string;
  graphics: string;
  /** Anything about the run that a reader should know, such as a place that did not finish loading. */
  notes: string[];
}
export interface Result {
  setup: Setup;
  /** Milliseconds between two pictures of the screen, and whether that was measured on an empty page. */
  beat: number;
  verdict: Verdict;
  full: Summary;
  half: Summary;
  places: { id: string; title: string; full: Summary; half: Summary }[];
  laps: Summary[];
}

const whole = (v: number): string => Math.round(v).toLocaleString('en-US');
const fps = (v: number): string => v.toFixed(1);
export const gpuText = (v: number | null): string => (v === null ? 'not available' : ms(v));

export type Table = { head: string[]; rows: string[][] };

export function mainTable(r: Result): Table {
  const row = (name: string, of: (s: Summary) => string): string[] => [name, of(r.full), of(r.half)];
  return {
    head: ['', 'Full resolution', 'Half resolution'],
    rows: [
      row('Average fps', (s) => fps(s.fps)),
      row('Worst 1%, fps', (s) => `${fps(s.worstFps)} (${ms(s.worstMs)})`),
      row('Longest frame', (s) => ms(s.longestMs)),
      row('CPU a frame', (s) => ms(s.cpu)),
      row('GPU a frame', (s) => gpuText(s.gpu)),
      row('Draw calls, average', (s) => `${whole(s.draws)} (most ${whole(s.mostDraws)})`),
      row('Triangles, average', (s) => `${(s.triangles / 1e6).toFixed(2)} M (most ${(s.mostTriangles / 1e6).toFixed(2)} M)`),
      row('Texture memory', (s) => `${whole(s.textureMB)} MB`),
      row('Geometry memory', (s) => `${whole(s.geometryMB)} MB`),
      ['Pixels drawn', r.setup.drawn.full, r.setup.drawn.half],
    ],
  };
}
const line = (name: string, s: Summary): string[] => [name, fps(s.fps), fps(s.worstFps), ms(s.cpu), s.gpu === null ? '-' : ms(s.gpu), whole(s.draws), `${(s.triangles / 1e6).toFixed(2)} M`, `${whole(s.textureMB)} MB`];
const HEAD = ['fps', 'Worst 1%', 'CPU', 'GPU', 'Draws', 'Triangles', 'Textures'];
export const placeTable = (r: Result): Table => ({ head: ['Place, full resolution', ...HEAD], rows: r.places.map((p) => line(p.title, p.full)) });
export const lapTable = (r: Result): Table => ({ head: ['Lap, full resolution', ...HEAD], rows: r.laps.map((s, i) => line(`Lap ${i + 1}`, s)) });

export function setupLines(r: Result): string[] {
  const s = r.setup;
  return [
    `Preset ${s.quality}, texture limit ${s.textureLimitMB} MB, resolution fixed`,
    `Window ${s.window}, screen ${s.screen}, ${Math.round(1000 / r.beat)} pictures a second`,
    `${s.browser}, ${s.graphics}`,
    'Memory is this page\u2019s own count of what it gave to the graphics card, screen buffers left out',
    ...(r.full.gpu === null ? [] : ['GPU time runs from the first to the last command of a frame, so waiting for a slow CPU is in it too']),
    ...s.notes,
  ];
}

const pad = ({ head, rows }: Table): string => {
  const all = [head, ...rows];
  const wide = head.map((_, i) => Math.max(...all.map((r) => r[i]!.length)));
  return all.map((r) => r.map((c, i) => (i ? c.padStart(wide[i]!) : c.padEnd(wide[i]!))).join('  ').trimEnd()).join('\n');
};
/** What the copy button gives. */
export function asText(r: Result): string {
  return [`SJSU Campus benchmark, ${r.setup.date}`, `${r.verdict.says} ${r.verdict.why}`, pad(mainTable(r)), pad(placeTable(r)), ...(r.laps.length > 1 ? [pad(lapTable(r))] : []), setupLines(r).join('\n')].join('\n\n');
}
