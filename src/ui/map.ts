/**
 * The campus map, drawn from the same files as the world (footprints, paths, lawns). It is redrawn from the outlines at
 * every zoom step, so it is always sharp. Colors are plain constants because every text color is checked against every
 * ground it can stand on (map.test.ts).
 */
import type { AreaFeature, Polygon, XZ } from '../../shared/types';
import { type Fit, GRID_DEG, type MapSource, type Spot, breakName, commonName, directory, inRing, onSheet, roomFor, streetName, turn, unturn } from './geo';
import type { MapOverlay } from './hud';

export const DAY = { ground: '#dde6de', campus: '#edf2ea', lawn: '#bfd9a9', pave: '#fbf9f2', street: '#ffffff', path: '#ffffff', back: '#cad6cd', lot: '#2a6b5b', mark: '#123c33', water: '#8cc3dc', step: '#8fa79d', ink: '#16382f', soft: '#38594f', onLot: '#ffffff', you: '#ffa45c', onYou: '#0b241e', ring: '#ffffff', tree: '#8fb57a' };
export const NIGHT: typeof DAY = { ground: '#0a1f1a', campus: '#102b24', lawn: '#1a4433', pave: '#2a4a40', street: '#1f4037', path: '#2a4a40', back: '#19362e', lot: '#3f7a69', mark: '#94c7b5', water: '#1e5a78', step: '#4d7265', ink: '#dbe8e0', soft: '#a9c4b8', onLot: '#ffffff', you: '#f79a52', onYou: '#081c17', ring: '#0a1f1a', tree: '#24563f' };
/** Text on a landmark: white by day, dark on the lit footprints at night. */
export const ON_MARK = { day: '#ffffff', night: '#071713' };

const FONT = '"Barlow Semi Condensed", Barlow, sans-serif';
const font = (px: number) => `600 ${px}px ${FONT}`;
const LINE = 1.08;
/** Pixels around the whole campus, left and right together: room for the names of the streets along its edges. */
const MARGIN = 60;

interface Name {
  fits: Fit[];
  tone: 'onLot' | 'onMark' | 'soft' | 'ink';
  max: number;
  id?: string;
}
interface Street {
  text: string;
  u: number;
  v: number;
  angle: number;
}

const ringPath = (path: Path2D, ring: XZ[], close = true) => {
  ring.forEach(([x, z], i) => { const [u, v] = turn(x, z); if (i) path.lineTo(u, v); else path.moveTo(u, v); });
  if (close) path.closePath();
};
const shape = (list: Polygon[]): Path2D => {
  const path = new Path2D();
  for (const p of list) for (const r of [p.outer, ...(p.holes ?? [])]) ringPath(path, r);
  return path;
};

export class CampusMap {
  /** Called when a building on the sheet is clicked or tapped; null for open ground. */
  onPick: ((spot: Spot | null) => void) | null = null;
  spots: Spot[] = [];
  you: { x: number; z: number; yaw: number } | null = null;
  picked: Spot | null = null;
  /** Markers and a route from the game. */
  overlay: MapOverlay = {};
  names = true;
  night = false;
  /** Signs that lie on the canvas; no name is put under them. */
  covers: Element[] = [];
  /** Sheet position at the middle of the canvas, and CSS pixels per meter. */
  view = { u: 0, v: 0, s: 1 };
  private readonly g: CanvasRenderingContext2D;
  private layers: { path: Path2D; fill?: keyof typeof DAY; stroke?: keyof typeof DAY; width?: number; min?: number; from?: number; dash?: number[] }[] = [];
  private labels: Name[] = [];
  private streets: Street[] = [];
  private bounds = { u0: -300, v0: -300, u1: 300, v1: 300 };
  private src: MapSource | null = null;
  private queued = 0;

  constructor(readonly canvas: HTMLCanvasElement) {
    this.g = canvas.getContext('2d')!;
    this.listen();
  }

  /** What is drawn now, or null before the first load. */
  get source(): MapSource | null {
    return this.src;
  }

  async load(src: MapSource): Promise<void> {
    // Text is measured to fit the footprints, so the real letters have to be there first.
    const all = src.buildings.map((b) => b.name ?? '').join('');
    await Promise.allSettled([document.fonts.load(font(16), 'Aé'), document.fonts.load(font(16), all)]);
    this.build(src);
    this.src = src;
    this.draw();
  }

  // ---------- once ----------

  private build(src: MapSource): void {
    const { buildings, areas, paths } = src;
    const flat = (a: AreaFeature) => !a.line && a.polygon.outer.length > 2;
    const of = (...kinds: string[]) => shape(areas.filter((a) => flat(a) && kinds.includes(a.kind)).map((a) => a.polygon));
    const campus = areas.filter((a) => a.kind === 'campus');
    const lines = (test: (kind: string, width: number) => boolean) => {
      const byWidth = new Map<number, Path2D>();
      for (const w of paths) {
        const width = Math.max(2, Math.round(w.width));
        if (!test(w.kind, width)) continue;
        if (!byWidth.has(width)) byWidth.set(width, new Path2D());
        ringPath(byWidth.get(width)!, w.points, false);
      }
      return [...byWidth].sort((a, b) => a[0] - b[0]);
    };
    const road = /^(primary|secondary|tertiary|residential|unclassified|motorway|trunk)/;
    const foot = /^(footway|pedestrian|cycleway|path)$/;
    this.layers = [
      { path: shape(campus.map((a) => a.polygon)), fill: 'campus' },
      { path: of('grass', 'garden', 'park', 'pitch', 'playground'), fill: 'lawn' },
      { path: of('parking', 'schoolyard'), fill: 'back' },
      ...lines((k) => k === 'service').map(([w, path]) => ({ path, stroke: 'street' as const, width: Math.min(w, 5), from: 0.9 })),
      ...lines((k) => road.test(k)).map(([w, path]) => ({ path, stroke: 'street' as const, width: Math.max(w, 9), min: 2 })),
      { path: of('pedestrian', 'outdoor_seating'), fill: 'pave' },
      ...lines((k) => foot.test(k)).map(([w, path]) => ({ path, stroke: 'path' as const, width: Math.min(w, 6), min: 0.8, from: 0.5 })),
      ...lines((k) => k === 'steps').map(([w, path]) => ({ path, stroke: 'step' as const, width: Math.max(w, 3), from: 1.2, dash: [0.5, 0.5] })),
      { path: of('fountain', 'pool'), fill: 'water' },
      { path: shape(buildings.filter((b) => !b.campus).flatMap((b) => b.footprint)), fill: 'back' },
      { path: shape(buildings.filter((b) => b.campus && b.tier !== 'landmark').flatMap((b) => b.footprint)), fill: 'lot' },
      { path: shape(buildings.filter((b) => b.campus && b.tier === 'landmark').flatMap((b) => b.footprint)), fill: 'mark' },
    ];

    this.g.font = font(100);
    const width = (text: string) => this.g.measureText(text).width / 100;
    this.spots = directory(src);
    const numbers = new Map(this.spots.map((s) => [s.id, String(s.n)]));
    const fitName = (rings: XZ[][], name: string, most: number, steps?: number): Fit[] => {
      const sheet = rings.map((r) => r.map(([x, z]) => turn(x, z)));
      const fits: Fit[] = [];
      for (let n = 1; n <= most; n++) {
        const lines = breakName(name, n, width);
        if (lines) fits.push(roomFor(sheet, lines, Math.max(...lines.map(width)) + 0.5, n * LINE + 0.35, steps));
      }
      return fits.sort((a, b) => b.em - a.em).slice(0, 1);
    };
    const largest = (list: Polygon[]) => list.reduce((a, b) => (spread(b.outer) > spread(a.outer) ? b : a));
    this.labels = [];
    for (const b of buildings) {
      if (!b.name) continue;
      const p = largest(b.footprint);
      const rings = [p.outer, ...(p.holes ?? [])];
      const fits = fitName(rings, commonName(b), b.campus ? 4 : 3, b.campus ? 13 : 7);
      const number = numbers.get(b.id);
      if (number) fits.push(...fitName(rings, number, 1));
      this.labels.push({ fits, tone: !b.campus ? 'soft' : b.tier === 'landmark' ? 'onMark' : 'onLot', max: b.campus ? 15 : 12, id: b.id });
    }
    // Biggest lawn or plaza first when two pieces share a name. A wide walk gets its name along it, like a street.
    const walks = new Set(paths.map((w) => w.name));
    const grounds = areas.filter((a) => flat(a) && a.name && /^(grass|garden|pedestrian|outdoor_seating|pool|pitch|park)$/.test(a.kind)).sort((a, b) => spread(b.polygon.outer) - spread(a.polygon.outer));
    const once = new Set<string>();
    for (const a of grounds) {
      if (once.has(a.name!) || walks.has(a.name)) continue;
      once.add(a.name!);
      this.labels.push({ fits: fitName([a.polygon.outer, ...(a.polygon.holes ?? [])], a.name!, 3, 9), tone: 'ink', max: 13 });
    }
    this.streets = streetLabels(src);

    const pts = (campus.length ? campus.flatMap((a) => a.polygon.outer) : buildings.map((b): XZ => [b.anchor[0], b.anchor[2]])).map(([x, z]) => turn(x, z));
    if (pts.length) this.bounds = { u0: Math.min(...pts.map((p) => p[0])), v0: Math.min(...pts.map((p) => p[1])), u1: Math.max(...pts.map((p) => p[0])), v1: Math.max(...pts.map((p) => p[1])) };
  }

  // ---------- moving ----------

  private get size(): [number, number] {
    return [this.canvas.clientWidth || 1, this.canvas.clientHeight || 1];
  }

  private get fitScale(): number {
    const [w, h] = this.size;
    const { u0, u1, v0, v1 } = this.bounds;
    return Math.min((w - MARGIN) / (u1 - u0), (h - MARGIN) / (v1 - v0));
  }

  /** The whole campus. */
  whole(): void {
    const { u0, u1, v0, v1 } = this.bounds;
    this.view = { u: (u0 + u1) / 2, v: (v0 + v1) / 2, s: this.fitScale };
    this.draw();
  }

  /** First look: everything if the names are readable that way, otherwise a readable part around the player. */
  open(): void {
    this.whole();
    if (this.view.s < 0.95 && this.you) this.center(this.you.x, this.you.z, 0.95);
  }

  center(x: number, z: number, s = this.view.s): void {
    const [u, v] = turn(x, z);
    this.view = { u, v, s };
    this.move(0, 0);
  }

  /** Pixels. Positive moves the sheet right and down. */
  move(dx: number, dy: number): void {
    const v = this.view;
    const [w, h] = this.size;
    const { u0, u1, v0, v1 } = this.bounds;
    const keep = (at: number, lo: number, hi: number, half: number) => (hi - lo < half * 2 ? Math.min(hi, Math.max(lo, at)) : Math.min(hi + 120 - half * 0.5, Math.max(lo - 120 + half * 0.5, at)));
    v.u = keep(v.u - dx / v.s, u0, u1, w / 2 / v.s);
    v.v = keep(v.v - dy / v.s, v0, v1, h / 2 / v.s);
    this.draw();
  }

  /** Zoom around a point given in CSS pixels from the canvas corner (the middle if left out). */
  zoom(factor: number, px?: number, py?: number): void {
    const [w, h] = this.size;
    const s = Math.min(9, Math.max(Math.min(this.fitScale * 0.7, 0.5), this.view.s * factor));
    const ox = (px ?? w / 2) - w / 2;
    const oy = (py ?? h / 2) - h / 2;
    this.view.u += ox / this.view.s - ox / s;
    this.view.v += oy / this.view.s - oy / s;
    this.view.s = s;
    this.move(0, 0);
  }

  pick(spot: Spot | null): void {
    this.picked = spot;
    if (spot) {
      // Bring it into view, but leave the sheet alone if it is already comfortably inside.
      const [w, h] = this.size;
      const [u, v] = turn(spot.x, spot.z);
      const x = (u - this.view.u) * this.view.s;
      const y = (v - this.view.v) * this.view.s;
      const out = (d: number, half: number) => Math.sign(d) * Math.max(0, Math.abs(d) - half * 0.7);
      this.move(-out(x, w / 2), -out(y, h / 2));
    }
    this.draw();
  }

  private listen(): void {
    const c = this.canvas;
    const down = new Map<number, [number, number]>();
    let moved = 0;
    const local = (e: PointerEvent | WheelEvent): [number, number] => { const r = c.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const pinch = () => { const [a, b] = [...down.values()]; return a && b ? { d: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, x: (a[0] + b[0]) / 2, y: (a[1] + b[1]) / 2 } : null; };
    c.addEventListener('pointerdown', (e) => {
      if (!down.size) moved = 0;
      down.set(e.pointerId, local(e));
      try { c.setPointerCapture(e.pointerId); } catch { /* a synthetic pointer */ }
    });
    c.addEventListener('pointermove', (e) => {
      const was = down.get(e.pointerId);
      if (!was) return;
      const before = pinch();
      const now = local(e);
      down.set(e.pointerId, now);
      const after = pinch();
      moved += Math.hypot(now[0] - was[0], now[1] - was[1]);
      if (before && after) {
        this.move(after.x - before.x, after.y - before.y);
        this.zoom(after.d / before.d, after.x, after.y);
      } else this.move(now[0] - was[0], now[1] - was[1]);
    });
    const up = (e: PointerEvent) => {
      const at = down.get(e.pointerId);
      down.delete(e.pointerId);
      if (at && moved < 8 && e.type === 'pointerup' && !down.size) this.onPick?.(this.at(at[0], at[1]));
    };
    c.addEventListener('pointerup', up);
    c.addEventListener('pointercancel', up);
    c.addEventListener('wheel', (e) => { e.preventDefault(); this.zoom(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0016)), ...local(e)); }, { passive: false });
    new ResizeObserver(() => this.draw()).observe(c);
  }

  /** The directory entry under a point on the canvas. */
  private at(px: number, py: number): Spot | null {
    const [w, h] = this.size;
    const [x, z] = unturn(this.view.u + (px - w / 2) / this.view.s, this.view.v + (py - h / 2) / this.view.s);
    let hit: Spot | null = null;
    let d = 22 / this.view.s; // a finger's width around small things
    for (const s of this.spots) {
      const p = s.building ? new Path2D() : null;
      if (p) {
        for (const f of s.building!.footprint) ringPath(p, f.outer);
        const [u, v] = turn(x, z);
        this.g.setTransform(1, 0, 0, 1, 0, 0);
        if (this.g.isPointInPath(p, u, v)) return s;
      }
      const far = Math.hypot(s.x - x, s.z - z);
      if (far < d) [d, hit] = [far, s];
    }
    return hit;
  }

  // ---------- every change ----------

  draw(): void {
    if (this.queued) return;
    this.queued = requestAnimationFrame(() => {
      this.queued = 0;
      this.paint();
    });
  }

  paint(): void {
    const { g, canvas, view } = this;
    const [w, h] = this.size;
    const dpr = Math.min(3, devicePixelRatio || 1);
    const [W, H] = [Math.round(w * dpr), Math.round(h * dpr)];
    if (canvas.width !== W || canvas.height !== H) [canvas.width, canvas.height] = [W, H];
    const tone = this.night ? NIGHT : DAY;
    const s = view.s;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = tone.ground;
    g.fillRect(0, 0, w, h);
    if (!this.src) return;

    const sheet = () => g.setTransform(s * dpr, 0, 0, s * dpr, (w / 2 - view.u * s) * dpr, (h / 2 - view.v * s) * dpr);
    sheet();
    g.lineCap = g.lineJoin = 'round';
    for (const l of this.layers) {
      if (l.from && s < l.from) continue;
      if (l.fill) {
        g.fillStyle = tone[l.fill];
        g.fill(l.path);
      } else {
        g.strokeStyle = tone[l.stroke!];
        g.lineWidth = Math.max((l.min ?? 0) / s, l.width!);
        g.lineCap = l.dash ? 'butt' : 'round';
        g.setLineDash(l.dash ?? []);
        g.stroke(l.path);
      }
    }
    g.setLineDash([]);
    const X = (u: number) => (u - view.u) * s + w / 2;
    const Y = (v: number) => (v - view.v) * s + h / 2;
    const screen = () => g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const spotOf = (p: { x: number; z: number }): XZ => { const [u, v] = turn(p.x, p.z); return [X(u), Y(v)]; };
    const picked = this.picked;
    if (picked && this.you) {
      screen();
      this.drawLine([spotOf(this.you), spotOf(picked)], tone, [1, 9]);
    }
    if (picked?.building) {
      sheet(); // over the end of the line, which so stops at the wall
      g.fillStyle = tone.you;
      g.fill(shape(picked.building.footprint));
    }
    screen();
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    const at = canvas.getBoundingClientRect();
    const taken = this.covers.map((el): [number, number, number, number] => { const r = el.getBoundingClientRect(); return [r.left - at.left - 4, r.top - at.top - 4, r.right - at.left + 4, r.bottom - at.top + 4]; });
    const inside = (x0: number, y0: number, x1: number, y1: number) => x0 > 0 && y0 > 0 && x1 < w && y1 < h;
    const free = (x0: number, y0: number, x1: number, y1: number) => {
      if (taken.some((t) => x0 < t[2] && x1 > t[0] && y0 < t[3] && y1 > t[1])) return false;
      taken.push([x0, y0, x1, y1]);
      return true;
    };

    const here = (x: { level?: string }) => x.level === this.src!.level;
    for (const leg of this.overlay.route ?? []) if (here(leg)) this.drawLine(leg.points.map(([x, z]) => { const [u, v] = turn(x, z); return [X(u), Y(v)]; }), tone, []);
    if (this.you) this.drawYou(X, Y, tone, free);
    for (const m of this.overlay.markers ?? []) if (here(m)) this.drawSign(m.x, m.z, m.sign ?? '', m.label ?? '', false, X, Y, tone, free);
    for (const spot of this.spots) if (!spot.building) this.drawSign(spot.x, spot.z, this.names ? String(spot.n) : '', '', spot === picked, X, Y, tone, free);
    if (!this.names) return;
    // The picked name comes first, so that all others make way for it.
    const isOn = (l: Name) => l.id !== undefined && l.id === picked?.id;
    for (const l of picked ? [...this.labels].sort((a, b) => Number(isOn(b)) - Number(isOn(a))) : this.labels) {
      const on = isOn(l);
      // The name where it fits; else the number, which may have found another place in the building.
      for (const fit of on ? l.fits.slice(0, 1) : l.fits) {
        if (fit.em * s < 11.5 && !on) continue;
        const px = Math.min(l.max, Math.max(11.5, fit.em * s * 0.9));
        let [x, y] = [X(fit.u), Y(fit.v)];
        if (x < 0 || y < 0 || x > w || y > h) continue;
        g.font = font(px);
        const half = Math.max(...fit.lines.map((t) => g.measureText(t).width)) / 2;
        const tall = (fit.lines.length * px * LINE) / 2;
        if (on) [x, y] = [Math.max(half + 8, Math.min(w - half - 8, x)), Math.max(tall + 8, Math.min(h - tall - 8, y))];
        const box = [x - half - 3, y - tall, x + half + 3, y + tall] as const;
        if (on) taken.push([...box]);
        else if (!inside(...box) || !free(...box)) continue;
        if (on && fit.em * s < 11.5) {
          // Too small for its own name while it is picked: give it a plate.
          g.fillStyle = tone.you;
          g.beginPath();
          g.roundRect(x - half - 7, y - tall - 4, half * 2 + 14, tall * 2 + 8, 3);
          g.fill();
        }
        g.fillStyle = on ? tone.onYou : l.tone === 'onMark' ? ON_MARK[this.night ? 'night' : 'day'] : tone[l.tone];
        fit.lines.forEach((t, i) => g.fillText(t, x, y + (i - (fit.lines.length - 1) / 2) * px * LINE + px * 0.04));
        break;
      }
    }
    g.fillStyle = tone.soft;
    g.font = font(12);
    for (const st of this.streets) {
      const [x, y] = [X(st.u), Y(st.v)];
      if (x < 0 || y < 0 || x > w || y > h) continue;
      const half = g.measureText(st.text).width / 2 + 2;
      const [dx, dy] = [Math.abs(Math.cos(st.angle)) * half + 7, Math.abs(Math.sin(st.angle)) * half + 7];
      if (!inside(x - dx, y - dy, x + dx, y + dy) || !free(x - dx, y - dy, x + dx, y + dy)) continue;
      g.save();
      g.translate(x, y);
      g.rotate(st.angle);
      // The street is only as wide as it is; a halo in its own color carries letters that stand over the edge.
      g.strokeStyle = tone.street;
      g.lineWidth = 4;
      g.strokeText(st.text, 0, 0.5);
      g.fillText(st.text, 0, 0.5);
      g.restore();
    }
  }

  private drawYou(X: (u: number) => number, Y: (v: number) => number, tone: typeof DAY, free: (...box: [number, number, number, number]) => boolean): void {
    const { g, you } = this;
    const [u, v] = turn(you!.x, you!.z);
    const [x, y] = [X(u), Y(v)];
    const a = onSheet(you!.yaw);
    g.save();
    g.translate(x, y);
    g.rotate(a);
    // What you can see from here, then the dot with a nose the way you face.
    const beam = g.createRadialGradient(0, 0, 6, 0, 0, 58);
    beam.addColorStop(0, tone.you + 'e6');
    beam.addColorStop(1, tone.you + '00');
    g.fillStyle = beam;
    g.beginPath();
    g.moveTo(0, 0);
    g.arc(0, 0, 58, -Math.PI / 2 - 0.55, -Math.PI / 2 + 0.55);
    g.fill();
    g.beginPath();
    g.moveTo(0, -19);
    g.quadraticCurveTo(5, -11, 9.4, -4.6);
    g.arc(0, 0, 10.5, -0.45, Math.PI + 0.45);
    g.quadraticCurveTo(-5, -11, 0, -19);
    g.closePath();
    g.strokeStyle = tone.onYou;
    g.lineWidth = 6;
    g.stroke();
    g.fillStyle = tone.you;
    g.fill();
    g.beginPath();
    g.arc(0, 0, 3.6, 0, 7);
    g.fillStyle = tone.onYou;
    g.fill();
    g.restore();
    free(x - 15, y - 15, x + 15, y + 15);
  }

  private drawLine(points: XZ[], tone: typeof DAY, dash: number[]): void {
    const { g } = this;
    g.beginPath();
    points.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
    g.setLineDash(dash);
    for (const [color, width] of [[tone.onYou, 7], [tone.you, 4]] as const) { g.strokeStyle = color; g.lineWidth = width; g.stroke(); }
    g.setLineDash([]);
  }

  /** A round sign with a number or letter in it and, for markers, its name on a plate below. */
  private drawSign(wx: number, wz: number, text: string, label: string, on: boolean, X: (u: number) => number, Y: (v: number) => number, tone: typeof DAY, free: (...box: [number, number, number, number]) => boolean): void {
    const { g } = this;
    const [u, v] = turn(wx, wz);
    const [x, y] = [X(u), Y(v)];
    const [fill, ink] = on ? [tone.you, tone.onYou] : [tone.mark, ON_MARK[this.night ? 'night' : 'day']];
    const r = text ? 9.5 : 6.5;
    g.beginPath();
    g.arc(x, y, r, 0, 7);
    g.fillStyle = fill;
    g.fill();
    g.strokeStyle = tone.ring;
    g.lineWidth = 2;
    g.stroke();
    free(x - r - 2, y - r - 2, x + r + 2, y + r + 2);
    g.font = font(12);
    if (label && this.names) {
      const half = g.measureText(label).width / 2 + 6;
      const w = this.size[0];
      const cx = x > 0 && x < w ? Math.max(half + 4, Math.min(w - half - 4, x)) : x; // whole, even at the edge
      g.fillStyle = fill;
      g.beginPath();
      g.roundRect(cx - half, y + r + 3, half * 2, 18, 3);
      g.fill();
      free(cx - half, y + r + 3, cx + half, y + r + 21);
      g.fillStyle = ink;
      g.fillText(label, cx, y + r + 12.5);
    }
    g.fillStyle = ink;
    g.fillText(text, x, y + 0.5);
  }

  /** How far north is from straight up, in degrees, for the compass. */
  static readonly north = GRID_DEG;
}

/** Size of a ring's box, to compare rings. */
const spread = (r: XZ[]) => (Math.max(...r.map((p) => p[0])) - Math.min(...r.map((p) => p[0]))) * (Math.max(...r.map((p) => p[1])) - Math.min(...r.map((p) => p[1])));

/** One label every 230 m along each named street, on a piece of the street itself, moved along it to keep off buildings. */
function streetLabels({ paths, buildings }: MapSource): Street[] {
  const lots = buildings.flatMap((b) => b.footprint.map((p) => p.outer.map(([x, z]) => turn(x, z)))).map((r) => ({ r, u: r[0]![0], v: r[0]![1] }));
  const byName = new Map<string, [XZ, XZ][]>();
  for (const w of paths) {
    if (!w.name || /^(steps|corridor|elevator|service)$/.test(w.kind)) continue;
    const p = w.points.map(([x, z]) => turn(x, z));
    if (!byName.has(w.name)) byName.set(w.name, []);
    for (let i = 1; i < p.length; i++) byName.get(w.name)!.push([p[i - 1]!, p[i]!]);
  }
  const out: Street[] = [];
  for (const [name, segments] of byName) {
    const length = ([a, b]: [XZ, XZ]) => Math.hypot(b[0] - a[0], b[1] - a[1]);
    const main = segments.reduce((a, b) => (length(b) > length(a) ? b : a));
    const [dx, dy] = [(main[1][0] - main[0][0]) / length(main), (main[1][1] - main[0][1]) / length(main)];
    const along = (p: XZ) => p[0] * dx + p[1] * dy;
    const ends = segments.flat().map(along);
    const [lo, hi] = [Math.min(...ends), Math.max(...ends)];
    if (hi - lo < 60) continue;
    let angle = Math.atan2(dy, dx);
    if (angle > Math.PI / 2 - 0.1) angle -= Math.PI;
    if (angle < -Math.PI / 2 - 0.1) angle += Math.PI;
    /** The point `t` meters along the street, or null where it has a gap. */
    const at = (t: number): XZ | null => {
      const over = segments.filter(([a, b]) => (along(a) - t) * (along(b) - t) <= 0 && length([a, b]) > 0.5);
      if (!over.length) return null;
      const [a, b] = over.reduce((p, q) => (length(q) > length(p) ? q : p));
      const k = (t - along(a)) / (along(b) - along(a) || 1);
      return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k];
    };
    const every = 230;
    for (let t = lo + ((hi - lo) % every) / 2 + (hi - lo > every ? every / 2 : 0); t < hi; t += every) {
      let best: XZ | null = null;
      let least = Infinity;
      let near: typeof lots | null = null;
      for (const off of [0, 14, -14, 28, -28, 42, -42, 56, -56, 70, -70, 84, -84]) {
        const p = at(t + off);
        if (!p) continue;
        near ??= lots.filter((l) => Math.hypot(l.u - p[0], l.v - p[1]) < 260);
        // Seen at a scale where the whole campus fits, a name is about 70 m long.
        let on = 0;
        for (let k = -35; k <= 35; k += 7) if (near.some((l) => inRing(p[0] + dx * k, p[1] + dy * k, l.r))) on++;
        if (on + Math.abs(off) / 1000 < least) [least, best] = [on + Math.abs(off) / 1000, p];
      }
      if (best) out.push({ text: streetName(name), u: best[0], v: best[1], angle });
    }
  }
  return out;
}
