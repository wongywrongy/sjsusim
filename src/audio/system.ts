/** The game system: feeds the engine from the game's context. All the coupling to other tracks is in this file. */
import type { GameContext, GameSystem } from '../../shared/types';
import type { AppContext } from '../app/context';
import { SURF_NAMES, currentGround, wind } from '../nature';
import type { GroundHit } from '../nature';
import type { PlayerState } from '../player/state';
import type { SettingsStore } from '../ui/settings';
import type { WebBank } from './bank';
import type { SoundEngine } from './engine';
import { makeAhead } from './made';
import { gustAt } from './mix';
import { MoverList } from './mover-list';
import { FULL, output } from './output';
import type { PlaceData } from './places';
import { surfaceFromGround } from './surface';
import { type SoundLog, type Surface, emptyFrame } from './types';

export interface AudioSystemOptions {
  /** Start of the random numbers. What is heard still differs from visit to visit, because the player does. */
  seed?: number;
  log?: SoundLog;
}

/** Where the listener is, for cues placed in the world, and the running engine for the lab. */
export const ears: { x: number; z: number; yaw: number; engine: SoundEngine | null; bank: WebBank | null } = { x: 0, z: 0, yaw: 0, engine: null, bank: null };

/** What other systems have told us, kept here so they can say it at any time, before the first click too. */
export const told = { movers: new MoverList(), trafficFrom: 0 };

const hit: GroundHit = { y: 0, surf: 0, weight: 1, nx: 0, ny: 1, nz: 0 };

/** The drawn ground's opinion, or null where it has none. */
function drawnSurface(x: number, z: number): Surface | null {
  const ground = currentGround();
  return ground?.sample(x, z, hit) ? surfaceFromGround(SURF_NAMES[hit.surf]) : null;
}

/** The player's full state, if the app shell's script handle is there. It knows about the bike and about flying. */
const playerState = (): PlayerState | undefined => (window as { __game?: { controller?: { state?: PlayerState } } }).__game?.controller?.state;

/** Lets a frame or two be drawn. */
const breathe = (): Promise<void> => new Promise((r) => setTimeout(r, 30));

async function loadPlaceData(ctx: GameContext): Promise<PlaceData> {
  const assets = (ctx as Partial<AppContext>).assets;
  /** A missing file is normal, a broken one is reported; either way the rest is still heard. */
  const load = async <T>(name: string, empty: T): Promise<T> => {
    const path = `data/${name}.json`;
    if (assets && !assets.has(path)) return empty;
    try {
      if (assets) return await assets.json<T>(path);
      const res = await fetch(`${import.meta.env.BASE_URL}${path}`);
      return res.ok ? ((await res.json()) as T) : empty;
    } catch (e) {
      console.warn(`[audio] ${path} could not be used: ${(e as Error).message}`);
      return empty;
    }
  };
  // One after the other: parsing them all at once would be felt as a hitch.
  const paths = await load<PlaceData['paths']>('paths', []);
  const areas = await load<PlaceData['areas']>('areas', []);
  const points = await load<PlaceData['points']>('points', []);
  const trees = await load<PlaceData['trees']>('trees', []);
  // The road graph adds lanes and signals but is the largest file. Phones do with the streets in paths.json, which sound
  // nearly the same (places.test.ts).
  const roads = ctx.quality === 'low' ? null : await load<PlaceData['roads']>('nav/roads', null);
  return { paths, areas, points, trees, manifest: ctx.manifest, roads };
}

export function createAudioSystem(options: AudioSystemOptions = {}): GameSystem {
  const frame = emptyFrame();
  let engine: SoundEngine | null = null;
  let bank: WebBank | null = null;
  let starting = false;
  let gone = false;
  let trimAt = 0;
  let stopListening: (() => void) | null = null;

  /** After the first click and the first frame: the engine, the map data, then the recordings as they are needed. */
  async function start(ctx: GameContext): Promise<void> {
    const audio = output.ctx!;
    makeAhead(audio.sampleRate);
    const [{ SoundEngine: Engine }, { WebBank: Loader }, { Places }] = await Promise.all([import('./engine'), import('./bank'), import('./places')]);
    const places = await Places.spread(await loadPlaceData(ctx), breathe);
    if (gone) return;
    bank = new Loader({ baseUrl: import.meta.env.BASE_URL, sampleRate: audio.sampleRate, budget: ctx.quality === 'low' ? 30e6 : 60e6, onError: (id, e) => console.warn(`[audio] ${id} could not be loaded, going on without it: ${e.message}`) });
    engine = new Engine({ ctx: audio, mixer: output.mixer!, bank, places, seed: options.seed ?? 1, light: ctx.quality === 'low', surfaceAt: drawnSurface, movers: told.movers, log: options.log });
    engine.trafficFrom = told.trafficFrom;
    ears.engine = engine;
    ears.bank = bank;
    bank.open();
  }

  return {
    id: 'audio',

    /** Returns at once and loads nothing: the campus comes first. */
    init() {
      gone = false;
      output.arm();
      // The menus keep the volumes (src/ui/settings.ts). Without them everything plays at full.
      void import('../ui/settings').then(
        ({ settings }: { settings: SettingsStore }) => {
          // A slider that is not listed stands at full: that is how the menus say "back to the default".
          if (!gone) stopListening = settings.on('volumes', (v) => output.setVolumes({ ...FULL, ...v }));
        },
        () => {},
      );
    },

    update(dt, ctx) {
      const { position, velocity } = ctx.player;
      const e = ctx.camera.matrixWorld.elements;
      ears.x = position.x;
      ears.z = position.z;
      ears.yaw = Math.atan2(-e[8]!, e[10]!);
      if (!output.running) return;
      if (!engine) {
        if (!starting) {
          starting = true;
          start(ctx).catch((error: unknown) => console.warn('[audio] could not start, going on in silence:', error));
        }
        return;
      }
      const player = playerState();
      const f = frame;
      f.x = position.x;
      f.y = position.y;
      f.z = position.z;
      f.vx = velocity.x;
      f.vy = velocity.y;
      f.vz = velocity.z;
      f.yaw = ears.yaw;
      f.hours = ctx.time.hours;
      f.ground = ctx.groundAt(position.x, position.z);
      f.grounded = player ? player.grounded && player.mode !== 'fly' : position.y - f.ground < 0.2;
      const now = output.ctx!.currentTime;
      f.wind = gustAt(position.x, position.z, wind.time || now, wind.strength, wind.dirX, wind.dirZ);
      engine.update(dt, f, player?.mode === 'ride' && player.ride ? player.ride : null);
      if (now > trimAt) {
        trimAt = now + 10;
        bank!.trim();
      }
    },

    dispose() {
      gone = true;
      stopListening?.();
      engine?.dispose();
      engine = null;
      starting = false;
      ears.engine = null;
      ears.bank = null;
    },
  };
}
