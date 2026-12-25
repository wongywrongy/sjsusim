/**
 * Which device the player is using right now, and gamepad buttons for the menus. Walking itself is read by
 * src/player/input.ts; this only answers "what do I show" and "what was pressed while a menu is open".
 */
import { S } from './strings';

export type Device = 'keys' | 'pad' | 'touch';
export type Act = 'up' | 'down' | 'left' | 'right' | 'ok' | 'back' | 'menu' | 'map' | 'use' | 'other';

/** Standard mapping: https://w3c.github.io/gamepad/#remapping */
const BUTTONS: [index: number, act: Act][] = [[12, 'up'], [13, 'down'], [14, 'left'], [15, 'right'], [0, 'ok'], [1, 'back'], [9, 'menu'], [8, 'map'], [2, 'use'], [3, 'other']];
const FIRST_REPEAT = 420;
const NEXT_REPEAT = 110;

/** What is printed on the four face buttons, bottom, right, left, top. */
export function faceNames(id: string): [string, string, string, string] {
  if (/054c|sony|dualsense|dualshock|playstation/i.test(id)) return ['✕', '○', '□', '△'];
  if (/057e|nintendo|joy-?con|pro controller/i.test(id)) return ['B', 'A', 'Y', 'X'];
  return ['A', 'B', 'X', 'Y'];
}

export interface PadFrame {
  /** Newly pressed since the last frame, held directions repeating. */
  acts: Act[];
  /** Right stick, -1 to 1, and the triggers (right minus left): the map pans and zooms with them. */
  panX: number;
  panY: number;
  zoom: number;
  /** Any of the buttons that also jump, run or steer is still down. */
  held: boolean;
}

export class Devices {
  current: Device;
  face = faceNames('');
  /** What is printed on the W, A, S and D keys of this keyboard: Z, Q, S, D in France. */
  walk = ['W', 'A', 'S', 'D'];
  onChange: (() => void) | null = null;
  private readonly down = new Map<Act, number>();

  constructor() {
    this.current = matchMedia('(pointer: coarse)').matches ? 'touch' : 'keys';
    document.documentElement.dataset.device = this.current;
    const board = (navigator as { keyboard?: { getLayoutMap?(): Promise<Map<string, string>> } }).keyboard;
    board?.getLayoutMap?.().then((m) => {
      this.walk = ['KeyW', 'KeyA', 'KeyS', 'KeyD'].map((code, i) => m.get(code)?.toUpperCase() ?? this.walk[i]!);
      this.onChange?.();
    }, () => {});
    const seen = (e: PointerEvent) => this.use(e.pointerType === 'mouse' ? 'keys' : 'touch');
    addEventListener('pointerdown', seen, true);
    addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse' && Math.abs(e.movementX) + Math.abs(e.movementY) > 2) seen(e); }, true);
    addEventListener('keydown', (e) => { if (!e.isComposing) this.use('keys'); }, true);
  }

  use(d: Device): void {
    if (d === this.current) return;
    this.current = d;
    document.documentElement.dataset.device = d;
    this.onChange?.();
  }

  /** Call once per frame. */
  poll(now: number): PadFrame | null {
    const pad = navigator.getGamepads?.().find((p) => p?.connected && p.buttons.length > 9);
    if (!pad) return null;
    const pressed = (i: number) => pad.buttons[i]?.pressed === true;
    const axis = (i: number) => { const v = pad.axes[i] ?? 0; return Math.abs(v) < 0.2 ? 0 : v; };
    const [x, y] = [axis(0), axis(1)];
    const stick: Partial<Record<Act, boolean>> = { up: y < -0.55, down: y > 0.55, left: x < -0.55, right: x > 0.55 };
    const acts: Act[] = [];
    for (const [i, act] of BUTTONS) {
      if (!pressed(i) && !stick[act]) {
        this.down.delete(act);
        continue;
      }
      const due = this.down.get(act);
      if (due === undefined) {
        acts.push(act);
        this.down.set(act, now + FIRST_REPEAT);
      } else if (i >= 12 && now >= due) {
        acts.push(act);
        this.down.set(act, now + NEXT_REPEAT);
      }
    }
    const frame: PadFrame = { acts, panX: axis(2), panY: axis(3), zoom: (pad.buttons[7]?.value ?? 0) - (pad.buttons[6]?.value ?? 0), held: [0, 1, 2, 3, 9].some(pressed) };
    if (acts.length || x || y || frame.panX || frame.panY) {
      this.face = faceNames(pad.id);
      this.use('pad');
    }
    return frame;
  }
}

/** A letter key by what is printed on it; by its place where the letters are not Latin. */
export const isKey = (e: KeyboardEvent, letter: string): boolean => e.key.toLowerCase() === letter || (e.code === `Key${letter.toUpperCase()}` && !/^[a-z]$/i.test(e.key));

/** One line of the controls help: what you press, and what it does. # marks a drawn sign, ( a round button. */
export type Hint = [keys: string[], label: string];

export function hints({ current, face, walk }: Pick<Devices, 'current' | 'face' | 'walk'>, map: boolean): Hint[] {
  if (current === 'touch') return [[['#stick'], S.thumbWalk], [['#drag'], S.thumbLook]];
  if (current === 'pad') return [[['(L'], S.walk], [['(R'], S.look], [['(' + face[1]], S.run], [['(' + face[0]], S.jump], [['(R3'], S.switchView], ...(map ? [[['#view'], S.map] as Hint] : []), [['#menu'], S.menu]];
  return [[walk, S.walk], [['#mouse'], S.look], [[S.keyShift], S.run], [[S.keySpace], S.jump], [['V'], S.switchView], ...(map ? [[['M'], S.map] as Hint] : []), [[S.keyEsc], S.menu]];
}
