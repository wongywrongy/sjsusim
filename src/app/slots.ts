/**
 * A slot: one place in the system list that runs a track's real system, and the shell's stand-in when the real one
 * is left out or will not start. Pure TypeScript, so the tests run the code the game runs.
 *
 *   createSlot({ id: 'light-placeholder', name: 'light', load: async () => (await import('../light')).createLight(),
 *                standIn: () => [createPlaceholderLight()] })
 *
 * `id` is what `startApp({ replace })` goes by. It is the stand-in's id, which lab pages have used since the start,
 * so their replacements land in the same place whichever of the two runs there. `name` is the short one people type
 * in `?without=light` and read in `window.__stats.slots`.
 *
 * A slot is a plain GameSystem: `init` imports and starts the real system, or falls back; `step`, `update` and
 * `dispose` pass through to whatever ended up running. The code of the real system is only downloaded when the shell
 * calls `prepare()`, after it knows which slots a page keeps, so a lab that replaces a slot never pays for it.
 */
import type { GameContext, GameSystem } from '../../shared/types';

export interface SlotOptions {
  id: string;
  name: string;
  /** Imports and makes the real system. Called at most once. */
  load: () => Promise<GameSystem>;
  /** What runs when the real system is left out or fails. Without it, nothing runs in that case. */
  standIn?: () => GameSystem[];
  /**
   * May start while the slot ahead of it in the default list is still starting, because the two do not need each
   * other. Streaming next to the ground is the case: one waits for downloads while the other builds meshes, so starting
   * them together takes seconds off the wait before the player can walk.
   */
  early?: boolean;
  /**
   * Not needed to start walking: the shell starts it after the player can already move, and it joins the frame when it
   * is up. For everything but the ground, the walls and what stands close by.
   */
  background?: boolean;
  /** Where failures go. Default: console.error, so a fallback is never silent. */
  report?: (message: string, error: unknown) => void;
}

/** What every default slot carries: a page's own system with the same id takes its place (compose.ts). */
export interface DefaultSlot extends GameSystem {
  readonly slot: true;
  /** What ended up running here, for window.__stats.slots: the real system's id, or what runs instead and why. */
  ran: string;
}

export const isDefaultSlot = (sys: GameSystem): sys is DefaultSlot => (sys as Partial<DefaultSlot>).slot === true;

export interface Slot extends DefaultSlot {
  readonly name: string;
  /** See SlotOptions.early. */
  readonly early: boolean;
  /** See SlotOptions.background. */
  readonly background: boolean;
  /** True once the real system has started. Other slots may depend on it (models: only when streaming does not run). */
  real: boolean;
  /** What runs here now: the real system, or its stand-ins. Empty before init() and for a slot with nothing in it. */
  readonly running: readonly GameSystem[];
  /** Start downloading the real system's code now, ahead of init(). Does nothing for a slot that was left out. */
  prepare(): void;
  /** Don't load the real system; run the stand-in. `why` ends up in the report ("?without=light"). */
  leaveOut(why: string): void;
}

export function isSlot(sys: GameSystem): sys is Slot {
  const s = sys as Partial<Slot>;
  return typeof s.prepare === 'function' && typeof s.leaveOut === 'function' && typeof s.name === 'string';
}

const messageOf = (e: unknown): string => (e instanceof Error ? e.message : String(e));

export function createSlot(options: SlotOptions): Slot {
  const report = options.report ?? ((message: string, error: unknown) => console.error(message, error));
  let loading: Promise<GameSystem> | null = null;
  let left: string | null = null;
  let running: GameSystem[] = [];

  const load = (): Promise<GameSystem> => {
    if (!loading) {
      // A load that throws before it returns a promise is a failed load like any other.
      loading = Promise.resolve().then(options.load);
      loading.catch(() => {}); // reported in init(), where it is awaited
    }
    return loading;
  };

  const slot: Slot = {
    id: options.id,
    slot: true,
    name: options.name,
    early: options.early === true,
    background: options.background === true,
    ran: 'not started',
    real: false,
    get running() {
      return running;
    },

    prepare() {
      if (left === null) void load();
    },

    leaveOut(why) {
      left = why;
    },

    async init(ctx: GameContext) {
      running = [];
      slot.real = false;
      let why = left;
      if (why === null) {
        let real: GameSystem | null = null;
        try {
          real = await load();
          if (!real || typeof real.init !== 'function') throw new Error(`"${options.name}" did not load as a GameSystem ({ id, init })`);
          await real.init(ctx);
          running = [real];
          slot.real = true;
          slot.ran = real.id;
          return;
        } catch (e) {
          // Whatever it had put in the scene before it failed has to go, or the stand-in would stand next to it.
          try {
            real?.dispose?.();
          } catch (e2) {
            report(`[app] "${options.name}" failed and could not clean up after itself:`, e2);
          }
          if (!options.standIn) {
            slot.ran = `nothing (${options.name} failed: ${messageOf(e)})`;
            throw e; // the shell reports it like any system that fails to start
          }
          report(`[app] "${options.name}" could not start, so its stand-in runs instead:`, e);
          why = `${options.name} failed: ${messageOf(e)}`;
        }
      }
      slot.ran = `nothing (${why})`;
      for (const sys of options.standIn?.() ?? []) {
        await sys.init(ctx);
        running.push(sys);
        slot.ran = `stand-in (${why})`;
      }
    },

    step(dt, ctx) {
      for (const sys of running) sys.step?.(dt, ctx);
    },

    update(dt, ctx) {
      for (const sys of running) sys.update?.(dt, ctx);
    },

    dispose() {
      for (const sys of running) sys.dispose?.();
      running = [];
      slot.real = false;
    },
  };
  return slot;
}

/**
 * A slot for something another slot may already do: it stays empty when `unless()` gives a reason, and runs `make()`
 * otherwise. The hand-made models are the case: streaming draws them along with the buildings, and when streaming does
 * not run (left out, failed, or a lab put something else in its place) the shell's own model system comes back.
 */
export function createSpareSlot(id: string, unless: () => string | null, make: () => GameSystem): DefaultSlot {
  let running: GameSystem | null = null;
  const spare: DefaultSlot = {
    id,
    slot: true,
    ran: 'not started',
    async init(ctx) {
      running = null;
      const why = unless();
      if (why !== null) {
        spare.ran = `nothing (${why})`;
        return;
      }
      const sys = make();
      await sys.init(ctx);
      running = sys;
      spare.ran = sys.id;
    },
    step(dt, ctx) {
      running?.step?.(dt, ctx);
    },
    update(dt, ctx) {
      running?.update?.(dt, ctx);
    },
    dispose() {
      running?.dispose?.();
      running = null;
    },
  };
  return spare;
}
