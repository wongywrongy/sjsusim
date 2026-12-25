/**
 * Finds the spots of the daily plates and writes core/daily-spots.json. For every fact it tries a few hundred places
 * around the building the fact is about and keeps the ones a player would enjoy: open ground, the building in full
 * view, something near and something far in the picture, and one place on the whole campus where it fits.
 * Same input, same output.
 *
 *   npx tsx labs/game-overlay/tools/pick-daily.ts [out-folder]
 */
import { mkdirSync, writeFileSync } from 'node:fs';
import { type Drawing, bestAim, eyeAt } from '../core/align';
import { FACTS, type Spot, specFor } from '../core/daily';
import { drawingFor } from '../core/plates';
import { DEG, PLATE, type Pose, clamp, wrapPi } from '../core/pose';
import { rng } from '../core/rng';
import { canSee, prisms } from '../core/sight';
import { campusSoup, loadWorld, render } from './soft';
import { type Cell, type Mark, plan, sheet } from './sheet';

const EACH = 4;
const out = process.argv[2] ?? '.tmp/game-overlay/out';
mkdirSync(out, { recursive: true });
const world = loadWorld();
const soup = campusSoup(world);
const walls = prisms(world.manifest);
const free = (x: number, z: number, r: number) => world.collision.isFree(x, z, r);

// Inside the campus: the hull of its buildings.
const pts = world.manifest.buildings.filter((b) => b.campus).flatMap((b) => b.footprint.flatMap((p) => p.outer));
pts.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
const half = (list: typeof pts) => {
  const h: typeof pts = [];
  for (const p of list) {
    while (h.length > 1 && (h[h.length - 1]![0] - h[h.length - 2]![0]) * (p[1] - h[h.length - 2]![1]) - (h[h.length - 1]![1] - h[h.length - 2]![1]) * (p[0] - h[h.length - 2]![0]) <= 0) h.pop();
    h.push(p);
  }
  return h.slice(0, -1);
};
const hull = [...half(pts), ...half([...pts].reverse())];
const onCampus = (x: number, z: number, margin: number) =>
  hull.every(([ax, az], i) => {
    const [bx, bz] = hull[(i + 1) % hull.length]!;
    return ((bx - ax) * (z - az) - (bz - az) * (x - ax)) / Math.hypot(bx - ax, bz - az) > margin;
  });

const fits = (d: Drawing, x: number, z: number) => bestAim(d, eyeAt(x, z, world.groundAt)).shape <= d.tolerance;
/** Square meters around the spot on which it fits. */
const area = (d: Drawing, p: Pose) => {
  let n = 0;
  for (let dz = -7; dz <= 7; dz += 0.5) for (let dx = -7; dx <= 7; dx += 0.5) if (free(p.x + dx, p.z + dz, 0.35) && fits(d, p.x + dx, p.z + dz)) n++;
  return n * 0.25;
};
/** Best shape error more than 9 m away, in tolerances. */
const elsewhere = (d: Drawing, p: Pose) => {
  let best = Infinity;
  for (let z = -300; z < 360; z += 4) for (let x = -230; x < 540; x += 4) if (Math.hypot(x - p.x, z - p.z) > 9 && free(x, z, 0.35)) best = Math.min(best, bestAim(d, eyeAt(x, z, world.groundAt), 4).shape);
  return best / d.tolerance;
};

const spots: Spot[] = [];
const cells: Cell[] = [];
const marks: Mark[] = [];
const names = Object.keys(FACTS);
const taken: [number, number][] = [];
for (const [fi, fact] of names.entries()) {
  const random = rng(fi * 101 + 5);
  const about = world.manifest.buildings.filter((b) => FACTS[fact]!.about.includes(b.id));
  const found: { spot: Spot; score: number }[] = [];
  for (let k = 0; k < 600; k++) {
    const b = about[k % about.length]!;
    const others = walls.filter((w) => w.id !== b.id);
    const a = random() * 2 * Math.PI;
    const size = Math.max(...b.footprint[0]!.outer.map(([cx, cz]) => Math.hypot(cx - b.anchor[0], cz - b.anchor[2])));
    const r = Math.max(38, size * 0.7 + 12) + 95 * random();
    const x = Math.round((b.anchor[0] + Math.sin(a) * r) * 2) / 2;
    const z = Math.round((b.anchor[2] - Math.cos(a) * r) * 2) / 2;
    if (!free(x, z, 1.5) || !onCampus(x, z, 6)) continue;
    const eye = eyeAt(x, z, world.groundAt);
    const ring = b.footprint[0]!.outer;
    const roof = b.baseY + b.height;
    const seen = ring.filter(([cx, cz]) => canSee(others, eye, cx, roof - 0.3, cz, 0.6)).length / ring.length;
    if (seen < (size > 50 ? 0.3 : 0.6)) continue;
    const to = Math.atan2(b.anchor[0] - x, -(b.anchor[2] - z));
    const dist = Math.hypot(b.anchor[0] - x, b.anchor[2] - z);
    const yaw = Math.round((wrapPi(to + (random() - 0.5) * 22 * DEG) / DEG + 360) % 360);
    const pitch = Math.round(clamp(Math.atan2(b.height * 0.75, dist) / DEG, 2, 13));
    const show = (['whole', 'skyline', 'round'] as const)[(k + fi) % 3]!;
    const spot: Spot = { fact, at: [x, z, yaw, pitch], show };
    const spec = specFor(spot, 'x');
    const d = drawingFor(spec, render(world, soup, spec.pose, 520));
    const [lo, hi] = show === 'whole' ? [14, 70] : show === 'round' ? [9, 40] : [4, 24];
    if (d.strokes.length < lo || d.strokes.length > hi || d.count < 60) continue;
    let near = 0;
    let far = 0;
    let wide = [Infinity, -Infinity];
    for (let i = 0; i < d.count; i++) {
      const r = Math.hypot(d.samples[i * 5 + 2]! - eye.x, d.samples[i * 5 + 4]! - eye.z);
      if (r < 50) near++;
      if (r > 85) far++;
      wide = [Math.min(wide[0]!, d.samples[i * 5]!), Math.max(wide[1]!, d.samples[i * 5]!)];
    }
    // Without something near and something far it would fit along a whole line of places.
    const mix = Math.min(near, far) / d.count;
    if (mix < 0.08 || wide[1]! - wide[0]! < 0.45) continue;
    const m2 = area(d, spec.pose);
    if (m2 < 4 || m2 > 26) continue;
    found.push({ spot, score: mix * 2 + seen + (show === 'round' ? 0.1 : 0) - Math.abs(m2 - 12) / 30 });
  }
  found.sort((p, q) => q.score - p.score);
  const mine: Spot[] = [];
  for (const { spot } of found) {
    if (mine.length === EACH) break;
    const [x, z, yaw] = spot.at;
    if (taken.some(([a, b]) => Math.hypot(a - x, b - z) < 18)) continue;
    if (mine.some((m) => Math.abs(wrapPi((m.at[2] - yaw) * DEG)) < 25 * DEG)) continue;
    if (mine.filter((m) => m.show === spot.show).length > 1) continue;
    const spec = specFor(spot, 'x');
    const pic = render(world, soup, spec.pose, 1000);
    const d = drawingFor(spec, pic);
    const lone = elsewhere(d, spec.pose);
    if (lone < 1.5) continue;
    mine.push(spot);
    taken.push([x, z]);
    marks.push({ x, z, yaw: spec.pose.yaw, label: `${fact}` });
    cells.push({ title: `${fact} ${spot.show} (${x}, ${z}) ${yaw}/${spot.at[3]}  ${d.strokes.length} strokes, ${area(d, spec.pose).toFixed(0)} m2, elsewhere ${lone.toFixed(1)}x`, pic, strokes: d.strokes, ...(spec.piece ? { clip: spec.piece.map(([a, b]) => [a * PLATE.tanX, b * PLATE.tanY]) } : {}) });
  }
  console.log(`${fact.padEnd(10)} ${found.length} good places, kept ${mine.length}`);
  spots.push(...mine);
}
writeFileSync('labs/game-overlay/core/daily-spots.json', `[\n${spots.map((s) => `  ${JSON.stringify(s)}`).join(',\n')}\n]\n`);
console.log(`${spots.length} days`);
for (let i = 0; i * 24 < cells.length; i++) await sheet(`${out}/daily_views_${i + 1}.png`, cells.slice(i * 24, i * 24 + 24), 5, 380);
await plan(`${out}/daily_plan.png`, world, marks, { x0: -230, x1: 540, z0: -300, z1: 360 }, 1.8);
