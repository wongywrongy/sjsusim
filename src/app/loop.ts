/**
 * The order of one frame, with no three.js and no DOM in it, so the tests run the code the game runs.
 *
 *   (before the first frame: startSystems, every system's init() in list order)
 *   input, once
 *   for each 60 Hz step the frame pays for:   the player, then every system's step(), in list order
 *   the camera and ctx.player, placed between the last two steps
 *   every system's update(), in list order
 *   (the caller draws)
 *
 * step() is where things move and decide: fixed length, no camera, no wall clock. update() only draws.
 */
import type { GameContext, GameSystem } from '../../shared/types';

export interface StartOptions {
  /**
   * May `sys` start while `before`, the system ahead of it in the list, is still starting? Default: never, so every
   * system finds the ones before it finished. The shell says yes only for two neighbours of its own default list that
   * are known not to need each other (slots.ts, `early`); a page's own systems always start one after the other.
   */
  together?: (sys: GameSystem, before: GameSystem) => boolean;
  /** Called for each system the moment it has started: from then on it takes part in the frame. */
  onUp?: (sys: GameSystem) => void;
  /** Called as each system begins to start, with its place in the list. */
  progress?: (index: number, of: number) => void;
  report?: (message: string, error: unknown) => void;
  now?: () => number;
}

export interface Started {
  /** The systems that started, in list order whichever finished first: that is the order of step() and update(). */
  running: GameSystem[];
  /** Per id: milliseconds its init() took, or "failed: <why>". */
  ms: Record<string, number | string>;
}

/**
 * `await init(ctx)` for each system, in list order. One that fails is reported and left out; the others go on.
 * Resolves when all of them have started or failed.
 */
export async function startSystems(list: readonly GameSystem[], ctx: GameContext, options: StartOptions = {}): Promise<Started> {
  const report = options.report ?? ((message: string, error: unknown) => console.error(message, error));
  const now = options.now ?? (() => performance.now());
  const ms: Record<string, number | string> = {};
  const started = new Set<GameSystem>();
  const start = async (sys: GameSystem): Promise<void> => {
    const t0 = now();
    try {
      await sys.init(ctx);
      started.add(sys);
      options.onUp?.(sys);
      ms[sys.id] = Math.round(now() - t0);
    } catch (e) {
      // One broken track must not take the game down; it does show up as a console error.
      report(`[app] system "${sys.id}" failed to start:`, e);
      ms[sys.id] = `failed: ${e instanceof Error ? e.message : String(e)}`;
    }
  };
  let open: Promise<void>[] = [];
  for (let i = 0; i < list.length; i++) {
    const sys = list[i]!;
    const before = list[i - 1];
    if (!(before && options.together?.(sys, before))) {
      await Promise.all(open);
      open = [];
    }
    options.progress?.(i, list.length);
    open.push(start(sys));
  }
  await Promise.all(open);
  // The report lists the systems in list order too, not in the order they happened to finish.
  const ordered: Record<string, number | string> = {};
  for (const sys of list) if (sys.id in ms) ordered[sys.id] = ms[sys.id]!;
  return { running: list.filter((sys) => started.has(sys)), ms: ordered };
}

/** Calls the systems. One that throws in step() or update() is switched off, with one report; the others go on. */
export class SystemRunner {
  private readonly off = new Set<string>();

  /**
   * `up`: when given, only the systems in it run. The shell adds each one as it finishes starting, so a system that
   * starts after the player can already walk joins the frame later, at its own place in the list.
   */
  constructor(
    readonly systems: readonly GameSystem[],
    private readonly ctx: GameContext,
    private readonly report: (message: string, error: unknown) => void = (message, error) => console.error(message, error),
    private readonly up: ReadonlySet<GameSystem> | null = null,
  ) {}

  /** One fixed tick. */
  step(dt: number): void {
    this.each('step', dt);
  }

  /** Once per drawn frame. */
  update(dt: number): void {
    this.each('update', dt);
  }

  /** Ids of the systems that were switched off. */
  get stopped(): string[] {
    return [...this.off];
  }

  private each(phase: 'step' | 'update', dt: number): void {
    for (const sys of this.systems) {
      const run = sys[phase];
      if (!run || this.off.has(sys.id) || (this.up && !this.up.has(sys))) continue;
      try {
        run.call(sys, dt, this.ctx);
      } catch (e) {
        this.off.add(sys.id);
        this.report(`[app] system "${sys.id}" threw in ${phase} and was switched off:`, e);
      }
    }
  }
}

/** What the loop needs from the player: PlayerController, or a stand-in with the same two members. */
export interface SteppedPlayer {
  /** Reads input once, runs the fixed steps the frame pays for and calls `onStep` after each. */
  update(dt: number): void;
  onStep: ((dt: number) => void) | null;
}

/**
 * Put the systems on the player's clock: after each fixed step of the player, `beforeSystems` (the shell copies the
 * stepped player and the time of day into the context there), then every system's step().
 */
export function connectSteps(player: SteppedPlayer, runner: SystemRunner, beforeSystems?: (dt: number) => void): void {
  player.onStep = (dt) => {
    beforeSystems?.(dt);
    runner.step(dt);
  };
}

/** Everything in a frame up to the drawing. `place` puts the camera and ctx.player between the last two steps. */
export function runFrame(dt: number, player: SteppedPlayer, runner: SystemRunner, place: (dt: number) => void): void {
  player.update(dt);
  place(dt);
  runner.update(dt);
}
