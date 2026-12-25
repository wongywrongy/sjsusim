/**
 * What a game needs from the menus: what the player can do here, a line of text, the map, and whether they are playing.
 * Import it from anywhere, at any time; what is said before the screen exists is shown once it does. Everything handed
 * in is plain data with ids, so it can come out of a simulation, a file or a saved game.
 *
 *   import { hud } from '../ui/hud';
 *
 *   const done = hud.prompt({ id: 'ride:bike', label: 'Ride the bike' }, () => { wantsBike = true; });
 *   done();                                                       take it away again
 *   hud.prompt({ id: 'talk:ana', label: 'Talk to Ana', input: 'other' }, ...);   a second one, on its own button
 *   hud.message('The library closes in ten minutes.');            a few seconds, then it goes by itself
 *   const stop = hud.message('Follow the lamps.', { stay: true });
 *   hud.map({ markers: [{ id: 'goal', x: 40, z: -12, label: 'Goal' }], route: [{ points: [[0, 0], [40, -12]] }] });
 *   hud.limit({ you: false });                                    the map stays, without "you are here"
 *   if (hud.paused) return;                                       stop your clock while a menu is open
 *
 * A callback runs when the key goes down, between two frames. Set a flag there and act on it in step().
 */
import type { XZ } from '../../shared/types';

/** Which control does it. E and R, (X) and (Y), or a tap for the first two; the rest are for tips such as "Jump". */
export type ActionInput = 'use' | 'other' | 'jump' | 'run' | 'map' | 'menu';

/** Something the player can do here and now. */
export interface Action {
  /** Stable: "door:w25774831:2", "sit:bench-14", "talk:ana". Offering an id again changes its text in place. */
  id: string;
  /** What happens, starting with the verb: "Open the door". */
  label: string;
  /** Default 'use'. When two actions want the same input, the newest one has it until it is taken away. */
  input?: ActionInput;
}

export interface MessageOptions {
  /** Keep it until the returned function is called. */
  stay?: boolean;
  /** Seconds on screen. Default: long enough to read twice. */
  seconds?: number;
}

/** A sign on the map. */
export interface MapMarker {
  id: string;
  x: number;
  z: number;
  label?: string;
  /** One or two characters inside the sign. */
  sign?: string;
  /** Floor it is on, by the id its building uses. Left out: outdoors. */
  level?: string;
}
/** Part of a way to follow, on one floor. */
export interface MapLeg {
  points: XZ[];
  level?: string;
}
export interface MapOverlay {
  markers?: MapMarker[];
  route?: MapLeg[];
}

export interface Limits {
  /** false: no map at all, no entry in the menu, and the M key is free for the game. */
  map: boolean;
  /** false: the map does not say where the player is, and gives no distances or directions. */
  you: boolean;
  /** false: no building names on the map and no list of buildings. */
  names: boolean;
  /** false: the time of day belongs to the game; the player cannot change it. */
  time: boolean;
}

interface Message {
  text: string;
  /** Milliseconds, or Infinity. */
  life: number;
  since?: number;
}

export class Hud {
  readonly limits: Limits = { map: true, you: true, names: true, time: true };
  overlay: MapOverlay = {};
  private actions: { action: Action; onUse?: (action: Action) => void }[] = [];
  private messages: Message[] = [];
  private timer: ReturnType<typeof setTimeout> | undefined;
  private view: ((actions: Action[], message: string | null) => void) | null = null;
  /** Messages wait while a menu is open: nobody could read them. */
  private held = false;
  /** ui.ts listens here for limits and map data. */
  onChange: (() => void) | null = null;

  /** True while the opening screen or a menu is up. */
  get paused(): boolean {
    return this.held;
  }

  prompt(action: Action, onUse?: (action: Action) => void): () => void {
    const entry = { action, onUse };
    const at = this.actions.findIndex((a) => a.action.id === action.id);
    if (at < 0) this.actions.push(entry);
    else this.actions[at] = entry;
    this.update();
    return () => {
      const n = this.actions.length;
      this.actions = this.actions.filter((a) => a !== entry);
      if (this.actions.length < n) this.update();
    };
  }

  message(text: string, options: MessageOptions = {}): () => void {
    const item: Message = { text, life: options.stay ? Infinity : (options.seconds ?? Math.min(12, 2.5 + text.length * 0.07)) * 1000 };
    this.messages.push(item);
    this.update();
    return () => {
      this.messages = this.messages.filter((m) => m !== item);
      this.update();
    };
  }

  /** Replaces the markers and the route on the map. `{}` clears them. */
  map(overlay: MapOverlay): void {
    this.overlay = overlay;
    this.onChange?.();
  }

  /** Change only what is named; the rest stays as it is. */
  limit(change: Partial<Limits>): void {
    Object.assign(this.limits, change);
    this.onChange?.();
  }

  /** Take prompts and messages off the screen. */
  clear(): void {
    this.actions = [];
    this.messages = [];
    this.update();
  }

  /** The player pressed that control. True if somebody was waiting for it. */
  press(input: ActionInput): boolean {
    const hit = this.actions.findLast((a) => (a.action.input ?? 'use') === input);
    hit?.onUse?.(hit.action);
    return hit?.onUse !== undefined;
  }

  /** ui.ts only. */
  attach(view: typeof this.view): void {
    this.view = view;
    this.update();
  }

  /** ui.ts only: true while a menu or the opening screen is up. */
  hold(held: boolean): void {
    if (held && !this.held) for (const m of this.messages) if (m.since !== undefined) [m.life, m.since] = [Math.max(1500, m.life - (Date.now() - m.since)), undefined];
    this.held = held;
    this.update();
  }

  private update(): void {
    if (!this.view) return;
    clearTimeout(this.timer);
    // A standing message gives way to a passing one and returns after it.
    const passing = this.messages.find((m) => m.life !== Infinity);
    if (passing && !this.held) {
      passing.since ??= Date.now();
      this.timer = setTimeout(() => {
        this.messages = this.messages.filter((m) => m !== passing);
        this.update();
      }, Math.max(0, passing.since + passing.life - Date.now()));
    }
    // One action per control, the newest, in the order in which the controls were first asked for.
    const shown = new Map(this.actions.map(({ action }) => [action.input ?? 'use', action]));
    this.view([...shown.values()], (passing ?? this.messages.at(-1))?.text ?? null);
  }
}

export const hud = new Hud();
