/**
 * What is painted on the streets, as plain shapes: lane lines, stop lines, arrows, crosswalks, bike lanes, gutters,
 * manhole covers. All of it follows public/data/nav/; nothing here knows a street by name. Pure: no three.js, no DOM.
 *
 * Sizes are California's (MUTCD-CA): 4 inch lines, 6 inch bike lines, 12 inch crosswalk lines, 2 foot crosswalk bars.
 */
import type { LaneTurn, ParkingSpot, PathFeature, RoadGraph, RoadLane, WalkGraph, XZ } from '../../shared/types';
import { at, lengthOf, part, place, seeded, type Spot } from './line';
import { STREET_KINDS, offsetFrom, offsetLine, type CurbLines, type StreetSurface } from './surface';

/** What a shape is made of. The number is also the drawing order: later covers earlier. */
export const INK = { wear: 0, gutter: 1, patch: 2, metal: 3, green: 4, white: 5, yellow: 6 } as const;
export type Ink = (typeof INK)[keyof typeof INK];

export interface PaintShape {
  ink: Ink;
  /** Convex outline, world meters. */
  ring: XZ[];
  /** For soft-edged strips: a point on the middle line, the unit vector across, half the width. */
  soft?: [x: number, z: number, nx: number, nz: number, half: number];
  /** Fades in from 0 at (x, z) to 1 after `length` meters along (dx, dz). */
  ramp?: [x: number, z: number, dx: number, dz: number, length: number];
}

export interface PaintInput {
  roads: RoadGraph;
  walk: WalkGraph;
  paths: PathFeature[];
  curbs: CurbLines;
  surface: StreetSurface;
  /** Middles of schools for children: crosswalks near them are yellow. */
  schools?: XZ[];
  /** Leave out the wear and the gutters (low quality). */
  plain?: boolean;
  /** Filled if given: the middle of every painted buffer beside a bike track, where the plastic posts stand. */
  buffers?: XZ[][];
}

const LINE = 0.1;
const BIKE_LINE = 0.15;
const GUTTER_WIDTH = 0.45;
/** Broken lane line: 7 foot dash, 17 foot gap. */
const DASH = 2.13;
const GAP = 5.18;
const SCHOOL_REACH = 170;
/** Half the length of a parking space at the curb. */
const STALL = 3.35;

/** Capital letters of STOP as strokes in a 1 x 1 box: x to the right, y up. */
const GLYPHS: Record<string, [number, number, number, number][]> = {
  S: [[0, 1, 1, 1], [0, 0.55, 0, 1], [0, 0.55, 1, 0.55], [1, 0, 1, 0.55], [0, 0, 1, 0]],
  T: [[0, 1, 1, 1], [0.5, 0, 0.5, 1]],
  O: [[0, 0, 0, 1], [1, 0, 1, 1], [0, 1, 1, 1], [0, 0, 1, 0]],
  P: [[0, 0, 0, 1], [0, 1, 1, 1], [1, 0.45, 1, 1], [0, 0.45, 1, 0.45]],
};

export function paintStreets(input: PaintInput): PaintShape[] {
  const { roads, walk, curbs } = input;
  const out: PaintShape[] = [];
  const lanes = new Map(roads.lanes.map((l) => [l.id, l]));
  const junctions = new Map(roads.junctions.map((j) => [j.id, j]));
  const paths = new Map(input.paths.map((p) => [p.id, p]));
  const turnsFrom = new Map<string, LaneTurn[]>();
  for (const t of roads.turns) (turnsFrom.get(t.from) ?? turnsFrom.set(t.from, []).get(t.from)!).push(t);
  const byWay = new Map<string, RoadLane[]>();
  for (const l of roads.lanes) (byWay.get(l.way) ?? byWay.set(l.way, []).get(l.way)!).push(l);

  // ---- pens ----
  const poly = (ink: Ink, ring: XZ[], soft?: PaintShape['soft'], ramp?: PaintShape['ramp']): void => {
    out.push({ ink, ring, ...(soft ? { soft } : {}), ...(ramp ? { ramp } : {}) });
  };
  /** A strip along a line, `offset` to its right. */
  const strip = (ink: Ink, line: XZ[], offset: number, width: number, soft = false, ramp?: PaintShape['ramp']): void => {
    const a = offsetLine(line, offset - width / 2);
    const b = offsetLine(line, offset + width / 2);
    for (let i = 1; i < Math.min(a.length, b.length); i++) {
      const ring: XZ[] = [a[i - 1]!, a[i]!, b[i]!, b[i - 1]!];
      if (!soft) {
        poly(ink, ring);
        continue;
      }
      const mx = (a[i - 1]![0] + b[i - 1]![0]) / 2;
      const mz = (a[i - 1]![1] + b[i - 1]![1]) / 2;
      const dx = a[i]![0] - a[i - 1]![0];
      const dz = a[i]![1] - a[i - 1]![1];
      const len = Math.hypot(dx, dz) || 1;
      poly(ink, ring, [mx, mz, -dz / len, dx / len, width / 2], ramp);
    }
  };
  /** The dark streak that oil and tires leave in the middle of a lane. It fades in and out over a few meters. */
  const streak = (line: XZ[], s0: number, s1: number, width: number): void => {
    const f = Math.min(5, (s1 - s0) / 2);
    const a = at(line, s0);
    const b = at(line, s1);
    strip(INK.wear, part(line, s0, s0 + f), 0, width, true, [a.x, a.z, a.dx, a.dz, f]);
    if (s1 - s0 > 2 * f + 0.5) strip(INK.wear, part(line, s0 + f, s1 - f), 0, width, true);
    strip(INK.wear, part(line, s1 - f, s1), 0, width, true, [b.x, b.z, -b.dx, -b.dz, f]);
  };
  const dashes = (ink: Ink, line: XZ[], offset: number, width: number, dash: number, gap: number, s0: number, s1: number): void => {
    for (let s = s0 + gap / 2; s + dash <= s1; s += dash + gap) strip(ink, part(line, s, s + dash), offset, width);
  };
  const box = (ink: Ink, s: Spot, r0: number, f0: number, r1: number, f1: number): void => poly(ink, [place(s, r0, f0), place(s, r0, f1), place(s, r1, f1), place(s, r1, f0)]);
  /** A straight stroke between two points in a spot's own frame. */
  const stroke = (ink: Ink, s: Spot, r0: number, f0: number, r1: number, f1: number, w: number): void => {
    const len = Math.hypot(r1 - r0, f1 - f0) || 1;
    const nr = (-(f1 - f0) / len) * (w / 2);
    const nf = ((r1 - r0) / len) * (w / 2);
    poly(ink, [place(s, r0 + nr, f0 + nf), place(s, r1 + nr, f1 + nf), place(s, r1 - nr, f1 - nf), place(s, r0 - nr, f0 - nf)]);
  };

  const arrow = (s: Spot, kinds: Set<LaneTurn['kind']>): void => {
    const ink = INK.white;
    const up = kinds.has('straight');
    if (up) {
      box(ink, s, -0.075, 0, 0.075, 2.05);
      poly(ink, [place(s, -0.3, 1.95), place(s, 0, 3.1), place(s, 0.3, 1.95)]);
    }
    for (const [kind, side] of [['left', -1], ['right', 1]] as const) {
      if (!kinds.has(kind)) continue;
      const f = up ? 0.1 : 0.95;
      if (!up) box(ink, s, -0.075, 0, 0.075, f + 0.02);
      // a quarter turn, longer along the road than across so that a driver sees it round
      const n = 5;
      const p = (i: number, w: number): XZ => {
        const a = (i / n) * (Math.PI / 2);
        return place(s, side * (0.42 - (0.42 + w) * Math.cos(a)), f + (0.95 + w * 2) * Math.sin(a));
      };
      for (let i = 0; i < n; i++) poly(ink, [p(i, -0.075), p(i + 1, -0.075), p(i + 1, 0.075), p(i, 0.075)]);
      poly(ink, [place(s, 0.4 * side, f + 0.42), place(s, 0.4 * side, f + 1.48), place(s, 1.05 * side, f + 0.95)]);
    }
  };
  const bicycle = (s: Spot, ink: Ink = INK.white): void => {
    for (const f of [0.35, 1.35]) {
      const n = 10;
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2;
        const b = ((i + 1) / n) * Math.PI * 2;
        poly(ink, [
          place(s, Math.cos(a) * 0.26, f + Math.sin(a) * 0.36),
          place(s, Math.cos(b) * 0.26, f + Math.sin(b) * 0.36),
          place(s, Math.cos(b) * 0.34, f + Math.sin(b) * 0.45),
          place(s, Math.cos(a) * 0.34, f + Math.sin(a) * 0.45),
        ]);
      }
    }
    stroke(ink, s, 0, 0.35, 0.3, 0.75, 0.07);
    stroke(ink, s, 0.3, 0.75, 0.3, 1.2, 0.07);
    stroke(ink, s, 0.3, 1.2, 0, 1.35, 0.07);
    stroke(ink, s, 0, 0.35, 0, 0.85, 0.07);
    stroke(ink, s, 0, 0.85, 0.3, 1.2, 0.07);
    box(ink, s, 0.38, 0.55, 0.46, 0.85);
    // the arrow ahead of it
    box(ink, s, -0.06, 2.3, 0.06, 3.3);
    poly(ink, [place(s, -0.28, 3.2), place(s, 0, 4.0), place(s, 0.28, 3.2)]);
  };
  const word = (s: Spot, text: string, tall: number, wide: number, gap: number): void => {
    const total = text.length * wide + (text.length - 1) * gap;
    let r = -total / 2;
    for (const ch of text) {
      for (const [x0, y0, x1, y1] of GLYPHS[ch] ?? []) {
        const w = x0 === x1 ? 0.12 : 0.26; // stretched for a driver's low view: thick across, thin along
        const grow = x0 === x1 ? 0 : 0.06;
        stroke(INK.white, s, r + x0 * wide - grow, y0 * tall, r + x1 * wide + grow, y1 * tall, w);
      }
      r += wide + gap;
    }
  };

  // ---- which crossings are painted, and how ----
  const walks: { line: XZ[] }[] = [];
  for (const e of walk.edges) {
    if (e.kind !== 'crossing' || lengthOf(e.points) < 3) continue;
    const tags = paths.get(e.id.split('.')[0]!)?.tags ?? {};
    const j = e.junction ? junctions.get(e.junction) : undefined;
    // people may walk diagonally at 7th and San Salvador, but nothing is painted there
    if (j && lengthOf(e.points) > 16 && distanceTo(e.points, j.x, j.z) < 3) continue;
    const style = crosswalkStyle(e.guessed?.includes('kind') ?? false, tags, j?.control);
    if (style !== 'none') walks.push({ line: e.points });
  }

  // ---- lanes ----
  const isStreet = (l: RoadLane): boolean => curbs[l.way] !== undefined && STREET_KINDS.has(l.kind);
  const marked = (way: string): boolean => {
    const p = paths.get(way);
    if (!p || p.tags['lane_markings'] === 'no') return false;
    if (p.tags['lane_markings'] === 'yes' || (p.kind !== 'residential' && p.kind !== 'living_street' && p.kind !== 'unclassified')) return true;
    const all = byWay.get(way) ?? [];
    return all.some((l) => l.use === 'bike' || (l.left && l.right)) || Object.keys(p.tags).some((k) => k.startsWith('turn:lanes'));
  };
  /** Meters between the outer edge of a lane and the curb on one side. */
  const room = (l: RoadLane, side: 1 | -1): number => {
    const p = paths.get(l.way);
    const c = curbs[l.way];
    if (!p || !c) return 0;
    const m = l.points[l.points.length >> 1]!;
    const o = offsetFrom(p.points, m[0], m[1]);
    const [a, b] = [l.points[0]!, l.points[l.points.length - 1]!];
    const forward = (offsetAlong(p.points, b) - offsetAlong(p.points, a)) >= 0;
    const right = forward ? side > 0 : side < 0;
    return (right ? c[1] - o : c[0] + o) - l.width / 2;
  };

  /** The lines beside a lane, along `line`: the lane itself, or its way across a driveway. `solid`: meters of solid line at the end. */
  const lines = (l: RoadLane, line: XZ[], solid: number): void => {
    const len = lengthOf(line);
    const half = l.width / 2;
    const right = l.right ? lanes.get(l.right) : undefined;
    const left = l.left ? lanes.get(l.left) : undefined;
    if (right?.use === 'car') {
      dashes(INK.white, line, half, LINE, DASH, GAP, 0, len - solid);
      if (solid) strip(INK.white, part(line, len - solid, len), half, LINE);
    }
    if (!left) {
      const against = (byWay.get(l.way) ?? []).filter((o) => o.use === 'car' && !o.left && opposite(o, l));
      const gap = against.length ? Math.min(...against.map((o) => Math.abs(sideDistance(l, o)) - half - o.width / 2)) : NaN;
      if (against.length && gap < 0.6) {
        // one double line for both directions: drawn by the lane that heads east
        const m = at(line, len / 2);
        if (m.dx + m.dz * 0.1 > 0) for (const d of [-0.09, 0.09]) strip(INK.yellow, line, -half - gap / 2 + d, LINE);
      } else if (against.length && gap < 6) for (const d of [-0.09, 0.09]) strip(INK.yellow, line, -half - 0.1 + d, LINE);
      else if (!against.length && room(l, -1) > 1.7) strip(INK.white, line, -half, LINE); // one-way: white against the parked cars, as on 4th and 10th
    }
    // a bike track behind the parked cars or a buffer draws its own line here
    if (!right && room(l, 1) > 1.7 && !besideTrack(l, line)) strip(INK.white, line, half, LINE);
  };
  /** Is there a bike track within reach on the right, so that its buffer line does the work of the edge line? */
  const tracks = roads.lanes.filter((l) => l.use === 'bike' && !isStreet(l));
  function besideTrack(l: RoadLane, line: XZ[]): boolean {
    const m = place(at(line, lengthOf(line) / 2), l.width / 2, 0);
    return tracks.some((t) => {
      const d = distanceTo(t.points, m[0], m[1]);
      return d < t.width / 2 + 1.3;
    });
  }

  for (const l of roads.lanes) {
    if (!isStreet(l)) continue;
    const len = lengthOf(l.points);
    if (len < 3) continue;
    const j = l.to ? junctions.get(l.to) : undefined;
    const stops = j?.control === 'signal' || (j?.control === 'stop' && (j.stops ?? []).includes(l.id));
    const right = l.right ? lanes.get(l.right) : undefined;
    const left = l.left ? lanes.get(l.left) : undefined;
    const half = l.width / 2;
    if (l.use === 'bike') {
      bikeLane(l, len, stops, room(l, 1));
      continue;
    }
    if (!input.plain) {
      streak(l.points, 0, len, 1.5);
      if (stops && len > 14) streak(l.points, len - 13, len, 1.3); // cars wait here
    }
    if (marked(l.way)) lines(l, l.points, stops && len > 45 ? 28 : 0);
    if (stops) {
      box(INK.white, at(l.points, len), -half + 0.05, -0.4, half - 0.05, 0);
      if (j!.control === 'stop' && len > 9) word(at(l.points, len - 4.6), 'STOP', 2.4, 0.34, 0.17);
    }
    const kinds = new Set((turnsFrom.get(l.id) ?? []).map((t) => t.kind));
    const tagged = Object.keys(paths.get(l.way)?.tags ?? {}).some((k) => k.startsWith('turn:lanes'));
    if (stops && (left?.use === 'car' || right?.use === 'car') && kinds.size && (tagged || !kinds.has('straight'))) {
      for (const back of [6.5, 27]) if (len > back + 6) arrow(at(l.points, len - back), kinds);
    }
  }

  // where only a driveway meets the street, the lines run on
  const names = new Map<string, Set<string>>();
  for (const l of roads.lanes) {
    if (l.use !== 'car' || !isStreet(l)) continue;
    for (const j of [l.from, l.to]) if (j) (names.get(j) ?? names.set(j, new Set()).get(j)!).add(l.name ?? l.way);
  }
  for (const t of roads.turns) {
    const l = lanes.get(t.from);
    const next = lanes.get(t.to);
    if (t.kind !== 'straight' || !l || !next || !isStreet(l) || !isStreet(next) || l.use !== next.use || t.points.length < 2) continue;
    const j = junctions.get(t.junction);
    if (names.get(t.junction)?.size !== 1 || j?.control === 'signal' || (j?.stops ?? []).includes(l.id)) continue;
    if (l.use === 'bike') for (const e of [-1, 1]) strip(INK.white, t.points, (e * l.width) / 2, BIKE_LINE);
    else {
      // where the number of lanes changes, only the lines that go on are drawn on
      if (marked(l.way) && marked(next.way) && !l.left === !next.left && !l.right === !next.right) lines(l, t.points, 0);
      if (!input.plain) strip(INK.wear, t.points, 0, 1.5, true);
    }
  }

  function bikeLane(l: RoadLane, len: number, stops: boolean, toCurb: number): void {
    const half = l.width / 2;
    const conflict = stops ? Math.min(22, len / 3) : 0;
    green(l, len, conflict);
    strip(INK.white, part(l.points, 0, len - conflict), -half, BIKE_LINE);
    if (conflict) dashes(INK.white, l.points, -half, BIKE_LINE, 1.2, 1.2, len - conflict, len);
    if (toCurb > 1.2) strip(INK.white, l.points, half, BIKE_LINE);
    if (stops) box(INK.white, at(l.points, len), -half + 0.05, -0.3, half - 0.05, 0);
    symbols(l, len);
  }
  function green(l: RoadLane, len: number, conflict: number): void {
    const w = l.width - 0.3;
    if (len > 24) strip(INK.green, part(l.points, 0.5, 7), 0, w);
    if (conflict > 4) strip(INK.green, part(l.points, len - conflict, len - 0.5), 0, w);
  }
  function symbols(l: RoadLane, len: number): void {
    if (len < 14) return;
    for (let s = 8; s < len - 26; s += 62) bicycle(at(l.points, s));
    if (len < 34) bicycle(at(l.points, len / 2 - 2));
  }

  // ---- bike tracks that run inside the curbs, behind the parked cars ----
  const inRoad = insideOf(input.surface);
  const streetWays = input.paths.filter((p) => curbs[p.id]);
  /** On a crosswalk, or on the asphalt of a street that runs across. */
  const crossed = (p: Spot, streets: PathFeature[], zebras: { line: XZ[] }[]): boolean => {
    if (zebras.some((w) => distanceTo(w.line, p.x, p.z) < 2.1)) return true;
    return streets.some((w) => {
      const n = nearestOn(w.points, p.x, p.z);
      const c = curbs[w.id]!;
      if (Math.hypot(n[0] - p.x, n[1] - p.z) > Math.max(c[0], c[1])) return false;
      const a = w.points[0]!;
      const b = w.points[w.points.length - 1]!;
      return Math.abs((b[0] - a[0]) * p.dx + (b[1] - a[1]) * p.dz) < 0.6 * Math.hypot(b[0] - a[0], b[1] - a[1]);
    });
  };
  for (const l of roads.lanes) {
    if (l.use !== 'bike' || isStreet(l)) continue;
    const len = lengthOf(l.points);
    if (len < 4) continue;
    const mid = at(l.points, len / 2);
    if (!inRoad(mid.x, mid.z)) continue;
    // which side is the traffic on?
    let near: PathFeature | null = null;
    let d = 25;
    for (const p of streetWays) {
      const o = Math.abs(offsetFrom(p.points, mid.x, mid.z));
      const e = distanceTo(p.points, mid.x, mid.z);
      if (e < d && e - o < 0.5) {
        d = e;
        near = p;
      }
    }
    if (!near || d < 2) continue;
    const c = nearestOn(near.points, mid.x, mid.z);
    const side = (c[0] - mid.x) * -mid.dz + (c[1] - mid.z) * mid.dx > 0 ? 1 : -1;
    const j = l.to ? junctions.get(l.to) : undefined;
    const signal = j?.control === 'signal' || (j?.control === 'stop' && (j.stops ?? []).includes(l.id));
    const half = l.width / 2;
    // nothing is painted where the track crosses a street or a crosswalk: cut it into the runs between
    const reach = len / 2 + 25;
    const waysNear = streetWays.filter((w) => distanceTo(w.points, mid.x, mid.z) < reach);
    const walksNear = walks.filter((w) => distanceTo(w.line, mid.x, mid.z) < reach);
    let from = -1;
    const runs: [number, number][] = [];
    for (let s = 0; s <= len; s += 0.5) {
      const p = at(l.points, s);
      const free = !crossed(p, waysNear, walksNear) && s < len - 0.4;
      if (free && from < 0) from = s;
      if (!free && from >= 0) {
        if (s - from > 5) runs.push([from, s]);
        from = -1;
      }
    }
    for (const [s0, s1] of runs) {
      const run = part(l.points, s0, s1);
      const n = s1 - s0;
      const stops = signal && len - s1 < 9;
      const piece = { ...l, points: run };
      green(piece, n, stops ? Math.min(14, n / 3) : 0);
      strip(INK.white, run, side * half, LINE);
      if (n > 12) {
        strip(INK.white, part(run, 2, n - 2), side * (half + 0.75), LINE);
        input.buffers?.push(Array.from({ length: Math.ceil(n / 4) + 1 }, (_, i) => place(at(run, Math.min(n, i * 4)), side * (half + 0.38), 0)));
        for (let s = 3; s < n - 3.6; s += 4) stroke(INK.white, at(run, s), side * half, 0, side * (half + 0.75), 0.75, LINE);
      }
      if (stops) box(INK.white, at(run, n), -half + 0.05, -0.3, half - 0.05, 0);
      symbols(piece, n);
    }
  }
  // green dashes that carry a bike lane across a signalled junction
  for (const t of roads.turns) {
    const a = lanes.get(t.from);
    if (a?.use !== 'bike' || t.kind !== 'straight' || junctions.get(t.junction)?.control !== 'signal') continue;
    const len = lengthOf(t.points);
    if (len < 8) continue;
    for (let d = 1.5; d < len - 2; d += 1.5) {
      const m = at(t.points, d + 0.3);
      if (walks.some((w) => distanceTo(w.line, m.x, m.z) < 2.1)) continue; // the crosswalk comes first
      const bit = part(t.points, d, d + 0.6);
      strip(INK.green, bit, 0, a.width - 0.3);
      for (const e of [-1, 1]) strip(INK.white, bit, (e * a.width) / 2, LINE);
    }
  }

  // ---- crosswalks ----
  for (const { line } of walks) {
    const len = lengthOf(line);
    const m = at(line, len / 2);
    const ink = (input.schools ?? []).some(([x, z]) => Math.hypot(x - m.x, z - m.z) < SCHOOL_REACH) ? INK.yellow : INK.white;
    const half = 1.55;
    const n = Math.max(1, Math.floor((len - 0.8) / 1.2));
    const s0 = (len - (n * 1.2 - 0.6)) / 2;
    for (let i = 0; i < n; i++) box(ink, at(line, s0 + i * 1.2), -half, 0, half, 0.6);
  }

  // ---- the small T between two parking spaces at the curb, on streets that have lines at all ----
  const ticks = new Set<string>();
  for (const p of roads.parking) {
    const way = p.id.split('.')[0]!;
    const street = paths.get(way);
    if (p.kind !== 'curb' || !street || !marked(way)) continue;
    const f = stall(p);
    const c = nearestOn(street.points, p.x, p.z);
    const side = (c[0] - p.x) * -f.dz + (c[1] - p.z) * f.dx > 0 ? 1 : -1; // where the traffic is
    for (const e of [-1, 1]) {
      const m = place(f, side * 1.1, e * STALL);
      const key = `${Math.round(m[0])},${Math.round(m[1])}`;
      if (ticks.has(key) || ticks.has(`${Math.round(m[0]) + 1},${Math.round(m[1])}`) || ticks.has(`${Math.round(m[0]) - 1},${Math.round(m[1])}`)) continue;
      ticks.add(key);
      stroke(INK.white, f, side * 1.1, e * STALL, side * 0.45, e * STALL, LINE);
      stroke(INK.white, f, side * 1.1, e * STALL - 0.35, side * 1.1, e * STALL + 0.35, LINE);
    }
  }

  // ---- marked stalls in parking lots ----
  const seen = new Set<string>();
  for (const s of roads.parking) {
    if (s.kind !== 'lot') continue;
    const f = stall(s);
    for (const side of [-1, 1]) {
      const m = place(f, side * 1.3, 0);
      const key = `${Math.round(m[0] * 2)},${Math.round(m[1] * 2)}`;
      if (seen.has(key)) continue;
      seen.add(key);
      box(INK.white, f, side * 1.3 - LINE / 2, -2.5, side * 1.3 + LINE / 2, 2.5);
    }
  }

  // ---- iron in the road: manhole covers in the lanes ----
  const covers: XZ[] = [];
  for (const l of roads.lanes) {
    if (!isStreet(l) || l.use !== 'car') continue;
    const len = lengthOf(l.points);
    for (let s = 6 + seeded(l.id) * 40, k = 0; s < len - 3; s += 38 + seeded(l.id + k++) * 40) {
      const p = at(l.points, s);
      const c = place(p, (seeded(l.id + 'o' + k) - 0.5) * 1.6, 0);
      if (covers.some((q) => Math.hypot(q[0] - c[0], q[1] - c[1]) < 22)) continue;
      covers.push(c);
      const ring: XZ[] = [];
      for (let i = 0; i < 12; i++) ring.push([c[0] + Math.cos((i / 6) * Math.PI) * 0.34, c[1] + Math.sin((i / 6) * Math.PI) * 0.34]);
      poly(INK.metal, ring);
    }
  }

  // ---- the concrete gutter along every curb ----
  if (!input.plain) {
    for (const r of input.surface.roads) {
      for (const ring of [r.outer, ...(r.holes ?? [])]) {
        // the ring's own winding says which side the asphalt is on
        const inward = signedArea(ring) > 0 === (ring === r.outer) ? 1 : -1;
        const closed: XZ[] = [...ring, ring[0]!];
        const inner = offsetRing(ring, inward * GUTTER_WIDTH);
        for (let i = 0; i < ring.length; i++) {
          const k = (i + 1) % ring.length;
          poly(INK.gutter, [closed[i]!, closed[i + 1]!, inner[k]!, inner[i]!]);
        }
      }
    }
  }
  return out;
}

/**
 * How a crossing is painted. The city repainted its marked crosswalks with bars: all of those looked at in the 2026
 * photos have them, also where the map still says two lines.
 */
export function crosswalkStyle(guessed: boolean, tags: Record<string, string>, control: string | undefined): 'none' | 'bars' {
  const m = tags['crossing:markings'];
  if (m === 'no' || tags['crossing'] === 'unmarked') return 'none';
  if (m || control === 'signal') return 'bars';
  return !guessed && (tags['crossing'] === 'marked' || tags['crossing'] === 'uncontrolled') ? 'bars' : 'none';
}

/** The middle of a parking space and the way the car faces. */
export function stall(s: ParkingSpot): Spot {
  const a = (s.bearingDeg * Math.PI) / 180;
  return { x: s.x, z: s.z, dx: Math.sin(a), dz: -Math.cos(a) };
}

const signedArea = (r: XZ[]): number => r.reduce((n, p, i) => n + p[0] * -r[(i + 1) % r.length]![1] + r[(i + 1) % r.length]![0] * p[1], 0) / 2;

/** A closed ring moved `d` meters to its left as seen from above. */
function offsetRing(ring: XZ[], d: number): XZ[] {
  const n = ring.length;
  return ring.map((p, i) => {
    const a = ring[(i + n - 1) % n]!;
    const b = ring[(i + 1) % n]!;
    const u = [p[0] - a[0], p[1] - a[1]] as const;
    const v = [b[0] - p[0], b[1] - p[1]] as const;
    const lu = Math.hypot(...u) || 1;
    const lv = Math.hypot(...v) || 1;
    const nx = u[1] / lu + v[1] / lv;
    const nz = -u[0] / lu - v[0] / lv;
    const k = Math.min(1.5, 2 / Math.max(0.5, nx * nx + nz * nz));
    return [p[0] + nx * k * d, p[1] + nz * k * d];
  });
}

export function nearestOn(line: XZ[], x: number, z: number): XZ {
  let best = Infinity;
  let out: XZ = line[0]!;
  for (let i = 1; i < line.length; i++) {
    const [ax, az] = line[i - 1]!;
    const dx = line[i]![0] - ax;
    const dz = line[i]![1] - az;
    const len2 = dx * dx + dz * dz;
    const t = len2 > 0 ? Math.min(1, Math.max(0, ((x - ax) * dx + (z - az) * dz) / len2)) : 0;
    const d = Math.hypot(x - ax - dx * t, z - az - dz * t);
    if (d < best) {
      best = d;
      out = [ax + dx * t, az + dz * t];
    }
  }
  return out;
}
export const distanceTo = (line: XZ[], x: number, z: number): number => {
  const p = nearestOn(line, x, z);
  return Math.hypot(p[0] - x, p[1] - z);
};

/** Meters along a line to the place nearest a point. */
function offsetAlong(line: XZ[], p: XZ): number {
  let best = Infinity;
  let out = 0;
  let s = 0;
  for (let i = 1; i < line.length; i++) {
    const [ax, az] = line[i - 1]!;
    const dx = line[i]![0] - ax;
    const dz = line[i]![1] - az;
    const len = Math.hypot(dx, dz);
    if (len > 0) {
      const t = Math.min(1, Math.max(0, ((p[0] - ax) * dx + (p[1] - az) * dz) / (len * len)));
      const d = Math.hypot(p[0] - ax - dx * t, p[1] - az - dz * t);
      if (d < best) {
        best = d;
        out = s + t * len;
      }
    }
    s += len;
  }
  return out;
}

function opposite(a: RoadLane, b: RoadLane): boolean {
  const u = at(a.points, lengthOf(a.points) / 2);
  const v = at(b.points, lengthOf(b.points) / 2);
  return u.dx * v.dx + u.dz * v.dz < -0.5 && distanceTo(a.points, v.x, v.z) < 12;
}
const sideDistance = (l: RoadLane, o: RoadLane): number => {
  const m = at(o.points, lengthOf(o.points) / 2);
  return offsetFrom(l.points, m.x, m.z);
};

export function insideOf(s: StreetSurface): (x: number, z: number) => boolean {
  // edges by 2 m bands of z: a question looks at a handful of them instead of all 4,900
  const BAND = 2;
  const bands = new Map<number, number[]>();
  for (const r of s.roads) {
    for (const ring of [r.outer, ...(r.holes ?? [])]) {
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
        const [ax, az] = ring[i]!;
        const [bx, bz] = ring[j]!;
        if (az === bz) continue;
        for (let k = Math.floor(Math.min(az, bz) / BAND); k <= Math.floor(Math.max(az, bz) / BAND); k++) (bands.get(k) ?? bands.set(k, []).get(k)!).push(ax, az, bx, bz);
      }
    }
  }
  // the outlines do not overlap and holes lie inside them, so odd means on the street
  return (x, z) => {
    const e = bands.get(Math.floor(z / BAND));
    let odd = false;
    if (e) for (let i = 0; i < e.length; i += 4) if (e[i + 1]! > z !== e[i + 3]! > z && x < ((e[i + 2]! - e[i]!) * (z - e[i + 1]!)) / (e[i + 3]! - e[i + 1]!) + e[i]!) odd = !odd;
    return odd;
  };
}
