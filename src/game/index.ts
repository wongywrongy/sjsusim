/**
 * Dusk Run, the game of version 1: take the light from the lamp on Tower Lawn, carry it through a dark campus, and every
 * lamp you pass burns again.
 *
 * One line for src/app/systems.ts. It goes right after `ride` in the list, so that the light and the streaming see the
 * camera of the finale; `background`, because walking does not wait for it:
 *
 *   const game = createSlot({ id: 'game', name: 'game', background: true, load: async () => (await import('../game')).createGameSystem() });
 *
 * What a run is and when it begins and ends is plain data that changes in step() (game.ts, rules.ts), on lamps and
 * walls taken from the map (field.ts). This file joins it to the player, the menus, the sounds and the pictures (view/).
 */
import { Vector3 } from 'three';
import type { GameContext, GameSystem } from '../../shared/types';
import type { AppContext } from '../app/context';
import { sound } from '../audio';
import { switchVehicle } from '../ride/vehicle';
import { LEVELS } from '../light/options';
import { PROPS_INDEX } from '../nature/furniture/fixed';
import { hud } from '../ui/hud';
import { save } from '../ui/save';
import { settings } from '../ui/settings';
import { type FieldData, distToRings } from './field';
import type { FieldAnswer, FieldRequest } from './field.worker';
import { type GameEvent, type GameState, type Wish, clockText, createGame, hourOf, offer, readBest, stepGame } from './game';
import type { Body } from './rules';
import { Finale } from './view/finale';
import { clock, smooth } from './view/glow';
import { Lamps } from './view/lamps';
import { Flame, Shaft, Sparks } from './view/lights';
import { Thread } from './view/thread';

export type { FieldData } from './field';
export { GAME, type GameEvent, type GameState, type Wish } from './game';

/** Under this name in the save file. */
const SAVE = 'dusk-run';
/** The player of this screen. Others join `run.carriers` under ids of their own. */
const ME = 'me';
const LABELS: Record<Wish, string> = { take: 'Take the light', back: 'Put the light back', 'let-go': 'Let it go' };
/** The last lamps come up this fast from Tower Hall, m/s. */
const WAVE = 88;

export interface DuskRunSystem extends GameSystem {
  readonly field: FieldData | null;
  /** Plain data: JSON.parse(JSON.stringify(state)) goes on where it was. */
  readonly state: GameState;
  /** Go on from a state: a save, a server, a lab. */
  load(state: GameState): void;
  wish(wish: Wish): void;
  /** False if the light's lamps could not be switched one by one: the campus then stays lit during a run. */
  readonly switchable: boolean;
  /** The end is being shown from above. */
  readonly flying: boolean;
}

let current: DuskRunSystem | null = null;
/** The running game, or null: for whoever wants to read along (hands, voices, sounds). */
export const currentGame = (): DuskRunSystem | null => current;

async function loadField(app: AppContext): Promise<FieldData> {
  const at = (path: string): string | null => (app.assets.has(path) ? new URL(app.assets.url(path), location.href).href : null);
  const request: FieldRequest = {
    files: {
      manifest: at('data/manifest.json'), terrain: at('data/terrain.json'), terrainBin: at('data/terrain16.bin') ?? at('data/terrain.bin'), props: at('data/props.json'), structures: at('data/structures.json'),
      paths: at('data/paths.json'), points: at('data/points.json'), areas: at('data/areas.json'), trees: at('data/trees.json'), walk: at('data/nav/walk.json'), survey: at(PROPS_INDEX),
    },
    standing: app.world.plants.standing,
    bounds: { ...app.world.bounds },
    cell: LEVELS[app.quality].cell,
  };
  try {
    return await new Promise<FieldData>((resolve, reject) => {
      const worker = new Worker(new URL('./field.worker.ts', import.meta.url), { type: 'module' });
      worker.onmessage = (e: MessageEvent<FieldAnswer>) => {
        worker.terminate();
        if ('field' in e.data) resolve(e.data.field);
        else reject(new Error(e.data.error));
      };
      worker.onerror = (e) => {
        worker.terminate();
        reject(new Error(e.message || 'the worker did not start'));
      };
      worker.postMessage(request);
    });
  } catch (e) {
    console.warn(`[game] no worker (${(e as Error).message}); working the field out here.`);
    return (await import('./field.worker')).makeField(request);
  }
}

export function createGameSystem(): DuskRunSystem {
  let app: AppContext;
  let field: FieldData | null = null;
  let state = createGame();
  let wishes: Record<string, Wish> = {};
  let index = new Map<string, number>();

  let lamps: Lamps | null = null;
  let thread: Thread;
  let flame: Flame;
  let sparks: Sparks;
  let shaft: Shaft;
  const finale = new Finale();
  const tower = new Vector3();
  /** Clock at which the lamps go back to the light, once the last wave is through. */
  let handBack = Infinity;
  let shaftTo = 0;
  let ticked = 0;
  let result = '';
  /** The keys were taken from the player for the flight. */
  let held = false;
  let turned = false;

  let offered: string | null = null;
  let unoffer: (() => void) | null = null;
  /** The goal, in a line that stays on screen during a run. */
  let task = '';
  let untask: (() => void) | null = null;

  const body = (): Body => {
    const s = app.controller!.state;
    return { x: s.x, z: s.z, speed: Math.hypot(s.vx, s.vz) };
  };

  // ---------- menus ----------

  function show(id: string | null, label = '', use?: () => void): void {
    if (id === offered) return;
    unoffer?.();
    unoffer = id ? hud.prompt({ id: `dusk-run:${id}`, label }, use) : null;
    offered = id;
  }

  function goal(text: string): void {
    if (text === task) return;
    untask?.();
    untask = text ? hud.message(text, { stay: true }) : null;
    task = text;
  }

  /** What to do next, for somebody who has read nothing. */
  function whatNow(): string {
    const run = state.run;
    if (!field || state.phase !== 'run' || !run) return '';
    const to = field.goal.name;
    if ((run.carriers[ME]?.light ?? 1) <= 0) return 'The light went out. Get a new one at a burning lamp';
    if (run.called) return `Every place is awake. Bring the light to ${to}`;
    const awake = field.quarters.filter((q) => run.quarters[q.id]!.at >= 0).length;
    return `Light the dark lamps: ${awake} of ${field.quarters.length} places awake`;
  }

  /** The map: where to take the light, or the quarters that are still dark with the lamps they need, and the way so far. */
  function map(): void {
    if (!field) return;
    const run = state.run;
    const route = state.trails.map((t) => ({ points: t.points.slice(0, t.knot) })).filter((l) => l.points.length > 1);
    if (state.phase !== 'run' || !run) {
      const home = field.lamps[field.home]!;
      hud.map({ markers: [{ id: 'dusk-run', x: home.x, z: home.z, label: 'Dusk Run' }], route });
    } else if (run.called) hud.map({ markers: [{ id: 'dusk-run:goal', x: field.goal.door[0], z: field.goal.door[1], label: field.goal.name }], route });
    else
      hud.map({
        route,
        markers: field.quarters.flatMap((q) => {
          const r = run.quarters[q.id]!;
          return r.at >= 0 ? [] : [{ id: `dusk-run:${q.id}`, x: q.x, z: q.z, label: q.name, sign: String(q.need - r.lit) }];
        }),
      });
  }

  // ---------- what happened ----------

  function happened(e: GameEvent): void {
    const f = field!;
    const run = state.run;
    if (e.type === 'begin') {
      const home = f.lamps[f.home]!;
      finale.stop();
      release();
      handBack = Infinity;
      shaftTo = 0;
      sparks.clear();
      thread.clear();
      lamps!.darken(home.x, home.z, clock.value);
      lamps!.light(f.home, clock.value + 0.4, clock.value);
      hud.limit({ time: false });
      hud.message('Carry the light past the dark lamps before it fades', { seconds: 6 });
      sound.play('go');
      map();
    } else if (e.type === 'given-up') {
      lamps!.restore();
      thread.clear();
      shaftTo = 0;
      app.setTime(state.hour);
      hud.limit({ time: true });
      sound.play('back');
      map();
    } else if (e.type === 'lamp') {
      const i = index.get(e.lamp)!;
      const l = f.lamps[i]!;
      lamps!.light(i, clock.value, clock.value);
      thread.follow(state.trails.at(-1)!);
      thread.tie();
      // Up a scale of five notes, so a chain of lamps is a tune.
      const n = Math.min(14, e.chain - 1);
      sound.play('collect', { x: l.x, z: l.z, pitch: 2 ** (([0, 2, 4, 7, 9][n % 5]! + 12 * Math.floor(n / 5) - 5) / 12), volume: 0.75 });
      map();
    } else if (e.type === 'near') sound.play('tap', { volume: 0.5, pitch: 1.5 });
    else if (e.type === 'join') {
      const from = f.lamps[index.get(run!.carriers[e.by]!.last ?? '') ?? f.home]!;
      const p = app.controller!.state;
      const y = from.groundY;
      sparks.fly(new Vector3(from.x, y + from.height, from.z), new Vector3(p.x + Math.sin(p.yaw) * 60, y + 30, p.z - Math.cos(p.yaw) * 60));
      hud.message(`${f.quarters.find((q) => q.id === e.quarter)!.name} is awake, ${e.joined} of ${f.quarters.length}`, { seconds: 3 });
      sound.play('checkpoint', { volume: 0.9 });
    } else if (e.type === 'call') {
      shaftTo = 1;
      sound.play('go', { pitch: 0.75 });
      map();
    } else if (e.type === 'out') {
      thread.die();
      sound.play('lose');
    } else if (e.type === 'relight') {
      thread.cut();
      sound.play('confirm');
    } else if (e.type === 'finish') {
      thread.follow(state.trails.at(-1)!);
      thread.tie();
      const p = app.controller!.state;
      sparks.fly(new Vector3(p.x, p.y + 1.3, p.z), new Vector3(tower.x, tower.y + 25, tower.z));
      handBack = clock.value + lamps!.wave(tower.x, tower.z, clock.value + 2.2, WAVE, clock.value);
      sound.play('win');
    } else if (e.type === 'result') {
      save.setProgress(SAVE, { v: 1, best: state.best });
      const lines = e.lines === 1 ? 'in one line of light' : `in ${e.lines} lines of light`;
      result = `Campus is awake: ${clockText(e.time)} ${lines}.${e.best ? '' : ` Best: ${clockText(state.best!.time)}`}`;
      const flies = settings.get('cameraSway');
      finale.start(state.trails.flatMap((t) => t.points), tower, flies);
      if (flies && app.controller!.input.enabled) {
        // Nobody steers a bike they cannot see.
        app.controller!.input.enabled = false;
        held = true;
        turned = false;
      }
      if (!flies) hud.message(result, { seconds: 9 });
      hud.limit({ time: true });
      map();
    }
  }

  /**
   * While nobody sees them: from the wall the ride ended at back onto their own line of light, looking along it. Only
   * whoever had the keys taken for the flight; anybody else stays where they stand.
   */
  function turnAround(): void {
    if (!held || turned) return;
    turned = true;
    const c = app.controller!;
    const line = state.trails.at(-1)?.points ?? [];
    const far = (i: number) => distToRings(field!.goal.rings, line[i]![0], line[i]![1]);
    let i = line.length - 1;
    while (i > 0 && far(i) < 15) i--;
    if (i < 1 || far(i) < 15) return;
    const [x, z] = line[i]!;
    const [bx, bz] = line[Math.max(0, i - 12)]!;
    const rode = c.state.mode === 'ride';
    c.teleport(x, z);
    c.setView(Math.atan2(bx - x, z - bz), -0.02);
    if (rode) switchVehicle(c.state, app.world, 'ride');
  }

  function release(): void {
    if (held && !hud.paused) app.controller!.input.enabled = true;
    held = false;
  }

  const wanted = (i: number): boolean => state.run !== null && field!.quartersOf[i]!.some((q) => state.run!.quarters[field!.quarters[q]!.id]!.at < 0);

  const system: DuskRunSystem = {
    id: 'game',
    get field() {
      return field;
    },
    get state() {
      return state;
    },
    get switchable() {
      return lamps?.switchable ?? false;
    },
    get flying() {
      return finale.flying;
    },
    wish(w) {
      wishes[ME] = w;
    },

    async init(ctx: GameContext) {
      app = ctx as AppContext;
      const f = await loadField(app);
      if (!f.lamps.length || !f.quarters.length) throw new Error('no lamps to play with in the map data');
      index = new Map(f.lamps.map((l, i) => [l.id, i]));
      const [x, h, z] = f.goal.top;
      tower.set(x, app.groundAt(x, z) + h, z);
      lamps = new Lamps(ctx.scene, f);
      thread = new Thread(ctx.scene, app.groundAt);
      flame = new Flame(ctx.scene, app.groundAt);
      sparks = new Sparks(ctx.scene, tower);
      shaft = new Shaft(ctx.scene, tower);
      state.best ??= readBest(save.progress(SAVE));
      field = f;
      current = system;
      map();
    },

    load(next) {
      if (!field || !lamps) return;
      state = next;
      const now = clock.value;
      wishes = {};
      sparks.clear();
      finale.stop();
      release();
      lamps.restore();
      handBack = Infinity;
      shaft.power = shaftTo = state.phase === 'run' && state.run!.called ? 1 : 0;
      thread.load(state.trails);
      if (state.phase === 'run') {
        lamps.darken(0, 0, now, true);
        for (const id of Object.keys(state.run!.lamps)) if (index.has(id)) lamps.light(index.get(id)!, now - 9, now);
        const h = hourOf(state);
        if (h !== null) app.setTime(h);
      }
      hud.limit({ time: state.phase !== 'run' });
      map();
    },

    step(dt, ctx) {
      if (!field || hud.paused) return;
      const events = stepGame(state, { [ME]: body() }, wishes, field, ctx.time.hours, dt);
      wishes = {};
      const hour = hourOf(state);
      if (hour !== null && Math.abs(hour - ctx.time.hours) > 1e-4) app.setTime(hour);
      for (const e of events) happened(e);
    },

    update(dt, ctx) {
      if (!field || !lamps) return;
      const f = field;
      if (!hud.paused) clock.value += dt;
      const now = clock.value;
      const p = ctx.player.position;
      const me = state.run?.carriers[ME];

      if (state.phase === 'run' && me && me.light > 0) thread.follow(state.trails.at(-1)!);
      if (now > handBack) {
        lamps.restore();
        handBack = Infinity;
      }
      sparks.update();
      if (shaft.power !== shaftTo) shaft.power = Math.abs(shaftTo - shaft.power) < 0.01 ? shaftTo : shaft.power + (shaftTo - shaft.power) * Math.min(1, dt * 1.6);

      // The end. Up there the ride draws itself again; back down the campus is anybody's.
      const was = finale.running;
      const { up, drawn } = finale.update(dt, ctx.camera);
      if (up > 0.97) turnAround();
      if (was) thread.reveal(drawn === null ? null : drawn * thread.length, smooth(up * 1.4));
      if (was && !finale.running) {
        shaftTo = 0;
        release();
        if (result) hud.message(result, { seconds: 8 });
        result = '';
      }

      goal(finale.running ? '' : whatNow());
      const what = finale.running ? null : offer(state, ME, body(), f);
      if (finale.skippable) show('skip', 'Back to the ground', () => finale.skip());
      else show(what, what ? LABELS[what] : '', () => (wishes[ME] = what!));

      // The light: waiting in its lamp, or floating ahead of whoever carries it.
      if (state.phase === 'run' && me) {
        const yaw = app.controller!.state.yaw;
        const ahead = 2.1;
        flame.update(dt, p.x + Math.sin(yaw) * ahead, p.y + 1.18, p.z - Math.cos(yaw) * ahead, me.light);
        if (me.light > 0 && me.light < 0.3 && !me.safe && now - ticked > 0.25 + me.light * 1.6) {
          ticked = now;
          sound.play('tick', { pitch: 0.8, volume: 0.6 });
        }
      } else if (finale.running) flame.update(dt, p.x, p.y + 1.18, p.z, 0);
      else {
        const l = f.lamps[f.home]!;
        flame.update(dt, l.x, l.groundY + l.height, l.z, 1, true);
      }
      lamps.update(now, p.x, p.z, wanted);
    },

    dispose() {
      show(null);
      goal('');
      if (field) hud.map({});
      hud.limit({ time: true });
      release();
      lamps?.dispose();
      if (field) for (const v of [thread, flame, sparks, shaft]) v.dispose();
      lamps = null;
      field = null;
      if (current === system) current = null;
    },
  };
  return system;
}

export default createGameSystem;
