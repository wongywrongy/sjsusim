/**
 * The test page of Dusk Run: the whole game as it runs at /, with src/game in the place it asks for.
 *
 *   /labs/game-dusk-run/                          play it
 *   /labs/game-dusk-run/?bot=good                 watch a test rider: good, lazy, newcomer, walker or wander, &seed=2
 *
 * Pictures, in the URL or through window.__view(query) (tools/qa/shots.mjs does both). A test rider plays up to a moment
 * at once, the last seconds run live in the game, then everything stands still:
 *
 *   ?bot=good&t=60         t = seconds into the run
 *   ?bot=good&until=join:3   or lamp:9, out, relight, call, finish       &after=1.5 seconds later
 *   &live=4                live seconds before the moment (default 2.5)   &look=yaw,pitch   turns the head at the end
 *   &goal=1                looks at Tower Hall at the end
 *
 * Anything else in the query is a view like everywhere (pos, look, time).
 */
import type { DataTexture, Mesh } from 'three';
import type { GameSystem } from '../../shared/types';
import type { AppContext } from '../../src/app/context';
import { startApp } from '../../src/app/start';
import { systems as defaults } from '../../src/app/systems';
import { createGameSystem } from '../../src/game';
import { type Field, buildField, hop } from '../../src/game/field';
import { type GameState, createGame, stepGame } from '../../src/game/game';
import type { CampusFiles } from '../../src/game/static';
import { LampWays, type Plan, planLine } from '../../src/game/testing/planner';
import { ME, type Rider, type RiderId, Saddle, bodyOf, createRider } from '../../src/game/testing/riders';
import { LEVELS } from '../../src/light/options';
import { PROPS_INDEX } from '../../src/nature/furniture/fixed';
import { U, lcU, samplers } from '../../src/light/uniforms';
import { type PlayerWorld, stepPlayer } from '../../src/player/sim';
import { FIXED_DT, PLAYER, type PlayerState, createPlayerState, wrapAngle } from '../../src/player/state';
import { setSurfaces } from '../../src/ride/physics';
import { buildSurfaceMap } from '../../src/ride/surface';
import { switchVehicle } from '../../src/ride/vehicle';

const dusk = createGameSystem();
/** Seed when none is given: the good rider's steadiest try. */
const TRY = 3;
/** Pictures: the show stands still. */
let still = false;
/** Keeps a live test rider on the bike. */
let saddle: Saddle | null = null;
const held: GameSystem = {
  id: 'game',
  init: (ctx) => dusk.init(ctx),
  step(dt, ctx) {
    if (still) return;
    if (dusk.state.phase === 'run') saddle?.keep(controller.state, (ctx as AppContext).world);
    dusk.step!(dt, ctx);
  },
  update: (dt, ctx) => dusk.update!(still ? 0 : dt, ctx),
};

const systems = [...defaults];
systems.splice(1, 0, held);
const app = await startApp({ systems });
const { controller } = app;
const ctx = app.ctx as AppContext;
const poll = controller.input.poll.bind(controller.input);

// ---------- test riders ----------

let kit: Promise<{ field: Field; ways: LampWays; plan: Plan; world: PlayerWorld }> | null = null;
/** The field with its walks and walls, which the game itself does not keep. */
const tools = () =>
  (kit ??= (async () => {
    const get = <T>(n: string) => ctx.assets.json<T>(`data/${n}.json`);
    const [props, structures, paths, points, areas, trees, walk, survey] = await Promise.all([
      get<CampusFiles['props']>('props'), get<CampusFiles['structures']>('structures'), get<CampusFiles['paths']>('paths'), get<CampusFiles['points']>('points'), get<CampusFiles['areas']>('areas'),
      get<CampusFiles['trees']>('trees'), get<CampusFiles['walk']>('nav/walk'), ctx.assets.json<CampusFiles['survey']>(PROPS_INDEX).catch(() => null),
    ]);
    const ground = ctx.world.heightfield.heightAt;
    const field = buildField({ buildings: ctx.world.manifest.buildings, props, structures, paths, points, areas, trees, walk, survey, standing: ctx.world.plants.standing }, { groundAt: ground, bounds: ctx.world.bounds }, undefined, LEVELS[ctx.quality].cell);
    const world: PlayerWorld = { groundAt: ground, collision: field.collision, bounds: ctx.world.bounds };
    setSurfaces(world, buildSurfaceMap(paths, areas));
    return { field, ways: new LampWays(field, hop(PLAYER.walkSpeed)), plan: planLine(field), world };
  })());

interface Take {
  rider: Rider;
  state: GameState;
  body: PlayerState;
}

/** Play without pictures until `stop` says so. */
async function rehearse(id: RiderId, seed: number, stop: (g: GameState) => boolean): Promise<{ at: number; tape: (seconds: number) => Take }> {
  const { field, ways, plan, world } = await tools();
  const run = (until: (g: GameState) => boolean): Take => {
    const [x, z] = field.lamps[field.home]!.pass;
    const next = plan.line[1]!;
    const body = createPlayerState({ x, z, y: world.groundAt(x, z), yaw: Math.atan2(next[0] - x, -(next[1] - z)) });
    if (id !== 'walker') switchVehicle(body, world, 'ride');
    const state = createGame();
    stepGame(state, { [ME]: bodyOf(body) }, { [ME]: 'take' }, field, 13.5, FIXED_DT);
    const rider = createRider(id, field, ways, seed, id === 'good' ? plan : undefined);
    const seat = id === 'walker' ? null : new Saddle();
    for (let i = 0; i < 60 * 900 && state.phase === 'run' && !until(state); i++) {
      stepPlayer(body, rider.command(body, state.run!, FIXED_DT), world, FIXED_DT);
      seat?.keep(body, world);
      stepGame(state, { [ME]: bodyOf(body) }, {}, field, 19.4, FIXED_DT);
    }
    return { rider, state, body };
  };
  const at = run(stop).state.run!.time;
  return { at, tape: (seconds) => run((g) => g.run!.time >= seconds) };
}

/** The rider's hands on the real controls. */
function drive(rider: Rider | null): void {
  let last = controller.state.yaw;
  saddle = rider && rider.id !== 'walker' ? new Saddle() : null;
  controller.input.poll = rider
    ? (dt) => {
        if (dusk.state.phase !== 'run' || !dusk.state.run) return poll(dt);
        const cmd = rider.command(controller.state, dusk.state.run, dt);
        // Heads turn slower than plans change.
        last = wrapAngle(last + Math.max(-3.5 * dt, Math.min(3.5 * dt, wrapAngle(cmd.yaw - last))));
        controller.input.setView(last, -0.05);
        return cmd;
      }
    : poll;
}

function put(take: Take): void {
  const s = take.body;
  controller.teleport(s.x, s.z);
  Object.assign(controller.state, structuredClone(s), { y: controller.state.y });
  controller.setView(s.yaw, -0.05);
  dusk.load(take.state);
}

const seconds = (n: number) =>
  new Promise<void>((resolve) => {
    const from = performance.now();
    const look = () => (performance.now() - from >= n * 1000 ? resolve() : void requestAnimationFrame(look));
    look();
  });

const MOMENTS: Record<string, (g: GameState, n: number) => boolean> = {
  lamp: (g, n) => Object.keys(g.run!.lamps).length > n,
  join: (g, n) => g.run!.joined >= n,
  out: (g) => g.run!.carriers[ME]!.lost > 0,
  relight: (g, n) => g.run!.lines > (n || 1),
  call: (g) => g.run!.called,
  finish: (g) => g.run!.done >= 0,
};

/** The strongest lamps near the player as the shaders have them, for a glow nobody can explain. */
function around(): unknown {
  const t = samplers.lcLamp.value as DataTexture;
  const at = ctx.scene.getObjectByName('light:lamp-glow') as Mesh | undefined;
  const n = at?.geometry.getAttribute('lamp')?.count ?? 0;
  const from = lcU[U.LAMPS2 * 4 + 1]! * t.image.width * 4;
  const { x, y, z } = controller.state;
  const d = t.image.data as Float32Array;
  return {
    me: [x, y, z, controller.state.yaw],
    lamps: Array.from({ length: n }, (_, i) => Array.from(d.subarray(from + i * 8, from + i * 8 + 8), (v) => Math.round(v * 10) / 10))
      .filter((l) => Math.hypot(l[0]! - x, l[2]! - z) < 22)
      .slice(0, 14),
  };
}

/** What the game itself draws right now: calls and triangles. */
function ownCost(): { calls: number; triangles: number } {
  const sum = { calls: 0, triangles: 0 };
  ctx.scene.traverseVisible((o) => {
    const m = o as Mesh & { count?: number };
    if (!m.isMesh || !m.name.startsWith('game:')) return;
    const g = m.geometry as Mesh['geometry'] & { instanceCount?: number };
    const n = Math.min(g.drawRange.count, g.index?.count ?? g.getAttribute('position').count) / 3;
    sum.calls++;
    sum.triangles += Math.round(n * (m.count ?? (Number.isFinite(g.instanceCount) ? g.instanceCount! : 1)));
  });
  return sum;
}

const goto = app.goto;
async function view(query: string): Promise<void> {
  const q = new URLSearchParams(query.replace(/^\?/, ''));
  still = false;
  drive(null);
  if (!q.has('bot')) {
    dusk.load(createGame());
    return goto(query);
  }
  const [what = '', n = '0'] = (q.get('until') ?? '').split(':');
  const t = Number(q.get('t') ?? 0);
  const tape = await rehearse(q.get('bot') as RiderId, Number(q.get('seed') ?? TRY), (g) => (what ? MOMENTS[what]!(g, Number(n)) : g.run!.time >= t));
  const live = Math.min(tape.at, Number(q.get('live') ?? 2.5));
  const take = tape.tape(tape.at - live);
  put(take);
  drive(take.rider);
  await seconds(live + Number(q.get('after') ?? 0));
  drive(null);
  still = true;
  const [yaw, pitch] = (q.get('look') ?? '').split(',').map(Number);
  if (q.has('look')) controller.setView((yaw! * Math.PI) / 180, ((pitch ?? 0) * Math.PI) / 180);
  if (q.has('goal')) controller.setView(Math.atan2(dusk.field!.goal.top[0] - controller.state.x, controller.state.z - dusk.field!.goal.top[2]), ((pitch ?? 6) * Math.PI) / 180);
  Object.assign(controller.state, { vx: 0, vz: 0 });
  if (q.has('why')) console.warn(`[lab] ${JSON.stringify(around())}`);
  window.__stats.dusk = { switchable: dusk.switchable, phase: dusk.state.phase, time: dusk.state.run?.time, light: dusk.state.run?.carriers[ME]?.light, own: ownCost(), lines: dusk.state.run?.lines, joined: dusk.state.run?.joined, lamps: dusk.field?.lamps.length };
  await seconds(0.15);
}
window.__view = view;
(window as unknown as { __dusk: typeof dusk }).__dusk = dusk;

const url = new URLSearchParams(location.search);
if (url.has('t') || url.has('until')) {
  window.__ready = false;
  await view(location.search);
  window.__ready = true;
} else if (url.has('bot')) {
  const { tape } = await rehearse(url.get('bot') as RiderId, Number(url.get('seed') ?? TRY), () => true);
  const take = tape(0);
  put(take);
  drive(take.rider);
}
