/**
 * Does each plate have exactly one place, big enough to hit and impossible to stumble on? For every free square meter
 * of the campus this turns the head as well as it can be turned and asks how far the lines still are from the real
 * edges. That is the kindest possible brute force: nobody searching blind also knows where to look.
 *
 *   npx tsx labs/game-overlay/tools/scan.ts [out-folder]
 */
import { mkdirSync } from 'node:fs';
import { bestAim, eyeAt, warmth } from '../core/align';
import { canSee, prisms } from '../core/sight';
import { PLATES, drawingFor } from '../core/plates';
import { DEG, PLATE } from '../core/pose';
import { campusSoup, loadWorld, render } from './soft';
import { type Cell, type Mark, plan, sheet } from './sheet';

const out = process.argv[2] ?? '.tmp/game-overlay/out';
mkdirSync(out, { recursive: true });
const world = loadWorld();
const soup = campusSoup(world);
const walls = prisms(world.manifest);
const cells: Cell[] = [];
const marks: Mark[] = [];
const box = { x0: -230, x1: 540, z0: -300, z1: 360 };
let free = 0;
for (const p of PLATES) {
  const { x, z, yaw, pitch } = p.pose;
  const skip = p.without;
  const pic = render(world, skip ? campusSoup(world, (id) => skip.includes(id)) : soup, p.pose, 1000);
  const d = drawingFor(p, pic);
  let near = 0;
  let far = 0;
  let nearest = Infinity;
  let seen = 0;
  for (let i = 0; i < d.count; i++) {
    const dist = Math.hypot(d.samples[i * 5 + 2]! - d.eye.x, d.samples[i * 5 + 4]! - d.eye.z);
    nearest = Math.min(nearest, dist);
    if (dist < 45) near++;
    if (dist > 90) far++;
    if (canSee(walls, d.eye, d.samples[i * 5 + 2]!, d.samples[i * 5 + 3]!, d.samples[i * 5 + 4]!)) seen++;
  }
  // Brute force over the campus.
  let hit = 0;
  let farHit = 0;
  let farthest = 0;
  let warm = 0;
  free = 0;
  let bestElsewhere = Infinity;
  const consider = (gx: number, gz: number, area: number) => {
    if (!world.collision.isFree(gx, gz, 0.35)) return;
    const dist = Math.hypot(gx - x, gz - z);
    const s = bestAim(d, eyeAt(gx, gz, world.groundAt)).shape;
    free += area;
    if (warmth(s, d.tolerance) > 0.5) warm += area;
    if (s <= d.tolerance) {
      hit += area;
      farthest = Math.max(farthest, dist);
    }
    if (dist > 8) {
      if (s <= d.tolerance) farHit += area;
      bestElsewhere = Math.min(bestElsewhere, s);
    }
  };
  for (let gz = box.z0; gz < box.z1; gz += 3) for (let gx = box.x0; gx < box.x1; gx += 3) if (Math.hypot(gx - x, gz - z) > 12) consider(gx, gz, 9);
  for (let gz = z - 12; gz <= z + 12; gz += 0.25) for (let gx = x - 12; gx <= x + 12; gx += 0.25) if (Math.hypot(gx - x, gz - z) <= 12) consider(gx, gz, 0.0625);
  const clear = [0.35, 0.6, 1, 1.5, 2, 3].filter((r) => world.collision.isFree(x, z, r)).pop() ?? 0;
  console.log(
    `${p.id.padEnd(7)} strokes ${String(d.strokes.length).padStart(3)}  tolerance ${(d.tolerance / DEG).toFixed(2)} deg  fits on ${hit.toFixed(1)} m2 (up to ${farthest.toFixed(1)} m away)  elsewhere ${farHit.toFixed(0)} m2, best ${(bestElsewhere / DEG).toFixed(2)} deg  warm on ${warm.toFixed(0)} of ${free.toFixed(0)} m2  ` +
      `near ${Math.round((near / d.count) * 100)}% far ${Math.round((far / d.count) * 100)}% nearest ${nearest.toFixed(0)} m  visible today ${Math.round((seen / d.count) * 100)}%  clearance ${clear} m`,
  );
  cells.push({ title: `${p.id} ${p.year} (${x}, ${z}) ${Math.round(yaw / DEG)}/${Math.round(pitch / DEG)}  ${d.strokes.length} strokes`, pic, strokes: d.strokes, ...(p.piece ? { clip: p.piece.map(([a, b]) => [a * PLATE.tanX, b * PLATE.tanY]) } : {}) });
  marks.push({ x, z, yaw, label: `${marks.length + 1} ${p.id}` });
}
await sheet(`${out}/plates_views.png`, cells, 3, 620);
await plan(`${out}/plates_plan.png`, world, [{ x: -22, z: 56, label: 'start', color: '#8f8' }, ...marks], box, 1.8);
