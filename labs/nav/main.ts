/**
 * Nav lab: the lanes, turns, signals, walkways and doors of public/data/nav/ drawn flat over the campus footprints.
 * North is up. Drag to move, wheel to zoom, click two doors to walk between them.
 *
 *   ?at=-249,-65&half=36   look at a place; half = metres from the middle to the edge of the picture
 *   ?hide=turns,parking    leave layers out: lanes, turns, control, walkways, crossings, doors, parking
 *   ?phase=1               at signals, only the turns and crosswalks that have green in that phase
 *   ?from=<door>&to=<door> draw the shortest walk
 */
import type { BuildingEntry, DoorLink, PathFeature, WalkEdge, XZ } from '../../shared/types.ts';
import { loadNav, type Nav, type Walk } from './nav.ts';

declare global {
  interface Window {
    __ready: boolean;
    __shot?: (query: Record<string, string>) => Promise<void>;
  }
}

const LAYERS: [id: string, label: string, color: string][] = [
  ['lanes', 'car lanes', '#2f6fb7'],
  ['lanes', 'bike lanes', '#1f9d61'],
  ['turns', 'turns', '#7a55c7'],
  ['control', 'stop / yield / signal', '#d13b3b'],
  ['walkways', 'sidewalks and paths', '#c77a16'],
  ['walkways', 'steps and ramps', '#8a2f0c'],
  ['crossings', 'crosswalks', '#111111'],
  ['doors', 'doors', '#c2185b'],
  ['parking', 'parking', '#9aa3ad'],
];
/** Turns and crosswalks at a signal take the color of their phase. */
const PHASES = ['#7a55c7', '#e08a00', '#00909e', '#b0306a', '#5d7d1f'];
const WALK: Record<WalkEdge['kind'], string> = { sidewalk: '#c77a16', path: '#c77a16', open: '#d9a45c', crossing: '#111111', steps: '#8a2f0c', ramp: '#8a2f0c' };

const canvas = document.querySelector<HTMLCanvasElement>('#view')!;
const c = canvas.getContext('2d')!;
const key = document.querySelector<HTMLDivElement>('#key')!;
const hud = document.querySelector<HTMLDivElement>('#hud')!;

const view = { x: 221, z: -56, half: 545, phase: -1, hide: new Set<string>() };
const picked: string[] = [];
let walk: Walk | null = null;
let nav: Nav;
let buildings: BuildingEntry[] = [];
let streets: PathFeature[] = [];

const scale = () => Math.min(canvas.width, canvas.height) / 2 / view.half;
const toMap = (px: number, py: number): XZ => [view.x + (px * devicePixelRatio - canvas.width / 2) / scale(), view.z + (py * devicePixelRatio - canvas.height / 2) / scale()];
const shown = (id: string) => !view.hide.has(id);

function trail(points: XZ[], close = false) {
  points.forEach(([x, z], i) => (i ? c.lineTo(x, z) : c.moveTo(x, z)));
  if (close) c.closePath();
}

function line(points: XZ[], color: string, width: number, dash: number[] = []) {
  c.beginPath();
  trail(points);
  c.strokeStyle = color;
  c.lineWidth = width;
  c.setLineDash(dash);
  c.stroke();
}

/** Arrow heads along a line, `every` metres apart, or one in the middle of a short one. */
function arrows(points: XZ[], color: string, size: number, every: number) {
  const steps = points.slice(1).map((p, i) => Math.hypot(p[0] - points[i]![0], p[1] - points[i]![1]));
  const total = steps.reduce((a, b) => a + b, 0);
  const n = Math.max(1, Math.floor(total / every));
  c.fillStyle = color;
  for (let k = 0; k < n; k++) {
    let s = ((k + 0.5) * total) / n;
    const i = steps.findIndex((l) => (s <= l ? true : ((s -= l), false)));
    if (i < 0 || !steps[i]) continue;
    const [a, b] = [points[i]!, points[i + 1]!];
    const [ux, uz] = [(b[0] - a[0]) / steps[i]!, (b[1] - a[1]) / steps[i]!];
    const [x, z] = [a[0] + ux * s, a[1] + uz * s];
    c.beginPath();
    trail([[x + ux * size, z + uz * size], [x - ux * size - uz * size * 0.8, z - uz * size + ux * size * 0.8], [x - ux * size + uz * size * 0.8, z - uz * size - ux * size * 0.8]], true);
    c.fill();
  }
}

/** A bar across the end of a lane. */
function bar(points: XZ[], width: number, color: string, thick: number) {
  const [a, b] = [points[points.length - 2]!, points[points.length - 1]!];
  const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
  const [nx, nz] = [((a[1] - b[1]) / l) * (width / 2), ((b[0] - a[0]) / l) * (width / 2)];
  line([[b[0] - nx, b[1] - nz], [b[0] + nx, b[1] + nz]], color, thick);
}

function doorMark(d: DoorLink, size: number) {
  const a = (d.bearingDeg * Math.PI) / 180;
  const [ux, uz] = [Math.sin(a), -Math.cos(a)];
  c.fillStyle = picked.includes(d.id) ? '#ff2d2d' : d.source === 'guess' ? '#e8a0bd' : '#c2185b';
  c.beginPath();
  trail([[d.x + ux * size * 1.6, d.z + uz * size * 1.6], [d.x - uz * size * 0.7, d.z + ux * size * 0.7], [d.x + uz * size * 0.7, d.z - ux * size * 0.7]], true);
  c.fill();
}

function draw() {
  canvas.width = innerWidth * devicePixelRatio;
  canvas.height = innerHeight * devicePixelRatio;
  const s = scale();
  const px = devicePixelRatio / s; // one screen pixel in metres
  c.setTransform(s, 0, 0, s, canvas.width / 2 - view.x * s, canvas.height / 2 - view.z * s);
  c.lineJoin = 'round';
  c.lineCap = 'butt';
  const close = view.half < 160;
  const green = (t: { phase?: number }) => view.phase < 0 || t.phase === undefined || t.phase === view.phase;

  for (const p of streets) line(p.points, '#d3d2ce', p.width);
  c.setLineDash([]);
  for (const b of buildings) {
    c.beginPath();
    for (const poly of b.footprint) for (const ring of [poly.outer, ...(poly.holes ?? [])]) trail(ring, true);
    c.fillStyle = b.campus ? '#b9c3cf' : '#dcdfe2';
    c.fill('evenodd');
    c.strokeStyle = '#8b96a3';
    c.lineWidth = px;
    c.stroke();
  }

  if (shown('parking') && view.half < 400)
    for (const p of nav.roads.parking) {
      c.save();
      c.translate(p.x, p.z);
      c.rotate((p.bearingDeg * Math.PI) / 180);
      c.strokeStyle = '#7f8994';
      c.lineWidth = Math.max(px, 0.08);
      c.strokeRect(-0.95, -2.3, 1.9, 4.6);
      c.restore();
    }

  if (shown('lanes'))
    for (const l of nav.roads.lanes) {
      const color = l.use === 'bike' ? '#1f9d61' : '#2f6fb7';
      if (close) line(l.points, `${color}2e`, l.width);
      line(l.points, color, Math.max(1.3 * px, close ? 0.12 : 0));
      if (view.half < 400) arrows(l.points, color, Math.max(3.5 * px, close ? 0.6 : 0), close ? 18 : 45);
    }

  if (shown('turns') && view.half < 400)
    for (const t of nav.roads.turns) {
      if (t.kind === 'uturn' || !green(t)) continue;
      const color = t.phase === undefined ? '#7a55c7' : PHASES[t.phase % PHASES.length]!;
      line(t.points, `${color}b0`, Math.max(px, close ? 0.1 : 0));
      if (close) arrows(t.points, color, 0.42, 99);
    }

  for (const e of nav.walkways.edges) {
    if (!shown(e.kind === 'crossing' ? 'crossings' : 'walkways')) continue;
    if (e.kind === 'crossing' && close) {
      const mine = e.phase === undefined ? '#111111' : PHASES[e.phase % PHASES.length]!;
      line(e.points, green(e) ? `${mine}66` : '#00000014', e.width, [0.6, 0.6]);
    }
    line(e.points, WALK[e.kind], Math.max((e.kind === 'steps' ? 2.4 : 1.2) * px, close ? 0.14 : 0), e.guessed?.includes('points') ? [4 * px, 3 * px] : []);
  }
  c.setLineDash([]);

  if (shown('control')) {
    for (const j of nav.roads.junctions) {
      const stop = j.control === 'stop' ? '#d13b3b' : '#e8a200';
      if (close) for (const id of j.stops ?? []) bar(nav.lanes.get(id)!.points, nav.lanes.get(id)!.width, stop, 0.45);
      if (close && j.control === 'signal')
        for (const l of nav.roads.lanes) if (l.to === j.id) bar(l.points, l.width, '#ffffff', 0.45);
      if (j.control === 'none' || (j.control === 'yield' && !close)) continue;
      const r = Math.max(j.control === 'signal' ? 5 * px : 3 * px, close ? 0.8 : 0);
      c.beginPath();
      c.arc(j.x, j.z, r, 0, 7);
      c.fillStyle = j.control === 'signal' ? '#151515' : stop;
      c.fill();
      if (j.control === 'signal')
        ['#ff4b3e', '#ffc531', '#36d15c'].forEach((color, i) => {
          c.beginPath();
          c.arc(j.x, j.z + (i - 1) * r * 0.58, r * 0.24, 0, 7);
          c.fillStyle = color;
          c.fill();
        });
    }
  }

  if (walk) line(walk.points, '#ff2d2dcc', Math.max(4 * px, 0.8));
  if (shown('doors')) for (const d of nav.doors) doorMark(d, Math.max(4 * px, close ? 1 : 0));

  // scale bar
  const bar10 = [5, 10, 20, 50, 100, 200].find((m) => m / px > 70) ?? 500;
  c.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0);
  c.fillStyle = '#23262b';
  c.fillRect(innerWidth - 20 - bar10 / px, innerHeight - 22, bar10 / px, 3);
  c.font = '12px system-ui';
  c.textAlign = 'right';
  c.fillText(`${bar10} m, north up`, innerWidth - 20, innerHeight - 28);
}

/** What lies under the pointer, or the walk that was asked for. */
function tell(at?: XZ) {
  const out: string[] = [];
  if (walk) out.push(`${picked[0]} to ${picked[1]}: ${walk.length.toFixed(0)} m, about ${Math.max(1, Math.round(walk.length / 1.4 / 60))} min on foot, ${walk.edges.filter((e) => e.kind === 'crossing').length} crossings`);
  else if (picked.length === 1) out.push(`${picked[0]}: click a second door`);
  if (at) {
    const lane = nav.nearestLane(...at, { within: 12 });
    const way = nav.nearestWalkway(...at, 12);
    const l = lane?.item;
    if (l) out.push(`lane ${l.id}: ${l.name ?? l.kind}, ${l.use}, ${l.width} m, ${(l.speed * 2.23694).toFixed(0)} mph${l.guessed ? `, guessed ${l.guessed.join(', ')}` : ''}`);
    if (way) out.push(`walkway ${way.item.id}: ${way.item.kind}, ${way.item.width} m${way.item.junction ? `, junction ${way.item.junction} phase ${way.item.phase ?? '-'}` : ''}`);
  }
  if (!out.length) {
    const signals = nav.roads.junctions.filter((j) => j.control === 'signal').length;
    out.push(`${nav.roads.lanes.length} lanes, ${nav.roads.turns.length} turns, ${nav.roads.junctions.length} junctions, ${signals} signals, ${nav.walkways.edges.length} walkway pieces, ${nav.doors.length} doors`);
  }
  hud.textContent = out.join('\n');
}

function setView(q: Record<string, string>) {
  const [x, z] = (q.at ?? '221,-56').split(',').map(Number);
  Object.assign(view, { x, z, half: Number(q.half ?? 545), phase: Number(q.phase ?? -1), hide: new Set((q.hide ?? '').split(',')) });
  picked.splice(0, 2, ...[q.from, q.to].filter((d): d is string => !!d));
  walk = picked.length === 2 ? nav.walk(picked[0]!, picked[1]!) : null;
  for (const box of key.querySelectorAll('input')) box.checked = shown(box.value);
  draw();
  tell();
}

function controls() {
  key.innerHTML = LAYERS.map(([id, label, color], i) =>
    `<label><input type="checkbox" value="${id}"${LAYERS.findIndex((l) => l[0] === id) === i ? '' : ' style="visibility:hidden"'}><i style="background:${color}"></i>${label}</label>`).join('') +
    `<b>at signals, by phase</b>${PHASES.slice(0, 4).map((color, i) => `<label><i style="background:${color}"></i>phase ${i}</label>`).join('')}`;
  key.addEventListener('change', (e) => {
    const box = e.target as HTMLInputElement;
    if (box.checked) view.hide.delete(box.value);
    else view.hide.add(box.value);
    draw();
  });
  let from: { x: number; y: number; vx: number; vz: number; moved: boolean } | null = null;
  canvas.addEventListener('pointerdown', (e) => {
    canvas.setPointerCapture(e.pointerId);
    from = { x: e.clientX, y: e.clientY, vx: view.x, vz: view.z, moved: false };
  });
  canvas.addEventListener('pointermove', (e) => {
    if (!from) return tell(toMap(e.clientX, e.clientY));
    from.moved ||= Math.hypot(e.clientX - from.x, e.clientY - from.y) > 4;
    view.x = from.vx - ((e.clientX - from.x) * devicePixelRatio) / scale();
    view.z = from.vz - ((e.clientY - from.y) * devicePixelRatio) / scale();
    draw();
  });
  canvas.addEventListener('pointerup', (e) => {
    const [x, z] = toMap(e.clientX, e.clientY);
    if (from && !from.moved) {
      const reach = Math.max(2, (12 * devicePixelRatio) / scale());
      const near = nav.doors.map((d) => ({ d, far: Math.hypot(d.x - x, d.z - z) })).sort((a, b) => a.far - b.far)[0];
      if (picked.length === 2) picked.length = 0;
      if (near && near.far < reach) picked.push(near.d.id);
      walk = picked.length === 2 ? nav.walk(picked[0]!, picked[1]!) : null;
      draw();
      tell();
    }
    from = null;
  });
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    const [x, z] = toMap(e.clientX, e.clientY);
    const k = Math.exp(e.deltaY * 0.0012);
    const half = Math.max(8, Math.min(900, view.half * k));
    view.x = x + (view.x - x) * (half / view.half);
    view.z = z + (view.z - z) * (half / view.half);
    view.half = half;
    draw();
  }, { passive: false });
  addEventListener('resize', draw);
}

async function start() {
  const get = async <T>(url: string) => (await fetch(url)).json() as Promise<T>;
  const [n, manifest, paths] = await Promise.all([loadNav(), get<{ buildings: BuildingEntry[] }>('/data/manifest.json'), get<PathFeature[]>('/data/paths.json')]);
  nav = n;
  buildings = manifest.buildings;
  streets = paths.filter((p) => nav.roads.lanes.some((l) => l.way === p.id));
  controls();
  setView(Object.fromEntries(new URLSearchParams(location.search)));
  window.__shot = async (q) => setView(q);
  window.__ready = true;
}

void start();
