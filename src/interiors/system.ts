/**
 * INTERIORS as a system of the game.
 *
 *   import { createInteriorSystem } from '../interiors';     // after buildings and models in src/app/systems.ts
 *   createInteriorSystem()
 *
 * Outdoors, away from every door, it costs one small JSON file and a distance check. Near a door it loads that
 * building: first the data (floors, walls, doors: `indoors`), then what is seen (runtime/, downloaded on first use).
 * Until the rooms behind a door can be seen, the door stays shut; then its leaves move for whoever comes near.
 */
import type { Mesh, Object3D } from 'three';
import type { GameContext, GameSystem } from '../../shared/types';
import { CORNER, cornerOn } from '../../shared/corner';
import type { AppContext } from '../app/context';
import { setGlassCasts } from '../stream/shadow';
import { hideOutdoors } from './closed';
import { checkIndex, checkKit } from './data';
import { Indoors } from './indoors';
import { type FloorSource, createWorldQuery, installStoreys } from './player/storeys';
import { cutBoxes, cutGround, isGround } from './runtime/ground';
import type { InteriorVisual } from './runtime/visual';
import type { Space } from './space';
import { Stream } from './stream';
import type { InteriorIndexEntry } from './types';

export interface InteriorOptions {
  /** Open buildings even where the exterior is still the generated stand-in. For labs. */
  always?: boolean;
  /** Path of the index, relative to public/. */
  index?: string;
}

export interface InteriorStats {
  building: string;
  phase: string;
  room: string;
  zones: string[];
  triangles: number;
  furniture: number;
  textureMB: number;
  geometryMB: number;
  lightMs: number;
  readyMs: number;
}

export interface InteriorSystem extends GameSystem {
  /** Floors, walls, doors, rooms and spots of every loaded building, for anybody. Set when init has run. */
  indoors: Indoors | null;
  /** What is on screen now, by building id. */
  visuals: Map<string, InteriorVisual>;
  /** Called when a building's rooms can be seen, and when they are gone again. */
  onChange: ((id: string, shown: boolean) => void) | null;
  /** Bring a building in now, wherever the player is, and keep it. Resolves when it can be seen. */
  hold(id: string): Promise<Space>;
  release(id: string): void;
  stats(): InteriorStats[];
}

const ME = 'player view';
/** The same building with Union Square and the south entrance at final quality (blender/interiors/student_union/build_corner.py). */
const CORNER_DATA = 'data/interiors/student_union_corner.json';

const ASIDE = [[0.7, 0], [-0.7, 0], [0, 0.7], [0, -0.7]] as const;

const OPEN_AT = 3.2;
const OPEN_TIME = 0.65;

interface Building {
  entry: InteriorIndexEntry;
  stream: Stream;
  space: Space | null;
  visual: InteriorVisual | null;
  /** Counts loads, so one that finishes after the player has left is thrown away. */
  turn: number;
  held: boolean;
  /** 0 shut .. 1 open, per door with moving leaves. Plain data. */
  leaves: Record<string, number>;
  drawn: Record<string, number>;
  hidden: Object3D[];
  /** Ground meshes already looked at, and how to give each its triangles back. */
  ground: Map<Object3D, (() => void) | null>;
  look: number;
  started: number;
  readyMs: number;
  waiting: ((s: Space) => void)[];
}

export function createInteriorSystem(options: InteriorOptions = {}): InteriorSystem {
  let app: AppContext;
  const buildings: Building[] = [];
  const visuals = new Map<string, InteriorVisual>();
  let showOutdoors: (() => void) | null = null;

  const self: InteriorSystem = {
    id: 'interiors',
    indoors: null,
    visuals,
    onChange: null,

    async init(ctx: GameContext) {
      app = ctx as AppContext;
      const path = options.index ?? 'data/interiors/index.json';
      if (!app.assets.has(path)) return;
      const index = checkIndex(await app.assets.json(path));
      if (cornerOn && app.assets.has(CORNER_DATA)) for (const b of index.buildings) if (b.id === CORNER.building) b.data = CORNER_DATA;
      const kit = app.assets.has(index.kit) ? checkKit(await app.assets.json(index.kit)) : null;
      // Only until src/interiors/player/floors.patch is applied; afterwards this just sets world.floors.
      const floors: FloorSource = {
        near: (x, z) => self.indoors?.near(x, z) ?? false,
        floorAt: (x, z, top) => self.indoors?.floorAt(x, z, top) ?? null,
        riserAt: (x, z, top) => self.indoors?.riserAt(x, z, top) ?? 0,
      };
      const native = 'floors' in app.world;
      const collision = installStoreys(app.world, floors);
      self.indoors = new Indoors(index, kit, collision, (x, z) => app.world.groundAt(x, z), (p) => app.assets.json(p));
      if (!native) app.query = createWorldQuery(app.world as unknown as Parameters<typeof createWorldQuery>[0]);
      for (const entry of index.buildings) {
        const model = app.manifest.buildings.find((b) => b.id === entry.id)?.model;
        if (!options.always && !model) continue;
        const doors = entry.doors.filter((d) => d.opens).map((d) => [d.x, d.z] as [number, number]);
        buildings.push({ entry, stream: new Stream(doors, entry.outline), space: null, visual: null, turn: 0, held: false, leaves: {}, drawn: {}, hidden: [], ground: new Map(), look: 0, started: 0, readyMs: 0, waiting: [] });
      }
      showOutdoors = hideOutdoors(app.scene, inClosedRoom, () => window.__game?.busy() ?? false);
      // Start with the building the player stands in or next to, so the first picture has it.
      const p = app.player.position;
      await Promise.all(buildings.filter((b) => b.stream.update(p.x, p.z) === 'load').map((b) => app.track(load(b))));
    },

    step(dt) {
      const p = app.player.position;
      for (const b of buildings) {
        const event = b.held ? null : b.stream.update(p.x, p.z, b.space !== null && b.space.holds(p.x, p.y, p.z));
        if (event === 'load') void app.track(load(b));
        else if (event === 'unload') unload(b);
        if (!b.space) continue;
        for (const d of b.space.data.doors) {
          if (!d.leaf || d.kind === 'shut') continue;
          const [x, z] = b.space.frame.point((d.a[0] + d.b[0]) / 2, (d.a[1] + d.b[1]) / 2);
          const someone = b.visual !== null && Math.abs(p.y - d.h) < 1.5 && Math.hypot(p.x - x, p.z - z) < OPEN_AT;
          const now = b.leaves[d.id] ?? 0;
          b.leaves[d.id] = Math.max(0, Math.min(1, now + (someone ? dt : -dt * 0.7) / OPEN_TIME));
        }
      }
    },

    update() {
      for (const b of buildings) {
        const v = b.visual;
        if (!v) continue;
        for (const [id, open] of Object.entries(b.leaves)) {
          if (b.drawn[id] === open) continue;
          b.drawn[id] = open;
          v.setDoor(id, open);
        }
        v.update();
        if (--b.look <= 0) {
          b.look = 30;
          hideExterior(b);
        }
      }
    },

    async hold(id) {
      const b = buildings.find((o) => o.entry.id === id);
      if (!b) throw new Error(`no interior for ${id}`);
      b.held = true;
      if (b.visual && b.space) return b.space;
      if (b.stream.phase === 'far') {
        b.stream.phase = 'loading';
        void app.track(load(b));
      }
      return new Promise((resolve) => b.waiting.push(resolve));
    },

    release(id) {
      const b = buildings.find((o) => o.entry.id === id);
      if (b) b.held = false;
    },

    stats() {
      const c = app.camera.position;
      return buildings.map((b) => ({
        building: b.entry.id,
        phase: b.stream.phase,
        room: b.space?.roomAt(c.x, c.y - 1, c.z)?.id ?? '',
        zones: b.visual?.stats.shown ?? [],
        triangles: Math.round(b.visual?.stats.triangles ?? 0),
        furniture: b.visual?.stats.furniture ?? 0,
        textureMB: b.visual?.stats.textureMB ?? 0,
        geometryMB: b.visual?.stats.geometryMB ?? 0,
        lightMs: b.visual?.stats.lightMs ?? 0,
        readyMs: b.readyMs,
      }));
    },

    dispose() {
      for (const b of buildings) unload(b);
      buildings.length = 0;
      showOutdoors?.();
      showOutdoors = null;
    },
  };

  async function load(b: Building): Promise<void> {
    const turn = ++b.turn;
    b.started = performance.now();
    try {
      const space = await self.indoors!.enter(b.entry.id, ME);
      if (turn !== b.turn) return;
      b.space = space;
      for (const d of space.data.doors) if (d.outside) space.setDoor(d.id, false);
      const { InteriorVisual } = await import('./runtime/visual');
      const level = app.settings.level;
      const visual = await InteriorVisual.load(app, space, { detail: level !== 'low', mirror: false });
      if (turn !== b.turn) {
        visual.dispose();
        return;
      }
      b.visual = visual;
      visuals.set(b.entry.id, visual);
      app.scene.add(visual.group);
      setGlassCasts(b.entry.id, false); // the sun comes in
      hideExterior(b);
      for (const d of space.data.doors) if (d.outside) space.setDoor(d.id, true);
      b.stream.loaded();
      b.readyMs = Math.round(performance.now() - b.started);
      self.onChange?.(b.entry.id, true);
      for (const w of b.waiting.splice(0)) w(space);
    } catch (e) {
      console.error(`[interiors] ${b.entry.id} could not be loaded:`, e);
      b.stream.failed();
      unload(b);
    }
  }

  function unload(b: Building): void {
    b.turn++;
    b.visual?.dispose();
    setGlassCasts(b.entry.id, true);
    if (b.visual) self.onChange?.(b.entry.id, false);
    b.visual = null;
    visuals.delete(b.entry.id);
    for (const o of b.hidden) o.visible = true;
    b.hidden = [];
    for (const back of b.ground.values()) back?.();
    b.ground.clear();
    b.leaves = {};
    b.drawn = {};
    b.space = null;
    self.indoors?.leave(b.entry.id, ME);
  }

  /** In a room that nothing outdoors can be seen from? */
  function inClosedRoom(x: number, y: number, z: number): boolean {
    for (const { space, visual } of buildings) {
      if (!visual || !space?.data.closed || !space.near(x, z)) continue;
      const { closed } = space.data;
      const room = space.roomAt(x, y, z);
      if (!room || !closed.includes(room.id)) continue;
      // In the opening to another room one still sees out through its windows: a step away from it one doesn't.
      return ASIDE.every(([dx, dz]) => closed.includes(space.roomAt(x + dx, y, z + dz)?.id ?? room.id));
    }
    return false;
  }

  /** Part of another building's model? Models name their doors alike ("door_main"). Streaming calls a model's group "model:<id>". */
  function ofAnother(o: Object3D, id: string): boolean {
    for (let p: Object3D | null = o; p; p = p.parent) if (p.name.startsWith('model:')) return p.name !== `model:${id}`;
    return false;
  }

  /** Stand-ins for what is now really there: plain floors behind the glass, shut door leaves, the ground under the house. */
  function hideExterior(b: Building): void {
    if (!b.visual || !b.space) return;
    const { data, frame } = b.space;
    const names = data.hideExterior ?? [];
    const cuts = data.cutExterior ?? [];
    const open = data.openExterior ?? [];
    const grid = (x: number, z: number) => frame.grid(x, z);
    const own = new Set<Object3D>();
    for (const v of visuals.values()) v.group.traverse((o) => own.add(o));
    app.scene.traverse((o) => {
      if (isGround(o)) {
        if (!b.ground.has(o)) b.ground.set(o, cutGround(o, ...(b.entry.ground ?? [b.entry.outline])));
      } else if (cuts.length + open.length && (o as Mesh).isMesh && !own.has(o) && !b.ground.has(o)) b.ground.set(o, cutBoxes(o as Mesh, cuts, grid, open));
      if (!o.visible || !o.name || o === b.visual!.group) return;
      if (names.some((n) => o.name.startsWith(n)) && !ofAnother(o, b.entry.id)) {
        o.visible = false;
        b.hidden.push(o);
      }
    });
  }

  return self;
}
