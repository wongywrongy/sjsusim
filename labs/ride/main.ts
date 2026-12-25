/**
 * The bike on the real campus, with the real ground and light. Open it and ride, or let a script ride:
 *
 *   /labs/ride/                                     you at the keys, the bike stands beside the start point
 *   /labs/ride/?play=1&route=seventh                the scripted run along the 7th Street paseo, live. Any script of
 *                                                   take.ts works; add cam=chase to watch from behind
 *   /labs/ride/?route=carlos&from=80&strip=12       the same run as a sheet of still frames, exactly 1/60 s per step
 *   &with=nature,light                              which other tracks run (this is the default; also: grass, stream, backdrop)
 *
 * For tools/qa/shots.mjs every still is one query, and moving to the next one needs no page load. What a take measured
 * (jitter of the picture, wheels against the ground, budget with and without the bike) is in `window.__stats.ride`.
 */
import { type PerspectiveCamera, Vector3 } from 'three';
import type { GameSystem, PathFeature } from '../../shared/types';
import type { SystemEntry } from '../../src/app/compose';
import { startApp } from '../../src/app/start';
import { systems as defaults } from '../../src/app/systems';
import { createRideSystem, isRiding, rideSpeed } from '../../src/ride';
import { createPanel } from './panel';
import { CAMERAS, type CameraName, type Shot, type Take, readTake } from './take';

const DEG = Math.PI / 180;
const query = Object.fromEntries(new URLSearchParams(location.search)) as Shot;
const wanted = new Set((query.with ?? 'nature,light').split(',').filter(Boolean));

// ---------- the clock of the game, held still for stills ----------
// The app asks for its next frame with a function `tick(now)`. While `held`, that frame waits until `advance` runs it
// with a time of our choosing. Everything else on the page keeps the browser's clock; the screenshot tool has a `tick`
// of its own, so the app's is remembered by identity.

const realFrame = window.requestAnimationFrame.bind(window);
let appTick: FrameRequestCallback | null = null;
let held = false;
let waiting: FrameRequestCallback | null = null;
let arrived: (() => void) | null = null;
let now = 0;
window.requestAnimationFrame = (callback) => {
  if (!appTick && callback.name === 'tick' && callback.length === 1) appTick = callback;
  if (callback !== appTick) return realFrame(callback);
  if (held) {
    waiting = callback;
    arrived?.();
    return 0;
  }
  return realFrame((t) => {
    if (held) {
      waiting = callback;
      arrived?.();
      return;
    }
    now = t;
    callback(t);
  });
};
const hold = () =>
  new Promise<void>((done, fail) => {
    held = true;
    if (waiting) return done();
    const late = setTimeout(() => fail(new Error('[ride lab] the app never asked for a frame')), 5000);
    arrived = () => {
      arrived = null;
      clearTimeout(late);
      done();
    };
  });
function release(): void {
  held = false;
  const next = waiting;
  waiting = null;
  if (next) window.requestAnimationFrame(next);
}
function advance(dt: number): void {
  const next = waiting!;
  waiting = null;
  now += dt * 1000;
  next(now);
}

// ---------- the systems ----------

const ride = createRideSystem();

/** Looks at the bike from outside. Runs right after the ride, so everything behind it sees this camera. */
let outside: CameraName = 'first';
const at = new Vector3();
const onlooker: GameSystem = {
  id: 'ride-lab-camera',
  init() {},
  update(_dt, ctx) {
    ride.firstPerson = outside === 'first';
    const pose = ride.pose;
    if (outside === 'first' || !pose) return;
    const { from, to } = CAMERAS[outside];
    const place = (p: readonly number[], out: Vector3) => {
      const [side, up, ahead] = p as [number, number, number];
      const sin = Math.sin(pose.heading);
      const cos = Math.cos(pose.heading);
      return out.set(pose.x + cos * side + sin * ahead, (pose.rearY + pose.frontY) / 2 + up, pose.z + sin * side - cos * ahead);
    };
    const camera = ctx.camera as PerspectiveCamera;
    place(from, camera.position);
    camera.position.y = Math.max(camera.position.y, ctx.groundAt(camera.position.x, camera.position.z) + 0.15);
    camera.up.set(0, 1, 0);
    if (outside === 'top') camera.up.set(Math.sin(pose.heading), 0, -Math.cos(pose.heading));
    camera.lookAt(place(to, at));
    camera.updateMatrixWorld();
  },
};

const replace: Record<string, SystemEntry | null> = {};
const add: SystemEntry[] = [];
if (wanted.has('light')) replace['light-placeholder'] = async () => (await import('../../src/light')).createLight();
if (wanted.has('nature')) replace['terrain-placeholder'] = async () => (await import('../../src/nature')).createNatureSystem({ ground: { ownGroundAt: true }, grass: wanted.has('grass') ? undefined : false });
if (wanted.has('backdrop')) add.push(async () => (await import('../../src/backdrop')).createBackdropSystem());
if (wanted.has('stream')) {
  replace['buildings-placeholder'] = async () => (await import('../../src/stream')).createStreamSystem();
  replace.models = null;
}
const game = await startApp({ systems: [ride, onlooker, ...defaults], replace, add });
const { ctx, controller } = game;
const paths = ctx.assets.has('data/paths.json') ? await ctx.assets.json<PathFeature[]>('data/paths.json') : [];
if (query.sway !== undefined) ride.setSway(Number(query.sway));

// ---------- running a take ----------

/** What is being loaded, by the code that asked for it, for a view that does not settle. */
const loads = new Map<Promise<unknown>, string>();
const track = ctx.track.bind(ctx);
ctx.track = (load) => {
  loads.set(load, new Error().stack?.split('\n').slice(2, 5).map((l) => l.trim().replace(/\(?http:\/\/[^/]+/, '')).join(' < ') ?? '');
  const done = () => void loads.delete(load);
  load.then(done, done);
  return track(load);
};

const poll = controller.input.poll.bind(controller.input);
let taking = false;
const appBusy = game.busy;
game.busy = () => taking || appBusy();

/** Give the keys to a script. Its clock is the simulation's own, so a slow frame changes nothing. */
function script(take: Take): void {
  const t0 = controller.state.tick;
  const toggles = [...take.toggles];
  let asked = Number.NaN;
  controller.input.poll = () => {
    const t = (controller.state.tick - t0) / 60;
    while (toggles.length && t >= toggles[0]! - 1e-6) {
      toggles.shift();
      ride.toggle();
    }
    const cmd = take.command(controller.state, t);
    // Steering with A and D turns the view as well. A script by hand moves the mouse from there.
    const yaw = take.byHand && !Number.isNaN(asked) ? controller.input.yaw + cmd.yaw - asked : cmd.yaw;
    asked = cmd.yaw;
    controller.input.setView(yaw, cmd.pitch);
    return { ...cmd, yaw };
  };
}

async function place(take: Take, hours: string): Promise<void> {
  const { x, z, yaw } = take.start;
  controller.input.poll = poll;
  outside = 'first';
  await game.goto(`pos=${x},${z}&look=${yaw / DEG},0&time=${hours}`);
}

function setOff(take: Take): void {
  const s = controller.state;
  const { yaw, speed, riding } = take.start;
  s.vx = Math.sin(yaw) * speed;
  s.vz = -Math.cos(yaw) * speed;
  outside = take.camera;
  script(take);
  if (riding) ride.toggle();
}

const sheet = document.createElement('canvas');
Object.assign(sheet.style, { position: 'fixed', inset: '0', width: '100%', height: '100%', zIndex: '50', display: 'none' });
document.body.append(sheet);

/** What the picture did from frame to frame, to put numbers on "smooth". */
interface FrameRecord {
  /** Eye, and compass yaw, pitch and roll in degrees. */
  eye: [number, number, number];
  look: [number, number, number];
  fov: number;
  speed: number;
  /** Lowest point of each tire above the ground that is drawn, m. */
  gap: [number, number] | null;
}

function record(): FrameRecord {
  const c = ctx.camera as PerspectiveCamera;
  const p = ride.pose;
  const s = controller.state;
  const sin = p ? Math.sin(p.heading) : 0;
  const cos = p ? -Math.cos(p.heading) : 0;
  return {
    eye: [c.position.x, c.position.y, c.position.z],
    look: [-c.rotation.y / DEG, c.rotation.x / DEG, -c.rotation.z / DEG],
    fov: c.fov,
    speed: isRiding(s) ? rideSpeed(s) : Math.hypot(s.vx, s.vz),
    gap: p ? [p.rearY - ctx.groundAt(p.x, p.z), p.frontY - ctx.groundAt(p.x + sin * 1.08, p.z + cos * 1.08)] : null,
  };
}

/** Empty frames until nothing is loading any more: the app only counts itself as settled while its frames run. */
async function settle(limit: number): Promise<number> {
  const t0 = performance.now();
  while (appBusy() && performance.now() - t0 < limit) {
    await new Promise((r) => setTimeout(r, 20));
    advance(0);
  }
  return Math.round(performance.now() - t0);
}

const render = ctx.renderer.render.bind(ctx.renderer);
const skip = () => {};

/** Run a take on a clock of its own and leave its picture, or its sheet of pictures, on the screen. */
async function still(q: Shot): Promise<void> {
  taking = true;
  try {
    release();
    sheet.style.display = 'none';
    ctx.renderer.render = render;
    if (q.sway !== undefined) ride.setSway(Number(q.sway));
    if (!q.route && !q.at) {
      // The plain page: where the game starts.
      controller.input.poll = poll;
      outside = (q.cam ?? 'first') as CameraName;
      const { pos, look, time } = q;
      await game.goto(Object.entries({ pos, look, time }).filter(([, v]) => v !== undefined).map(([k, v]) => `${k}=${v}`).join('&'));
      return;
    }
    const take = readTake(q, paths);
    await place(take, q.time ?? '13');
    await hold();
    setOff(take);
    const frames: FrameRecord[] = [];
    const lead = Math.round(take.lead * 60);
    ctx.renderer.render = skip; // only the last second is drawn: shadows and exposure need a few frames to settle
    for (let i = 0; i < lead; i++) {
      if (lead - i <= 8) ctx.renderer.render = render;
      advance(1 / 60);
    }
    ctx.renderer.render = render;
    // Whatever the ride brought into view may still be loading.
    const waited = await settle(8000);
    frames.push(record());
    const n = take.strip;
    if (n > 1) {
      const rows = Math.ceil(n / take.cols);
      sheet.width = innerWidth;
      sheet.height = innerHeight;
      const g = sheet.getContext('2d')!;
      g.fillStyle = '#111';
      g.fillRect(0, 0, sheet.width, sheet.height);
      const w = Math.floor(sheet.width / take.cols);
      const h = Math.floor(sheet.height / rows);
      const source = ctx.renderer.domElement;
      const scale = Math.min(w / source.width, h / source.height);
      for (let i = 0; i < n; i++) {
        for (let k = 0; k < (i === 0 ? 1 : take.every); k++) {
          ctx.renderer.render = k === (i === 0 ? 1 : take.every) - 1 ? render : skip;
          advance(1 / 60);
          frames.push(record());
        }
        const x = (i % take.cols) * w;
        const y = Math.floor(i / take.cols) * h;
        g.drawImage(source, x + 1, y + 1, source.width * scale - 2, source.height * scale - 2);
        const s = controller.state;
        const label = `${(take.lead + (i * take.every) / 60).toFixed(2)} s  ${s.mode} ${frames.at(-1)!.speed.toFixed(1)} m/s`;
        g.font = '13px system-ui';
        g.fillStyle = 'rgba(0,0,0,0.6)';
        g.fillRect(x + 4, y + 4, g.measureText(label).width + 10, 19);
        g.fillStyle = '#fff';
        g.fillText(label, x + 9, y + 18);
      }
      sheet.style.display = 'block';
    }
    ctx.renderer.render = render;
    const cost = bikeCost();
    Object.assign(window.__stats, { ride: { cost, ...measure(frames), waited, waitedAfter: await settle(8000), stillBusy: appBusy(), loads: [...loads.values()] } });
  } finally {
    taking = false;
  }
}

/** Draw calls and triangles of the bike and its marks in this picture, shadows and all: the same frame without and with it. */
function bikeCost(): { calls: number; triangles: number } {
  const mine = ctx.scene.children.filter((o) => o.name.startsWith('ride:'));
  const count = () => (advance(0), { calls: Number(window.__stats.calls), triangles: Number(window.__stats.triangles) });
  ctx.renderer.render = (scene, camera) => {
    const shown = mine.map((o) => o.visible);
    for (const o of mine) o.visible = false;
    render(scene, camera);
    mine.forEach((o, i) => (o.visible = shown[i]!));
  };
  const without = count();
  ctx.renderer.render = render;
  const all = count();
  return { calls: all.calls - without.calls, triangles: all.triangles - without.triangles };
}

function measure(frames: FrameRecord[]): Record<string, unknown> {
  // Jitter: how much the change from one frame to the next itself changes. A steady ride has none.
  let turn = 0;
  let step = 0;
  for (let i = 2; i < frames.length; i++) {
    const [a, b, c] = [frames[i - 2]!, frames[i - 1]!, frames[i]!];
    for (let k = 0; k < 3; k++) {
      const wrap = (d: number) => ((d + 540) % 360) - 180;
      turn = Math.max(turn, Math.abs(wrap(c.look[k]! - b.look[k]!) - wrap(b.look[k]! - a.look[k]!)));
      step = Math.max(step, Math.abs(c.eye[k]! - 2 * b.eye[k]! + a.eye[k]!));
    }
  }
  const last = frames.at(-1)!;
  return { mode: controller.state.mode, frames: frames.length, jitterDeg: +turn.toFixed(4), jitterM: +step.toFixed(5), gaps: last.gap?.map((g) => +g.toFixed(4)) ?? null, speed: +last.speed.toFixed(2), fov: +last.fov.toFixed(2), eyeAboveGround: +(last.eye[1] - ctx.groundAt(last.eye[0], last.eye[2])).toFixed(3) };
}

/** The same script in real time, for people. */
async function play(q: Shot): Promise<void> {
  const take = readTake(q, paths);
  await place(take, q.time ?? '13');
  setOff(take);
}

const toShot = (text: string) => Object.fromEntries(new URLSearchParams(text)) as Shot;
Object.assign(window, { __ride: ride, __view: (text: string) => still(toShot(text)) });
createPanel({ game, ride, play: (text) => void play(toShot(text)), stop: () => { controller.input.poll = poll; outside = 'first'; } });

if (query.play) await play(query);
else if (query.route || query.at || query.cam) await still(query);
