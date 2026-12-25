/**
 * The bike's own controls, next to src/player/input.ts and in its style. Moving, steering, sprinting and hopping are the
 * walking controls; this adds only what walking does not have. Nothing here touches the simulation: it calls back.
 *
 *   Keyboard   R gets on and off, B rings the bell
 *   Mouse      left button rings the bell; hold the right button to look around without steering
 *   Gamepad    Y gets on and off, X rings the bell
 *   Touch      the round button (hint.ts)
 */
import type { PlayerInput } from '../player/input';
import { wrapAngle } from '../player/state';
import { ease } from './pose';

const PAD = { toggle: 3, bell: 2 };
/** Looking around goes this far to the side, radians, and comes back over about this many seconds. */
const AROUND = 2.6;
const BACK = 0.11;

const typing = (e: KeyboardEvent) => e.target instanceof HTMLElement && (e.target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName));

export interface RideActions {
  toggle(): void;
  bell(): void;
  riding(): boolean;
}

export class RideInput {
  /** Looking around: radians on top of the player's view. The bike never knows. */
  lookYaw = 0;
  lookPitch = 0;
  private looking = false;
  private readonly before = { yaw: 0, pitch: 0 };
  private readonly held = new Set<number>();
  private readonly off: (() => void)[] = [];

  constructor(
    private readonly input: PlayerInput,
    private readonly act: RideActions,
  ) {
    const on = <K extends keyof WindowEventMap>(type: K, fn: (e: WindowEventMap[K]) => void, capture = false) => {
      window.addEventListener(type, fn, capture);
      this.off.push(() => window.removeEventListener(type, fn, capture));
    };
    on('keydown', (e) => {
      if (!input.enabled || e.repeat || e.ctrlKey || e.metaKey || e.altKey || typing(e)) return;
      if (e.code === 'KeyR') act.toggle();
      else if (e.code === 'KeyB' && act.riding()) act.bell();
    });
    on('mousedown', (e) => {
      if (!input.enabled || !input.locked || !act.riding()) return;
      if (e.button === 0) act.bell();
      else if (e.button === 2) this.looking = true;
    });
    on('mouseup', (e) => {
      if (e.button === 2) this.looking = false;
    });
    on('blur', () => (this.looking = false));
    // The player's input listens on the document. Note the view before it does, and take what it adds after.
    on('mousemove', () => ({ yaw: this.before.yaw, pitch: this.before.pitch } = input), true);
    on('mousemove', () => {
      if (!this.looking || !act.riding()) return;
      this.lookYaw = Math.max(-AROUND, Math.min(AROUND, this.lookYaw + wrapAngle(input.yaw - this.before.yaw)));
      this.lookPitch += input.pitch - this.before.pitch;
      input.setView(this.before.yaw, this.before.pitch);
    });
  }

  /** Once per frame: gamepad buttons, and the view easing back after looking around. */
  update(dt: number): void {
    if (!this.looking || !this.act.riding()) {
      const k = ease(dt, BACK);
      this.lookYaw = Math.abs(this.lookYaw) < 1e-4 ? 0 : this.lookYaw * (1 - k);
      this.lookPitch = Math.abs(this.lookPitch) < 1e-4 ? 0 : this.lookPitch * (1 - k);
    }
    const pads = typeof navigator.getGamepads === 'function' ? navigator.getGamepads() : [];
    const pad = pads.find((p) => p?.connected && p.axes.length >= 2);
    if (!pad) return;
    const pressed = (i: number) => {
      const down = pad.buttons[i]?.pressed === true;
      const fresh = down && !this.held.has(i);
      if (down) this.held.add(i);
      else this.held.delete(i);
      return fresh && this.input.enabled;
    };
    if (pressed(PAD.toggle)) this.act.toggle();
    if (pressed(PAD.bell) && this.act.riding()) this.act.bell();
  }

  dispose(): void {
    for (const fn of this.off) fn();
    this.off.length = 0;
  }
}
