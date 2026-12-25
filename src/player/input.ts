/**
 * Devices to intent. Keyboard + mouse (pointer lock), gamepad and touch all end up as one PlayerCommand per frame.
 * This is the only player file that touches the DOM; the simulation never sees an event.
 *
 *   Keyboard   WASD moves; the up and down arrows walk too, left and right turn, so the keys alone are enough.
 *              Shift runs, Space jumps (flying: Space/E up, Q/C down)
 *   Mouse      look while the pointer is locked; drag to look when it is not
 *   Gamepad    left stick moves, right stick looks, A jumps, B / right trigger / left-stick click runs
 *   Touch      left half of the screen is a stick (push it to the edge to run), right half drags the view; a short tap
 *              there jumps
 */
import { PLAYER, type PlayerCommand, wrapAngle } from './state';

const MOUSE_SENS = 0.0022; // radians per pixel of mouse travel
const TOUCH_SENS = 0.0055;
const STICK_LOOK_YAW = 2.8; // radians per second at full tilt
const STICK_LOOK_PITCH = 2.0;
const STICK_RADIUS = 56; // pixels of thumb travel for full speed
const DEADZONE = 0.16;
const KEY_TURN = 2.2; // radians per second with an arrow key held
const TAP_MS = 220; // a touch on the look side that is shorter than this, and hardly moves, is a jump
const TAP_PIXELS = 14;
const JUMP_HOLD_MS = 120; // long enough that a 60 Hz step sees it on a slow frame

export interface TouchStick {
  active: boolean;
  /** Where the thumb landed and where it is now, in CSS pixels. */
  originX: number;
  originY: number;
  x: number;
  y: number;
}

const dead = (v: number) => (Math.abs(v) < DEADZONE ? 0 : (Math.sign(v) * (Math.abs(v) - DEADZONE)) / (1 - DEADZONE));

export class PlayerInput {
  /** View angles in radians, see state.ts. Look input changes them the moment it arrives, not on the sim tick. */
  yaw = 0;
  pitch = 0;
  /** From the player's settings: 1 is the speed the numbers above were tuned at. */
  lookSpeed = 1;
  invertY = false;
  /** When false every device is ignored (start overlay, paused). */
  enabled = false;
  locked = false;
  /** Set when a touch was seen; the UI uses it to show touch hints instead of keyboard ones. */
  touchSeen = false;
  readonly stick: TouchStick = { active: false, originX: 0, originY: 0, x: 0, y: 0 };
  onLockChange: ((locked: boolean) => void) | null = null;
  /** Keys that are not movement (debug toggles and the like). */
  onKey: ((code: string) => void) | null = null;

  private readonly keys = new Set<string>();
  private readonly el: HTMLElement;
  private stickPointer = -1;
  private lookPointer = -1;
  private lookX = 0;
  private tapX = 0;
  private tapY = 0;
  private tapAt = 0;
  private jumpUntil = 0;
  private lookY = 0;
  private dragLook = false;
  private readonly off: (() => void)[] = [];

  constructor(el: HTMLElement) {
    this.el = el;
    const on = <K extends keyof DocumentEventMap>(target: EventTarget, type: K | string, fn: (e: never) => void, opts?: AddEventListenerOptions) => {
      target.addEventListener(type, fn as EventListener, opts);
      this.off.push(() => target.removeEventListener(type, fn as EventListener, opts));
    };

    on(window, 'keydown', (e: KeyboardEvent) => {
      if (!this.enabled || e.ctrlKey || e.metaKey || e.altKey) return;
      if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code)) e.preventDefault();
      if (!e.repeat) {
        this.keys.add(e.code);
        this.onKey?.(e.code);
      }
    });
    on(window, 'keyup', (e: KeyboardEvent) => this.keys.delete(e.code));
    on(window, 'blur', () => this.release());
    on(document, 'visibilitychange', () => document.hidden && this.release());

    on(document, 'pointerlockchange', () => {
      this.locked = document.pointerLockElement === this.el;
      if (!this.locked) this.release();
      this.onLockChange?.(this.locked);
    });
    on(document, 'mousemove', (e: MouseEvent) => {
      if (!this.enabled) return;
      if (this.locked) this.look(e.movementX * MOUSE_SENS, e.movementY * MOUSE_SENS);
      else if (this.dragLook) this.look(-e.movementX * MOUSE_SENS, -e.movementY * MOUSE_SENS);
    });
    on(window, 'mouseup', () => (this.dragLook = false));

    on(el, 'pointerdown', (e: PointerEvent) => {
      if (!this.enabled) return;
      if (e.pointerType === 'mouse') {
        if (!this.locked && e.button === 0) this.dragLook = true;
        return;
      }
      this.touchSeen = true;
      e.preventDefault();
      el.setPointerCapture?.(e.pointerId);
      if (e.clientX < window.innerWidth * 0.5 && this.stickPointer < 0) {
        this.stickPointer = e.pointerId;
        this.stick.active = true;
        this.stick.originX = this.stick.x = e.clientX;
        this.stick.originY = this.stick.y = e.clientY;
      } else if (this.lookPointer < 0) {
        this.lookPointer = e.pointerId;
        this.lookX = this.tapX = e.clientX;
        this.lookY = this.tapY = e.clientY;
        this.tapAt = performance.now();
      }
    });
    on(el, 'pointermove', (e: PointerEvent) => {
      if (e.pointerId === this.stickPointer) {
        this.stick.x = e.clientX;
        this.stick.y = e.clientY;
      } else if (e.pointerId === this.lookPointer) {
        // Dragging the view: the world follows the finger, so the angles go the other way.
        this.look(-(e.clientX - this.lookX) * TOUCH_SENS, -(e.clientY - this.lookY) * TOUCH_SENS);
        this.lookX = e.clientX;
        this.lookY = e.clientY;
      }
    });
    const end = (e: PointerEvent) => {
      if (e.pointerId === this.stickPointer) {
        this.stickPointer = -1;
        this.stick.active = false;
      } else if (e.pointerId === this.lookPointer) {
        this.lookPointer = -1;
        const tapped = e.type === 'pointerup' && performance.now() - this.tapAt < TAP_MS && Math.hypot(e.clientX - this.tapX, e.clientY - this.tapY) < TAP_PIXELS;
        if (tapped && this.enabled) this.jumpUntil = performance.now() + JUMP_HOLD_MS;
      }
    };
    on(el, 'pointerup', end);
    on(el, 'pointercancel', end);
    on(el, 'contextmenu', (e: Event) => e.preventDefault());
  }

  /** Ask for mouse capture. Needs a user gesture; quietly does nothing where it is not allowed. */
  requestLock(): void {
    if (this.locked || !this.el.requestPointerLock) return;
    try {
      // Raw mouse input where the browser offers it (no OS acceleration); plain lock otherwise. Never under automation:
      // a headless Chrome that holds the mouse with raw input hears this PC's real mouse, and a test's view turns with it.
      const raw = !navigator.webdriver;
      const p = (raw ? this.el.requestPointerLock({ unadjustedMovement: true }) : this.el.requestPointerLock()) as unknown as Promise<void> | undefined;
      p?.catch?.(() => {
        if (!raw) return;
        const q = this.el.requestPointerLock() as unknown as Promise<void> | undefined;
        q?.catch?.(() => {});
      });
    } catch {
      /* not allowed here (sandboxed frame, automation) */
    }
  }

  exitLock(): void {
    if (this.locked) document.exitPointerLock();
  }

  setView(yaw: number, pitch: number): void {
    this.yaw = wrapAngle(yaw);
    this.pitch = Math.max(-PLAYER.maxPitch, Math.min(PLAYER.maxPitch, pitch));
  }

  /** Read every device once. `dt` is the frame time, used for stick look. */
  poll(dt: number): PlayerCommand {
    const cmd: PlayerCommand = { moveX: 0, moveZ: 0, moveY: 0, run: false, jump: false, yaw: this.yaw, pitch: this.pitch };
    if (!this.enabled) return cmd;
    const k = this.keys;
    if (k.has('KeyW') || k.has('ArrowUp')) cmd.moveZ += 1;
    if (k.has('KeyS') || k.has('ArrowDown')) cmd.moveZ -= 1;
    if (k.has('KeyD')) cmd.moveX += 1;
    if (k.has('KeyA')) cmd.moveX -= 1;
    const turn = (k.has('ArrowRight') ? 1 : 0) - (k.has('ArrowLeft') ? 1 : 0);
    if (turn) this.look(turn * KEY_TURN * dt, 0);
    if (k.has('KeyE')) cmd.moveY += 1;
    if (k.has('KeyQ') || k.has('KeyC')) cmd.moveY -= 1;
    cmd.run = k.has('ShiftLeft') || k.has('ShiftRight');
    cmd.jump = k.has('Space') || performance.now() < this.jumpUntil;

    if (this.stick.active) {
      const dx = (this.stick.x - this.stick.originX) / STICK_RADIUS;
      const dy = (this.stick.y - this.stick.originY) / STICK_RADIUS;
      const len = Math.hypot(dx, dy);
      const scale = len > 1 ? 1 / len : 1;
      cmd.moveX += dx * scale;
      cmd.moveZ -= dy * scale;
      if (len > 1.25) cmd.run = true;
    }

    const pads = typeof navigator.getGamepads === 'function' ? navigator.getGamepads() : [];
    for (const pad of pads) {
      if (!pad || !pad.connected || pad.axes.length < 2) continue;
      cmd.moveX += dead(pad.axes[0] ?? 0);
      cmd.moveZ -= dead(pad.axes[1] ?? 0);
      const lx = dead(pad.axes[2] ?? 0);
      const ly = dead(pad.axes[3] ?? 0);
      if (lx || ly) this.look(lx * Math.abs(lx) * STICK_LOOK_YAW * dt, ly * Math.abs(ly) * STICK_LOOK_PITCH * dt);
      const b = (i: number) => pad.buttons[i]?.pressed === true;
      cmd.jump ||= b(0);
      cmd.run ||= b(1) || b(10) || (pad.buttons[7]?.value ?? 0) > 0.4;
      break;
    }

    cmd.moveX = Math.max(-1, Math.min(1, cmd.moveX));
    cmd.moveZ = Math.max(-1, Math.min(1, cmd.moveZ));
    cmd.yaw = this.yaw;
    cmd.pitch = this.pitch;
    return cmd;
  }

  dispose(): void {
    for (const fn of this.off) fn();
    this.off.length = 0;
  }

  /** Turn right by `dYaw` and look down by `dPitch` (screen-space signs: mouse right, mouse down). */
  private look(dYaw: number, dPitch: number): void {
    if (!Number.isFinite(dYaw + dPitch) || Math.abs(dYaw) > 1.5 || Math.abs(dPitch) > 1.5) return; // a bogus jump on lock
    this.setView(this.yaw + dYaw * this.lookSpeed, this.pitch - dPitch * this.lookSpeed * (this.invertY ? -1 : 1));
  }

  private release(): void {
    this.keys.clear();
    this.dragLook = false;
    this.stick.active = false;
    this.stickPointer = -1;
    this.lookPointer = -1;
  }
}
