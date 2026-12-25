/**
 * Three simulated players on the real campus, with the real walking code and the real lock.
 *
 *   wanderer   ignores the drawing: goes to random places, stops, turns once around, goes on
 *   dowser     ignores the drawing too, but follows the warmth of the glass, and looks the right way for free
 *   reader     looks for the corners in the drawing, and moves so that they come to lie on the real ones
 *
 * The reader never knows the hidden place. It is told what a person could see: the direction of a real corner if
 * nothing stands in front of it, a bit wrong; how far away that corner is, quite wrong; and the light in the edge of
 * the glass once the game shows it.
 *
 *   npx tsx labs/game-overlay/tools/bots.ts [runs=20] [out-folder]
 */
import { mkdirSync } from 'node:fs';
import { type PlayerCommand, type PlayerState, createPlayerState, emptyCommand } from '../../../src/player/state';
import { stepPlayer } from '../../../src/player/sim';
import { type Drawing, Latch, type Reading, bestAim, read, warmth } from '../core/align';
import { Help } from '../core/help';
import { PLATES, type PlateSpec, drawingFor } from '../core/plates';
import { DEG, EYE_HEIGHT, basis, clamp, lerp, smooth, wrapPi } from '../core/pose';
import { rng } from '../core/rng';
import { type Prism, canSee, prisms } from '../core/sight';
import { campusSoup, loadWorld, render } from './soft';
import { type Mark, plan } from './sheet';
import { walker } from './way';

const RUNS = Number(process.argv[2] ?? 20);
const out = process.argv[3] ?? '.tmp/game-overlay/out';
mkdirSync(out, { recursive: true });
const DT = 1 / 60;
const CAP = 30 * 60;
const world = loadWorld();
const walls = prisms(world.manifest);
const soup = campusSoup(world);
const way = walker(world);
type Kind = 'wanderer' | 'dowser' | 'reader';

// ---------- what the reader looks at ----------

interface Corner {
  a: number;
  b: number;
  x: number;
  y: number;
  z: number;
  /** Persistent misjudgement of its distance. */
  wrong: number;
}

function corners(d: Drawing): Corner[] {
  const list: Corner[] = [];
  for (const s of d.strokes) {
    const n = s.uv.length / 2;
    for (let k = 0; k < n; k++) {
      const c = { a: s.uv[k * 2]!, b: s.uv[k * 2 + 1]!, x: s.p[k * 3]!, y: s.p[k * 3 + 1]!, z: s.p[k * 3 + 2]!, wrong: 1 };
      if (!list.some((o) => Math.hypot(o.a - c.a, o.b - c.b) < 0.02)) list.push(c);
    }
  }
  return list.slice(0, 26);
}

const gauss = (r: () => number) => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());

/** Solve a small symmetric system with a little damping. */
function solve(A: number[][], y: number[]): number[] {
  const n = y.length;
  const m = A.map((row, i) => [...row, y[i]!]);
  for (let i = 0; i < n; i++) {
    let p = i;
    for (let k = i + 1; k < n; k++) if (Math.abs(m[k]![i]!) > Math.abs(m[p]![i]!)) p = k;
    [m[i], m[p]] = [m[p]!, m[i]!];
    const piv = m[i]![i]! || 1e-12;
    for (let k = 0; k < n; k++) {
      if (k === i) continue;
      const f = m[k]![i]! / piv;
      for (let c = i; c <= n; c++) m[k]![c]! -= f * m[i]![c]!;
    }
  }
  return m.map((row, i) => row[n]! / (row[i]! || 1e-12));
}

interface Result {
  seconds: number;
  meters: number;
  trail: [number, number][];
  /** When the reader first knew what it was looking at. */
  knew: number;
  hinted: boolean;
}

function play(kind: Kind, spec: PlateSpec, d: Drawing, seen: Prism[], from: { x: number; z: number; yaw: number }, seed: number, hints = true): Result {
  const random = rng(seed);
  const s: PlayerState = createPlayerState({ x: from.x, z: from.z, y: world.groundAt(from.x, from.z), yaw: from.yaw, pitch: 0.05 });
  const latch = new Latch();
  const reading: Reading = { turnRight: 0, turnUp: 0, aim: 0, shape: 0 };
  const points = corners(d).map((c) => ({ ...c, wrong: Math.exp(0.22 * gauss(random)) }));
  const trail: [number, number][] = [[s.x, s.z]];
  let path: [number, number][] = [];
  // The reader first looks around from where the plate reached it.
  let goal: [number, number] | null = kind === 'reader' ? [s.x, s.z] : null;
  let look = { yaw: s.yaw, pitch: 0.06 };
  let think = 0;
  let sweep = 0;
  let knew = -1;
  let familiar = 0;
  let up = 1;
  let lastYaw = s.yaw;
  let lastPitch = s.pitch;
  let turning = 0;
  let meters = 0;
  const help = new Help();
  let shape = 1;
  let warm = 0;
  let hinted = false;
  const patienceToKnow = 1.6 + 2.6 * random();
  // The lines lifted off the real buildings on their way to the glass, so everybody saw roughly where those stand. How
  // big they are drawn says roughly from how far away. Which side they were drawn from is the question.
  const mid = points.reduce((m, c) => [m[0]! + c.x / points.length, m[1]! + c.z / points.length], [0, 0]);
  const there = Math.hypot(mid[0]! - s.x, mid[1]! - s.z) * Math.exp(0.2 * gauss(random));
  const toward = Math.atan2(mid[0]! - s.x, -(mid[1]! - s.z)) + 0.15 * gauss(random);
  const subject: [number, number] = [s.x + there * Math.sin(toward), s.z - there * Math.cos(toward)];
  const away = Math.hypot(mid[0]! - d.eye.x, mid[1]! - d.eye.z) * Math.exp(0.25 * gauss(random));
  let climb = random() * 2 * Math.PI;
  let lastWarm = 0;
  const visited: [number, number][] = [];

  const walkTo = (x: number, z: number) => {
    goal = [x, z];
    path = way([s.x, s.z], goal);
  };
  const somewhere = (near: number, far: number) => {
    const a = random() * 2 * Math.PI;
    const r = near + (far - near) * random();
    walkTo(clamp(s.x + r * Math.sin(a), -215, 530), clamp(s.z - r * Math.cos(a), -285, 345));
  };
  /** The next side of the drawn buildings to look at them from: not yet tried, and not too far. */
  const otherSide = () => {
    let pick: [number, number] = [s.x, s.z];
    let score = -Infinity;
    for (let k = 0; k < 24; k++) {
      const a = random() * 2 * Math.PI;
      const r = away * Math.exp(0.25 * gauss(random));
      const x = clamp(subject[0] + r * Math.sin(a), -215, 530);
      const z = clamp(subject[1] - r * Math.cos(a), -285, 345);
      if (!world.collision.isFree(x, z, 0.7)) continue;
      const fresh = visited.reduce((m, [vx, vz]) => Math.min(m, Math.hypot(vx - x, vz - z)), 50);
      const v = fresh - 0.4 * Math.hypot(x - s.x, z - s.z) + 10 * random();
      if (v > score) {
        score = v;
        pick = [x, z];
      }
    }
    walkTo(...pick);
  };

  for (let t = 0; t < CAP; t += DT) {
    const eye = { x: s.x, y: s.y + EYE_HEIGHT, z: s.z };
    const near = Math.hypot(s.x - spec.pose.x, s.z - spec.pose.z) < 60;

    // ---------- the game's side ----------
    const tick = Math.round(t / DT);
    if (tick % 6 === 0) {
      shape = near || kind !== 'wanderer' ? bestAim(d, eye, 4).shape : 1;
    }
    warm += (warmth(shape, d.tolerance) - warm) * (1 - Math.exp(-5 * DT));
    help.step(DT, warm, spec.pose, spec.patience, s);
    const speed = Math.hypot(s.vx, s.vz);
    turning = lerp(turning, Math.hypot(wrapPi(s.yaw - lastYaw), s.pitch - lastPitch) / DT, 1 - Math.exp(-12 * DT));
    lastYaw = s.yaw;
    lastPitch = s.pitch;
    const cmd: PlayerCommand = emptyCommand(s.yaw, s.pitch);
    if (near && up > 0.8) {
      read(d, eye, s.yaw, s.pitch, reading);
      if (latch.update(DT, reading, d.tolerance, speed, turning)) return { seconds: t, meters, trail, knew, hinted };
    } else latch.reset();

    // ---------- the player's side ----------
    think -= DT;
    if (think <= 0) {
      think = 0.45 + 0.4 * random();
      if (kind === 'wanderer') {
        if (sweep <= 0 && !path.length) {
          if (goal) sweep = 6;
          goal = null;
          if (sweep <= 0) somewhere(20, 130);
        }
      } else if (kind === 'dowser') {
        if (warm < 0.03) {
          if (!path.length) somewhere(25, 130);
        } else {
          // Warmer: keep going. Colder: turn.
          if (warm < lastWarm + 0.002) climb += (0.6 + 1.6 * random()) * (random() < 0.5 ? -1 : 1);
          const r = lerp(7, 1.1, smooth(0.3, 0.95, warm));
          walkTo(s.x + r * Math.sin(climb), s.z - r * Math.cos(climb));
          const to = bestAim(d, eye, 5);
          look = { yaw: to.yaw, pitch: to.pitch };
          lastWarm = warm;
        }
      } else {
        // Which corners can be seen right now?
        const { r, u, f } = basis(s.yaw, s.pitch);
        const view: { c: Corner; bearing: number; up: number; dist: number }[] = [];
        for (const c of points) {
          const dx = c.x - eye.x;
          const dy = c.y - eye.y;
          const dz = c.z - eye.z;
          const fwd = dx * f[0] + dy * f[1] + dz * f[2];
          const right = dx * r[0] + dy * r[1] + dz * r[2];
          if (fwd <= 0 || Math.abs(right / fwd) > 1.1 || !canSee(seen, eye, c.x, c.y, c.z, 1.2)) continue;
          view.push({ c, bearing: Math.atan2(dx, -dz), up: Math.atan2(dy, Math.hypot(dx, dz)), dist: Math.hypot(dx, dz) });
        }
        // It looks familiar when enough of it is there, in roughly the right arrangement.
        const enough = view.length >= Math.max(4, points.length * 0.35);
        const alike = shape < 9 * DEG;
        familiar = clamp(familiar + (enough && alike ? 1 : -0.35) * 0.65, 0, patienceToKnow + 2);
        if (familiar > patienceToKnow && enough) {
          if (knew < 0) knew = t;
          // Move and turn so that the seen corners go to their drawn places. Everything measured is a bit wrong.
          const J: number[][] = [];
          const e: number[] = [];
          for (const { c, bearing, up: rise, dist } of view) {
            const drawn = { x: f[0] + c.a * r[0] + c.b * u[0], y: f[1] + c.a * r[1] + c.b * u[1], z: f[2] + c.a * r[2] + c.b * u[2] };
            const eb = wrapPi(bearing - Math.atan2(drawn.x, -drawn.z));
            const eu = rise - Math.atan2(drawn.y, Math.hypot(drawn.x, drawn.z));
            const blur = 0.45 * DEG + 0.07 * Math.hypot(eb, eu);
            const far = dist * c.wrong;
            const sb = Math.sin(bearing);
            const cb = Math.cos(bearing);
            // A step (x, z) turns the corner's bearing by -(cos, sin) / distance and lifts it by its height over distance squared.
            J.push([-cb / far, -sb / far, -1, 0], [(Math.sin(rise) * sb) / far, (-Math.sin(rise) * cb) / far, 0, -1]);
            e.push(-(eb + blur * gauss(random)), -(eu + blur * gauss(random)));
          }
          const A = Array.from({ length: 4 }, (_, i) => Array.from({ length: 4 }, (_, j) => J.reduce((q, row) => q + row[i]! * row[j]!, 0) + (i === j ? (i < 2 ? 2e-6 * J.length : 1e-3) : 0)));
          const y = Array.from({ length: 4 }, (_, i) => J.reduce((q, row, k) => q + row[i]! * e[k]!, 0));
          const [mx, mz, ty, tp] = solve(A, y) as [number, number, number, number];
          const l = Math.hypot(mx, mz);
          const step = Math.min(l * 0.7, 14) / (l || 1);
          if (random() < 0.06) somewhere(3, 8); // everybody misreads it now and then
          else walkTo(s.x + mx * step, s.z + mz * step);
          look = { yaw: s.yaw + clamp(ty, -0.8, 0.8), pitch: clamp(s.pitch + clamp(tp, -0.3, 0.3), -0.3, 0.5) };
        } else if (enough && alike) {
          // Something rings a bell: stop and keep looking at it.
          path = [];
          sweep = 0;
          look = { yaw: Math.atan2(view.reduce((q, v) => q + Math.sin(v.bearing), 0), view.reduce((q, v) => q + Math.cos(v.bearing), 0)), pitch: 0.1 };
        } else if (hints && help.strength > 0.45 && sweep <= 0 && (!path.length || !hinted)) {
          // The edge of the glass lights up on the side to go to.
          hinted = true;
          const lit = s.yaw + Math.atan2(help.x, help.y) + 0.2 * gauss(random);
          const dist = Math.hypot(spec.pose.x - s.x, spec.pose.z - s.z);
          // While the glass stays dark the place is far: run a good piece, then look again.
          const leg = warm < 0.04 ? 16 + 14 * random() : 5 + 6 * random();
          if (dist > 9) walkTo(s.x + leg * Math.sin(lit), s.z - leg * Math.cos(lit));
          // Close by the light swings around quickly, so everybody slows down.
          else if (dist > 1.8) walkTo(s.x + 0.7 * dist * Math.sin(lit), s.z - 0.7 * dist * Math.cos(lit));
          else look = { yaw: lit, pitch: 0.08 };
          if (dist < 9) sweep = 0;
        } else if (sweep <= 0 && !path.length) {
          if (goal) {
            visited.push([s.x, s.z]);
            sweep = 3.4;
            goal = null;
          } else {
            otherSide();
          }
        }
      }
    }

    // Walk along the way.
    while (path.length && Math.hypot(path[0]![0] - s.x, path[0]![1] - s.z) < (path.length > 1 ? 1 : 0.18)) path.shift();
    const knows = kind === 'reader' && familiar > patienceToKnow;
    if (path.length) {
      const [px, pz] = path[0]!;
      const left = Math.hypot(px - s.x, pz - s.z);
      const go = Math.atan2(px - s.x, -(pz - s.z));
      const total = path.reduce((q, p, i) => q + (i ? Math.hypot(p[0] - path[i - 1]![0], p[1] - path[i - 1]![1]) : 0), left);
      const facing = knows || (kind === 'dowser' && warm >= 0.03);
      if (!facing) look = { yaw: go, pitch: 0.06 };
      const rel = wrapPi(go - s.yaw);
      const push = clamp(left / 0.8, 0.2, 1);
      cmd.moveX = Math.sin(rel) * push;
      cmd.moveZ = Math.cos(rel) * push;
      cmd.run = total > 14 && Math.cos(rel) > 0.5;
    } else if (sweep > 0) {
      sweep -= DT;
      look = { yaw: s.yaw + 1.2, pitch: 0.07 };
    }
    // Heads turn at most so fast.
    const most = (sweep > 0 && !path.length ? (kind === 'wanderer' ? 60 : 115) : 170) * DEG * DT;
    cmd.yaw = s.yaw + clamp(wrapPi(look.yaw - s.yaw) * 0.16, -most, most);
    cmd.pitch = s.pitch + clamp((look.pitch - s.pitch) * 0.16, -most * 0.5, most * 0.5);
    up += ((cmd.run && speed > 3 ? 0.3 : 1) - up) * (1 - Math.exp(-6.5 * DT));
    if (!cmd.run) {
      const pace = lerp(1, 0.5, smooth(0.7, 0.96, warm));
      cmd.moveX *= pace;
      cmd.moveZ *= pace;
    }
    const x = s.x;
    const z = s.z;
    stepPlayer(s, cmd, world, DT);
    meters += Math.hypot(s.x - x, s.z - z);
    if (tick % 20 === 0) trail.push([s.x, s.z]);
  }
  return { seconds: Infinity, meters, trail, knew, hinted };
}

const time = (v: number) => (Number.isFinite(v) ? `${Math.floor(Math.round(v) / 60)}:${String(Math.round(v) % 60).padStart(2, '0')}` : '>30:00');
const pick = (list: number[], q: number) => [...list].sort((a, b) => a - b)[Math.min(list.length - 1, Math.floor(q * list.length))]!;

let at = { x: -22, z: 56, yaw: 20 * DEG };
const sum = { reader: 0, slow: 0 };
const marks: Mark[] = [{ x: at.x, z: at.z, label: 'start', color: '#8f8' }];
const trails: { pts: [number, number][]; color: string }[] = [];
console.log(`${RUNS} runs each, cap 30 minutes. Times are from the plate landing in the hand to the click.\n`);
console.log('plate     from    reader: median   slowest tenth   knew it after   needed the hint   walked | without the light: median  found |  dowser: median  found | wanderer: median  found');
for (const spec of PLATES) {
  const skip = spec.without ?? [];
  const d = drawingFor(spec, render(world, skip.length ? campusSoup(world, (id) => skip.includes(id)) : soup, spec.pose, 1000));
  const run = (kind: Kind, n: number, light = true) => Array.from({ length: n }, (_, i) => play(kind, spec, d, walls, at, 1000 * i + 17, light));
  const reader = run('reader', RUNS);
  const dark = run('reader', Math.min(RUNS, 12), false);
  const dowser = run('dowser', Math.min(RUNS, 12));
  const wanderer = run('wanderer', Math.min(RUNS, 12));
  const r = reader.map((k) => k.seconds);
  const found = (l: Result[]) => `${l.filter((k) => Number.isFinite(k.seconds)).length}/${l.length}`;
  console.log(
    `${spec.id.padEnd(8)} ${Math.hypot(at.x - spec.pose.x, at.z - spec.pose.z).toFixed(0).padStart(4)} m    ${time(pick(r, 0.5)).padStart(13)} ${time(pick(r, 0.9)).padStart(15)} ${time(pick(reader.map((k) => (k.knew < 0 ? Infinity : k.knew)), 0.5)).padStart(15)} ${`${reader.filter((k) => k.hinted).length}/${RUNS}`.padStart(17)} ${pick(reader.map((k) => k.meters), 0.5).toFixed(0).padStart(6)} m | ${time(pick(dark.map((k) => k.seconds), 0.5)).padStart(25)} ${found(dark).padStart(6)} |  ${time(pick(dowser.map((k) => k.seconds), 0.5)).padStart(14)} ${found(dowser).padStart(6)} | ${time(pick(wanderer.map((k) => k.seconds), 0.5)).padStart(16)} ${found(wanderer).padStart(6)}`,
  );
  sum.reader += pick(r, 0.5);
  sum.slow += pick(r, 0.9);
  marks.push({ x: spec.pose.x, z: spec.pose.z, yaw: spec.pose.yaw, label: `${marks.length} ${spec.id}` });
  const middle = [...reader].sort((a, b) => a.seconds - b.seconds)[Math.floor(RUNS / 2)]!;
  trails.push({ pts: wanderer[0]!.trail.slice(0, 1500), color: '#c0564a55' }, { pts: middle.trail, color: '#ffd45a' });
  at = { x: spec.pose.x, z: spec.pose.z, yaw: spec.pose.yaw };
}
console.log(`\nAll six, reader: median ${time(sum.reader)}, slowest tenth of every plate added up ${time(sum.slow)} (searching only).`);
await plan(`${out}/bots_trails.png`, world, marks, { x0: -230, x1: 540, z0: -300, z1: 360 }, 1.8, trails);
