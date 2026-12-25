/**
 * The order of one frame, with no three.js and no DOM in it, so the tests run the code the game runs.
 *
 *   input, once
 *   for each 60 Hz step the frame pays for:   the player, then every system's step(), in list order
 *   the camera and ctx.player, placed between the last two steps
 *   every system's update(), in list order
 *   (the caller draws)
 *
 * step() is where things move and decide: fixed length, no camera, no wall clock. update() only draws.
 */
import type { GameContext, GameSystem } from '../../shared/types';

/** Calls the systems. One that throws in step() or update() is switched off, with one report; the others go on. */
export class SystemRunner {
  private readonly off = new Set<string>();

  constructor(
    readonly systems: readonly GameSystem[],
    private readonly ctx: GameContext,
    private readonly report: (message: string, error: unknown) => void = (message, error) => console.error(message, error),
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
      if (!run || this.off.has(sys.id)) continue;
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
